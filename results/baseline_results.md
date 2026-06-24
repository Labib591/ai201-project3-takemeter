# Baseline results — zero-shot Groq (locked before fine-tuning)

- **Model:** `llama-3.3-70b-versatile` (Groq), zero-shot, `temperature=0`
- **Prompt:** [scripts/groq_prompt.py](../scripts/groq_prompt.py) (mirrors the
  planning.md label defs + decision rule)
- **Test set:** 52 examples (the notebook's 15% test split of the 346-row dataset)
- **Parseable:** 52/52 (0% unparseable — well under the 10% threshold)
- **Run date:** 2026-06-23 (before any fine-tuning — this is the number to beat)

## Metrics

| | precision | recall | f1 | support |
|---|---:|---:|---:|---:|
| HOT_TAKE | 0.75 | 0.60 | 0.67 | 20 |
| ANALYSIS | 0.50 | 0.90 | 0.64 | 10 |
| BANTER   | 0.94 | 0.77 | 0.85 | 22 |
| **accuracy** | | | **0.731** | 52 |
| **macro avg** | 0.73 | 0.76 | **0.72** | 52 |
| weighted avg | 0.78 | 0.73 | 0.74 | 52 |

## Reflection — where the baseline struggled

The errors concentrate on the **HOT_TAKE ↔ ANALYSIS boundary**, exactly the edge case
flagged in planning.md §4:

- **ANALYSIS is over-predicted** (precision 0.50, recall 0.90). The model labels far
  more comments ANALYSIS than there are — about half of its ANALYSIS calls are wrong.
- **HOT_TAKE recall is the weak spot** (0.60). The ~8 missed hot takes line up with the
  ~9 ANALYSIS false positives: **confident-but-empty takes written in an analytical
  voice** (player names, "the reason is…", a stray number) get pulled into ANALYSIS.
- **BANTER is the easy class** (precision 0.94). Surface cues — emojis, slang, brevity —
  make it cleanly separable; the few misses are dry, text-only jokes that read like
  opinions.

## Hypothesis to test after fine-tuning

**Primary:** fine-tuning on our boundary-specific labels will mainly tighten the
HOT_TAKE↔ANALYSIS confusion — I expect **ANALYSIS precision** and **HOT_TAKE recall**
to rise as the model learns that analytical *tone* without checkable specifics is a
HOT_TAKE.

**Alternative (also plausible):** with only ~240 training examples, DistilBERT may
instead latch onto **shallow proxies** (digits / player names → ANALYSIS) and reproduce
the same over-prediction — in which case ANALYSIS precision stays ~0.5 and the
confusion matrix still leaks HOT_TAKE → ANALYSIS.

Either way, **the HOT_TAKE → ANALYSIS cell of the confusion matrix is the thing to
watch.**

**Bar to clear:** the baseline is already strong (acc 0.731 / macro-F1 0.72), so a
fine-tuned DistilBERT must beat ~0.73 to justify fine-tuning at all — not guaranteed
for a small model on a subjective 3-class task with this little data.
