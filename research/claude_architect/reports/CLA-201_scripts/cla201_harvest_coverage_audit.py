#!/usr/bin/env python3
"""CLA-201 harvest coverage audit (prototype of report section 9).

NOT EXECUTED: python3 is refused in the parallel research runner, so this file
has never been run. Before trusting any output, run

    python3 cla201_harvest_coverage_audit.py --selftest

from the repo root. It must print "selftest ok" (golden values are in README.md).

Read-only. Inputs are JSONL files; no database is opened and nothing under
engine/, models/ or research/live_snipe/ is imported. Output is a research
table only: it sets research priorities and puts $0 at risk.
"""
import argparse
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

CORE = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
HI_SCORE = 12.0
AUDIT_VERSION = "cla201-v1"

POSTS = Path("research/discovery/reddit_alpha/posts.jsonl")
PLACED = Path("research/claude_architect/reports/CLA-103_scripts/panel_plc.jsonl")
TICKETS = Path("research/loss_autopsy/legs_all.jsonl")
OUT = Path("research/discovery/reddit_alpha/harvest_coverage_audit.jsonl")

# Subreddits that carry core-sport content but are tagged "other" by the harvester.
RETAG = {
    "CFBAnalysis": "ncaaf",
    "hockeygoalies": "nhl",
    "collegehockey": "nhl",
    "mlb": "mlb",
}
# The subreddit whose latest dated thread defines staleness for each sport.
ANALYTICS_SUB = {
    "mlb": ("Sabermetrics",),
    "nba": ("NBAanalytics",),
    "nfl": ("NFLstatheads",),
    "nhl": ("HockeyAnalytics",),
    "ncaab": ("CollegeBasketball",),
    "ncaaf": ("CFB", "CFBAnalysis"),
}
# Months in which each sport has games (judgment; adjust to the real calendar).
IN_SEASON = {
    "nba": {10, 11, 12, 1, 2, 3, 4, 5, 6},
    "nhl": {10, 11, 12, 1, 2, 3, 4, 5, 6},
    "nfl": {9, 10, 11, 12, 1, 2},
    "ncaab": {11, 12, 1, 2, 3, 4},
    "ncaaf": {8, 9, 10, 11, 12, 1},
    "mlb": {3, 4, 5, 6, 7, 8, 9, 10},
}
LEDGER_SPORT = {"cbb": "ncaab", "cfb": "ncaaf"}


def read_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def sport_of(post, retag=True):
    s = post.get("sport")
    if retag and s not in CORE:
        s = RETAG.get(post.get("subreddit") or "", s)
    return s


def attributed_loss(ticket_rows):
    """Dollars lost on losing tickets, split equally across each ticket's missed legs."""
    by_ticket = defaultdict(list)
    for r in ticket_rows:
        if r.get("result") in ("hit", "miss"):
            by_ticket[r["combo"]].append(r)
    out = defaultdict(float)
    for legs in by_ticket.values():
        pnl = legs[0].get("ticket_pnl")
        missed = [leg for leg in legs if leg["result"] == "miss"]
        if not missed or pnl is None or pnl >= 0:
            continue  # cash-outs are flagged as wins in this ledger; skip them
        share = abs(pnl) / len(missed)
        for leg in missed:
            sp = LEDGER_SPORT.get(leg.get("sport"), leg.get("sport"))
            out[sp] += share
    return out


def flags_for(row, in_season):
    f = []
    ms, cer = row["miss_share"], row["cer"]
    if ms is not None and ms >= 0.05 and cer is not None and cer < 0.25:
        f.append("UNDER_COVERED")
    if row["hi"] == 0 and row["placed_90"] > 0:
        f.append("NO_COVERAGE")
    if in_season and row["staleness_days"] is not None and row["staleness_days"] > 60:
        f.append("STALE")
    if row["unread_hi"] >= 20:
        f.append("UNREAD")
    if row["placed_90"] == 0 and not in_season:
        f.append("IDLE")
    return f


