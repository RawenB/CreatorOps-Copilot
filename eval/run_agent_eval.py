"""Agent benchmark: every question goes through the full chatbot (router + tools + LLM).

Run:  uv run python eval/run_agent_eval.py            (--types sql,policy for a part, --resume)
The answers are graded by the LLM judge in run_generation_eval.py.
"""

import argparse
import json
from pathlib import Path

from creatorops.agent.graph import Copilot
from creatorops.evaluation.dataset import load_questions
from creatorops.evaluation.metrics import (
    keyword_score,
    mean,
    percentile,
    precision_recall,
    sql_result_matches,
    trajectory_ok,
)
from creatorops.tools.sql import run_sql

OUT = Path("eval/runs/agent.jsonl")
ANSWERABLE = ("policy", "contract", "sql", "hybrid")


def per_type(rows: list[dict], key: str) -> dict:
    scores = {t: mean(r[key] for r in rows if r["type"] == t) for t in ANSWERABLE
              if any(r["type"] == t for r in rows)}  # fmt: skip
    return {**scores, "all": mean(r[key] for r in rows)}


def sql_is_correct(row: dict, item: dict) -> bool:
    """One of the agent's SQL results equals the result of the gold query."""
    gold = run_sql(item["gold_sql"])["rows"]
    return any(sql_result_matches(gold, s["rows"]) for s in row["sources"] if s["kind"] == "sql")


def summarize(rows: list[dict], items: dict[str, dict]) -> dict:
    for r in rows:
        item = items[r["id"]]
        r["type"], r["item"] = item["type"], item
        r["called"] = [c["name"] for c in r["tool_calls"]]
        r["keywords"] = keyword_score(r["answer"], item["must_include"])
    routed = [r for r in rows if r["item"]["expected_route"]]
    with_tools = [r for r in rows if r["item"]["expected_tools"]]
    with_sql = [r for r in rows if r["item"]["gold_sql"] and r["type"] in ("sql", "hybrid")]
    for r in with_sql:
        r["sql_ok"] = sql_is_correct(r, r["item"])
    answerable = [r for r in rows if r["type"] in ANSWERABLE]

    cited_gold = []  # one list per question with gold documents: is each cited document gold?
    for r in answerable:
        gold = r["item"]["gold_doc_ids"]
        if gold:
            cited = [s for s in r["sources"] if s["n"] in r["citations"] and s.get("doc_id")]
            cited_gold.append([s["doc_id"] in gold for s in cited])

    latencies = [r["latency_s"] for r in rows]
    return {
        "n": len(rows),
        "routing_accuracy": mean(r["route"] == r["item"]["expected_route"] for r in routed),
        "trajectory_accuracy": mean(
            trajectory_ok(r["called"], r["item"]["expected_tools"]) for r in with_tools
        ),
        "sql_execution_accuracy": per_type(with_sql, "sql_ok") if with_sql else {},
        "keyword_correctness": per_type(answerable, "keywords") if answerable else {},
        "abstention": precision_recall(
            [r["abstained"] for r in rows], [r["item"]["should_abstain"] for r in rows]
        ),
        "citation_precision": mean(ok for question in cited_gold for ok in question),
        "citation_recall": mean(any(question) for question in cited_gold),
        "unverified_rate": mean(r["unverified"] for r in answerable),
        "latency_s": {"mean": mean(latencies), "p95": percentile(latencies, 95)},
    }


def rounded(x):
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    return round(x, 3) if isinstance(x, float) else x


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--types", help="comma separated, e.g. sql,policy")
    parser.add_argument("--resume", action="store_true", help="continue a run that stopped")
    args = parser.parse_args()

    items = {i["id"]: i for i in load_questions(types=args.types and args.types.split(","))}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if not args.resume:
        OUT.unlink(missing_ok=True)
    rows = [json.loads(line) for line in OUT.open()] if OUT.exists() else []
    done = {r["id"] for r in rows}
    copilot = Copilot()
    with OUT.open("a") as f:
        for item in items.values():
            if item["id"] in done:
                continue
            rows.append({"id": item["id"], "type": item["type"], **copilot.ask(item["question"])})
            f.write(json.dumps(rows[-1], ensure_ascii=False) + "\n")
            f.flush()
            print(f"[{len(rows)}/{len(items)}] {item['id']} {rows[-1]['route']}", flush=True)

    summary = rounded(summarize(rows, items))
    Path("eval/runs/agent_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
