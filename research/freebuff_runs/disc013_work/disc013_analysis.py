#!/usr/bin/env python3
"""DISC-013: Calibration-first vs accuracy-first model selection, multi-season walk-forward.

Runs on Agent37 Tier 2. Reads AGENT37_INPUT_DIR/panel_hist.parquet and panel_fwd.parquet
(plus frozen_evaluator.py). Writes results JSON to AGENT37_OUTPUT_DIR/disc013_results.json.

Pre-registered design:
- Per sport (NBA, NCAAB), seasons are ordered chronologically. For each test season S with
  >=1 prior season, candidates are fitted ONLY on seasons < S. Trailing performance is
  measured ONLY on seasons < S (walk-forward OOS; the earliest training season uses
  within-season GroupKFold-by-gid CV because no earlier season exists).
- Accuracy-first = argmin trailing Brier. Calibration-first = argmin trailing ECE (10 bin).
  Log-loss-first = argmin trailing log-loss (secondary calibration criterion).
- Take rule (primary): take the side when p_model > ask + one-contract taker fee
  (positive expected post-fee edge per contract). Secondary sensitivities: p > ask
  (pre-fee edge) and p > ask + fee + 0.02.
- Frozen selections are scored on season S taken legs at ask using frozen_evaluator.evaluate
  (exact Kalshi taker fee, flat $1 stake, game-clustered bootstrap, B=1000).
- Paired ROI difference (cal-first minus acc-first) uses a game-clustered bootstrap (B=1000)
  over the shared game universe; each strategy contributes its own taken legs. RFQ 1c haircut
  is evaluated separately. BH/Holm across sport tests.
"""
import json
import os
import time
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

IN0 = Path(os.environ["AGENT37_INPUT_DIR"])
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"])
cands = [IN0, IN0 / "agent37_in"]
IN = next((c for c in cands if (c / "panel_hist.parquet").exists()), IN0)
for c in [IN0, IN0 / "agent37_in", IN]:
    if str(c) not in sys.path:
        sys.path.insert(0, str(c))
import frozen_evaluator as fe  # noqa: E402

SEED = 20261229
B = 1000
EPS = 1e-4
BAD_DATES = {"2026-11-28", "2026-11-29"}
MIN_TAKEN = 50
RULES = ["post_fee_edge", "pre_fee_edge", "post_fee_edge_plus_2c"]


def logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, float), -30, 30)
    return 1.0 / (1.0 + np.exp(-x))


def add_base_features(df):
    d = df.copy()
    d["logit_fair"] = logit(d["fair"].values)
    d["side_yes"] = (d["side"].astype(str).str.upper() == "YES").astype(float)
    d["line_n"] = pd.to_numeric(d["line"], errors="coerce")
    d["alt_n"] = pd.to_numeric(d["alt_dist"], errors="coerce")
    d["abs_logit"] = np.abs(d["logit_fair"])
    return d


FEATS_NUM = ["logit_fair", "side_yes", "line_n", "alt_n", "abs_logit"]
FEATS_ALL = FEATS_NUM + ["market_code"]


