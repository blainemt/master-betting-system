#!/usr/bin/env python3
"""DREAM-H2 compute stage (runs on Agent37 Tier 2).

Fits frozen empirical copulas on 2023-24..2025-26 NBA same-player cross-market
outcomes only, then scores Dec-2026 F3 real-ask same-game pairs. Writes compact
summary JSON and a scored-pair parquet for local frozen_evaluator / blind gate.
Research only. No bets, no APIs, no SQLite.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import ndtr, ndtri

SEED = 20261228
COMBOS = [("pts", "reb"), ("pts", "ast"), ("pts", "tpm"),
          ("ast", "reb"), ("ast", "tpm"), ("reb", "tpm")]
SERIES_MAP = {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast", "KXNBA3PT": "tpm"}
SEASONS = ["2023-24", "2024-25", "2025-26"]
MIN_DATE = "2026-12-03"
MAX_DATE = "2026-12-26"
H_OPT = 0.862
H_STRESS = 0.834
M1 = dict(const=2.4617, b_logK=0.35698, b_sg=0.84999, b_ask=-4.10021)

IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
OUT.mkdir(parents=True, exist_ok=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    return o


# ------------------------------------------------------------------ copulas
ZQ, WQ = np.polynomial.hermite_e.hermegauss(21)
WQ = WQ / WQ.sum()


def gauss_c2(p1, p2, rho):
    p1 = np.clip(np.asarray(p1, float), 1e-9, 1 - 1e-9)
    p2 = np.clip(np.asarray(p2, float), 1e-9, 1 - 1e-9)
    z1, z2 = ndtri(p1), ndtri(p2)
    if rho >= 0:
        s, c = math.sqrt(rho), math.sqrt(max(1.0 - rho, 1e-9))
        h1 = ndtr((z1[:, None] - s * ZQ[None, :]) / c)
        h2 = ndtr((z2[:, None] - s * ZQ[None, :]) / c)
    else:
        s, c = math.sqrt(-rho), math.sqrt(max(1.0 + rho, 1e-9))
        h1 = ndtr((z1[:, None] - s * ZQ[None, :]) / c)
        h2 = ndtr((z2[:, None] + s * ZQ[None, :]) / c)
    return (WQ[None, :] * h1 * h2).sum(axis=1)


def gumbel_c2(p1, p2, theta):
    p1 = np.clip(np.asarray(p1, float), 1e-9, 1 - 1e-9)
    p2 = np.clip(np.asarray(p2, float), 1e-9, 1 - 1e-9)
    th = max(1.0, float(theta))
    s = (-np.log(p1)) ** th + (-np.log(p2)) ** th
    return np.exp(-s ** (1.0 / th))


def clayton_c2(p1, p2, theta):
    p1 = np.clip(np.asarray(p1, float), 1e-9, 1 - 1e-9)
    p2 = np.clip(np.asarray(p2, float), 1e-9, 1 - 1e-9)
    th = max(1e-4, float(theta))
    return np.clip(p1 ** (-th) + p2 ** (-th) - 1.0, 1e-12, 1e12) ** (-1.0 / th)


def fit_rho(p1, p2, pj):
    f = lambda r: abs(float(gauss_c2([p1], [p2], r)[0]) - pj)
    return float(minimize_scalar(f, bounds=(-0.95, 0.95), method="bounded").x)


def fit_gumbel(p1, p2, pj):
    if pj <= p1 * p2 + 1e-12:
        return 1.0
    f = lambda t: abs(float(gumbel_c2([p1], [p2], t)[0]) - pj)
    return float(minimize_scalar(f, bounds=(1.0, 10.0), method="bounded").x)


def fit_clayton(p1, p2, pj):
    if pj <= p1 * p2 + 1e-12:
        return 0.001
    f = lambda t: abs(float(clayton_c2([p1], [p2], t)[0]) - pj)
    return float(minimize_scalar(f, bounds=(0.001, 10.0), method="bounded").x)


def fee_one(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


# ------------------------------------------------------------------ load
hist = pd.read_parquet(IN / "hist_nba_main.parquet")
hist["season"] = hist["season"].astype(str)
hist = hist[hist["season"].isin(SEASONS)].copy()
for c in ["date", "gid", "player_key", "market", "side"]:
    hist[c] = hist[c].astype(str)
hist["hit"] = pd.to_numeric(hist["hit"], errors="coerce")
hist = hist[hist["hit"].isin([0, 1])].copy()
hist["hit"] = hist["hit"].astype(float)

f3 = pd.read_parquet(IN / "f3_panel_711.parquet")
f3_795 = pd.read_parquet(IN / "f3_panel_795.parquet")
f3["date"] = f3["date"].astype(str)
f3["side"] = f3["side"].astype(str).str.lower()
f3["sport"] = f3["sport"].astype(str)
f3["series"] = f3["series"].astype(str)
f3["game_key"] = f3["game_key"].astype(str)
f3["player"] = f3["player"].astype(str)
f3["ticker"] = f3["ticker"].astype(str)
f3["hit"] = pd.to_numeric(f3["hit"], errors="coerce")
f3 = f3[f3["hit"].isin([0, 1])].copy()
f3["hit"] = f3["hit"].astype(float)
for c in ["bid", "ask", "mid", "spread"]:
    f3[c] = pd.to_numeric(f3[c], errors="coerce")

panel_stats = {
    "f3_panel_rows": int(len(f3)),
    "f3_panel_side_legs": int(len(f3)),
    "f3_panel_tickers": int(f3["ticker"].nunique()),
    "f3_panel_et_dates": int(f3["date"].nunique()),
    "f3_panel_date_min": str(f3["date"].min()),
    "f3_panel_date_max": str(f3["date"].max()),
    "f3_panel_sports": f3.groupby("sport").size().to_dict(),
    "f3_panel_series": f3.groupby("series").size().to_dict(),
    "max_date_le_2026_12_26": bool(f3["date"].max() <= MAX_DATE),
    "f3_panel_795_rows": int(len(f3_795)),
    "f3_panel_795_dates": int(f3_795["date"].nunique()),
    "cross_check_tickers_795_in_711": int(len(set(f3_795["ticker"].astype(str)) & set(f3["ticker"]))),
    "cross_check_tickers_795_only": int(len(set(f3_795["ticker"].astype(str)) - set(f3["ticker"]))),
    "f3_coverage_audit_fbq795": json.load(open(IN / "f3_coverage_audit_fbq795.json")) if (IN / "f3_coverage_audit_fbq795.json").exists() else None,
}

# ------------------------------------------------------------------ histor
hist_fit = []
params = {}
for side in ["YES", "NO"]:
    s = hist[hist["side"] == side]
    for m1, m2 in COMBOS:
        a = s[s["market"] == m1][["date", "gid", "player_key", "hit"]]
        b = s[s["market"] == m2][["date", "gid", "player_key", "hit"]]
        m = a.merge(b, on=["date", "gid", "player_key"], suffixes=("_a", "_b"))
        if not len(m):
            continue
        pa = float(m["hit_a"].mean())
        pb = float(m["hit_b"].mean())
        pj = float((m["hit_a"] * m["hit_b"]).mean())
        p00 = float(((1 - m["hit_a"]) * (1 - m["hit_b"])).mean())
        rho = fit_rho(pa, pb, pj)
        th_u = fit_gumbel(pa, pb, pj)
        th_l = fit_clayton(pa, pb, pj)
        params[(side, m1, m2)] = dct = {
            "rho_gauss": round(rho, 6),
            "theta_gumbel": round(th_u, 6),
            "theta_clayton": round(th_l, 6),
            "n_pairs": int(len(m)),
            "n_dates": int(m["date"].nunique()),
            "n_games": int(m["gid"].nunique()),
            "p_a": round(pa, 6),
            "p_b": round(pb, 6),
            "p_joint": round(pj, 6),
            "prod_marg": round(pa * pb, 6),
            "lift_joint": round(pj / (pa * pb), 6) if pa * pb > 0 else None,
            "p_both_miss": round(p00, 6),
            "prod_both_miss": round((1 - pa) * (1 - pb), 6),
            "lift_both_miss": round(p00 / ((1 - pa) * (1 - pb)), 6) if (1 - pa) * (1 - pb) > 0 else None,
            "gumbel_upper_tail_lambda": round(2.0 - 2.0 ** (1.0 / max(th_u, 1.0)), 6),
            "clayton_lower_tail_lambda": round(2.0 ** (-1.0 / max(th_l, 1e-4)), 6),
        }
        hist_fit.append({"side": side, "combo": f"{m1}+{m2}", **dct})

# ------------------------------------------------------------------ F3 pairs
d = f3[(f3["sport"] == "NBA") & (f3["date"] >= MIN_DATE) & (f3["date"] <= MAX_DATE)].copy()
d = d[(d["bid"] > 0) & (d["ask"] < 1) & (d["ask"] > d["bid"]) & (d["spread"] <= 0.05 + 1e-9) &
      (d["ask"] >= 0.65) & (d["ask"] <= 0.95) & d["series"].isin(SERIES_MAP)].copy()
d["market"] = d["series"].map(SERIES_MAP)
d["d85"] = (d["ask"] - 0.85).abs()
floor = (d.sort_values(["date", "game_key", "player", "series", "side", "d85", "ticker"])
         .groupby(["date", "game_key", "player", "series", "side"], sort=False).head(1).copy())
floor["floor_legs"] = 1

pair_frames = []
for side_lab, side_key in [("YES", "yes"), ("NO", "no")]:
    s = floor[floor["side"] == side_key]
    for m1, m2 in COMBOS:
        a = s[s["market"] == m1][["date", "game_key", "player", "ticker", "series", "line", "bid", "ask", "mid", "hit"]]
        b = s[s["market"] == m2][["date", "game_key", "player", "ticker", "series", "line", "bid", "ask", "mid", "hit"]]
        m = a.merge(b, on=["date", "game_key", "player"], suffixes=("_a", "_b"))
        if not len(m):
            continue
        m["side_label"] = side_lab
        m["combo"] = f"{m1}+{m2}"
        m["market_a"] = m1
        m["market_b"] = m2
        pair_frames.append(m)
pairs = pd.concat(pair_frames, ignore_index=True)
pairs["outcome"] = (pairs["hit_a"] * pairs["hit_b"]).astype(int)
pairs["prod_ask"] = pairs["ask_a"] * pairs["ask_b"]
pairs["prod_mid"] = pairs["mid_a"] * pairs["mid_b"]
pairs["p_product"] = pairs["prod_mid"]
pairs["mean_ask"] = 0.5 * (pairs["ask_a"] + pairs["ask_b"])
pairs["pair_id"] = (pairs["date"] + "|" + pairs["game_key"] + "|" + pairs["player"] + "|" +
                    pairs["side_label"] + "|" + pairs["combo"] + "|" + pairs["ticker_a"] + "|" + pairs["ticker_b"])

p_gauss = np.full(len(pairs), np.nan)
p_gumbel = np.full(len(pairs), np.nan)
for idx, r in pairs.iterrows():
    key = (r["side_label"], r["market_a"], r["market_b"])
    pr = params.get(key)
    if pr is None:
        continue
    p_gauss[idx] = float(gauss_c2([r["mid_a"]], [r["mid_b"]], pr["rho_gauss"])[0])
    p_gumbel[idx] = float(gumbel_c2([r["mid_a"]], [r["mid_b"]], pr["theta_gumbel"])[0])
pairs["p_gauss"] = p_gauss
pairs["p_gumbel"] = p_gumbel
pairs["p_market_h0862"] = np.minimum(pairs["prod_ask"] / H_OPT, 0.99)
pairs["p_market_h0834"] = np.minimum(pairs["prod_ask"] / H_STRESS, 0.99)
pairs["p_market_prod"] = np.minimum(pairs["prod_ask"], 0.99)
pairs["p_market_m1"] = np.minimum(
    pairs["prod_ask"] * np.exp(M1["const"] + M1["b_logK"] * math.log(2.0) +
                              M1["b_sg"] * 1.0 + M1["b_ask"] * pairs["mean_ask"]), 0.99)

for fam_col, fam_name in [("p_gauss", "g"), ("p_gumbel", "u")]:
    for scen, price_col in [("h0862", "p_market_h0862"), ("h0834", "p_market_h0834"), ("prodask", "p_market_prod")]:
        fee = fee_one(pairs[price_col].values)
        pairs[f"edge_{fam_name}_{scen}"] = pairs[fam_col].values - pairs[price_col].values - fee

# ------------------------------------------------------------------ proper scores
def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2)) if len(y) else None


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(y) else None


y = pairs["outcome"].values.astype(float)
scores_all = {
    "n": int(len(pairs)),
    "hit_rate": float(y.mean()),
    "mean_p_product": float(pairs["p_product"].mean()),
    "mean_p_gauss": float(pairs["p_gauss"].mean()),
    "mean_p_gumbel": float(pairs["p_gumbel"].mean()),
    "mean_p_market_h0862": float(pairs["p_market_h0862"].mean()),
    "brier_product": brier(pairs["p_product"], y),
    "brier_gauss": brier(pairs["p_gauss"], y),
    "brier_gumbel": brier(pairs["p_gumbel"], y),
    "brier_market_h0862": brier(pairs["p_market_h0862"], y),
    "logloss_product": logloss(pairs["p_product"], y),
    "logloss_gauss": logloss(pairs["p_gauss"], y),
    "logloss_gumbel": logloss(pairs["p_gumbel"], y),
}
for k in ["product", "gauss", "gumbel"]:
    scores_all[f"brier_skill_{k}_vs_product"] = (
        1.0 - scores_all[f"brier_{k}"] / scores_all["brier_product"]
        if scores_all["brier_product"] > 0 else None
    )
scores_by_cell = []
for (side_lab, combo), g in pairs.groupby(["side_label", "combo"]):
    yy = g["outcome"].values.astype(float)
    rho = params[(side_lab, *combo.split("+"))]["rho_gauss"]
    th = params[(side_lab, *combo.split("+"))]["theta_gumbel"]
    scores_by_cell.append({
        "side": side_lab, "combo": combo, "n": int(len(g)), "n_dates": int(g["date"].nunique()),
        "realized_joint": round(float(yy.mean()), 6),
        "realized_marg_a": round(float(g["hit_a"].mean()), 6),
        "realized_marg_b": round(float(g["hit_b"].mean()), 6),
        "realized_lift": round(float(yy.mean() / (g["hit_a"].mean() * g["hit_b"].mean())), 6),
        "mean_mid_a": round(float(g["mid_a"].mean()), 6),
        "mean_mid_b": round(float(g["mid_b"].mean()), 6),
        "mean_prod_mid": round(float(g["prod_mid"].mean()), 6),
        "mean_p_gauss": round(float(g["p_gauss"].mean()), 6),
        "mean_p_gumbel": round(float(g["p_gumbel"].mean()), 6),
        "mean_prod_ask": round(float(g["prod_ask"].mean()), 6),
        "mean_price_h0862": round(float(g["p_market_h0862"].mean()), 6),
        "brier_gauss": round(brier(g["p_gauss"], yy), 6),
        "brier_gumbel": round(brier(g["p_gumbel"], yy), 6),
        "brier_product": round(brier(g["p_product"], yy), 6),
        "rho_gauss": rho, "theta_gumbel": th,
    })

# M1 sensitivity artifact note
m1_diag = {
    "mean_price_m1": float(pairs["p_market_m1"].mean()),
    "frac_m1_below_prod_ask": float((pairs["p_market_m1"] < pairs["prod_ask"] - 1e-9).mean()),
    "frac_high_ask_mean_above_0_868": float((pairs["mean_ask"] > 0.868).mean()),
    "note": "M1 regression converts to fill below product of leg asks when mean leg ask > ~0.868; not used for EDGE gate",
}

# coverage counts
pairs_stats = {
    "n_pairs": int(len(pairs)),
    "n_dates": int(pairs["date"].nunique()),
    "date_min": str(pairs["date"].min()),
    "date_max": str(pairs["date"].max()),
    "n_games": int(pairs["game_key"].nunique()),
    "n_players": int(pairs["player"].nunique()),
    "n_yes_pairs": int((pairs["side_label"] == "YES").sum()),
    "n_no_pairs": int((pairs["side_label"] == "NO").sum()),
    "floor_legs": int(len(floor)),
    "floor_legs_by_side": floor.groupby("side").size().to_dict(),
    "pairs_by_combo": pairs.groupby(["side_label", "combo"]).size().to_dict(),
    "pairs_by_date": pairs.groupby("date").size().to_dict(),
}

summary = {
    "study": "DREAM-H2-COPULA-COMPUTE",
    "seed": SEED,
    "panel": panel_stats,
    "pairs": pairs_stats,
    "historical_copula_params": hist_fit,
    "f3_proper_scores_all": scores_all,
    "f3_scores_by_combo_side": scores_by_cell,
    "m1_sensitivity_diagnostic": m1_diag,
}

# save scored pairs + summary
keep_cols = ["date", "game_key", "player", "side_label", "combo", "ticker_a", "ticker_b",
             "series_a", "series_b", "line_a", "line_b", "ask_a", "bid_a", "mid_a", "ask_b", "bid_b", "mid_b",
             "hit_a", "hit_b", "outcome", "prod_ask", "prod_mid", "p_product", "p_gauss", "p_gumbel",
             "p_market_h0862", "p_market_h0834", "p_market_prod", "p_market_m1",
             "edge_g_h0862", "edge_g_h0834", "edge_g_prodask",
             "edge_u_h0862", "edge_u_h0834", "edge_u_prodask", "pair_id"]
pairs[keep_cols].to_parquet(OUT / "scored_pairs.parquet", index=False)
with open(OUT / "compute_summary.json", "w") as f:
    json.dump(clean(summary), f, indent=2)
print(json.dumps(clean({
    "rows": len(pairs), "dates": pairs_stats["n_dates"], "panel_rows": panel_stats["f3_panel_rows"],
    "brier_product": scores_all["brier_product"], "brier_gauss": scores_all["brier_gauss"],
    "brier_gumbel": scores_all["brier_gumbel"],
    "brier_skill_gauss_vs_product": scores_all["brier_skill_gauss_vs_product"],
    "brier_skill_gumbel_vs_product": scores_all["brier_skill_gumbel_vs_product"],
}), indent=2))