def audit(posts, placed, ticket_rows, run_date, window_days=60, retag=True):
    start = run_date - timedelta(days=window_days)
    losses = attributed_loss(ticket_rows)
    rows = {}
    for s in CORE:
        P = [p for p in posts if sport_of(p, retag) == s]
        H = [p for p in P if (p.get("alpha_score") or 0) >= HI_SCORE]
        hc = sum(1 for p in H if p.get("top_comments"))
        dated = [p["created_date"] for p in P
                 if p.get("created_date") and p.get("subreddit") in ANALYTICS_SUB[s]]
        latest = max(dated) if dated else None
        L = [c for c in placed
             if c.get("sp") == s and c.get("a") is not None and 0.90 <= c["a"] < 1
             and start.isoformat() < c["d"] <= run_date.isoformat()]
        miss = sum(1 for c in L if c["y"] == 0)
        rows[s] = {
            "sport": s, "threads": len(P), "hi": len(H), "hi_with_comments": hc,
            "unread_hi": len(H) - hc, "latest_dated": latest,
            "staleness_days": (run_date - date.fromisoformat(latest)).days if latest else None,
            "window_start": start.isoformat(), "window_end": run_date.isoformat(),
            "placed_90": len(L), "miss_90": miss,
            "hit_90": round(1 - miss / len(L), 4) if L else None,
            "ask_90": round(sum(c["a"] for c in L) / len(L), 4) if L else None,
            "dollars_lost": round(losses.get(s, 0.0), 2),
        }
    tot_hi = sum(r["hi"] for r in rows.values())
    tot_miss = sum(r["miss_90"] for r in rows.values())
    for s, r in rows.items():
        r["cov_share"] = round(r["hi"] / tot_hi, 4) if tot_hi else None
        r["miss_share"] = round(r["miss_90"] / tot_miss, 4) if tot_miss else None
        r["cer"] = (round(r["cov_share"] / r["miss_share"], 3)
                    if r["miss_share"] else None)
        r["flags"] = flags_for(r, run_date.month in IN_SEASON[s])
        r["audit_version"] = AUDIT_VERSION
    return rows


def selftest():
    posts = read_jsonl(POSTS)
    assert len(posts) == 5102, len(posts)
    gold = {"mlb": (1007, 128, 23), "nba": (938, 81, 13), "nfl": (304, 22, 1),
            "nhl": (179, 3, 0), "ncaab": (107, 2, 0), "ncaaf": (78, 0, 0)}
    for s, (n, hi, cm) in gold.items():
        P = [p for p in posts if sport_of(p, retag=False) == s]
        assert len(P) == n, (s, len(P))
        assert sum(1 for p in P if (p.get("alpha_score") or 0) >= HI_SCORE) == hi, s
        assert sum(1 for p in P if p.get("top_comments")) == cm, s
    assert sum(1 for p in posts if (p.get("alpha_score") or 0) >= HI_SCORE) == 414
    losses = attributed_loss(read_jsonl(TICKETS))
    assert abs(sum(losses.values()) - 396.77) < 0.02, sum(losses.values())
    assert abs(losses["nba"] - 241.75) < 0.02, losses["nba"]
    # Placed 90%+ contracts over the whole panel (window wide enough to cover it).
    rows = audit(posts, read_jsonl(PLACED), [], date(2026, 12, 25), window_days=400, retag=False)
    assert rows["nba"]["placed_90"] == 2065 and rows["nba"]["miss_90"] == 158, rows["nba"]
    assert rows["nhl"]["placed_90"] == 399 and rows["nhl"]["miss_90"] == 27, rows["nhl"]
    assert rows["ncaab"]["placed_90"] == 276 and rows["ncaab"]["miss_90"] == 25, rows["ncaab"]
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--run-date", default=date.today().isoformat())
    ap.add_argument("--window-days", type=int, default=60)
    ap.add_argument("--write", action="store_true",
                    help="append rows to %s (default: print only)" % OUT)
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return 0
    run_date = date.fromisoformat(args.run_date)
    rows = audit(read_jsonl(POSTS), read_jsonl(PLACED), read_jsonl(TICKETS),
                 run_date, args.window_days)
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    lines = [json.dumps(dict(run_ts=stamp, **r), sort_keys=True) for r in rows.values()]
    if args.write:
        with open(OUT, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
