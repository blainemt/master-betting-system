#!/usr/bin/env python3
"""CLA-922 NHL referee whistle rater: Python port of stage_04_r922.jq.

UNEXECUTED. python3 needed approval in the research runner on 2026-12-30, so
this file has never been run, including its --selftest. The jq stage is the
reference; check parity against r922.jsonl before trusting any number from
this port.

Shadow and research only. Reads one JSONL file, writes JSON lines to stdout.
Opens no database, places no bets, changes no leg probability.

Usage:
    python3 cla922_nhl_ref_whistle.py in922.jsonl > r922_py.jsonl
    python3 cla922_nhl_ref_whistle.py --selftest
"""
import json
import math
import sys
from collections import defaultdict
from itertools import groupby

K_REF = 100.0      # referee shrink
K_TEAM = 8.0       # team shrink
M0 = 30.0          # league prior weight (games of last season's mean)
CARRY = 0.6        # season carry on referee sums and counts
MIN_GAMES = 10     # every referee needs this many prior games
MIN_MOMENTS = 100  # rated games before season moments replace last season's


def _moments(m):
    mu = m["s"] / m["n"]
    return {"mu": mu, "sd": math.sqrt(m["ss"] / m["n"] - mu * mu)}


def _msel(m, mp):
    return _moments(m) if m["n"] >= MIN_MOMENTS else mp


def _z(v, ms):
    if v is None or ms is None:
        return None
    return (v - ms["mu"]) / ms["sd"]


def _outcomes(g):
    if g.get("ppo_h") is None or g.get("ppo_a") is None:
        return None, None
    mins = 63.0 if g.get("ot") else 60.0
    return (g["ppo_h"] + g["ppo_a"]) * 60.0 / mins, g["ppo_h"] - g["ppo_a"]


def rate(games):
    """Return one output row per input game, scored strictly as-of its date."""
    rows = []
    for g in games:
        g = dict(g)
        g["y"], g["t"] = _outcomes(g)
        rows.append(g)
    rows.sort(key=lambda r: (r["d"], r["gid"]))

    L = {"n": 0.0, "s": 0.0}
    LT = {"n": 0.0, "s": 0.0}
    T = defaultdict(lambda: {"n": 0.0, "s": 0.0})
    N = defaultdict(lambda: {"n": 0.0, "s": 0.0})
    R = defaultdict(lambda: {"n": 0.0, "s": 0.0})
    Q = defaultdict(lambda: {"n": 0.0, "s": 0.0})
    P = PT = None
    M = {"n": 0, "s": 0.0, "ss": 0.0}
    M2 = {"n": 0, "s": 0.0, "ss": 0.0}
    MP = MP2 = None
    cur = None
    out = []

    for _, grp in groupby(rows, key=lambda r: r["d"]):
        grp = list(grp)
        season = grp[0]["s"]
        if cur is not None and cur != season:
            P, PT = L["s"] / L["n"], LT["s"] / LT["n"]
            L, LT = {"n": 0.0, "s": 0.0}, {"n": 0.0, "s": 0.0}
            T.clear()
            N.clear()
            MP, M = _msel(M, MP), {"n": 0, "s": 0.0, "ss": 0.0}
            MP2, M2 = _msel(M2, MP2), {"n": 0, "s": 0.0, "ss": 0.0}
            for tab in (R, Q):
                for v in tab.values():
                    v["n"] *= CARRY
                    v["s"] *= CARRY
        cur = season
        ms, ms2 = _msel(M, MP), _msel(M2, MP2)
        scored = [r for r in grp if r["y"] is not None]

        def league(acc, prior, field):
            if prior is None:
                if acc["n"] > 0:
                    return acc["s"] / acc["n"]
                return sum(r[field] for r in scored) / len(scored)
            return (acc["s"] + M0 * prior) / (acc["n"] + M0)

        lg, lt = league(L, P, "y"), league(LT, PT, "t")

        def team(tab, k):
            if k is None or k not in tab:
                return 0.0
            return tab[k]["s"] / (tab[k]["n"] + K_TEAM)

        def crew(refs):
            if not refs or len(refs) < 2:
                return None
            rr = [R[x] if x in R else {"n": 0.0, "s": 0.0} for x in refs]
            qq = [Q[x] if x in Q else {"n": 0.0, "s": 0.0} for x in refs]
            return {"idx": sum(v["s"] / (v["n"] + K_REF) for v in rr),
                    "tix": sum(v["s"] / (v["n"] + K_REF) for v in qq),
                    "nmin": min(v["n"] for v in rr)}

        # Score every game of the date from the state before the date.
        pend = []
        for g in grp:
            th, ta = team(T, g.get("h2")), team(T, g.get("a2"))
            nh, na = team(N, g.get("h2")), team(N, g.get("a2"))
            rec, pre = crew(g.get("refs")), crew(g.get("pre"))
            use = pre if pre is not None else rec
            has_y = g["y"] is not None
            row = dict(g)
            row.update({
                "lg": lg, "lt": lt, "th": th, "ta": ta, "nh": nh, "na": na,
                "zr": _z(rec["idx"], ms) if rec else None,
                "ztr": _z(rec["tix"], ms2) if rec else None,
                "nr": rec["nmin"] if rec else None,
                "idxr": rec["idx"] if rec else None,
                "usrc": "pre" if pre else ("rec" if rec else None),
                "idxu": use["idx"] if use else None,
                "tixu": use["tix"] if use else None,
                "zu": _z(use["idx"], ms) if use else None,
                "ztu": _z(use["tix"], ms2) if use else None,
                "nu": use["nmin"] if use else None,
                "same": (None if g.get("pre") is None or len(g.get("refs") or []) < 2
                         else sorted(g["pre"]) == sorted(g["refs"])),
                "zmu": ms["mu"] if ms else None,
                "zsd": ms["sd"] if ms else None,
                "e_w": (g["y"] - lg - th - ta) if has_y else None,
                "e_t": (g["t"] - lt - nh + na) if has_y else None,
            })
            pend.append((g, rec, row))

        # Then update the state with the date's outcomes.
        for g, rec, row in pend:
            out.append(row)
            if g["y"] is None:
                continue
            dl, dt = g["y"] - lg, g["t"] - lt
            L["n"] += 1
            L["s"] += g["y"]
            LT["n"] += 1
            LT["s"] += g["t"]
            if g.get("h2") is not None:
                for k in (g["h2"], g["a2"]):
                    T[k]["n"] += 1
                    T[k]["s"] += dl
                N[g["h2"]]["n"] += 1
                N[g["h2"]]["s"] += dt
                N[g["a2"]]["n"] += 1
                N[g["a2"]]["s"] -= dt
            if rec is not None:
                for x in g["refs"]:
                    R[x]["n"] += 1
                    R[x]["s"] += row["e_w"]
                    Q[x]["n"] += 1
                    Q[x]["s"] += row["e_t"]
                if rec["nmin"] >= MIN_GAMES:
                    M["n"] += 1
                    M["s"] += rec["idx"]
                    M["ss"] += rec["idx"] ** 2
                    M2["n"] += 1
                    M2["s"] += rec["tix"]
                    M2["ss"] += rec["tix"] ** 2
    return out


