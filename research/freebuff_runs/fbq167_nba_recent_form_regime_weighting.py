#!/usr/bin/env python3
"""FBQ-167: NBA recent-form weighting (L3/L5/L10, EWMA) vs season priors.

Research only. Reads derived parquet and the read-only player/team pickles under
data/nba_factors/ (never a SQLite database, never a recorder, never a live model).
Writes only under research/freebuff_runs/ (scratch files in fbq167_work/, deleted
after evaluation).

PREREGISTRATION (fixed before any test-season score is computed; the sha256 of this
file is written into the output JSON):
  Folds (strict season walk-forward, zero gid overlap):
    F1: train 2023-24            -> test 2024-25
    F2: train 2023-24, 2024-25   -> test 2025-26
    F3: 2026-27 YTD: NOT RUNNABLE for recent-form features (local box-score history
        ends 2026-10-20 opening night; see report). Recorded as unavailable, not scored.
  Rows dated 2026-11-28 / 2026-11-29 are excluded from fitting and scoring (none present).
  Unit: one main-line prop (player, stat, game). Model predicts P(over).
  Scored rows: two side rows per prop: YES (outcome=over, p_market=best_po,
    p_model=P(over)) and NO (outcome=1-over, p_market=best_pu, p_model=1-P(over)).
    best_po/best_pu are sportsbook asks (proxies, not executable Kalshi prices).
  Offset logistic model, fit on train props only:
    logit P(over) = logit(nv_over) + stat_intercept[stat] + sum_j beta_j * F_j
  Prior-only inputs (shift(1) before every roll/expanding/ewm, per player):
    L3, L5, L10 = rolling mean of prior games' stat, EWMA(alpha=0.3) of prior games,
    S = season prior (expanding mean of prior games in the same season; falls back to
        all prior games when fewer than 5 same-season priors).
    Feature for stat s:  d_X = (X - line) / scale_s, scale_s fixed from 2023-24 game values.
  Variants:
    V0_baseline_market_offset : F empty (frozen baseline).
    V1_fixed_L3               : F=[d_L3]
    V2_fixed_L5               : F=[d_L5]
    V3_fixed_L10              : F=[d_L10]
    V4_fixed_EWMA             : F=[d_EWMA]
    V5_learned_blend (HEADLINE): B_w = w*EWMA + (1-w)*S, w chosen on TRAIN from
                                 grid {0, .25, .5, .75, 1} by train log-loss; F=[d_Bw]
    V6_learned_blend_role_flags: F=[d_Bw, d_Bw*up, d_Bw*down, d_Bw*stab] with the same w
                                 as V5 (rule-selected on train); up = min_L3 - min_S >= +5,
                                 down = min_L3 - min_S <= -5, stab = clip(min_L5/min_S - 1, +-0.5)
  Eligibility (identical rows for all variants): >= 5 prior player games in pickle history.
  Starter/bench (report only): prior 5-game starter rate >= 0.5 is "starter".
  Inference: paired (challenger - baseline) differences on identical side rows; Brier and
    log-loss; game-clustered and date-clustered bootstrap B=2000 (seed fixed); one-sided
    p = P(boot diff >= 0). BH over all 72 tests (6 challengers x 3 scopes F1,F2,pooled x
    2 metrics x 2 cluster types) and Holm on the same family.
  DEPLOYABLE gate: challenger point dBrier<0 and dLL<0 in F1, F2 AND pooled, both cluster
    CI upper bounds <0 for both metrics, BH q<=0.05, AND F3 scored (not possible here).
  EDGE gate: needs executable (real Kalshi ask) prices + frozen-evaluator ROI CI lower
    bound >0 + n>=50 + BH q<=0.05 + blind_recompute PROMOTE_OK. Sportsbook proxies never earn EDGE.
"""
import hashlib
import json
import os
import pickle
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

