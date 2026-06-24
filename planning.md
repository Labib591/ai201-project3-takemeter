# TakeMeter — Planning

**Project:** Show What You Know: TakeMeter — a fine-tuned discourse-quality classifier
**Community:** r/nba · **Labels:** HOT_TAKE · ANALYSIS · BANTER
**Author:** nk687@njit.edu · **Last updated:** 2026-06-23

This document is my spec. It is organized around the six questions the project
requires, followed by an AI Tool Plan, a decisions log, and current status.

---

## 1. Community — what and why

I'm studying **r/nba**, the main NBA subreddit. I chose it for three reasons:

- **Volume & access.** It produces an enormous stream of short, public comments in
  game threads, post-game threads, and discussion posts — easily enough to collect
  200+ without touching anything behind a login.
- **The quality distinction is real to the community.** r/nba regulars constantly
  police takes: "source?", "ok but *why*?", "ratio'd hot take", "lol good one." The
  difference between a lazy hot take, a comment that actually shows its work, and pure
  banter is something the community already recognizes and argues about.
- **It's varied enough to be interesting (and hard).** The same thread mixes one-line
  jokes, confident-but-empty proclamations, and genuinely analytical breakdowns with
  stats and film. That spread is what makes this a non-trivial classification task
  rather than a keyword lookup — and it guarantees the model will face real ambiguity,
  which is where the interesting failure modes live.

**Why it's a good fit for classification:** the labels below are subjective but
*grounded* — a regular can sort most comments quickly, yet a meaningful minority sit
on the boundary. That's the sweet spot: learnable, but not trivially so.

---

## 2. Label taxonomy (3 labels)

Each comment gets **exactly one** label via the decision tree in §3.

### `HOT_TAKE`
A bold, declarative, or hyperbolic opinion/claim stated with confidence but with
little or no supporting evidence, reasoning, or specifics.
- *"Jokic is the most overrated player in the league, change my mind."*
- *"If the Lakers don't win the title this year the entire front office should be fired."*

### `ANALYSIS`
A claim supported by reasoning, statistics, specific plays/matchups, or concrete
context — the comment "shows its work."
- *"Boston's offense stalls vs switch-heavy defenses because they lean on Tatum iso;
  vs Miami's zone last series his TS% dropped to ~48%."*
- *"Denver loses the non-Jokic minutes — their bench net rating is around -12, which
  is why close games slip away when he sits."*

### `BANTER`
Jokes, memes, emotional reactions, trash talk, or low-information chatter whose
dominant purpose is humor/reaction rather than an argued claim.
- *"bro this ref is COOKED 😭😭"*
- *"nah I'm not watching this team blow another 20-point lead, I'm done lmaooo"*

---

## 3. Mutual exclusivity — the labeling decision tree

Apply in order; stop at the first "yes":

1. **Is the dominant purpose humor, emotional reaction, trash talk, or low-info
   chatter?** → `BANTER`
2. Else, **does it provide specific, checkable supporting evidence** (stats, named
   players/plays, matchup mechanics, concrete context)? → Yes: `ANALYSIS` · No: `HOT_TAKE`

This ordering resolves the two natural overlaps: BANTER↔HOT_TAKE at step 1 (by
dominant function), HOT_TAKE↔ANALYSIS at step 2 (by the "specifics" test).

---

## 4. Hard edge cases

### Anticipated (designed before annotating)
The hardest case is a comment that **sounds analytical and authoritative but cites no
real evidence**, e.g. *"It's obvious the Suns have zero chemistry and that's the whole
reason they lose."* It pattern-matches to ANALYSIS (explanatory tone) but has no
verifiable specifics. **Rule:** ANALYSIS requires *specific, checkable* support;
confident tone alone never qualifies → **HOT_TAKE**. I expected this to be the model's
biggest confusion, and it was the most common borderline call during annotation.

### Encountered during annotation (3 real cases that gave me pause)
1. **ANALYSIS vs HOT_TAKE —** *"I was just waiting for the Celtics to respond with
   effort plays & COACHING ADJUSTMENTS… infuriating to watch from an Xs & Os
   perspective. Still huge shout-out to the Knicks' defense."* Sounds analytical but
   names no specific adjustment/play/stat. **Decided HOT_TAKE** — exactly the
   anticipated edge case: analytical *tone* without a checkable specific.
