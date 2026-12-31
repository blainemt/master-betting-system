"""CLA-905 shadow prototype: opponent offensive-rebound rate annotation and T1' ledger.

UNEXECUTED in the research runner (python3 needs approval there). Run `--selftest` first.

Research / shadow only. Reads JSONL files, writes JSONL rows with action LOG_ONLY.
Never opens a database, never calls Kalshi, never blocks or resizes a leg.

Inputs
  --pg     stage-A player-game rows (g, slate, t, opp, c{...}) for the current season
  --legs   candidate legs JSONL: ticker, side, slate, team, opp, mid, ask, bid
  --out    shadow rows, schema cla905.nba02.wf4.v1
  --graded (optional) graded shadow rows to summarise for the T1' forward test
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict

SCHEMA = "cla905.nba02.wf4.v1"
CRASH_CUT = 0.2936   # frozen in CLA-139 section 8.2
SOFT_CUT = 0.2560
MIN_TEAM_GAMES = 5
SHIFT = 0.30         # box-sized logit shift, fixed before forward data
T1_START = "2026-12-25"  # legs on later slates count
KT = {"GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "UTAH": "UTA", "WSH": "WAS"}
OFF = ("o3", "oj", "op", "ob", "of", "ou")
DEF = ("d3", "dj", "dp", "db", "df", "du")


def kt(code: str) -> str:
    return KT.get(code, code)


def logit(p: float) -> float:
    p = min(max(p, 0.005), 0.995)
    return math.log(p / (1.0 - p))


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def opp_orb_asof(pg_rows, slate: str) -> dict:
    """Team -> (opp_orb, games) from games on slates strictly before `slate`."""
    off = defaultdict(int)      # team offensive rebounds
    opp_def = defaultdict(int)  # defensive rebounds of the team's opponents
    games = defaultdict(set)
    for r in pg_rows:
        if r["slate"] >= slate:
            continue
        c = r.get("c") or {}
        t, o = kt(r["t"]), kt(r["opp"])
        off[t] += sum(c.get(k, 0) for k in OFF)
        opp_def[o] += sum(c.get(k, 0) for k in DEF)
        games[t].add(r["g"])
    out = {}
    for t in games:
        den = off[t] + opp_def[t]
        if len(games[t]) >= MIN_TEAM_GAMES and den > 0:
            out[t] = (off[t] / den, len(games[t]))
    return out


def shadow_row(leg: dict, orb_table: dict) -> dict:
    orb, n_games = orb_table.get(leg["opp"], (None, 0))
    crash = orb is not None and orb >= CRASH_CUT
    soft = orb is not None and orb < SOFT_CUT
    mid = leg.get("mid")
    width_c = None
    if leg.get("ask") is not None and leg.get("bid"):
        width_c = round((leg["ask"] - leg["bid"]) * 100)
    p_shadow = mid
    if mid is not None and leg["side"] == "yes" and crash:
        p_shadow = sigmoid(logit(mid) - SHIFT)
    return {
        "schema": SCHEMA, "slate": leg["slate"], "ticker": leg["ticker"], "side": leg["side"],
        "team": leg["team"], "opp": leg["opp"], "opp_orb": orb, "opp_games": n_games,
        "flag_opp_crash": crash, "flag_opp_soft": soft,
        "mid": mid, "ask": leg.get("ask"), "width_c": width_c, "shadow_p_opp": p_shadow,
        "t1_eligible": bool(leg["side"] == "yes" and width_c is not None and width_c < 5
                            and leg["slate"] > T1_START),
        "action": "LOG_ONLY", "result": None,
    }


def t1_summary(graded) -> dict:
    """Game-clustered paired Brier difference (shadow minus mid) on eligible graded legs."""
    rows = [r for r in graded if r.get("t1_eligible") and r.get("result") in (0, 1)
            and r.get("mid") is not None]
    if not rows:
        return {"n": 0}
    d = [(r["result"] - r["shadow_p_opp"]) ** 2 - (r["result"] - r["mid"]) ** 2 for r in rows]
    mean = sum(d) / len(d)
    by_game = defaultdict(float)
    for r, x in zip(rows, d):
        by_game[r["ticker"].split("-")[1]] += x - mean
    se = math.sqrt(sum(v * v for v in by_game.values())) / len(d)
    flagged = [r for r in rows if r["flag_opp_crash"]]
    rest = [r for r in rows if not r["flag_opp_crash"]]

    def gap(xs):
        return sum(r["result"] - r["mid"] for r in xs) / len(xs) if xs else None

    return {
        "n": len(rows), "n_flagged": len(flagged), "slates": len({r["slate"] for r in rows}),
        "flagged_opponents": len({r["opp"] for r in flagged}),
        "brier_diff": mean, "se": se, "t": (mean / se if se > 0 else None),
        "gap_flagged": gap(flagged), "gap_rest": gap(rest),
        "promote_candidate": bool(len(flagged) >= 300 and se > 0 and mean / se <= -3.0),
    }


def selftest() -> None:
    pg = []
    for i in range(6):
        pg.append({"g": f"g{i}", "slate": f"2026-11-0{i + 1}", "t": "NY", "opp": "BOS",
                   "c": {"o3": 3, "d3": 7}})
        pg.append({"g": f"g{i}", "slate": f"2026-11-0{i + 1}", "t": "BOS", "opp": "NY",
                   "c": {"op": 1, "dp": 9}})
    tab = opp_orb_asof(pg, "2026-11-07")
    assert abs(tab["NYK"][0] - 18 / (18 + 54)) < 1e-9 and tab["NYK"][1] == 6
    assert abs(tab["BOS"][0] - 6 / (6 + 42)) < 1e-9
    assert "NYK" not in opp_orb_asof(pg, "2026-11-05")  # only 4 earlier games
    leg = {"ticker": "KXNBAREB-26DEC28NYKBOS-BOSJTATUM0-6", "side": "yes", "slate": "2026-12-28",
           "team": "BOS", "opp": "NYK", "mid": 0.92, "ask": 0.93, "bid": 0.91}
    row = shadow_row(leg, {"NYK": (0.30, 20)})
    assert row["flag_opp_crash"] and row["t1_eligible"] and row["action"] == "LOG_ONLY"
    assert abs(row["shadow_p_opp"] - sigmoid(logit(0.92) - 0.30)) < 1e-12
    assert shadow_row(leg, {})["shadow_p_opp"] == 0.92
    print("selftest ok")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pg")
    ap.add_argument("--legs")
    ap.add_argument("--out")
    ap.add_argument("--graded")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return
    if a.graded:
        with open(a.graded) as f:
            print(json.dumps(t1_summary([json.loads(x) for x in f if x.strip()])))
        return
    with open(a.pg) as f:
        pg = [json.loads(x) for x in f if x.strip()]
    with open(a.legs) as f:
        legs = [json.loads(x) for x in f if x.strip()]
    tables = {}
    with open(a.out, "w") as out:
        for leg in legs:
            if leg["slate"] not in tables:
                tables[leg["slate"]] = opp_orb_asof(pg, leg["slate"])
            out.write(json.dumps(shadow_row(leg, tables[leg["slate"]])) + "\n")


if __name__ == "__main__":
    main()