warnings.filterwarnings("ignore")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STUDY = "FBQ-167"
STEM = "fbq167_nba_recent_form_regime_weighting"
WORK = HERE / "fbq167_work"
SEED = 20261221
B_BOOT = 2000
BAD_DATES = {"2026-11-28", "2026-11-29"}
STATS = ["pts", "reb", "ast", "tpm"]
SEASON_LABEL = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
FOLDS = {
    "F1": (["2023-24"], "2024-25"),
    "F2": (["2023-24", "2024-25"], "2025-26"),
}
VARIANTS = [
    "V0_baseline_market_offset", "V1_fixed_L3", "V2_fixed_L5", "V3_fixed_L10",
    "V4_fixed_EWMA", "V5_learned_blend", "V6_learned_blend_role_flags",
]
CHALLENGERS = VARIANTS[1:]
HEADLINE = "V5_learned_blend"
W_GRID = [0.0, 0.25, 0.5, 0.75, 1.0]
EWMA_ALPHA = 0.3
MIN_PRIOR = 5
ROLE_JUMP = 5.0
STAB_CLIP = 0.5
START = time.time()
LOG_LINES = []


def log(msg):
    line = f"[{time.time() - START:7.1f}s] {msg}"
    print(line, flush=True)
    LOG_LINES.append(line)


