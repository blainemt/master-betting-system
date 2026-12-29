"""CLA-096: list core-sport threads from the Reddit alpha harvest (read-only)."""
import json
import re
import sys

POSTS = "research/discovery/reddit_alpha/posts.jsonl"
CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
CORE_RE = re.compile(
    r"\bnba\b|\bnfl\b|\bnhl\b|\bmlb\b|ncaa|college (basketball|football)|\bcfb\b|\bcbb\b|baseball|hockey|basketball",
    re.I,
)
EXCL_RE = re.compile(r"soccer|tennis|ufc|mma|premier league|world cup|liga|football matches", re.I)
KW = re.compile(
    r"referee|umpire|\bref\b|back.to.back|\brest\b|travel|altitude|weather|\bwind\b|goalie|pace|blowout|garbage|minutes|usage|injur|framing|park factor|bullpen|times through|fatigue|calibrat|closing line|\bCLV\b|prop|over/under|totals?\b|tempo|kenpom|empty net|power play|penalt|home.?field|home court|bye week|short week|regress|hot hand|streak|luck|BABIP|expected goals|shot quality|corsi|snap|target share|air yards|red zone|pass rate|EPA|turnover|foul|free throw|three.point|schedule|lookahead|letdown|tank|load manage",
    re.I,
)


def load():
    return [json.loads(l) for l in open(POSTS)]


def main():
    top = int(sys.argv[1]) if len(sys.argv) > 1 else 170
    rows = load()
    sel = []
    for r in rows:
        title = r.get("title") or ""
        txt = title + " " + (r.get("selftext") or "")
        sp = r.get("sport")
        if not (sp in CORE or CORE_RE.search(txt)):
            continue
        if EXCL_RE.search(title):
            continue
        n = len(KW.findall(txt))
        sel.append(
            (
                r["alpha_score"],
                sp,
                r["subreddit"],
                r["created_date"],
                r["id"],
                len(r.get("selftext") or ""),
                len(r.get("top_comments") or []),
                n,
                title[:110],
            )
        )
    sel.sort(key=lambda s: (s[0] or 0, str(s[4])), reverse=True)
    print(len(sel))
    for s in sel[:top]:
        print("|".join(str(x) for x in s))


if __name__ == "__main__":
    main()
