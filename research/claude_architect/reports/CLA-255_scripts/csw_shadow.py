#!/usr/bin/env python3
"""CLA-255 prototype: CSW % shadow feed for MLB strikeout legs (catalog item MLB-01).

STATUS: reference port of the jq stages saved beside this file. The research runner refuses
Python, so THIS FILE HAS NEVER BEEN EXECUTED. The jq stages are what produced every number in
the report; `test_csw_shadow.py` asserts this port equals the jq goldens and must pass before use.

Shadow only: nothing here changes a probability, a rung, a stake or a ticket.
Standard library only. Reads JSONL; never opens a database.

Stages
  A  pitch rows            -> pitcher-game counts            (pitch_to_pg)
  B  pitcher-game starts   -> as-of features per start        (asof_features)
  C  as-of row + fit meta  -> shadow row cla255.mlb01.v1      (shadow_row)
  D  shadow row + realized -> post-mortem row cla255.mlb01.pm.v1 (postmortem_row)
"""
import json
import math
import sys
from collections import defaultdict

SCHEMA = "cla255.mlb01.v1"
SCHEMA_LEG = "cla255.mlb01.leg.v1"
SCHEMA_PM = "cla255.mlb01.pm.v1"

# Statcast `description` sets. WH and SW reproduce research/freebuff_runs/fbq529_work/fetch_statcast_agg.py.
SWSTR = {"swinging_strike", "swinging_strike_blocked"}
WH = SWSTR | {"foul_tip", "missed_bunt"}                      # stored "whiff" (foul-tip inclusive)
SW = WH | {"foul", "foul_bunt", "hit_into_play", "bunt_foul_tip"}
AUTO = {"automatic_ball", "automatic_strike"}                # pitch-clock calls: no pitch thrown
K_EV = {"strikeout", "strikeout_double_play"}
BB_EV = {"walk", "intent_walk"}

# Shrinkage weights (pitches, swings, plate appearances) and first-season league constants [P].
M_CSW, M_SW, M_WHIFF, M_K, M_BF = 500.0, 400.0, 150.0, 110.0, 2.0
K0 = {"csw": 0.281, "cs": 0.165, "sw": 0.116, "wsw": 0.25, "k": 0.225, "bf": 22.5}

# Status and flag thresholds (report section 3.4).
THIN_PITCHES = 300
STALE_DAYS = 45
TREND_FLAG = 0.011   # 85th percentile of |csw_trend| in each of 2023-2026 (0.0109 to 0.0118)
SURPRISE_Z = 1.5
SHORT_BF_GAP = 6.0
LONG_BF_GAP = 4.0
RUNGS = list(range(2, 11))
ARMS = ["B0", "A1_csw", "A2_cs_sw", "A3_csw_trend", "A4_whiff", "A5_whiff_csw"]


def r6(x):
    """Round half away from zero at 6 decimals, like jq `(. * 1000000 | round) / 1000000`."""
    v = x * 1000000.0
    return (math.floor(v + 0.5) if v >= 0 else -math.floor(-v + 0.5)) / 1000000.0


def shr(x, n, prior, m):
    return (x + m * prior) / (n + m)


# ----------------------------------------------------------------------------- stage A
def pitch_to_pg(pitches):
    """pitches: dicts with gp, pit, dt, pth, tb, home, away, ab, d (description), ev (events)."""
    groups = defaultdict(list)
    for p in pitches:
        groups[(p["gp"], p["pit"])].append(p)
    rows = []
    for (gp, pit), g in groups.items():
        f = g[0]
        c = lambda pred: sum(1 for x in g if pred(x))
        row = {
            "game_pk": int(gp), "pitcher": int(pit), "game_date": f["dt"], "p_throws": f["pth"],
            "team": f["home"] if f["tb"] == "Top" else f["away"],
            "opp": f["away"] if f["tb"] == "Top" else f["home"],
            "first_ab": min(int(x["ab"]) for x in g),
            "pitches": len(g), "auto": c(lambda x: x["d"] in AUTO),
            "called": c(lambda x: x["d"] == "called_strike"),
            "swstr": c(lambda x: x["d"] == "swinging_strike"),
            "swstr_blocked": c(lambda x: x["d"] == "swinging_strike_blocked"),
            "foul_tip": c(lambda x: x["d"] == "foul_tip"),
            "missed_bunt": c(lambda x: x["d"] == "missed_bunt"),
            "swing": c(lambda x: x["d"] in SW),
            "pa": c(lambda x: x["ev"] != ""),
            "k": c(lambda x: x["ev"] in K_EV), "bb": c(lambda x: x["ev"] in BB_EV),
        }
        row["whiff"] = row["swstr"] + row["swstr_blocked"] + row["foul_tip"] + row["missed_bunt"]
        row["pitches_thrown"] = row["pitches"] - row["auto"]
        row["csw_strict_n"] = row["called"] + row["swstr"] + row["swstr_blocked"]
        row["csw_ft_n"] = row["csw_strict_n"] + row["foul_tip"] + row["missed_bunt"]
        rows.append(row)
    # starter = first pitcher used by each team in each game
    first = {}
    for r in rows:
        k = (r["game_pk"], r["team"])
        if k not in first or r["first_ab"] < first[k][0]:
            first[k] = (r["first_ab"], r["pitcher"])
    for r in rows:
        r["is_starter"] = first[(r["game_pk"], r["team"])][1] == r["pitcher"]
    return rows