class Encoder:
    """Leave-one-game-out target encodings fitted only on the training dataframe."""

    K_MS = 50.0
    K_PL = 30.0

    def init_fit(self, d):
        y = d["hit"].astype(float).values
        self.global_mean = float(y.mean()) if len(y) else 0.5
        g = d.assign(_y=y, _r=y - d["fair"].values)
        self.g = g
        ms = g.groupby(["market", "side"]).agg(n=("_y", "size"), sy=("_y", "sum"), sr=("_r", "sum"))
        self.ms_n = ms["n"].to_dict(); self.ms_sy = ms["sy"].to_dict(); self.ms_sr = ms["sr"].to_dict()
        pl = g.groupby("player_key").agg(n=("_y", "size"), sy=("_y", "sum"), sr=("_r", "sum"))
        self.pl_n = pl["n"].to_dict(); self.pl_sy = pl["sy"].to_dict(); self.pl_sr = pl["sr"].to_dict()
        cats = sorted(d["market"].astype(str).unique())
        self.cat_map = {c: i for i, c in enumerate(cats)}
        # same-game totals for LOO on training rows
        msg = g.groupby(["market", "side", "gid"]).agg(cn=("_y", "size"), cy=("_y", "sum"), cr=("_r", "sum"))
        self.msg_cn = msg["cn"].to_dict(); self.msg_cy = msg["cy"].to_dict(); self.msg_cr = msg["cr"].to_dict()
        plg = g.groupby(["player_key", "gid"]).agg(cn=("_y", "size"), cy=("_y", "sum"), cr=("_r", "sum"))
        self.plg_cn = plg["cn"].to_dict(); self.plg_cy = plg["cy"].to_dict(); self.plg_cr = plg["cr"].to_dict()
        return self

    def _apply(self, d, loo):
        d = d.copy()
        ms_keys = list(zip(d["market"].astype(str), d["side"].astype(str)))
        n = np.array([self.ms_n.get(k, 0) for k in ms_keys], dtype=float)
        sy = np.array([self.ms_sy.get(k, 0.0) for k in ms_keys], dtype=float)
        sr = np.array([self.ms_sr.get(k, 0.0) for k in ms_keys], dtype=float)
        pl_keys = d["player_key"].astype(str).values
        pn = np.array([self.pl_n.get(k, 0) for k in pl_keys], dtype=float)
        psy = np.array([self.pl_sy.get(k, 0.0) for k in pl_keys], dtype=float)
        psr = np.array([self.pl_sr.get(k, 0.0) for k in pl_keys], dtype=float)
        if loo:
            msg_keys = list(zip(d["market"].astype(str), d["side"].astype(str), d["gid"].astype(str)))
            cn = np.array([self.msg_cn.get(k, 0) for k in msg_keys], dtype=float)
            cy = np.array([self.msg_cy.get(k, 0.0) for k in msg_keys], dtype=float)
            cr = np.array([self.msg_cr.get(k, 0.0) for k in msg_keys], dtype=float)
            n = n - cn; sy = sy - cy; sr = sr - cr
            plg_keys = list(zip(d["player_key"].astype(str), d["gid"].astype(str)))
            pcn = np.array([self.plg_cn.get(k, 0) for k in plg_keys], dtype=float)
            pcy = np.array([self.plg_cy.get(k, 0.0) for k in plg_keys], dtype=float)
            pcr = np.array([self.plg_cr.get(k, 0.0) for k in plg_keys], dtype=float)
            pn = pn - pcn; psy = psy - pcy; psr = psr - pcr
        d["te_mkt_side_hit"] = (sy + self.K_MS * self.global_mean) / (n + self.K_MS)
        d["te_mkt_side_resid"] = sr / (n + self.K_MS)
        d["te_player_hit"] = np.where(pn > 0, (psy + self.K_PL * self.global_mean) / (pn + self.K_PL),
                                      self.global_mean)
        d["te_player_resid"] = np.where(pn > 0, psr / (pn + self.K_PL), 0.0)
        d["market_code"] = [self.cat_map.get(str(m), -1) for m in d["market"]]
        return d

    def transform_train(self, d):
        return self._apply(d, loo=True)

    def transform(self, d):
        return self._apply(d, loo=False)


def prep_train(df):
    d = add_base_features(df)
    enc = Encoder().init_fit(d)
    return enc.transform_train(d), enc


def prep_test(df, enc):
    return enc.transform(add_base_features(df))


