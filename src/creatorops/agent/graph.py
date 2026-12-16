"""The LangGraph agent behind the chatbot.

START -> rewrite -> router -> refuse -> END            (question outside of the agency's work)
                           -> agent <-> tools          (tool loop, max MAX_STEPS LLM calls)
                              agent -> finalize -> END (citation check, "I don't know")
"""

import json
import time
from datetime import date
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from creatorops.agent import citations
from creatorops.agent.prompts import (
    ABSTAIN_ANSWER,
    AGENT_PROMPT,
    OUT_OF_SCOPE_ANSWER,
    REWRITE_EXAMPLES,
    REWRITE_INPUT,
    REWRITE_PROMPT,
    SCHEMA_HINT,
)
from creatorops.agent.router import ROUTE_TOOLS, route_question
from creatorops.agent.tools import TOOL_SCHEMAS, call_tool, format_for_llm, result_to_sources
from creatorops.llm.client import get_llm
from creatorops.tools.sql import explain_schema, run_sql

MAX_STEPS = 6


class AgentState(TypedDict, total=False):
    question: str
    history: list[str]  # [previous question, previous answer], empty for a new chat
    route: str
    messages: list[dict]
    last_calls: list[dict]
    sources: list[dict]
    tool_calls: list[dict]
    steps: int
    usage: dict
    answer: str
    citations: list[int]
    invalid_citations: list[int]
    abstained: bool
    unverified: bool


def add_usage(usage: dict, new: dict) -> dict:
    return {
        "llm_calls": usage.get("llm_calls", 0) + 1,
        "prompt_tokens": usage.get("prompt_tokens", 0) + new["prompt_tokens"],
        "completion_tokens": usage.get("completion_tokens", 0) + new["completion_tokens"],
    }


def schema_text() -> str:
    """Tables + the ids and names of the small tables, so the LLM writes correct SQL."""
    tables = "\n".join(
        f"- {name}({', '.join(info['columns'])}): {info['description']}"
        for name, info in explain_schema()["tables"].items()
    )
    lookups = []
    for table in ("creators", "platforms", "brands"):
        rows = run_sql(f"SELECT * FROM {table} ORDER BY 1")["rows"]
        lookups.append(f"- {table}: " + ", ".join(f"{r[0]} = {r[1]}" for r in rows))
    return SCHEMA_HINT.format(tables=tables, lookups="\n".join(lookups))


def build_graph(llm):
    def rewrite(state: AgentState):
        """Turn a follow-up ("and C005?") into a complete question."""
        if not state["history"]:
            return {"usage": {}}
        previous, answer = state["history"]
        messages = [{"role": "system", "content": REWRITE_PROMPT}]
        for *example, rewritten in [
            *REWRITE_EXAMPLES,
            (previous, answer[:500], state["question"], None),
        ]:
            text = REWRITE_INPUT.format(previous=example[0], answer=example[1], question=example[2])
            messages.append({"role": "user", "content": text})
            if rewritten:
                content = json.dumps({"question": rewritten})
                messages.append({"role": "assistant", "content": content})
        response = llm.chat(messages, json_mode=True)
        try:
            question = json.loads(response["content"]).get("question")
        except (json.JSONDecodeError, AttributeError):
            question = None
        return {
            "question": question or state["question"],
            "usage": add_usage({}, response["usage"]),
        }

    def router(state: AgentState):
        route, usage = route_question(llm, state["question"])
        system = AGENT_PROMPT.format(
            today=date.today().isoformat(),
            route=route,
            schema=schema_text() if "run_sql" in ROUTE_TOOLS[route] else "",
        )
        return {
            "route": route,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": state["question"]},
            ],
            "sources": [],
            "tool_calls": [],
            "steps": 0,
            "usage": add_usage(state["usage"], usage),
        }

    def agent(state: AgentState):
        schemas = [TOOL_SCHEMAS[name] for name in ROUTE_TOOLS[state["route"]]]
        response = llm.chat(state["messages"], tools=schemas)
        message = {"role": "assistant", "content": response["content"]}
        if response["tool_calls"]:
            message["tool_calls"] = [{"function": call} for call in response["tool_calls"]]
        return {
            "messages": state["messages"] + [message],
            "last_calls": response["tool_calls"],
            "steps": state["steps"] + 1,
            "usage": add_usage(state["usage"], response["usage"]),
        }

    def tools(state: AgentState):
        messages, sources = list(state["messages"]), list(state["sources"])
        for call in state["last_calls"]:
            name = call["name"]
            if name in ROUTE_TOOLS[state["route"]]:
                result = call_tool(name, call["arguments"])
            else:
                result = {"error": f"tool {name} is not available for this question."}
            new_sources = result_to_sources(name, result, start_n=len(sources) + 1)
            sources += new_sources
            text = format_for_llm(name, result, new_sources)
            messages.append({"role": "tool", "content": text, "tool_name": name})
        return {
            "messages": messages,
            "sources": sources,
            "tool_calls": state["tool_calls"] + state["last_calls"],
        }

    def finalize(state: AgentState):
        answer = state["messages"][-1]["content"]
        check = citations.verify(answer, state["sources"], state["route"])
        if not answer.strip() or (
            check["abstained"] and not citations.looks_like_abstention(answer)
        ):
            check.update(answer=ABSTAIN_ANSWER, abstained=True, unverified=False)
        return check

    def refuse(state: AgentState):
        return {"answer": OUT_OF_SCOPE_ANSWER, "abstained": True}

    graph = StateGraph(AgentState)
    for node in (rewrite, router, agent, tools, finalize, refuse):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "rewrite")
    graph.add_edge("rewrite", "router")
    graph.add_conditional_edges(
        "router", lambda s: "refuse" if s["route"] == "out_of_scope" else "agent"
    )
    graph.add_conditional_edges(
        "agent", lambda s: "tools" if s["last_calls"] and s["steps"] < MAX_STEPS else "finalize"
    )
    graph.add_edge("tools", "agent")
    graph.add_edge("finalize", END)
    graph.add_edge("refuse", END)
    return graph.compile()


class Copilot:
    """Small wrapper used by the Streamlit app and the evaluation."""

    def __init__(self, llm=None):
        self.graph = build_graph(llm or get_llm())

    def ask(self, question: str, history: list[str] | None = None) -> dict:
        start = time.time()
        state = self.graph.invoke({"question": question, "history": history or []})
        return {
            "question": state["question"],
            "route": state["route"],
            "answer": state["answer"],
            "citations": state.get("citations", []),
            "invalid_citations": state.get("invalid_citations", []),
            "abstained": state["abstained"],
            "unverified": state.get("unverified", False),
            "sources": state["sources"],
            "tool_calls": state["tool_calls"],
            "usage": state["usage"],
            "latency_s": round(time.time() - start, 2),
        }
