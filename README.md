# TakeMeter — r/nba Discourse Quality Classifier

A fine-tuned text classifier that scores the **quality of a take** in r/nba comments,
sorting each comment into one of three community-recognized buckets:

| Label | What it means |
|-------|---------------|
| `HOT_TAKE` | Confident/hyperbolic opinion with little or no supporting evidence |
| `ANALYSIS` | A claim that shows its work — stats, matchups, specific reasoning |
| `BANTER`   | Jokes, reactions, trash talk, low-info chatter |

Full label design, definitions, examples, and edge-case rules are in
[planning.md](planning.md).

---

## Repository structure

```
ai201-project3-takemeter/
├── planning.md                # the spec: community, labels, metrics, success, AI plan
├── README.md                  # this file
├── requirements.txt           # deps for the local collection/labeling scripts
├── data/
│   └── takes_labeled.csv       # the ONE complete labeled dataset (id,text,label,notes,source)
│                               #   — the Colab notebook does the 70/15/15 split itself
├── scripts/
│   ├── collect_reddit.py       # pull public comments from r/nba into a CSV
│   └── label_helper.py         # tiny CLI to annotate comments (h / a / b)
└── results/
    ├── evaluation_results.json # downloaded from Colab after training
    └── confusion_matrix.png    # downloaded from Colab after training
```

---

## How to reproduce

### 1. Set up the local environment
```bash
python -m venv .venv
# Windows PowerShell:  .venv\Scripts\Activate.ps1
# macOS/Linux:         source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Collect data from r/nba
Reddit's own APIs are walled off for casual use (anonymous `.json` → `403 Blocked`;
the Data API now needs an approval request). The collector instead uses
**pullpush.io**, a free no-auth public archive of Reddit — **no account, app, or API
key required**:
```bash
python scripts/collect_reddit.py --target 350 --out data/takes_labeled.csv
```
It walks recent r/nba comments backwards in time, filters junk, de-dupes, and
over-collects so you can drop weak rows and still clear the 200-example minimum.

### 3. Annotate
```bash
python scripts/label_helper.py data/takes_labeled.csv
```
Press `h` = HOT_TAKE, `a` = ANALYSIS, `b` = BANTER, `s` = skip/delete, `q` = quit
(progress is saved as you go). Use the **decision tree in planning.md** for every call.

### 4. Fine-tune (Google Colab, free T4 GPU)
- Open your copy of the starter notebook, set **Runtime → T4 GPU**.
- Upload the single file `data/takes_labeled.csv`. **The notebook does the 70/15/15
  train/val/test split itself** — don't pre-split.
- Set the label map: `{"HOT_TAKE": 0, "ANALYSIS": 1, "BANTER": 2}`.
- Run training, then **download** `evaluation_results.json` and
  `confusion_matrix.png` into `results/`.

### 5. Baseline
Run the notebook's Groq section (`llama-3.3-70b-versatile`, zero-shot) over the **same
test split** the notebook created, so both models are scored on the identical test set.

---

## Dataset

- **Source:** 346 public r/nba comments collected 2026-06-23 from the **pullpush.io**
  Reddit archive via `scripts/collect_reddit.py`. The comments themselves date from
  the 2025 NBA playoffs (Conference Finals window), spanning many game threads,
  post-game threads, and discussion threads. 2 rows were dropped as junk (a slur-only
  comment and a spam line).
- **Labeling process:** one annotator applied the [planning.md](planning.md) decision
  tree across all 346 comments. The first pass was **AI-assisted** (see AI usage below);
  every pre-label is to be reviewed/corrected before submission — especially the
  borderline cases. Difficult calls are flagged in the CSV's `notes` column.
- **Format:** one complete labeled file (`data/takes_labeled.csv`, columns
  `id,text,label,notes,source`). **Not pre-split** — the Colab notebook does the
  70/15/15 split. No down-sampling: the max class is 42.5% (< 70%), so the full set is
  valid as-is. ANALYSIS is the genuine minority take type on r/nba.

### Label distribution (n = 346)
| Label | Count | % |
|-------|-------|---|
| HOT_TAKE | 134 | 38.7% |
| ANALYSIS | 65  | 18.8% |
| BANTER   | 147 | 42.5% |
| **Total** | 346 | 100% |

No single label exceeds 70%, so the dataset passes the imbalance check. ANALYSIS sits
just under the 20% aim; evaluation watches **ANALYSIS recall** specifically.

### 3 genuinely hard-to-label examples
1. **HOT_TAKE vs ANALYSIS — "I was just waiting for the Celtics to respond with effort
   plays & COACHING ADJUSTMENTS, but nothing changed. It was pretty infuriating to
   watch from an Xs & Os perspective. Still huge shout-out to the Knicks' defense."**
   It *sounds* analytical (cites "Xs & Os", "coaching adjustments") but names no
   specific adjustment, play, or stat. **Decided HOT_TAKE** — this is exactly the
   hardest edge case in planning.md: analytical *tone* without any checkable specific
   doesn't clear the ANALYSIS bar.

2. **HOT_TAKE vs ANALYSIS — "Oh wow so youre a Jordan hater too lmao… Jordan retired
   in 03… Lebron scored 8 points in a must win game in the finals. And got spanked by
   Nowitzki and an old ass JKidd…"** Contains real, checkable historical facts (LeBron's
   8-point 2011 Finals game, the Mavs loss), which pulls toward ANALYSIS, but they're
   deployed as rhetorical dunks inside a "you're a hater lmao" argument. **Decided
   HOT_TAKE** — the dominant function is winning a fight, not building a dispassionate
   case; the facts are ammo, not analysis.

3. **BANTER vs HOT_TAKE — the "Is this a real take? Jokic uses his forearm as a
   battering ram to post guys up…" copypasta.** This exact text recurs verbatim across
   ~6 comments (a thread-wide troll campaign). The **bare, identical** copies are
   low-information repetition → **BANTER**. But **elaborated variants** that add a real
   argument ("when he was fouling AD and Lebron on every play they were all silent…
   can't jump for a rebound so he pushes") cross into an actual claim → **HOT_TAKE**.
   The boundary: does it add a substantive claim beyond the copypasta, or just repeat it?

---

## Model & training

- **Base model:** `distilbert-base-uncased` (HuggingFace).
- **Training approach:** sequence-classification head fine-tuned on the 346-comment
  dataset (notebook splits 70/15/15) via the `transformers` `Trainer`, evaluated each
  epoch on the val set.
- **Key hyperparameter decision:** `<e.g. "3 epochs at lr=2e-5, batch size 16. I
  started at 5 epochs but val accuracy peaked at epoch 3 and then overfit (val loss
  rose while train loss kept falling), so I cut to 3.">`