class CandidateFitter:
    GBDT_PARAMS = dict(
        objective="binary", learning_rate=0.05, num_leaves=15, min_child_samples=100,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
        n_estimators=150, n_jobs=2, verbose=-1, random_state=SEED,
    )

    def __init__(self):
        self.fitted = None

    def _fit_gbdt(self, tr, feats):
        ds = lgb.Dataset(tr[feats], label=tr["hit"].astype(float).values,
                         init_score=tr["logit_fair"].values, free_raw_data=False)
        return lgb.train(self.GBDT_PARAMS, ds, num_boost_round=150)

    @staticmethod
    def _pred_gbdt(booster, d, feats):
        raw = booster.predict(d[feats], raw_score=True)
        return sigmoid(raw + d["logit_fair"].values)

    def fit(self, train_df):
        tr, enc = prep_train(train_df)
        y = tr["hit"].astype(float).values
        f = self.fitted = {"enc": enc}
        lr = LogisticRegression(C=1e6, max_iter=200)
        lr.fit(tr[["logit_fair"]].values, y)
        f["platt"] = lr
        base = tr["te_mkt_side_hit"].values
        best_w, best_ll = 0.0, None
        for w in np.linspace(0.0, 1.0, 21):
            p = np.clip((1 - w) * tr["fair"].values + w * base, EPS, 1 - EPS)
            ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
            if best_ll is None or ll < best_ll:
                best_ll, best_w = ll, float(w)
        f["shrink_w"] = best_w
        feats = [c for c in FEATS_ALL if c in tr.columns]
        f["feats"] = feats
        f["gbdt"] = self._fit_gbdt(tr, feats)
        n_groups = tr["gid"].astype(str).nunique()
        n_splits = int(min(3, max(2, n_groups)))
        gkf = GroupKFold(n_splits=n_splits)
        oof = np.full(len(tr), np.nan)
        groups = tr["gid"].astype(str).values
        for itr, iva in gkf.split(tr, y, groups):
            t_fold = tr.iloc[itr]
            v_fold = tr.iloc[iva]
            b = self._fit_gbdt(t_fold, feats)
            oof[iva] = self._pred_gbdt(b, v_fold, feats)
        ok = np.isfinite(oof)
        cal = LogisticRegression(C=1e6, max_iter=200)
        cal.fit(logit(oof[ok]).reshape(-1, 1), y[ok])
        f["gbdt_cal"] = cal
        return self

    def predict(self, test_df):
        f = self.fitted
        te = prep_test(test_df, f["enc"])
        out = {}
        out["market_anchor"] = np.clip(te["fair"].values, EPS, 1 - EPS)
        p_plat = f["platt"].predict_proba(te[["logit_fair"]].values)[:, 1]
        out["market_platt"] = np.clip(p_plat, EPS, 1 - EPS)
        w = f["shrink_w"]
        out["market_base_shrink"] = np.clip((1 - w) * te["fair"].values + w * te["te_mkt_side_hit"].values, EPS, 1 - EPS)
        feats = f["feats"]
        p_g = self._pred_gbdt(f["gbdt"], te, feats)
        out["residual_gbdt"] = np.clip(p_g, EPS, 1 - EPS)
        p_cal = f["gbdt_cal"].predict_proba(logit(p_g).reshape(-1, 1))[:, 1]
        out["residual_gbdt_platt"] = np.clip(p_cal, EPS, 1 - EPS)
        return out, te


CANDIDATES = ["market_anchor", "market_platt", "market_base_shrink",
              "residual_gbdt", "residual_gbdt_platt"]


def predict_all_with_prod(d, pred_dict):
    d = d.copy()
    for k, v in pred_dict.items():
        d["p_" + k] = v
    d["p_prod_model"] = pd.to_numeric(d["f_p_model"], errors="coerce") if "f_p_model" in d.columns else np.nan
    return d


# ---------------- selection metrics ----------------
def trailing_metrics(d, pcol):
    ok = np.isfinite(d[pcol].values) & d["hit"].isin([0, 1]).values
    if ok.sum() < 1:
        return None
    p = np.clip(d[pcol].values[ok], EPS, 1 - EPS)
    y = d["hit"].values[ok].astype(float)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    ece_val, _ = fe.ece(p, y, 10)
    return {"n": int(ok.sum()), "brier": brier, "log_loss": ll, "ece": float(ece_val)}


# ---------------- take masks + evaluation ----------------
def take_masks(d, pcol):
    p = d[pcol].astype(float).values
    ask = d["ask"].astype(float).values
    f1 = np.asarray(fe.kalshi_fee(np.ones_like(ask), ask, "taker", "standard"), dtype=float).reshape(-1)
    return {
        "post_fee_edge": p > ask + f1,
        "pre_fee_edge": p > ask,
        "post_fee_edge_plus_2c": p > ask + f1 + 0.02,
    }


