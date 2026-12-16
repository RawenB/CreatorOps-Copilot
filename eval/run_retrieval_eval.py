"""Retrieval benchmark: Recall@1/5/10, MRR and nDCG@10 for each search method.

The question is searched with the filters the tools use: document type, platform, date, and the
contract id when the question names one contract.

Run:  uv run python eval/run_retrieval_eval.py
"""

import json
import re
import time
from pathlib import Path

from creatorops.config import settings
from creatorops.evaluation.dataset import load_questions
from creatorops.evaluation.metrics import mean, retrieval_scores
from creatorops.retrieval.hybrid import HybridRetriever
from creatorops.retrieval.rerank import Reranker
from creatorops.tools.contracts import contract_doc_id
from creatorops.tools.policies import POLICY_TYPES


def filters_for(item: dict) -> dict:
    filters = {"platform": item["platform"], "as_of": item["as_of"]}
    if item["type"] == "policy":
        filters["doc_type"] = POLICY_TYPES
    elif item["type"] == "contract":
        filters["doc_type"] = "contract"
    ids = set(re.findall(r"\b(C\d{3}|cuad_\d{3})\b", item["question"]))
    if len(ids) == 1 and item["type"] != "policy":
        filters.update(doc_type="contract", doc_id=contract_doc_id(ids.pop()))
    return filters


def evaluate(retriever, items: list[dict]) -> dict:
    start = time.time()
    rows = [
        (item["type"], retrieval_scores(
            retriever.search(item["question"], top_k=10, **filters_for(item)), item))
        for item in items
    ]  # fmt: skip
    seconds = (time.time() - start) / len(items)
    summary = {}
    for t in ["all", *sorted({t for t, _ in rows})]:
        part = [scores for row_type, scores in rows if t in ("all", row_type)]
        summary[t] = {m: round(mean(s[m] for s in part), 3) for m in part[0]}
    return {**summary, "seconds_per_query": round(seconds, 3)}


def main():
    items = [i for i in load_questions() if i["gold_doc_ids"]]
    base = HybridRetriever()
    reranker = Reranker(settings.reranker_model)
    results = {}
    for mode in ("bm25", "dense", "hybrid"):
        for name, model in ((mode, None), (f"{mode} + reranker", reranker)):
            retriever = HybridRetriever(base.dense, base.bm25, reranker=model, mode=mode)
            results[name] = evaluate(retriever, items)
            print(name, results[name]["all"], flush=True)
    out = Path("eval/runs/retrieval_summary.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
