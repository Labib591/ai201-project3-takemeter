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
├── planning.md                # Milestone 1: community + label design
├── README.md                  # this file
├── requirements.txt           # deps for the local collection/labeling scripts
├── data/
│   ├── takes_labeled.csv       # the full annotated dataset (id,text,label,split,source)
│   ├── train.csv               # produced by prepare_splits.py (text,label)
│   ├── val.csv
│   └── test.csv
├── scripts/
│   ├── collect_reddit.py       # pull public comments from r/nba into a CSV
│   ├── label_helper.py         # tiny CLI to annotate comments (h / a / b)
│   └── prepare_splits.py       # stratified train/val/test split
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

### 4. Split
```bash
python scripts/prepare_splits.py data/takes_labeled.csv --train 0.7 --val 0.15 --test 0.15
```
Writes stratified `data/train.csv`, `data/val.csv`, `data/test.csv`.

### 5. Fine-tune (Google Colab, free T4 GPU)
- Open your copy of the starter notebook, set **Runtime → T4 GPU**.
- Upload `train.csv` / `val.csv` / `test.csv`.
- Set the label map: `{"HOT_TAKE": 0, "ANALYSIS": 1, "BANTER": 2}`.
- Run training, then **download** `evaluation_results.json` and
  `confusion_matrix.png` into `results/`.

### 6. Baseline
Run the notebook's Groq section (`llama-3.3-70b-versatile`, zero-shot) over the same
`test.csv` so both models are scored on the identical test set.

---

## Dataset

- **Source:** 346 public r/nba comments collected 2026-06-23 from the **pullpush.io**
  Reddit archive via `scripts/collect_reddit.py`. The comments themselves date from
  the 2025 NBA playoffs (Conference Finals window), spanning many game threads,
  post-game threads, and discussion threads. 2 rows were dropped as junk (a slur-only
  comment and a spam line).
- **Labeling process:** one annotator applied the [planning.md](planning.md) decision
  tree across all 346 comments. (The first pass was AI-assisted using that same rubric
  and should be spot-checked before submission — especially the borderline cases
  below.) Labels are stored in `data/takes_labeled.csv`.
- **Balancing:** ANALYSIS is genuinely the rarest take type on r/nba (18.8% of the raw
  set), so for training we down-sample the two majority classes to **95 per class**
  (`prepare_splits.py --cap 95`). The full annotated set is kept on record; only the
  splits are balanced.

### Label distribution — full annotated set (n = 346)
| Label | Count | % |
|-------|-------|---|
| HOT_TAKE | 134 | 38.7% |
| ANALYSIS | 65  | 18.8% |
| BANTER   | 147 | 42.5% |
| **Total** | 346 | 100% |

### Label distribution — balanced splits used for training (n = 255)
| Label | Train | Val | Test | Total | % |
|-------|------:|----:|-----:|------:|--:|
| HOT_TAKE | 66 | 14 | 15 | 95 | 37.3% |
| ANALYSIS | 45 |  9 | 11 | 65 | 25.5% |
| BANTER   | 66 | 14 | 15 | 95 | 37.3% |
| **Total** | 177 | 37 | 41 | 255 | 100% |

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
- **Training approach:** sequence-classification head fine-tuned on `<N>` labeled
  comments via the `transformers` `Trainer`, evaluated each epoch on the val set.
- **Key hyperparameter decision:** `<e.g. "3 epochs at lr=2e-5, batch size 16. I
  started at 5 epochs but val accuracy peaked at epoch 3 and then overfit (val loss
  rose while train loss kept falling), so I cut to 3.">`

---

## Evaluation report

> Fill in from `results/evaluation_results.json` after training.

### Overall accuracy
| Model | Test accuracy |
|-------|---------------|
| Fine-tuned DistilBERT | `<acc>` |
| Groq llama-3.3-70b-versatile (zero-shot) | `<acc>` |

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

## Stretch features
> Document any you complete (see the checklist in [planning.md](planning.md)).
