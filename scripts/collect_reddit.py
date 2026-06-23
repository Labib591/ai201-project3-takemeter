"""
collect_reddit.py — pull r/nba comments into a CSV for labeling (via the official
Reddit OAuth API using PRAW).

Reddit blocks anonymous `.json` scraping (you'll get "403 Blocked" no matter what
User-Agent you use). The sanctioned, reliable path is the OAuth API. It's free and
read-only — no posting, no personal login required.

ONE-TIME SETUP (~2 minutes):
  1. Go to https://www.reddit.com/prefs/apps  (log in)
  2. Click "create another app..." at the bottom
  3. Pick type:  script
     - name:        takemeter
     - redirect uri: http://localhost:8080   (required field, unused for read-only)
  4. Click "create app". You'll now see:
     - the CLIENT ID   = the string under "personal use script" (just below the app name)
     - the CLIENT SECRET = the "secret" field
  5. Copy .env.example to .env and paste them in:
        REDDIT_CLIENT_ID=...
        REDDIT_CLIENT_SECRET=...
     (.env is gitignored — never commit it.)

Then:
    pip install -r requirements.txt
    python scripts/collect_reddit.py --target 300 --out data/takes_labeled.csv
"""

import argparse
import csv
import os
import re
import sys
import time

import praw

SUBREDDIT = "nba"
# Sample from several listings so the take mix is varied (game-thread banter +
# discussion-thread analysis). 'top' windows surface meatier, more analytical posts.
LISTINGS = [
    ("hot", None),
    ("top", "day"),
    ("top", "week"),
]

# Keep comments that are plausibly a "take": not too short/long, not bot/meta.
MIN_WORDS = 6
MAX_CHARS = 600
BOT_MARKERS = ("i am a bot", "this comment was", "^^^")
SKIP_AUTHORS = {None, "AutoModerator"}

FIELDS = ["id", "text", "label", "split", "source"]


def load_dotenv(path=".env"):
    """Minimal .env loader (KEY=VALUE per line) — avoids an extra dependency."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def make_reddit():
    load_dotenv()
    cid = os.environ.get("REDDIT_CLIENT_ID")
    secret = os.environ.get("REDDIT_CLIENT_SECRET")
    if not cid or not secret:
        print("!! Missing credentials. Create a Reddit 'script' app and put")
        print("   REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET in a .env file.")
        print("   (See the setup steps at the top of this script.)")
        sys.exit(1)
    reddit = praw.Reddit(
        client_id=cid,
        client_secret=secret,
        user_agent=os.environ.get("REDDIT_USER_AGENT", "windows:takemeter:0.1 (by /u/noOne591)"),
    )
    reddit.read_only = True
    return reddit


def clean(text):
    return re.sub(r"\s+", " ", text.replace("\n", " ")).strip()


def is_usable(comment):
    body = getattr(comment, "body", "") or ""
    author = getattr(comment, "author", None)
    author = str(author) if author else None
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


def iter_submissions(reddit):
    sub = reddit.subreddit(SUBREDDIT)
    for sort, window in LISTINGS:
        print(f"\nListing r/{SUBREDDIT}/{sort}" + (f" (t={window})" if window else ""))
        if sort == "hot":
            listing = sub.hot(limit=40)
        elif sort == "top":
            listing = sub.top(time_filter=window, limit=40)
        else:
            continue
        for submission in listing:
            if submission.stickied:
                continue
            yield sort, submission


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=int, default=300, help="how many comments to collect")
    ap.add_argument("--out", default="data/takes_labeled.csv")
    args = ap.parse_args()

    reddit = make_reddit()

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

    collected = 0
    try:
        for sort, submission in iter_submissions(reddit):
            if len(rows) >= args.target:
                break
            submission.comments.replace_more(limit=0)  # drop "load more" stubs
            added = 0
            for comment in submission.comments.list():
                cid = getattr(comment, "id", None)
                if not cid or cid in seen_ids or not is_usable(comment):
                    continue
                seen_ids.add(cid)
                rows.append({
                    "id": cid,
                    "text": clean(comment.body),
                    "label": "",     # filled by label_helper.py
                    "split": "",     # filled by prepare_splits.py
                    "source": f"r/{SUBREDDIT}/{sort}/{submission.id}",
                })
                added += 1
                collected += 1
                if len(rows) >= args.target:
                    break
            print(f"  {submission.id}: +{added}  (total {len(rows)})  — {submission.title[:55]}")
            time.sleep(0.5)  # be polite; PRAW also self-throttles
    except KeyboardInterrupt:
        print("\nInterrupted — saving what we have...")

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)

    print(f"\nDone. {collected} new comments this run, {len(rows)} total in {args.out}.")
    print("Next: python scripts/label_helper.py", args.out)


if __name__ == "__main__":
    main()