def eval_variant(d, pcol, ask_col="ask"):
    pred = pd.DataFrame({
        "outcome": d["hit"].astype(float).values,
        "p_market": d[ask_col].astype(float).values,
        "p_model": d[pcol].astype(float).values,
        "date": d["date"].astype(str).values,
        "gid": d["gid"].astype(str).values,
        "fee_type": "taker",
    })
    m = fe.evaluate(pred, colmap=None, liquidity="taker", fee_series="standard",
                    stake="dollar", B=B, cluster_col="gid")
    keep = ["n", "n_priced", "hit_rate", "brier", "log_loss", "ece_10bin",
            "brier_model", "brier_market", "roi_pre_fee", "roi_post_fee",
            "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
            "n_clusters", "n_effective_cluster"]
    out = {k: m.get(k) for k in keep if k in m}
    out["roi_post_fee_boot95_row"] = m.get("roi_post_fee_boot95_row")
    out["n_dates"] = int(d["date"].astype(str).nunique())
    out["n_games"] = int(d["gid"].astype(str).nunique())
    return out


def eval_strategy(d, pcol, rule):
    masks = take_masks(d, pcol)
    mask = masks[rule]
    sub = d.loc[mask].copy()
    n_taken = int(len(sub))
    base = {"n_taken": n_taken, "n_total": int(len(d))}
    if n_taken < MIN_TAKEN:
        base["insufficient"] = True
        # still report simple Brier/ECE of selected legs if any
        if n_taken > 0:
            base["hit_rate"] = float(sub["hit"].mean())
            base["mean_ask"] = float(sub["ask"].mean())
        return base
    base["at_ask"] = eval_variant(sub, pcol, "ask")
    sub2 = sub.copy()
    sub2["ask_haircut"] = sub2["ask"] + 0.01
    base["after_fee_plus_1c_haircut"] = eval_variant(sub2, pcol, "ask_haircut")
    return base


def per_row_roi(d, ask_col="ask", haircut=0.0):
    steep = d[ask_col].astype(float).values + haircut
    y = d["hit"].astype(float).values
    C = 1.0 / steep
    fee = np.asarray(fe.kalshi_fee(C, steep, "taker", "standard"), dtype=float).reshape(-1)
    profit_pre = C * (y - steep)
    capital_pre = C * steep
    profit_post = profit_pre - fee
    capital_post = capital_pre + fee
    return profit_pre, capital_pre, profit_post, capital_post


