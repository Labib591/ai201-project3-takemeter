"""
collect_reddit.py — pull r/nba comments into a CSV for labeling.

Reddit's own APIs are walled off for casual use: the anonymous `.json` endpoints
return "403 Blocked", and creating a Data API app now requires an access request
gated toward moderation use cases. So this collector uses **pullpush.io**, a free,
no-auth public archive of Reddit (the community successor to Pushshift). No account,
no app, no API key.

It walks recent r/nba comments backwards in time (100 per request), filters out junk,
de-duplicates, and writes a CSV ready for labeling. Over-collect (default 350) so you
can drop weak rows and still clear the 200-example minimum.

Usage:
    python scripts/collect_reddit.py --target 350 --out data/takes_labeled.csv

Optional:
    --before <unix_ts>   start further back in time (for a second, deeper pass)
    --sleep <seconds>    delay between requests (default 1.5; pullpush is rate-limited)
"""

import argparse
import csv
import os
import re
import sys
import time

import requests

API = "https://api.pullpush.io/reddit/search/comment/"
SUBREDDIT = "nba"
HEADERS = {"User-Agent": "takemeter-collector/0.2"}
PAGE = 100

# Keep comments that are plausibly a "take": not too short/long, not bot/meta.
MIN_WORDS = 6
MAX_CHARS = 600
BOT_MARKERS = ("i am a bot", "this comment was", "^^^")
SKIP_AUTHORS = {"", "AutoModerator", "[deleted]"}

FIELDS = ["id", "text", "label", "split", "source"]


def get_page(before, sleep, retries=4):
    """Fetch one page of comments older than `before` (unix ts), with backoff."""
    params = {"subreddit": SUBREDDIT, "size": PAGE, "sort": "desc"}
    if before:
        params["before"] = before
    for attempt in range(retries):
        try:
            r = requests.get(API, params=params, headers=HEADERS, timeout=30)
            if r.status_code == 200:
                return r.json().get("data", [])
            if r.status_code in (429, 500, 502, 503, 522):
                wait = sleep * (2 ** attempt)
                print(f"  {r.status_code} from pullpush, backing off {wait:.0f}s...", file=sys.stderr)
                time.sleep(wait)
                continue
            r.raise_for_status()
        except requests.RequestException as e:
            wait = sleep * (2 ** attempt)
            print(f"  network error ({e}), retrying in {wait:.0f}s...", file=sys.stderr)
            time.sleep(wait)
    return []


def clean(text):
    return re.sub(r"\s+", " ", (text or "").replace("\n", " ")).strip()


def is_usable(c):
    body = c.get("body", "") or ""
    author = str(c.get("author", "") or "")
    if author in SKIP_AUTHORS:
        return False
    low = body.lower()
    if any(m in low for m in BOT_MARKERS):
        return False
    if body in ("[deleted]", "[removed]", ""):
        return False
    if len(body) > MAX_CHARS:
        return False
    if len(body.split()) < MIN_WORDS:
        return False
    if body.strip().startswith(("http", ">")):  # link-only / pure quote
        return False
    return True


def submission_id(c):
    link = c.get("link_id", "") or ""
    return link.split("_", 1)[1] if "_" in link else link


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=350, help="how many comments to collect")
    ap.add_argument("--out", default="data/takes_labeled.csv")
    ap.add_argument("--before", type=int, default=None, help="start before this unix ts")
    ap.add_argument("--sleep", type=float, default=1.5, help="seconds between requests")
    args = ap.parse_args()

    # Resume-friendly: don't re-add ids already in the output file.
    seen_ids, rows = set(), []
    if os.path.exists(args.out):
        with open(args.out, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("id"):
                    seen_ids.add(r["id"])
                    rows.append(r)
        if rows:
            print(f"Found existing {args.out} with {len(rows)} rows — resuming.")

    before = args.before
    empty_rounds = 0
    while len(rows) < args.target:
        page = get_page(before, args.sleep)
        if not page:
            empty_rounds += 1
            if empty_rounds >= 3:
                print("No more data after 3 empty rounds — stopping.")
                break
            time.sleep(args.sleep)
            continue
        empty_rounds = 0

        timestamps = [c["created_utc"] for c in page if "created_utc" in c]
        before = (min(timestamps) - 1) if timestamps else before

        added = 0
        for c in page:
            cid = c.get("id")
            if not cid or cid in seen_ids or not is_usable(c):
                continue
            seen_ids.add(cid)
            rows.append({
                "id": cid,
                "text": clean(c["body"]),
                "label": "",     # filled by label_helper.py
                "split": "",     # filled by prepare_splits.py
                "source": f"r/{SUBREDDIT}/{submission_id(c)}",
            })
            added += 1
            if len(rows) >= args.target:
                break
        print(f"  +{added} usable  (total {len(rows)}/{args.target})  before_ts now {before}")
        time.sleep(args.sleep)

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    print(f"\nDone. {len(rows)} total comments in {args.out}.")
    print("Next: python scripts/label_helper.py", args.out)


if __name__ == "__main__":
    main()
