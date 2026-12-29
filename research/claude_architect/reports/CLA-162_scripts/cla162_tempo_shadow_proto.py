#!/usr/bin/env python3
"""CLA-162 prototype: as-of NCAAB suppression features and the steal-rate shadow flag.

NOT EXECUTED. Python is refused in the research runner, so this file has never run.
First test before any use:  python3 cla162_tempo_shadow_proto.py --selftest
It must print "selftest ok".

Research only. Reads JSONL, writes JSONL. No database, no network, no orders.

Input  (--games): one JSON object per finished Division I game, any order:
    {"id", "dayn" (integer Eastern date), "hi", "ai",
     "aph", "apa"  mean offensive possession length in seconds, home and away,
     "ph", "pa"    possessions, "slh", "sla" steals, "tvh", "tva" turnovers}
Input  (--slate): one JSON object per upcoming game:
    {"id", "dayn", "hi", "ai", "close_total" (optional), "legs": [ {...} ] (optional)}
Output (--out): one shadow row per slate game (schema cla162.tempo_shadow.v1).
"""
import argparse
import json
import sys
from collections import defaultdict

SCHEMA = "cla162.tempo_shadow.v1"
RIDGE_APL = 3.0          # games of prior on the possession-length effects
PRIOR_POSS = 700.0       # possessions of prior on the steal rates
MIN_PRIOR_GAMES = 4      # both teams need this many earlier games
SX_CUT = 0.10333         # 67th percentile of expected steal rate before 2026-12-03
FLAG_MIN_DIST = 15.0     # YES Over rung at least this far below the close
FLAG_MAX_DIST = 25.0     # and closer than this (no effect was measured beyond)


def build_state(games, before_dayn):
    """State from games strictly before `before_dayn`. Never pass same-date games."""
    logs = defaultdict(list)
    s_apl = n_apl = s_stl = s_poss = 0.0
    for g in games:
        if g["dayn"] >= before_dayn:
            continue
        logs[g["hi"]].append({"o": g["ai"], "ao": g["aph"], "ad": g["apa"],
                              "sf": g["slh"], "sa": g["sla"], "p": g["ph"], "op": g["pa"]})
        logs[g["ai"]].append({"o": g["hi"], "ao": g["apa"], "ad": g["aph"],
                              "sf": g["sla"], "sa": g["slh"], "p": g["pa"], "op": g["ph"]})
        s_apl += g["aph"] + g["apa"]
        n_apl += 2
        s_stl += g["slh"] + g["sla"]
        s_poss += g["ph"] + g["pa"]
    mu_a = s_apl / n_apl if n_apl else 16.5
    mu_s = s_stl / s_poss if s_poss else 0.095
    off, dfn = defaultdict(float), defaultdict(float)
    for _ in range(8):  # Gauss-Seidel sweeps; converges in a handful
        for team, rows in logs.items():
            n = len(rows)
            off[team] = sum(r["ao"] - mu_a - dfn[r["o"]] for r in rows) / (n + RIDGE_APL)
            dfn[team] = sum(r["ad"] - mu_a - off[r["o"]] for r in rows) / (n + RIDGE_APL)
    stf, sta = {}, {}
    for team, rows in logs.items():
        stf[team] = (sum(r["sf"] for r in rows) + mu_s * PRIOR_POSS) / (sum(r["op"] for r in rows) + PRIOR_POSS)
        sta[team] = (sum(r["sa"] for r in rows) + mu_s * PRIOR_POSS) / (sum(r["p"] for r in rows) + PRIOR_POSS)
    return {"mu_a": mu_a, "mu_s": mu_s, "off": off, "dfn": dfn, "stf": stf, "sta": sta,
            "n": {t: len(r) for t, r in logs.items()}}


