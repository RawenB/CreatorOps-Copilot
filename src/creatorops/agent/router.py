"""Decide what kind of question it is, so the agent only gets the tools it needs."""

import json

from creatorops.agent.prompts import ROUTER_PROMPT

ROUTE_TOOLS = {
    "policy": ["search_policies", "compare_policy_versions", "check_post_compliance"],
    "contract": ["find_clause", "run_sql"],
    "sql": ["run_sql"],
    "hybrid": ["search_policies", "compare_policy_versions", "check_post_compliance",
               "find_clause", "run_sql"],
    "out_of_scope": [],
}  # fmt: skip


def keyword_route(question: str) -> str:
    """Simple fallback if the LLM answer is not a valid route (also used by the fake LLM)."""
    q = question.lower()

    def has(*words):
        return any(w in q for w in words)

    data = has("reach", "engagement", "followers", "how many", "average", "which creator",
               "top ", "best ", "posts", "campaign")  # fmt: skip
    docs = has("allowed", "policy", "rule", "disclos", "label", "guideline", "law", "ftc",
               "asa", "branded")  # fmt: skip
    if has("contract", "clause", "exclusiv", "non-compete", "termination"):
        return "hybrid" if data else "contract"
    if data:
        return "hybrid" if docs else "sql"
    if docs or has("instagram", "tiktok", "youtube", "sop", "procedure"):
        return "policy"
    return "out_of_scope"


def route_question(llm, question: str) -> tuple[str, dict]:
    response = llm.chat(
        [{"role": "system", "content": ROUTER_PROMPT}, {"role": "user", "content": question}],
        json_mode=True,
    )
    try:
        route = json.loads(response["content"]).get("route")
    except (json.JSONDecodeError, AttributeError):
        route = None
    if route not in ROUTE_TOOLS:
        route = keyword_route(question)
    return route, response["usage"]
