# Fine-tuning experiment (bonus)

**Question:** can a small model trained for one task beat the general LLM of the chatbot? The task is to recognise
the type of a contract clause: exclusivity, non-compete, term/renewal, termination, IP/license, payment,
governing law, liability or other. It is a separate experiment, the chatbot does not use this model.

## Data

[CUAD v1](https://zenodo.org/records/4595826): 510 real commercial contracts annotated by lawyers (CC BY 4.0). Its labels
are grouped into 8 clause types + "other". The split is **by contract**, so the test contracts are never seen in training.

| | Train | Validation | Test |
|---|---|---|---|
| Clauses | 7,099 | 1,544 | 1,382 |
| Contracts | 356 | 76 | 77 |

## Results on the test contracts

Macro-F1 is the average F1 of the 9 classes, so a rare class counts as much as a frequent one ("other" is 47%).
The LLM is slow, so the three models are compared on the same 400 test clauses.

| Model | Macro-F1 (400 clauses) | Macro-F1 (all 1,382) | Time per clause |
|---|---|---|---|
| ModernBERT-base, not fine-tuned + logistic regression | 0.717 | 0.735 | 17 ms |
| qwen3:8b with a prompt, no examples | 0.743 | - | 577 ms |
| **ModernBERT-base, fine-tuned** | **0.843** | **0.849** | **17 ms** |

Training: 149M parameters, 3 epochs, learning rate 3e-5, batch 8 x 2, 34 minutes on an Apple GPU. The best epoch is
chosen on the validation contracts. The detailed results (per class, confusion matrix) are in `finetuning/results/`.

- Best classes: governing law (F1 0.97), term/renewal (0.92), liability (0.91).
- Hardest: non-compete (0.72) and termination (0.74). Exclusivity is sometimes taken for non-compete, because both
  are often written as "shall not sell competing products".

## Limits

One training run. The prompt of the LLM has no examples, so a better prompt could reduce the gap. The small models
process clauses in batches of 32 and the LLM one by one, so the speeds are not measured the same way.

## Run it

```bash
uv run python finetuning/build_dataset.py   # needs the CUAD files from "make data"
uv run python finetuning/train.py           # close other apps and stop Ollama's model first
uv run python finetuning/evaluate.py
```
