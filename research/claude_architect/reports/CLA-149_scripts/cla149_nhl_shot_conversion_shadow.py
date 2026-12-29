#!/usr/bin/env python3
"""CLA-149 shadow prototype: NHL shot-attempt decomposition and conversion flags.

STATUS: prototype only. It was NOT executed in the research runner (Python was
refused there); every number in the CLA-149 report came from inline jq. Run
`python3 cla149_nhl_shot_conversion_shadow.py --selftest` before any use.

It never opens a database, never places an order and never writes outside the
path given with --out. Inputs are NHL play-by-play JSON files (one per game) and
the production prediction JSON for the slate.

What it emits (one JSON line per skater on the slate, see SHADOW_SCHEMA):
  * as-of attempt rate, blocked share, missed share, conversion ratio `cr`
  * opponent block index `rb`
  * decomposition mean `lam_dec` and a 50/50 blend pmf with the production pmf
  * shadow flags: LOWCONV_CEILING (NO-ceiling caution), HICONV_FLOOR (1+ floor)
  * a conversion-corrected production pmf (tilt), shadow only
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

# ---- constants fixed by the CLA-149 walk-forward (do not tune on test data) --
POS_PRIOR = {  # 2025-26 MoneyPuck position means (known before 2026-27 began)
    "F": {"sog": 1.685, "att": 3.301, "blk": 0.2205, "mis": 0.2690},
    "D": {"sog": 1.273, "att": 3.113, "blk": 0.365, "mis": 0.2261},
}
K_ATT = 8        # shrinkage games for the attempt rate (chosen in 4 of 4 folds)
K_SOG = 15       # shrinkage games for the rolling SOG baseline (4 of 4 folds)
K_BLK = 400      # shrinkage attempts, blocked share (3 of 4 folds; other = prior only)
K_MIS = 800      # shrinkage attempts, missed share
K_FLAG_BLK = 150  # lighter shrinkage used only for the flag ratio `cr`
K_FLAG_MIS = 300
K_OPP = 600      # shrinkage attempts for the opponent block index
ETA_OPP = 1.0    # elasticity of the blocked share to the opponent index (4 of 4 folds)
NB_SIZE = 15.0   # negative-binomial size for SOG counts
CR_LOW = 0.986   # fold-1 tercile cuts of cr among players with baseline mean >= 1.0
CR_HIGH = 1.030
FLOOR_MIN_MEAN = 2.4   # HICONV_FLOOR applies only at or above this baseline mean
TILT_BETA = -0.60      # d log(SOG mean) / d log(cr) on top of production (shadow)
MIN_TEAM_GAMES = 10


def strictly_prior(games, slate_date):
    """Keep games dated strictly before the slate date (same-day games excluded)."""
    return [g for g in games if g["date"] < slate_date]


def extract_game(pbp: dict) -> dict:
    """Per-skater SOG / missed / blocked counts for one play-by-play file.

    Blocked attempts are credited to details.shootingPlayerId and to the
    shooter's roster team (the event owner can be the blocking team).
    Shootout plays (periodType == "SO") are excluded.
    """
    team_of, pos_of = {}, {}
    for r in pbp.get("rosterSpots", []):
        if r.get("positionCode") == "G":
            continue
        team_of[r["playerId"]] = r["teamId"]
        pos_of[r["playerId"]] = "D" if r.get("positionCode") == "D" else "F"
    counts = defaultdict(lambda: {"s": 0, "m": 0, "b": 0})
    for p in pbp.get("plays", []):
        if p.get("periodDescriptor", {}).get("periodType") == "SO":
            continue
        kind = p.get("typeDescKey")
        det = p.get("details", {})
        if kind in ("shot-on-goal", "goal"):
            pid = det.get("shootingPlayerId") or det.get("scoringPlayerId")
            key = "s"
        elif kind == "missed-shot":
            pid, key = det.get("shootingPlayerId"), "m"
        elif kind == "blocked-shot":
            pid, key = det.get("shootingPlayerId"), "b"
        else:
            continue
        if pid in team_of:
            counts[pid][key] += 1
    return {
        "id": pbp["id"], "date": pbp["gameDate"],
        "home": pbp["homeTeam"]["id"], "away": pbp["awayTeam"]["id"],
        "skaters": {pid: {"team": team_of[pid], "pos": pos_of[pid], **counts[pid]}
                    for pid in team_of},
    }


def asof_state(games, slate_date):
    """Cumulative player, team and league counts from strictly earlier dates."""
    pl = defaultdict(lambda: {"n": 0, "s": 0, "m": 0, "b": 0})
    tm = defaultdict(lambda: {"n": 0, "sa": 0, "ma": 0, "ba": 0})
    lg = {"s": 0, "m": 0, "b": 0}
    for g in strictly_prior(games, slate_date):
        side = {g["home"]: {"s": 0, "m": 0, "b": 0}, g["away"]: {"s": 0, "m": 0, "b": 0}}
        for pid, r in g["skaters"].items():
            c = pl[pid]
            c["n"] += 1
            for k in ("s", "m", "b"):
                c[k] += r[k]
                side[r["team"]][k] += r[k]
                lg[k] += r[k]
        for me, opp in ((g["home"], g["away"]), (g["away"], g["home"])):
            t = tm[me]
            t["n"] += 1
            t["sa"] += side[opp]["s"]
            t["ma"] += side[opp]["m"]
            t["ba"] += side[opp]["b"]   # opponent attempts this team blocked
    return pl, tm, lg


def features(pid, pos, opp_team, pl, tm, lg, prior_season=None):
    """As-of decomposition features for one skater. prior_season: dict with
    gp, s, m, b, att from the completed previous season, or None."""
    pp = POS_PRIOR[pos]
    c = pl.get(pid, {"n": 0, "s": 0, "m": 0, "b": 0})
    mp = prior_season or {"gp": 0, "s": 0, "m": 0, "b": 0, "att": 0}
    att = c["s"] + c["m"] + c["b"]
    r0 = (mp["s"] + 20 * pp["sog"]) / (mp["gp"] + 20)
    a0 = (mp["att"] + 20 * pp["att"]) / (mp["gp"] + 20)
    b0 = (mp["b"] + 150 * pp["blk"]) / (mp["att"] + 150)
    m0 = (mp["m"] + 300 * pp["mis"]) / (mp["att"] + 300)
    lam_base = (K_SOG * r0 + c["s"]) / (K_SOG + c["n"])
    att_rate = (K_ATT * a0 + att) / (K_ATT + c["n"])
    blk = (K_BLK * b0 + c["b"]) / (K_BLK + att)
    mis = (K_MIS * m0 + c["m"]) / (K_MIS + att)
    lg_att = lg["s"] + lg["m"] + lg["b"]
    lg_blk = lg["b"] / lg_att if lg_att else 0.267
    o = tm.get(opp_team)
    rb = 1.0
    if o:
        faced = o["sa"] + o["ma"] + o["ba"]
        rb = ((o["ba"] + K_OPP * lg_blk) / (faced + K_OPP)) / lg_blk
    lam_dec = max(0.02, att_rate * (1 - blk * rb ** ETA_OPP - mis))
    blk_f = (K_FLAG_BLK * b0 + c["b"]) / (K_FLAG_BLK + att)
    mis_f = (K_FLAG_MIS * m0 + c["m"]) / (K_FLAG_MIS + att)
    cr = (1 - blk_f - mis_f) / (1 - pp["blk"] - pp["mis"])
    return {"n_games": c["n"], "attempts_asof": att, "att_rate": att_rate,
            "blk_share": blk, "mis_share": mis, "cr": cr, "rb": rb,
            "lam_base": lam_base, "lam_dec": lam_dec}


def nb_pmf(mean, size, n):
    q0, q1 = size / (size + mean), mean / (size + mean)
    p, out = q0 ** size, []
    for x in range(n):
        out.append(p)
        p *= (x + size) / (x + 1) * q1
    return out


def blend(prod_pmf, lam_dec):
    nb = nb_pmf(lam_dec, NB_SIZE, len(prod_pmf))
    return [0.5 * a + 0.5 * b for a, b in zip(prod_pmf, nb)]


def tilt(prod_pmf, cr, beta=TILT_BETA):
    f = math.exp(beta * math.log(cr))
    w = [p * f ** x for x, p in enumerate(prod_pmf)]
    z = sum(w)
    return [v / z for v in w]


def tightest_legs(pmf, floor=0.90):
    """Highest YES rung and lowest NO rung whose probability is >= floor."""
    cdf, acc = [], 0.0
    for p in pmf:
        acc += p
        cdf.append(acc)
    yes = max((k for k in range(1, len(cdf)) if 1 - cdf[k - 1] >= floor), default=None)
    no = min((k for k in range(1, len(cdf)) if cdf[k - 1] >= floor), default=None)
    return ({"rung": yes, "p": 1 - cdf[yes - 1]} if yes else None,
            {"rung": no, "p": cdf[no - 1]} if no else None)


def flags(feat):
    out = []
    if feat["cr"] < CR_LOW:
        out.append("LOWCONV_CEILING")   # SOG NO ceilings ran 1.5 pp under production
    if feat["cr"] > CR_HIGH and feat["lam_base"] >= FLOOR_MIN_MEAN:
        out.append("HICONV_FLOOR")      # 1+ SOG floors ran 2.5 pp over production
    return out


SHADOW_SCHEMA = {
    "slate_date": "YYYY-MM-DD", "game_id": "int", "player_id": "int", "pos": "F|D",
    "features_asof": "last game date used (strictly before slate_date)",
    "n_games": "int", "attempts_asof": "int", "att_rate": "float",
    "blk_share": "float", "mis_share": "float", "cr": "float", "rb": "float",
    "lam_base": "float", "lam_dec": "float", "prod_mean": "float",
    "pmf_prod": "[float]", "pmf_blend": "[float]", "pmf_tilt": "[float]",
    "yes_floor_prod": "{rung,p}|null", "no_ceiling_prod": "{rung,p}|null",
    "yes_floor_blend": "{rung,p}|null", "no_ceiling_blend": "{rung,p}|null",
    "flags": "[LOWCONV_CEILING|HICONV_FLOOR]",
    "model_version": "cla149_v0", "shadow_only": True,
    "outcome_sog": "int|null (filled by the grader)",
}


def shadow_row(slate_date, game_id, pid, pos, feat, prod_pmf, last_date):
    b = blend(prod_pmf, feat["lam_dec"])
    t = tilt(prod_pmf, feat["cr"])
    yp, np_ = tightest_legs(prod_pmf)
    yb, nb_ = tightest_legs(b)
    return {"slate_date": slate_date, "game_id": game_id, "player_id": pid, "pos": pos,
            "features_asof": last_date, **feat,
            "prod_mean": sum(x * p for x, p in enumerate(prod_pmf)),
            "pmf_prod": prod_pmf, "pmf_blend": b, "pmf_tilt": t,
            "yes_floor_prod": yp, "no_ceiling_prod": np_,
            "yes_floor_blend": yb, "no_ceiling_blend": nb_,
            "flags": flags(feat), "model_version": "cla149_v0", "shadow_only": True,
            "outcome_sog": None}


def selftest():
    pm = nb_pmf(2.0, NB_SIZE, 40)
    assert abs(sum(pm) - 1) < 1e-9
    assert abs(sum(x * p for x, p in enumerate(pm)) - 2.0) < 1e-6
    g = {"id": 1, "date": "2026-10-01", "home": 10, "away": 20, "skaters": {
        1: {"team": 10, "pos": "F", "s": 3, "m": 1, "b": 1},
        2: {"team": 20, "pos": "D", "s": 1, "m": 0, "b": 3}}}
    pl, tm, lg = asof_state([g], "2026-10-01")
    assert not pl and not tm, "same-day game leaked into the as-of state"
    pl, tm, lg = asof_state([g], "2026-10-02")
    assert pl[1]["s"] == 3 and tm[10]["ba"] == 3 and tm[20]["ba"] == 1
    f = features(1, "F", 20, pl, tm, lg)
    assert f["lam_dec"] > 0 and 0.8 < f["cr"] < 1.2 and 0.8 < f["rb"] < 1.2
    row = shadow_row("2026-10-02", 2, 1, "F", f, nb_pmf(1.7, NB_SIZE, 12), "2026-10-01")
    assert abs(sum(row["pmf_tilt"]) - 1) < 1e-9 and row["shadow_only"] is True
    assert set(row) == set(SHADOW_SCHEMA), set(row) ^ set(SHADOW_SCHEMA)
    lo = dict(f, cr=0.95)
    hi = dict(f, cr=1.05, lam_base=2.6)
    assert flags(lo) == ["LOWCONV_CEILING"] and flags(hi) == ["HICONV_FLOOR"]
    print("selftest ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--pbp-dir", type=Path, help="directory of play-by-play JSON files")
    ap.add_argument("--predictions", type=Path, help="production nhl_<date>.json")
    ap.add_argument("--slate-date")
    ap.add_argument("--out", type=Path, help="shadow JSONL to write")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return 0
    if not (a.pbp_dir and a.predictions and a.slate_date and a.out):
        ap.error("need --pbp-dir, --predictions, --slate-date and --out")
    games = [extract_game(json.loads(p.read_text())) for p in sorted(a.pbp_dir.glob("*.json"))]
    prior = strictly_prior(games, a.slate_date)
    last_date = max((g["date"] for g in prior), default=None)
    pl, tm, lg = asof_state(games, a.slate_date)
    preds = json.loads(a.predictions.read_text())
    rows = preds.get("players", preds) if isinstance(preds, dict) else preds
    n = 0
    with a.out.open("w") as fh:
        for r in rows:
            # Field names below must be checked against the live prediction file
            # before first use; the research join used athlete_id + event_id.
            pmf = r.get("sog_pmf")
            if not pmf or r.get("opp_team_id") is None:
                continue
            pos = "D" if r.get("pos") == "D" else "F"
            feat = features(r["athlete_id"], pos, r["opp_team_id"], pl, tm, lg,
                            r.get("prior_season"))
            fh.write(json.dumps(shadow_row(a.slate_date, r["event_id"], r["athlete_id"],
                                           pos, feat, pmf, last_date)) + "\n")
            n += 1
    print(f"wrote {n} shadow rows to {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
