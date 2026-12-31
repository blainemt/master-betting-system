#!/usr/bin/env python3
"""GB200-009 R1: freeze refill rules on discovery, then score holdout once.

Discovery only for selection. Holdout = is_holdout == 1 (placed_date >= 2026-12-28).
"""
import json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_refill1_nhl_band_situations_work")


def load():
    d = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
    d = d[(d.sport == "nhl") & (d.price >= 0.80) & (d.price < 0.95)].copy()
    d["mp"] = d["cal_p"].fillna(d["model_p"])
    d["y"] = d["hit"].astype(float) - d["price"].astype(float)
    d["mtype2"] = d["mtype2"].fillna(d["mtype"]).astype(str)
    et = pd.to_datetime(d["start"], utc=True, errors="coerce").dt.tz_convert(ZoneInfo("America/New_York"))
    d["start_hour"] = et.dt.hour
    d["weekend"] = et.dt.dayofweek >= 5
    return d


def cluster_stats(g):
    n = len(g)
    if n == 0:
        return dict(n=0, hits=0, hit=None, price=None, edge=None, se=None, p2=None, games=0)
    edge = float(g["y"].mean())
    grp = g.groupby("game_key")["y"].agg(["sum", "count"])
    m = len(grp)
    if m < 2:
        se = np.nan; p2 = np.nan
    else:
        resid = grp["sum"].values - grp["count"].values * edge
        se = float(math.sqrt((m / (m - 1)) * np.sum(resid ** 2) / (n ** 2)))
        p2 = (0.0 if abs(edge) > 0 else 1.0) if se == 0 else float(2 * stats.t.sf(abs(edge / se), df=m - 1))
    return dict(n=n, hits=int(g["hit"].sum()), hit=round(float(g["hit"].mean()), 4),
                price=round(float(g["price"].mean()), 4), edge=round(edge, 4),
                se=round(se, 4) if se == se else None,
                p2=round(p2, 4) if p2 == p2 else None, games=int(g["game_key"].nunique()))


def date_p(g):
    if len(g) == 0 or g["placed_date"].nunique() < 2:
        return None
    edge = float(g["y"].mean())
    grp = g.groupby("placed_date")["y"].agg(["sum", "count"])
    m = len(grp)
    resid = grp["sum"].values - grp["count"].values * edge
    se = math.sqrt(max((m / (m - 1)) * np.sum(resid ** 2) / (len(g) ** 2), 1e-18))
    return round(float(2 * stats.t.sf(abs(edge / se), df=m - 1)), 4)


RULES = [
    ("keep_price91c", "keep", "refill new: exact price 91c",
     "price 0.90-0.92 exact tick 91c",
     lambda x: x["price"].round(2) == 0.91),
    ("keep_price91c_pts_no", "keep", "refill new: 91c player points NO",
     "price=91c AND market=prop_pts AND side=no",
     lambda x: (x["price"].round(2) == 0.91) & (x["mtype2"] == "prop_pts") & (x["side"] == "no")),
    ("keep_n1_band83_86", "keep", "refill new: n_tickets=1 in 83-86c band",
     "n_tickets=1 AND price 0.83-0.86",
     lambda x: (x["n_tickets"] == 1) & (x["price"] >= 0.83) & (x["price"] < 0.86)),
    ("keep_start20_21_away", "keep", "refill new: ET start 20-21h away team",
     "start hour ET 20-21 AND home_away=away",
     lambda x: x["start_hour"].isin([20, 21]) & (x["home_away"] == "away")),
    ("keep_weekend_band86_89", "keep", "refill new: weekend 86-89c (date-concentrated)",
     "weekend AND price 0.86-0.89",
     lambda x: x["weekend"] & (x["price"] >= 0.86) & (x["price"] < 0.89)),
    ("keep_n23_model90_95", "keep", "refill new: n_tickets 2-3 & model 90-95 (eq-contaminated)",
     "n_tickets 2-3 AND mp 0.90-0.95",
     lambda x: x["n_tickets"].isin([2, 3]) & (x["mp"] >= 0.90) & (x["mp"] < 0.95)),
    ("keep_prop_pts_band83_86", "keep", "prior GB200-009 candidate (re-scored)",
     "market=prop_pts AND price 0.83-0.86",
     lambda x: (x["mtype2"] == "prop_pts") & (x["price"] >= 0.83) & (x["price"] < 0.86)),
    ("avoid_start20_21_home", "avoid", "refill uncorrected avoid (NOT BH)",
     "start hour ET 20-21 AND home_away=home",
     lambda x: x["start_hour"].isin([20, 21]) & (x["home_away"] == "home")),
]

