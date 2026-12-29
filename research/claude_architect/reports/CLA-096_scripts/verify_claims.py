"""CLA-096 re-run check: do the numbers the report attributes to Reddit threads appear in the harvested text?

Read-only. Prints one line per (thread, pattern): OK / MISSING, plus harvest counts.
usage (repo root): python3 -I research/claude_architect/reports/CLA-096_scripts/verify_claims.py
"""
import json
import re
from collections import Counter

POSTS = "research/discovery/reddit_alpha/posts.jsonl"

CLAIMS = {
    "1r21vru": [r"59\.0", r"\b290\b", r"leak", r"hindsight", r"early", r"confiden"],
    "1upss5h": [r"1,?000", r"34 markets|34 different", r"2\.55", r"1,?168", r"fanduel", r"strikeout"],
    "1ymk169": [r"\b300\b", r"2,?252", r"2\.0", r"\b155\b", r"3\.2", r"10 ?min", r"weight"],
    "1ylswcs": [r"2\.5", r"underdog", r"first.quarter|1q\b|q1\b", r"thin", r"fee"],
    "1ra8gnw": [r"80\.5", r"74\.3", r"60\.4", r"69\.9", r"62\.4", r"51,?144", r"huber"],
    "1rsftm6": [r"10.{0,8}20", r"rest", r"cup", r"vacan", r"guard", r"stale"],
    "pysl3f": [r"rest"],
    "1yoqdmg": [r"12\.0", r"7\.5", r"23\.6", r"14\.0"],
    "1qj8l2c": [r"57\.7"],
    "1m8z91": [r"7\.6"],
    "12t6lj": [r"streak|momentum|slump"],
    "1xhloz6": [r"ovechkin", r"gauthier", r"\b85", r"\b65", r"17\.5", r"14\.0", r"\b52", r"\b73"],
    "1yqie7e": [r"0?\.78"],
    "1yri958": [r"2\.8", r"\b31\b"],
    "1qn10wy": [r"50%", r"80%", r"kenpom"],
    "1ukyjqa": [r"c-?arc"],
    "1s26jte": [r"framing", r"isotonic", r"platt", r"0\.5", r"0\.8"],
    "1u45t5a": [r"bullpen", r"sixth|6th", r"wind", r"direction"],
    "1w0d9kh": [r"61\.6", r"bullpen"],
    "1u2j070": [r"hr/fb", r"xfip", r"wind"],
    "1ud4s7q": [r"bvp|batter.{0,12}pitcher"],
    "1s2r6rb": [r"log5"],
    "1vmszp5": [r"fatigue|degradation"],
    "1so3tp9": [r"challenge"],
    "1ylod4s": [r"zone"],
    "1qft4sg": [r"blowout|environment|volatil"],
    "1ymjgot": [r"blowout|environment|volatil"],
    "1kj678m": [r"hot hand"],
    "1vped59": [r"hot hand"],
    "1hw38vo": [r"log.?loss"],
    "1i65n8a": [r"clos"],
    "1xbxy5d": [r"12\.9"],
    "1l0r0vs": [r"bug"],
    "1yoy7r6": [r"0\.07|ceil", r"13,?540"],
    "1xk9jdd": [r"maker", r"1\.9"],
    "1yf7jy5": [r"wind"],
    "1ruguog": [r"10\.9", r"10\.0", r"malloy", r"lindsay"],
    "u8t9fp": [r"referee"],
    "1s66qzz": [r"exclu"],
    "1yja7zz": [r"0\.709|\.709", r"0\.55", r"0\.65"],
}


def text(r):
    parts = [r.get("title") or "", r.get("selftext") or ""]
    for c in r.get("top_comments") or []:
        parts.append(c.get("body") or "")
    return re.sub(r"\s+", " ", " ".join(parts)).lower()


def main():
    rows = [json.loads(l) for l in open(POSTS)]
    by = {r["id"]: r for r in rows}
    print("threads", len(rows), "subreddits", len({r.get("subreddit") for r in rows}))
    print("sport tags", dict(Counter(r.get("sport") for r in rows).most_common()))
    miss = 0
    for tid, pats in CLAIMS.items():
        r = by.get(tid)
        if r is None:
            print("NOT IN HARVEST", tid)
            miss += 1
            continue
        t = text(r)
        res = []
        for p in pats:
            ok = re.search(p, t) is not None
            miss += 0 if ok else 1
            res.append(("ok " if ok else "MISSING ") + p)
        print(tid, "|", r.get("subreddit"), "|", r.get("sport"), "| chars", len(t), "| ncom", len(r.get("top_comments") or []), "|", "; ".join(res))
    print("total missing", miss)


if __name__ == "__main__":
    main()
