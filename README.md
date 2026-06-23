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
Reddit blocks anonymous scraping, so the collector uses the free **OAuth API** via
PRAW. One-time setup (~2 min):
1. Go to <https://www.reddit.com/prefs/apps> → "create another app..." → type **script**
   (redirect uri can be `http://localhost:8080`).
2. Copy `.env.example` to `.env` and paste in your `REDDIT_CLIENT_ID` (under the app
   name) and `REDDIT_CLIENT_SECRET`. `.env` is gitignored — never commit it.

Then:
```bash
python scripts/collect_reddit.py --target 300 --out data/takes_labeled.csv
```
This pulls comments from a mix of hot/top posts (read-only — no posting, no personal
login). It over-collects so you can drop weak rows and still clear the 200-example
minimum. Full steps are in the header of [collect_reddit.py](scripts/collect_reddit.py).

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

> Fill these in after collection + annotation.

- **Source:** public r/nba comments collected on `<DATE>` via the public Reddit
  `.json` endpoints (hot + top posts across game threads, post-game threads, and
  standalone discussion threads).
- **Size:** `<N>` comments total → train `<N>` / val `<N>` / test `<N>`.
- **Labeling process:** single annotator (me), applying the decision tree in
  [planning.md](planning.md). `<If you do the stretch: + second annotator on 30
  examples, Cohen's kappa = X.>`

### Label distribution
| Label | Count | % |
|-------|-------|---|
| HOT_TAKE | `<n>` | `<%>` |
| ANALYSIS | `<n>` | `<%>` |
| BANTER   | `<n>` | `<%>` |
| **Total** | `<N>` | 100% |

### 3 genuinely hard-to-label examples
> Pick real ones from your data and explain your call (use the planning.md rules).

1. **"<comment>"** — between HOT_TAKE and ANALYSIS because `<...>`. **Decided:** `<label>` because `<rule>`.
2. **"<comment>"** — between BANTER and HOT_TAKE because `<...>`. **Decided:** `<label>` because `<rule>`.
3. **"<comment>"** — `<...>`. **Decided:** `<label>` because `<rule>`.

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
