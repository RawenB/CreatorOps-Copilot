# Evaluation

`make eval` runs the three parts below. The set has 124 questions (`eval/datasets/questions.jsonl`): 34 policy,
26 contract, 26 SQL, 25 hybrid (data + documents) and 13 that the chatbot must refuse or not know. Each one has
the expected passages, the expected SQL and a reference answer, written from the documents and the database.
Results of 2026-12-16, one run, `qwen3:8b`.

## 1. Finding the documents (85 questions with expected passages)

| Method | Recall@1 | Recall@5 | Recall@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|
| BM25 (keywords) | 0.410 | 0.767 | 0.810 | 0.602 | 0.631 |
| BM25 + reranker | 0.467 | 0.759 | **0.831** | 0.660 | **0.677** |
| Embeddings | 0.469 | 0.655 | 0.725 | 0.603 | 0.605 |
| Embeddings + reranker | 0.478 | 0.720 | 0.802 | 0.649 | 0.660 |
| Hybrid | **0.504** | 0.749 | 0.825 | **0.663** | 0.675 |
| **Hybrid + reranker (used)** | 0.478 | 0.725 | 0.824 | 0.658 | 0.671 |

Recall@10 of the method used: contract 1.00, policy 0.89, hybrid 0.55 (these questions need two steps, a single
search is not enough). Hybrid is clearly better than embeddings alone. The reranker helps BM25 and embeddings but
not the hybrid search overall: it improves policy questions (0.86 to 0.89) and hurts hybrid ones (0.63 to 0.55).

## 2. The chatbot (124 questions)

| Metric | Result |
|---|---|
| Right type of question (router) | 96.6% |
| Expected tools called, in order | 73.0% |
| SQL result equal to the expected one | 61.5% on SQL questions, 37.5% on hybrid questions |
| Expected facts found in the answer | 74.1% |
| Refuses or says "I don't know" when it should | 12 of 13 |
| Says "I don't know" although the answer exists | 8 of 111 |
| Cited documents that are the expected ones | 80.4% |
| Answers without any citation (the app shows a warning) | 12.6% |
| Time per answer | 12 s on average, 95% under 15 s |

## 3. Quality of the answers (103 answers graded by an LLM judge)

| Type | Supported by the sources | Fully correct |
|---|---|---|
| Contract | 84% | 88% |
| SQL | 91% | 87% |
| Policy | 68% | 68% |
| Hybrid | 58% | 50% |
| **All** | **75%** | **73%** |

## What goes wrong

- **Hybrid questions** are the weak point: the model mixes up contracts or skips one of the two steps. Example:
  it used contract C003 for Creator E, whose contract is C011.
- **"#ad at the end of the caption"**: it answered that this is fine, the FTC says it is easier to miss.
- **Silent SQL errors**: "best engagement rate overall" was computed on July Reels only, copied from the example
  query of the prompt.
- **Follow-ups**: "when does it end?" can lose the contract number. Naming the contract avoids it.

## Limits

- The judge is the same small model as the chatbot, and it is too kind: on 20 answers of an earlier version checked
  by hand, it accepted 18 as supported and the manual check only 14.
- The questions were also used while improving the prompts, so new questions may give lower results.
- The creators, brands and numbers are simulated, so they are cleaner than real data. Follow-ups are not measured.
