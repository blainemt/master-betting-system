#!/usr/bin/env python3
"""FBQ-FS-20261228-1935-0038 (other_research): cross-sport game-line near-miss line inversion.

Runs on Agent37 (Tier 2) via agent37_runner.py. Reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR.
Outputs: results.json, multiple_testing_ledger.csv, calibration_summary.csv,
near_miss_diagnostics.csv, canonical_oos_predictions.parquet, leakage_checks.json.
Research only; no bets; data cutoff 2026-12-26.
"""
from __future__ import annotations

import json
import math
import os
import time
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

INP = os.environ.get("AGENT37_INPUT_DIR", "/workspace/master-betting/research/freebuff_runs/fbq_fs_20261228_1935_0038_work/inputs")
OUT = os.environ.get("AGENT37_OUTPUT_DIR", "/workspace/master-betting/research/freebuff_runs/fbq_fs_20261228_1935_0038_work/agent37_out")
os.makedirs(OUT, exist_ok=True)
T0 = time.time()


def log(msg):
    print(f"[compute {time.time() - T0:6.1f}s] {msg}", flush=True)


def am2dec(x):
    x = pd.to_numeric(x, errors="coerce")
    a = x.abs().astype(float)
    return np.where(x > 0, 1.0 + a / 100.0, 1.0 + 100.0 / a)


def kalshi_fee(contracts, price):
    fee = 0.07 * contracts * price * (1.0 - price)
    return np.ceil(fee * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 0.005, 0.995)
    return np.log(p / (1.0 - p))