def paired_strategy_boot(d, pcol_a, pcol_b, rule, haircut=0.0, b=B, seed=SEED):
    """Paired ROI(a)-ROI(b) where each strategy bets its own taken legs; cluster bootstrap on games."""
    mA = take_masks(d, pcol_a)[rule]
    mB = take_masks(d, pcol_b)[rule]
    pa_pre, ca_pre, pa_post, ca_post = per_row_roi(d, "ask", haircut)
    pb_pre, cb_pre, pb_post, cb_post = per_row_roi(d, "ask", haircut)
    mA = np.asarray(mA, bool); mB = np.asarray(mB, bool)
    nA, nB = int(mA.sum()), int(mB.sum())
    res = {"rule": rule, "haircut": haircut, "n_taken_cal": nA, "n_taken_acc": nB}
    if nA < MIN_TAKEN or nB < MIN_TAKEN:
        res["insufficient"] = True
        return res
    roiA_pre = pa_pre[mA].sum() / ca_pre[mA].sum()
    roiA_post = pa_post[mA].sum() / ca_post[mA].sum()
    roiB_pre = pb_pre[mB].sum() / cb_pre[mB].sum()
    roiB_post = pb_post[mB].sum() / cb_post[mB].sum()
    point_pre = float(roiA_pre - roiB_pre)
    point_post = float(roiA_post - roiB_post)
    cl = (d["sport"].astype(str) + "|" + d["gid"].astype(str)).values if "sport" in d.columns else d["gid"].astype(str).values
    codes, uniq = pd.factorize(pd.Series(cl))
    Cn = len(uniq)
    def csum(vals, mask, weights):
        arr = np.where(mask, vals, 0.0)
        return np.bincount(codes, weights=arr, minlength=Cn)
    # post
    A_n_p = csum(pa_post, mA, None); A_d_p = csum(ca_post, mA, None)
    B_n_p = csum(pb_post, mB, None); B_d_p = csum(cb_post, mB, None)
    # pre
    A_n_r = csum(pa_pre, mA, None); A_d_r = csum(ca_pre, mA, None)
    B_n_r = csum(pb_pre, mB, None); B_d_r = csum(cb_pre, mB, None)
    rng = np.random.default_rng(seed)
    dpost = np.empty(b); dpre = np.empty(b)
    for i in range(b):
        ii = rng.integers(0, Cn, Cn)
        denA = A_d_p[ii].sum(); denB = B_d_p[ii].sum()
        if denA > 0 and denB > 0:
            dpost[i] = A_n_p[ii].sum() / denA - B_n_p[ii].sum() / denB
        else:
            dpost[i] = np.nan
        denAr = A_d_r[ii].sum(); denBr = B_d_r[ii].sum()
        if denAr > 0 and denBr > 0:
            dpre[i] = A_n_r[ii].sum() / denAr - B_n_r[ii].sum() / denBr
        else:
            dpre[i] = np.nan
    def summ(v, pt):
        v = v[np.isfinite(v)]
        if len(v) == 0:
            return {"point": pt, "ci95": [None, None], "p_two_sided": None}
        lo, hi = np.percentile(v, [2.5, 97.5])
        p_le = float(np.mean(v <= 0))
        p_ge = float(np.mean(v >= 0))
        p2 = min(1.0, 2.0 * min(p_le, p_ge))
        return {"point": pt, "ci95": [float(lo), float(hi)], "p_two_sided": float(p2),
                "boot_sd": float(v.std()), "n_finite": int(len(v))}
    res.update({
        "roi_cal_pre": float(roiA_pre), "roi_acc_pre": float(roiB_pre),
        "roi_cal_post": float(roiA_post), "roi_acc_post": float(roiB_post),
        "diff_pre": summ(dpre, point_pre), "diff_post": summ(dpost, point_post),
        "n_clusters": int(Cn), "B": int(b),
    })
    return res


def bh_holm(pvals):
    items = [(k, v) for k, v in pvals.items() if v is not None]
    m = len(items)
    bh = {k: 1.0 for k, _ in items}
    holm = {k: 1.0 for k, _ in items}
    if m == 0:
        return {"bh": bh, "holm": holm, "m": 0}
    order = sorted(items, key=lambda kv: kv[1])
    prev = 1.0
    for rank in range(m, 0, -1):
        k, v = order[rank - 1]
        val = min(prev, v * m / rank)
        bh[k] = min(1.0, val); prev = val
    mx = 0.0
    for rank, (k, v) in enumerate(order):
        val = min(1.0, v * (m - rank))
        mx = max(mx, val)
        holm[k] = min(1.0, mx)
    return {"bh": bh, "holm": holm, "m": m}


