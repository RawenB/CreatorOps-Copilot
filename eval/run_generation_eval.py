"""Answer quality: an LLM judge grades the answers of run_agent_eval.py.

- faithfulness (1-5): are the claims supported by the cited sources?
- correctness: correct / partial / wrong compared with the reference answer

Run (after run_agent_eval.py):  uv run python eval/run_generation_eval.py
"""

import json
from pathlib import Path

from creatorops.evaluation.dataset import load_questions
from creatorops.evaluation.judge import CORRECTNESS_SCORE, judge, sources_text
from creatorops.evaluation.metrics import mean
from creatorops.llm.client import get_llm

RUNS = Path("eval/runs")


def summarize(rows: list[dict]) -> dict:
    return {
        "n": len(rows),
        "faithful_rate": round(mean(r["faithfulness"] >= 4 for r in rows), 3),
        "correctness": round(mean(CORRECTNESS_SCORE[r["correctness"]] for r in rows), 3),
        "fully_correct_rate": round(mean(r["correctness"] == "correct" for r in rows), 3),
    }


def main():
    items = {i["id"]: i for i in load_questions()}
    rows = [json.loads(line) for line in (RUNS / "agent.jsonl").open()]
    rows = [r for r in rows if r["type"] != "unanswerable" and not r["abstained"]]
    llm = get_llm()
    for i, row in enumerate(rows, 1):
        item = items[row["id"]]
        grade = judge(llm, item["question"], item["reference_answer"], row["answer"],
                      sources_text(row))  # fmt: skip
        row.update(grade)
        print(
            f"[{i}/{len(rows)}] {row['id']} {row['faithfulness']} {row['correctness']}", flush=True
        )

    with (RUNS / "generation.jsonl").open("w") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    graded = [r for r in rows if r["faithfulness"]]
    summary = {"all": summarize(graded)}
    for t in sorted({r["type"] for r in graded}):
        summary[t] = summarize([r for r in graded if r["type"] == t])
    (RUNS / "generation_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