2. **ANALYSIS vs HOT_TAKE —** *"Oh wow so youre a Jordan hater too lmao… Lebron scored
   8 points in a must win game in the finals. And got spanked by Nowitzki…"* Contains
   real, checkable facts, but deployed as rhetorical dunks inside a "you're a hater"
   argument. **Decided HOT_TAKE** — dominant function is winning a fight; the facts are
   ammo, not a dispassionate case.
3. **BANTER vs HOT_TAKE — the "Is this a real take? Jokic uses his forearm as a
   battering ram…" copypasta**, which recurs verbatim ~6× (a thread-wide troll). Bare
   identical copies → **BANTER** (low-info repetition); elaborated variants that add a
   real argument → **HOT_TAKE**. Boundary: does it add a substantive claim beyond the
   copypasta?

(These and a few more are flagged in the `notes` column of `data/takes_labeled.csv`.)

---

## 5. Data collection plan

- **Where:** public r/nba comments via the **pullpush.io** archive (no auth). Pulled
  across many game/post-game/discussion threads so the take-mix is varied.
  *(Reddit's own anonymous `.json` is 403-blocked and the Data API needs a gated
  request — see decisions log.)*
- **How many per label:** target ≥ 200 total with a rough goal of **≥ 20% per label**
  (so no class is starved). BANTER concentrates in game threads; ANALYSIS in post-game
  and discussion threads, so I over-collected (~350) and pulled from both.
- **If a label is underrepresented after 200:** the hard red-line is "no label > 70%."
  If a class is merely thin (< 20%), the plan is to pull **additional long-form
  comments from post-game/discussion threads**, where the rare class (ANALYSIS)
  concentrates, and label those — rather than down-sampling away good data.
- **Actual outcome (346 labeled):** HOT_TAKE 134 (38.7%) · ANALYSIS 65 (18.8%) ·
  BANTER 147 (42.5%). Max class 42.5% — well under 70%, so the set is valid as-is.
  ANALYSIS landed just under the 20% aim; it's the genuine minority take type on
  r/nba. I kept the full set (the notebook does the 70/15/15 split) and will watch
  **ANALYSIS recall** specifically in evaluation; if it's poor, the contingency above
  is the fix.

---

## 6. Evaluation metrics — and why accuracy isn't enough

The classes are imbalanced (≈ 39/19/42), so **overall accuracy is misleading**: a
model that ignores ANALYSIS entirely and only guesses HOT_TAKE/BANTER could still post
a respectable accuracy while being useless at the thing I most care about. So I'll
report:

- **Macro-F1 (headline metric).** Unweighted mean of per-class F1. It weights the rare
  ANALYSIS class *equally*, so it directly measures whether the model handles all three
  takes — not just the two common ones.
- **Per-class precision / recall / F1**, with special attention to **ANALYSIS recall**
  (does it actually find the good takes?) and **HOT_TAKE precision** (it shouldn't
  dump everything into HOT_TAKE).
- **Confusion matrix.** I specifically expect HOT_TAKE↔ANALYSIS confusion (the edge
  case in §4); the matrix shows *where* the errors concentrate, which a single number
  can't.
- **Baselines for context:** naive majority-class (always BANTER ≈ 42.5%) and random
  3-class (≈ 33%), plus the **Groq llama-3.3-70b-versatile zero-shot** model on the
  exact same test set, so I can tell whether fine-tuning actually helped.

---

## 7. Definition of success

Concrete, checkable thresholds on the held-out test set:

- **Floor (non-negotiable):** the fine-tuned model must beat **both** naive baselines
  (> 42.5% accuracy) **and** the Groq zero-shot baseline on accuracy *and* macro-F1.
  If fine-tuning doesn't beat zero-shot prompting, it didn't earn its keep.
