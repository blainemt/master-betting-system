#!/usr/bin/env python3
"""GB200-009 R2: freeze refill-pass-2 rules on discovery, then score holdout once.

Discovery = is_holdout == 0. Holdout = is_holdout == 1 (placed_date >= 2026-12-28).
Rules are defined from discovery-only scan/red-team outputs; holdout is read once here.
"""
import json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_refill2_nhl_band_situations_work")


def load():
    full = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
    full["start_et"] = pd.to_datetime(full["start"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ZoneInfo("America/New_York"))
    nhl_full = full[full.sport == "nhl"].copy()
    slate_games = nhl_full.groupby(nhl_full["start_et"].dt.date)["game_key"].nunique()
    ticket_sz = full.groupby("ticket").size()
    d = full[(full.sport == "nhl") & (full.price >= 0.80) & (full.price < 0.95)].copy()
    d["mp"] = d["cal_p"].fillna(d["model_p"])
    d["gap"] = d["mp"] - d["price"]
    d["eq_fallback"] = d["cal_p"].notna() & ((d["cal_p"] - d["price"]).abs() < 1e-9)
    d["y"] = d["hit"].astype(float) - d["price"].astype(float)
    d["mtype2"] = d["mtype2"].fillna(d["mtype"]).astype(str)
    d["suffix"] = d["market_ticker"].str.rsplit("-", n=1).str[-1].astype(str)
    dt = pd.to_datetime(d["start"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ZoneInfo("America/New_York"))
    d["start_hour"] = dt.dt.hour
    d["placed_et"] = pd.to_datetime(d["placed"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ZoneInfo("America/New_York"))
    d["placed_hour"] = d["placed_et"].dt.hour
    d["slate_games"] = dt.dt.date.map(slate_games).astype(float)
    d["ticket_size"] = d["ticket"].map(ticket_sz).astype(float)
    d["is_pts3"] = (d["series"] == "KXNHLPTS") & (d["suffix"] == "3")
    d["is_prop"] = d["series"].isin(["KXNHLPTS", "KXNHLGOAL", "KXNHLAST"])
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
        se = float(math.sqrt(max((m / (m - 1)) * np.sum(resid ** 2) / (n ** 2), 1e-18)))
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
    ("keep_pts3", "keep", "R2 new: KXNHLPTS 3+ points threshold (suffix 3)",
     "series=KXNHLPTS AND threshold=3",
     lambda x: x["is_pts3"]),
    ("keep_pts3_no_b2b", "keep", "R2 new: 3+ points and own team not on back-to-back",
     "series=KXNHLPTS AND threshold=3 AND b2b=False",
     lambda x: x["is_pts3"] & (~x["b2b"].fillna(False).astype(bool))),
    ("keep_pts3_away", "keep", "R2 new: 3+ points and away team",
     "series=KXNHLPTS AND threshold=3 AND home_away=away",
     lambda x: x["is_pts3"] & x["home_away"].eq("away")),
    ("keep_prop_91c", "keep", "R2 red-team refinement: prop leg at exact 91c tick",
     "is_prop AND price=91c",
     lambda x: x["is_prop"] & x["price"].round(2).eq(0.91)),
    ("keep_pts_91c", "keep", "R2 red-team refinement: KXNHLPTS at exact 91c tick",
     "series=KXNHLPTS AND price=91c",
     lambda x: (x["series"] == "KXNHLPTS") & x["price"].round(2).eq(0.91)),
    ("keep_ticket11_25_gap0_2", "keep", "R2 new (construction metadata caveat): ticket size 11-25 and model gap 0-2c (strictly >0, excl cal_p==price fallback)",
     "ticket_size 11-25 AND gap 0-2c (gap > 0, gap < 0.02)",
     lambda x: x["ticket_size"].between(11, 25) & (x["gap"] > 0.0) & (x["gap"] < 0.02)),
    ("keep_slate9_model90_95", "keep", "R2 new (date-concentrated): 9+ game slate and model 90-95",
     "slate_games>=9 AND mp 0.90-0.95",
     lambda x: (x["slate_games"] >= 9) & (x["mp"] >= 0.90) & (x["mp"] < 0.95)),
    ("keep_placed12_14_oppb2b", "keep", "R2 new (6 dates): placed 12-14 ET and opponent b2b",
     "placed hour ET 12-14 AND opp_b2b=True",
     lambda x: x["placed_hour"].isin([12, 13, 14]) & x["opp_b2b"].fillna(False).astype(bool)),
    ("avoid_game_markets", "avoid", "R2 new (uncorrected, fold-stable): game-level market in 80-95 band",
     "is_prop=False (game/team_total/spread markets)",
     lambda x: ~x["is_prop"]),
    ("avoid_game_slate5_8", "avoid", "R2 new (uncorrected): game-level market on a 5-8 game slate",
     "is_prop=False AND slate_games 5-8",
     lambda x: (~x["is_prop"]) & x["slate_games"].between(5, 8)),
]

d = load()
disc = d[d.is_holdout == 0].copy()
dates = sorted(disc.placed_date.unique())
c1 = dates[len(dates) // 3]
c2 = dates[(2 * len(dates)) // 3]
disc["fold"] = np.where(disc.placed_date < c1, "F1", np.where(disc.placed_date < c2, "F2", "F3"))

frozen = {"study": "GB200-009-R2", "sport": "nhl", "band": "[0.80,0.95)",
          "frozen_at": "2026-12-30", "selection": "discovery only (is_holdout==0)",
          "n_rules": len(RULES), "fold_cuts": {"F1_end_before": str(c1), "F2_end_before": str(c2)},
          "rules": []}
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
(WORK / "frozen_refill2_rules.json").write_text(json.dumps(frozen, indent=1, default=str))
print("FROZEN R2 RULES WRITTEN:", len(frozen["rules"]))

# ---- SINGLE holdout scoring pass ----
hold = d[d.is_holdout == 1].copy()
out = {"study": "GB200-009-R2", "holdout_rows": int(len(hold)),
       "holdout_games": int(hold.game_key.nunique()),
       "holdout_dates": sorted(map(str, hold.placed_date.unique())),
       "baseline_holdout": cluster_stats(hold), "rules": []}
fn_map = {k: f for k, _, _, _, f in RULES}
for r in frozen["rules"]:
    g_h = hold[fn_map[r["key"]](hold).values]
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
(WORK / "holdout_refill2_eval.json").write_text(json.dumps(out, indent=1, default=str))
print("HOLDOUT rows", out["holdout_rows"], "games", out["holdout_games"], "baseline", out["baseline_holdout"])
for r in out["rules"]:
    d_ = r["discovery"]; h_ = r["holdout"]
    print(r["key"], "disc", d_["n"], d_["hit"], d_["price"], d_["edge"], "p", d_["p2"],
          "fold_stable", r["fold_stable"], "| hold", h_["n"], h_["hit"], h_["price"], h_["edge"],
          "games", h_["games"], "->", r["verdict"])
