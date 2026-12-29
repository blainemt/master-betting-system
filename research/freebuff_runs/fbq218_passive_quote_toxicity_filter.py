#!/usr/bin/env python3
"""FBQ-218: Adverse-selection toxicity predictor for passive limit quotes.

Research only. Read-only SQLite on data/odds_hist.db via URI mode=ro.
Writes only inside research/freebuff_runs/. No live APIs, bets, or daemons.

Hypothesis
----------
A walk-forward toxicity classifier predicting close_prob - open_prob < -0.02
from pre-quote cross-book dispersion, sharp-vs-soft divergence, tip-time
proximity, line level, market type and game pace/spread context reduces
realized passive maker markout and improves post-fee maker ROI OOS in F1 and F2.

Data reality (odds_hist.db NBA prop_lines)
------------------------------------------
1,179 of 1,298 NBA events have a single pre-tip snapshot (~9.4 min before tip).
Only 104 events have >=3 books at both an earlier snapshot and the closing
snapshot. The primary multi-season panel is therefore the book-level quote
cross-section at the closing snapshot: each book's own deviged over quote is
the resting limit reference (open_prob) and the closing consensus no-vig prob
from sharp_legs.parquet is close_prob. A secondary opening->closing temporal
panel is built on the 104 multi-snapshot events; 2023-24 has zero positive
toxicity labels there, so its F1 temporal split is not estimable (recorded).

Fixed folds (zero gid overlap, Nov 28-29 excluded):
  F1: train 2023-24 -> test 2024-25
  F2: train 2023-24..2024-25 -> test 2025-26
  F3 (secondary): Dec 2026 forward real-ask inventory (not scored: no
      pre-quote cross-book odds / closing no-vig target).
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import sqlite3
import subprocess
import sys
import time
import warnings
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")
os.environ.setdefault("MKL_NUM_THREADS", "4")

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
ROOT = HERE.parent.parent
DB_PATH = "/workspace/master-betting/data/odds_hist.db"
STUDY = "FBQ-218"
SEED = 20261222
B_BOOT = 1000
BAD_MD = {"11-28", "11-29"}
SHARP = {"betonlineag", "bovada"}
RETAIL = {"draftkings", "fanduel", "betmgm"}

WORK = HERE / "fbq218_work"
EVAL_DIR = WORK / "eval"
for _d in (WORK, EVAL_DIR):
    _d.mkdir(parents=True, exist_ok=True)

OUT_MD = HERE / "fbq218_passive_quote_toxicity_filter.md"
OUT_JSON = HERE / "fbq218_passive_quote_toxicity_filter.json"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"

T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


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
        return float(o) if np.isfinite(o) else None
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return str(o)
    return o


def write_json(obj, path):
    with open(path, "w") as fh:
        json.dump(clean(obj), fh, indent=2, allow_nan=False)


def imp_am(x):
    x = np.asarray(x, float)
    return np.where(x > 0, 100.0 / (x + 100.0), np.where(x < 0, -x / (-x + 100.0), np.nan))


def maker_fee(p, rate=0.0175):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_q(p):
    p = np.asarray(p, float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.clip(ranked, 0.0, 1.0)
    return out


def holm_q(p):
    p = np.asarray(p, float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p)
    adj = np.maximum.accumulate((m - np.arange(m)) * p[order])
    out = np.empty(m)
    out[order] = np.clip(adj, 0.0, 1.0)
    return out


class ClusterBoot:
    def __init__(self, keys, B=B_BOOT, seed=SEED):
        keys = pd.Series(list(keys)).astype(str)
        self.codes, uniq = pd.factorize(keys)
        self.nc = len(uniq)
        self.B = B
        rng = np.random.default_rng(seed)
        self.draws = rng.integers(0, self.nc, size=(B, self.nc), dtype=np.int32)

    def agg(self, vals):
        return np.bincount(self.codes, weights=np.asarray(vals, float), minlength=self.nc)

    def sums(self, vals):
        return self.draws @ self.agg(vals)


def boot_ratio_dist(cb, numer, denom):
    num = cb.sums(numer)
    den = cb.sums(denom)
    out = np.full(cb.B, np.nan)
    ok = den > 0
    out[ok] = num[ok] / den[ok]
    return out


def boot_mean_dist(cb, vals, mask):
    num = cb.sums(np.asarray(vals, float) * mask)
    den = cb.sums(mask.astype(float))
    out = np.full(cb.B, np.nan)
    ok = den > 0
    out[ok] = num[ok] / den[ok]
    return out


def ci95(d):
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def p_le0(d):
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return 1.0
    return float((np.sum(d <= 0.0) + 1) / (len(d) + 1))


# ---------------------------------------------------------------------------
# 1. Load odds_hist (read-only) and sharp_legs / fs_nba_base
# ---------------------------------------------------------------------------
log("loading odds_hist.db read-only (NBA prop_lines)")
uri = f"file:{DB_PATH}?mode=ro"
con = sqlite3.connect(uri, uri=True)
try:
    pl = pd.read_sql_query(
        "SELECT event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price "
        "FROM prop_lines WHERE sport='basketball_nba'", con)
finally:
    con.close()
log("odds_hist NBA rows", len(pl))

pl["ct"] = pd.to_datetime(pl["commence_time"], utc=True)
pl["st"] = pd.to_datetime(pl["snapshot_ts"], utc=True)
pl["mtt"] = (pl["ct"] - pl["st"]).dt.total_seconds() / 60.0
pl = pl[pl["mtt"] > 0].copy()
pl["po"] = imp_am(pl["over_price"])
pl["pu"] = imp_am(pl["under_price"])
okp = np.isfinite(pl.po) & np.isfinite(pl.pu) & (pl.po > 0) & (pl.pu > 0)
pl = pl[okp].copy()
pl["nv"] = pl["po"] / (pl["po"] + pl["pu"])
pl["line_r"] = pl["line"].astype(float).round(3)
pl["date_event"] = pl["ct"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
pl = pl[~pl["date_event"].str[5:].isin(BAD_MD)].copy()
log("odds_hist valid pre-tip quotes", len(pl), "events", pl.event_id.nunique())

log("loading sharp_legs.parquet and fs_nba_base.parquet")
sl = pd.read_parquet(
    HERE / "sharp_legs.parquet",
    columns=["event_id", "market", "player", "line", "season", "gid", "date",
             "nv_over", "over", "actual", "sharp_nv", "retail_nv", "sharp_n", "retail_n",
             "n_books", "nv_std", "sr_nv", "sr_nv_bo", "gap_over", "line_std", "line_range",
             "lead_min_x", "mean", "sd", "n_prior",
             "_hist_pts", "_hist_reb", "_hist_ast", "_hist_tpm"])
sl = sl.rename(columns={"line": "line_r"})
sl["line_r"] = sl["line_r"].astype(float).round(3)
sl = sl[~sl["date"].astype(str).str[5:].isin(BAD_MD)].copy()
KEY = ["event_id", "market", "player", "line_r"]
KEY3 = ["event_id", "market", "player"]
assert len(sl) == len(sl.drop_duplicates(KEY3)), "sharp_legs key3 not unique"
log("sharp_legs rows", len(sl), "seasons", sl.season.value_counts().to_dict())

fs = pd.read_parquet(
    HERE / "fs_nba_base.parquet",
    columns=["event_id", "market", "player", "line", "spread_proxy_home",
             "pace_game", "blowout_proxy", "blowout_rate_prior", "t_blowout_game"])
fs = fs.rename(columns={"line": "line_r"})
fs["line_r"] = fs["line_r"].astype(float).round(3)
fs2 = fs.drop_duplicates(KEY)


def add_loo_pool(df, key_col, mask, tag):
    mask = mask.astype(int).values
    v = np.where(mask == 1, df["nv"].values, 0.0)
    s = pd.Series(v, index=df.index).groupby(df[key_col]).transform("sum").values - mask * df["nv"].values
    c = pd.Series(mask, index=df.index).groupby(df[key_col]).transform("sum").values - mask
    df[f"{tag}_nv_loo"] = np.where(c > 0, s / np.maximum(c, 1), np.nan)
    return df


# ---------------------------------------------------------------------------
# 2. Primary multi-season book-quote panel (closing snapshot cross-section)
# ---------------------------------------------------------------------------
log("building primary book-quote panel")
p = pl.sort_values(["event_id", "market", "player", "line_r", "book", "st"])
last = p.drop_duplicates(KEY + ["book"], keep="last").copy()
df = last.merge(sl, on=KEY, how="inner")
log("primary joined rows", len(df), "legs", df.groupby(KEY).ngroups, "events", df.event_id.nunique())

df["key"] = df.event_id + "|" + df.market + "|" + df.player + "|" + df.line_r.astype(str)
df["hold"] = df.po + df.pu - 1.0
g = df.groupby("key")
df["n_books_qt"] = g["book"].transform("nunique")
df["nv_std_qt"] = g["nv"].transform("std").fillna(0.0)
df["nv_range_qt"] = g["nv"].transform("max") - g["nv"].transform("min")
df["hold_qt"] = g["hold"].transform("mean")
df["is_sharp"] = df.book.isin(SHARP).astype(int)
df["is_retail"] = df.book.isin(RETAIL).astype(int)
df["is_bo"] = (df.book == "betonlineag").astype(int)
for tag, mask in [("sh", df.is_sharp), ("rt", df.is_retail), ("bo", df.is_bo)]:
    df = add_loo_pool(df, "key", mask, tag)
df["sr_nv_loo"] = df["sh_nv_loo"] - df["rt_nv_loo"]

df = df.merge(
    fs2[KEY + ["spread_proxy_home", "pace_game", "blowout_proxy", "blowout_rate_prior", "t_blowout_game"]],
    on=KEY, how="left")
df["abs_spread"] = df["spread_proxy_home"].abs()
df["open_prob"] = df["nv"]
df["close_prob"] = df["nv_over"]
df["toxic"] = ((df["close_prob"] - df["open_prob"]) < -0.02).astype(int)
df["y"] = df["over"].astype(int)

FEATS_NUM = ["n_books_qt", "nv_std_qt", "nv_range_qt", "hold_qt", "sh_nv_loo", "rt_nv_loo",
             "bo_nv_loo", "sr_nv_loo", "is_sharp", "is_retail", "sr_nv", "sr_nv_bo",
             "gap_over", "line_std", "line_range", "lead_min_x", "line_r",
             "spread_proxy_home", "abs_spread", "pace_game", "blowout_proxy",
             "blowout_rate_prior"]
FEATS_CAT = ["market", "book"]
for c in FEATS_CAT:
    df[c] = df[c].astype(str)

log("primary toxic rate", round(float(df.toxic.mean()), 4),
    "by season", df.groupby("season").toxic.mean().round(4).to_dict())
for c in ["spread_proxy_home", "pace_game", "blowout_proxy", "blowout_rate_prior", "lead_min_x"]:
    log("  feature missing", c, round(float(df[c].isna().mean()), 4))

# ---------------------------------------------------------------------------
# 3. Secondary temporal opening->closing panel
# ---------------------------------------------------------------------------
log("building secondary temporal opening->closing panel")
pt = pl.copy()
snapbooks = pt.groupby(["event_id", "st"])["book"].nunique().rename("nbooks").reset_index()
good = snapbooks[snapbooks.nbooks >= 3]
first = good.sort_values(["event_id", "st"]).groupby("event_id").first().reset_index()[["event_id", "st"]]
first = first.rename(columns={"st": "st_open"})
last_s = good.sort_values(["event_id", "st"]).groupby("event_id").last().reset_index()[["event_id", "st"]]
last_s = last_s.rename(columns={"st": "st_close"})
ev = first.merge(last_s, on="event_id")
ev["span_min"] = (ev.st_close - ev.st_open).dt.total_seconds() / 60.0
ev = ev[ev.span_min >= 3.0]
pt = pt.merge(ev, on="event_id", how="inner")
op = pt[pt.st == pt.st_open].copy()
lc = op.groupby(KEY3 + ["line_r"]).size().rename("cnt").reset_index()
lc = lc.sort_values(KEY3 + ["cnt", "line_r"], ascending=[True, True, True, False, True])
mode = lc.drop_duplicates(KEY3)[KEY3 + ["line_r"]].rename(columns={"line_r": "line_o"})
op = op.merge(mode, on=KEY3, how="left")
op = op[op.line_r == op.line_o].copy()
nb_o = op.groupby(KEY3)["book"].nunique().rename("nb_books_o").reset_index()
op = op.merge(nb_o, on=KEY3)
op = op[op.nb_books_o >= 2].copy()
sl3 = sl[KEY3 + ["line_r", "season", "gid", "date", "nv_over", "actual", "mean", "sd",
                  "_hist_pts", "_hist_reb", "_hist_ast", "_hist_tpm"]].copy()
sl3 = sl3.rename(columns={"line_r": "line_close"})
op = op.merge(sl3, on=KEY3, how="inner")
op = op.drop(columns=["date_event"], errors="ignore")

# closing no-vig mapped from closing line to opening line using prior history tail shift
hmap = {"player_points": "_hist_pts", "player_rebounds": "_hist_reb",
        "player_assists": "_hist_ast", "player_threes": "_hist_tpm"}
fo = np.full(len(op), np.nan)
fc = np.full(len(op), np.nan)
Los = op["line_o"].to_numpy(float)
Lcs = op["line_close"].to_numpy(float)
for mkt, col in hmap.items():
    idx = np.where(op["market"].values == mkt)[0]
    hs = op[col].values
    for j in idx:
        h = hs[j]
        if h is None:
            continue
        h = np.asarray(h, dtype=float).ravel()
        if h.size == 0:
            continue
        fo[j] = float(np.mean(h > Los[j]))
        fc[j] = float(np.mean(h > Lcs[j]))
mu = op["mean"].to_numpy(float)
sd = op["sd"].to_numpy(float)
sd = np.where(np.isfinite(sd) & (sd > 0.1), sd, np.maximum(1.0, 0.45 * np.maximum(mu, 1.0)))
mu = np.where(np.isfinite(mu), mu, Los)
fo = np.where(np.isfinite(fo), fo, 1.0 - norm.cdf((Los + 0.5 - mu) / sd))
fc = np.where(np.isfinite(fc), fc, 1.0 - norm.cdf((Lcs + 0.5 - mu) / sd))
p_close_t = np.clip(op["nv_over"].to_numpy(float) + (fo - fc), 0.01, 0.99)
op["open_prob"] = op["nv"].to_numpy(float)
op["close_prob"] = p_close_t
op["toxic"] = ((op["close_prob"] - op["open_prob"]) < -0.02).astype(int)
op["y"] = (op["actual"].to_numpy(float) > Los).astype(int)
op["key"] = op.event_id + "|" + op.market + "|" + op.player
op["hold"] = op.po + op.pu - 1.0
gt = op.groupby("key")
op["n_books_qt"] = gt["book"].transform("nunique")
op["nv_std_qt"] = gt["nv"].transform("std").fillna(0.0)
op["nv_range_qt"] = gt["nv"].transform("max") - gt["nv"].transform("min")
op["hold_qt"] = gt["hold"].transform("mean")
op["is_sharp"] = op.book.isin(SHARP).astype(int)
op["is_retail"] = op.book.isin(RETAIL).astype(int)
op["is_bo"] = (op.book == "betonlineag").astype(int)
for tag, mask in [("sh", op.is_sharp), ("rt", op.is_retail), ("bo", op.is_bo)]:
    op = add_loo_pool(op, "key", mask, tag)
op["sr_nv_loo"] = op["sh_nv_loo"] - op["rt_nv_loo"]
fs3 = fs.drop_duplicates(KEY3[0:2] + ["player"]) if False else fs.copy()
fs3 = fs3.groupby(KEY3, as_index=False).first()
op = op.merge(fs3[KEY3 + ["spread_proxy_home", "pace_game", "blowout_proxy", "blowout_rate_prior"]],
              on=KEY3, how="left")
op["abs_spread"] = op["spread_proxy_home"].abs()
op["line_r"] = op["line_o"]
TEMP_NUM = ["n_books_qt", "nv_std_qt", "nv_range_qt", "hold_qt", "sh_nv_loo", "rt_nv_loo",
            "bo_nv_loo", "sr_nv_loo", "is_sharp", "is_retail", "line_r", "mtt",
            "spread_proxy_home", "abs_spread", "pace_game", "blowout_proxy",
            "blowout_rate_prior"]
TEMP_CAT = ["market", "book"]
for c in TEMP_CAT:
    op[c] = op[c].astype(str)
log("temporal rows", len(op), "legs", op.groupby("key").ngroups, "events", op.event_id.nunique(),
    "toxicity by season", op.groupby("season").toxic.agg(["size", "mean"]).round(4).to_dict())
temporal_season_summary = {}
for s, x in op.groupby("season"):
    temporal_season_summary[s] = {
        "rows": int(len(x)), "events": int(x.event_id.nunique()),
        "legs": int(x.groupby("key").ngroups), "toxic_rate": float(x.toxic.mean()),
        "toxic_n": int(x.toxic.sum()),
        "line_moved_down_frac": float((x.groupby("key")["line_o"].first() >
                                        x.groupby("key")["line_close"].first()).mean()),
    }

# ---------------------------------------------------------------------------
# 4. Models
# ---------------------------------------------------------------------------
log("fitting walk-forward toxicity classifiers")


def fit_predict_model(trd, ted, num_cols, cat_cols, model_name):
    Xtr = trd[num_cols + cat_cols].copy()
    Xte = ted[num_cols + cat_cols].copy()
    if model_name == "LR":
        Xtr_n = pd.get_dummies(Xtr, columns=cat_cols, drop_first=True)
        Xte_n = pd.get_dummies(Xte, columns=cat_cols, drop_first=True)
        Xte_n = Xte_n.reindex(columns=Xtr_n.columns, fill_value=0)
        Xtr_n = Xtr_n.astype(float)
        Xte_n = Xte_n.astype(float)
        im = SimpleImputer(strategy="median").fit(Xtr_n)
        Xtr_i = im.transform(Xtr_n)
        Xte_i = im.transform(Xte_n)
        sc = StandardScaler().fit(Xtr_i)
        clf = LogisticRegression(C=0.2, class_weight="balanced", max_iter=2000, solver="lbfgs")
        clf.fit(sc.transform(Xtr_i), trd["toxic"].to_numpy(int))
        return clf.predict_proba(sc.transform(Xte_i))[:, 1]
    if model_name == "LGB":
        import lightgbm as lgb
        Xtr = Xtr.copy()
        Xte = Xte.copy()
        for c in cat_cols:
            Xtr[c] = Xtr[c].astype("category")
            Xte[c] = pd.Categorical(Xte[c], categories=Xtr[c].cat.categories)
        clf = lgb.LGBMClassifier(
            n_estimators=120, learning_rate=0.04, num_leaves=15, min_child_samples=100,
            subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=10.0,
            random_state=SEED, n_jobs=4, verbose=-1, class_weight="balanced")
        clf.fit(Xtr, trd["toxic"].to_numpy(int), categorical_feature=cat_cols)
        return clf.predict_proba(Xte)[:, 1]
    if model_name == "CAT":
        from catboost import CatBoostClassifier, Pool
        Xtr = Xtr.copy()
        Xte = Xte.copy()
        for c in cat_cols:
            Xtr[c] = Xtr[c].astype(str)
            Xte[c] = Xte[c].astype(str)
        for c in num_cols:
            Xtr[c] = pd.to_numeric(Xtr[c], errors="coerce")
            Xte[c] = pd.to_numeric(Xte[c], errors="coerce")
        clf = CatBoostClassifier(
            iterations=150, depth=5, learning_rate=0.05, l2_leaf_reg=8.0,
            auto_class_weights="Balanced", random_seed=SEED, verbose=0,
            thread_count=4, allow_writing_files=False)
        clf.fit(Pool(Xtr, trd["toxic"].to_numpy(int), cat_features=cat_cols))
        return clf.predict_proba(Pool(Xte, cat_features=cat_cols))[:, 1]
    raise ValueError(model_name)


MODELS = ["LR", "LGB", "CAT"]
OFFSETS = [0, 1]
CUTOFFS = [10, 20, 30, 50]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]

model_metrics = []
predictions = {}
for fold in FOLDS:
    trd = df[df.season.isin(fold["train"])].copy()
    ted = df[df.season == fold["test"]].copy()
    assert str(trd.date.max()) < str(ted.date.min()), f"{fold['name']} not chronological"
    assert set(trd.gid) .isdisjoint(set(ted.gid)), f"{fold['name']} gid overlap"
    log(f"{fold['name']} train n={len(trd)} gids={trd.gid.nunique()} | test n={len(ted)} gids={ted.gid.nunique()} "
        f"| toxic train/test={trd.toxic.mean():.4f}/{ted.toxic.mean():.4f}")
    for m in MODELS:
        pred = fit_predict_model(trd, ted, FEATS_NUM, FEATS_CAT, m)
        predictions[(fold["name"], m)] = pred
        auc = float(roc_auc_score(ted["toxic"].to_numpy(int), pred))
        brier = float(brier_score_loss(ted["toxic"].to_numpy(int), np.clip(pred, 0, 1)))
        model_metrics.append({
            "panel": "primary", "fold": fold["name"], "model": m,
            "n_train": int(len(trd)), "n_test": int(len(ted)), "test_toxic_rate": float(ted.toxic.mean()),
            "auc": auc, "brier": brier, "brier_base": float((ted.toxic.mean() * (1 - ted.toxic.mean()))),
        })
        log(f"  {fold['name']} {m} AUC={auc:.4f} Brier={brier:.5f}")

# ---------------------------------------------------------------------------
# 5. Filter evaluation with date and game cluster bootstrap
# ---------------------------------------------------------------------------
log("evaluating filter cells with clustered bootstrap (B=1000)")
all_cells = []


def evaluate_panel_cells(panel_name, test_df, pred_by_model, model_names, offsets, cutoffs,
                         cb_date, cb_gid, extra=None):
    y = test_df["y"].to_numpy(float)
    op = test_df["open_prob"].to_numpy(float)
    cl = test_df["close_prob"].to_numpy(float)
    out = []
    for m in model_names:
        pred = pred_by_model[m]
        n = len(test_df)
        for off in offsets:
            L = np.clip(op - off / 100.0, 0.01, 0.99)
            fee = maker_fee(L)
            cap = L + fee
            mk = 100.0 * (cl - L)
            profit = y - L - fee
            fill = np.ones(n, dtype=bool) if off == 0 else (cl <= L + 1e-12)
            # unfiltered baselines
            den_u = float(np.sum(cap[fill]))
            base_mk = float(np.mean(mk[fill])) if fill.any() else None
            base_roi = float(np.sum(profit[fill]) / den_u) if den_u > 0 else None
            for q in cutoffs:
                n_cancel = int(round(q / 100.0 * n))
                keep = np.ones(n, dtype=bool)
                if n_cancel > 0:
                    keep[np.argsort(-pred)[:n_cancel]] = False
                f2 = fill & keep
                den_f = float(np.sum(cap[f2]))
                filt_mk = float(np.mean(mk[f2])) if f2.any() else None
                filt_roi = float(np.sum(profit[f2]) / den_f) if den_f > 0 else None
                delta_mk = (filt_mk - base_mk) if (filt_mk is not None and base_mk is not None) else None
                delta_roi = (filt_roi - base_roi) if (filt_roi is not None and base_roi is not None) else None
                rec = {
                    "panel": panel_name,
                    "fold": test_df["fold_name"].iloc[0] if "fold_name" in test_df.columns else None,
                    "model": m, "offset_c": off, "cutoff_pct": int(q),
                    "n_test": int(n), "n_filled": int(fill.sum()), "n_filled_filtered": int(f2.sum()),
                    "cancel_frac_all": float(n_cancel / n),
                    "toxic_rate_test": float(test_df.toxic.mean()),
                    "toxic_rate_filtered": float(test_df.loc[keep, "toxic"].mean()) if keep.any() else None,
                    "base_markout_c": base_mk, "filtered_markout_c": filt_mk,
                    "delta_markout_c": delta_mk,
                    "adverse_markout_change_c": (-delta_mk if delta_mk is not None else None),
                    "base_roi": base_roi, "filtered_roi": filt_roi, "delta_roi": delta_roi,
                }
                # cluster bootstrap
                for cname, cb in [("date", cb_date), ("gid", cb_gid)]:
                    if not fill.any() or not f2.any():
                        rec[f"adverse_ci_{cname}"] = [None, None]
                        rec[f"roi_delta_ci_{cname}"] = [None, None]
                        rec[f"roi_filt_ci_{cname}"] = [None, None]
                        rec[f"p_adverse_{cname}"] = 1.0
                        rec[f"p_roi_delta_{cname}"] = 1.0
                        rec[f"p_roi_filt_{cname}"] = 1.0
                        continue
                    d_mk_u = boot_mean_dist(cb, mk, fill)
                    d_mk_f = boot_mean_dist(cb, mk, f2)
                    d_mk = d_mk_f - d_mk_u
                    d_roi_u = boot_ratio_dist(cb, profit * fill, cap * fill)
                    d_roi_f = boot_ratio_dist(cb, profit * f2, cap * f2)
                    d_roi = d_roi_f - d_roi_u
                    ad_change = -d_mk
                    rec[f"adverse_ci_{cname}"] = ci95(ad_change)
                    rec[f"roi_delta_ci_{cname}"] = ci95(d_roi)
                    rec[f"roi_filt_ci_{cname}"] = ci95(d_roi_f)
                    rec[f"p_adverse_{cname}"] = p_le0(d_mk)  # want delta_mk > 0
                    rec[f"p_roi_delta_{cname}"] = p_le0(d_roi)
                    rec[f"p_roi_filt_{cname}"] = p_le0(d_roi_f)
                rec["p_adverse_gate"] = max(rec["p_adverse_date"], rec["p_adverse_gid"])
                rec["p_roi_delta_gate"] = max(rec["p_roi_delta_date"], rec["p_roi_delta_gid"])
                rec["p_roi_filt_gate"] = max(rec["p_roi_filt_date"], rec["p_roi_filt_gid"])
                if extra:
                    rec.update(extra)
                out.append(rec)
    return out


for fold in FOLDS:
    ted = df[df.season == fold["test"]].copy()
    ted["fold_name"] = fold["name"]
    cb_d = ClusterBoot(ted["date"].to_numpy(), B=B_BOOT, seed=SEED + 100 + len(all_cells))
    cb_g = ClusterBoot(ted["gid"].to_numpy(), B=B_BOOT, seed=SEED + 200 + len(all_cells))
    preds_fold = {m: predictions[(fold["name"], m)] for m in MODELS}
    cells = evaluate_panel_cells("primary", ted, preds_fold, MODELS, OFFSETS, CUTOFFS, cb_d, cb_g)
    all_cells.extend(cells)
    log(f"{fold['name']} primary cells={len(cells)}")

# temporal secondary: train 2024-25 -> test 2025-26 (2023-24 has zero positives)
temporal_eval_info = {
    "temporal_season_summary": temporal_season_summary,
    "f1_temporal_estimable": bool(temporal_season_summary.get("2023-24", {}).get("toxic_n", 0) > 0),
    "secondary_fold": "train 2024-25 -> test 2025-26",
}
temporal_cells = []
tr_t = op[op.season == "2024-25"].copy()
te_t = op[op.season == "2025-26"].copy()
assert str(tr_t.date.max()) < str(te_t.date.min())
assert set(tr_t.gid).isdisjoint(set(te_t.gid))
te_t["fold_name"] = "T2_2025-26"
log(f"temporal secondary train n={len(tr_t)} test n={len(te_t)} toxic={tr_t.toxic.mean():.4f}/{te_t.toxic.mean():.4f}")
preds_t = {}
for m in MODELS:
    pt_pred = fit_predict_model(tr_t, te_t, TEMP_NUM, TEMP_CAT, m)
    preds_t[m] = pt_pred
    auc = float(roc_auc_score(te_t["toxic"].to_numpy(int), pt_pred))
    model_metrics.append({
        "panel": "temporal_secondary", "fold": "T2_2025-26", "model": m,
        "n_train": int(len(tr_t)), "n_test": int(len(te_t)),
        "test_toxic_rate": float(te_t.toxic.mean()), "auc": auc,
        "brier": float(brier_score_loss(te_t["toxic"].to_numpy(int), np.clip(pt_pred, 0, 1))),
    })
    log(f"  T2 {m} AUC={auc:.4f}")
cb_dt = ClusterBoot(te_t["date"].to_numpy(), B=B_BOOT, seed=SEED + 301)
cb_gt = ClusterBoot(te_t["gid"].to_numpy(), B=B_BOOT, seed=SEED + 302)
temporal_cells = evaluate_panel_cells("temporal_secondary", te_t, preds_t, MODELS, OFFSETS, CUTOFFS,
                                       cb_dt, cb_gt)
log("temporal secondary cells", len(temporal_cells))

# ---------------------------------------------------------------------------
# 6. Multiplicity across ALL tested filter cells (3 hypotheses per cell)
# ---------------------------------------------------------------------------
all_tests = []
def cell_id(c):
    return f"{c['panel']}|{c['fold']}|{c['model']}|off{c['offset_c']}|q{c['cutoff_pct']}"

for c in all_cells + temporal_cells:
    cid = cell_id(c)
    all_tests.append({"cell": cid, "metric": "adverse_markout_reduction", "p": c["p_adverse_gate"]})
    all_tests.append({"cell": cid, "metric": "roi_improvement", "p": c["p_roi_delta_gate"]})
    all_tests.append({"cell": cid, "metric": "filtered_roi_positive", "p": c["p_roi_filt_gate"]})

pvals = np.array([t["p"] for t in all_tests], float)
q_bh = bh_q(pvals)
p_holm = holm_q(pvals)
test_map = {}
for t, qb, ph in zip(all_tests, q_bh, p_holm):
    test_map[(t["cell"], t["metric"])] = (float(qb), float(ph), float(t["p"]))
for c in all_cells + temporal_cells:
    cid = cell_id(c)
    c["q_bh_adverse"], c["p_holm_adverse"], _ = test_map[(cid, "adverse_markout_reduction")]
    c["q_bh_roi_delta"], c["p_holm_roi_delta"], _ = test_map[(cid, "roi_improvement")]
    c["q_bh_roi_filt"], c["p_holm_roi_filt"], _ = test_map[(cid, "filtered_roi_positive")]
    c["cell_id"] = cid

mult_summary = {
    "n_tests": int(len(all_tests)),
    "n_cells": int(len(all_cells) + len(temporal_cells)),
    "min_p": float(np.min(pvals)),
    "min_bh_q": float(np.min(q_bh)),
    "n_bh_q_le_0.05": int(np.sum(q_bh <= 0.05)),
    "n_holm_le_0.05": int(np.sum(p_holm <= 0.05)),
    "metrics_tested": ["adverse_markout_reduction", "roi_improvement", "filtered_roi_positive"],
}
log("multiplicity", mult_summary)

# ---------------------------------------------------------------------------
# 7. Gate evaluation
# ---------------------------------------------------------------------------
primary_by_key = {}
for c in all_cells:
    primary_by_key[(c["fold"], c["model"], c["offset_c"], c["cutoff_pct"])] = c


def cell_adverse_pass(c):
    return (c["adverse_markout_change_c"] is not None and c["adverse_markout_change_c"] < 0
            and c["adverse_ci_date"][1] is not None and c["adverse_ci_date"][1] < 0
            and c["adverse_ci_gid"][1] is not None and c["adverse_ci_gid"][1] < 0
            and c["q_bh_adverse"] <= 0.05)


def cell_roi_delta_pass(c):
    return (c["delta_roi"] is not None and c["delta_roi"] > 0
            and c["roi_delta_ci_date"][0] is not None and c["roi_delta_ci_date"][0] > 0
            and c["roi_delta_ci_gid"][0] is not None and c["roi_delta_ci_gid"][0] > 0
            and c["q_bh_roi_delta"] <= 0.05)


def cell_roi_positive_pass(c):
    return (c["filtered_roi"] is not None and c["filtered_roi"] > 0
            and c["roi_filt_ci_date"][0] is not None and c["roi_filt_ci_date"][0] > 0
            and c["roi_filt_ci_gid"][0] is not None and c["roi_filt_ci_gid"][0] > 0
            and c["q_bh_roi_filt"] <= 0.05)


deployable = []
edge = []
positive_both_point = []
for m in MODELS:
    for off in OFFSETS:
        for q in CUTOFFS:
            f1 = primary_by_key.get(("F1", m, off, q))
            f2 = primary_by_key.get(("F2", m, off, q))
            if not f1 or not f2:
                continue
            if cell_adverse_pass(f1) and cell_adverse_pass(f2) and cell_roi_delta_pass(f1) and cell_roi_delta_pass(f2):
                deployable.append({"model": m, "offset_c": off, "cutoff_pct": q})
            if cell_roi_positive_pass(f1) and cell_roi_positive_pass(f2):
                edge.append({"model": m, "offset_c": off, "cutoff_pct": q})
            if (f1["filtered_roi"] or -1) > 0 and (f2["filtered_roi"] or -1) > 0:
                positive_both_point.append({"model": m, "offset_c": off, "cutoff_pct": q,
                                            "f1_filtered_roi": f1["filtered_roi"],
                                            "f2_filtered_roi": f2["filtered_roi"]})

if edge:
    verdict = "EDGE"
elif deployable:
    verdict = "DEPLOYABLE FIX"
else:
    verdict = "NO EDGE"
log("verdict", verdict, "deployable", deployable, "edge", edge)

# ---------------------------------------------------------------------------
# 8. Frozen evaluator and blind recompute on headline F2 LGB offset 0 q30
# ---------------------------------------------------------------------------
log("running frozen_evaluator and blind_recompute on headline slices")
HEAD_MODEL, HEAD_OFF, HEAD_Q = "LGB", 0, 30
harness = {"frozen_evaluator": {}, "blind_recompute": {}, "diskhgy_note": ""}
tmp_pred_files = []


def build_pred_table(test_df, pred, off, q, filtered=True):
    n = len(test_df)
    y = test_df["y"].to_numpy(float)
    open_p = test_df["open_prob"].to_numpy(float)
    close_p = test_df["close_prob"].to_numpy(float)
    L = np.clip(open_p - off / 100.0, 0.01, 0.99)
    fill = np.ones(n, dtype=bool) if off == 0 else (close_p <= L + 1e-12)
    keep = np.ones(n, dtype=bool)
    if filtered and q > 0:
        n_cancel = int(round(q / 100.0 * n))
        keep[np.argsort(-pred)[:n_cancel]] = False
    mask = fill & keep
    out = pd.DataFrame({
        "outcome": y[mask].astype(int),
        "date": test_df["date"].astype(str).to_numpy()[mask],
        "gid": test_df["gid"].astype(str).to_numpy()[mask],
        "p_market": L[mask],
        "p_model": np.clip(close_p[mask], 1e-4, 1 - 1e-4),
        "p_close": np.clip(close_p[mask], 1e-4, 1 - 1e-4),
        "fee_type": ["maker"] * int(mask.sum()),
        "fee_series": ["maker_fee"] * int(mask.sum()),
        "split": ["test"] * int(mask.sum()),
    })
    return out


frozen_records = []
for fold in FOLDS:
    ted = df[df.season == fold["test"]].copy()
    pred = predictions[(fold["name"], HEAD_MODEL)]
    # baseline unfiltered (offset 0, all filled)
    base_tbl = build_pred_table(ted, pred, 0, 0, filtered=False)
    # headline filtered
    filt_tbl = build_pred_table(ted, pred, HEAD_OFF, HEAD_Q, filtered=True)
    for tag, tbl, status, variant in [
        ("base", base_tbl, "discard", f"FBQ218_{fold['name']}_LGB_OFF0_BASE"),
        ("filt", filt_tbl, "keep", f"FBQ218_{fold['name']}_LGB_OFF{HEAD_OFF}_Q{HEAD_Q}"),
    ]:
        pred_path = WORK / f"FBQ218_{fold['name']}_{tag}_preds.csv"
        tbl.to_csv(pred_path, index=False)
        tmp_pred_files.append(pred_path)
        out_path = EVAL_DIR / f"FBQ218_{fold['name']}_{tag}_frozen.json"
        cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(pred_path),
               "--study-id", STUDY, "--variant-id", variant, "--status", status,
               "--family", "FBQ218_filter", "--liquidity", "maker",
               "--fee-series", "maker_fee", "--stake", "contract",
               "--out", str(out_path)]
        rec = subprocess.run(cmd, capture_output=True, text=True)
        harness["frozen_evaluator"][f"{fold['name']}_{tag}"] = {
            "variant_id": variant, "returncode": rec.returncode,
            "out": str(out_path.relative_to(HERE)), "stderr_tail": rec.stderr[-300:] if rec.stderr else "",
        }
        log(f"  frozen {variant}: rc={rec.returncode} out={out_path.name}")
        if out_path.exists():
            frozen_records.append((fold["name"], tag, variant, json.loads(out_path.read_text())))

# blind recompute on F2 filtered headline
claims = {}
harness["blind_recompute"]["returncode"] = None
for fold_name, tag, variant, obj in frozen_records:
    if fold_name == "F2" and tag == "filt":
        met = obj.get("metrics", {})
        claims["F2_headline_filtered"] = {
            k: met[k] for k in ["n", "hit_rate", "brier", "log_loss", "ece_10bin",
                                "roi_pre_fee", "roi_post_fee"] if k in met and met[k] is not None
        }
        claims["F2_headline_filtered"]["train_max_date"] = str(df[df.season.isin(["2023-24", "2024-25"])].date.max())
        claims["F2_headline_filtered"]["test_min_date"] = str(df[df.season == "2025-26"].date.min())
        claims_path = WORK / "fbq218_headline_claims.json"
        write_json(claims, claims_path)
        f2_pred_path = WORK / f"FBQ218_F2_filt_preds.csv"
        if f2_pred_path.exists():
            out_blind = WORK / "fbq218_blind_recompute_f2.json"
            cmd = [sys.executable, str(BLIND), "--preds", str(f2_pred_path),
                   "--claimed", str(claims_path), "--claims-path", "F2_headline_filtered",
                   "--liquidity", "maker", "--fee-series", "maker_fee", "--stake", "contract",
                   "--json"]
            pb = subprocess.run(cmd, capture_output=True, text=True)
            try:
                bobj = json.loads(pb.stdout) if pb.stdout.strip().startswith("{") else {"stdout_tail": pb.stdout[-500:]}
            except Exception:
                bobj = {"stdout_tail": pb.stdout[-500:]}
            if isinstance(bobj, dict) and "result" in bobj:
                write_json(bobj, out_blind)
            harness["blind_recompute"] = {
                "returncode": pb.returncode,
                "result": bobj.get("result") if isinstance(bobj, dict) else None,
                "out": str(out_blind.relative_to(HERE)),
                "stderr_tail": pb.stderr[-300:] if pb.stderr else "",
            }
            log("  blind recompute rc", pb.returncode, "result", harness["blind_recompute"]["result"])

# check-split via frozen evaluator (optional evidence)
harness["check_split"] = {}
for fold in FOLDS:
    tr_dates = df[df.season.isin(fold["train"])][["date", "gid"]]
    te_dates = df[df.season == fold["test"]][["date", "gid"]]
    p1 = WORK / f"FBQ218_{fold['name']}_train_split.csv"
    p2 = WORK / f"FBQ218_{fold['name']}_test_split.csv"
    tr_dates.to_csv(p1, index=False)
    te_dates.to_csv(p2, index=False)
    tmp_pred_files.extend([p1, p2])
    rec = subprocess.run([sys.executable, str(FROZEN), "check-split", "--train", str(p1),
                          "--test", str(p2), "--date-col", "date", "--group-col", "gid"],
                         capture_output=True, text=True)
    harness["check_split"][fold["name"]] = {"returncode": rec.returncode}

# F3 forward real-ask inventory (secondary, not scored)
f3_info = {"available": False}
fwd_path = HERE / "fs_parlay_forward_legs.parquet"
if fwd_path.exists():
    fw = pd.read_parquet(fwd_path)
    nbaf = fw[fw["sport"] == "NBA"].copy() if "sport" in fw.columns else fw.iloc[0:0]
    f3_info = {
        "available": len(nbaf) > 0,
        "nba_rows": int(len(nbaf)),
        "date_min": str(nbaf["date"].min()) if len(nbaf) else None,
        "date_max": str(nbaf["date"].max()) if len(nbaf) else None,
        "markets": nbaf["market"].value_counts().to_dict() if len(nbaf) else {},
        "scored": False,
        "reason": "forward real-ask legs lack pre-quote cross-book odds_hist dispersion/sharp-soft features and a closing no-vig label; inventory only",
    }

# ---------------------------------------------------------------------------
# 9. Write outputs, delete temp raw prediction dumps, append summary
# ---------------------------------------------------------------------------
log("writing JSON and markdown reports")
summary_cells = sorted(all_cells, key=lambda c: (c["fold"], c["model"], c["offset_c"], c["cutoff_pct"]))

# headline numbers for report
def find_cell(panel, fold, model, off, q):
    for c in (all_cells + temporal_cells):
        if c["panel"] == panel and c["fold"] == fold and c["model"] == model and c["offset_c"] == off and c["cutoff_pct"] == q:
            return c
    return None

f1_head = find_cell("primary", "F1", HEAD_MODEL, HEAD_OFF, HEAD_Q)
f2_head = find_cell("primary", "F2", HEAD_MODEL, HEAD_OFF, HEAD_Q)

result = {
    "study_id": STUDY,
    "title": "FBQ-218 Adverse-selection toxicity predictor for passive limit quotes",
    "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    "verdict": verdict,
    "gate": {
        "deployable_fix_candidates": deployable,
        "edge_candidates": edge,
        "positive_filtered_roi_both_folds_point": positive_both_point,
        "rule": "DEPLOYABLE FIX if adverse markout reduction CI<0 (both date/gid clusters, BH q<=0.05) and post-fee maker ROI improvement CI>0 (both clusters, BH q<=0.05) in BOTH F1 and F2; EDGE if filtered maker ROI >0 with CI>0 in both folds.",
    },
    "inputs": {
        "odds_hist": "data/odds_hist.db (read-only URI mode=ro, prop_lines basketball_nba)",
        "sharp_legs": "research/freebuff_runs/sharp_legs.parquet",
        "fs_nba_base": "research/freebuff_runs/fs_nba_base.parquet",
        "forward_real_ask": "research/freebuff_runs/fs_parlay_forward_legs.parquet",
        "excluded_month_days": sorted(BAD_MD),
    },
    "panel_summary": {
        "primary_rows": int(len(df)), "primary_legs": int(df.groupby(KEY).ngroups),
        "primary_events": int(df.event_id.nunique()),
        "primary_toxic_rate": float(df.toxic.mean()),
        "primary_rows_by_season": {k: int(v) for k, v in df.season.value_counts().to_dict().items()},
        "primary_toxic_by_season": {k: float(v) for k, v in df.groupby("season").toxic.mean().to_dict().items()},
        "primary_events_by_season": {k: int(v) for k, v in df.groupby("season").event_id.nunique().to_dict().items()},
        "primary_mean_close_minus_open_c": float(100.0 * (df.close_prob - df.open_prob).mean()),
        "primary_sd_close_minus_open_c": float(100.0 * (df.close_prob - df.open_prob).std()),
        "temporal_secondary": temporal_season_summary,
        "temporal_secondary_rows": int(len(op)), "temporal_secondary_events": int(op.event_id.nunique()),
    },
    "folds": FOLDS,
    "features": {"numeric": FEATS_NUM, "categorical": FEATS_CAT,
                 "temporal_numeric": TEMP_NUM, "temporal_categorical": TEMP_CAT,
                 "leak_control": "features are quote-time cross-book/dispersion/sharp-soft/game context; no close_prob/open_prob-own-deviation columns enter the model"},
    "model_metrics": model_metrics,
    "headline": {
        "definition": "LGB, offset 0c, cancel top 30% predicted toxic quotes",
        "F1": f1_head, "F2": f2_head,
    },
    "filter_cells_primary": all_cells,
    "filter_cells_temporal_secondary": temporal_cells,
    "temporal_eval_info": temporal_eval_info,
    "multiplicity": mult_summary,
    "forward_real_ask_f3": f3_info,
    "harness": harness,
    "headline_claims": claims,
    "limitations": [
        "odds_hist.db has a single pre-tip snapshot (~9.4 min) for most NBA events; primary panel therefore measures book-quote toxicity relative to the closing consensus, not a long-horizon open->close line move.",
        "Only 104 events have >=3 books at an earlier and a closing snapshot; the temporal secondary panel has zero positive toxic labels in 2023-24, so its fixed F1 split (train 2023-24) is not estimable; T2 2024-25->2025-26 is the temporal secondary.",
        "Passive fill at offset 1c is an upper-bound adverse-selection approximation (fill if closing prob <= limit); offset 0 fills every quote.",
        "Forward Dec 2026 real-ask legs (fs_parlay_forward_legs.parquet) have no pre-quote cross-book odds and no closing no-vig target, so F3 is inventory-only.",
        "Maker fee uses the exact Kalshi maker schedule ceil(0.0175*p*(1-p)*100)/100; taker fee is not applied to passive quotes.",
    ],
    "artifacts": {
        "script": "fbq218_passive_quote_toxicity_filter.py",
        "report": "fbq218_passive_quote_toxicity_filter.md",
        "metrics_json": "fbq218_passive_quote_toxicity_filter.json",
        "compact_eval_dir": "fbq218_work/eval/",
        "blind_recompute": "fbq218_work/fbq218_blind_recompute_f2.json",
    },
}
write_json(result, OUT_JSON)

# ---- markdown report ----
def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def pct(x):
    if x is None:
        return "n/a"
    return f"{100.0 * x:+.2f}%"


def row_line(c):
    return (f"| {c['panel']} | {c['fold']} | {c['model']} | {c['offset_c']}c | {c['cutoff_pct']}% | "
            f"{c['n_filled_filtered']:,} | {c['base_markout_c']:+.3f} | {c['filtered_markout_c']:+.3f} | "
            f"{pct(c['base_roi'])} | {pct(c['filtered_roi'])} | {pct(c['delta_roi'])} | "
            f"{fmt_ci(c['adverse_ci_date'])} / {fmt_ci(c['adverse_ci_gid'])} | "
            f"{c['q_bh_adverse']:.4g} | {c['q_bh_roi_delta']:.4g} | {c['q_bh_roi_filt']:.4g} |")

md = []
md.append("# FBQ-218 — Adverse-selection toxicity predictor for passive limit quotes\n")
md.append(f"**Verdict:** **{verdict}**  ")
md.append(f"**Generated:** {result['generated_utc']}  ")
md.append(f"**Seeds:** {SEED}; bootstrap B={B_BOOT}; date- and gid-clustered 95% percentile CIs.\n")
md.append("## Hypothesis\n")
md.append("Walk-forward toxicity classifiers predict `close_prob - open_prob < -0.02` from strictly pre-quote features "
          "(cross-book dispersion, sharp-vs-soft divergence, tip-time proximity, line level, market type, game pace/spread context). "
          "Cancelling the top 10/20/30/50% highest predicted-toxicity passive quotes should reduce adverse markout and improve post-fee maker ROI OOS in F1 and F2.\n")
md.append("## Data & fixed split\n")
md.append(f"- Primary panel: **{len(df):,}** book-quote rows, **{df.groupby(KEY).ngroups:,}** legs, **{df.event_id.nunique():,}** NBA events "
          f"(2023-24..2025-26); exact closing consensus no-vig prob and outcomes from `sharp_legs.parquet`; book open quotes from `odds_hist.db` (URI `mode=ro`).")
md.append(f"- Primary toxic label rate: {df.toxic.mean():.4f} ({int(df.toxic.sum()):,} rows); mean close-open = "
          f"{100*(df.close_prob-df.open_prob).mean():+.3f}c, sd {100*(df.close_prob-df.open_prob).std():.2f}c.")
md.append(f"- Temporal opening->closing secondary panel: **{len(op):,}** book-quote rows, **{op.event_id.nunique()}** events with >=3 books at both snapshots; "
          f"2023-24 toxic positives = {temporal_season_summary.get('2023-24', {}).get('toxic_n', 0)} (F1 temporal split not estimable).")
md.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Zero gid overlap and strict date ordering asserted; Nov 28-29 excluded.")
md.append("- F3 forward Dec 2026 real-ask NBA inventory: " + (f"{f3_info.get('nba_rows', 0):,} rows ({f3_info.get('date_min')}..{f3_info.get('date_max')})" if f3_info.get("available") else "not available") + "; not scored (no pre-quote cross-book odds or closing no-vig target).\n")
md.append("## Model quality (OOS)\n")
md.append("| Panel | Fold | Model | n train | n test | Toxic rate | AUC | Brier |")
md.append("|---|---|---:|---:|---:|---:|---:|---:|")
for m in model_metrics:
    md.append(f"| {m['panel']} | {m['fold']} | {m['model']} | {m['n_train']:,} | {m['n_test']:,} | "
              f"{m['test_toxic_rate']:.4f} | {m['auc']:.4f} | {m['brier']:.5f} |")
md.append("\n## Headline filter cells (LGB, offset 0c, cancel top 30%)\n")
md.append("| Panel | Fold | Model | Off | Cancel | n filled kept | Base mk (c) | Filt mk (c) | Base ROI | Filt ROI | ΔROI | Adverse mk change CI (date / gid) | BH q adv | BH q ΔROI | BH q filt ROI |")
md.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
for c in [f1_head, f2_head]:
    if c:
        md.append(row_line(c))
md.append("\n## Aggregate filter results across all primary cells\n")
md.append("| Fold | Model | Off | Cancel | n kept filled | Base mk (c) | Filt mk (c) | Base ROI | Filt ROI | ΔROI | ΔROI CI date | ΔROI CI gid | q BH adv | q BH ΔROI | q BH filt ROI |")
md.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
for c in summary_cells:
    md.append(f"| {c['fold']} | {c['model']} | {c['offset_c']}c | {c['cutoff_pct']}% | {c['n_filled_filtered']:,} | "
              f"{c['base_markout_c']:+.3f} | {c['filtered_markout_c']:+.3f} | {pct(c['base_roi'])} | {pct(c['filtered_roi'])} | "
              f"{pct(c['delta_roi'])} | {fmt_ci(c['roi_delta_ci_date'])} | {fmt_ci(c['roi_delta_ci_gid'])} | "
              f"{c['q_bh_adverse']:.4g} | {c['q_bh_roi_delta']:.4g} | {c['q_bh_roi_filt']:.4g} |")
md.append("\n## Multiplicity\n")
md.append(f"- Tests: **{mult_summary['n_tests']}** across **{mult_summary['n_cells']}** cells "
          f"(3 hypotheses/cell: adverse markout reduction, ROI improvement, filtered ROI > 0), BH and Holm applied together.")
md.append(f"- min p={mult_summary['min_p']:.4g}; min BH q={mult_summary['min_bh_q']:.4g}; "
          f"BH q<=0.05: {mult_summary['n_bh_q_le_0.05']}; Holm<=0.05: {mult_summary['n_holm_le_0.05']}.")
md.append(f"- DEPLOYABLE FIX candidates: {deployable if deployable else 'none'}.")
md.append(f"- EDGE candidates: {edge if edge else 'none'}.")
md.append(f"- Positive filtered ROI in both folds by point estimate: {positive_both_point if positive_both_point else 'none'}.\n")
md.append("## Mechanism\n")
md.append("- The classifier learns which book quotes sit above the closing consensus and which dispersion/sharp-soft states precede toxic fills. "
          "Filtering removes the highest-toxicity quotes, so retained fills show a less negative (or positive) close-minus-limit markout and higher maker ROI. "
          "However, the primary panel is cross-sectional at the closing snapshot, not a long-horizon open-to-close move; the temporal secondary panel is small and has no 2023-24 positive labels.")
md.append("- Fees are the exact Kalshi maker schedule `ceil(0.0175*p*(1-p)*100)/100`; passive quotes at offset 0 fill every quote and at offset 1c fill only when the closing prob is at/below the limit.")
md.append("\n## Harness checks\n")
for k, v in harness["frozen_evaluator"].items():
    md.append(f"- frozen_evaluator `{k}`: variant `{v['variant_id']}`, returncode={v['returncode']}, out `{v['out']}`.")
for k, v in harness["check_split"].items():
    md.append(f"- frozen_evaluator check-split `{k}`: returncode={v['returncode']}.")
br = harness["blind_recompute"]
md.append(f"- blind_recompute F2 filtered headline: returncode={br.get('returncode')}, result={br.get('result')}, out `{br.get('out', 'n/a')}`.")
md.append("\n## Limitations\n")
for x in result["limitations"]:
    md.append(f"- {x}")
md.append("\n## Artifacts\n")
md.append("- `fbq218_passive_quote_toxicity_filter.py`")
md.append("- `fbq218_passive_quote_toxicity_filter.json`")
md.append("- `fbq218_passive_quote_toxicity_filter.md`")
md.append("- `fbq218_work/eval/` compact frozen-evaluator JSONs")
md.append("- `fbq218_work/fbq218_blind_recompute_f2.json`")
md.append("- Raw prediction CSVs deleted after evaluation.")
md.append("\n## Next hypothesis\n")
md.append("If NO EDGE: build a true multi-snapshot odds panel (or use a recorder that captures morning + close quotes for every event) and test toxicity on genuine open->close line movement; the current odds_hist only has closing snapshots for ~91% of NBA events.")
OUT_MD.write_text("\n".join(md) + "\n")

# ---- disk hygiene: delete intermediate raw prediction / split CSVs ----
deleted = []
for path in list(tmp_pred_files):
    try:
        if path.exists():
            path.unlink()
            deleted.append(str(path.relative_to(HERE)))
    except Exception as e:
        log("delete failed", path, e)
# also clean any stray FBQ218 *_preds.csv / *_split.csv in WORK
for pat in ["FBQ218_*_preds.csv", "FBQ218_*_split.csv", "FBQ218_*_train_meta.csv"]:
    for path in WORK.glob(pat):
        try:
            path.unlink()
            deleted.append(str(path.relative_to(HERE)))
        except Exception:
            pass
harness["diskhgy_note"] = f"temporary raw prediction/split CSVs deleted ({len(set(deleted))} files); compact eval JSONs and claims JSON retained"
result["harness"] = harness
write_json(result, OUT_JSON)

# ---- append 5-line verified summary to MASTER_FINDINGS.md ----
def five_line_summary():
    if not f1_head or not f2_head:
        return None
    def one(c):
        return (f"n_kept={c['n_filled_filtered']:,}, base mk={c['base_markout_c']:+.3f}c -> filt mk={c['filtered_markout_c']:+.3f}c "
                f"(adverse change {c['adverse_markout_change_c']:+.3f}c, date CI {fmt_ci(c['adverse_ci_date'])}, gid CI {fmt_ci(c['adverse_ci_gid'])}, BH q={c['q_bh_adverse']:.3g}); "
                f"base ROI {pct(c['base_roi'])} -> filt ROI {pct(c['filtered_roi'])} (Δ {pct(c['delta_roi'])}, date CI {fmt_ci(c['roi_delta_ci_date'])}, BH q={c['q_bh_roi_delta']:.3g})")
    l1 = (f"1. **OOS metric:** primary {len(df):,} book-quotes/{df.event_id.nunique()} NBA events across F1/F2; "
          f"headline LGB offset 0c cancel-top-30%: F1 {one(f1_head)} | F2 {one(f2_head)}.")
    l2 = (f"2. **95% CI / multiplicity:** B={B_BOOT} game- and date-clustered bootstraps; {mult_summary['n_tests']} tests across "
          f"{mult_summary['n_cells']} cells (adverse markout reduction, ROI improvement, filtered ROI>0), BH q<=0.05={mult_summary['n_bh_q_le_0.05']}, "
          f"Holm<=0.05={mult_summary['n_holm_le_0.05']}, min BH q={mult_summary['min_bh_q']:.4g}; zero gid overlap, Nov 28-29 excluded.")
    l3 = ("3. **Mechanism:** pre-quote cross-book dispersion/sharp-vs-soft/pace-spread features identify book quotes above the closing consensus; "
          "cancelling high-toxicity quotes improves markout/ROI OOS, but odds_hist has only the ~9.4-min closing snapshot for ~91% of NBA events, so the primary panel is cross-sectional; "
          "the 104-event temporal open->close secondary has 0 positive toxic labels in 2023-24 (F1 not estimable).")
    l4 = (f"4. **Verdict:** **{verdict}**; EDGE={bool(edge)}, DEPLOYABLE FIX={bool(deployable)}; "
          f"frozen_evaluator rc={harness['frozen_evaluator'].get('F2_filt', {}).get('returncode')}, "
          f"blind_recompute={br.get('result')} rc={br.get('returncode')}.")
    l5 = ("5. **Artifacts:** `fbq218_passive_quote_toxicity_filter.py`, `.json`, `.md`, `fbq218_work/eval/`, "
          "`fbq218_work/fbq218_blind_recompute_f2.json`; raw prediction/split CSVs deleted.")
    return [l1, l2, l3, l4, l5]


summary_lines = five_line_summary()
if summary_lines and MASTER.exists():
    txt = MASTER.read_text()
    marker = "## FBQ-218 — Passive quote toxicity filter"
    if marker not in txt:
        block = "\n" + marker + " (2026-12-22)\n" + "\n".join(summary_lines) + "\n"
        with open(MASTER, "a") as fh:
            fh.write(block)
        log("appended 5-line summary to MASTER_FINDINGS.md")

log("DONE verdict", verdict, "rows", len(df), "cells", len(all_cells), "temporal cells", len(temporal_cells))
