#!/usr/bin/env python3
"""FBQ-790 Agent37 worker: tail-calibration training objective for high-floor legs.

Reads compact derived panels from AGENT37_INPUT_DIR, fits LightGBM objective arms
(log-loss L0, upper-tail calibration penalty TAIL_CAL, focal-style tail weighting
FOCAL_TAIL) plus post-hoc isotonic calibration, evaluates chronological folds
F1/F2/F3, runs game/date-clustered bootstrap, tests new candidate variables, and
writes compact JSON + OOS predictions to AGENT37_OUTPUT_DIR.

Research only. No bets, APIs, DB writes, or secrets.
"""
from __future__ import annotations

import json
import math
import os
import time
import zlib
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.isotonic import IsotonicRegression

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
OUT_DIR.mkdir(parents=True, exist_ok=True)

SEED = 20261226
B_BOOT = 2000
FEE_RATE = 0.07
EPS = 1e-6
CLIP = 1e-4
BAND_LO, BAND_HI = 0.80, 0.95
ROUNDS = 90
BAD_MMDD = {"11-28", "11-29"}
MIN_F3_DATES = 15
MIN_F3_ROWS = 23000
MIN_BETS = 50

SPORTS = ["NBA", "NFL", "NHL", "NCAAB"]
FEATURE_SRC = [
    "f_alt_line", "f_sd", "f_z", "f_prior_over", "f_b2b", "f_pace", "f_min_sd",
    "f_pct_min24", "f_toi", "f_pp_share", "f_target_share", "f_wopr",
    "f_spread", "f_total", "f_min_mean",
]
BASE_FEATURES = [
    "logit_p", "logit_sq", "line_abs", "line_z", "market_width", "fee_ceil",
    "sport_code", "market_code",
] + FEATURE_SRC
CAND_FEATURES = ["cand_box_min_cv", "cand_box_stat_cv", "cand_duck_nbooks"]
REALVIG_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
SERIES_MAP = {
    "KXNBAPTS": ("NBA", "pts"), "KXNBAREB": ("NBA", "reb"), "KXNBAAST": ("NBA", "ast"),
    "KXNBA3PT": ("NBA", "tpm"), "KXNBASPREAD": ("NBA", "spread"),
    "KXNBATOTAL": ("NBA", "total"), "KXNBAGAME": ("NBA", "moneyline"),
    "KXNCAAMBGAME": ("NCAAB", "moneyline"), "KXNCAAMBSPREAD": ("NCAAB", "spread"),
    "KXNCAAMBTOTAL": ("NCAAB", "total"),
    "KXNHLGAME": ("NHL", "moneyline"), "KXNHLPTS": ("NHL", "points"),
    "KXNHLTOTAL": ("NHL", "total"), "KXNHLSPREAD": ("NHL", "spread"),
    "KXNFLSPREAD": ("NFL", "spread"), "KXNFLTOTAL": ("NFL", "total"),
    "KXNFLGAME": ("NFL", "moneyline"),
}
MARKET_ALIAS = {
    "points": "pts", "player_points": "pts", "pts": "pts",
    "rebounds": "reb", "player_rebounds": "reb", "reb": "reb",
    "assists": "ast", "player_assists": "ast", "ast": "ast",
    "threes": "tpm", "three_pointers": "tpm", "player_threes": "tpm", "tpm": "tpm",
    "total": "total", "spread": "spread", "moneyline": "moneyline", "game": "moneyline",
    "goals": "goals", "player_goals": "goals",
    "shots_on_goal": "shots_on_goal", "player_shots_on_goal": "shots_on_goal", "sog": "shots_on_goal",
    "receptions": "receptions", "player_receptions": "receptions",
    "receiving_yards": "rec_yds", "player_reception_yds": "rec_yds", "receiving_yds": "rec_yds",
    "rushing_yards": "rush_yds", "player_rush_yds": "rush_yds", "rushing_yds": "rush_yds",
}


def log(msg: str) -> None:
    print(f"[fbq790-worker {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def stable_seed(*parts) -> int:
    s = "|".join(str(p) for p in parts).encode("utf-8")
    return int(zlib.crc32(s) % 1000000)


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), CLIP, 1.0 - CLIP)


def logit_safe(p):
    p = clip_p(p)
    return np.log(p / (1.0 - p))


