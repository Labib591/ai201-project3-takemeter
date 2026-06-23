"""
prepare_splits.py — stratified train/val/test split for TakeMeter.

Reads the labeled CSV, keeps only labeled rows, and writes clean
train.csv / val.csv / test.csv with just `text,label` columns (the shape the
Colab notebook expects). Splitting is stratified by label so every split keeps a
similar class balance.

Usage:
    python scripts/prepare_splits.py data/takes_labeled.csv --train 0.7 --val 0.15 --test 0.15
"""

import argparse
import csv
import os
from collections import defaultdict

# Deterministic shuffle without Math.random — fixed seed via stdlib.
import random

LABELS = {"HOT_TAKE", "ANALYSIS", "BANTER"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path")
    ap.add_argument("--train", type=float, default=0.7)
    ap.add_argument("--val", type=float, default=0.15)
    ap.add_argument("--test", type=float, default=0.15)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--cap", type=int, default=None,
                    help="max examples per class (down-samples majority classes for balance)")
    ap.add_argument("--outdir", default=None, help="defaults to the CSV's folder")
    args = ap.parse_args()

    assert abs(args.train + args.val + args.test - 1.0) < 1e-6, "splits must sum to 1.0"
    outdir = args.outdir or os.path.dirname(args.csv_path) or "."

    with open(args.csv_path, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r.get("label") in LABELS]

    if not rows:
        print("No labeled rows found. Run label_helper.py first.")
        return

    by_label = defaultdict(list)
    for r in rows:
        by_label[r["label"]].append({"text": r["text"], "label": r["label"]})

    rng = random.Random(args.seed)
    train, val, test = [], [], []
    for label, items in by_label.items():
        rng.shuffle(items)
        if args.cap:
            items = items[:args.cap]
        n = len(items)
        n_train = int(n * args.train)
        n_val = int(n * args.val)
        train += items[:n_train]
        val += items[n_train:n_train + n_val]
        test += items[n_train + n_val:]

    for name, split in (("train", train), ("val", val), ("test", test)):
        rng.shuffle(split)
        path = os.path.join(outdir, f"{name}.csv")
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["text", "label"])
            w.writeheader()
            w.writerows(split)

    def dist(split):
        c = defaultdict(int)
        for r in split:
            c[r["label"]] += 1
        return dict(c)

    print(f"total labeled: {len(rows)}")
    print(f"  train {len(train)}  {dist(train)}")
    print(f"  val   {len(val)}  {dist(val)}")
    print(f"  test  {len(test)}  {dist(test)}")
    print(f"wrote train.csv / val.csv / test.csv to {outdir}/")


if __name__ == "__main__":
    main()
