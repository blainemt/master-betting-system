"""List Dec 2026 r/NBAanalytics and r/sportsbook threads by alpha_score with a crude testability tag."""
import json, re, collections
from pathlib import Path
P = Path("/workspace/master-betting/research/discovery/reddit_alpha/posts.jsonl")
TEST = re.compile(r"(?i)\b(prop|over|under|rebound|assist|minutes|usage|pace|referee|rest|back-to-back|b2b|injur|line|clv|total|spread|calibrat|model)\b")
rows = []
for line in open(P):
    r = json.loads(line)
    if r.get("subreddit") in ("NBAanalytics", "sportsbook") and (r.get("created_date") or "") >= "2026-12-01":
        try:
            s = float(r.get("alpha_score") or 0)
        except ValueError:
            s = 0.0
        rows.append((r["subreddit"], s, r["created_date"], int(r.get("num_comments") or 0), bool(TEST.search((r.get("title") or "") + " " + (r.get("selftext") or "")[:400])), (r.get("title") or "")[:100]))
print(collections.Counter((x[0], x[4]) for x in rows))
for sub in ("NBAanalytics", "sportsbook"):
    print("==", sub)
    for x in sorted([x for x in rows if x[0] == sub], key=lambda x: -x[1])[:15]:
        print(f"  {x[1]:5.1f} {x[2]} c{x[3]:<4} T={int(x[4])} {x[5]}")