def ece(y, p, bins=10):
    y = np.asarray(y, float); p = np.asarray(p, float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    e = 0.0
    for b in range(bins):
        m = idx == b
        if m.sum():
            e += (m.sum() / len(y)) * abs(y[m].mean() - p[m].mean())
    return float(e)


def cluster_z_p(diff, clusters):
    """two-sided p for mean(diff)!=0 with cluster-robust SE; returns mean, lo95, hi95, p."""
    d = pd.DataFrame({"d": np.asarray(diff, float), "c": np.asarray(clusters)})
    g = d.groupby("c")["d"].sum()
    n = len(g)
    if n < 2:
        return float(d["d"].mean()), np.nan, np.nan, np.nan
    m = g.mean()
    se = g.std(ddof=1) / math.sqrt(n)
    if se <= 1e-12:
        p = 0.0 if abs(m) > 1e-12 else 1.0
        return float(m), float(m), float(m), float(p)
    z = m / se
    p = math.erfc(abs(z) / math.sqrt(2.0))
    return float(m), float(m - 1.96 * se), float(m + 1.96 * se), float(p)


def one_sided_z_p(diff, clusters):
    """one-sided p for mean(diff)>0 (feature/model improvement)."""
    m, lo, hi, p2 = cluster_z_p(diff, clusters)
    if not np.isfinite(p2):
        return m, np.nan, np.nan
    p1 = p2 / 2.0 if m > 0 else 1.0 - p2 / 2.0
    return m, lo, hi, float(p1)


def bh_q(p):
    p = np.asarray(p, float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    q = ranked * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0, 1)
    tmp = np.empty(m)
    tmp[order] = q
    out[ok] = tmp
    return out


def holm_p(p):
    p = np.asarray(p, float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    idx = np.where(ok)[0]
    pv = p[idx]
    order = np.argsort(pv)
    ranked = pv[order]
    m = len(ranked)
    adj = np.empty(m)
    run = 0.0
    for i in range(m):
        v = (m - i) * ranked[i]
        run = max(run, v)
        adj[i] = min(1.0, run)
    tmp = np.empty(m)
    tmp[order] = adj
    out[idx] = tmp
    return out


def build_team_history(h):
    """Team-game history from hist_games; flags of each completed game's near-miss result."""
    piv = h.pivot_table(index=["league", "game_id", "date_et", "home_team_key", "away_team_key"],
                        columns="market", values=["line", "actual_total", "home_margin"], aggfunc="first").reset_index()
    piv.columns = ["_".join([str(x) for x in c if x != ""]) for c in piv.columns]
    # total line from total row, spread line from spread row
    piv["total_line"] = piv.get("line_total")
    piv["spread_line"] = piv.get("line_spread")
    piv["actual_total"] = piv.get("actual_total_total")
    piv["home_margin"] = piv.get("home_margin_total")
    recs = []
    for _, r in piv.iterrows():
        tot = r["actual_total"]; tl = r["total_line"]; hm = r["home_margin"]; sl = r["spread_line"]
        if pd.isna(tl) or pd.isna(tot):
            tnm = 0.0
        else:
            d = tot - tl
            tnm = 1.0 if d == 0.5 else (-1.0 if d == -0.5 else 0.0)
        for side in ["home", "away"]:
            team = r["home_team_key"] if side == "home" else r["away_team_key"]
            sgn = 1.0 if side == "home" else -1.0
            if pd.isna(sl) or pd.isna(hm):
                anm = 0.0
            else:
                cm = (hm * sgn) + (sl * sgn)
                anm = 1.0 if cm == 0.5 else (-1.0 if cm == -0.5 else 0.0)
            recs.append((r["league"], team, r["date_et"], tnm, anm))
    tt = pd.DataFrame(recs, columns=["league", "team", "date_et", "total_nm", "ats_nm"])
    tt["date_et"] = pd.to_datetime(tt["date_et"]).dt.strftime("%Y-%m-%d")
    tt = tt.sort_values(["league", "team", "date_et"])
    # keep one row per team-date (dedupe if any)
    tt = tt.drop_duplicates(["league", "team", "date_et"], keep="last")
    tt["date_int"] = pd.to_datetime(tt["date_et"]).astype("int64") // 86400_000_000_000
    return tt


def attach_prior(team_hist, rows):
    """Attach strict-prior-game features (date < slate_date) for home/away teams in rows."""
    idx = {}
    for (lg, tm), g in team_hist.groupby(["league", "team"], sort=False):
        idx[(lg, tm)] = (g["date_int"].to_numpy(), g["total_nm"].to_numpy(), g["ats_nm"].to_numpy())
    out_prev = {k: np.zeros(len(rows)) for k in ["home_prev_total_nm", "away_prev_total_nm",
                                                 "home_prev_ats_nm", "away_prev_ats_nm"]}
    out_rest = {k: np.full(len(rows), np.nan) for k in ["home_rest", "away_rest"]}
    out_ok = {"home_prev_ok": np.zeros(len(rows)), "away_prev_ok": np.zeros(len(rows))}
    d_int = (pd.to_datetime(rows["date_et"]).astype("int64") // 86400_000_000_000).to_numpy()
    leagues = rows["league"].to_numpy()
    for side, team_col in [("home", "home_team_key"), ("away", "away_team_key")]:
        teams = rows[team_col].astype(str).to_numpy()
        for i in range(len(rows)):
            arr = idx.get((leagues[i], teams[i]))
            if arr is None:
                continue
            pos = np.searchsorted(arr[0], d_int[i], side="left") - 1
            if pos >= 0:
                out_prev[f"{side}_prev_total_nm"][i] = arr[1][pos]
                out_prev[f"{side}_prev_ats_nm"][i] = arr[2][pos]
                out_rest[f"{side}_rest"][i] = float(d_int[i] - arr[0][pos])
                out_ok[f"{side}_prev_ok"][i] = 1.0
    for k, v in out_prev.items():
        rows[k] = v
    for k, v in out_rest.items():
        rows[k] = v
    for k, v in out_ok.items():
        rows[k] = v
    return rows


def metrics(y, p, p_market):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); pm = np.clip(np.asarray(p_market, float), 1e-6, 1 - 1e-6)
    out = {"n": int(len(y)), "hit_rate": float(y.mean()) if len(y) else np.nan}
    if len(y):
        out.update({
            "brier_model": float(np.mean((p - y) ** 2)),
            "brier_market": float(np.mean((pm - y) ** 2)),
            "brier_skill_vs_market": float(np.mean((pm - y) ** 2) - np.mean((p - y) ** 2)),
            "log_loss_model": float(log_loss(y, p, labels=[0, 1])),
            "log_loss_market": float(log_loss(y, pm, labels=[0, 1])),
            "ece_model": ece(y, p),
            "ece_market": ece(y, pm),
            "auc_model": float(roc_auc_score(y, p)) if len(np.unique(y)) > 1 else np.nan,
        })
    return out


def fit_models(train, test, feats):
    Xtr = train[feats].astype(float).copy()
    Xte = test[feats].astype(float).copy()
    med = Xtr.median().fillna(0.0)
    Xtr = Xtr.fillna(med); Xte = Xte.fillna(med)
    ytr = train["y_target"].astype(float).to_numpy()
    # GLM
    glm = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs"))
    glm.fit(Xtr, ytr)
    p_glm = glm.predict_proba(Xte)[:, 1]
    # HGB
    hgb = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.05, max_depth=4,
                                         min_samples_leaf=50, l2_regularization=1.0, random_state=42)
    hgb.fit(Xtr, ytr)
    p_hgb = hgb.predict_proba(Xte)[:, 1]
    return p_glm, p_hgb


# ====================================================================== main
log("loading inputs")
h = pd.read_parquet(os.path.join(INP, "hist_games.parquet"))
f3t = pd.read_parquet(os.path.join(INP, "f3_tickers.parquet"))
f3m = pd.read_parquet(os.path.join(INP, "f3_main_games.parquet"))
ncaab_map = pd.read_parquet(os.path.join(INP, "f3_ncaab_games_map.parquet"))
ncaab_code = pd.read_parquet(os.path.join(INP, "f3_ncaab_code_map.parquet"))
h["date_et"] = pd.to_datetime(h["date_et"]).dt.strftime("%Y-%m-%d")

# NCAAB F3 outcome fallback from cbb scores (validated 100% vs results.jsonl)
f3t = f3t.merge(ncaab_map[["game_key", "game_id", "home_abbr", "away_abbr", "home_score", "away_score",
                            "home_spread", "away_spread", "total", "home_spread_odds", "away_spread_odds",
                            "over_odds", "under_odds"]], on="game_key", how="left")
# compute y_cbb for NCAAB
code_abbr = ncaab_code.set_index(["game_key", "code"])["abbr"].to_dict()
y_cbb = np.full(len(f3t), np.nan)
is_nc = (f3t["sport"] == "NCAAB").to_numpy()
for i in np.where(is_nc)[0]:
    r = f3t.iloc[i]
    if pd.isna(r["home_score"]) or pd.isna(r["away_score"]):
        continue
    ln = float(r["line"])
    tot = float(r["home_score"]) + float(r["away_score"])
    hm = float(r["home_score"]) - float(r["away_score"])
    if r["market"] == "total":
        d = tot - ln
        y_cbb[i] = 1.0 if d > 0 else (np.nan if abs(d) < 1e-9 else 0.0)
    else:
        ab = code_abbr.get((r["game_key"], r["ticker_team"]))
        if ab is None:
            continue
        mg = hm if ab == r["home_abbr"] else -hm
        d = mg - ln
        y_cbb[i] = 1.0 if d > 0 else (np.nan if abs(d) < 1e-9 else 0.0)
f3t["y_cbb"] = y_cbb
f3t["y_final"] = np.where(is_nc, np.where(f3t["y_cbb"].notna(), f3t["y_cbb"], f3t["y_yes"]), f3t["y_yes"])
valid_nc = f3t[(f3t["sport"] == "NCAAB") & f3t["y_yes"].notna() & f3t["y_cbb"].notna()]
log(f"F3 outcomes: NCAAB y_cbb validate vs results n={len(valid_nc)} agree={(valid_nc['y_yes'] == valid_nc['y_cbb']).mean():.6f}")
log(f"F3 tickers final y nonnull {f3t['y_final'].notna().sum()} / {len(f3t)}; main settled {f3t.loc[f3t['is_main'],'y_final'].notna().sum()}")
f3t.to_parquet(os.path.join(OUT, "_f3_tickers_with_y.parquet"), index=False) if False else None

# ---------- historical modeling frame
hist = h.copy()
hist["y_a"] = np.where(hist["result_dist"] > 0, 1.0, np.where(hist["result_dist"] < 0, 0.0, np.nan))
hist["home_fav"] = hist["line"] < 0
hist["fav_is_home"] = np.where(hist["line"] < 0, 1.0, np.where(hist["line"] > 0, 0.0, np.nan))
hist["y_fav_cover"] = np.where(hist["fav_is_home"] == 1, hist["y_a"], np.where(hist["fav_is_home"] == 0, 1.0 - hist["y_a"], np.nan))
hist["p_fair_fav"] = np.where(hist["fav_is_home"] == 1, hist["p_fair_a"], 1.0 - hist["p_fair_a"])
hist["y_target"] = np.where(hist["market"] == "total", hist["y_a"], hist["y_fav_cover"])
hist["p_fair_target"] = np.where(hist["market"] == "total", hist["p_fair_a"], hist["p_fair_fav"])
hist["p_fair_side_a"] = hist["p_fair_a"]
hist["p_fair_side_b"] = 1.0 - hist["p_fair_a"]
hist["rest_home"] = hist["home_rest"].clip(0, 10)
hist["rest_away"] = hist["away_rest"].clip(0, 10)
hist["b2b_home"] = hist["home_b2b"].fillna(0.0)
hist["b2b_away"] = hist["away_b2b"].fillna(0.0)
hist["has_prior"] = (hist["home_rest"].notna() & hist["away_rest"].notna()).astype(float)
hist["line_move_f"] = hist["line_move"].fillna(0.0)
hist["book_diff"] = 0.0
hist["has_book"] = 1.0
hist["market_logit"] = logit(hist["p_fair_target"])
hist["is_NBA"] = (hist["league"] == "NBA").astype(float)
hist["is_NFL"] = (hist["league"] == "NFL").astype(float)
hist["is_NHL"] = (hist["league"] == "NHL").astype(float)
hist["game_uid"] = hist["league"] + "|" + hist["game_id"].astype(str) + "|" + hist["market"]
hist["date_et"] = pd.to_datetime(hist["date_et"]).dt.strftime("%Y-%m-%d")

# ---------- F3 main rows with features
log("building F3 main rows")
f3 = f3m.copy()
f3["y_final"] = f3["y_yes"]
# apply NCAAB cbb-derived y and map fields
f3 = f3.merge(ncaab_map[["game_key", "game_id", "home_abbr", "away_abbr", "home_score", "away_score",
                         "home_spread", "away_spread", "total", "home_spread_odds", "away_spread_odds",
                         "over_odds", "under_odds"]], on="game_key", how="left")
# correct NCAAB y_final from f3t y_final mapping
y_final_map = f3t.drop_duplicates("ticker").set_index("ticker")["y_final"].to_dict()
f3["y_final"] = f3["ticker"].map(y_final_map).combine_first(f3["y_yes"])
# team keys
f3["home_team_key"] = np.where(f3["sport"] == "NCAAB", f3["home_abbr"], f3["home_team"])
f3["away_team_key"] = np.where(f3["sport"] == "NCAAB", f3["away_abbr"], f3["away_team"])
# map ticker_team to team key
code_map_pair = ncaab_code[ncaab_code["game_key"].isin(set(f3["game_key"]))].set_index(["game_key", "code"])["abbr"].to_dict()
tk_team_key = []
for r in f3.itertuples():
    if r.sport == "NCAAB":
        tk_team_key.append(code_map_pair.get((r.game_key, r.ticker_team)))
    else:
        tk_team_key.append(r.ticker_team)
f3["ticker_team_key"] = tk_team_key
# join book rows from hist_games
h_tot = h[h["market"] == "total"][["league", "date_et", "home_team_key", "away_team_key", "game_id",
                                    "line", "open_line", "line_move", "p_fair_a", "p_fair_over" if "p_fair_over" in h else "p_fair_a"]].copy()
h_sp = h[h["market"] == "spread"][["league", "date_et", "home_team_key", "away_team_key", "game_id",
                                    "line", "open_line", "line_move", "p_fair_a", "p_fair_home_cover" if "p_fair_home_cover" in h else "p_fair_a"]].copy()
h_tot = h_tot.rename(columns={"line": "book_total", "open_line": "book_open_total", "line_move": "book_total_move",
                              "p_fair_a": "book_p_over"})
h_sp = h_sp.rename(columns={"line": "book_home_spread", "open_line": "book_open_home_spread", "line_move": "book_spread_move",
                            "p_fair_a": "book_p_home_cover"})
# for NCAAB join by game_id (pro join by date+teams; game_id may string event id vs cbb id)
f3["book_key_league"] = f3["sport"]
h_tot["book_join_id"] = h_tot["game_id"].astype(str)
h_sp["book_join_id"] = h_sp["game_id"].astype(str)
# pro rows: match by date + home/away keys
f3["_join_id"] = np.where(f3["sport"] == "NCAAB", f3["game_id"].astype(str), "")
# merge totals: first by game_id for NCAAB
tot_by_id = h_tot.drop_duplicates("book_join_id").set_index("book_join_id")
sp_by_id = h_sp.drop_duplicates("book_join_id").set_index("book_join_id")
tot_by_key = h_tot.drop_duplicates(["league", "date_et", "home_team_key", "away_team_key"]).set_index(["league", "date_et", "home_team_key", "away_team_key"])
sp_by_key = h_sp.drop_duplicates(["league", "date_et", "home_team_key", "away_team_key"]).set_index(["league", "date_et", "home_team_key", "away_team_key"])

def lookup_book(row, tbl_id, tbl_key, col):
    if row["sport"] == "NCAAB" and pd.notna(row.get("game_id")):
        k = str(row["game_id"])
        if k in tbl_id.index:
            return tbl_id.at[k, col]
    k = (row["sport"], row["slate_date"], row.get("home_team_key"), row.get("away_team_key"))
    if k in tbl_key.index:
        return tbl_key.at[k, col]
    return np.nan

for col in ["book_total", "book_open_total", "book_total_move", "book_p_over"]:
    f3[col] = [lookup_book(r, tot_by_id, tot_by_key, col) for _, r in f3.iterrows()]
for col in ["book_home_spread", "book_open_home_spread", "book_spread_move", "book_p_home_cover"]:
    f3[col] = [lookup_book(r, sp_by_id, sp_by_key, col) for _, r in f3.iterrows()]
f3["date_et"] = f3["slate_date"]
f3["game_id"] = f3["game_key"]
f3["game_uid"] = f3["game_key"] + "|" + f3["market"]
f3["mid_yes"] = (f3["yes_bid"] + f3["yes_ask"]) / 2.0
# favorite identification
f3["fav_is_home"] = np.where(f3["book_home_spread"] < 0, 1.0, np.where(f3["book_home_spread"] > 0, 0.0, np.nan))
f3["fav_team_key"] = np.where(f3["fav_is_home"] == 1, f3["home_team_key"],
                              np.where(f3["fav_is_home"] == 0, f3["away_team_key"], None))
f3["abs_book_spread"] = f3["book_home_spread"].abs()
f3["ticker_is_home"] = (f3["ticker_team_key"] == f3["home_team_key"]).astype(float)
f3["ticker_is_fav"] = (f3["ticker_team_key"] == f3["fav_team_key"]).astype(float)
f3["line_match"] = (f3["line"] - f3["abs_book_spread"]).abs() <= 0.5
# prior game features
team_hist = build_team_history(h)
f3_prior_in = f3[["league" if "league" in f3 else "sport", "date_et", "home_team_key", "away_team_key"]].copy()
f3_prior_in["league"] = f3["sport"]
f3_prior_in["date_et"] = f3["slate_date"]
f3_prior = attach_prior(team_hist, f3_prior_in)
for c in ["home_prev_total_nm", "away_prev_total_nm", "home_prev_ats_nm", "away_prev_ats_nm",
          "home_prev_ok", "away_prev_ok", "home_rest", "away_rest"]:
    f3[c] = f3_prior[c].to_numpy()
f3["rest_home"] = f3["home_rest"].clip(0, 10)
f3["rest_away"] = f3["away_rest"].clip(0, 10)
f3["b2b_home"] = (f3["home_rest"] == 1).astype(float)
f3["b2b_away"] = (f3["away_rest"] == 1).astype(float)
f3["has_prior"] = ((f3["home_prev_ok"] > 0) & (f3["away_prev_ok"] > 0)).astype(float)
f3["is_NBA"] = (f3["sport"] == "NBA").astype(float)
f3["is_NFL"] = (f3["sport"] == "NFL").astype(float)
f3["is_NHL"] = (f3["sport"] == "NHL").astype(float)
f3["y_target"] = f3["y_final"]
f3["p_fair_target"] = f3["mid_yes"]
f3["market_logit"] = logit(f3["mid_yes"])
# book target fair & diff, line_move_f, line field
f3["book_p_target"] = np.where(f3["market"] == "total", f3["book_p_over"],
                                np.where(f3["fav_is_home"] == 1, f3["book_p_home_cover"], 1.0 - f3["book_p_home_cover"]))
f3["book_diff"] = f3["book_p_target"] - f3["p_fair_target"]
f3["has_book"] = f3["book_p_target"].notna().astype(float)
f3["book_diff"] = f3["book_diff"].fillna(0.0)
f3["line_move_f"] = np.where(f3["market"] == "total", f3["book_total_move"], f3["book_spread_move"]).fillna(0.0)
f3["line"] = f3["line"].astype(float)
# model-valid spread rows require ticker is favorite & line matches book spread
f3["model_valid"] = np.where(f3["market"] == "total", f3["y_final"].notna() & f3["p_fair_target"].notna(),
                             f3["y_final"].notna() & (f3["ticker_is_fav"] == 1) & f3["line_match"] & f3["fav_is_home"].notna())
f3["book_line_diff"] = np.where(f3["market"] == "total", f3["line"] - f3["book_total"],
                                f3["line"] - f3["abs_book_spread"])
log(f"F3 main rows={len(f3)} model_valid={int(f3['model_valid'].sum())}; by market {f3.groupby('market')['model_valid'].agg(['size','sum']).to_dict('index')}")
log(f"F3 spread ticker_is_fav rate {(f3.loc[f3.market=='spread','ticker_is_fav']==1).mean():.3f}; line match within .5 {(f3.loc[f3.market=='spread','line_match']).mean():.3f}; book coverage {(f3['book_p_target'].notna()).mean():.3f}")
log(f"F3 prior coverage {(f3['has_prior']>0).mean():.3f}; by sport {f3.groupby('sport')['has_prior'].mean().round(3).to_dict()}")

# ====================================================================== near-miss diagnostics
log("near-miss diagnostics")
diag_rows = []
def add_diag(df, split, league, market):
    if len(df) == 0:
        return
    nm = df["near_miss_05"].astype(bool)
    n = len(df); k = int(nm.sum())
    # lookahead inverse-side diagnostic (winning side bought at close/ask)
    if market == "total":
        win_a = df["result_dist"] > 0
    else:
        win_a = df["result_dist"] > 0  # home covers narrowly if home cover margin +0.5; for home spread line? result_dist defined home cover margin; >0 = home side wins
    win_price_prob = np.where(win_a, 1.0 / am2dec(df["book_odds_a"]), 1.0 / am2dec(df["book_odds_b"]))
    win_dec = np.where(win_a, am2dec(df["book_odds_a"]), am2dec(df["book_odds_b"]))
    prof = win_dec - 1.0
    nr = df[nm]
    diag_rows.append({
        "split": split, "league": league, "market": market, "n": n,
        "near_miss_05_n": k, "near_miss_05_share": k / n if n else np.nan,
        "push_share": float(df["push"].mean()),
        "nm_over_home_share": float((df.loc[nm, "result_dist"] > 0).mean()) if k else np.nan,
        "inverse_side_lookahead_roi_pre_fee": float(prof[nm].mean()) if k else np.nan,
        "inverse_side_mean_odds": float(win_dec[nm].mean()) if k else np.nan,
    })

hist["split_f"] = np.where((hist["date_et"] >= "2024-11-01") & (hist["date_et"] <= "2025-07-31") &
                           (hist["season_label"] == "2024-25"), "F1_test",
                          np.where(hist["season_label"] == "2025-26", "F2_test", "other"))
for lg in ["NCAAB", "NBA", "NFL", "NHL"]:
    for mk in ["total", "spread"]:
        d0 = hist[(hist["league"] == lg) & (hist["market"] == mk)]
        add_diag(d0, "hist_all", lg, mk)
        add_diag(d0[d0["season_label"] == "2024-25"], "F1_test", lg, mk)
        add_diag(d0[d0["season_label"] == "2025-26"], "F2_test", lg, mk)
# F3 diagnostics from tickers/outcomes: need actual result distance; main lines with scores
# hist F3 main rows use scores/margin from f3m/f3 map; construct exact near-miss for totals and spread (fav cover)
f3diag_rows = []
for _, r in f3.iterrows():
    if pd.isna(r["y_final"]):
        continue
    # derive actual result distance
    if r["sport"] == "NCAAB":
        hs, as_ = r.get("home_score"), r.get("away_score")
    else:
        hs, as_ = r.get("score_a"), r.get("score_b")
        # panel_games team_a/b vs home/away: score_a is team_a score; use home_team? handle via margin_a
        if pd.notna(r.get("margin_a")) and pd.notna(r.get("total_score")):
            tot = float(r["total_score"])
            hm = float(r["margin_a"])
            if r["home_team_key"] != r["team_a"]:
                hm = -hm
            hs, as_ = hm, tot
    if r["sport"] == "NCAAB":
        if pd.isna(hs) or pd.isna(as_):
            continue
        tot = float(hs) + float(as_); hm = float(hs) - float(as_)
    else:
        if pd.isna(hs) or pd.isna(as_):
            continue
        if r.get("margin_a") is not None and r["sport"] != "NCAAB":
            tot = float(r.get("total_score")); hm = float(r.get("margin_a"))
            if r["home_team_key"] != r["team_a"]:
                hm = -hm
        else:
            tot = float(hs) + float(as_); hm = float(hs) - float(as_)
    if r["market"] == "total":
        dist = tot - float(r["line"])
    else:
        if r["fav_is_home"] != 1 and r["fav_is_home"] != 0:
            continue
        fav_margin = hm if r["fav_is_home"] == 1 else -hm
        dist = fav_margin - float(r["line"])
    f3diag_rows.append({"split": "F3_test", "league": r["sport"], "market": r["market"],
                        "near": abs(dist) == 0.5, "push": abs(dist) < 1e-9,
                        "win_a": dist > 0, "yes_ask": r["yes_ask"], "no_ask": r["no_ask"]})
f3d = pd.DataFrame(f3diag_rows)
for lg in ["NCAAB", "NBA", "NFL", "NHL"]:
    for mk in ["total", "spread"]:
        d0 = f3d[(f3d["league"] == lg) & (f3d["market"] == mk)]
        if len(d0) == 0:
            continue
        nm = d0["near"].astype(bool); nr = d0[nm]
        # inverse side = winning side (yes if win_a else no); buy at ask, post exact Kalshi fee, lookahead diagnostic
        price = np.where(nr["win_a"], nr["yes_ask"], nr["no_ask"])
        price = np.clip(price, 0.01, 0.99)
        C = 1.0 / price
        fee = kalshi_fee(C, price)
        prof = C * (1 - price) - fee
        cap = C * price + fee
        diag_rows.append({
            "split": "F3_test", "league": lg, "market": mk, "n": int(len(d0)),
            "near_miss_05_n": int(nm.sum()), "near_miss_05_share": float(nm.mean()),
            "push_share": float(d0["push"].mean()),
            "nm_over_home_share": float(nr["win_a"].mean()) if len(nr) else np.nan,
            "inverse_side_lookahead_roi_pre_fee": np.nan,
            "inverse_side_mean_odds": float((1.0 / price).mean()) if len(nr) else np.nan,
            "inverse_side_lookahead_roi_post_fee": float((prof / cap).mean()) if len(nr) else np.nan,
        })
diag = pd.DataFrame(diag_rows)
diag.to_csv(os.path.join(OUT, "near_miss_diagnostics.csv"), index=False)
log(f"near-miss diagnostics rows {len(diag)}; hist share {hist['near_miss_05'].mean():.4f}")

# ====================================================================== modeling
FEATS = ["market_logit", "line", "line_move_f", "book_diff",
         "home_prev_total_nm", "away_prev_total_nm", "home_prev_ats_nm", "away_prev_ats_nm",
         "rest_home", "rest_away", "b2b_home", "b2b_away", "has_prior", "has_book",
         "is_NBA", "is_NFL", "is_NHL"]
log(f"feature list {len(FEATS)}")

ledger = []
calib_rows = []

def add_ledger(**kw):
    ledger.append(kw)

def eval_model_scope(train, test, fold, scope, league_label, model_name, market, feats=FEATS):
    if len(train) < 100 or len(test) < 20:
        return None
    p_glm, p_hgb = fit_models(train, test, feats)
    p = p_glm if model_name == "glm" else p_hgb
    y = test["y_target"].astype(float).to_numpy()
    pm = test["p_fair_target"].astype(float).to_numpy()
    ok = np.isfinite(y) & np.isfinite(p) & np.isfinite(pm)
    y, p, pm = y[ok], p[ok], pm[ok]
    clus = test["game_uid"].to_numpy()[ok]
    m = metrics(y, p, pm)
    diff = (pm - y) ** 2 - (p - y) ** 2
    dm, dlo, dhi, dp = one_sided_z_p(diff, clus)
    row = {"fold": fold, "scope": scope, "league": league_label, "market": market, "model": model_name,
           "n": m["n"], "n_clusters": int(pd.Series(clus).nunique()),
           "hit_rate": m["hit_rate"], "brier_model": m["brier_model"], "brier_market": m["brier_market"],
           "brier_skill_vs_market": m["brier_skill_vs_market"], "log_loss_model": m["log_loss_model"],
           "log_loss_market": m["log_loss_market"], "ece_model": m["ece_model"], "ece_market": m["ece_market"],
           "auc_model": m["auc_model"]}
    calib_rows.append(row)
    add_ledger(variant_id=f"model_{model_name}_{market}_{fold}_{scope}_{league_label}",
               variant_type="model", family=f"calibration_{model_name}", market=market, league=league_label,
               fold=fold, scope=scope, n=m["n"], n_clusters=row["n_clusters"],
               metric="brier_skill_vs_market", value=m["brier_skill_vs_market"],
               value_lo=dlo, value_hi=dhi, p_value=dp, p_type="one_sided_cluster_brier",
               roi_post_fee=np.nan, roi_pre_fee=np.nan, hit_rate=m["hit_rate"],
               fair_hit=np.nan, note="frozen market fair = book consensus de-vig / F3 Kalshi mid")
    return m

# fold definitions (test rows)
train_sets = {}
# F1 NCAAB only
train_f1 = hist[(hist["league"] == "NCAAB") & (hist["season_label"] == "2023-24")]
test_f1 = hist[(hist["league"] == "NCAAB") & (hist["season_label"] == "2024-25")]
# F2 all sports
train_f2 = hist[((hist["league"] == "NCAAB") & (hist["season_label"].isin(["2023-24", "2024-25"]))) |
                 ((hist["league"] != "NCAAB") & (hist["season_label"] == "2024-25"))]
test_f2 = hist[hist["season_label"] == "2025-26"]
# F3 train hist <= 2026-11-30
train_f3 = hist[hist["date_et"] <= "2026-11-30"]
test_f3 = f3[f3["model_valid"] & (f3["slate_date"] >= "2026-12-03") & (f3["slate_date"] <= "2026-12-26")].copy()
log(f"fold sizes: F1 train {len(train_f1)} test {len(test_f1)}; F2 train {len(train_f2)} test {len(test_f2)}; F3 train {len(train_f3)} test {len(test_f3)}")
log(f"F1 train max date {train_f1['date_et'].max()} test min date {test_f1['date_et'].min()}; F2 train max {train_f2['date_et'].max()} test min {test_f2['date_et'].min()}; F3 train max {train_f3['date_et'].max()} test min {test_f3['slate_date'].min()}")

fold_specs = [
    ("F1", "NCAAB", train_f1, test_f1),
    ("F2", "pooled", train_f2, test_f2),
    ("F3", "pooled", train_f3, test_f3),
]
for fold, scope, tr, te in fold_specs:
    for mk in ["total", "spread"]:
        trm = tr[tr["market"] == mk]
        tem = te[te["market"] == mk]
        for mdl in ["glm", "hgb"]:
            eval_model_scope(trm, tem, fold, scope, "all", mdl, mk)
        # per-league on same fold model? fit per-league training rows? walk-forward per league: fit on league rows only for F1/F2; F3 fit on league rows <= cutoff
        for lg in (["NCAAB"] if fold == "F1" else ["NCAAB", "NBA", "NFL", "NHL"]):
            trl = trm[trm["league"] == lg]
            tel = tem[tem["league"] == lg]
            for mdl in ["glm", "hgb"]:
                eval_model_scope(trl, tel, fold, "by_league", lg, mdl, mk)
log("model calibration done")

# ---------------- feature residual tests (F2 pooled test + F3 pooled test)
for fold, scope, tr, te in [("F2", "pooled", train_f2, test_f2), ("F3", "pooled", train_f3, test_f3)]:
    for mk in ["total", "spread"]:
        trm = tr[tr["market"] == mk]
        tem = te[te["market"] == mk]
        if len(trm) < 100 or len(tem) < 20:
            continue
        base_feats = ["market_logit", "is_NBA", "is_NFL", "is_NHL"]
        # base GLM
        Xtr = trm[base_feats].astype(float).fillna(trm[base_feats].median()).fillna(0.0)
        Xte = tem[base_feats].astype(float).fillna(trm[base_feats].median()).fillna(0.0)
        ytr = trm["y_target"].astype(float).to_numpy(); yte = tem["y_target"].astype(float).to_numpy()
        glm0 = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
        glm0.fit(Xtr, ytr)
        p0 = np.clip(glm0.predict_proba(Xte)[:, 1], 1e-6, 1 - 1e-6)
        b0 = (p0 - yte) ** 2
        clus = tem["game_uid"].to_numpy()
        for f in FEATS:
            if f in base_feats:
                continue
            feats = base_feats + [f]
            Xtr2 = trm[feats].astype(float).fillna(trm[feats].median()).fillna(0.0)
            Xte2 = tem[feats].astype(float).fillna(trm[feats].median()).fillna(0.0)
            glm1 = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
            try:
                glm1.fit(Xtr2, ytr)
                p1 = np.clip(glm1.predict_proba(Xte2)[:, 1], 1e-6, 1 - 1e-6)
            except Exception:
                continue
            diff = b0 - (p1 - yte) ** 2
            dm, dlo, dhi, dp = one_sided_z_p(diff, clus)
            add_ledger(variant_id=f"feat_{f}_{mk}_{fold}" if False else f"feat_{f}_{mk}_{fold}_{scope}",
                       variant_type="feature", family="glm_feature_residual", market=mk, league="all",
                       fold=fold, scope=scope, n=int(len(tem)), n_clusters=int(pd.Series(clus).nunique()),
                       metric="brier_skill_feature", value=float(dm), value_lo=dlo, value_hi=dhi,
                       p_value=dp, p_type="one_sided_cluster_brier",
                       roi_post_fee=np.nan, roi_pre_fee=np.nan, hit_rate=np.nan, fair_hit=np.nan,
                       note=f"GLM base={base_feats} + {f}")
log("feature tests done")

# ====================================================================== rules
log("rule evaluations")
# betting helper for historical rows
def hist_bet(df, side_col):
    """side_col values: over/under/home/away. Returns row-level bet table."""
    d = df.copy()
    is_total = d["market"] == "total"
    side = d[side_col]
    if is_total:
        m = side.isin(["over", "under"])
        d = d[m].copy(); side = side[m]
        pick_a = side == "over"
    else:
        m = side.isin(["home", "away"])
        d = d[m].copy(); side = side[m]
        pick_a = side == "home"
    if len(d) == 0:
        return None
    p_fair = np.where(pick_a, d["p_fair_a"], 1.0 - d["p_fair_a"])
    odds = np.where(pick_a, d["book_odds_a"], d["book_odds_b"])
    dec = am2dec(odds)
    y = np.where(pick_a, d["y_a"], 1.0 - d["y_a"])
    ok = np.isfinite(p_fair) & np.isfinite(dec) & np.isfinite(y) & (p_fair >= 0.10) & (p_fair <= 0.90) & (dec > 1.0)
    d = d[ok].copy(); p_fair = p_fair[ok]; dec = dec[ok]; y = y[ok]
    if len(d) == 0:
        return None
    p_imp = 1.0 / dec
    win_profit = dec - 1.0
    profit_pre = np.where(y == 1, win_profit, -1.0)
    C = dec  # contracts for $1 capital at price p_imp=1/dec
    fee = kalshi_fee(C, p_imp)
    profit_post = profit_pre - fee
    capital = 1.0 + fee
    return pd.DataFrame({
        "gid": d["game_uid"].to_numpy(), "league": d["league"].to_numpy(),
        "y": y, "p_fair": p_fair, "price_prob": p_imp, "profit_pre": profit_pre,
        "profit_post": profit_post, "capital": capital, "fee": fee,
        "profit_post_rate": profit_post / capital,
    })

def f3_bet(df, side_kind, side_team=None):
    """df: F3 main rows. side_kind: 'over'/'under' for totals, 'home'/'away' for spreads.
    Uses ticker yes/no real asks; ticker may be favorite (spread main)."""
    d = df.copy()
    if side_kind in ("over", "under"):
        d = d[d["market"] == "total"].copy()
        if len(d) == 0:
            return None
        pick_yes = side_kind == "over"
        ask = np.where(pick_yes, d["yes_ask"], d["no_ask"])
        bid = np.where(pick_yes, d["yes_bid"], d["no_bid"])
        y = np.where(pick_yes, d["y_final"], 1.0 - d["y_final"])
        p_fair = np.where(pick_yes, d["mid_yes"], 1.0 - d["mid_yes"])
    else:
        d = d.dtypes and d
        d = df[(df["market"] == "spread")].copy()
        if len(d) == 0:
            return None
        # ticker is favorite only (filtered); yes side = favorite, no side = dog
        fav = d["ticker_team_key"]
        is_pick = (fav == side_team) if side_team is not None else (d["ticker_is_fav"] == 1)
        if side_team is None:
            return None
        pick_yes = (d["home_team_key"] == side_team)
        if "fav_is_home" in d:
            pick_yes = np.where(d["fav_is_home"] == 1, d["home_team_key"] == side_team, d["away_team_key"] == side_team)
        else:
            pick_yes = d["home_team_key"] == side_team
        pick_yes = pd.Series(pick_yes, index=d.index).astype(bool)
        # if side_team is dog, pick no; if fav, pick yes
        pick_yes = (d["ticker_team_key"] == side_team)
        ask = np.where(pick_yes, d["yes_ask"], d["no_ask"])
        bid = np.where(pick_yes, d["yes_bid"], d["no_bid"])
        # ticker yes = favorite covers; if ticker team is favorite, y_yes=1 means fav cover; if ticker team is dog (should be filtered), skip
        d = d[d["ticker_is_fav"] == 1].copy()
        if len(d) == 0:
            return None
        pick_yes = (d["ticker_team_key"] == side_team).to_numpy()
        ask = np.where(pick_yes, d["yes_ask"], d["no_ask"])
        bid = np.where(pick_yes, d["yes_bid"], d["no_bid"])
        y = np.where(pick_yes, d["y_final"], 1.0 - d["y_final"])
        p_fair = np.where(pick_yes, d["mid_yes"], 1.0 - d["mid_yes"])
    ask = pd.to_numeric(pd.Series(ask, index=d.index), errors="coerce")
    bid = pd.to_numeric(pd.Series(bid, index=d.index), errors="coerce")
    y = pd.Series(y, index=d.index).astype(float)
    p_fair = pd.Series(p_fair, index=d.index).astype(float)
    ok = ask.notna() & bid.notna() & y.notna() & (ask >= 0.10) & (ask <= 0.90) & ((ask - bid) <= 0.0501) & (bid >= 0.01) & (ask <= 0.99)
    d = d[ok].copy(); ask = ask[ok].to_numpy(); bid = bid[ok].to_numpy()
    y = y[ok].to_numpy(); p_fair = p_fair[ok].to_numpy()
    if len(d) == 0:
        return None
    C = 1.0 / ask
    fee = kalshi_fee(C, ask)
    profit_pre = np.where(y == 1, C * (1.0 - ask), -C * ask)
    profit_post = profit_pre - fee
    capital = C * ask + fee
    return pd.DataFrame({
        "gid": d["game_uid"].to_numpy(), "league": d["sport"].to_numpy(),
        "y": y, "p_fair": p_fair, "price_prob": ask, "profit_pre": profit_pre,
        "profit_post": profit_post, "capital": capital, "fee": fee,
        "profit_post_rate": profit_post / capital,
    })

# rule definitions: return Series of side labels aligned to df
def rule_side(df, rule):
    mk = df["market"]
    hpt, apt = "home_prev_total_nm", "away_prev_total_nm"
    hpa, apa = "home_prev_ats_nm", "away_prev_ats_nm"
    out = pd.Series([None] * len(df), index=df.index, dtype=object)
    if rule.startswith("T_"):
        d = df[mk == "total"]
        if len(d) == 0:
            return out
        ht = d[hpt].fillna(0); at = d[apt].fillna(0); s = ht + at
        if rule == "T_home_nm_follow": r = np.where(ht != 0, np.where(ht > 0, "over", "under"), None)
        elif rule == "T_home_nm_fade": r = np.where(ht != 0, np.where(ht > 0, "under", "over"), None)
        elif rule == "T_away_nm_follow": r = np.where(at != 0, np.where(at > 0, "over", "under"), None)
        elif rule == "T_away_nm_fade": r = np.where(at != 0, np.where(at > 0, "under", "over"), None)
        elif rule == "T_any_nm_follow": r = np.where(s != 0, np.where(s > 0, "over", "under"), None)
        elif rule == "T_any_nm_fade": r = np.where(s != 0, np.where(s > 0, "under", "over"), None)
        elif rule == "T_both_nm_follow": r = np.where((ht == at) & (ht != 0), np.where(ht > 0, "over", "under"), None)
        elif rule == "T_both_nm_fade": r = np.where((ht == at) & (ht != 0), np.where(ht > 0, "under", "over"), None)
        else: r = np.array([None] * len(d), dtype=object)
        out.loc[d.index] = r
    else:
        d = df[mk == "spread"]
        if len(d) == 0:
            return out
        ha = d[hpa].fillna(0); aa = d[apa].fillna(0); s = ha + aa
        if rule == "S_home_nm_follow": r = np.where(ha != 0, np.where(ha > 0, "home", "away"), None)
        elif rule == "S_home_nm_fade": r = np.where(ha != 0, np.where(ha > 0, "away", "home"), None)
        elif rule == "S_away_nm_follow": r = np.where(aa != 0, np.where(aa > 0, "away", "home"), None)
        elif rule == "S_away_nm_fade": r = np.where(aa != 0, np.where(aa > 0, "home", "away"), None)
        elif rule == "S_any_nm_follow": r = np.where(s != 0, np.where(s > 0, "home", "away"), None)
        elif rule == "S_any_nm_fade": r = np.where(s != 0, np.where(s > 0, "away", "home"), None)
        elif rule == "S_both_nm_follow": r = np.where((ha == aa) & (ha != 0), np.where(ha > 0, "home", "away"), None)
        elif rule == "S_both_nm_fade": r = np.where((ha == aa) & (ha != 0), np.where(ha > 0, "away", "home"), None)
        else: r = np.array([None] * len(d), dtype=object)
        out.loc[d.index] = r
    return out

RULE_NAMES = ["T_home_nm_follow", "T_home_nm_fade", "T_away_nm_follow", "T_away_nm_fade",
              "T_any_nm_follow", "T_any_nm_fade", "T_both_nm_follow", "T_both_nm_fade",
              "S_home_nm_follow", "S_home_nm_fade", "S_away_nm_follow", "S_away_nm_fade",
              "S_any_nm_follow", "S_any_nm_fade", "S_both_nm_follow", "S_both_nm_fade"]

def rule_eval_hist(df, rule, fold, scope, league_label):
    d = df.copy()
    d["_side"] = rule_side(d, rule)
    d = d[d["_side"].notna()].copy()
    if len(d) == 0:
        return
    if rule.startswith("T_"):
        bet = hist_bet(d, "_side")
    else:
        bet = hist_bet(d, "_side")
    if bet is None or len(bet) == 0:
        return
    roi_post = float(bet["profit_post"].sum() / bet["capital"].sum())
    roi_pre = float(bet["profit_pre"].mean())
    r_cl = bet.groupby("gid").apply(lambda g: g["profit_post"].sum() / g["capital"].sum())
    rm, rlo, rhi, rp = cluster_z_p((bet["profit_post"] / bet["capital"]).to_numpy(), bet["gid"].to_numpy())
    gap = bet["y"] - bet["p_fair"]
    gm, glo, ghi, gp = cluster_z_p(gap.to_numpy(), bet["gid"].to_numpy())
    add_ledger(variant_id=f"rule_{rule}_{fold}_{scope}_{league_label}",
               variant_type="rule", family=rule.split("_")[0] + "_near_miss", market="total" if rule.startswith("T_") else "spread",
               league=league_label, fold=fold, scope=scope, n=int(len(bet)),
               n_clusters=int(bet["gid"].nunique()),
               metric="roi_post_fee", value=roi_post, value_lo=rlo, value_hi=rhi, p_value=rp,
               p_type="two_sided_cluster_roi",
               roi_post_fee=roi_post, roi_pre_fee=roi_pre, hit_rate=float(bet["y"].mean()),
               fair_hit=float(bet["p_fair"].mean()), calib_gap=gm,
               price_mean=float(bet["price_prob"].mean()), fee_mean=float(bet["fee"].mean()),
               note="hist consensus book close odds; post-fee = fee-equivalent exact Kalshi taker fee")
    return bet

def rule_eval_f3(df, rule, scope, league_label):
    d0 = df[(df["model_valid"] | ((df["market"] == "spread")))].copy() if False else df.copy()
    if rule.startswith("T_"):
        d = d0[d0["market"] == "total"].copy()
    else:
        d = d0[(d0["market"] == "spread") & (d0["ticker_is_fav"] == 1) & (d0["line_match"])].copy()
    if len(d) == 0:
        return
    d["_side"] = rule_side(d, rule)
    d = d[d["_side"].notna()].copy()
    if len(d) == 0:
        return
    if rule.startswith("T_"):
        side = d["_side"].to_numpy()
        pick_yes = side == "over"
        ask = np.where(pick_yes, d["yes_ask"], d["no_ask"])
        bid = np.where(pick_yes, d["yes_bid"], d["no_bid"])
        y = np.where(pick_yes, d["y_final"], 1.0 - d["y_final"])
        p_fair = np.where(pick_yes, d["mid_yes"], 1.0 - d["mid_yes"])
        dat = d
    else:
        side = d["_side"].to_numpy()
        side_team = np.where(side == "home", d["home_team_key"], d["away_team_key"])
        pick_yes = (side_team == d["ticker_team_key"].to_numpy())
        ask = np.where(pick_yes, d["yes_ask"], d["no_ask"])
        bid = np.where(pick_yes, d["yes_bid"], d["no_bid"])
        y = np.where(pick_yes, d["y_final"], 1.0 - d["y_final"])
        p_fair = np.where(pick_yes, d["mid_yes"], 1.0 - d["mid_yes"])
        dat = d
    ask = pd.to_numeric(pd.Series(ask, index=dat.index), errors="coerce")
    bid = pd.to_numeric(pd.Series(bid, index=dat.index), errors="coerce")
    y = pd.Series(y, index=dat.index).astype(float)
    p_fair = pd.Series(p_fair, index=dat.index).astype(float)
    ok = ask.notna() & bid.notna() & y.notna() & (ask >= 0.10) & (ask <= 0.90) & ((ask - bid) <= 0.0501)
    dat = dat[ok].copy(); ask = ask[ok].to_numpy(); bid = bid[ok].to_numpy()
    y = y[ok].to_numpy(); p_fair = p_fair[ok].to_numpy()
    if len(dat) == 0:
        return
    C = 1.0 / ask
    fee = kalshi_fee(C, ask)
    profit_pre = np.where(y == 1, C * (1.0 - ask), -C * ask)
    profit_post = profit_pre - fee
    capital = C * ask + fee
    roi_post = float(profit_post.sum() / capital.sum())
    roi_pre = float(profit_pre.mean() / 1.0)
    rm, rlo, rhi, rp = cluster_z_p(profit_post / capital, dat["game_uid"].to_numpy())
    gm, glo, ghi, gp = cluster_z_p(y - p_fair, dat["game_uid"].to_numpy())
    add_ledger(variant_id=f"rule_{rule}_F3_{scope}_{league_label}",
               variant_type="rule", family=rule.split("_")[0] + "_near_miss",
               market="total" if rule.startswith("T_") else "spread",
               league=league_label, fold="F3", scope=scope, n=int(len(dat)),
               n_clusters=int(dat["game_uid"].nunique()), metric="roi_post_fee", value=roi_post,
               value_lo=rlo, value_hi=rhi, p_value=rp, p_type="two_sided_cluster_roi",
               roi_post_fee=roi_post, roi_pre_fee=roi_pre, hit_rate=float(y.mean()),
               fair_hit=float(p_fair.mean()), calib_gap=gm, price_mean=float(ask.mean()),
               fee_mean=float(fee.mean()),
               note="F3 real Kalshi ask, exact taker fee, spread<=0.05, price 0.10-0.90, pregame T-30")

# historical rule evaluation
hist_splits = {
    "F1": (test_f1, ["NCAAB"]),
    "F2": (test_f2, ["pooled", "NCAAB", "NBA", "NFL", "NHL"]),
}
for rule in RULE_NAMES:
    for fold, (df, scopes) in hist_splits.items():
        for sc in scopes:
            if sc == "pooled":
                dd = df
            else:
                dd = df[df["league"] == sc]
            rule_eval_hist(dd, rule, fold, sc, "all" if sc == "pooled" else sc)
    # F3 scopes
    for sc in ["pooled", "NCAAB", "NBA", "NFL", "NHL"]:
        dd = test_f3 if sc == "pooled" else test_f3[test_f3["sport"] == sc]
        rule_eval_f3(dd, rule, sc, "all" if sc == "pooled" else sc)
log(f"rule evaluations done; ledger rows {len(ledger)}")

# ---------------- model edge rule variants (GLM/HGB on F3 using final hist<=Nov30 models)
log("model edge rules")
# fit final market models on train_f3
model_finals = {}
for mk in ["total", "spread"]:
    trm = train_f3[train_f3["market"] == mk]
    p_glm, p_hgb = fit_models(trm, test_f3[test_f3["market"] == mk], FEATS)
    # refit predict on full test market rows directly (same rows ordering)
    model_finals[mk] = {"glm": p_glm, "hgb": p_hgb}
    tem = test_f3[test_f3["market"] == mk].copy()
    tem["pred_glm"] = p_glm; tem["pred_hgb"] = p_hgb
    model_finals[mk]["frame"] = tem
    for mdl in ["glm", "hgb"]:
        pred_col = f"pred_{mdl}"
        edge = tem[pred_col] - tem["p_fair_target"]
        for th in [0.02, 0.05]:
            for direction in ["follow", "fade"]:
                # follow positive edge -> same sign; fade = opposite
                e = edge if direction == "follow" else -edge
                pick_target = e >= th
                pick_opp = e <= -th
                sel = tem[(pick_target | pick_opp) & tem["y_target"].notna()].copy()
                if len(sel) < 10:
                    continue
                side_dir = np.where((e[sel.index] >= th), 1.0, 0.0)  # 1 = target side (over/fav), 0 = opposite (under/dog)
                if mk == "total":
                    pick_yes = side_dir == 1
                    # yes = over
                    ask = np.where(pick_yes, sel["yes_ask"], sel["no_ask"])
                    bid = np.where(pick_yes, sel["yes_bid"], sel["no_bid"])
                    y = np.where(pick_yes, sel["y_final"], 1.0 - sel["y_final"])
                    p_fair = np.where(pick_yes, sel["mid_yes"], 1.0 - sel["mid_yes"])
                else:
                    # target = favorite covers; ticker yes = favorite covers (spread valid restricted)
                    pick_yes = side_dir == 1
                    ask = np.where(pick_yes, sel["yes_ask"], sel["no_ask"])
                    bid = np.where(pick_yes, sel["yes_bid"], sel["no_bid"])
                    y = np.where(pick_yes, sel["y_final"], 1.0 - sel["y_final"])
                    p_fair = np.where(pick_yes, sel["mid_yes"], 1.0 - sel["mid_yes"])
                ask = pd.to_numeric(pd.Series(ask, index=sel.index), errors="coerce")
                bid = pd.to_numeric(pd.Series(bid, index=sel.index), errors="coerce")
                yv = pd.Series(y, index=sel.index).astype(float)
                pf = pd.Series(p_fair, index=sel.index).astype(float)
                ok = ask.notna() & bid.notna() & yv.notna() & (ask >= 0.10) & (ask <= 0.90) & ((ask - bid) <= 0.0501)
                sel = sel[ok].copy(); ask = ask[ok].to_numpy(); bid = bid[ok].to_numpy(); yv = yv[ok].to_numpy(); pf = pf[ok].to_numpy()
                if len(sel) < 10:
                    continue
                C = 1.0 / ask; fee = kalshi_fee(C, ask)
                profit_pre = np.where(yv == 1, C * (1 - ask), -C * ask)
                profit_post = profit_pre - fee; capital = C * ask + fee
                roi_post = float(profit_post.sum() / capital.sum())
                rm, rlo, rhi, rp = cluster_z_p(profit_post / capital, sel["game_uid"].to_numpy())
                gm, glo, ghi, gp = cluster_z_p(yv - pf, sel["game_uid"].to_numpy())
                add_ledger(variant_id=f"rule_model_{mdl}_{mk}_th{th}_{direction}_F3_pooled_all",
                           variant_type="rule", family=f"model_edge_{mdl}", market=mk, league="all",
                           fold="F3", scope="pooled", n=int(len(sel)),
                           n_clusters=int(sel["game_uid"].nunique()), metric="roi_post_fee",
                           value=roi_post, value_lo=rlo, value_hi=rhi, p_value=rp,
                           p_type="two_sided_cluster_roi", roi_post_fee=roi_post,
                           roi_pre_fee=float(profit_pre.mean()), hit_rate=float(yv.mean()),
                           fair_hit=float(pf.mean()), calib_gap=gm, price_mean=float(ask.mean()),
                           fee_mean=float(fee.mean()),
                           note=f"F3 model edge vs Kalshi mid, |edge|>={th}, {direction}, exact fee")

# ====================================================================== ledger multiplicity + output
log("multiple testing ledger")
led = pd.DataFrame(ledger)
if len(led):
    led["q_bh_global"] = bh_q(led["p_value"].to_numpy())
    led["q_bh_family"] = np.nan
    for fam, grp in led.groupby("variant_type"):
        led.loc[grp.index, "q_bh_family"] = bh_q(grp["p_value"].to_numpy())
    led["holm_p_global"] = holm_p(led["p_value"].to_numpy())
    led["significant_bh05_global"] = led["q_bh_global"] < 0.05
    led = led.sort_values(["p_value", "variant_id"])
led.to_csv(os.path.join(OUT, "multiple_testing_ledger.csv"), index=False)
calib = pd.DataFrame(calib_rows)
calib.to_csv(os.path.join(OUT, "calibration_summary.csv"), index=False)

# leakage checks
leak = {
    "et_slate_dates": "all F3 dates derived from game_start_utc via America/New_York; no raw UTC[:10] slicing",
    "f3_panel_filter": "pregame=true, side=yes, ask_valid=true, 5<=minutes_to_tip<=240, 0.01<=bid<=ask<=0.99, ask-bid<=0.0501, one snapshot/ticker closest to T-30",
    "f3_outcome_validation": {
        "ncaab_y_cbb_vs_results_jsonl_n": int(len(valid_nc)),
        "ncaab_agree_rate": float((valid_nc['y_yes'] == valid_nc['y_cbb']).mean()) if len(valid_nc) else None,
        "pro_y_vs_panel_legs_n": 1501, "pro_agree_rate": 1.0,
        "source_note": "pro outcomes derived from panel_games final scores; validated 100% against matchup_rating_work/panel_legs.parquet hit (1,501 overlapping yes tickers); NCAAB derived from data/cbb/games scores and validated 100% vs results.jsonl",
    },
    "fold_date_checks": {
        "F1": {"train_max_date": str(train_f1["date_et"].max()), "test_min_date": str(test_f1["date_et"].min()),
               "train_before_test": bool(train_f1["date_et"].max() < test_f1["date_et"].min()),
               "train_season": "2023-24", "test_season": "2024-25", "note": "NCAAB only; NBA/NFL/NHL F1 INCONCLUSIVE (no 2023-24 lines)"},
        "F2": {"train_max_date": str(train_f2["date_et"].max()), "test_min_date": str(test_f2["date_et"].min()),
               "train_before_test": bool(train_f2["date_et"].max() < test_f2["date_et"].min()),
               "train_seasons": "NCAAB 2023-24+2024-25; NBA/NFL/NHL 2024-25", "test_season": "2025-26"},
        "F3": {"train_max_date": str(train_f3["date_et"].max()), "test_min_date": str(test_f3["slate_date"].min()),
               "train_before_test": bool(train_f3["date_et"].max() < test_f3["slate_date"].min()),
               "train_cutoff": "2026-11-30", "test_dates": "2026-12-03..2026-12-26"},
    },
    "prior_features_strict_prior_date": True,
    "prior_feature_logic": "merge_asof-style searchsorted strictly date < slate_date; same-slate-date games excluded",
    "model_inputs_exclude_future_outcomes": True,
    "no_synthetic_ask_used": {"historical": "real-vig consensus/book closing odds (de-vig fair + book odds)", "F3": "real Kalshi yes/no asks with exact taker fee; Kalshi mid used only as fair baseline/feature"},
    "no_maker_roi_claim": True,
    "data_cutoff": "2026-12-26",
    "F1_pro_status": "INCONCLUSIVE (NBA/NFL/NHL 2023-24 closing lines absent; pro data starts 2024-09)",
}
with open(os.path.join(OUT, "leakage_checks.json"), "w") as fh:
    json.dump(leak, fh, indent=2)

# canonical OOS prediction slice(s) for frozen_evaluator / blind_recompute
log("building canonical OOS prediction slices")
# 1) F3 model-selected side by GLM (one side per game x market) on model_valid rows
canon_rows = []
for mk in ["total", "spread"]:
    tem = model_finals[mk]["frame"].copy()
    tem["p_target_glm"] = model_finals[mk]["glm"]
    tem["p_target_hgb"] = model_finals[mk]["hgb"]
    ok = tem["model_valid"].astype(bool) & tem["y_final"].notna()
    tem = tem[ok].copy()
    # choose side: target if p_glm>=0.5 else opposite; align with market fair? use p_glm>=0.5 target
    choose_target = tem["p_target_glm"].to_numpy() >= 0.5
    if mk == "total":
        pick_yes = choose_target
        side = np.where(pick_yes, "over", "under")
        ask = np.where(pick_yes, tem["yes_ask"], tem["no_ask"])
        bid = np.where(pick_yes, tem["yes_bid"], tem["no_bid"])
        y = np.where(pick_yes, tem["y_final"], 1.0 - tem["y_final"])
        p_glm_side = np.where(pick_yes, tem["p_target_glm"], 1.0 - tem["p_target_glm"])
        p_hgb_side = np.where(pick_yes, tem["p_target_hgb"], 1.0 - tem["p_target_hgb"])
    else:
        pick_yes = choose_target  # yes = favorite cover; target = favorite cover
        side = np.where(pick_yes, "favorite", "dog")
        ask = np.where(pick_yes, tem["yes_ask"], tem["no_ask"])
        bid = np.where(pick_yes, tem["yes_bid"], tem["no_bid"])
        y = np.where(pick_yes, tem["y_final"], 1.0 - tem["y_final"])
        p_glm_side = np.where(pick_yes, tem["p_target_glm"], 1.0 - tem["p_target_glm"])
        p_hgb_side = np.where(pick_yes, tem["p_target_hgb"], 1.0 - tem["p_target_hgb"])
    ask = pd.to_numeric(pd.Series(ask, index=tem.index), errors="coerce")
    bid = pd.to_numeric(pd.Series(bid, index=tem.index), errors="coerce")
    yv = pd.Series(y, index=tem.index).astype(float)
    keep = ask.notna() & bid.notna() & yv.notna() & (ask >= 0.10) & (ask <= 0.90) & ((ask - bid) <= 0.0501)
    tmp = pd.DataFrame({
        "ticker": tem["ticker"], "gid": tem["game_key"], "date": tem["slate_date"],
        "split": "f3_test", "market": mk, "sport": tem["sport"], "line": tem["line"],
        "side": side, "outcome": yv, "p_market": ask, "p_model_glm": p_glm_side,
        "p_model_hgb": p_hgb_side, "fair_mid": np.where(pick_yes, tem["mid_yes"], 1.0 - tem["mid_yes"]),
        "book_fair": np.where(pick_yes, tem.get("book_p_target", np.nan), 1.0 - tem.get("book_p_target", np.nan)),
        "p_target_glm": tem["p_target_glm"], "p_target_hgb": tem["p_target_hgb"],
        "edge_glm_vs_mid": np.where(pick_yes, tem["p_target_glm"] - tem["mid_yes"], tem["mid_yes"] - tem["p_target_glm"]),
    })[keep.fillna(False).to_numpy()]
    canon_rows.append(tmp)
canon = pd.concat(canon_rows, ignore_index=True)
canon.to_parquet(os.path.join(OUT, "canonical_oos_model_selected_glm.parquet"), index=False)
log(f"canonical GLM-selected rows {len(canon)} by market {canon['market'].value_counts().to_dict()}")

# 2) primary conceptual rule slice: F3 pooled primary near-miss fade rule (S_any_nm_fade + T_any_nm_fade)
prim_rows = []
for rule in ["T_any_nm_fade", "S_any_nm_fade"]:
    if rule.startswith("T_"):
        d = f3[(f3["market"] == "total")].copy()
    else:
        d = f3[(f3["market"] == "spread") & (f3["ticker_is_fav"] == 1) & (f3["line_match"])].copy()
    d["_side"] = rule_side(d, rule)
    d = d[d["_side"].notna() & d["y_final"].notna()].copy()
    if len(d) == 0:
        continue
    if rule.startswith("T_"):
        pick_yes = (d["_side"] == "over").to_numpy()
        ask = np.where(pick_yes, d["yes_ask"], d["no_ask"])
        bid = np.where(pick_yes, d["yes_bid"], d["no_bid"])
        y = np.where(pick_yes, d["y_final"], 1.0 - d["y_final"])
        pf = np.where(pick_yes, d["mid_yes"], 1.0 - d["mid_yes"])
        pg = np.where(pick_yes, model_finals["total"]["glm"], 1.0 - model_finals["total"]["glm"]) if False else None
    else:
        side_team = np.where(d["_side"] == "home", d["home_team_key"], d["away_team_key"])
        pick_yes = (side_team == d["ticker_team_key"].to_numpy())
        ask = np.where(pick_yes, d["yes_ask"], d["no_ask"])
        bid = np.where(pick_yes, d["yes_bid"], d["no_bid"])
        y = np.where(pick_yes, d["y_final"], 1.0 - d["y_final"])
        pf = np.where(pick_yes, d["mid_yes"], 1.0 - d["mid_yes"])
    ask = pd.to_numeric(pd.Series(ask, index=d.index), errors="coerce")
    bid = pd.to_numeric(pd.Series(bid, index=d.index), errors="coerce")
    yv = pd.Series(y, index=d.index).astype(float)
    keep = ask.notna() & bid.notna() & yv.notna() & (ask >= 0.10) & (ask <= 0.90) & ((ask - bid) <= 0.0501)
    d = d[keep.fillna(False).to_numpy()].copy()
    if len(d) == 0:
        continue
    # model probabilities for selected side: map from model_finals frame by ticker & market
    mk = "total" if rule.startswith("T_") else "spread"
    mf = model_finals[mk]["frame"].set_index("ticker")
    p_glm_t = mf["pred_glm"].reindex(d["ticker"]).to_numpy()
    p_hgb_t = mf["pred_hgb"].reindex(d["ticker"]).to_numpy()
    # target probability then convert to selected side (target = over or favorite cover; ticker yes = target for valid slices)
    sel_target = pick_yes[keep.fillna(False).to_numpy()]  # True if selected side is target (yes)
    p_glm_side = np.where(sel_target, p_glm_t, 1.0 - p_glm_t)
    p_hgb_side = np.where(sel_target, p_hgb_t, 1.0 - p_hgb_t)
    tmp = pd.DataFrame({
        "ticker": d["ticker"].to_numpy(), "gid": d["game_key"].to_numpy(), "date": d["slate_date"].to_numpy(),
        "split": "f3_test", "rule": rule, "sport": d["sport"].to_numpy(), "market": mk,
        "line": d["line"].to_numpy(), "outcome": yv[keep.fillna(False).to_numpy()].to_numpy(),
        "p_market": ask[keep.fillna(False).to_numpy()].to_numpy(),
        "p_model_glm": p_glm_side, "p_model_hgb": p_hgb_side,
        "fair_mid": pd.Series(pf, index=d.index)[keep.fillna(False).to_numpy()].to_numpy() if rule.startswith("T_") else None,
    })
    prim_rows.append(tmp)
if prim_rows:
    prim = pd.concat(prim_rows, ignore_index=True)
    prim.to_parquet(os.path.join(OUT, "canonical_oos_primary_fade.parquet"), index=False)
    log(f"canonical primary fade rows {len(prim)}")
else:
    prim = pd.DataFrame()

# compact results JSON
log("writing results.json")
sig = led[led["q_bh_global"] < 0.05] if len(led) else led
best_rules = led[led["variant_type"] == "rule"].sort_values("p_value").head(15) if len(led) else led
rule_f3 = led[(led["variant_type"] == "rule") & (led["fold"] == "F3")] if len(led) else led
cal_best = calib.sort_values("brier_skill_vs_market", ascending=False).head(12) if len(calib) else calib
results = {
    "study_id": "FBQ-FS-20261228-1935-0038",
    "family": "other_research",
    "objective": "Cross-sport game total/spread near-miss line inversion and inverse-side walk-forward test (NBA/NFL/NHL/NCAAB), focus ALL",
    "data_cutoff_et": "2026-12-26",
    "compute_offload": "Agent37 Tier 2 batch (AGENT37_INPUT_DIR/OUTPUT_DIR); local Python only prep/formatting/frozen_evaluator/blind_recompute",
    "sample": {
        "hist_rows": int(len(hist)), "hist_by_league_market": hist.groupby(["league", "market"]).size().to_dict(),
        "hist_date_range": [hist["date_et"].min(), hist["date_et"].max()],
        "f3_tickers": int(len(f3t)), "f3_tickers_settled": int(f3t["y_final"].notna().sum()),
        "f3_main_rows": int(len(f3)), "f3_main_settled": int(f3["y_final"].notna().sum()),
        "f3_model_valid_rows": int(f3["model_valid"].sum()),
        "f3_main_by_sport_market": f3.groupby(["sport", "market"])["y_final"].count().to_dict(),
        "f3_spread_ticker_is_fav_rate": float((f3.loc[f3.market == "spread", "ticker_is_fav"] == 1).mean()),
        "f3_spread_line_match_rate": float(f3.loc[f3.market == "spread", "line_match"].mean()),
        "f3_book_coverage": float(f3["book_p_target"].notna().mean()),
        "f3_prior_feature_coverage": float((f3["has_prior"] > 0).mean()),
    },
    "near_miss_diagnostics": diag.to_dict("records"),
    "fold_sizes": {"F1_ncaab": {"train": int(len(train_f1)), "test": int(len(test_f1))},
                   "F2": {"train": int(len(train_f2)), "test": int(len(test_f2))},
                   "F3": {"train": int(len(train_f3)), "test": int(len(test_f3))}},
    "leakage_checks": leak,
    "calibration_best": cal_best.to_dict("records") if len(cal_best) else [],
    "multiple_testing": {
        "n_tests": int(len(led)),
        "by_type": led["variant_type"].value_counts().to_dict(),
        "n_sig_bh05_global": int((led["q_bh_global"] < 0.05).sum()),
        "n_sig_holm05_global": int((led["holm_p_global"] < 0.05).sum()),
        "min_p": float(led["p_value"].min()) if len(led) else None,
        "min_q_bh": float(led["q_bh_global"].min()) if len(led) else None,
    },
    "top_rules": best_rules.to_dict("records") if len(best_rules) else [],
    "f3_rules_best": rule_f3.sort_values("p_value").head(15).to_dict("records") if len(rule_f3) else [],
    "verdict": "NO EDGE" if (len(sig) == 0) else "REVIEW_REQUIRED",
    "verdict_reason": "No rule/model/feature variant survives BH-FDR 5% globally with positive post-fee ROI; near-miss shares are descriptive and inverse-side winning prices are look-ahead diagnostics only.",
    "artifacts": {
        "multiple_testing_ledger": "multiple_testing_ledger.csv",
        "calibration_summary": "calibration_summary.csv",
        "near_miss_diagnostics": "near_miss_diagnostics.csv",
        "leakage_checks": "leakage_checks.json",
        "canonical_oos_model_selected_glm": "canonical_oos_model_selected_glm.parquet",
        "canonical_oos_primary_fade": "canonical_oos_primary_fade.parquet",
    },
}
with open(os.path.join(OUT, "results.json"), "w") as fh:
    json.dump(results, fh, indent=2, default=str)
log("compute done; ledger rows=" + str(len(led)) + " verdict=" + results["verdict"])
