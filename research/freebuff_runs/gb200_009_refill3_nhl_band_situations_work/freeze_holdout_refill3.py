#!/usr/bin/env python3
"""GB200-009 R3: freeze refill-pass-3 rules on discovery, then score holdout once.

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
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_refill3_nhl_band_situations_work")


def load():
    full = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
    full["start_et"] = pd.to_datetime(full["start"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ZoneInfo("America/New_York"))
    nhl_full = full[full.sport == "nhl"].copy()
    slate_games = nhl_full.groupby(nhl_full["start_et"].dt.date)["game_key"].nunique()
    ticket_sz = full.groupby("ticket").size()
    # player frequency proxy from pre-holdout NHL legs (all prices)
    pre = nhl_full[nhl_full.is_holdout == 0]
    pf = pre.dropna(subset=["player"]).groupby("player").size()
    d = full[(full.sport == "nhl") & (full.price >= 0.80) & (full.price < 0.95)].copy()
    d["mp"] = d["cal_p"].fillna(d["model_p"])
    d["gap"] = d["mp"] - d["price"]
    d["eq_fallback"] = d["cal_p"].notna() & ((d["cal_p"] - d["price"]).abs() < 1e-9)
    d["y"] = d["hit"].astype(float) - d["price"].astype(float)
    dt = pd.to_datetime(d["start"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ZoneInfo("America/New_York"))
    d["slate_games"] = dt.dt.date.map(slate_games).astype(float)
    d["ticket_size"] = d["ticket"].map(ticket_sz).astype(float)
    d["rest_fine"] = d["rest_days"].map(lambda v: "unk" if pd.isna(v) else ("b2b" if v <= 1 else ("2d" if v == 2 else ("3-4d" if v <= 4 else "5d+"))))
    d["lead_fine"] = pd.cut(d["lead_h"], [-1e9, 0.0, 0.25, 0.5, 1, 2, 4, 8, 12, 24, 48, 1e9],
                             labels=["after_start", "0-0.25h", "0.25-0.5h", "0.5-1h", "1-2h", "2-4h", "4-8h", "8-12h", "12-24h", "24-48h", "48h+"]).astype(str)
    d.loc[d["live"].fillna(False).astype(bool), "lead_fine"] = "after_start"
    d["slate_fine"] = pd.cut(d["slate_games"], [0, 2, 4, 6, 8, 11, 100],
                              labels=["1-2", "3-4", "5-6", "7-8", "9-11", "12+"]).astype(str)
    d["f_player_freq"] = pd.cut(d["player"].map(pf).fillna(0), [-1, 0, 1, 4, 9, 19, 1e9],
                                labels=["new", "1", "2-4", "5-9", "10-19", "20+"]).astype(str)
    d["gap02"] = d["mp"].notna() & (~d["eq_fallback"]) & (d["gap"] >= 1e-9) & (d["gap"] < 0.02)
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
    ("keep_rest34_gap02", "keep", "R3 new: rest 3-4 days AND model-minus-price gap 0-2c (strictly >0, non-fallback)",
     "rest_days 3-4 AND mp-price in (0, 0.02), excl cal_p==price fallback",
     lambda x: x["rest_fine"].eq("3-4d") & x["gap02"]),
    ("keep_modelboth_gap02", "keep", "R3 new: both cal_p and model_p present AND gap 0-2c (non-fallback)",
     "cal_p & model_p both non-null AND mp-price in (0, 0.02)",
     lambda x: x["cal_p"].notna() & x["model_p"].notna() & x["gap02"]),
    ("keep_gap12_away", "keep", "R3 new: gap 1-2c (non-fallback) AND away team",
     "mp-price in [0.01, 0.02) AND home_away=away",
     lambda x: x["mp"].notna() & (~x["eq_fallback"]) & (x["gap"] >= 0.01) & (x["gap"] < 0.02) & x["home_away"].eq("away")),
    ("keep_slate911_band8992", "keep", "R3 new: 9-11 game slate AND price 89-92c",
     "slate_games 9-11 AND price in [0.89, 0.92)",
     lambda x: x["slate_fine"].eq("9-11") & (x["price"] >= 0.89) & (x["price"] < 0.92)),
    ("keep_n2_model9095", "keep", "R3 new: leg in exactly 2 tickets AND model 90-95",
     "n_tickets=2 AND mp in [0.90, 0.95)",
     lambda x: x["n_tickets"].eq(2) & (x["mp"] >= 0.90) & (x["mp"] < 0.95)),
    ("keep_pf24_gap02", "keep", "R3 new: player frequency 2-4 pre-holdout legs AND gap 0-2c (non-fallback)",
     "player pre-holdout leg count 2-4 AND mp-price in (0, 0.02)",
     lambda x: x["f_player_freq"].eq("2-4") & x["gap02"]),
    ("keep_lead24_away", "keep", "R3 new: placed 2-4h before start AND away team",
     "lead_h in (2, 4] AND home_away=away",
     lambda x: x["lead_fine"].eq("2-4h") & x["home_away"].eq("away")),
    ("keep_slate12_band8386", "keep", "R3 new: 12+ game slate AND price 83-86c",
     "slate_games >11 AND price in [0.83, 0.86)",
     lambda x: x["slate_fine"].eq("12+") & (x["price"] >= 0.83) & (x["price"] < 0.86)),
    ("avoid_lead24_home", "avoid", "R3 new (uncorrected avoid hint): placed 2-4h before start AND home team",
     "lead_h in (2, 4] AND home_away=home",
     lambda x: x["lead_fine"].eq("2-4h") & x["home_away"].eq("home")),
    ("avoid_pfnew_t1125", "avoid", "R3 new (construction metadata caveat): player pre-holdout count 0 (new) AND ticket size 11-25",
     "player pre-holdout count 0 AND ticket_size 11-25",
     lambda x: x["f_player_freq"].eq("new") & x["ticket_size"].between(11, 25)),
]

d = load()
disc = d[d.is_holdout == 0].copy()
dates = sorted(disc.placed_date.unique())
c1 = dates[len(dates) // 3]
c2 = dates[(2 * len(dates)) // 3]
disc["fold"] = np.where(disc.placed_date < c1, "F1", np.where(disc.placed_date < c2, "F2", "F3"))

frozen = {"study": "GB200-009-R3", "sport": "nhl", "band": "[0.80,0.95)",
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
(WORK / "frozen_refill3_rules.json").write_text(json.dumps(frozen, indent=1, default=str))
print("FROZEN R3 RULES WRITTEN:", len(frozen["rules"]))

# ---- SINGLE holdout scoring pass ----
hold = d[d.is_holdout == 1].copy()
out = {"study": "GB200-009-R3", "holdout_rows": int(len(hold)),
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
    # R3 verdict rule: holdout must replicate with same sign AND |edge| >= 0.5c (not a ~zero edge)
    holdout_meaningful = bool(same_sign and abs(hst["edge"] or 0.0) >= 0.005)
    discovery_ok = bool(r["fold_stable"] and d_st["p2"] is not None and d_st["p2"] < 0.05)
    sign_only_verdict = "CONFIRMED" if (holds and discovery_ok and same_sign) else ("INCONCLUSIVE" if not holds else "NOT CONFIRMED")
    if not holds:
        verdict = "INCONCLUSIVE"
    elif discovery_ok and holdout_meaningful:
        verdict = "CONFIRMED"
    else:
        verdict = "NOT CONFIRMED"
    out["rules"].append({**r, "holdout": hst, "verdict": verdict, "sign_only_verdict": sign_only_verdict})
(WORK / "holdout_refill3_eval.json").write_text(json.dumps(out, indent=1, default=str))
print("HOLDOUT rows", out["holdout_rows"], "games", out["holdout_games"], "baseline", out["baseline_holdout"])
for r in out["rules"]:
    d_ = r["discovery"]; h_ = r["holdout"]
    print(r["key"], "disc", d_["n"], d_["hit"], d_["price"], d_["edge"], "p", d_["p2"],
          "fold_stable", r["fold_stable"], "| hold", h_["n"], h_["hit"], h_["price"], h_["edge"],
          "games", h_["games"], "->", r["verdict"])