# ----------------------------------------------------------------- features
def build_player_history():
    pf = pickle.load(open(ROOT / "data" / "nba_factors" / "player_features.pkl", "rb"))
    pf = pf[pf["season"].isin([2023, 2024, 2025])].copy()
    pf["date"] = pf["date"].astype(str).str.slice(0, 10)
    pf = pf[pf["date"] <= "2026-04-30"].copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["season_lbl"] = pf["season"].map(SEASON_LABEL)
    for c in ["min", "starter", "pts", "reb", "ast", "tpm"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce")
    pf = pf.sort_values(["pid", "date", "gid"], kind="mergesort").reset_index(drop=True)
    if pf.duplicated(["gid", "pid"]).any():
        raise ValueError("duplicate gid/pid in player history")

    g_all = pf.groupby("pid")
    g_season = pf.groupby(["pid", "season_lbl"])
    out = pd.DataFrame({"gid": pf["gid"].values, "pid": pf["pid"].values})
    out["npr_all"] = g_all.cumcount().values
    out["npr_season"] = g_season.cumcount().values

    def roll_prior(col, w):
        v = g_all[col].shift(1)
        r = v.groupby(pf["pid"]).rolling(w, min_periods=1).mean()
        return r.reset_index(level=0, drop=True).sort_index().values

    def ewm_prior(col):
        v = g_all[col].shift(1)
        return v.groupby(pf["pid"]).transform(
            lambda x: x.ewm(alpha=EWMA_ALPHA, adjust=False, min_periods=1).mean()).values

    def season_prior(col):
        cur = g_season[col].shift(1).groupby([pf["pid"], pf["season_lbl"]]).transform(
            lambda x: x.expanding().mean()).values
        allp = g_all[col].shift(1).groupby(pf["pid"]).transform(
            lambda x: x.expanding().mean()).values
        ncur = out["npr_season"].values
        return np.where(ncur >= MIN_PRIOR, cur, allp)

    for st in STATS + ["min"]:
        out[f"{st}_L3"] = roll_prior(st, 3)
        out[f"{st}_L5"] = roll_prior(st, 5)
        out[f"{st}_L10"] = roll_prior(st, 10)
        out[f"{st}_EWMA"] = ewm_prior(st)
        out[f"{st}_S"] = season_prior(st)
    out["starter_L5"] = roll_prior("starter", 5)
    return out


def scales_from_2023_24(pf_raw_seasons=(2023,)):
    pf = pickle.load(open(ROOT / "data" / "nba_factors" / "player_features.pkl", "rb"))
    pf = pf[pf["season"].isin(list(pf_raw_seasons))]
    sc = {}
    for st in STATS:
        sc[st] = float(pd.to_numeric(pf[st], errors="coerce").std())
    return sc


def load_props():
    raw = pd.read_parquet(HERE / "fs_nba_base.parquet")
    n_raw = len(raw)
    raw["date"] = raw["date_et"].astype(str).str.slice(0, 10)
    raw["gid"] = raw["gid"].astype(str)
    raw["pid"] = raw["pid"].astype(str)
    raw["season"] = raw["season"].astype(str)
    d = raw[raw["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    n_bad = int(d["date"].isin(BAD_DATES).sum())
    d = d[~d["date"].isin(BAD_DATES)]
    d = d[d["over"].isin([0, 1]) & d["nv_over"].between(0.001, 0.999) &
          d["best_po"].between(0.001, 0.999) & d["best_pu"].between(0.001, 0.999)].copy()
    d = d[d["stat"].isin(STATS)].copy()
    dup = int(d.duplicated(["gid", "pid", "stat"]).sum())
    d = d.drop_duplicates(["gid", "pid", "stat"], keep="first").reset_index(drop=True)
    audit = {"raw_rows": int(n_raw), "excluded_bad_dates_rows": n_bad,
             "props_after_filters": int(len(d)), "duplicate_gid_pid_stat_dropped": dup,
             "props_by_season": {k: int(v) for k, v in d["season"].value_counts().sort_index().items()}}
    return d, audit


def attach_features(d, H):
    m = d.merge(H, on=["gid", "pid"], how="left", validate="many_to_one")
    audit = {"props_matched_to_history": int(m["npr_all"].notna().sum()),
             "props_unmatched": int(m["npr_all"].isna().sum())}
    st_idx = m["stat"].map({s: i for i, s in enumerate(STATS)}).values
    def pick(prefix):
        cols = np.stack([m[f"{s}_{prefix}"].to_numpy(float) for s in STATS], axis=1)
        return cols[np.arange(len(m)), st_idx]
    for pre in ["L3", "L5", "L10", "EWMA", "S"]:
        m[f"X_{pre}"] = pick(pre)
    m["X_min_L3"] = m["min_L3"].to_numpy(float)
    m["X_min_L5"] = m["min_L5"].to_numpy(float)
    m["X_min_S"] = m["min_S"].to_numpy(float)
    m["starter_rate5"] = m["starter_L5"].to_numpy(float)
    m["line"] = pd.to_numeric(m["line"], errors="coerce")
    m["fair"] = m["nv_over"].astype(float)
    m["eligible"] = (m["npr_all"] >= MIN_PRIOR) & m["X_L3"].notna() & m["X_L5"].notna() & \
        m["X_L10"].notna() & m["X_EWMA"].notna() & m["X_S"].notna() & m["X_min_L5"].notna() & \
        m["X_min_S"].notna() & m["X_min_L3"].notna() & m["starter_rate5"].notna() & m["line"].notna()
    audit["props_eligible"] = int(m["eligible"].sum())
    audit["props_ineligible_dropped"] = int((~m["eligible"]).sum())
    return m[m["eligible"]].reset_index(drop=True), audit


# ----------------------------------------------------------------- models
def design_stat(stat_arr):
    D = np.zeros((len(stat_arr), len(STATS)))
    for i, s in enumerate(STATS):
        D[:, i] = (stat_arr == s).astype(float)
    return D


def offset_nll(theta, X, off, y, lam=1e-6):
    z = off + X @ theta
    nll = np.sum(np.logaddexp(0.0, z) - y * z) + lam * np.sum(theta[len(STATS):] ** 2)
    grad = X.T @ (expit(z) - y)
    grad[len(STATS):] += 2 * lam * theta[len(STATS):]
    return nll, grad


def fit_offset(X, off, y):
    th0 = np.zeros(X.shape[1])
    res = minimize(offset_nll, th0, args=(X, off, y), jac=True, method="L-BFGS-B",
                   options={"maxiter": 500})
    return res.x


def train_logloss(theta, X, off, y):
    p = np.clip(expit(off + X @ theta), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def feature_matrix(var, df, w=None, stat_dummies=None):
    L = df["line"].to_numpy(float)
    sc = df["scale"].to_numpy(float)
    if var == "V0_baseline_market_offset":
        F = np.zeros((len(df), 0))
    elif var in ("V1_fixed_L3", "V2_fixed_L5", "V3_fixed_L10", "V4_fixed_EWMA"):
        key = {"V1_fixed_L3": "X_L3", "V2_fixed_L5": "X_L5",
               "V3_fixed_L10": "X_L10", "V4_fixed_EWMA": "X_EWMA"}[var]
        F = ((df[key].to_numpy(float) - L) / sc)[:, None]
    else:
        B = w * df["X_EWMA"].to_numpy(float) + (1 - w) * df["X_S"].to_numpy(float)
        dB = (B - L) / sc
        if var == "V5_learned_blend":
            F = dB[:, None]
        elif var == "V6_learned_blend_role_flags":
            dmin = df["X_min_L3"].to_numpy(float) - df["X_min_S"].to_numpy(float)
            up = (dmin >= ROLE_JUMP).astype(float)
            down = (dmin <= -ROLE_JUMP).astype(float)
            stab = np.clip(df["X_min_L5"].to_numpy(float) / np.maximum(df["X_min_S"].to_numpy(float), 1.0) - 1.0,
                           -STAB_CLIP, STAB_CLIP)
            F = np.stack([dB, dB * up, dB * down, dB * stab], axis=1)
    return np.hstack([stat_dummies, F])


def fit_variant(var, tr, te):
    """Return theta, chosen w, and P(over) for the test rows. Fits on train rows only."""
    y_tr = tr["over"].to_numpy(float)
    off_tr = logit(np.clip(tr["fair"].to_numpy(float), 1e-4, 1 - 1e-4))
    off_te = logit(np.clip(te["fair"].to_numpy(float), 1e-4, 1 - 1e-4))
    D_tr = design_stat(tr["stat"].to_numpy())
    D_te = design_stat(te["stat"].to_numpy())
    w_star = None
    if var in ("V5_learned_blend", "V6_learned_blend_role_flags"):
        best = None
        for w in W_GRID:
            X_tr = feature_matrix("V5_learned_blend", tr, w=w, stat_dummies=D_tr)
            th = fit_offset(X_tr, off_tr, y_tr)
            ll = train_logloss(th, X_tr, off_tr, y_tr)
            if best is None or ll < best[0]:
                best = (ll, w)
        w_star = best[1]
    w_use = w_star
    X_tr = feature_matrix(var, tr, w=w_use, stat_dummies=D_tr)
    X_te = feature_matrix(var, te, w=w_use, stat_dummies=D_te)
    th = fit_offset(X_tr, off_tr, y_tr)
    p_te = expit(off_te + X_te @ th)
    names = [f"a_{s}" for s in STATS] + [f"beta{j}" for j in range(X_tr.shape[1] - len(STATS))]
    return th, w_star, p_te, dict(zip(names, [float(v) for v in th]))


# ----------------------------------------------------------------- scoring
def side_rows(te, p_over, variant):
    y = te["over"].to_numpy(int)
    yes = pd.DataFrame({"outcome": y, "date": te["date"].values, "gid": te["gid"].values,
                        "p_market": te["best_po"].to_numpy(float), "p_model": p_over,
                        "stat": te["stat"].values, "starter": te["starter_rate5"].to_numpy(float) >= 0.5,
                        "variant": variant, "side": "YES"})
    no = yes.copy()
    no["outcome"] = 1 - y
    no["p_market"] = te["best_pu"].to_numpy(float)
    no["p_model"] = 1.0 - p_over
    no["side"] = "NO"
    return pd.concat([yes, no], ignore_index=True)


def brier(p, y):
    return (p - y) ** 2


def logloss_row(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cluster_boot(diff, codes, B=B_BOOT, seed=SEED):
    """Ratio-of-means cluster bootstrap for paired mean diff. Returns point, lo, hi, p_one_sided(>=0)."""
    diff = np.asarray(diff, float)
    _, inv = np.unique(codes, return_inverse=True)
    G = inv.max() + 1
    sums = np.bincount(inv, weights=diff, minlength=G)
    cnts = np.bincount(inv, minlength=G).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    est = sums[idx].sum(1) / cnts[idx].sum(1)
    point = float(diff.sum() / len(diff))
    lo, hi = np.percentile(est, [2.5, 97.5])
    p_ge0 = float(np.mean(est >= 0.0))
    return point, float(lo), float(hi), p_ge0, int(G)


def bh_q(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order] * m / (np.arange(m) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.minimum(ranked, 1.0)
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    adj = np.maximum.accumulate((m - np.arange(m)) * p[order])
    out = np.empty(m)
    out[order] = np.minimum(adj, 1.0)
    return out


# ----------------------------------------------------------------- main
def main():
    WORK.mkdir(exist_ok=True)
    script_sha = hashlib.sha256(open(__file__, "rb").read()).hexdigest()
    log(f"script sha256={script_sha[:16]}")
    props, audit_props = load_props()
    log(f"props after filters: {len(props):,} {audit_props['props_by_season']}")
    H = build_player_history()
    log(f"player history rows {len(H):,}")
    sc = scales_from_2023_24()
    props["scale"] = props["stat"].map(sc).astype(float)
    feat, audit_feat = attach_features(props, H)
    log(f"eligible props {len(feat):,}; audit {audit_feat}")
    feat["season_lbl"] = feat["season"]

    results = {"study": STUDY, "script_sha256": script_sha, "seed": SEED, "bootstrap_B": B_BOOT,
               "scales_pts_reb_ast_tpm_2023_24": sc, "audit_props": audit_props, "audit_features": audit_feat,
               "folds": {}, "variants": VARIANTS, "headline": HEADLINE, "w_grid": W_GRID,
               "f3": "NOT RUNNABLE: no 2026-27 box-score history beyond 2026-10-20 opening night"}
    pooled_parts = {v: [] for v in VARIANTS}
    tests = []  # (variant, scope, metric, cluster, point, lo, hi, p)
    per_fold_side = {}
    for fold, (train_seasons, test_season) in FOLDS.items():
        tr = feat[feat["season"].isin(train_seasons)].copy()
        te = feat[feat["season"] == test_season].copy()
        if set(tr["gid"]) & set(te["gid"]):
            raise ValueError("gid overlap train/test")
        if tr["date"].max() >= te["date"].min():
            raise ValueError("train date not strictly before test")
        log(f"{fold}: train {train_seasons} n={len(tr):,} props; test {test_season} n={len(te):,} props, "
            f"games={te.gid.nunique()}")
        fold_res = {"train_seasons": train_seasons, "test_season": test_season,
                    "n_train_props": int(len(tr)), "n_test_props": int(len(te)),
                    "n_test_games": int(te.gid.nunique()), "n_test_dates": int(te.date.nunique()),
                    "train_max_date": str(tr.date.max()), "test_min_date": str(te.date.min()),
                    "gid_overlap": 0, "variants": {}}
        base_side = None
        for var in VARIANTS:
            th, w_star, p_te, coefs = fit_variant(var, tr, te)
            side = side_rows(te, p_te, var)
            side["fold"] = fold
            per_fold_side[(fold, var)] = side
            pooled_parts[var].append(side)
            fold_res["variants"][var] = {"w_selected_on_train": w_star, "coefficients": coefs}
            log(f"  {fold} {var} w={w_star} coefs={ {k: round(v, 5) for k, v in coefs.items()} }")
        base_side = per_fold_side[(fold, VARIANTS[0])]
        for var in VARIANTS:
            s = per_fold_side[(fold, var)]
            fold_res["variants"][var]["brier"] = float(brier(s.p_model, s.outcome).mean())
            fold_res["variants"][var]["log_loss"] = float(logloss_row(s.p_model.to_numpy(), s.outcome.to_numpy()).mean())
            fold_res["variants"][var]["n_side_rows"] = int(len(s))
        for var in CHALLENGERS:
            s = per_fold_side[(fold, var)]
            dB = brier(s.p_model, s.outcome).to_numpy() - brier(base_side.p_model, base_side.outcome).to_numpy()
            dL = logloss_row(s.p_model.to_numpy(), s.outcome.to_numpy()) - \
                logloss_row(base_side.p_model.to_numpy(), base_side.outcome.to_numpy())
            fold_res["variants"][var]["_diffs"] = (dB, dL, s)
        results["folds"][fold] = fold_res

    # Pooled across F1+F2 (identical rows per variant; baseline frozen per fold)
    pooled_side = {v: pd.concat(pooled_parts[v], ignore_index=True) for v in VARIANTS}
    base_pool = pooled_side[VARIANTS[0]]
    pooled = {}
    for var in VARIANTS:
        s = pooled_side[var]
        pooled[var] = {"n_side_rows": int(len(s)),
                       "brier": float(brier(s.p_model, s.outcome).mean()),
                       "log_loss": float(logloss_row(s.p_model.to_numpy(), s.outcome.to_numpy()).mean())}
    results["pooled_F1_F2"] = pooled

    # Paired inference on identical rows; per scope
    scope_data = {}
    for fold in FOLDS:
        scope_data[fold] = {v: per_fold_side[(fold, v)] for v in VARIANTS}
    scope_data["pooled"] = pooled_side

    stat_out = {}
    for var in CHALLENGERS:
        stat_out[var] = {}
        for scope in ["F1", "F2", "pooled"]:
            s = scope_data[scope][var]
            b = scope_data[scope][VARIANTS[0]]
            assert (s.outcome.values == b.outcome.values).all() and (s.gid.values == b.gid.values).all()
            dB = brier(s.p_model, s.outcome).to_numpy() - brier(b.p_model, b.outcome).to_numpy()
            dL = logloss_row(s.p_model.to_numpy(), s.outcome.to_numpy()) - \
                logloss_row(b.p_model.to_numpy(), b.outcome.to_numpy())
            cell = {}
            for metric, dd in [("brier", dB), ("log_loss", dL)]:
                for ctype, codes in [("game", s.gid.values), ("date", s.date.values)]:
                    pt, lo, hi, p1, G = cluster_boot(dd, codes)
                    tests.append((var, scope, metric, ctype, pt, lo, hi, p1, G))
                    cell[f"{metric}_{ctype}"] = {"diff": pt, "ci95_lo": lo, "ci95_hi": hi,
                                                 "p_one_sided_not_better": p1, "n_clusters": G}
            cell["n_side_rows"] = int(len(s))
            cell["n_props"] = int(len(s) // 2)
            stat_out[var][scope] = cell

    pvals = [t[7] for t in tests]
    qv = bh_q(pvals)
    hv = holm(pvals)
    for t, q, h in zip(tests, qv, hv):
        stat_out[t[0]][t[1]][f"{t[2]}_{t[3]}"]["bh_q"] = float(q)
        stat_out[t[0]][t[1]][f"{t[2]}_{t[3]}"]["holm_p"] = float(h)
    results["paired_vs_baseline"] = stat_out
    results["multiplicity"] = {"n_tests": len(tests), "family": "6 challengers x (F1,F2,pooled) x (brier,log_loss) x (game,date)",
                               "bh_alpha": 0.05}

    # Gate per challenger
    gates = {}
    for var in CHALLENGERS:
        ok_all = True
        reasons = []
        for scope in ["F1", "F2", "pooled"]:
            c = stat_out[var][scope]
            for metric in ["brier", "log_loss"]:
                for ctype in ["game", "date"]:
                    cc = c[f"{metric}_{ctype}"]
                    if not (cc["diff"] < 0 and cc["ci95_hi"] < 0 and cc["bh_q"] <= 0.05):
                        ok_all = False
                        reasons.append(f"{scope} {metric} {ctype}: diff={cc['diff']:+.6f} hi={cc['ci95_hi']:+.6f} q={cc['bh_q']:.3f}")
        gates[var] = {"proper_score_gate_pass_F1_F2_pooled": ok_all,
                      "f3_scored": False,
                      "deployable_gate": False,
                      "deployable_blocker": "F3 (2026-27) not scorable for recent-form features; " + ("; ".join(reasons[:4]) if reasons else "all proper-score tests passed on F1/F2/pooled"),
                      "edge_gate": False,
                      "edge_blocker": "no executable (real Kalshi ask) prices joined to challenger predictions; sportsbook proxies can never earn EDGE"}
    results["gates"] = gates

    # Subgroups for headline (pooled): by stat and starter/bench
    sub = {}
    s = pooled_side[HEADLINE]
    b = pooled_side[VARIANTS[0]]
    dB = brier(s.p_model, s.outcome).to_numpy() - brier(b.p_model, b.outcome).to_numpy()
    dL = logloss_row(s.p_model.to_numpy(), s.outcome.to_numpy()) - logloss_row(b.p_model.to_numpy(), b.outcome.to_numpy())
    dfs = pd.DataFrame({"stat": s.stat.values, "starter": s.starter.values, "gid": s.gid.values,
                        "dB": dB, "dL": dL, "side": s.side.values})
    for key, g in list(dfs.groupby("stat")) + [(f"starter={k}", g) for k, g in dfs.groupby("starter")]:
        pt_b, lo_b, hi_b, p_b, G = cluster_boot(g.dB.values, g.gid.values, B=1000)
        pt_l, lo_l, hi_l, p_l, _ = cluster_boot(g.dL.values, g.gid.values, B=1000)
        sub[str(key)] = {"n_side_rows": int(len(g)), "dBrier": pt_b, "dBrier_game_ci95": [lo_b, hi_b],
                         "dLogLoss": pt_l, "dLogLoss_game_ci95": [lo_l, hi_l], "n_games": int(G)}
    results["headline_subgroups_pooled"] = sub

    # Strip non-serializable helper entries
    for fold in results["folds"].values():
        for v in fold["variants"].values():
            v.pop("_diffs", None)
    # Write side-row CSVs for frozen evaluator (scratch) and canonical headline CSV
    cols = ["outcome", "date", "gid", "p_market", "p_model"]
    for scope in ["F1", "F2", "pooled"]:
        for var in VARIANTS:
            df = scope_data[scope][var][cols]
            df.to_csv(WORK / f"{var}_{scope}.csv", index=False)
    canon = scope_data["pooled"][HEADLINE][cols].copy()
    canon.to_csv(HERE / f"{STEM}_preds.csv", index=False)
    results["canonical_preds_csv"] = {"path": f"{STEM}_preds.csv", "rows": int(len(canon)),
                                      "variant": HEADLINE, "scope": "pooled F1+F2"}
    results["runtime_sec"] = round(time.time() - START, 1)
    with open(HERE / f"{STEM}.json", "w") as f:
        json.dump(results, f, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    (HERE / f"{STEM}_run.log").write_text("\n".join(LOG_LINES) + "\n")
    log(f"wrote {STEM}.json; canonical rows {len(canon):,}")


if __name__ == "__main__":
    main()