def bucket(row):
    if row.get("nu") is None or row["nu"] < MIN_GAMES or row.get("zu") is None:
        return "UNRATED"
    if row["zu"] >= 1:
        return "HIGH"
    if row["zu"] < -1:
        return "LOW"
    return "MID"


def _selftest():
    def g(gid, d, s, refs, h, a, pre=None):
        return {"gid": gid, "d": d, "s": s, "h2": "AA", "a2": "BB", "refs": refs,
                "pre": pre, "ppo_h": h, "ppo_a": a, "ot": False}

    games = [
        g("1", "2025-10-01", 2025, ["x", "y"], 4, 4),
        g("2", "2025-10-01", 2025, ["x", "w"], 1, 1),   # same date as game 1
        g("3", "2025-10-02", 2025, ["x", "y"], 3, 2),
        g("4", "2026-10-01", 2026, ["x", "y"], 3, 3),   # new season
        {"gid": "5", "d": "2026-10-02", "s": 2026, "h2": "AA", "a2": "BB", "refs": [],
         "pre": ["x", "y"], "ppo_h": None, "ppo_a": None, "ot": False},
    ]
    out = {r["gid"]: r for r in rate(games)}
    assert out["1"]["idxr"] == 0 and out["2"]["idxr"] == 0, "same-date games must not see each other"
    assert out["1"]["nr"] == 0 and out["3"]["nr"] == 1, "x and y each have one prior game at game 3"
    assert abs(out["4"]["nr"] - 2 * CARRY) < 1e-9, "counts carry into a new season at 0.6"
    assert out["5"]["usrc"] == "pre" and out["5"]["e_w"] is None, "pregame-only row is scored, not learned from"
    assert bucket(out["5"]) == "UNRATED"
    assert out["1"]["zu"] is None, "no z before moments exist"
    print("selftest ok")


def main(argv):
    if len(argv) == 2 and argv[1] == "--selftest":
        _selftest()
        return 0
    if len(argv) != 2:
        print(__doc__)
        return 2
    with open(argv[1], encoding="utf-8") as fh:
        games = [json.loads(line) for line in fh if line.strip()]
    for row in rate(games):
        row["bucket"] = bucket(row)
        sys.stdout.write(json.dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
