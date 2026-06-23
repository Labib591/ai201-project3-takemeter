"""
label_helper.py — tiny terminal annotator for the TakeMeter dataset.

Shows each unlabeled comment and waits for a single keypress:
    h = HOT_TAKE     a = ANALYSIS     b = BANTER
    s = skip/delete this row (junk)  u = undo last  q = save & quit

Progress is written back to the same CSV after every decision, so you can quit and
resume anytime. Use the decision tree in planning.md for every call:

    1. Dominant purpose humor / reaction / low-info?      -> BANTER (b)
    2. Else, specific checkable evidence (stats/matchup)?  -> ANALYSIS (a)
       otherwise                                           -> HOT_TAKE (h)

Usage:
    python scripts/label_helper.py data/takes_labeled.csv
"""

import csv
import sys

LABELS = {"h": "HOT_TAKE", "a": "ANALYSIS", "b": "BANTER"}
FIELDS = ["id", "text", "label", "split", "source"]


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def counts(rows):
    c = {v: 0 for v in LABELS.values()}
    for r in rows:
        if r["label"] in c:
            c[r["label"]] += 1
    return c


def main():
    if len(sys.argv) < 2:
        print("usage: python scripts/label_helper.py <csv>")
        sys.exit(1)
    path = sys.argv[1]
    rows = load(path)

    todo = [r for r in rows if not r["label"]]
    if not todo:
        print("Everything is already labeled. Distribution:", counts(rows))
        return

    print(f"{len(todo)} unlabeled of {len(rows)} total.")
    print("keys:  h=HOT_TAKE  a=ANALYSIS  b=BANTER  s=skip/delete  u=undo  q=quit\n")

    history = []  # (row, prev_label) for undo
    i = 0
    while i < len(rows):
        r = rows[i]
        if r["label"]:
            i += 1
            continue
        c = counts(rows)
        print("-" * 70)
        print(f"[{c['HOT_TAKE']} HOT / {c['ANALYSIS']} ANA / {c['BANTER']} BAN]  src={r['source']}")
        print(f"\n  {r['text']}\n")
        choice = input("  label> ").strip().lower()

        if choice == "q":
            break
        if choice == "u" and history:
            prev_row, prev_label = history.pop()
            prev_row["label"] = prev_label
            prev_row["_deleted"] = False
            i = rows.index(prev_row)
            save(path, [x for x in rows if not x.get("_deleted")])
            continue
        if choice == "s":
            history.append((r, r["label"]))
            r["_deleted"] = True
            rows = [x for x in rows if not x.get("_deleted")]
            save(path, rows)
            continue
        if choice in LABELS:
            history.append((r, r["label"]))
            r["label"] = LABELS[choice]
            save(path, rows)
            i += 1
            continue
        print("  ? unrecognized key")

    rows = [x for x in rows if not x.get("_deleted")]
    save(path, rows)
    c = counts(rows)
    labeled = sum(c.values())
    print(f"\nSaved {path}. Labeled {labeled}/{len(rows)}.  Distribution: {c}")
    if labeled and min(c.values()) / labeled < 0.20:
        print("!! One label is under 20% — collect more of the rare class to balance.")


if __name__ == "__main__":
    main()