# ----------------------------------------------------------------------------- stage B
def _sums(rows):
    s = {"n": len(rows)}
    for k, col in (("p", "pitches"), ("c", "called"), ("w", "whiff"), ("s", "swing"), ("pa", "pa"), ("k", "k")):
        s[k] = sum(r[col] for r in rows)
    return s


def league_by_season(starts):
    by = defaultdict(list)
    for r in starts:
        by[r["season"]].append(r)
    out = {}
    for y, rows in by.items():
        s = _sums(rows)
        out[y] = {"csw": (s["c"] + s["w"]) / s["p"], "cs": s["c"] / s["p"], "sw": s["w"] / s["p"],
                  "wsw": s["w"] / s["s"], "k": s["k"] / s["pa"], "bf": s["pa"] / s["n"], "n": s["n"]}
    return out


def asof_features(pg_rows):
    """One output row per start; every feature uses only this pitcher's starts on EARLIER dates
    and the PREVIOUS season's league rates (constants K0 when no previous season is on file)."""
    # is_start marks the rows that get a feature row (the prediction universe);
    # in_hist marks the rows allowed into the history sums (defaults to is_start).
    allr = [dict(r, season=int(r["game_date"][:4]), in_hist=r.get("in_hist", r.get("is_start", False)))
            for r in pg_rows]
    starts = [r for r in allr if r.get("is_start")]
    lg = league_by_season(starts)
    by_p = defaultdict(list)
    for r in allr:
        if r["in_hist"] or r.get("is_start"):
            by_p[r["pitcher"]].append(r)
    out = []
    for pit, rows in by_p.items():
        rows.sort(key=lambda r: (r["game_date"], r["game_pk"]))
        for i, r in enumerate(rows):
            if not r.get("is_start"):
                continue
            lp = lg.get(r["season"] - 1)
            L = lp or K0
            prior = [x for x in rows[:i] if x["in_hist"] and x["game_date"] < r["game_date"]]   # strict: same-day rows excluded
            C, S, F = _sums(prior), _sums([x for x in prior if x["season"] == r["season"]]), _sums(prior[-5:])
            csw_c = shr(C["c"] + C["w"], C["p"], L["csw"], M_CSW)
            csw_s = shr(S["c"] + S["w"], S["p"], csw_c, M_CSW)
            csw_l5 = shr(F["c"] + F["w"], F["p"], csw_s, M_CSW)
            cs_s = shr(S["c"], S["p"], shr(C["c"], C["p"], L["cs"], M_CSW), M_CSW)
            sw_s = shr(S["w"], S["p"], shr(C["w"], C["p"], L["sw"], M_SW), M_SW)
            wh_s = shr(S["w"], S["s"], shr(C["w"], C["s"], L["wsw"], M_WHIFF), M_WHIFF)
            k_c = shr(C["k"], C["pa"], L["k"], M_K)
            k_s = shr(S["k"], S["pa"], k_c, M_K)
            k_l5 = shr(F["k"], F["pa"], k_s, M_K)
            out.append({
                "game_pk": r["game_pk"], "pitcher": pit, "game_date": r["game_date"], "season": r["season"],
                "n_prior_starts": C["n"], "n_season_starts": S["n"], "pitches_c": C["p"], "pitches_s": S["p"],
                "csw_num_s": S["c"] + S["w"], "cs_num_s": S["c"], "sw_num_s": S["w"],
                "csw_c": r6(csw_c), "csw_s": r6(csw_s), "csw_l5": r6(csw_l5), "csw_trend": r6(csw_l5 - csw_s),
                "cs_s": r6(cs_s), "sw_s": r6(sw_s), "whiff_s": r6(wh_s),
                "k_c": r6(k_c), "k_s": r6(k_s), "k_l5": r6(k_l5),
                "bf_exp": r6((F["pa"] + M_BF * L["bf"]) / (F["n"] + M_BF)),
                "lg_csw_prev": r6(L["csw"]), "lg_prior_src": "prev_season" if lp else "constant",
                "last_prior_date": prior[-1]["game_date"] if prior else None,
                "act_k": r.get("k"), "act_pa": r.get("pa"), "act_pitches": r.get("pitches"),
                "act_csw": r6((r["called"] + r["whiff"]) / r["pitches"]) if r.get("pitches") else None,
            })
    out.sort(key=lambda r: (r["game_date"], r["game_pk"]))
    return out