def fee_vec(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logloss_vec(y, p):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def nk_norm(s: pd.Series) -> pd.Series:
    return (s.fillna("").astype(str).str.lower()
            .str.replace(r"[^a-z0-9]", "", regex=True))


def canon_market(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.lower().str.strip().map(lambda x: MARKET_ALIAS.get(x, x))


def clean_json(obj):
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    return obj


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.clip(ranked, 0.0, 1.0)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    adj = np.empty(m)
    prev = 0.0
    for i, idx in enumerate(order):
        val = min(1.0, p[idx] * (m - i))
        prev = max(prev, val)
        adj[i] = prev
    out = np.empty(m)
    out[order] = adj
    return out


class Clusters:
    def __init__(self, values, B=B_BOOT, seed=SEED):
        codes, uniq = pd.factorize(pd.Series(values).astype(str), sort=True)
        self.codes = codes.astype(int)
        self.G = len(uniq)
        self.B = B
        rng = np.random.default_rng(seed)
        if self.G > 0:
            self.W = rng.multinomial(self.G, np.full(self.G, 1.0 / self.G),
                                     size=B).astype(np.float64)
        else:
            self.W = np.zeros((0, 0))
        self.n = np.bincount(self.codes, minlength=self.G).astype(float)

    def mean_diff(self, diff):
        diff = np.asarray(diff, dtype=float)
        if self.G == 0 or len(diff) == 0:
            return {"point": 0.0, "ci": [0.0, 0.0], "p_two": 1.0}
        s = np.bincount(self.codes, weights=diff, minlength=self.G)
        den = np.maximum(self.W @ self.n, 1e-12)
        boot = (self.W @ s) / den
        point = float(np.mean(diff))
        lo, hi = np.percentile(boot, [2.5, 97.5])
        p2 = 2.0 * min(float(np.mean(boot <= 0.0)), float(np.mean(boot >= 0.0)))
        if p2 <= 0.0:
            p2 = 1.0 / max(self.B, 1)
        return {"point": point, "ci": [float(lo), float(hi)], "p_two": float(min(1.0, p2))}

    def abs_bias_improvement(self, p_base, p_arm, y):
        p_base = np.asarray(p_base, float)
        p_arm = np.asarray(p_arm, float)
        y = np.asarray(y, float)
        if self.G == 0 or len(y) == 0:
            return {"point": 0.0, "ci": [0.0, 0.0], "p_two": 1.0}
        spb = np.bincount(self.codes, weights=p_base, minlength=self.G)
        spa = np.bincount(self.codes, weights=p_arm, minlength=self.G)
        sy = np.bincount(self.codes, weights=y, minlength=self.G)
        den = np.maximum(self.W @ self.n, 1e-12)
        bp = (self.W @ spb) / den
        ba = (self.W @ spa) / den
        by = (self.W @ sy) / den
        boot = np.abs(bp - by) - np.abs(ba - by)
        point = abs(float(p_base.mean() - y.mean())) - abs(float(p_arm.mean() - y.mean()))
        lo, hi = np.percentile(boot, [2.5, 97.5])
        p2 = 2.0 * min(float(np.mean(boot <= 0.0)), float(np.mean(boot >= 0.0)))
        if p2 <= 0.0:
            p2 = 1.0 / max(self.B, 1)
        return {"point": float(point), "ci": [float(lo), float(hi)], "p_two": float(min(1.0, p2))}

    def roi(self, profit, cost):
        profit = np.asarray(profit, float)
        cost = np.asarray(cost, float)
        tot_cost = float(cost.sum())
        if self.G == 0 or tot_cost <= 0:
            return {"point": 0.0, "ci": [0.0, 0.0], "p_one": 1.0, "p_two": 1.0,
                    "stake": 0.0, "profit": 0.0}
        sp = np.bincount(self.codes, weights=profit, minlength=self.G)
        sc = np.bincount(self.codes, weights=cost, minlength=self.G)
        den = self.W @ sc
        boot = np.where(den > 1e-12, (self.W @ sp) / np.maximum(den, 1e-12), 0.0)
        point = float(profit.sum() / tot_cost)
        lo, hi = np.percentile(boot, [2.5, 97.5])
        p1 = float(np.mean(boot <= 0.0))
        p2 = 2.0 * min(p1, float(np.mean(boot >= 0.0)))
        if p1 <= 0.0:
            p1 = 1.0 / max(self.B, 1)
        if p2 <= 0.0:
            p2 = 1.0 / max(self.B, 1)
        return {"point": point, "ci": [float(lo), float(hi)],
                "p_one": float(min(1.0, p1)), "p_two": float(min(1.0, p2)),
                "stake": tot_cost, "profit": float(profit.sum())}


# ----------------------------- data loading -----------------------------
def build_box_features(box: pd.DataFrame, pid_map: pd.DataFrame):
    box = box.copy()
    box["gid"] = box["gid"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box["date_et"] = box["date_et"].astype(str).str[:10]
    pm = pid_map.copy()
    pm["gid"] = pm["gid"].astype(str)
    pm["pid"] = pm["pid"].astype(str)
    pm["nk_pm"] = nk_norm(pm["player"])
    pm = pm[["gid", "pid", "player", "nk_pm"]].dropna(subset=["nk_pm"]).drop_duplicates(["gid", "pid"])
    box["nk_own"] = nk_norm(box["nk"]) if "nk" in box.columns else ""
    box = box.merge(pm[["gid", "pid", "nk_pm"]], on=["gid", "pid"], how="left")
    pid_to_nk = (box.loc[box["nk_own"].str.len() > 0, ["pid", "nk_own"]]
                 .drop_duplicates("pid").set_index("pid")["nk_own"].to_dict())
    pm_map = (box.loc[box["nk_pm"].notna() & (box["nk_pm"] != ""), ["pid", "nk_pm"]]
              .drop_duplicates("pid").set_index("pid")["nk_pm"].to_dict())
    pid_to_nk = {**pid_to_nk, **pm_map}
    box["nk2"] = box["nk_pm"].where(box["nk_pm"].notna() & (box["nk_pm"] != ""),
                                    box["nk_own"])
    box["nk2"] = box["nk2"].where(box["nk2"].notna() & (box["nk2"] != ""),
                                  box["pid"].map(pid_to_nk))
    box["nk2"] = box["nk2"].fillna("")
    box = box[box["nk2"] != ""].copy()
    for c in ["min", "pts", "reb", "ast", "tpm"]:
        box[c] = pd.to_numeric(box[c], errors="coerce").fillna(0.0)
    g = box.groupby(["pid", "date_et"], as_index=False).agg(
        nk2=("nk2", "first"), min=("min", "sum"), pts=("pts", "sum"),
        reb=("reb", "sum"), ast=("ast", "sum"), tpm=("tpm", "sum"))
    g = g.sort_values(["pid", "date_et"]).reset_index(drop=True)
    grp = g.groupby("pid", sort=False)
    g["prior_n"] = grp.cumcount().astype(float)
    pn = g["prior_n"].replace(0.0, np.nan)
    for c in ["min", "pts", "reb", "ast", "tpm"]:
        s = g[c].astype(float)
        cs = s.groupby(g["pid"]).cumsum() - s
        cs2 = (s * s).groupby(g["pid"]).cumsum() - s * s
        mean = cs / pn
        var = (cs2 / pn - mean * mean).clip(lower=0.0)
        sd = np.sqrt(var)
        g[f"p_{c}_mean"] = mean
        g[f"p_{c}_sd"] = sd
        g[f"p_{c}_cv"] = np.where(mean > 0, sd / mean, np.nan)
    cv_cols = [c for c in g.columns if c.startswith("p_") and c.endswith("_cv")]
    g.loc[g["prior_n"] < 3, cv_cols] = np.nan
    min_tbl = g[["nk2", "date_et", "prior_n", "p_min_mean", "p_min_sd", "p_min_cv"]].copy()
    min_tbl = min_tbl.rename(columns={
        "nk2": "nk", "date_et": "date", "p_min_mean": "cand_box_min_mean",
        "p_min_sd": "cand_box_min_sd", "p_min_cv": "cand_box_min_cv",
        "prior_n": "cand_box_prior_n"}).drop_duplicates(["nk", "date"])
    stat_frames = []
    for st in ["pts", "reb", "ast", "tpm"]:
        d = g[["nk2", "date_et", f"p_{st}_mean", f"p_{st}_sd", f"p_{st}_cv"]].copy()
        d["market"] = st
        d = d.rename(columns={
            "nk2": "nk", "date_et": "date", f"p_{st}_mean": "cand_box_stat_mean",
            f"p_{st}_sd": "cand_box_stat_sd", f"p_{st}_cv": "cand_box_stat_cv"})
        stat_frames.append(d)
    stat_tbl = pd.concat(stat_frames, ignore_index=True).drop_duplicates(["nk", "date", "market"])
    return min_tbl, stat_tbl


def build_duck_features(duck: pd.DataFrame):
    d = duck.copy()
    d["nk"] = nk_norm(d["pk"])
    d["mkt2"] = canon_market(d["mkt"])
    d["slate_date"] = d["slate_date"].astype(str).str[:10]
    d = d[d["nk"] != ""]
    agg = d.groupby(["slate_date", "nk", "mkt2"], as_index=False).agg(
        cand_duck_nbooks=("n_books", "max"),
        cand_duck_nlines=("line", "nunique"),
        cand_duck_rows=("n_rows", "max"),
    ).rename(columns={"slate_date": "date", "mkt2": "market"})
    return agg


def attach_nba_features(df: pd.DataFrame, min_tbl, stat_tbl, duck_agg) -> pd.DataFrame:
    out = df.copy()
    for c in ["cand_box_min_cv", "cand_box_stat_cv", "cand_duck_nbooks", "cand_duck_nlines",
              "cand_box_min_mean", "cand_box_min_sd", "cand_box_prior_n",
              "cand_box_stat_mean", "cand_box_stat_sd"]:
        out[c] = np.nan
    m = out["sport"].astype(str).eq("NBA") & out["market"].isin(["pts", "reb", "ast", "tpm"])
    if m.any():
        cand_cols = ["cand_box_min_cv", "cand_box_stat_cv", "cand_duck_nbooks", "cand_duck_nlines",
                     "cand_box_min_mean", "cand_box_min_sd", "cand_box_prior_n",
                     "cand_box_stat_mean", "cand_box_stat_sd"]
        a = out.loc[m].reset_index().drop(columns=cand_cols, errors="ignore")
        a["nk"] = nk_norm(a["player_key"])
        a["date"] = a["date"].astype(str).str[:10]
        a = a.merge(min_tbl, on=["nk", "date"], how="left")
        a = a.merge(stat_tbl, on=["nk", "date", "market"], how="left")
        a = a.merge(duck_agg, on=["date", "nk", "market"], how="left")
        for c in ["cand_box_min_cv", "cand_box_stat_cv", "cand_duck_nbooks", "cand_duck_nlines",
                  "cand_box_min_mean", "cand_box_min_sd", "cand_box_prior_n",
                  "cand_box_stat_mean", "cand_box_stat_sd"]:
            out.loc[a["index"].to_numpy(), c] = a[c].to_numpy()
    return out


def build_historical_panel(legs, panel_name, min_tbl, stat_tbl, duck_agg):
    if panel_name == "realvig":
        d = legs[legs["price_source"].isin(REALVIG_SOURCES)].copy()
    else:
        d = legs[legs["price_source"].eq("translated_main_fair")].copy()
    d["date"] = d["date"].astype(str).str[:10]
    d["gid"] = d["gid"].astype(str)
    d["season"] = d["season"].astype(str)
    d["sport"] = d["sport"].astype(str)
    d["side"] = d["side"].astype(str).str.lower()
    d = d[~d["date"].str[5:].isin(BAD_MMDD)].copy()
    for c in ["line", "ask", "fair", "hit"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[d["hit"].isin([0, 1]) & (d["fair"] > 0.001) & (d["fair"] < 0.999)
          & (d["ask"] > 0.001) & (d["ask"] < 0.999) & d["line"].notna()].copy()
    d["market"] = canon_market(d["market"])
    d["player_key"] = d["player_key"].astype(str)
    d = attach_nba_features(d, min_tbl, stat_tbl, duck_agg)
    d["panel"] = panel_name
    d["y"] = d["hit"].astype(float)
    d["p_market"] = clip_p(d["fair"])
    d["ask"] = d["ask"].astype(float)
    d["market_width"] = np.maximum(d["ask"] - d["p_market"], 0.0)
    d["fee_ceil"] = fee_vec(d["p_market"])
    d["line"] = d["line"].astype(float).fillna(0.0)
    d["season"] = d["season"].astype(str)
    d["price_source"] = d["price_source"].astype(str)
    d["parent_model"] = pd.to_numeric(d["f_p_model"], errors="coerce")
    return d


def build_f3_panel(f3raw, box, min_tbl, stat_tbl, duck_agg):
    d = f3raw.copy()
    d["date"] = d["date"].astype(str).str[:10]
    d = d[d["date"].between("2026-12-01", "2026-12-31")
          & ~d["date"].str[5:].isin(BAD_MMDD)].copy()
    d["series"] = d["series"].astype(str)
    mapped = d["series"].map(SERIES_MAP)
    d["sport"] = [m[0] if isinstance(m, tuple) else str(s).upper()
                  for m, s in zip(mapped, d["sport"])]
    d["market"] = [m[1] if isinstance(m, tuple) else "unknown" for m in mapped]
    d["market"] = canon_market(d["market"])
    d["side"] = d["side"].astype(str).str.lower()
    d["gid"] = d["gid"].astype(str)
    d["season"] = "2026-27"
    d["price_source"] = "kalshi_ask"
    d["player_key"] = d["player"].fillna("").astype(str)
    d["line"] = pd.to_numeric(d["line"], errors="coerce").fillna(0.0)
    d["mid"] = pd.to_numeric(d["mid"], errors="coerce")
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
    d["outcome"] = pd.to_numeric(d["outcome"], errors="coerce")
    d = d[d["outcome"].isin([0, 1]) & d["ask"].notna() & d["mid"].notna()].copy()
    # outcome is the YES-side settlement for both sides; make it side-specific
    d["y"] = np.where(d["side"].astype(str).str.lower() == "yes",
                      d["outcome"], 1 - d["outcome"]).astype(float)
    d["p_market"] = clip_p(d["mid"])
    d["market_width"] = np.maximum(d["ask"] - d["mid"], 0.0)
    d["fee_ceil"] = fee_vec(d["p_market"])
    for c in FEATURE_SRC:
        d[c] = np.nan
    d["f_min_mean"] = pd.to_numeric(d["proj_minutes"], errors="coerce")
    d = attach_nba_features(d, min_tbl, stat_tbl, duck_agg)
    d["parent_model"] = pd.to_numeric(d["model_p"], errors="coerce")
    try:
        b26 = box[box["season_label"].astype(str) == "2026-27"].copy()
        b26["date_et"] = b26["date_et"].astype(str).str[:10]
        b26["nk_own"] = nk_norm(b26["nk"])
        b26["dnp"] = pd.to_numeric(b26["dnp"], errors="coerce").fillna(0)
        b26["min"] = pd.to_numeric(b26["min"], errors="coerce").fillna(0)
        bmap = b26.groupby(["date_et", "nk_own"], as_index=False).agg(
            dnp_box=("dnp", "max"), min_box=("min", "max"))
        d["nk_tmp"] = nk_norm(d["player_key"])
        d = d.merge(bmap, left_on=["date", "nk_tmp"], right_on=["date_et", "nk_own"], how="left")
        d["dnp_box"] = d["dnp_box"].fillna(0)
        d["dnp_removed"] = (d["sport"] == "NBA") & (d["dnp_box"] == 1)
        d = d[~d["dnp_removed"]].copy()
    except Exception as exc:
        log(f"F3 DNP join skipped: {exc}")
        d["dnp_removed"] = False
    d["panel"] = "f3"
    return d


# ----------------------------- models -----------------------------
def fit_line_stats(train):
    med = train.groupby(["sport", "market"])["line"].median()
    mad = train.groupby(["sport", "market"])["line"].apply(
        lambda s: float((s - s.median()).abs().median()) or float(s.std()) or 1.0)
    gmed = float(train["line"].median())
    gmad = float((train["line"] - train["line"].median()).abs().median()) or float(train["line"].std()) or 1.0
    return {"median": med.to_dict(), "mad": mad.to_dict(), "gmed": gmed, "gmad": gmad}


def add_engineered(df, ls, market_code_map):
    x = df.copy()
    meds = [ls["median"].get((s, m), ls["gmed"]) for s, m in zip(x["sport"], x["market"])]
    mads = [ls["mad"].get((s, m), ls["gmad"]) for s, m in zip(x["sport"], x["market"])]
    x["line_z"] = (x["line"].to_numpy(float) - np.asarray(meds)) / np.maximum(np.asarray(mads), 1e-6)
    x["line_abs"] = np.log1p(np.abs(x["line"].to_numpy(float)))
    x["logit_p"] = logit_safe(x["p_market"].to_numpy(float))
    x["logit_sq"] = np.clip(x["logit_p"].to_numpy(float), -8, 8) ** 2
    x["sport_code"] = x["sport"].map({s: i for i, s in enumerate(SPORTS)}).fillna(-1).astype(int)
    x["market_code"] = x["market"].map(market_code_map).fillna(len(market_code_map)).astype(int)
    for c in FEATURE_SRC + CAND_FEATURES:
        if c in x.columns:
            x[c] = pd.to_numeric(x[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
        else:
            x[c] = np.nan
    return x


LGB_BASE = {
    "num_leaves": 15,
    "learning_rate": 0.04,
    "min_data_in_leaf": 250,
    "lambda_l2": 12.0,
    "max_bin": 63,
    "feature_fraction": 1.0,
    "bagging_fraction": 1.0,
    "min_sum_hessian_in_leaf": 1e-3,
    "verbose": -1,
    "deterministic": True,
    "force_col_wise": True,
    "seed": SEED,
    "num_threads": 4,
}


def make_objective(arm, p_market_tr, cost_tr):
    pm = np.asarray(p_market_tr, float)
    band = ((pm >= BAND_LO) & (pm < BAND_HI)).astype(float)
    cost = np.asarray(cost_tr, float)
    if arm == "TAIL_CAL":
        lam = 1.0

        def obj(preds, dtrain):
            y = np.asarray(dtrain.get_label(), float)
            z = np.clip(np.asarray(preds, float), -40, 40)
            p = expit(z)
            pc = np.clip(p, 1e-7, 1.0 - 1e-7)
            L0 = -(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc))
            g0 = p - y
            h0 = p * (1.0 - p)
            miss = (1.0 - y) * band * cost
            dp = p * (1.0 - p)
            gp = lam * miss * (2.0 * p * dp)
            hp = lam * miss * (2.0 * dp * dp + 2.0 * p * dp * (1.0 - 2.0 * p))
            g = g0 + gp
            h = np.clip(h0 + hp, 1e-4, 1e3)
            return g, h
        return obj
    if arm == "FOCAL_TAIL":
        gamma = 2.0
        w_band = cost * band
        cmean = float(np.mean(cost[band > 0.5])) if np.any(band > 0.5) else 1.0
        w_band = w_band / max(cmean, 1e-6)

        def obj(preds, dtrain):
            y = np.asarray(dtrain.get_label(), float)
            z = np.clip(np.asarray(preds, float), -40, 40)
            p = np.clip(expit(z), 1e-7, 1.0 - 1e-7)
            q = 1.0 - p
            L0 = -(y * np.log(p) + (1.0 - y) * np.log(q))
            g0 = p - y
            h0 = p * q
            logp = np.log(p)
            log1mp = np.log(q)
            g = gamma
            A_p = g * (q ** (g - 1.0)) * logp - (q ** g) / p
            A_pp = (-g * (g - 1.0) * (q ** (g - 2.0)) * logp
                    + 2.0 * g * (q ** (g - 1.0)) / p + (q ** g) / (p * p))
            B_p = -g * (p ** (g - 1.0)) * log1mp + (p ** g) / q
            B_pp = (-g * (g - 1.0) * (p ** (g - 2.0)) * log1mp
                    + 2.0 * g * (p ** (g - 1.0)) / q + (p ** g) / (q * q))
            Lf = -(y * (q ** g) * logp + (1.0 - y) * (p ** g) * log1mp)
            L_p = y * A_p + (1.0 - y) * B_p
            L_pp = y * A_pp + (1.0 - y) * B_pp
            dp = p * q
            gf = L_p * dp
            hf = L_pp * dp * dp + L_p * dp * (1.0 - 2.0 * p)
            inb = band > 0.5
            grad = np.where(inb, w_band * gf, g0)
            hess = np.where(inb, w_band * hf, h0)
            return grad, np.clip(hess, 1e-4, 1e3)
        return obj
    raise ValueError(arm)


def loss_value(arm, z, y, p_market, cost):
    pm = np.asarray(p_market, float)
    band = ((pm >= BAND_LO) & (pm < BAND_HI)).astype(float)
    cost = np.asarray(cost, float)
    y = np.asarray(y, float)
    p = np.clip(expit(np.clip(z, -40, 40)), 1e-7, 1.0 - 1e-7)
    q = 1.0 - p
    L0 = -(y * np.log(p) + (1.0 - y) * np.log(q))
    if arm == "TAIL_CAL":
        return L0 + 1.0 * (1.0 - y) * band * cost * (p * p)
    if arm == "FOCAL_TAIL":
        g = 2.0
        w_band = cost * band
        cmean = float(np.mean(cost[band > 0.5])) if np.any(band > 0.5) else 1.0
        w_band = w_band / max(cmean, 1e-6)
        Lf = -(y * (q ** g) * np.log(p) + (1.0 - y) * (p ** g) * np.log(q))
        return np.where(band > 0.5, w_band * Lf, L0)
    raise ValueError(arm)


def gradient_check():
    rng = np.random.default_rng(SEED)
    y = rng.integers(0, 2, 40).astype(float)
    z = rng.normal(0, 1.5, 40)
    pm = rng.uniform(0.05, 0.98, 40)
    cost = np.clip(pm + fee_vec(pm), 0.02, 0.98)
    out = {}
    for arm in ["TAIL_CAL", "FOCAL_TAIL"]:
        fn = make_objective(arm, pm, cost)

        class DT:
            def __init__(self, yy):
                self.yy = yy

            def get_label(self):
                return self.yy

        dt = DT(y)
        g, h = fn(z, dt)
        eps = 1e-4
        Lp = loss_value(arm, z + eps, y, pm, cost)
        Lm = loss_value(arm, z - eps, y, pm, cost)
        g_num = (Lp - Lm) / (2 * eps)
        gp, _ = fn(z + eps, dt)
        gm, _ = fn(z - eps, dt)
        h_num = (gp - gm) / (2 * eps)
        out[arm] = {"grad_err": float(np.max(np.abs(g - g_num))),
                    "hess_err": float(np.max(np.abs(h - h_num)))}
        if out[arm]["grad_err"] > 1e-3 or out[arm]["hess_err"] > 1e-2:
            raise RuntimeError(f"gradient check failed {arm}: {out[arm]}")
    return out


def fit_arm(train_df, test_df, arm, feature_cols, ls, market_code_map, n_rounds=ROUNDS):
    tr = add_engineered(train_df, ls, market_code_map)
    te = add_engineered(test_df, ls, market_code_map)
    Xtr = tr[feature_cols].astype(float).replace([np.inf, -np.inf], np.nan).to_numpy()
    Xte = te[feature_cols].astype(float).replace([np.inf, -np.inf], np.nan).to_numpy()
    ytr = tr["y"].to_numpy(float)
    off_tr = logit_safe(tr["p_market"].to_numpy(float))
    off_te = logit_safe(te["p_market"].to_numpy(float))
    pm_tr = tr["p_market"].to_numpy(float)
    cost_tr = np.clip(pm_tr + fee_vec(pm_tr), 0.02, 0.98)
    mono = [1 if c == "logit_p" else 0 for c in feature_cols]
    params = dict(LGB_BASE)
    params["num_iterations"] = n_rounds
    params["monotone_constraints"] = mono
    params["feature_pre_filter"] = False
    ds = lgb.Dataset(Xtr, label=ytr, init_score=off_tr,
                     params={"max_bin": 63}, free_raw_data=False)
    if arm == "L0":
        params["objective"] = "binary"
        params["metric"] = "binary_logloss"
        booster = lgb.train(params, ds, num_boost_round=n_rounds)
    else:
        params["objective"] = make_objective(arm, pm_tr, cost_tr)
        params["metric"] = "None"
        booster = lgb.train(params, ds, num_boost_round=n_rounds)
    raw_te = booster.predict(Xte, raw_score=True)
    p_te = expit(np.clip(raw_te + off_te, -30, 30))
    return clip_p(p_te)


def fit_isotonic(p, y):
    p = np.clip(np.asarray(p, float), CLIP, 1 - CLIP)
    y = np.asarray(y, float)
    if len(y) < 100 or len(np.unique(y)) < 2:
        return None
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    iso.fit(p, y)
    return iso


def apply_iso(iso, p):
    if iso is None:
        return clip_p(p)
    return clip_p(iso.predict(np.clip(np.asarray(p, float), CLIP, 1 - CLIP)))


def make_holdout_iso(arm, train_df, feature_cols, ls, market_code_map):
    dates = np.sort(train_df["date"].astype(str).unique())
    if len(dates) < 6:
        return None, None
    cutoff = dates[int(len(dates) * 0.75)]
    fit_df = train_df[train_df["date"].astype(str) <= cutoff]
    cal_df = train_df[train_df["date"].astype(str) > cutoff]
    if len(fit_df) < 500 or len(cal_df) < 200 or cal_df["y"].nunique() < 2:
        return None, None
    p_cal = fit_arm(fit_df, cal_df, arm, feature_cols, ls, market_code_map)
    iso = fit_isotonic(p_cal, cal_df["y"].to_numpy(float))
    return iso, {"cutoff": str(cutoff), "n_fit": int(len(fit_df)), "n_cal": int(len(cal_df))}


# ----------------------------- evaluation -----------------------------
def metrics_block(y, p):
    y = np.asarray(y, float)
    p = clip_p(p)
    if len(y) == 0:
        return {"n": 0, "brier": None, "logloss": None, "mean_p": None, "hit_rate": None, "bias": None}
    return {
        "n": int(len(y)),
        "brier": float(np.mean((y - p) ** 2)),
        "logloss": float(np.mean(logloss_vec(y, p))),
        "mean_p": float(np.mean(p)),
        "hit_rate": float(np.mean(y)),
        "bias": float(np.mean(p) - np.mean(y)),
    }


def band_of(p):
    p = np.asarray(p, float)
    out = np.full(len(p), "ge095", dtype=object)
    out[p < 0.95] = "090_095"
    out[p < 0.90] = "085_090"
    out[p < 0.85] = "080_085"
    out[p < 0.80] = "065_080"
    out[p < 0.65] = "050_065"
    out[p < 0.50] = "lt050"
    return out


BANDS = ["lt050", "050_065", "065_080", "080_085", "085_090", "090_095", "ge095"]


def eval_unit(unit_name, panel, fold, train_df, test_df, feature_cols, market_code_map,
              iso_state, all_metric_rows, formal_tests, roi_rows, cand_tests, B=B_BOOT):
    t0 = time.time()
    ls = fit_line_stats(train_df)
    n_train, n_test = len(train_df), len(test_df)
    log(f"{unit_name} {fold}: train={n_train} test={n_test}")
    raw_pred = {}
    iso_pred = {}
    iso_info = {}
    store_key = unit_name
    prior_key = "realvig" if panel == "f3" else unit_name
    for arm in ["L0", "TAIL_CAL", "FOCAL_TAIL"]:
        raw_pred[arm] = fit_arm(train_df, test_df, arm, feature_cols, ls, market_code_map)
        info = None
        if fold == "F1":
            iso, info = make_holdout_iso(arm, train_df, feature_cols, ls, market_code_map)
        else:
            prior = iso_state.get((prior_key + "_oos", arm), [])
            if prior:
                p_all = np.concatenate([x[0] for x in prior])
                y_all = np.concatenate([x[1] for x in prior])
                iso = fit_isotonic(p_all, y_all)
                info = {"prior_folds": len(prior), "n_prior": int(len(y_all))}
            else:
                iso = None
        iso_state[(store_key + "_iso", fold, arm)] = iso
        iso_pred[arm] = apply_iso(iso, raw_pred[arm])
        if info is not None:
            iso_info[arm] = info
        iso_state.setdefault((store_key + "_oos", arm), []).append(
            (raw_pred[arm], test_df["y"].to_numpy(float)))
    preds = {
        "MARKET": clip_p(test_df["p_market"].to_numpy(float)),
        "L0": raw_pred["L0"],
        "TAIL_CAL": raw_pred["TAIL_CAL"],
        "FOCAL_TAIL": raw_pred["FOCAL_TAIL"],
        "L0_ISO": iso_pred["L0"],
        "TAIL_CAL_ISO": iso_pred["TAIL_CAL"],
        "FOCAL_TAIL_ISO": iso_pred["FOCAL_TAIL"],
    }
    if "parent_model" in test_df.columns:
        pm = pd.to_numeric(test_df["parent_model"], errors="coerce").to_numpy(float)
        if np.isfinite(pm).mean() > 0.5:
            preds["PARENT"] = clip_p(np.where(np.isfinite(pm), pm, 0.5))
    y = test_df["y"].to_numpy(float)
    pmkt = clip_p(test_df["p_market"].to_numpy(float))
    bands = band_of(pmkt)
    focus = (pmkt >= BAND_LO) & (pmkt < BAND_HI)
    unit_metrics = {"unit": unit_name, "panel": panel, "fold": fold,
                    "n_train": int(n_train), "n_test": int(n_test),
                    "train_dates": int(train_df["date"].nunique()),
                    "test_dates": int(test_df["date"].nunique()),
                    "test_games": int(test_df["gid"].nunique()),
                    "split_clean": bool(str(train_df["date"].max()) < str(test_df["date"].min())),
                    "gid_overlap": int(len(set(train_df["gid"].astype(str)) & set(test_df["gid"].astype(str)))),
                    "train_sports": train_df["sport"].value_counts().to_dict(),
                    "test_sports": test_df["sport"].value_counts().to_dict(),
                    "focus_n": int(focus.sum()), "by_band": {}, "overall": {},
                    "iso_info": iso_info}
    band_sets = {"all": np.ones(len(y), bool), "focus_80_95": focus}
    for b in BANDS:
        band_sets[b] = bands == b
    for set_name, mask in band_sets.items():
        if mask.sum() == 0:
            continue
        rec = {"n": int(mask.sum()), "hit_rate": float(y[mask].mean()), "arms": {}}
        for arm, p in preds.items():
            rec["arms"][arm] = metrics_block(y[mask], p[mask])
        unit_metrics["by_band"][set_name] = rec
    if "price_source" in test_df.columns and panel == "realvig":
        ps = test_df["price_source"].astype(str).to_numpy()
        unit_metrics["by_price_source"] = {}
        for src in sorted(np.unique(ps)):
            msk = ps == src
            unit_metrics["by_price_source"][src] = {
                "n": int(msk.sum()), "focus_n": int((msk & focus).sum()),
                "hit_rate": float(y[msk].mean()) if msk.any() else None,
                "arms": {a: metrics_block(y[msk], p[msk]) for a, p in preds.items()}}
    if "series" in test_df.columns and panel == "f3":
        ser = test_df["series"].astype(str).to_numpy()
        unit_metrics["by_series"] = {}
        for s in sorted(np.unique(ser)):
            msk = ser == s
            unit_metrics["by_series"][s] = {
                "n": int(msk.sum()), "focus_n": int((msk & focus).sum()),
                "arms": {a: metrics_block(y[msk], p[msk]) for a, p in preds.items()}}
    for set_name, mask in [("all", np.ones(len(y), bool)), ("focus_80_95", focus)]:
        if mask.sum() == 0:
            continue
        idx = np.where(mask)[0]
        all_metric_rows.append({
            "unit": unit_name, "panel": panel, "fold": fold, "subset": set_name,
            "n": int(len(idx)), "hit_rate": float(y[idx].mean()),
            "brier": {a: metrics_block(y[idx], p[idx])["brier"] for a, p in preds.items()},
            "logloss": {a: metrics_block(y[idx], p[idx])["logloss"] for a, p in preds.items()},
            "mean_p": {a: metrics_block(y[idx], p[idx])["mean_p"] for a, p in preds.items()},
            "bias": {a: metrics_block(y[idx], p[idx])["bias"] for a, p in preds.items()},
        })
    B_use = B
    for set_name, mask in [("focus_80_95", focus), ("all", np.ones(len(y), bool))]:
        if mask.sum() < 30:
            continue
        idx = np.where(mask)[0]
        yv = y[idx]
        gidv = test_df.iloc[idx]["gid"].astype(str).to_numpy()
        datev = test_df.iloc[idx]["date"].astype(str).to_numpy()
        seed_base = SEED + stable_seed(unit_name, set_name)
        cg = Clusters(gidv, B=B_use, seed=seed_base + 11)
        cd = Clusters(datev, B=B_use, seed=seed_base + 23)
        pairs = [("TAIL_CAL", "L0"), ("TAIL_CAL", "MARKET"), ("TAIL_CAL", "L0_ISO"),
                 ("FOCAL_TAIL", "L0"), ("FOCAL_TAIL", "MARKET"), ("FOCAL_TAIL", "L0_ISO"),
                 ("L0_ISO", "L0"), ("L0_ISO", "MARKET")]
        for arm, base in pairs:
            if arm not in preds or base not in preds:
                continue
            pa = preds[arm][idx]
            pb = preds[base][idx]
            for metric in ["brier", "logloss"]:
                if metric == "brier":
                    imp = (yv - pb) ** 2 - (yv - pa) ** 2
                else:
                    imp = logloss_vec(yv, pb) - logloss_vec(yv, pa)
                dg = cg.mean_diff(imp)
                dd = cd.mean_diff(imp)
                formal_tests.append({
                    "test_id": f"{unit_name}|{fold}|{set_name}|{arm}_vs_{base}|{metric}",
                    "family": "score", "unit": unit_name, "panel": panel, "fold": fold,
                    "subset": set_name, "arm": arm, "baseline": base, "metric": metric,
                    "n": int(len(idx)), "point": float(np.mean(imp)),
                    "ci_gid": dg["ci"], "ci_date": dd["ci"],
                    "ci_lo_min": float(min(dg["ci"][0], dd["ci"][0])),
                    "p_gid": dg["p_two"], "p_date": dd["p_two"],
                    "p_used": max(dg["p_two"], dd["p_two"]),
                    "ci_both_pos": bool(dg["ci"][0] > 0 and dd["ci"][0] > 0),
                })
            pbias = cg.abs_bias_improvement(pb, pa, yv)
            dbias = cd.abs_bias_improvement(pb, pa, yv)
            formal_tests.append({
                "test_id": f"{unit_name}|{fold}|{set_name}|{arm}_vs_{base}|abs_bias",
                "family": "calibration", "unit": unit_name, "panel": panel, "fold": fold,
                "subset": set_name, "arm": arm, "baseline": base, "metric": "abs_bias",
                "n": int(len(idx)), "point": pbias["point"],
                "ci_gid": pbias["ci"], "ci_date": dbias["ci"],
                "ci_lo_min": float(min(pbias["ci"][0], dbias["ci"][0])),
                "p_gid": pbias["p_two"], "p_date": dbias["p_two"],
                "p_used": max(pbias["p_two"], dbias["p_two"]),
                "ci_both_pos": bool(pbias["ci"][0] > 0 and dbias["ci"][0] > 0),
            })
        if panel in ("realvig", "f3") and set_name == "all":
            ask_all = pd.to_numeric(test_df["ask"], errors="coerce").to_numpy(float)[idx]
            cost_all = np.clip(ask_all + fee_vec(ask_all), 0.0, 2.0)
            for arm in ["L0", "TAIL_CAL", "FOCAL_TAIL", "L0_ISO", "TAIL_CAL_ISO", "FOCAL_TAIL_ISO"]:
                if arm not in preds:
                    continue
                pv = preds[arm][idx]
                rules = {
                    "focus_ask_edge": (ask_all >= BAND_LO) & (ask_all < BAND_HI) & (pv > cost_all),
                    "focus_ask_all": (ask_all >= BAND_LO) & (ask_all < BAND_HI),
                    "focus_mid_edge": (pmkt[idx] >= BAND_LO) & (pmkt[idx] < BAND_HI) & (pv > cost_all),
                    "all_edge": pv > cost_all,
                }
                for rule, mask_r in rules.items():
                    mb = mask_r & np.isfinite(ask_all) & (ask_all > 0)
                    nb = int(mb.sum())
                    if nb == 0:
                        continue
                    profit = np.where(mb, yv - cost_all, 0.0)
                    cost = np.where(mb, cost_all, 0.0)
                    rg = cg.roi(profit, cost)
                    rd = cd.roi(profit, cost)
                    p_used = max(rg["p_one"], rd["p_one"])
                    rec = {
                        "test_id": f"{unit_name}|{fold}|{rule}|{arm}|roi",
                        "family": "roi", "unit": unit_name, "panel": panel, "fold": fold,
                        "subset": set_name, "arm": arm, "baseline": "ASK",
                        "rule": rule, "metric": "roi_taker_post_fee",
                        "n": int(len(idx)), "n_bets": nb,
                        "n_games": int(pd.Series(gidv[mb]).nunique()),
                        "n_dates": int(pd.Series(datev[mb]).nunique()),
                        "stake": rg["stake"], "profit": rg["profit"],
                        "roi": rg["point"], "ci_gid": rg["ci"], "ci_date": rd["ci"],
                        "ci_lo_min": float(min(rg["ci"][0], rd["ci"][0])),
                        "p_gid": rg["p_one"], "p_date": rd["p_one"],
                        "p_two_gid": rg["p_two"], "p_two_date": rd["p_two"],
                        "p_used": p_used,
                        "ci_both_pos": bool(rg["ci"][0] > 0 and rd["ci"][0] > 0),
                        "n_ge_50": bool(nb >= MIN_BETS),
                    }
                    roi_rows.append(rec)
                    formal_tests.append(rec)
    for cand in CAND_FEATURES:
        if cand not in test_df.columns:
            continue
        tr_m = pd.to_numeric(train_df[cand], errors="coerce").notna().to_numpy()
        te_m = pd.to_numeric(test_df[cand], errors="coerce").notna().to_numpy()
        if tr_m.sum() < 1000 or te_m.sum() < 200:
            cand_tests.append({
                "test_id": f"{unit_name}|{fold}|cand|{cand}|coverage",
                "family": "candidate", "unit": unit_name, "panel": panel, "fold": fold,
                "candidate": cand, "n_train_cov": int(tr_m.sum()), "n_test_cov": int(te_m.sum()),
                "status": "insufficient_coverage"})
            continue
        tr_sub = train_df[tr_m]
        te_sub = test_df[te_m]
        ls_c = fit_line_stats(tr_sub)
        p_base = fit_arm(tr_sub, te_sub, "L0", feature_cols, ls_c, market_code_map)
        p_cand = fit_arm(tr_sub, te_sub, "L0", feature_cols + [cand], ls_c, market_code_map)
        yv = te_sub["y"].to_numpy(float)
        pmk = clip_p(te_sub["p_market"].to_numpy(float))
        focus_c = (pmk >= BAND_LO) & (pmk < BAND_HI)
        for sub_name, mask_c in [("focus_80_95", focus_c), ("all", np.ones(len(yv), bool))]:
            if mask_c.sum() < 30:
                continue
            ii = np.where(mask_c)[0]
            yv2 = yv[ii]
            gidv = te_sub.iloc[ii]["gid"].astype(str).to_numpy()
            datev = te_sub.iloc[ii]["date"].astype(str).to_numpy()
            sb = SEED + 3000 + stable_seed(unit_name, cand, sub_name)
            cg = Clusters(gidv, B=500, seed=sb + 7)
            cd = Clusters(datev, B=500, seed=sb + 13)
            for metric in ["brier", "logloss"]:
                if metric == "brier":
                    imp = (yv2 - p_base[ii]) ** 2 - (yv2 - p_cand[ii]) ** 2
                else:
                    imp = logloss_vec(yv2, p_base[ii]) - logloss_vec(yv2, p_cand[ii])
                dg = cg.mean_diff(imp)
                dd = cd.mean_diff(imp)
                rec = {
                    "test_id": f"{unit_name}|{fold}|cand|{cand}|{sub_name}|{metric}",
                    "family": "candidate", "unit": unit_name, "panel": panel, "fold": fold,
                    "candidate": cand, "subset": sub_name, "metric": metric,
                    "n_train_cov": int(tr_m.sum()), "n_test_cov": int(te_m.sum()),
                    "n": int(mask_c.sum()), "point": float(np.mean(imp)),
                    "ci_gid": dg["ci"], "ci_date": dd["ci"],
                    "p_gid": dg["p_two"], "p_date": dd["p_two"],
                    "p_used": max(dg["p_two"], dd["p_two"]),
                    "ci_both_pos": bool(dg["ci"][0] > 0 and dd["ci"][0] > 0),
                }
                cand_tests.append(rec)
                formal_tests.append({**rec, "arm": "L0+" + cand, "baseline": "L0"})
        log(f"  candidate {cand}: cov train={int(tr_m.sum())} test={int(te_m.sum())}")
    if panel in ("realvig", "f3"):
        out = pd.DataFrame({
            "fold": fold, "panel": panel,
            "sport": test_df["sport"].astype(str).to_numpy(),
            "market": test_df["market"].astype(str).to_numpy(),
            "side": test_df["side"].astype(str).to_numpy(),
            "date": test_df["date"].astype(str).to_numpy(),
            "gid": test_df["gid"].astype(str).to_numpy(),
            "outcome": y.astype(int),
            "p_model": clip_p(preds["TAIL_CAL"]),
            "p_market": pmkt,
            "p_b1_market_close": pmkt if panel == "realvig" else np.nan,
            "kalshi_mid": pmkt if panel == "f3" else np.nan,
            "ask": pd.to_numeric(test_df["ask"], errors="coerce").to_numpy(float),
            "p_l0": clip_p(preds["L0"]),
            "p_focal_tail": clip_p(preds["FOCAL_TAIL"]),
            "p_l0_iso": clip_p(preds["L0_ISO"]),
            "p_tail_cal_iso": clip_p(preds["TAIL_CAL_ISO"]),
            "band": bands,
            "price_source": test_df.get("price_source", pd.Series(["na"] * len(test_df))).astype(str).to_numpy(),
        })
        unit_metrics["_pred_rows"] = out
    log(f"{unit_name} {fold} done in {time.time()-t0:.1f}s")
    return unit_metrics


def main():
    t0 = time.time()
    log("gradient check")
    gcheck = gradient_check()
    log(f"gradient check ok: {gcheck}")
    legs = pd.read_parquet(IN_DIR / "fs_parlay_legs.parquet",
                           columns=["sport", "season", "date", "gid", "player_key", "market",
                                    "side", "line", "ask", "fair", "hit", "price_source",
                                    "f_p_model"] + FEATURE_SRC)
    box = pd.read_pickle(IN_DIR / "box_all.pkl")
    pid_map = pd.read_parquet(IN_DIR / "nba_pid_map.parquet")
    duck = pd.read_parquet(IN_DIR / "odds_hist_nba_closing.parquet")
    f3raw = pd.read_parquet(IN_DIR / "f3_panel_raw.parquet")
    log(f"loaded inputs legs={len(legs)} box={len(box)} pidmap={len(pid_map)} duck={len(duck)} f3raw={len(f3raw)}")
    min_tbl, stat_tbl = build_box_features(box, pid_map)
    duck_agg = build_duck_features(duck)
    realvig = build_historical_panel(legs, "realvig", min_tbl, stat_tbl, duck_agg)
    translated = build_historical_panel(legs, "translated", min_tbl, stat_tbl, duck_agg)
    f3 = build_f3_panel(f3raw, box, min_tbl, stat_tbl, duck_agg)
    log(f"panels realvig={len(realvig)} translated={len(translated)} f3={len(f3)}")

    all_markets = sorted(set(realvig["market"].astype(str)).union(set(translated["market"].astype(str))).union(set(f3["market"].astype(str))))
    market_code_map = {m: i for i, m in enumerate(all_markets)}
    log(f"markets={market_code_map}")

    f3_cov = {
        "rows": int(len(f3)), "et_dates": int(f3["date"].nunique()),
        "games": int(f3["gid"].nunique()),
        "tickers": int(f3["ticker"].nunique()) if "ticker" in f3.columns else None,
        "date_min": str(f3["date"].min()), "date_max": str(f3["date"].max()),
        "sports": f3["sport"].value_counts().to_dict(),
        "series": f3["series"].value_counts().to_dict() if "series" in f3.columns else {},
        "band_mid_80_95": int(((f3["p_market"] >= BAND_LO) & (f3["p_market"] < BAND_HI)).sum()),
        "band_ask_80_95": int(((f3["ask"] >= BAND_LO) & (f3["ask"] < BAND_HI)).sum()),
        "dnp_removed": int(f3["dnp_removed"].sum()) if "dnp_removed" in f3.columns else 0,
        "gate_pass": bool(len(f3) >= MIN_F3_ROWS and f3["date"].nunique() >= MIN_F3_DATES),
        "required_rows": MIN_F3_ROWS, "required_dates": MIN_F3_DATES,
    }
    cov = {
        "date_rule": "historical date field from fs_parlay_legs (ET slate date); F3 game_start_utc -> America/New_York date",
        "nov_28_29_excluded": True,
        "translated_main_fair_used_in_primary_roi": 0,
        "translated_main_fair_note": "used only for supplementary calibration-shape panel; never ROI/EDGE",
        "sources": {
            "realvig": {
                "rows": int(len(realvig)),
                "seasons": realvig["season"].value_counts().to_dict(),
                "sports": realvig["sport"].value_counts().to_dict(),
                "price_sources": realvig["price_source"].value_counts().to_dict(),
                "focus_rows": int(((realvig["p_market"] >= BAND_LO) & (realvig["p_market"] < BAND_HI)).sum()),
                "focus_by_season": realvig.assign(focus=(realvig["p_market"] >= BAND_LO) & (realvig["p_market"] < BAND_HI))
                    .groupby("season")["focus"].sum().to_dict(),
                "focus_by_sport": realvig.assign(focus=(realvig["p_market"] >= BAND_LO) & (realvig["p_market"] < BAND_HI))
                    .groupby("sport")["focus"].sum().to_dict(),
                "candidate_coverage": {c: float(realvig[c].notna().mean()) for c in CAND_FEATURES},
                "candidate_coverage_nba": {
                    c: float(realvig.loc[realvig["sport"] == "NBA", c].notna().mean()) for c in CAND_FEATURES},
            },
            "translated_supplementary": {
                "rows": int(len(translated)),
                "seasons": translated["season"].value_counts().to_dict(),
                "sports": translated["sport"].value_counts().to_dict(),
                "focus_rows": int(((translated["p_market"] >= BAND_LO) & (translated["p_market"] < BAND_HI)).sum()),
                "candidate_coverage": {c: float(translated[c].notna().mean()) for c in CAND_FEATURES},
            },
            "f3": f3_cov,
        },
    }
    cov["sources"]["f3"]["candidate_coverage_nba"] = {
        c: float(f3.loc[f3["sport"] == "NBA", c].notna().mean()) for c in CAND_FEATURES}

    units = [
        ("realvig", "F1",
         realvig[realvig["season"] == "2023-24"].reset_index(drop=True),
         realvig[realvig["season"] == "2024-25"].reset_index(drop=True)),
        ("realvig", "F2",
         realvig[realvig["season"].isin(["2023-24", "2024-25"])].reset_index(drop=True),
         realvig[realvig["season"] == "2025-26"].reset_index(drop=True)),
        ("f3", "F3",
         realvig[realvig["season"] == "2025-26"].reset_index(drop=True),
         f3.reset_index(drop=True)),
        ("translated", "F1",
         translated[translated["season"] == "2023-24"].reset_index(drop=True),
         translated[translated["season"] == "2024-25"].reset_index(drop=True)),
        ("translated", "F2",
         translated[translated["season"].isin(["2023-24", "2024-25"])].reset_index(drop=True),
         translated[translated["season"] == "2025-26"].reset_index(drop=True)),
    ]

    iso_state = {}
    all_metric_rows = []
    formal_tests = []
    roi_rows = []
    cand_tests = []
    unit_results = {}
    pred_frames = []
    for panel, fold, tr, te in units:
        unit_name = panel
        if len(tr) < 100 or len(te) < 50:
            unit_results[f"{unit_name}_{fold}"] = {"status": "INCONCLUSIVE",
                "n_train": int(len(tr)), "n_test": int(len(te))}
            continue
        res = eval_unit(unit_name, panel, fold, tr, te, BASE_FEATURES, market_code_map,
                        iso_state, all_metric_rows, formal_tests, roi_rows, cand_tests)
        pf = res.pop("_pred_rows", None)
        if pf is not None:
            pred_frames.append(pf)
        unit_results[f"{unit_name}_{fold}"] = res

    if formal_tests:
        pv = np.array([t["p_used"] for t in formal_tests], float)
        qbh = bh_adjust(pv)
        qholm = holm_adjust(pv)
        for t, qb, qh in zip(formal_tests, qbh, qholm):
            t["q_bh"] = float(qb)
            t["q_holm"] = float(qh)
            t["pass_gate"] = bool(t.get("ci_both_pos", False) and qb <= 0.05)

    def has_pass(arm, panel, fold, baseline, subset, metrics, family=None):
        fams = [family] if family else ["score", "calibration"]
        for t in formal_tests:
            if t.get("family") not in fams:
                continue
            if (t.get("arm") == arm and t.get("panel") == panel and t.get("fold") == fold
                    and t.get("baseline") == baseline and t.get("subset") == subset
                    and t.get("metric") in metrics and t.get("ci_both_pos")
                    and t.get("q_bh", 1.0) <= 0.05):
                return True
        return False

    def arm_gates(arm):
        pred_F1 = has_pass(arm, "realvig", "F1", "MARKET", "focus_80_95", ["brier", "logloss"])
        pred_F2 = has_pass(arm, "realvig", "F2", "MARKET", "focus_80_95", ["brier", "logloss"])
        pred_F3 = has_pass(arm, "f3", "F3", "MARKET", "focus_80_95", ["brier", "logloss"])
        cal_F1 = has_pass(arm, "realvig", "F1", "MARKET", "focus_80_95", ["abs_bias"], family="calibration")
        cal_F2 = has_pass(arm, "realvig", "F2", "MARKET", "focus_80_95", ["abs_bias"], family="calibration")
        cal_F3 = has_pass(arm, "f3", "F3", "MARKET", "focus_80_95", ["abs_bias"], family="calibration")
        roi_pass_cells = [t for t in formal_tests
                          if t.get("family") == "roi" and t.get("arm") == arm
                          and t.get("n_bets", 0) >= MIN_BETS and t.get("roi", 0) > 0
                          and t.get("ci_both_pos") and t.get("q_bh", 1.0) <= 0.05]
        return {
            "arm": arm,
            "predictive_vs_B1_F1": pred_F1, "predictive_vs_B1_F2": pred_F2,
            "predictive_vs_kalshi_mid_F3": pred_F3,
            "predictive_dual_baseline": bool(pred_F1 and pred_F2 and pred_F3),
            "calibration_vs_B1_F1": cal_F1, "calibration_vs_B1_F2": cal_F2,
            "calibration_vs_kalshi_mid_F3": cal_F3,
            "calibration_dual_baseline": bool(cal_F1 and cal_F2 and cal_F3),
            "roi_pass": bool(len(roi_pass_cells) > 0),
            "roi_pass_cells": [t["test_id"] for t in roi_pass_cells],
        }

    gates_by_arm = {arm: arm_gates(arm) for arm in ["TAIL_CAL", "FOCAL_TAIL", "L0_ISO", "TAIL_CAL_ISO", "FOCAL_TAIL_ISO"]}
    edge_arms = []
    deploy_arms = []
    for arm, g in gates_by_arm.items():
        if g["predictive_dual_baseline"] and g["roi_pass"]:
            edge_arms.append(arm)
        if g["predictive_dual_baseline"] or g["calibration_dual_baseline"]:
            deploy_arms.append(arm)
    coverage_ok = bool(f3_cov["gate_pass"])
    if not coverage_ok:
        verdict = "INCONCLUSIVE"
    elif edge_arms:
        verdict = "EDGE"
    elif deploy_arms:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    n_tests = len(formal_tests)
    n_bh = sum(1 for t in formal_tests if t.get("q_bh", 1.0) <= 0.05)
    n_holm = sum(1 for t in formal_tests if t.get("q_holm", 1.0) <= 0.05)
    n_pass = sum(1 for t in formal_tests if t.get("pass_gate"))
    roi_tests = [t for t in formal_tests if t.get("family") == "roi"]
    cand_formal = [t for t in formal_tests if t.get("family") == "candidate"]
    top_roi = sorted(roi_tests, key=lambda t: (-t.get("roi", -9), -t.get("n_bets", 0)))[:15]
    top_scores = sorted(
        [t for t in formal_tests if t.get("family") == "score" and t.get("subset") == "focus_80_95"
         and t.get("metric") == "brier"],
        key=lambda t: (-(t.get("point") or 0)))[:15]

    result = {
        "study": "FBQ-790",
        "verdict": verdict,
        "gates": {
            "EDGE": bool(verdict == "EDGE"),
            "DEPLOYABLE_FIX": bool(verdict == "DEPLOYABLE FIX"),
            "NO_EDGE": bool(verdict == "NO EDGE"),
            "INCONCLUSIVE": bool(verdict == "INCONCLUSIVE"),
            "coverage_gate": coverage_ok,
            "edge_arms": edge_arms,
            "deployable_arms": deploy_arms,
            "by_arm": gates_by_arm,
        },
        "coverage": cov,
        "multiplicity": {"n_formal_tests": n_tests, "bh_le_0_05": n_bh, "holm_le_0_05": n_holm,
                         "pass_ci_and_bh": n_pass,
                         "n_score_tests": sum(1 for t in formal_tests if t["family"] == "score"),
                         "n_calibration_tests": sum(1 for t in formal_tests if t["family"] == "calibration"),
                         "n_roi_tests": len(roi_tests),
                         "n_candidate_tests": len(cand_formal)},
        "model": {
            "learner": f"LightGBM {lgb.__version__}",
            "rounds": ROUNDS,
            "params": {k: v for k, v in LGB_BASE.items() if k not in ("seed",)},
            "init_score": "logit(p_market) residual boosting for all arms",
            "features": BASE_FEATURES,
            "candidate_features": CAND_FEATURES,
            "objectives": {
                "L0": "binary log-loss",
                "TAIL_CAL": "log-loss + lambda=1.0 * fee-adjusted miss cost * I(p_market in [0.80,0.95)) * (1-y) * p^2",
                "FOCAL_TAIL": "focal gamma=2 weighted by fee-adjusted miss cost in [0.80,0.95), log-loss elsewhere",
                "iso": "chronological post-hoc isotonic: F1 within-train 75/25 date holdout; F2 fit on F1 OOS; F3 fit on F1+F2 OOS",
            },
            "monotone": "logit_p = +1",
            "market_baseline_F1F2": "B1_market_close = real-vig side fair (consensus_main/book_contract/book_game_contract)",
            "market_baseline_F3": "Kalshi mid (bid+ask)/2",
            "fee": "ceil(7*p*(1-p)*100)/100 taker; ROI uses real side ask",
        },
        "gradient_check": gcheck,
        "units": unit_results,
        "metrics_rows": all_metric_rows,
        "candidate_tests": cand_tests,
        "formal_tests": formal_tests,
        "roi_rows": roi_rows,
        "top_roi": top_roi,
        "top_focus_brier_score_tests": top_scores,
        "elapsed_sec": round(time.time() - t0, 1),
    }
    (OUT_DIR / "study_metrics.json").write_text(json.dumps(clean_json(result), indent=2))
    if pred_frames:
        pred = pd.concat(pred_frames, ignore_index=True)
        pred.to_csv(OUT_DIR / "oos_preds.csv", index=False)
        log(f"wrote oos_preds.csv rows={len(pred)}")
    (OUT_DIR / "worker_done.json").write_text(json.dumps({
        "ok": True, "verdict": verdict,
        "rows": int(sum(len(f) for f in pred_frames)) if pred_frames else 0,
        "elapsed_sec": round(time.time() - t0, 1)}, indent=2))
    log(f"DONE verdict={verdict} tests={n_tests} bh={n_bh} elapsed={time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
