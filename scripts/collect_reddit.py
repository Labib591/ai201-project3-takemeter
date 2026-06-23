"""
collect_reddit.py — pull public r/nba comments into a CSV for labeling.

No Reddit API key required: this uses the public `.json` endpoints with a polite
User-Agent. It over-collects (default target 300) so you can drop weak rows and
still clear the 200-example minimum, and it samples from a MIX of thread types
(hot + top) so BANTER doesn't completely dominate.

Usage:
    python scripts/collect_reddit.py --target 300 --out data/takes_labeled.csv

IMPORTANT: edit USER_AGENT below to include your Reddit username (Reddit asks for
this and will rate-limit anonymous/generic agents harder).
"""

import argparse
import csv
import os
import re
import sys
import time

import requests

# --- edit this ---------------------------------------------------------------
USER_AGENT = "takemeter-collector/0.1 (by /u/YOUR_REDDIT_USERNAME)"
# -----------------------------------------------------------------------------

SUBREDDIT = "nba"
# Pull from several listings so the take mix is varied (game-thread banter +
# discussion-thread analysis). 'top' with different windows surfaces meatier posts.
LISTINGS = [
    ("hot", None),
    ("top", "day"),
    ("top", "week"),
]

# Keep comments that are plausibly a "take": not too short, not too long, not bot/meta.
MIN_WORDS = 6
MAX_CHARS = 600
BOT_MARKERS = ("i am a bot", "this comment was", "^^^", "AutoModerator")
SKIP_AUTHORS = {"AutoModerator", "[deleted]", "[removed]"}

HEADERS = {"User-Agent": USER_AGENT}


def get_json(url, params=None, retries=4):
    """GET a Reddit .json endpoint with backoff on 429/5xx."""
    for attempt in range(retries):
        resp = requests.get(url, headers=HEADERS, params=params, timeout=20)
        if resp.status_code == 200:
            return resp.json()
        if resp.status_code in (429, 500, 502, 503):
            wait = 2 ** attempt
            print(f"  {resp.status_code} from Reddit, backing off {wait}s...", file=sys.stderr)
            time.sleep(wait)
            continue
        resp.raise_for_status()
    raise RuntimeError(f"Gave up on {url} after {retries} tries")


def fetch_post_ids(sort, window, limit=40):
    url = f"https://www.reddit.com/r/{SUBREDDIT}/{sort}.json"
    params = {"limit": limit}
    if window:
        params["t"] = window
    data = get_json(url, params=params)
    out = []
    for child in data["data"]["children"]:
        d = child["data"]
        if d.get("stickied"):
            continue
        out.append((d["id"], d.get("title", "")))
    return out


def walk_comments(node, acc):
    """Recursively collect comment bodies from a Reddit comment tree."""
    if not isinstance(node, dict):
        return
    data = node.get("data", {})
    if node.get("kind") == "t1":
        acc.append(data)
    replies = data.get("replies")
    if isinstance(replies, dict):
        for child in replies.get("data", {}).get("children", []):
            walk_comments(child, acc)


def fetch_comments(post_id):
    url = f"https://www.reddit.com/r/{SUBREDDIT}/comments/{post_id}.json"
    data = get_json(url, params={"limit": 200, "depth": 4})
    acc = []
    if len(data) > 1:
        for child in data[1]["data"]["children"]:
            walk_comments(child, acc)
    return acc


def clean(text):
    text = text.replace("\n", " ").strip()
    text = re.sub(r"\s+", " ", text)
    return text


def is_usable(c):
    body = c.get("body", "")
    author = c.get("author", "")
    if author in SKIP_AUTHORS:
        return False
    low = body.lower()
    if any(m.lower() in low for m in BOT_MARKERS):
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=300, help="how many comments to collect")
    ap.add_argument("--out", default="data/takes_labeled.csv")
    ap.add_argument("--sleep", type=float, default=1.5, help="seconds between requests")
    args = ap.parse_args()

    if "YOUR_REDDIT_USERNAME" in USER_AGENT:
        print("!! Edit USER_AGENT at the top of this script first (add your Reddit username).")
        sys.exit(1)

    # Resume-friendly: don't re-add ids already in the output file.
    seen_ids, rows = set(), []
    if os.path.exists(args.out):
        with open(args.out, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                seen_ids.add(r["id"])
                rows.append(r)
        print(f"Found existing {args.out} with {len(rows)} rows — resuming.")

    collected = 0
    for sort, window in LISTINGS:
        if len(rows) >= args.target:
            break
        print(f"\nListing r/{SUBREDDIT}/{sort}" + (f" (t={window})" if window else ""))
        for post_id, title in fetch_post_ids(sort, window):
            if len(rows) >= args.target:
                break
            time.sleep(args.sleep)
            try:
                comments = fetch_comments(post_id)
            except Exception as e:  # noqa: BLE001
                print(f"  skip post {post_id}: {e}", file=sys.stderr)
                continue
            added = 0
            for c in comments:
                cid = c.get("id")
                if not cid or cid in seen_ids or not is_usable(c):
                    continue
                seen_ids.add(cid)
                rows.append({
                    "id": cid,
                    "text": clean(c["body"]),
                    "label": "",          # to be filled by label_helper.py
                    "split": "",          # to be filled by prepare_splits.py
                    "source": f"r/{SUBREDDIT}/{sort}/{post_id}",
                })
                added += 1
                collected += 1
                if len(rows) >= args.target:
                    break
            print(f"  {post_id}: +{added}  (total {len(rows)})  — {title[:60]}")

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "text", "label", "split", "source"])
        w.writeheader()
        w.writerows(rows)

    print(f"\nDone. {collected} new comments this run, {len(rows)} total in {args.out}.")
    print("Next: python scripts/label_helper.py", args.out)


if __name__ == "__main__":
    main()