# ----------------------------------------------------------------------------- stage C
def _z(row, stats):
    f = {"a": math.log(row["k_s"]), "b": math.log(row["bf_exp"]), "c": math.log(row["k_l5"] / row["k_s"]),
         "csw": row["csw_s"], "cs": row["cs_s"], "sw": row["sw_s"], "wh": row["whiff_s"], "tr": row["csw_trend"]}
    return {k: (v - stats[k]["m"]) / stats[k]["s"] for k, v in f.items()}


def _rx(arm, lm, z):
    return [[1, lm], [1, lm, z["csw"]], [1, lm, z["cs"], z["sw"]], [1, lm, z["csw"], z["tr"]],
            [1, lm, z["wh"]], [1, lm, z["wh"], z["csw"]]][arm]


def _days(a, b):
    from datetime import date
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def rung_probs(row, meta):
    """meta: the `.meta` object of a wf_fold_<Y>.json fitted on seasons BEFORE row['season']."""
    z = _z(row, meta["stats"])
    b0 = meta["pois"][0]
    lm = sum(x * b for x, b in zip([1, z["a"], z["b"], z["c"]], b0)) - meta["lm_mean"]
    out = []
    for rg in meta["rungs"]:
        p = []
        for arm in range(6):
            e = sum(x * b for x, b in zip(_rx(arm, lm, z), rg["coef"][arm]))
            p.append(1.0 / (1.0 + math.exp(-e)))
        out.append((rg["r"], p))
    return z, lm, out


def status_and_flags(row, cuts):
    flags = []
    if row["n_prior_starts"] == 0:
        status = "COLD"
    elif row["pitches_c"] < THIN_PITCHES:
        status = "THIN"
    elif row["last_prior_date"] and _days(row["last_prior_date"], row["game_date"]) > STALE_DAYS and row["n_season_starts"] > 0:
        status = "STALE"
    else:
        status = "OK"
    if row["n_season_starts"] == 0:
        flags.append("SEASON_DEBUT")
    if row["lg_prior_src"] == "constant":
        flags.append("LEAGUE_PRIOR_CONSTANT")
    if status in ("OK", "STALE"):
        if row["csw_s"] >= cuts["csw_hi"]:
            flags.append("CSW_HIGH")
        elif row["csw_s"] <= cuts["csw_lo"]:
            flags.append("CSW_LOW")
        if row["csw_trend"] >= TREND_FLAG:
            flags.append("CSW_TREND_UP")
        elif row["csw_trend"] <= -TREND_FLAG:
            flags.append("CSW_TREND_DOWN")
        if row["cs_s"] / row["csw_s"] >= cuts["cs_share_hi"]:
            flags.append("CS_RELIANT")
    return status, flags


def leg_class(k, p_yes):
    if p_yes >= 0.90:
        return "floor"
    if p_yes <= 0.10:
        return "ceiling"
    return "right_tail" if k >= 8 else "mid"


def band(p_side):
    return "98+" if p_side >= 0.98 else "95-98" if p_side >= 0.95 else "90-95" if p_side >= 0.90 else "under90"


