"""CLA-096: print selected threads (selftext + top comments) from the harvest. Read-only.

usage: python3 show.py <max_chars_body> <max_chars_comment> <n_comments> id1 id2 ...
       python3 show.py grep <regex> [max_hits]   (search title+selftext+comments, core sports only)
"""
import json
import re
import sys

POSTS = "research/discovery/reddit_alpha/posts.jsonl"
EXCL_RE = re.compile(r"soccer|tennis|ufc|mma|premier league|world cup|liga pro|football matches|1x2", re.I)


def load():
    return [json.loads(l) for l in open(POSTS)]


def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()


def main():
    rows = load()
    if sys.argv[1] == "grep":
        rx = re.compile(sys.argv[2], re.I)
        mx = int(sys.argv[3]) if len(sys.argv) > 3 else 40
        width = int(sys.argv[4]) if len(sys.argv) > 4 else 220
        hits = []
        for r in rows:
            if EXCL_RE.search(r.get("title") or ""):
                continue
            if r.get("sport") in ("soccer", "tennis", "mma", "health", "quant"):
                continue
            parts = [("T", r.get("title") or ""), ("B", r.get("selftext") or "")]
            for c in r.get("top_comments") or []:
                parts.append(("C", c.get("body") or ""))
            for tag, p in parts:
                p = clean(p)
                for m in rx.finditer(p):
                    a = max(0, m.start() - width)
                    b = min(len(p), m.end() + width)
                    hits.append((r["alpha_score"], r["id"], r["subreddit"], r["created_date"], tag, p[a:b]))
                    break
        hits.sort(reverse=True)
        print(len(hits), "hits")
        for h in hits[:mx]:
            print("--", h[0], h[1], h[2], h[3], h[4])
            print("  ", h[5])
        return
    mb, mc, nc = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    ids = set(sys.argv[4:])
    for r in rows:
        if r["id"] in ids:
            print("=" * 100)
            print(r["id"], "|", r["subreddit"], "|", r["created_date"], "| score", r["alpha_score"], "| up", r.get("score"), "| ncom", r.get("num_comments"))
            print("TITLE:", r["title"])
            print("LINKS:", (r.get("links") or [])[:6])
            print("BODY:", clean(r.get("selftext"))[:mb])
            for c in (r.get("top_comments") or [])[:nc]:
                print("  >> [", c.get("author"), c.get("score"), "]", clean(c.get("body"))[:mc])


if __name__ == "__main__":
    main()
