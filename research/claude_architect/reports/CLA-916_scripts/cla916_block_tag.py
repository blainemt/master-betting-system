#!/usr/bin/env python3
"""CLA-916 tag-only shadow builder for opponent shot-blocking rate.

NOT EXECUTED in the research runner (python3 is refused there). Run
`python3 cla916_block_tag.py --selftest` in a Python session before any use.

Research/shadow only. It never changes a probability: p_use is always the mid
and action is always "annotate_only". It reads JSONL files only (no SQLite).

Inputs (JSONL):
  --nhl-def   defence team-games: {"d","def","bm","att"}   (blocks made, attempts faced)
  --nba-def   defence team-games: {"t","ts","blk","o2pa"}  (ts = tip epoch seconds)
  --legs      candidate legs: {"leg","sport","market","side","threshold","slate_date",
              "tip","ask","bid","quote_ts","team","opp"}
Output: one cla916.block_tag.v1 row per leg on stdout.
"""
import argparse
import json
import sys

SCHEMA = "cla916.block_tag.v1"
NHL_K, NHL_LO, NHL_HI, NHL_MIN_GAMES = 600.0, 0.979, 1.024, 10
NBA_K, NBA_LG, NBA_LO, NBA_HI, NBA_MIN_GAMES = 300.0, 0.0993, 0.09567, 0.10540, 8
TEAM_MAP = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL", "UTAH": "UTA",
            "GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "WAS": "WSH"}


def norm_team(code, sport):
    """Map Kalshi codes to the league-file codes. UTAH/UTA differ by sport."""
    if sport == "nba" and code == "UTA":
        return "UTAH"
    if sport == "nba" and code == "UTAH":
        return "UTAH"
    return TEAM_MAP.get(code, code)


def nhl_asof(def_rows, slate_date):
    """Block index per defence from games dated strictly before slate_date."""
    prior = [r for r in def_rows if r["d"] < slate_date]
    lg_bk = sum(r["bm"] for r in prior)
    lg_af = sum(r["att"] for r in prior)
    if lg_af <= 0:
        return {}, None
    b_lg = lg_bk / lg_af
    out = {}
    for r in prior:
        s = out.setdefault(r["def"], {"n": 0, "bk": 0.0, "af": 0.0})
        s["n"] += 1
        s["bk"] += r["bm"]
        s["af"] += r["att"]
    for s in out.values():
        s["idx"] = ((s["bk"] + NHL_K * b_lg) / (s["af"] + NHL_K)) / b_lg
    max_d = max(r["d"] for r in prior)
    return out, max_d


def nba_asof(def_rows, team, tip_ts):
    """Block rate of `team` from games tipped at least 30 minutes before tip_ts."""
    prior = [r for r in def_rows if r["t"] == team and r["ts"] < tip_ts - 1800]
    blk = sum(r["blk"] for r in prior)
    o2 = sum(r["o2pa"] for r in prior)
    return {"n": len(prior), "idx": (blk + NBA_LG * NBA_K) / (o2 + NBA_K)}


def terc(x, lo, hi):
    return 0 if x < lo else (2 if x >= hi else 1)


def tag_leg(leg, feat, max_game_date=None):
    mid = (leg["ask"] + leg["bid"]) / 2.0
    width_c = round((leg["ask"] - leg["bid"]) * 100)
    sport = leg["sport"]
    min_games = NHL_MIN_GAMES if sport == "nhl" else NBA_MIN_GAMES
    lo, hi = (NHL_LO, NHL_HI) if sport == "nhl" else (NBA_LO, NBA_HI)
    tags, t = [], None
    if feat is None or feat["n"] < min_games:
        tags.append("NO_OPP_HISTORY")
    else:
        t = terc(feat["idx"], lo, hi)
        mk, side = leg["market"], leg["side"]
        if sport == "nhl" and mk == "player_points" and side == "no" and mid >= 0.90 and t == 2:
            tags.append("HB_NO90")
        if sport == "nba" and mk == "player_assists" and side == "no" and mid >= 0.90 and width_c <= 5:
            if t == 0:
                tags.append("F521_T1")
            elif t == 2:
                tags.append("F521_T3")
        if (sport == "nba" and side == "yes" and leg.get("protected")
                and mk in ("player_points", "player_threes") and t == 0):
            tags.append("P916_LOWBLK_FLOOR")
    return {
        "schema": SCHEMA, "slate_date": leg["slate_date"], "leg": leg["leg"],
        "sport": sport, "market": leg["market"], "side": leg["side"],
        "threshold": leg.get("threshold"), "tip": leg["tip"],
        "ask": leg["ask"], "bid": leg["bid"], "mid": mid, "width_c": width_c,
        "quote_age_min": round((leg["tip"] - 1800 - leg["quote_ts"]) / 60),
        "team": leg["team"], "opp": leg["opp"],
        "opp_games": None if feat is None else feat["n"],
        "opp_block_idx": None if feat is None else feat["idx"],
        "opp_block_terc": t, "tags": tags,
        "p_use": mid, "action": "annotate_only", "y": None,
        "asof_max_game_date": max_game_date,
    }


