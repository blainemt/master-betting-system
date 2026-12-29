#!/usr/bin/env python3
"""CLA-429 prototype: NHL opponent shot-blocking post-mortem and pre-bet shadow lint.

RESEARCH / SHADOW ONLY. Not wired into any placer. Never executed in the parallel
runner (python3 is refused there); the jq programs in README.md are what produced the
report numbers. Reads only JSONL extracts, never a SQLite database.

Inputs
  --asof  research/claude_architect/reports/CLA-240_scripts/stage_b_asof.jsonl  (k == "td" rows)
  --legs  JSONL of candidate or placed legs: {ticket, slate_date, market_ticker, side, ask}
  --box   (post-mortem only) research/claude_architect/reports/CLA-240_scripts/box_lite.jsonl
Output
  JSONL rows of schema cla429.nhl02.block_postmortem.v1 (see report section 9.2).
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict

KALSHI_CODES = ["ANA", "BOS", "BUF", "CAR", "CBJ", "CGY", "CHI", "COL", "DAL", "DET", "EDM",
                "FLA", "LA", "MIN", "MTL", "NJ", "NSH", "NYI", "NYR", "OTT", "PHI", "PIT",
                "SEA", "SJ", "STL", "TB", "TOR", "UTA", "VAN", "VGK", "WPG", "WSH"]
TO_LEAGUE = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL"}
MONTHS = {"SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12", "JAN": "01", "FEB": "02",
          "MAR": "03", "APR": "04"}
PLAYER_SERIES = {"KXNHLPTS", "KXNHLGOAL", "KXNHLAST"}

# Frozen CLA-150 cuts (K = 600 index) -- do not refit on placed data.
LOW_BLOCK = 0.981
HIGH_BLOCK = 1.027
S1_SFA = 1.020
WAVE_SHARE_CAP = 0.40      # R2: one team-game player-NO cluster on at most 40% of a wave
WAVE_MIN_TICKETS = 5
OWN_GOAL_BURST = 4         # post-mortem class A threshold


def parse_ticker(t: str):
    parts = t.split("-")
    ser, gk = parts[0], parts[1]
    seg = parts[2] if len(parts) > 2 else ""
    date = "20" + gk[0:2] + "-" + MONTHS[gk[2:5]] + "-" + gk[5:7]
    rest = gk[7:]
    pair = None
    for c in KALSHI_CODES:
        if rest.startswith(c) and rest[len(c):] in KALSHI_CODES:
            pair = (c, rest[len(c):])
            break
    if pair is None:
        return None
    team = None
    if ser != "KXNHLTOTAL":
        for c in sorted(pair, key=len, reverse=True):
            if seg.startswith(c):
                team = c
                break
    aw, hm = TO_LEAGUE.get(pair[0], pair[0]), TO_LEAGUE.get(pair[1], pair[1])
    tm = TO_LEAGUE.get(team, team) if team else None
    opp = (hm if tm == aw else aw) if tm else None
    return {"ser": ser, "gd": date, "aw": aw, "hm": hm, "tm": tm, "opp": opp}


def load_asof(path):
    td = {}
    with open(path) as fh:
        for line in fh:
            r = json.loads(line)
            if r.get("k") == "td":
                td[(r["d"], r["t"])] = r["f"]
    return td


def label(f):
    if f is None or f.get("n", 0) < 10:
        return "THIN_OR_NONE"
    if f["idx"] < LOW_BLOCK:
        return "LOW_BLOCK"
    if f["idx"] >= HIGH_BLOCK:
        return "HIGH_BLOCK"
    return "MID_BLOCK"


def prebet_rows(legs, td):
    """Pre-bet shadow fields. Uses only as-of features dated strictly before the game."""
    rows = []
    for leg in legs:
        p = parse_ticker(leg["market_ticker"])
        if p is None:
            continue
        f = td.get((p["gd"], p["opp"])) if p["opp"] else None
        da, dh = td.get((p["gd"], p["aw"])), td.get((p["gd"], p["hm"]))
        gbi = (da["idx_cal"] + dh["idx_cal"]) / 2 if da and dh else None
        lab = label(f)
        s1 = bool(f and lab == "LOW_BLOCK" and f["sfa"] >= S1_SFA)
        is_player_no = p["ser"] in PLAYER_SERIES and leg["side"] == "no"
        flags = []
        if is_player_no and lab == "HIGH_BLOCK" and p["ser"] == "KXNHLPTS":
            flags.append("H1_PTS_NO_HIGH_BLOCK_LEAN")        # shadow lead only, no action
        if is_player_no and s1:
            flags.append("S1_LEAKY_LOW_BLOCK_WATCH")         # watch label, no veto
        if p["ser"] == "KXNHLAST" and leg["side"] == "no":
            flags.append("AST_NO_UNDERHIT_WATCH")            # not block related
        rows.append({
            "schema": "cla429.nhl02.block_postmortem.v1",
            "ticket": leg.get("ticket"), "slate_date": leg.get("slate_date"),
            "market_ticker": leg["market_ticker"], "side": leg["side"], "ask": leg.get("ask"),
            "series": p["ser"], "game_date": p["gd"], "team": p["tm"], "opp": p["opp"],
            "cluster_id": f'{p["gd"]}|{p["tm"]}|player_no' if is_player_no else None,
            "opp_block_idx_k600": f and round(f["idx"], 4),
            "opp_block_idx_k1200": f and round(f["idx_cal"], 4),
            "opp_shots_allowed_idx": f and round(f["sfa"], 4),
            "game_block_idx": gbi and round(gbi, 4),
            "block_label": lab, "s1_leaky": s1, "flags": flags,
            "action": "LOG_ONLY",
        })
    return rows


def wave_lint(rows):
    """R2: share of a wave's tickets carrying each team-game player-NO cluster."""
    tickets = defaultdict(set)
    clusters = defaultdict(set)
    for r in rows:
        tickets[r["slate_date"]].add(r["ticket"])
        if r["cluster_id"]:
            clusters[(r["slate_date"], r["cluster_id"])].add(r["ticket"])
    out = []
    for (sd, cid), tks in clusters.items():
        n = len(tickets[sd])
        share = len(tks) / n if n else 0.0
        out.append({"slate_date": sd, "cluster_id": cid, "wave_tickets": n,
                    "cluster_tickets": len(tks), "share": round(share, 3),
                    "flag": "R2_WAVE_CLUSTER_OVER_40PCT"
                    if n >= WAVE_MIN_TICKETS and share > WAVE_SHARE_CAP else None})
    return out