- **Target ("it works"):** accuracy **≥ 0.65** and macro-F1 **≥ 0.60**.
- **"Genuinely useful as a community tool":** **ANALYSIS recall ≥ 0.50** — a tool that
  surfaces good takes can't miss half of them — with no class's F1 collapsing below
  ~0.45.
- **Deployment bar (honest):** I'd accept **macro-F1 ≈ 0.65** as good enough to deploy
  as a **triage/sorting aid** (e.g., auto-flagging likely-ANALYSIS comments for humans
  to highlight), but **not** for automated moderation. This is a subjective task; human
  inter-annotator agreement caps what's achievable, and I expect the realistic ceiling
  to be ~0.65–0.75 macro-F1. A model that confidently auto-removes "hot takes" would be
  irresponsible at this accuracy.

These are specific enough that at the end I can say objectively "hit / missed" for each.

---

## 8. AI Tool Plan

There's no app code to generate here, so AI tools help in three annotation-adjacent
places:

- **Label stress-testing.** Give an LLM the §2 definitions + §4 edge case and ask for
  5–10 posts that sit *on the boundary* between two labels. If I can't cleanly
  classify what it generates, the definitions need tightening — done *before*
  annotating. Outcome so far: this is what drove the explicit "specifics required"
  rule and the ordered decision tree. *(Can be re-run to pressure-test further.)*
- **Annotation assistance — USED, disclosed.** I used **Claude (Claude Code)** to
  produce a **first-pass label for every comment** using the §3 decision tree, then I
  review and correct. **Tracking:** *all* 346 rows were AI-pre-labeled (not a subset),
  so the whole `label` column is "pre-labeled, human-reviewed." This is disclosed in
  the README's AI-usage section. Per the rubric, skimming ≠ review: each pre-label is
  to be read and corrected, not rubber-stamped.
- **Failure analysis.** After evaluation, I'll hand the list of **wrong predictions**
  to an LLM and ask it to find *systematic* patterns (hypotheses to look for:
  HOT_TAKE↔ANALYSIS confusion on "analytical-tone-but-no-specifics" comments;
  short-comment errors; sarcasm misread as BANTER). **Verification:** I won't take the
  pattern on faith — I'll re-read the flagged examples and check whether the pattern
  holds quantitatively (e.g., "X% of the HOT_TAKE→ANALYSIS misses contain a stat-word
  but no real stat") before writing it up.

---

## 9. Decisions log

- **Data source pivot.** Anonymous Reddit `.json` returns `403 Blocked`; the legacy
  Data API now requires a gated access request (moderation-oriented). Switched to the
  no-auth **pullpush.io** archive.
- **Posts vs comments.** Checked r/nba submissions — mostly link/image posts with empty
  bodies. The takes live in **comments**, so I label comments.
- **One complete file, no pre-splitting.** The Colab notebook does the 70/15/15 split,
  so `data/takes_labeled.csv` is the single source of truth (columns: `id, text, label,
  notes, source`). No train/val/test files in the repo.
- **No down-sampling.** Max class is 42.5% (< 70%), so the full 346-row set is valid;
  I kept all of it rather than discarding labeled data for cosmetic balance.

---

## 10. Status

- [x] Milestone 1 — community + labels
- [x] Milestone 2 — this spec (six questions + AI Tool Plan)
- [x] Milestone 3 — collected (346) + annotated (134/65/147), single CSV with `notes`
- [x] Milestone 4 — Groq zero-shot baseline: **acc 0.731 / macro-F1 0.72** on the 52-ex
      test split. Struggles on HOT_TAKE↔ANALYSIS (over-predicts ANALYSIS). See
      [results/baseline_results.md](results/baseline_results.md).
- [ ] Fine-tune `distilbert-base-uncased` in Colab (notebook auto-splits 70/15/15)
- [ ] Evaluation report in `README.md` (macro-F1, per-class, confusion matrix, errors)

### Stretch features (update before starting each)
- [ ] Inter-annotator reliability (2nd annotator on 30+, Cohen's kappa)
- [ ] Confidence calibration
- [ ] Error pattern analysis (systematic, not a list)
- [ ] Deployed interface (paste comment → label + confidence)