def shadow_row(slate_game, st, asof_utc):
    h, a = slate_game["hi"], slate_game["ai"]
    nh, na = st["n"].get(h, 0), st["n"].get(a, 0)
    ok = nh >= MIN_PRIOR_GAMES and na >= MIN_PRIOR_GAMES
    mu_s = st["mu_s"]
    sx = (st["stf"].get(h, mu_s) + st["sta"].get(a, mu_s)
          + st["stf"].get(a, mu_s) + st["sta"].get(h, mu_s)) / 2.0 - mu_s
    row = {
        "schema": SCHEMA, "asof_utc": asof_utc, "sport": "ncaab",
        "event_id": slate_game["id"], "home_id": h, "away_id": a,
        "n_prior_home": nh, "n_prior_away": na, "features_ok": ok,
        "apl_league": st["mu_a"],
        "apl_off_home": st["off"].get(h, 0.0), "apl_def_home": st["dfn"].get(h, 0.0),
        "apl_off_away": st["off"].get(a, 0.0), "apl_def_away": st["dfn"].get(a, 0.0),
        "exp_apl_home": st["mu_a"] + st["off"].get(h, 0.0) + st["dfn"].get(a, 0.0),
        "exp_apl_away": st["mu_a"] + st["off"].get(a, 0.0) + st["dfn"].get(h, 0.0),
        "def_suppression_sum": st["dfn"].get(h, 0.0) + st["dfn"].get(a, 0.0),
        "exp_steal_rate": sx, "steal_cut": SX_CUT,
        "steal_under_flag": bool(ok and sx >= SX_CUT),
        "close_total": slate_game.get("close_total"),
        "action": "shadow_only", "legs": [],
    }
    for leg in slate_game.get("legs", []):
        dist = None
        if row["close_total"] is not None and leg.get("rung") is not None:
            dist = row["close_total"] - leg["rung"] if leg.get("side") == "yes" else leg["rung"] - row["close_total"]
        would_veto = bool(row["steal_under_flag"] and leg.get("side") == "yes"
                          and dist is not None and FLAG_MIN_DIST <= dist < FLAG_MAX_DIST)
        row["legs"].append({**leg, "dist_from_close": dist, "would_veto": would_veto,
                            "veto_reason": "steal_under_flag" if would_veto else None})
    return row


def selftest():
    games = []
    for d in range(10):  # team A is stripped often, B and C are not
        games.append({"id": f"g{d}a", "dayn": d, "hi": "A", "ai": "B", "aph": 15.0, "apa": 18.0,
                      "ph": 70, "pa": 70, "slh": 4, "sla": 12, "tvh": 16, "tva": 9})
        games.append({"id": f"g{d}b", "dayn": d, "hi": "B", "ai": "C", "aph": 18.0, "apa": 17.0,
                      "ph": 66, "pa": 66, "slh": 6, "sla": 6, "tvh": 10, "tva": 10})
        games.append({"id": f"g{d}c", "dayn": d, "hi": "C", "ai": "A", "aph": 17.0, "apa": 15.0,
                      "ph": 68, "pa": 68, "slh": 11, "sla": 5, "tvh": 9, "tva": 15})
    st = build_state(games, before_dayn=10)
    assert st["n"]["A"] == 20 and st["n"]["B"] == 20
    assert st["sta"]["A"] > st["sta"]["B"], "A is the team that gets stripped"
    assert st["off"]["A"] < st["off"]["B"], "A plays faster on offence"
    # as-of property: changing a game on the prediction date must not move the state
    later = games + [{"id": "x", "dayn": 10, "hi": "A", "ai": "B", "aph": 30.0, "apa": 30.0,
                      "ph": 50, "pa": 50, "slh": 0, "sla": 30, "tvh": 30, "tva": 0}]
    st2 = build_state(later, before_dayn=10)
    assert abs(st2["sta"]["A"] - st["sta"]["A"]) < 1e-12
    assert abs(st2["dfn"]["B"] - st["dfn"]["B"]) < 1e-12
    slate = {"id": "n1", "dayn": 10, "hi": "A", "ai": "C", "close_total": 150.5,
             "legs": [{"ticker": "T-130", "side": "yes", "rung": 130.5, "ask": 0.92},
                      {"ticker": "T-120", "side": "yes", "rung": 120.5, "ask": 0.97},
                      {"ticker": "T-170", "side": "no", "rung": 170.5, "ask": 0.92}]}
    row = shadow_row(slate, st, "2026-12-27T00:00:00Z")
    assert row["features_ok"] and row["action"] == "shadow_only"
    if row["steal_under_flag"]:
        assert row["legs"][0]["would_veto"] is True      # 20 points below the close
        assert row["legs"][1]["would_veto"] is False     # 30 points below: outside the band
        assert row["legs"][2]["would_veto"] is False     # NO side is never vetoed
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--games")
    ap.add_argument("--slate")
    ap.add_argument("--out")
    ap.add_argument("--asof-utc", default="")
    args = ap.parse_args()
    if args.selftest:
        selftest()
        return 0
    if not (args.games and args.slate and args.out):
        ap.error("--games, --slate and --out are required unless --selftest")
    with open(args.games) as fh:
        games = [json.loads(line) for line in fh if line.strip()]
    with open(args.slate) as fh:
        slate = [json.loads(line) for line in fh if line.strip()]
    with open(args.out, "w") as out:
        for sg in slate:
            st = build_state(games, before_dayn=sg["dayn"])
            out.write(json.dumps(shadow_row(sg, st, args.asof_utc)) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