def validate(row):
    errs = []
    if row["p_use"] != row["mid"]:
        errs.append("p_use must equal mid")
    if row["action"] != "annotate_only":
        errs.append("action must be annotate_only")
    if (row["opp_block_terc"] is None) != ("NO_OPP_HISTORY" in row["tags"]):
        errs.append("terc null iff NO_OPP_HISTORY")
    if row["asof_max_game_date"] is not None and row["asof_max_game_date"] >= row["slate_date"]:
        errs.append("feature state includes the slate date")
    return errs


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def build(nhl_def, nba_def, legs):
    out, cache = [], {}
    for leg in legs:
        sport = leg["sport"]
        opp = norm_team(leg["opp"], sport)
        if sport == "nhl":
            if leg["slate_date"] not in cache:
                cache[leg["slate_date"]] = nhl_asof(nhl_def, leg["slate_date"])
            state, max_d = cache[leg["slate_date"]]
            row = tag_leg(leg, state.get(opp), max_d)
        elif sport == "nba":
            row = tag_leg(leg, nba_asof(nba_def, opp, leg["tip"]))
        else:
            continue  # core six only; no other sport has a tested tag
        errs = validate(row)
        if errs:
            raise ValueError("%s: %s" % (leg["leg"], "; ".join(errs)))
        out.append(row)
    return out


def selftest():
    nhl_def = []
    for i in range(12):
        day = "2026-11-%02d" % (i + 1)
        nhl_def.append({"d": day, "def": "AAA", "bm": 20, "att": 60})  # blocks a lot
        nhl_def.append({"d": day, "def": "BBB", "bm": 10, "att": 60})  # blocks little
    state, max_d = nhl_asof(nhl_def, "2026-11-13")
    assert max_d == "2026-11-12" and state["AAA"]["n"] == 12
    assert state["AAA"]["idx"] > 1.024 and state["BBB"]["idx"] < 0.979
    same_day, _ = nhl_asof(nhl_def, "2026-11-12")
    assert same_day["AAA"]["n"] == 11  # the slate date's own game is excluded
    leg = {"leg": "X:no", "sport": "nhl", "market": "player_points", "side": "no",
           "threshold": 2, "slate_date": "2026-11-13", "tip": 2000000, "ask": 0.93,
           "bid": 0.91, "quote_ts": 1990000, "team": "BBB", "opp": "AAA"}
    row = build(nhl_def, [], [leg])[0]
    assert row["tags"] == ["HB_NO90"] and row["p_use"] == row["mid"]
    leg2 = dict(leg, opp="BBB", team="AAA")
    assert build(nhl_def, [], [leg2])[0]["tags"] == []
    leg3 = dict(leg, opp="ZZZ")
    assert build(nhl_def, [], [leg3])[0]["tags"] == ["NO_OPP_HISTORY"]
    nba_def = [{"t": "CCC", "ts": 1000 * i, "blk": 2, "o2pa": 50} for i in range(10)]
    f = nba_asof(nba_def, "CCC", 2000000)
    assert f["n"] == 10 and f["idx"] < NBA_LO
    nleg = {"leg": "Y:no", "sport": "nba", "market": "player_assists", "side": "no",
            "threshold": 8, "slate_date": "2026-12-01", "tip": 2000000, "ask": 0.95,
            "bid": 0.93, "quote_ts": 1995000, "team": "DDD", "opp": "CCC"}
    assert build([], nba_def, [nleg])[0]["tags"] == ["F521_T1"]
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--nhl-def")
    ap.add_argument("--nba-def")
    ap.add_argument("--legs")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if not a.legs:
        ap.error("--legs is required")
    nhl_def = read_jsonl(a.nhl_def) if a.nhl_def else []
    nba_def = read_jsonl(a.nba_def) if a.nba_def else []
    for row in build(nhl_def, nba_def, read_jsonl(a.legs)):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
