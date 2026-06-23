# TakeMeter — Planning

**Project:** Show What You Know: TakeMeter
**Community:** r/nba
**Author:** nk687@njit.edu
**Last updated:** 2026-06-23

---

## Milestone 1 — Community & Label Design

### Community

I'm studying **r/nba**, the main NBA subreddit. It produces an enormous volume of
short, public, opinion-heavy comments — in game threads, post-game threads, and
standalone discussion posts — and the quality of those comments varies wildly.
Regulars in the sub clearly recognize the difference between a **lazy hot take**,
a **comment that actually shows its work**, and **pure banter/reaction**. That
distinction is exactly what TakeMeter measures, and it's why these labels matter
to people who actually post there: the sub constantly polices "where's the
evidence?" vs. "ratio'd hot take" vs. "lol good one."

### Why this distinction matters to the community

r/nba threads are dominated by confident opinions. The community's running
question — usually phrased as "source?" or "ok but why?" — is whether a take is
**backed by anything** or just **vibes**. Separating banter from substance, and
substance from confident-but-empty hot takes, is the core literacy of the sub.

---

## Label Taxonomy (3 labels)

Labels are assigned with a **decision tree** (see "Mutual exclusivity" below) so
every comment gets **exactly one** label.

### 1. `HOT_TAKE`
**Definition:** A bold, declarative, or hyperbolic opinion/claim stated with
confidence but with little or no supporting evidence, reasoning, or specifics.

**Clear examples:**
- "Jokic is the most overrated player in the league, change my mind."
- "If the Lakers don't win the title this year the entire front office should be fired."

**Uncertain case:** "Wemby is going to be the best defender of all time."
→ A confident prediction with no support. It's a *serious* claim (not a joke), and
it cites nothing, so it lands in **HOT_TAKE**.

### 2. `ANALYSIS`
**Definition:** A claim supported by reasoning, statistics, specific plays/matchups,
or concrete context — the comment "shows its work."

**Clear examples:**
- "Boston's offense stalls against switch-heavy defenses because they lean on Tatum
  iso; vs. Miami's zone last series his TS% dropped to ~48%."
- "Denver loses the non-Jokic minutes — their bench net rating is around -12, which
  is why close games slip away when he sits."

**Uncertain case:** "I think Boston wins because they're just deeper."
→ There *is* a reason ("deeper"), but it's a single vague word with no specifics.
**Boundary rule:** ANALYSIS requires *specific, checkable* support. A one-word vague
reason isn't enough → this is **HOT_TAKE**.

### 3. `BANTER`
**Definition:** Jokes, memes, emotional reactions, trash talk, or low-information
chatter whose dominant purpose is humor/reaction rather than an argued claim.

**Clear examples:**
- "bro this ref is COOKED 😭😭"
- "nah I'm not watching this team blow another 20-point lead, I'm done lmaooo"

**Uncertain case:** "Embiid load-management szn again 💀"
→ Joke tone, but it implies a criticism. **Boundary rule:** classify by *dominant
function* — if the main purpose is humor/reaction, it's **BANTER**, even when an
opinion is implied.

---

## Mutual Exclusivity — the labeling decision tree

To guarantee exactly one label per comment, apply these questions **in order** and
stop at the first "yes":

1. **Is the dominant purpose humor, emotional reaction, or low-info chatter?**
   → `BANTER`
2. Otherwise, **does it provide specific, checkable supporting evidence**
   (stats, named players/plays, matchup mechanics, concrete context)?
   → Yes: `ANALYSIS`  ·  No: `HOT_TAKE`

This ordering resolves the two natural overlaps:
- **BANTER vs HOT_TAKE** (jokey-but-opinionated comments) → decided by dominant function at step 1.
- **HOT_TAKE vs ANALYSIS** (confident-sounding but empty comments) → decided by the
  "specific evidence" test at step 2.

### Hardest anticipated edge case
A comment that **sounds analytical and authoritative but cites no real evidence**,
e.g. *"It's obvious the Suns have zero chemistry and that's the whole reason they
lose."* It pattern-matches to ANALYSIS (declarative, explanatory tone) but contains
no verifiable specifics. **How I handle it:** ANALYSIS is reserved for comments with
*specific, checkable* support. Confident tone alone never qualifies. → **HOT_TAKE**.
I expect this to be the model's biggest source of confusion (and a good failure-mode
section in the eval).

---

## Label distribution plan

- Target **≥ 20% per label** (per the project hint).
- BANTER is naturally over-represented in **game threads**; ANALYSIS is more common
  in **post-game** and **standalone discussion** threads.
- **Mitigation:** collect from a *mix* of thread types so no single label dominates.
  If BANTER runs hot, down-sample it and pull more from discussion threads.

---

## Stretch features (update this section before starting each one)

- [ ] **Inter-annotator reliability** — second annotator labels 30+ examples; report
      Cohen's kappa + disagreement analysis.
- [ ] **Confidence calibration** — does a 90%-confident prediction beat a 60% one?
- [ ] **Error pattern analysis** — find a *systematic* error (hypothesis:
      confident-but-empty takes get misread as ANALYSIS).
- [ ] **Deployed interface** — small app: paste a comment → label + confidence.

---

## Status / next steps

- [x] Milestone 1: community + labels defined
- [x] Collect comments from r/nba — 346 collected via `scripts/collect_reddit.py`
      (pullpush.io archive; Reddit's own APIs are walled off for casual use)
- [x] Annotate with the decision tree above — all 346 labeled
      (HOT_TAKE 134 / ANALYSIS 65 / BANTER 147)
- [x] Split into train/val/test — `prepare_splits.py --cap 95` → 177 / 37 / 41
      (down-sampled majority classes so every class is ≥ 20%; ANALYSIS was the
      natural minority at 18.8%)
- [ ] Fine-tune `distilbert-base-uncased` in Colab
- [ ] Run Groq `llama-3.3-70b-versatile` zero-shot baseline
- [ ] Write evaluation report in `README.md`

### Decisions log
- **Data source pivot:** anonymous Reddit `.json` returns 403; the Data API now needs
  a gated access request. Switched to the no-auth pullpush.io archive.
- **Posts vs comments:** checked r/nba submissions — mostly link/image posts with empty
  bodies, so the takes live in *comments*. Stuck with comments.
- **Balancing:** kept the full 346-row annotated set on record; built balanced splits
  by capping HOT_TAKE/BANTER at 95 each (ANALYSIS kept all 65).
