"""CLA-570: crew-accuracy shadow tagger (BUM cross-sport transfer). NEVER EXECUTED.

Python port of the jq reference programs in README.md. Research/shadow only:
weight is always 0. It never gates, vetoes, resizes or re-ranks a leg.

Stages
  A  summary JSON -> game row {gid, dt, refs, err, ok}   (label from play TEXT;
     ESPN NCAAB type ids 215/216 are swapped)
  B  as-of referee state, shrunk K=30 toward the as-of league overturn share
  C  pregame crew -> centred z (mean/SD over rated games strictly before date)
  D  leg rows, schema cla570.crew_accuracy.leg.v1
Monitor (forward only): pooled 85c+ slope of (hit - mid) on z, game-clustered.
"""
from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone

K_SHRINK = 30.0
TIER_CUT = 0.4307          # standard-normal tercile cut
MIN_PRIOR_GAMES_FOR_SCALE = 30
HOLDOUT_START_PT = "2026-12-27"   # research must not read results on/after this date


def norm_name(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower())


def pt_date(dt_utc: str) -> str:
    t = datetime.strptime(dt_utc.replace("Z", ""), "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    return (t - timedelta(hours=8)).strftime("%Y-%m-%d")


# ---------------- Stage A ----------------
def stage_a(summary: dict) -> dict:
    c = summary["header"]["competitions"][0]
    texts = [p.get("text", "").lower() for p in summary.get("plays", []) or []
             if re.search(r"challenge", p.get("text", "") or "", re.I)]
    return {
        "gid": c["id"],
        "dt": c["date"],
        "refs": [norm_name(o["displayName"]) for o in (summary.get("gameInfo", {}).get("officials") or [])],
        "err": sum(1 for x in texts if "retain" in x),   # call overturned = crew error
        "ok": sum(1 for x in texts if "charged" in x),   # call stood
    }


# ---------------- Stage B + C ----------------
def stage_bc(games: list[dict], min_refs: int = 3) -> list[dict]:
    rows = [dict(g, pd=pt_date(g["dt"]), n=g["err"] + g["ok"]) for g in games]
    rows = [g for g in rows if len(g["refs"]) >= min_refs]
    rows.sort(key=lambda g: g["dt"])
    by_day = defaultdict(list)
    for g in rows:
        by_day[g["pd"]].append(g)
    R: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    E = N = 0.0
    out = []
    for d in sorted(by_day):
        p = E / N if N > 0 else None
        for g in by_day[d]:
            if p is None:
                acc = None
            else:
                shares = [(R[r][0] + K_SHRINK * p) / (R[r][1] + K_SHRINK) for r in g["refs"]]
                acc = p - sum(shares) / len(shares)
            out.append({"gid": g["gid"], "pd": d, "acc": acc, "err": g["err"], "n": g["n"],
                        "nmin": min(R[r][1] for r in g["refs"])})
        for g in by_day[d]:
            E += g["err"]
            N += g["n"]
            for r in g["refs"]:
                R[r][0] += g["err"]
                R[r][1] += g["n"]
    # centre / scale on strictly earlier rated games
    rated = [o for o in out if o["acc"] is not None]
    for o in rated:
        prev = [q["acc"] for q in rated if q["pd"] < o["pd"]]
        if len(prev) >= MIN_PRIOR_GAMES_FOR_SCALE:
            mu = sum(prev) / len(prev)
            sd = math.sqrt(sum((x - mu) ** 2 for x in prev) / (len(prev) - 1))
            o["z"] = (o["acc"] - mu) / sd
        else:
            o["z"] = None
    return out


# ---------------- Stage D ----------------
def tier(z: float) -> str:
    if z < -TIER_CUT:
        return "LOW_ACC"
    if z > TIER_CUT:
        return "HIGH_ACC"
    return "MID_ACC"


def stage_d(legs: list[dict], crew_by_gid: dict[str, dict]) -> list[dict]:
    out = []
    for l in legs:
        g = crew_by_gid.get(l["gid"])
        if g is None or g.get("z") is None:
            flag = "CREW_MISSING"
            z = None
        else:
            flag = None
            z = round(g["z"], 3)
        out.append({
            "schema": "cla570.crew_accuracy.leg.v1",
            "gid": l["gid"], "d": l["d"], "mk": l.get("mk"), "side": l.get("side"),
            "thr": l.get("thr"), "player": l.get("player"),
            "mid": l["mid"], "ask": l.get("ask"), "hit": l.get("hit"),
            "acc_z": z, "nmin": None if g is None else g.get("nmin"),
            "tier": None if z is None else tier(z),
            "shadow_logit_shift": 0.0, "weight": 0,
            "thin_prior": bool(g is not None and g.get("nmin", 0) < 10),
            "flag": flag,
        })
    return out


# ---------------- Forward monitor ----------------
def pooled_slope(rows: list[dict], min_mid: float = 0.85) -> dict:
    """Slope of (hit - mid) on centred z, game-clustered SE. One side per rung:
    the 85c+ filter keeps only the favoured side (CLA-478 two-sided trap)."""
    L = [r for r in rows if r.get("acc_z") is not None and r.get("hit") is not None and r["mid"] >= min_mid]
    if len(L) < 50:
        return {"n": len(L), "b_pp": None}
    mz = sum(r["acc_z"] for r in L) / len(L)
    for r in L:
        r["_zc"] = r["acc_z"] - mz
        r["_r"] = r["hit"] - r["mid"]
    sxx = sum(r["_zc"] ** 2 for r in L)
    b = sum(r["_zc"] * r["_r"] for r in L) / sxx
    cl = defaultdict(float)
    for r in L:
        cl[r["gid"]] += r["_zc"] * (r["_r"] - b * r["_zc"])
    se = math.sqrt(sum(v * v for v in cl.values())) / sxx
    return {"n": len(L), "games": len(cl), "b_pp": 100 * b, "se_pp": 100 * se, "t": b / se}


if __name__ == "__main__":
    import sys
    games = [json.loads(x) for x in open(sys.argv[1])]
    crew = {o["gid"]: o for o in stage_bc(games)}
    legs = [json.loads(x) for x in open(sys.argv[2])]
    rows = stage_d(legs, crew)
    for r in rows:
        print(json.dumps(r))
    print(json.dumps({"monitor": pooled_slope(rows)}), file=sys.stderr)