---

## Evaluation report

> Fill in from `results/evaluation_results.json` after training. Headline metric is
> **macro-F1** (weights the rare ANALYSIS class equally — see planning.md §6).

Test set = 52 examples (notebook's 15% split; support: HOT_TAKE 20, ANALYSIS 10,
BANTER 22). Baseline detail + hypothesis: [results/baseline_results.md](results/baseline_results.md).

### Headline metrics
| Model | Accuracy | Macro-F1 |
|-------|----------|----------|
| Fine-tuned DistilBERT | `<acc>` | `<macro-f1>` |
| Groq llama-3.3-70b-versatile (zero-shot) | **0.731** | **0.72** |
| Naive majority-class (always BANTER) | ~0.42 | ~0.20 |

### Per-class metrics — zero-shot Groq baseline
| Label | Precision | Recall | F1 |
|-------|----------:|-------:|---:|
| HOT_TAKE | 0.75 | 0.60 | 0.67 |
| ANALYSIS | 0.50 | 0.90 | 0.64 |
| BANTER   | 0.94 | 0.77 | 0.85 |

**Baseline reflection / hypothesis:** errors concentrate on the **HOT_TAKE↔ANALYSIS**
boundary — the zero-shot model over-predicts ANALYSIS (precision 0.50 / recall 0.90)
and under-recovers HOT_TAKE (recall 0.60), i.e. confident-but-empty takes written in an
analytical voice get called ANALYSIS (planning.md §4 edge case). Hypothesis: fine-tuning
should raise ANALYSIS precision + HOT_TAKE recall — *unless* DistilBERT just learns
surface proxies (numbers/names → ANALYSIS) and repeats the error. Watch the
**HOT_TAKE → ANALYSIS** confusion cell.

**Success check (targets from planning.md §7):** beat both the majority baseline and
Groq on accuracy *and* macro-F1; target accuracy ≥ 0.65, macro-F1 ≥ 0.60, ANALYSIS
recall ≥ 0.50. Note the bar is now the **strong** zero-shot baseline (0.731 / 0.72),
not the 0.65 floor. → `<hit / missed, per metric — fill after fine-tuning>`

### Per-class metrics (fine-tuned model)
| Label | Precision | Recall | F1 |
|-------|-----------|--------|----|
| HOT_TAKE | | | |
| ANALYSIS | | | |
| BANTER   | | | |

### Confusion matrix
![Confusion matrix](results/confusion_matrix.png)

### 3 examples the model got wrong
1. **Predicted `<X>`, actual `<Y>`** — "<comment>". *Why:* `<...>`
2. **Predicted `<X>`, actual `<Y>`** — "<comment>". *Why:* `<...>`
3. **Predicted `<X>`, actual `<Y>`** — "<comment>". *Why:* `<...>`

### What the model learned vs. what I intended
> The key reflection. Intended: it judges whether a take is *backed by evidence*.
> Likely reality: it learned surface proxies — e.g. presence of numbers/player names
> → ANALYSIS, emojis/slang → BANTER, short+declarative → HOT_TAKE — which is why
> confident-but-empty takes that *sound* analytical fool it. `<expand with your
> actual findings>`

---

## AI usage disclosure

- **Tooling/scaffolding:** Claude (Claude Code) helped write the collection/labeling
  scripts, the planning.md spec, and this README.
- **Annotation assistance (must-disclose):** all 346 comments were **pre-labeled by
  Claude** using the planning.md decision tree, then reviewed/corrected by the human
  annotator. The entire `label` column originated as an AI first pass — not a subset —
  so it should be read as "AI pre-labeled, human-reviewed." Borderline calls are noted
  in the CSV `notes` column.
- **Failure analysis (planned):** after evaluation, the list of wrong predictions will
  be given to an LLM to surface *systematic* error patterns, which will then be
  verified by hand against the examples (see planning.md §8).

---

## Stretch features
> Document any you complete (see the checklist in [planning.md](planning.md)).
