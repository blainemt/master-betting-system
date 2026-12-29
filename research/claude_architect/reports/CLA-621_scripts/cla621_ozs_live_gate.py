#!/usr/bin/env python3
"""CLA-621 prototype: NHL offensive-zone-start (NHL-09) live / sharp / news annotator.

RESEARCH ONLY. Shadow annotation; it never blocks, boosts, places, or sends RFQs.
Stdlib only. NEVER EXECUTED in the authoring runner (python3 refused); jq results in
CLA-621_scripts/res_*.json are the reference. Run `--selftest` before trusting it.

Inputs (all JSONL, read-only):
  --legs     candidate legs: {leg_id, ticker, side, market, sport, player_id, team, opp,
              pos, ask, bid, tip_utc, early_mid (first mid inside T-6h, optional)}
  --state    zone state rows: {player_id, i30, tier, state_date} and
              {team, toz, n_games, state_date}  (CLA-247 state247_<cutoff>.jsonl layout)
  --news     fresh absences: {team, player_id, status, ts_utc}  (optional)
  --live     intermission rows: {game_id, team, period_end, oz_es, dz_es, own_goals,
              opp_goals, ts_utc}  (optional; ESPN Face Off plays, see README)
Output: one JSON line per leg, schema cla621.nhl09.live.v1 (see report section 9).
"""
import argparse
import datetime as dt
import json
import sys

SCHEMA = "cla621.nhl09.live.v1"
TIER_CUTS = (-0.0332, 0.0574)       # CLA-157 cuts learned before Dec 3 (player-games)
STATE_MAX_AGE_D = 3                 # zone state older than this -> STALE_STATE
QUOTE_MAX_AGE_MIN = 120             # CLA-607 re-quote gate (last quote > 2 h before tip)
BOOK_MAX_AGE_MIN = 10               # Odds API snapshot age for steam reads
MOVE_C = 0.02                       # 2c move threshold (CLA-614)
EDGE_MIN = 0.03                     # team zone-share edge for W3 (CLA-342)
DZ_HEAVY = -3                       # centre o - d draws through P2 (L621-1 watch)


def tier(i30):
    if i30 is None:
        return None
    return 0 if i30 < TIER_CUTS[0] else (1 if i30 < TIER_CUTS[1] else 2)


def parse_ts(s):
    if s is None:
        return None
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def load(path):
    if not path:
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def annotate(leg, pstate, tstate, news, live, now):
    """Return one shadow row. Verdict is always ANNOTATE_ONLY in this brief."""
    out = {"schema": SCHEMA, "leg_id": leg.get("leg_id"), "ticker": leg.get("ticker"),
           "side": leg.get("side"), "market": leg.get("market"), "flags": [],
           "verdict": "ANNOTATE_ONLY", "p_adj": None}
    if leg.get("sport") != "nhl":
        out["flags"].append("OUT_OF_SCOPE")
        return out
    ask, bid = leg.get("ask"), leg.get("bid")
    mid = (ask + bid) / 2 if ask is not None and bid is not None else None
    out["mid"] = mid
    out["p_leg"] = mid                       # mid is the leg probability (CLA-274)
    # --- placement-class guards (standing orders) ---
    if leg.get("market", "").startswith("player") and leg.get("side") == "yes" \
            and not str(leg.get("ticker", "")).split("-")[0].endswith("PROT"):
        out["flags"].append("BLOCK_YES_NOT_PROT")        # no NHL *PROT series exists
    if leg.get("market", "").startswith("player") and leg.get("side") == "no":
        out["flags"].append("BLOCK_PLAYER_NO_CEILING")   # standing order
    # --- pre-game zone state + staleness ---
    ps = pstate.get(leg.get("player_id"))
    tip = parse_ts(leg.get("tip_utc"))
    if ps is None:
        out["flags"].append("NO_ZONE_STATE")
    else:
        out["zi"] = ps.get("i30")
        out["zt"] = ps.get("tier", tier(ps.get("i30")))
        age = (tip.date() - dt.date.fromisoformat(ps["state_date"])).days if tip else None
        out["state_age_d"] = age
        if age is None or age > STATE_MAX_AGE_D:
            out["flags"].append("STALE_STATE")
    ts, to = tstate.get(leg.get("team")), tstate.get(leg.get("opp"))
    if ts and to and ts.get("n_games", 0) >= 5 and to.get("n_games", 0) >= 5:
        out["team_edge"] = ts["toz"] - to["toz"]
        if abs(out["team_edge"]) >= EDGE_MIN and leg.get("market", "").startswith("game"):
            out["flags"].append("W3_EDGE_SIDE_LOG")
    # --- steam (Kalshi early vs late mid; book move if supplied) ---
    em = leg.get("early_mid")
    if em is not None and mid is not None:
        out["move_c"] = round(mid - em, 4)
        if out["move_c"] >= MOVE_C:
            out["flags"].append("S614_UP_MOVE_WATCH")
        if out["move_c"] <= -MOVE_C and out.get("zt") == 0 and leg.get("side") == "no":
            out["flags"].append("W621_S1_LOWTIER_NO_DOWNMOVE")
    qa = leg.get("quote_age_min")
    if qa is not None and qa > QUOTE_MAX_AGE_MIN:
        out["flags"].append("REQUOTE_STALE_QUOTE")
    ba = leg.get("book_age_min")
    if ba is not None and ba > BOOK_MAX_AGE_MIN:
        out["flags"].append("BOOK_SNAPSHOT_STALE")
    # --- news: fresh absence of a team top-2 OZ forward ---
    outs = [n for n in news if n.get("team") == leg.get("team") and n.get("status") in ("OUT", "SCRATCH")
            and n.get("player_id") != leg.get("player_id")
            and (tip is None or parse_ts(n["ts_utc"]) <= tip)]
    top2 = sorted([p for p in pstate.values() if p.get("team") == leg.get("team") and p.get("pos") == "F"
                   and p.get("g", 0) >= 10], key=lambda p: -(p.get("i30") or 0))[:2]
    top2_ids = {p["player_id"] for p in top2}
    if any(n["player_id"] in top2_ids for n in outs):
        out["flags"].append("N621_TOP_OZ_FWD_OUT")
        if out.get("zt") == 0:
            out["flags"].append("N621_LOWTIER_TEAMMATE_WATCH")
    # --- live intermission state (annotation only; live re-price = score/time/strength) ---
    lv = [r for r in live if r.get("team") == leg.get("team") and (now is None or parse_ts(r["ts_utc"]) <= now)]
    if lv:
        last = max(lv, key=lambda r: r["period_end"])
        o, d = last["oz_es"], last["dz_es"]
        out["live_osh"] = o / (o + d) if (o + d) else None
        out["live_period"] = last["period_end"]
        if leg.get("pos") == "C" and last["period_end"] == 2 and leg.get("centre_o_minus_d") is not None \
                and leg["centre_o_minus_d"] <= DZ_HEAVY:
            out["flags"].append("L621_DZ_HEAVY_CENTRE_WATCH")
    return out