def postmortem_class(row, box_by_game):
    """After settlement only. Never call for sealed dates (Dec 27, 2026 onward)."""
    g = box_by_game.get((row["game_date"], tuple(sorted((row["team"] or "", row["opp"] or "")))))
    if g is None or row["team"] is None:
        return None
    own = g["hg"] if g["h"] == row["team"] else g["ag"]
    opp_blocks = sum(p.get("blk") or 0 for p in g["P"] if p["t"] == row["opp"])
    cls = ("A_OWN_GOAL_BURST_4PLUS" if own >= OWN_GOAL_BURST
           else "B_NORMAL_SCORING_2_3" if own >= 2 else "C_LOW_SCORING_0_1")
    return {"own_goals": own, "opp_realized_blocks": opp_blocks, "miss_class": cls}


def selftest():
    p = parse_ticker("KXNHLPTS-26DEC08SEASJ-SJMCELEBRINI71-2")
    assert p == {"ser": "KXNHLPTS", "gd": "2026-12-08", "aw": "SEA", "hm": "SJS",
                 "tm": "SJS", "opp": "SEA"}, p
    assert parse_ticker("KXNHLTOTAL-26DEC03CHINSH-6")["tm"] is None
    assert parse_ticker("KXNHLSPREAD-26NOV21SEASJ-SEA2")["opp"] == "SJS"
    assert label({"n": 30, "idx": 0.95, "sfa": 1.05}) == "LOW_BLOCK"
    assert label({"n": 5, "idx": 0.95, "sfa": 1.05}) == "THIN_OR_NONE"
    rows = [{"slate_date": "d", "ticket": f"t{i}", "cluster_id": "c" if i < 3 else None}
            for i in range(5)]
    w = wave_lint(rows)
    assert w[0]["share"] == 0.6 and w[0]["flag"] == "R2_WAVE_CLUSTER_OVER_40PCT"
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof")
    ap.add_argument("--legs")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    td = load_asof(a.asof)
    with open(a.legs) as fh:
        legs = [json.loads(x) for x in fh if x.strip()]
    rows = prebet_rows(legs, td)
    with open(a.out, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
        for w in wave_lint(rows):
            fh.write(json.dumps({"schema": "cla429.nhl02.wave_lint.v1", **w}) + "\n")


if __name__ == "__main__":
    main()
