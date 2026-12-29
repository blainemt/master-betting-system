"""CLA-791 prototype: TOI-weighted NHL absence tagger + rolling-origin walk-forward evaluator.

NOT EXECUTED in the CLA-791 run (python3 needs approval in the parallel-worker runner).
Every number in the report came from inline jq; this file mirrors those programs.
Run first with:  python3 -I /workspace/master-betting/research/claude_architect/reports/CLA-791_scripts/wf_791.py --selftest

Research only. Reads JSON/JSONL extracts. Never opens SQLite. Never writes outside CLA-791_scripts/.
"""
import json, math, sys
from collections import defaultdict

HOLDOUT_FIRST_DATE = "2026-12-27"   # nothing on or after this date may be read for scoring
CLIP_LO, CLIP_HI = 0.50, 0.995
SHRINK_K = 30                       # games; offset = r * G / (G + K)
OFF_CAP = 0.05
THRESHOLDS = [25.0, 27.5, 30.0, 32.5, 35.0]   # NCAAB absent-regular mpg grid (in-fold selection)


def clip(p):
    return min(CLIP_HI, max(CLIP_LO, p))


# ---------- NHL absence features (nhl_tg.jsonl rows: one per team-game, player TOI) ----------
def nhl_absences(team_games):
    """team_games: list of {gid,d,ko,t,opp,gf,ga,pl:[{k,pos,toi,pts}]}. Returns rows with abs list.
    Regular = in >= 3 of the team's last 5 prior games. Top = top-6 F or top-4 D by prior mean TOI.
    Absent = regular not in this game's skater list. Uses prior games only (look-ahead safe)."""
    hist = defaultdict(list)
    out = []
    for r in sorted(team_games, key=lambda x: x["ko"]):
        assert r["d"] < HOLDOUT_FIRST_DATE
        l5 = hist[r["t"]][-5:]
        agg = defaultdict(list)
        for g in l5:
            for p in g["pl"]:
                agg[p["k"]].append(p)
        reg = [{"k": k, "pos": v[0]["pos"], "toi": sum(x["toi"] for x in v) / len(v),
                "ppg": sum(x["pts"] for x in v) / len(v)} for k, v in agg.items() if len(v) >= 3]
        top = {x["k"] for x in sorted([x for x in reg if x["pos"] == "F"], key=lambda x: -x["toi"])[:6]}
        top |= {x["k"] for x in sorted([x for x in reg if x["pos"] == "D"], key=lambda x: -x["toi"])[:4]}
        now = {p["k"] for p in r["pl"]}
        absn = [dict(x, top=x["k"] in top) for x in reg if x["k"] not in now] if len(l5) >= 3 else []
        out.append({k: r[k] for k in ("gid", "d", "ko", "t", "opp", "gf", "ga")} |
                   {"nprior": len(l5), "nreg": len(reg), "abs": absn})
        hist[r["t"]].append(r)
    return out


# ---------- generic rolling-origin walk-forward ----------
def cluster_stats(legs, err):
    n = len(legs)
    by = defaultdict(list)
    for l in legs:
        by[l["g"]].append(err(l))
    G = len(by)
    if n < 5 or G < 2:
        return {"n": n, "g": G, "r": 0.0, "t": 0.0}
    r = sum(sum(v) for v in by.values()) / n
    ss = sum((sum(e - r for e in v)) ** 2 for v in by.values())
    se = math.sqrt(ss * G / (G - 1)) / n
    return {"n": n, "g": G, "r": r, "t": r / se if se > 0 else 0.0}


def offset(s):
    if s["g"] < 2:
        return 0.0
    return max(-OFF_CAP, min(OFF_CAP, s["r"] * s["g"] / (s["g"] + SHRINK_K)))


def walk_forward(legs, flag, direction=lambda l: 1, warmup_dates=3):
    """legs: dicts with d, g, y, m. flag(l) -> bool. direction(l) -> +1/-1 (tilt sign per leg).
    For each test date D (after warmup), the offset is estimated on legs with d < D only."""
    dates = sorted({l["d"] for l in legs})
    out = []
    for D in dates[warmup_dates:]:
        prior = [l for l in legs if l["d"] < D and flag(l)]
        s = cluster_stats(prior, lambda l: (l["y"] - l["m"]) * direction(l))
        off = offset(s)
        for l in legs:
            if l["d"] != D:
                continue
            p = clip(l["m"] + off * direction(l)) if flag(l) else l["m"]
            out.append(dict(l, p_adj=p, off=off))
    return out


def score(rows, pk="p_adj"):
    n = len(rows)
    if not n:
        return {"n": 0}
    bm = sum((r["y"] - r["m"]) ** 2 for r in rows) / n
    ba = sum((r["y"] - r[pk]) ** 2 for r in rows) / n
    ll = lambda y, p: -math.log(p if y == 1 else 1 - p)
    by = defaultdict(list)
    for r in rows:
        by[r["g"]].append((r["y"] - r[pk]) ** 2 - (r["y"] - r["m"]) ** 2)
    G = len(by)
    db = (ba - bm)
    ss = sum((sum(e - db for e in v)) ** 2 for v in by.values())
    se = math.sqrt(ss * G / (G - 1)) / n if G > 1 else 0.0
    return {"n": n, "g": G, "hit": sum(r["y"] for r in rows) / n, "mid": sum(r["m"] for r in rows) / n,
            "brier_mid": bm, "brier_adj": ba, "dB_t": (-db / se) if se > 0 else None,
            "ll_mid": sum(ll(r["y"], r["m"]) for r in rows) / n,
            "ll_adj": sum(ll(r["y"], r[pk]) for r in rows) / n}


# ---------- shadow row (extends CLA-752 section 7) ----------
def shadow_row(leg, team_abs, opp_abs):
    tops = [a for a in team_abs.get("abs", []) if a["top"]]
    otops = [a for a in opp_abs.get("abs", []) if a["top"]]
    return {
        "ticker": leg["l"], "sport": "nhl", "side": leg["sd"], "mid": leg["m"],
        "route": "oracle_only",                      # no stamped NHL lineup feed on disk
        "nhl_top_abs_own": len(tops), "nhl_top_abs_opp": len(otops),
        "nhl_abs_toi_own_min": round(sum(a["toi"] for a in team_abs.get("abs", [])) / 60, 1),
        "s791_flags": [f for f, on in (("NHL_OWN_TOP_ABS", bool(tops)), ("NHL_OPP_TOP_ABS", bool(otops))) if on],
        "prod_decision": "UNCHANGED",
    }


def _selftest():
    legs = [{"d": f"2026-12-0{i}", "g": f"g{i}{j}", "y": 1, "m": 0.9, "f": j == 0} for i in range(1, 7) for j in range(3)]
    wf = walk_forward(legs, lambda l: l["f"])
    assert all(r["d"] >= "2026-12-04" for r in wf)
    assert all(r["p_adj"] <= CLIP_HI for r in wf)
    assert abs(offset({"g": 30, "r": 0.04}) - 0.02) < 1e-9
    assert offset({"g": 1000, "r": 0.5}) == OFF_CAP
    tg = [{"gid": i, "d": f"2026-11-{10+i}", "ko": i, "t": "BOS", "opp": "X", "gf": 3, "ga": 2,
           "pl": [{"k": "BOSAPLAYER", "pos": "F", "toi": 1200, "pts": 1}] if i < 4 else []} for i in range(5)]
    ab = nhl_absences(tg)
    assert ab[4]["abs"] and ab[4]["abs"][0]["top"]
    print("selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        _selftest()