def selftest():
    ps = {"p1": {"player_id": "p1", "team": "BOS", "pos": "F", "g": 20, "i30": -0.10, "state_date": "2026-12-20"},
          "p2": {"player_id": "p2", "team": "BOS", "pos": "F", "g": 20, "i30": 0.20, "state_date": "2026-12-20"},
          "p3": {"player_id": "p3", "team": "BOS", "pos": "F", "g": 20, "i30": 0.10, "state_date": "2026-12-20"}}
    ts = {"BOS": {"toz": 0.55, "n_games": 30}, "NYR": {"toz": 0.49, "n_games": 30}}
    leg = {"leg_id": "x", "ticker": "KXNHLPTS-26DEC22BOSNYR-BOSP1-2", "side": "no", "market": "player_points",
           "sport": "nhl", "player_id": "p1", "team": "BOS", "opp": "NYR", "pos": "F", "ask": 0.91, "bid": 0.89,
           "early_mid": 0.92, "tip_utc": "2026-12-23T00:00:00Z", "quote_age_min": 30}
    news = [{"team": "BOS", "player_id": "p2", "status": "OUT", "ts_utc": "2026-12-22T20:00:00Z"}]
    r = annotate(leg, ps, ts, news, [], None)
    assert r["verdict"] == "ANNOTATE_ONLY"
    assert "BLOCK_PLAYER_NO_CEILING" in r["flags"]
    assert "W621_S1_LOWTIER_NO_DOWNMOVE" in r["flags"], r["flags"]
    assert "N621_TOP_OZ_FWD_OUT" in r["flags"] and "N621_LOWTIER_TEAMMATE_WATCH" in r["flags"]
    assert "STALE_STATE" not in r["flags"]
    leg2 = dict(leg, tip_utc="2026-12-30T00:00:00Z")
    assert "STALE_STATE" in annotate(leg2, ps, ts, [], [], None)["flags"]
    assert annotate(dict(leg, sport="nba"), ps, ts, [], [], None)["flags"] == ["OUT_OF_SCOPE"]
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legs"); ap.add_argument("--state"); ap.add_argument("--news")
    ap.add_argument("--live"); ap.add_argument("--now"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest(); return
    st = load(a.state)
    pstate = {r["player_id"]: r for r in st if "player_id" in r}
    tstate = {r["team"]: r for r in st if "toz" in r}
    now = parse_ts(a.now) if a.now else None
    for leg in load(a.legs):
        sys.stdout.write(json.dumps(annotate(leg, pstate, tstate, load(a.news), load(a.live), now)) + "\n")


if __name__ == "__main__":
    main()