def shadow_row(row, meta, cuts, generated_at_utc, first_pitch_utc=None, ids=None):
    status, flags = status_and_flags(row, cuts)
    z, lm, rp = rung_probs(row, meta)
    rungs = []
    for k, p in rp:
        side_p = max(p[0], 1 - p[0])
        rungs.append({"k": k, "dabble_line": k - 0.5, "p_yes_b0": round(p[0], 5), "p_yes_csw": round(p[1], 5),
                      "p_no_b0": round(1 - p[0], 5), "move_pp": round(100 * (p[1] - p[0]), 3),
                      "class": leg_class(k, p[0]), "band": band(side_p)})
    tercile = "high" if row["csw_s"] >= cuts["csw_hi"] else "low" if row["csw_s"] <= cuts["csw_lo"] else "mid"
    out = {"schema": SCHEMA, "sport": "MLB", "generated_at_utc": generated_at_utc, "first_pitch_utc": first_pitch_utc,
           "slate_date": row["game_date"], "game_pk": row["game_pk"], "pitcher_id": row["pitcher"],
           "status": status, "flags": flags, "csw_def": "foul_tip_incl",
           "state_cutoff": row["game_date"], "last_prior_date": row["last_prior_date"],
           "n_prior_starts": row["n_prior_starts"], "n_season_starts": row["n_season_starts"],
           "inv": {"pitches_c": row["pitches_c"], "pitches_s": row["pitches_s"], "csw_num_s": row["csw_num_s"],
                   "cs_num_s": row["cs_num_s"], "sw_num_s": row["sw_num_s"]},
           "f": {k: row[k] for k in ("csw_c", "csw_s", "csw_l5", "csw_trend", "cs_s", "sw_s", "whiff_s",
                                      "k_c", "k_s", "k_l5", "bf_exp", "lg_csw_prev")},
           "csw_z": round(z["csw"], 4), "csw_tercile": tercile, "fit_fold": meta["fold"],
           "markets": {"strikeouts": {"exp_k_b0": round(math.exp(lm + meta["lm_mean"]), 4), "rungs": rungs}},
           "prot_required_on_yes": True, "applied": False, "weight": 0, "stake_usd_change": 0}
    if ids:
        out.update(ids)
    if first_pitch_utc and generated_at_utc >= first_pitch_utc:
        out["status"] = "LEAK_GUARD"
    return out


# ----------------------------------------------------------------------------- stage D
def postmortem_row(shadow, realized, k, side, result=None):
    """realized: a pitcher-game count row (stage A output or a pg row). side: 'yes' or 'no'."""
    f = shadow["f"]
    n = realized["pitches"]
    act = (realized["called"] + realized["whiff"]) / n
    se = math.sqrt(f["csw_s"] * (1 - f["csw_s"]) / n)
    zs = (act - f["csw_s"]) / se
    hit = (realized["k"] >= k) if side == "yes" else (realized["k"] < k)
    bf_gap = realized["pa"] - f["bf_exp"]
    if hit:
        tag = "HIT"
    elif side == "yes":
        tag = ("SHORT_OUTING" if bf_gap <= -SHORT_BF_GAP else "CSW_COLLAPSE" if zs <= -SURPRISE_Z
               else "CSW_HELD_K_SHORT" if zs >= 0 else "ORDINARY_MISS")
    else:
        tag = ("LONG_OUTING" if bf_gap >= LONG_BF_GAP else "CSW_SPIKE" if zs >= SURPRISE_Z else "ORDINARY_MISS")
    return {"schema": SCHEMA_PM, "slate_date": shadow["slate_date"], "game_pk": shadow["game_pk"],
            "pitcher_id": shadow["pitcher_id"], "k": k, "side": side, "recount_hit": hit,
            "grade_agrees": (None if result is None else (result == hit)),
            "act_k": realized["k"], "act_pa": realized["pa"], "act_pitches": n, "act_csw": r6(act),
            "csw_s": f["csw_s"], "csw_surprise_z": round(zs, 3), "bf_exp": f["bf_exp"], "bf_gap": round(bf_gap, 2),
            "tag": tag, "csw_tercile": shadow["csw_tercile"], "flags": shadow["flags"], "status": shadow["status"]}


# ----------------------------------------------------------------------------- CLI
def _read(path):
    with open(path) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def main(argv):
    if len(argv) >= 3 and argv[1] == "asof":
        for r in asof_features(_read(argv[2])):
            print(json.dumps(r))
        return 0
    if len(argv) >= 3 and argv[1] == "pg":
        for r in pitch_to_pg(_read(argv[2])):
            print(json.dumps(r))
        return 0
    print("usage: csw_shadow.py asof <starts.jsonl> | pg <pitches.jsonl>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