def main():
    t0 = time.time()
    hist = pd.read_parquet(IN / "panel_hist.parquet")
    fwd = pd.read_parquet(IN / "panel_fwd.parquet")
    hist = hist[~hist["date"].astype(str).isin(BAD_DATES)].copy()
    fwd = fwd[~fwd["date"].astype(str).isin(BAD_DATES)].copy()
    fwd = fwd[fwd["sport"].isin(["NBA", "NCAAB"])].copy()
    for d in (hist, fwd):
        d["gid"] = d["gid"].astype(str)
        d["date"] = d["date"].astype(str)
        d["market"] = d["market"].astype(str)
        d["side"] = d["side"].astype(str)
    hist["season"] = hist["season"].astype(str)
    fwd["season"] = "2026-27"
    panel = pd.concat([hist, fwd], ignore_index=True)

    results = {
        "study": "DISC-013",
        "harness_version": fe.HARNESS_VERSION,
        "seed": SEED,
        "bootstrap_B": B,
        "min_taken": MIN_TAKEN,
        "primary_take_rule": "post_fee_edge (p_model > ask + 1-contract taker fee)",
        "coverage": {},
        "selections": {},
        "evals": {},
        "paired_diffs": {},
        "multiple_testing": {},
        "candidates": CANDIDATES,
    }
    for sport in ["NBA", "NCAAB"]:
        ds = panel[panel["sport"] == sport].copy()
        order = ["2023-24", "2024-25", "2025-26", "2026-27"]
        seasons = [s for s in order if s in set(ds["season"].unique())]
        results["coverage"][sport] = {}
        for s in seasons:
            g = ds[ds["season"] == s]
            results["coverage"][sport][s] = {
                "n": int(len(g)), "games": int(g["gid"].nunique()), "dates": int(g["date"].nunique()),
                "source": "kalshi_ask(real)" if s == "2026-27" else str(g["price_source"].iloc[0]),
                "mean_ask": float(g["ask"].mean()), "mean_fair": float(g["fair"].mean()),
                "hit": float(g["hit"].mean()),
                "f_p_model_nonnull": float(g["f_p_model"].notna().mean()),
                "date_min": str(g["date"].min()), "date_max": str(g["date"].max()),
            }
        results["selections"][sport] = {}
        results["evals"][sport] = {}
        results["paired_diffs"][sport] = {}
        oos_cache = {}
        cv_cache = {}

        def get_within_cv(season_df):
            T = season_df["season"].iloc[0]
            key = (T, "cv")
            if key in cv_cache:
                return cv_cache[key]
            groups = season_df["gid"].astype(str).values
            n_splits = int(min(5, max(2, season_df["gid"].astype(str).nunique())))
            gkf = GroupKFold(n_splits=n_splits)
            preds = {c: np.full(len(season_df), np.nan) for c in CANDIDATES}
            for itr, iva in gkf.split(season_df, groups=groups):
                fitter = CandidateFitter().fit(season_df.iloc[itr])
                d_pred, _ = fitter.predict(season_df.iloc[iva])
                for c in CANDIDATES:
                    preds[c][iva] = d_pred[c]
            res_df = predict_all_with_prod(season_df, {})
            for c in CANDIDATES:
                res_df["p_" + c] = preds[c]
            cv_cache[key] = res_df
            return res_df

        for S in seasons:
            prior = [x for x in seasons if x < S and x != "2026-27"]
            if not prior:
                continue
            test_df = ds[ds["season"] == S].copy()
            trailing_parts = []
            for T in prior:
                Tdf = ds[ds["season"] == T].copy()
                earlier = [x for x in seasons if x < T and x != "2026-27"]
                if earlier:
                    k_early = (T, "oos")
                    if k_early not in oos_cache:
                        tr = ds[ds["season"].isin(earlier)].copy()
                        fitter = CandidateFitter().fit(tr)
                        pd_T, _ = fitter.predict(Tdf)
                        oos_cache[k_early] = predict_all_with_prod(Tdf, pd_T)
                    trailing_parts.append(oos_cache[k_early])
                else:
                    trailing_parts.append(get_within_cv(Tdf))
            trailing = pd.concat(trailing_parts, ignore_index=True)
            train_df = ds[ds["season"].isin(prior)].copy()
            fitter = CandidateFitter().fit(train_df)
            pd_S, _ = fitter.predict(test_df)
            test_scored = predict_all_with_prod(test_df, pd_S)
            tmetrics = {}
            for c in CANDIDATES + ["prod_model"]:
                m = trailing_metrics(trailing, "p_" + c)
                if m is not None:
                    tmetrics[c] = m
            elig = [c for c in CANDIDATES + ["prod_model"] if c in tmetrics]
            acc_sel = min(elig, key=lambda c: (tmetrics[c]["brier"], c))
            cal_sel = min(elig, key=lambda c: (tmetrics[c]["ece"], c))
            ll_sel = min(elig, key=lambda c: (tmetrics[c]["log_loss"], c))
            results["selections"][sport][S] = {
                "prior_seasons": prior, "trailing_n": int(len(trailing)),
                "trailing_metrics": tmetrics,
                "accuracy_first_brier": acc_sel,
                "calibration_first_ece": cal_sel,
                "logloss_first": ll_sel,
            }
            ev = {}
            for label, sel in [("accuracy_first", acc_sel), ("calibration_first", cal_sel),
                               ("logloss_first", ll_sel)]:
                pcol = "p_" + sel
                ev[label] = {"selected": sel}
                for rule in RULES:
                    ev[label][rule] = eval_strategy(test_scored, pcol, rule)
            if test_scored["p_prod_model"].notna().sum() >= MIN_TAKEN:
                ev["production_baseline"] = {"selected": "prod_model"}
                for rule in RULES:
                    ev["production_baseline"][rule] = eval_strategy(test_scored, "p_prod_model", rule)
            cand_test = {}
            for c in CANDIDATES + ["prod_model"]:
                m = trailing_metrics(test_scored, "p_" + c)
                if m is not None:
                    cand_test[c] = m
            results["evals"][sport][S] = {"rules": ev, "candidate_test_diagnostics": cand_test}

            pA = "p_" + cal_sel; pB = "p_" + acc_sel; pLL = "p_" + ll_sel
            diffs = {
                "cal_sel": cal_sel, "acc_sel": acc_sel, "logloss_sel": ll_sel,
                "primary_post_fee": paired_strategy_boot(test_scored, pA, pB, "post_fee_edge", 0.0),
                "primary_post_fee_plus_1c": paired_strategy_boot(test_scored, pA, pB, "post_fee_edge", 0.01),
                "pre_fee_edge": paired_strategy_boot(test_scored, pA, pB, "pre_fee_edge", 0.0),
                "post_fee_edge_plus_2c": paired_strategy_boot(test_scored, pA, pB, "post_fee_edge_plus_2c", 0.0),
                "logloss_vs_brier_post_fee": paired_strategy_boot(test_scored, pLL, pB, "post_fee_edge", 0.0),
            }
            results["paired_diffs"][sport][S] = diffs
            log(f"done {sport} {S} cal={cal_sel} acc={acc_sel} ll={ll_sel} "
                f"ncal={diffs['primary_post_fee'].get('n_taken_cal')} "
                f"nacc={diffs['primary_post_fee'].get('n_taken_acc')} "
                f"diff_post={diffs['primary_post_fee'].get('diff_post', {}).get('point')} "
                f"t={time.time()-t0:.0f}s")

    pooled = {}
    try:
        pooled = pooled_real_ask_analysis(panel, results)
    except Exception as e:
        pooled = {"error": f"{type(e).__name__}: {e}"}
    results["pooled"] = pooled

    mt = {}
    prim = {}
    for sport in ["NBA", "NCAAB"]:
        dd = results["paired_diffs"].get(sport, {}).get("2026-27", {}).get("primary_post_fee", {})
        if dd.get("diff_post", {}).get("p_two_sided") is not None:
            prim[f"{sport}_2026-27_realask"] = dd["diff_post"]["p_two_sided"]
    if pooled.get("primary_post_fee", {}).get("diff_post", {}).get("p_two_sided") is not None:
        prim["POOLED_2026-27_realask"] = pooled["primary_post_fee"]["diff_post"]["p_two_sided"]
    mt["primary_realask_family"] = {"pvals": prim, **bh_holm(prim)}
    exp = {}
    for sport in ["NBA", "NCAAB"]:
        for S, row in results["paired_diffs"].get(sport, {}).items():
            for key in ["primary_post_fee", "pre_fee_edge", "post_fee_edge_plus_2c",
                        "logloss_vs_brier_post_fee"]:
                pv = row.get(key, {}).get("diff_post", {}).get("p_two_sided")
                if pv is not None:
                    exp[f"{sport}_{S}_{key}"] = pv
                pv1 = row.get(key, {}).get("diff_post", {}).get("p_two_sided") if key != "primary_post_fee" else None
    for key in ["primary_post_fee", "pre_fee_edge", "post_fee_edge_plus_2c", "logloss_vs_brier_post_fee"]:
        pv = pooled.get(key, {}).get("diff_post", {}).get("p_two_sided")
        if pv is not None:
            exp[f"POOLED_2026-27_{key}"] = pv
    mt["expanded_family"] = {"pvals": exp, **bh_holm(exp)}
    results["multiple_testing"] = mt
    results["runtime_s"] = time.time() - t0
    with open(OUT / "disc013_results.json", "w") as fh:
        json.dump(results, fh, indent=2, default=str)
    log(f"DONE runtime {time.time()-t0:.0f}s")