d = load()
disc = d[d.is_holdout == 0].copy()
dates = sorted(disc.placed_date.unique())
c1 = dates[len(dates) // 3]
c2 = dates[(2 * len(dates)) // 3]
disc["fold"] = np.where(disc.placed_date < c1, "F1", np.where(disc.placed_date < c2, "F2", "F3"))

# discovery-only red-team interaction checks
disc_checks = {}
m_n1 = (disc.n_tickets == 1) & (disc.price >= 0.83) & (disc.price < 0.86)
k = (disc.mtype2 == "prop_pts") & (disc.price >= 0.83) & (disc.price < 0.86)
disc_checks["prop_pts_band83_86_n1"] = cluster_stats(disc[k & (disc.n_tickets == 1)])
disc_checks["prop_pts_band83_86_n_gt1"] = cluster_stats(disc[k & (disc.n_tickets > 1)])
disc_checks["n1_all_bands"] = cluster_stats(disc[disc.n_tickets == 1])
disc_checks["n1_not_band83_86"] = cluster_stats(disc[(disc.n_tickets == 1) & ~((disc.price >= 0.83) & (disc.price < 0.86))])
m_s = disc.start_hour.isin([20, 21]) & (disc.home_away == "away")
disc_checks["start20_21_away_prop_pts"] = cluster_stats(disc[m_s & (disc.mtype2 == "prop_pts")])
disc_checks["start20_21_away_not_pts"] = cluster_stats(disc[m_s & (disc.mtype2 != "prop_pts")])
disc_checks["start20_21_away_side_no"] = cluster_stats(disc[m_s & (disc.side == "no")])
disc_checks["start20_21_away_side_yes"] = cluster_stats(disc[m_s & (disc.side == "yes")])

frozen = {"study": "GB200-009-R1", "sport": "nhl", "band": "[0.80,0.95)",
          "frozen_at": "2026-12-30", "selection": "discovery only (is_holdout==0)",
          "n_rules": len(RULES), "fold_cuts": {"F1_end_before": str(c1), "F2_end_before": str(c2)},
          "discovery_interaction_checks": disc_checks, "rules": []}
for key, direction, origin, text, fn in RULES:
    g = disc[fn(disc).values]
    st = cluster_stats(g)
    fedges = {}
    valid = []
    for f in ["F1", "F2", "F3"]:
        gg = g[g["fold"] == f]
        fedges[f] = {"n": int(len(gg)), "edge": round(float(gg["y"].mean()), 4) if len(gg) else None}
        if len(gg) >= 10:
            valid.append(fedges[f]["edge"])
    sign = 1 if st["edge"] > 0 else -1
    same = int(sum((1 if e > 0 else -1) == sign for e in valid))
    stable = bool(len(valid) >= 2 and same == len(valid) and min(abs(e) for e in valid) >= 0.005)
    frozen["rules"].append({"key": key, "direction": direction, "origin": origin, "text": text,
                            "discovery": st, "discovery_date_p": date_p(g), "folds": fedges,
                            "folds_valid": len(valid), "folds_same_sign": same, "fold_stable": stable})
(WORK / "frozen_refill_rules.json").write_text(json.dumps(frozen, indent=1, default=str))
print("FROZEN REFILL RULES WRITTEN:", len(frozen["rules"]))

# ---- SINGLE holdout scoring pass ----
hold = d[d.is_holdout == 1].copy()
out = {"study": "GB200-009-R1", "holdout_rows": int(len(hold)),
       "holdout_games": int(hold.game_key.nunique()),
       "holdout_dates": sorted(map(str, hold.placed_date.unique())),
       "baseline_holdout": cluster_stats(hold), "rules": []}
for r in frozen["rules"]:
    fn = dict((k, f) for k, _, _, _, f in RULES)[r["key"]]
    g_h = hold[fn(hold).values]
    hst = cluster_stats(g_h)
    d_st = r["discovery"]
    holds = hst["n"] >= 10 and hst["games"] >= 3
    same_sign = bool(holds and hst["edge"] is not None and np.sign(hst["edge"]) == np.sign(d_st["edge"]))
    discovery_ok = bool(r["fold_stable"] and d_st["p2"] is not None and d_st["p2"] < 0.05)
    if not holds:
        verdict = "INCONCLUSIVE"
    elif discovery_ok and same_sign:
        verdict = "CONFIRMED"
    else:
        verdict = "NOT CONFIRMED"
    out["rules"].append({**r, "holdout": hst, "verdict": verdict})
(WORK / "holdout_refill_eval.json").write_text(json.dumps(out, indent=1, default=str))
print("HOLDOUT rows", out["holdout_rows"], "games", out["holdout_games"], "baseline", out["baseline_holdout"])
for r in out["rules"]:
    d_ = r["discovery"]; h_ = r["holdout"]
    print(r["key"], "disc", d_["n"], d_["hit"], d_["price"], d_["edge"], "p", d_["p2"],
          "hold", h_["n"], h_["hit"], h_["price"], h_["edge"], "games", h_["games"], "->", r["verdict"])
print("interaction checks:", {k: (v["n"], v["hit"], v["price"], v["edge"], v["p2"]) for k, v in disc_checks.items()})