def log(msg):
    print(f"[disc013 {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def pooled_real_ask_analysis(panel, results):
    real = panel[(panel["season"] == "2026-27") & panel["sport"].isin(["NBA", "NCAAB"])].copy()
    parts = []
    sel_map = {}
    for sport in ["NBA", "NCAAB"]:
        sel = results["selections"].get(sport, {}).get("2026-27")
        if not sel:
            continue
        prior = sel["prior_seasons"]
        ds = panel[panel["sport"] == sport]
        train_df = ds[ds["season"].isin(prior)].copy()
        test_df = real[real["sport"] == sport].copy()
        fitter = CandidateFitter().fit(train_df)
        pd_S, _ = fitter.predict(test_df)
        tsc = predict_all_with_prod(test_df, pd_S)
        parts.append(tsc)
        sel_map[sport] = sel
    if not parts:
        return {}
    pool = pd.concat(parts, ignore_index=True)
    keymap = {"calibration_first": "calibration_first_ece",
              "accuracy_first": "accuracy_first_brier",
              "logloss_first": "logloss_first"}
    for label, key in keymap.items():
        vals = np.empty(len(pool))
        for sport in ["NBA", "NCAAB"]:
            m = pool["sport"].eq(sport).values
            cand_name = sel_map[sport][key]
            vals[m] = pool.loc[m, "p_" + cand_name].values
        pool["p_" + label] = vals
    out = {"evals": {}, "n": int(len(pool)),
           "games": int(pool.groupby(["sport", "gid"]).ngroups),
           "dates": {s: int(g["date"].nunique()) for s, g in pool.groupby("sport")},
           "selections": {s: {"cal": sel_map[s]["calibration_first_ece"],
                              "acc": sel_map[s]["accuracy_first_brier"],
                              "ll": sel_map[s]["logloss_first"]} for s in sel_map}}
    for label in ["calibration_first", "accuracy_first", "logloss_first"]:
        entry = {}
        for rule in RULES:
            entry[rule] = eval_strategy(pool, "p_" + label, rule)
        out["evals"][label] = entry
    if pool["p_prod_model"].notna().sum() >= MIN_TAKEN:
        entry = {}
        for rule in RULES:
            entry[rule] = eval_strategy(pool, "p_prod_model", rule)
        out["evals"]["production_baseline"] = entry
    out["primary_post_fee"] = paired_strategy_boot(pool, "p_calibration_first", "p_accuracy_first", "post_fee_edge", 0.0)
    out["primary_post_fee_plus_1c"] = paired_strategy_boot(pool, "p_calibration_first", "p_accuracy_first", "post_fee_edge", 0.01)
    out["pre_fee_edge"] = paired_strategy_boot(pool, "p_calibration_first", "p_accuracy_first", "pre_fee_edge", 0.0)
    out["post_fee_edge_plus_2c"] = paired_strategy_boot(pool, "p_calibration_first", "p_accuracy_first", "post_fee_edge_plus_2c", 0.0)
    out["logloss_vs_brier_post_fee"] = paired_strategy_boot(pool, "p_logloss_first", "p_accuracy_first", "post_fee_edge", 0.0)
    return out


if __name__ == "__main__":
    main()
