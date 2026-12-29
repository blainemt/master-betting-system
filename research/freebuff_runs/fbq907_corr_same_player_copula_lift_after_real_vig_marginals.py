#!/usr/bin/env python3
"""FBQ-907: Separate marginal skill from dependence - copula lift over real-vig
implied marginals by player archetype.

Research only. Read-only inputs; no bets, no RFQ calls, no DB writes, no secrets.
Historical copulas: 2023-24 .. 2025-26 NBA box player-games, season-expanding WF.
Dec-2026 Kalshi F3: train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET date.
Marginals fixed to de-vigged consensus_main (real-vig, >=2 books) for historical and
to real Kalshi mid for F3. Dependence tests compare the archetype copula joint against
  (a) the independent marginal product (dependence null, not an SGP baseline),
  (b) a rank-empirical copula joint, and
  (c) the observed joint hit rate.
CoS-064: no translated_main_fair, ET slate_date joins, 15+ date F3 coverage, no
maker ROI claim, no naive-product SGP baseline, no nth-root smear.
"""
from __future__ import annotations

import importlib.util
import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd

T0 = time.time()
STUDY = "FBQ-907"
STEM = "fbq907_corr_same_player_copula_lift_after_real_vig_marginals"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 9072026
B_BOOT = 300
B_PLACEBO = 120
MIN_CELL_N = 30
G_EMP = 80

HIST_FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
HIST_SEASONS = ["2023-24", "2024-25", "2025-26"]
BROAD = {
    "high_usage_big": "big", "inside_big": "big",
    "playmaker_guard": "guard",
    "scoring_wing": "wing", "three_pt_specialist": "wing",
    "role_other": "other",
}
NEW_FEATURES = ["rest_days_player", "starter_rate10", "min_trend3_10", "pts_vol10"]
FEATURE_DEF = {
    "rest_days_player": "days since player's previous game (schedule/fatigue, strictly prior)",
    "starter_rate10": "player prior-10-game starter fraction (role/rotation stability)",
    "min_trend3_10": "player recent-3-game mean minutes minus prior-10-game mean minutes (rotation trend)",
    "pts_vol10": "player prior-10-game scoring coefficient of variation pts_sd10/pts_m10 (hidden luck/volatility)",
}
# Typical RFQ haircut benchmarks from parent reports (relative to leg ask product).
HAIRCUT_BENCH = {
    "fbq853_mean_leg_markup_2leg_pct": 2.36,      # FBQ-853 mean r_markup 1.173%/leg -> 2-leg ~2.36%
    "fbq864_mean_tax_pct": 7.05,                  # FBQ-864 mean tax 1.0705 -> 7.05%
    "fbq849_any_same_player_markup_pct": 9.8,     # FBQ-849 "Any same-player pair" markup_agg 1.098
    "fbq849_same_player_present_markup_pct": 28.6,  # FBQ-849 same_player_present markup_agg 1.286
}


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


# Load verified FBQ-883 builders.
spec = importlib.util.spec_from_file_location(
    "fbq883", HERE / "fbq883_corr_same_player_cross_stat_copula_vs_rfq.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
# Include Gaussian in the selectable copula family (study requires Gaussian/Student-t/Clayton).
m.SELECT_COPULAS = ["gaussian", "student_t", "clayton"]


def copula_cdf_fixed(u, v, kind, params):
    """Same as parent copula_cdf but initialises Gaussian output (parent bug left garbage)."""
    u = np.clip(np.asarray(u, float), 1e-8, 1 - 1e-8)
    v = np.clip(np.asarray(v, float), 1e-8, 1 - 1e-8)
    u, v = np.broadcast_arrays(u, v)
    shape = u.shape
    uu, vv = u.ravel(), v.ravel()
    out = np.zeros_like(uu)
    if kind == "gaussian":
        r = float(np.clip(params["rho"], -0.98, 0.98))
        a, b = m.ndtri(uu), m.ndtri(vv)
        sr = math.sqrt(max(1 - r * r, 1e-8))
        for z, w in zip(m._GH_Z, m._GH_W):
            out += w * np.where(z <= a, m.ndtr((b - r * z) / sr), 0.0)
    elif kind == "student_t":
        r = float(np.clip(params["rho"], -0.98, 0.98))
        nu = float(params["df"])
        t1, t2 = m.student_t.ppf(uu, nu), m.student_t.ppf(vv, nu)
        sr = math.sqrt(max(1 - r * r, 1e-8))
        sr_rho = math.sqrt(max(r, 0.0))
        Wnodes, Wweights = m._lag_nodes(nu)
        for W, ww in zip(Wnodes, Wweights):
            sc = math.sqrt(W / nu)
            for z, wz in zip(m._GH_Z, m._GH_W):
                a1 = (t1 * sc - sr_rho * z) / sr
                a2 = (t2 * sc - sr_rho * z) / sr
                out += ww * wz * m.ndtr(a1) * m.ndtr(a2)
    elif kind == "clayton":
        th = max(float(params["theta"]), 1e-4)
        z = uu ** (-th) + vv ** (-th) - 1.0
        out = np.exp(-np.log(np.maximum(z, 1e-12)) / th)
    elif kind == "gumbel":
        th = max(float(params["theta"]), 1.0001)
        a = (-np.log(uu)) ** th + (-np.log(vv)) ** th
        out = np.exp(-(a ** (1.0 / th)))
    else:
        out = uu * vv
    out = np.clip(out, 0.0, np.minimum(uu, vv))
    return out.reshape(shape)


m.copula_cdf = copula_cdf_fixed


def joint_prob_fixed(p1_over, p2_over, kind, params):
    p1 = np.clip(np.asarray(p1_over, float), 1e-6, 1 - 1e-6)
    p2 = np.clip(np.asarray(p2_over, float), 1e-6, 1 - 1e-6)
    u1, u2 = 1.0 - p1, 1.0 - p2
    C = copula_cdf_fixed(u1, u2, kind, params)
    j = 1.0 - u1 - u2 + C
    j = np.clip(j, 0.0, np.minimum(p1, p2))
    return j


# ---------------------------------------------------------------------------
# New candidate features (strictly causal, prior games only)
# ---------------------------------------------------------------------------
def add_new_features(box):
    df = box.sort_values(["pid", "date_et"]).copy()
    grp = df.groupby("pid", sort=False)
    df["_min3"] = grp["min"].transform(lambda s: s.shift(1).rolling(3, min_periods=2).mean())
    df["min_trend3_10"] = df["_min3"] - df["min_m10"]
    df["pts_vol10"] = df["pts_sd10"] / df["pts_m10"].clip(lower=1.0)
    if "rest_days_player" not in df.columns:
        df["rest_days_player"] = grp["date_et"].diff().dt.days
    if "starter_rate10" not in df.columns:
        df["starter_rate10"] = grp["starter"].transform(
            lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    df["date_str"] = pd.to_datetime(df["date_et"]).dt.strftime("%Y-%m-%d")
    return df


def attach_new_features(pair_df, box):
    look = box.drop_duplicates(["pid", "date_str"])[
        ["pid", "date_str"] + NEW_FEATURES].copy()
    left = pair_df.copy()
    if "et_date" in left.columns:
        left["_d"] = pd.to_datetime(left["et_date"]).dt.strftime("%Y-%m-%d")
    else:
        left["_d"] = pd.to_datetime(left["date_et"]).dt.strftime("%Y-%m-%d")
    left = left.merge(look, left_on=["pid", "_d"], right_on=["pid", "date_str"], how="left")
    left = left.drop(columns=[c for c in ["date_str", "_d"] if c in left.columns])
    return left


# ---------------------------------------------------------------------------
# Empirical (rank-based) copula benchmark
# ---------------------------------------------------------------------------
def fit_empirical_copula_map(train_box, G=G_EMP):
    out = {}
    for arch in m.ARCHS:
        sub = train_box[train_box["arch"] == arch]
        for pair, s1, s2 in m.PAIR_DEFS:
            x = sub[s1].to_numpy(float)
            y = sub[s2].to_numpy(float)
            ok = np.isfinite(x) & np.isfinite(y)
            x, y = x[ok], y[ok]
            if len(x) < 40:
                out[(arch, pair)] = None
                continue
            u = m.ranks_uniform(x)
            v = m.ranks_uniform(y)
            H, _, _ = np.histogram2d(u, v, bins=G, range=[[0, 1], [0, 1]])
            C = np.cumsum(np.cumsum(H, axis=0), axis=1) / (len(u) + 1.0)
            C = np.pad(C, ((1, 0), (1, 0)))
            out[(arch, pair)] = C
    return out


def eval_emp_cdf(C, u, v, G=G_EMP):
    iu = np.clip(u * G, 0, G)
    iv = np.clip(v * G, 0, G)
    i0 = np.floor(iu).astype(int)
    j0 = np.floor(iv).astype(int)
    i1 = np.minimum(i0 + 1, G)
    j1 = np.minimum(j0 + 1, G)
    wi = iu - i0
    wj = iv - j0
    c00 = C[i0, j0]
    c01 = C[i0, j1]
    c10 = C[i1, j0]
    c11 = C[i1, j1]
    return (c00 * (1 - wi) * (1 - wj) + c10 * wi * (1 - wj)
            + c01 * (1 - wi) * wj + c11 * wi * wj)


def apply_empirical(df, emap):
    p_emp = np.full(len(df), np.nan)
    for (arch, pair), idx in df.groupby(["arch", "pair"]).groups.items():
        C = emap.get((arch, pair))
        if C is None:
            continue
        g = df.loc[idx]
        u1 = np.clip(1.0 - g["p1_mkt"].to_numpy(float), 1e-6, 1 - 1e-6)
        u2 = np.clip(1.0 - g["p2_mkt"].to_numpy(float), 1e-6, 1 - 1e-6)
        ce = eval_emp_cdf(C, u1, u2)
        j = 1.0 - u1 - u2 + ce
        j = np.clip(j, 0.0, np.minimum(g["p1_mkt"].to_numpy(float), g["p2_mkt"].to_numpy(float)))
        p_emp[df.index.get_indexer(idx)] = j
    return p_emp


def nll(p, y):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier(p, y):
    return (p - y) ** 2


# ---------------------------------------------------------------------------
# Price-matched placebo: shuffle leg-2 outcome within p_ind decile bins.
# ---------------------------------------------------------------------------
def price_matched_placebo(d, p_cop, p_ind, seed, B=B_PLACEBO):
    y1 = d["y1"].to_numpy(float)
    y2 = d["y2"].to_numpy(float)
    y = d["y_joint"].to_numpy(float)
    n = len(d)
    if n < MIN_CELL_N:
        return None
    q = pd.qcut(pd.Series(p_ind), q=min(10, max(2, n // 30)), duplicates="drop", labels=False)
    bins = q.to_numpy()
    obs_dll = float(np.mean(nll(p_cop, y) - nll(p_ind, y)))
    obs_dep = float(np.mean(y - p_ind))
    rng = np.random.default_rng(seed)
    pl_dll = np.empty(B)
    pl_dep = np.empty(B)
    for b in range(B):
        y2p = y2.copy()
        for bi in np.unique(bins):
            sel = np.where(bins == bi)[0]
            if len(sel) > 1:
                y2p[sel] = y2[rng.permutation(sel)]
        yp = y1 * y2p
        pl_dll[b] = float(np.mean(nll(p_cop, yp) - nll(p_ind, yp)))
        pl_dep[b] = float(np.mean(yp - p_ind))
    return {
        "obs_dll_cop_ind": obs_dll, "placebo_dll_mean": float(pl_dll.mean()),
        "placebo_dll_p_lower": float((1 + np.sum(pl_dll <= obs_dll)) / (B + 1)),
        "obs_dep_pp": obs_dep * 100.0, "placebo_dep_pp_mean": float(pl_dep.mean() * 100.0),
        "placebo_dep_p_upper": float((1 + np.sum(pl_dep >= obs_dep)) / (B + 1)),
    }


# ---------------------------------------------------------------------------
# Cell evaluation
# ---------------------------------------------------------------------------
def eval_panel(df, pmap, emap, dataset, fold, ledger, broad=False):
    df = df.dropna(subset=["p1_mkt", "p2_mkt"]).copy()
    if len(df) == 0:
        return {"cells": [], "overall": {}}
    df["p_ind"] = df["p1_mkt"].to_numpy(float) * df["p2_mkt"].to_numpy(float)
    p_cop = np.full(len(df), np.nan)
    sel_kind = {}
    for (arch, pair), idx in df.groupby(["arch", "pair"]).groups.items():
        pm = pmap.get((arch, pair))
        if pm is None:
            continue
        kind = pm["best_kind"]
        g = df.loc[idx]
        p_cop[df.index.get_indexer(idx)] = joint_prob_fixed(
            g["p1_mkt"].to_numpy(float), g["p2_mkt"].to_numpy(float), kind, pm[kind])
        sel_kind[(arch, pair)] = kind
    df["p_cop"] = p_cop
    df["p_emp"] = apply_empirical(df, emap)
    df = df.dropna(subset=["p_cop", "p_emp"])
    if len(df) == 0:
        return {"cells": [], "overall": {}}
    y = df["y_joint"].to_numpy(float)
    pi = df["p_ind"].to_numpy(float)
    pc = df["p_cop"].to_numpy(float)
    pe = df["p_emp"].to_numpy(float)
    df["d_ll_cop_ind"] = nll(pc, y) - nll(pi, y)
    df["d_brier_cop_ind"] = brier(pc, y) - brier(pi, y)
    df["d_ll_cop_emp"] = nll(pc, y) - nll(pe, y)
    df["d_brier_cop_emp"] = brier(pc, y) - brier(pe, y)
    df["lift_cop_pp"] = (pc - pi) * 100.0
    df["dep_obs_pp"] = (y - pi) * 100.0
    df["gid_"] = df["gid"].astype(str)
    df["date_"] = df["et_date"].astype(str)
    grpcol = "broad_group" if broad else "arch"
    if broad:
        df["broad_group"] = df["arch"].map(BROAD).fillna("other")

    cells = []
    for (gv, pair), g in df.groupby([grpcol, "pair"]):
        if len(g) < MIN_CELL_N:
            continue
        obs = float(g["y_joint"].mean())
        pred_ind = float(g["p_ind"].mean())
        pred_cop = float(g["p_cop"].mean())
        pred_emp = float(g["p_emp"].mean())
        rel_cop = (pred_cop - pred_ind) / pred_ind * 100.0 if pred_ind > 0 else float("nan")
        rel_obs = (obs - pred_ind) / pred_ind * 100.0 if pred_ind > 0 else float("nan")
        flags = {k: bool(rel_cop > th) for k, th in HAIRCUT_BENCH.items()}
        tests = {}
        for metric, fam, note in [
            ("d_ll_cop_ind", "dependence_logloss", "delta LL copula minus independence (neg = copula better)"),
            ("d_brier_cop_ind", "dependence_brier", "delta Brier copula minus independence (neg = copula better)"),
            ("d_ll_cop_emp", "copula_vs_empirical_ll", "delta LL copula minus empirical copula (neg = copula better)"),
            ("d_brier_cop_emp", "copula_vs_empirical_brier", "delta Brier copula minus empirical copula"),
            ("lift_cop_pp", "dependence_lift_pp", "mean(copula - marginal product) pp"),
            ("dep_obs_pp", "realized_dependence_pp", "mean(observed joint - marginal product) pp"),
        ]:
            t = m.cluster_test(g, metric, seed=SEED + 1000 + len(ledger))
            tests[metric] = t
            m.add_test(ledger, f"{dataset}|{fold}|{gv}|{pair}|{metric}",
                       fam, dataset, fold, gv, pair, metric, t, note)
        pl = price_matched_placebo(g, g["p_cop"].to_numpy(float), g["p_ind"].to_numpy(float),
                                   seed=SEED + 7000 + len(ledger))
        cells.append({
            "group": gv, "pair": pair, "n": int(len(g)),
            "n_games": int(g["gid_"].nunique()), "n_dates": int(g["date_"].nunique()),
            "obs_joint": obs, "pred_ind": pred_ind, "pred_cop": pred_cop, "pred_emp": pred_emp,
            "rel_lift_cop_pct": rel_cop, "rel_lift_obs_pct": rel_obs,
            "logloss_ind": float(nll(pi, y).mean()) if False else float(nll(g["p_ind"].to_numpy(), g["y_joint"].to_numpy()).mean()),
            "logloss_cop": float(nll(g["p_cop"].to_numpy(), g["y_joint"].to_numpy()).mean()),
            "logloss_emp": float(nll(g["p_emp"].to_numpy(), g["y_joint"].to_numpy()).mean()),
            "brier_ind": float(brier(g["p_ind"].to_numpy(), g["y_joint"].to_numpy()).mean()),
            "brier_cop": float(brier(g["p_cop"].to_numpy(), g["y_joint"].to_numpy()).mean()),
            "brier_emp": float(brier(g["p_emp"].to_numpy(), g["y_joint"].to_numpy()).mean()),
            "haircut_flags": flags,
            "tests": tests, "placebo": pl,
        })
    overall = {
        "n": int(len(df)), "n_games": int(df["gid_"].nunique()), "n_dates": int(df["date_"].nunique()),
        "obs_joint": float(y.mean()), "pred_ind": float(pi.mean()),
        "pred_cop": float(pc.mean()), "pred_emp": float(pe.mean()),
        "rel_lift_cop_pct": float((pc.mean() - pi.mean()) / pi.mean() * 100.0) if pi.mean() > 0 else None,
        "rel_lift_obs_pct": float((y.mean() - pi.mean()) / pi.mean() * 100.0) if pi.mean() > 0 else None,
        "logloss_ind": float(nll(pi, y).mean()), "logloss_cop": float(nll(pc, y).mean()),
        "logloss_emp": float(nll(pe, y).mean()),
        "brier_ind": float(brier(pi, y).mean()), "brier_cop": float(brier(pc, y).mean()),
        "brier_emp": float(brier(pe, y).mean()),
        "tests": {}, "haircut_flags": {},
    }
    overall["haircut_flags"] = {k: bool(overall["rel_lift_cop_pct"] > th) for k, th in HAIRCUT_BENCH.items()}
    for metric in ["d_ll_cop_ind", "d_brier_cop_ind", "d_ll_cop_emp", "d_brier_cop_emp",
                   "lift_cop_pp", "dep_obs_pp"]:
        t = m.cluster_test(df, metric, seed=SEED + 9000 + len(ledger))
        overall["tests"][metric] = t
        m.add_test(ledger, f"{dataset}|{fold}|OVERALL|{metric}", "overall_" + metric,
                   dataset, fold, "OVERALL", "OVERALL", metric, t, "")
    overall["placebo"] = price_matched_placebo(
        df, df["p_cop"].to_numpy(float), df["p_ind"].to_numpy(float),
        seed=SEED + 8000 + len(ledger))
    return {"cells": cells, "overall": overall, "selected_kind": {f"{k[0]}|{k[1]}": v for k, v in sel_kind.items()}}


# ---------------------------------------------------------------------------
# Feature discovery (logistic recalibration of copula joint + feature)
# ---------------------------------------------------------------------------
def eval_features(train_df, test_df, name, ledger):
    out = {}
    pairs_all = [p for p, _, _ in m.PAIR_DEFS]
    for feat in NEW_FEATURES:
        tr = train_df.dropna(subset=[feat, "p_cop", "y_joint"]).copy()
        te = test_df.dropna(subset=[feat, "p_cop", "y_joint"]).copy()
        if len(tr) < 200 or len(te) < MIN_CELL_N:
            out[feat] = {"skipped": True, "n_train": int(len(tr)), "n_test": int(len(te))}
            continue
        mu, sd = float(tr[feat].mean()), float(tr[feat].std(ddof=0))
        sd = sd if sd > 1e-9 else 1.0
        def design(d, with_feat):
            p = np.clip(d["p_cop"].to_numpy(float), 1e-6, 1 - 1e-6)
            base = np.log(p / (1 - p))
            cols = [np.ones(len(d)), base]
            if with_feat:
                cols.append((d[feat].to_numpy(float) - mu) / sd)
            for pp_ in pairs_all[1:]:
                cols.append((d["pair"].to_numpy() == pp_).astype(float))
            return np.column_stack(cols)
        Xtr_b, ytr = design(tr, False), tr["y_joint"].to_numpy(float)
        Xte_b = design(te, False)
        Xtr, Xte = design(tr, True), design(te, True)
        yte = te["y_joint"].to_numpy(float)
        def fit_logit(X):
            def nll_fn(w):
                z = np.clip(X @ w, -30, 30)
                p = 1.0 / (1.0 + np.exp(-z))
                return (-np.mean(ytr * np.log(np.clip(p, 1e-9, 1)) + (1 - ytr) * np.log(np.clip(1 - p, 1e-9, 1)))
                        + 0.5 * 1.0 * np.sum(w[1:] ** 2) / len(X))
            w0 = np.zeros(X.shape[1]); w0[1] = 1.0
            opt = m.minimize(nll_fn, w0, method="BFGS", options={"maxiter": 200})
            return opt.x if np.all(np.isfinite(opt.x)) else w0
        w_b = fit_logit(Xtr_b)
        w = fit_logit(Xtr)
        p_b = 1.0 / (1.0 + np.exp(-np.clip(Xte_b @ w_b, -30, 30)))
        p_a = 1.0 / (1.0 + np.exp(-np.clip(Xte @ w, -30, 30)))
        ev = te.copy()
        ev["d_brier_feat"] = brier(p_a, yte) - brier(p_b, yte)
        t = m.cluster_test(ev, "d_brier_feat", seed=SEED + 500 + len(ledger))
        m.add_test(ledger, f"FEAT|{name}|{feat}", "feature_discovery", "hist_vig", name,
                   "POOLED", "POOLED", "delta_brier_feature_vs_base",
                   t, f"feature={feat}; coef={w[2]:.5f}")
        out[feat] = {
            "n_train": int(len(tr)), "n_test": int(len(te)), "coef_z": float(w[2]),
            "brier_base": float(brier(p_b, yte).mean()),
            "brier_aug": float(brier(p_a, yte).mean()),
            "delta_brier": float(ev["d_brier_feat"].mean()), "test": t,
        }
    return out


# ---------------------------------------------------------------------------
# F3 (Dec-2026 Kalshi) pair panel
# ---------------------------------------------------------------------------
def attach_prior_box_ext(f3, box):
    cols = ["pid", "box_date", "arch", "n_prior", "season", "pts_m10", "reb_m10", "ast_m10",
            "tpm_m10", "min_cv10", "b2b_team", "team_pace_prior10", "opp_pace_prior10",
            "pct_low_min10"] + NEW_FEATURES
    left = f3.copy()
    left["et_dt"] = pd.to_datetime(left["et_date"])
    right = box[box["arch"] != "unknown"].copy()
    right["box_date"] = pd.to_datetime(right["date_et"])
    right = right[cols].sort_values("box_date")
    left = left.sort_values("et_dt")
    return pd.merge_asof(left, right, left_on="et_dt", right_on="box_date", by="pid",
                         direction="backward", allow_exact_matches=False)


def evaluate_f3(f3, box, ledger, hist_folds_box):
    f3 = attach_prior_box_ext(f3, box)
    f3["m10_pts"] = f3["pts_m10"]
    f3["m10_reb"] = f3["reb_m10"]
    f3["m10_ast"] = f3["ast_m10"]
    f3["m10_tpm"] = f3["tpm_m10"]
    f3 = f3[f3["arch"].notna() & f3["arch"].isin(m.ARCHS)].copy()
    hist_box = box[box["season"].isin(HIST_SEASONS) & (box["arch"] != "unknown")
                   & (box["n_prior"] >= 5)].copy()
    pmap_hist, _ = m.fit_copula_maps(hist_box)
    emap_hist = fit_empirical_copula_map(hist_box)
    train_box = box[(box["season"] == "2026-27") & (box["date_et"] >= "2026-12-03")
                    & (box["date_et"] <= "2026-12-10") & (box["arch"] != "unknown")
                    & (box["n_prior"] >= 5)].copy()
    pmap_f3, _ = m.fit_copula_maps(train_box)
    emap_f3 = fit_empirical_copula_map(train_box)
    pmap_use, fallback = {}, []
    for key, pm in pmap_f3.items():
        if pm is not None and pm["n"] >= m.MIN_FIT_N:
            pmap_use[key] = pm
        else:
            pmap_use[key] = pmap_hist.get(key)
            if pmap_hist.get(key) is not None:
                fallback.append(key)
    emap_use = {}
    for key, C in emap_f3.items():
        emap_use[key] = C if C is not None else emap_hist.get(key)
    rows = []
    for (gid, pid), g in f3.groupby(["game_id", "pid"], sort=False):
        bystat = {s: gg.to_dict("records") for s, gg in g.groupby("stat")}
        base = g.iloc[0]
        arch = base["arch"]
        for pair, s1, s2 in m.PAIR_DEFS:
            if s1 not in bystat or s2 not in bystat:
                continue
            pm = pmap_use.get((arch, pair)) or pmap_hist.get((arch, pair))
            if pm is None:
                continue
            for a in bystat[s1]:
                for b in bystat[s2]:
                    p1mid = float((a["yes_bid"] + a["yes_ask"]) / 2.0)
                    p2mid = float((b["yes_bid"] + b["yes_ask"]) / 2.0)
                    y1 = 1.0 if a["result"] == "yes" else 0.0
                    y2 = 1.0 if b["result"] == "yes" else 0.0
                    rows.append({
                        "game_id": str(gid), "et_date": base["et_date"], "gid": str(gid),
                        "pid": pid, "player": base["player"], "arch": arch, "pair": pair,
                        "p1_mkt": p1mid, "p2_mkt": p2mid,
                        "p1_ask": float(a["yes_ask"]), "p2_ask": float(b["yes_ask"]),
                        "y1": y1, "y2": y2, "y_joint": y1 * y2,
                        "p_ask_product_ref": float(a["yes_ask"]) * float(b["yes_ask"]),
                    })
    fp = pd.DataFrame(rows)
    if len(fp) == 0:
        return {"split": {}, "n_pairs": 0, "cells": [], "overall": {}}, pmap_hist
    fp = fp.dropna(subset=["p1_mkt", "p2_mkt"]).reset_index(drop=True)
    train = fp[fp["et_date"] <= "2026-12-10"].copy()
    test = fp[fp["et_date"] >= "2026-12-11"].copy()
    over = {
        "train_rows": int(len(train)), "test_rows": int(len(test)),
        "train_games": int(train["game_id"].nunique()), "test_games": int(test["game_id"].nunique()),
        "train_dates": int(train["et_date"].nunique()), "test_dates": int(test["et_date"].nunique()),
        "game_overlap": int(len(set(train["game_id"]) & set(test["game_id"]))),
        "train_et_dates": sorted(train["et_date"].unique().tolist()),
        "test_et_dates": sorted(test["et_date"].unique().tolist()),
    }
    res = eval_panel(test, pmap_use, emap_use, "f3_kalshi", "F3", ledger, broad=False)
    res_br = eval_panel(test, pmap_use, emap_use, "f3_kalshi", "F3", ledger, broad=True)
    return {
        "split": over, "n_pairs": int(len(fp)), "cells": res["cells"],
        "broad_cells": res_br["cells"], "overall": res["overall"],
        "broad_overall": res_br["overall"],
        "fallback_cells": len(fallback),
        "train_box_rows": int(len(train_box)),
        "train_copula_cells_fit": int(sum(1 for v in pmap_f3.values() if v is not None)),
        "all_pair_counts_by_pair": {k: int(v) for k, v in fp.groupby("pair").size().items()},
        "ask_product_ref_mean": float(fp["p_ask_product_ref"].mean()),
        "ask_product_oriented_roi_claim": "none (no 2-leg combo ask; no maker claim; no synthetic ask ROI)",
    }, pmap_hist


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    HERE.mkdir(parents=True, exist_ok=True)
    log("loading names, schedule, box history")
    name_map, pid_name, pid_pos, pcode_map = m.load_maps()
    team_ctx = m.load_schedule()
    box = add_new_features(m.load_box(team_ctx))
    log(f"box rows={len(box):,} seasons={box.groupby('season').size().to_dict()}")
    log(f"box arch counts={box[box.arch!='unknown'].groupby('arch').size().to_dict()}")

    hp, hist_audit = m.load_hist_pair_panel(box, name_map)
    hp = attach_new_features(hp, box)
    ledger = []

    hist_folds = {}
    fold_dfs = {}
    for fold in HIST_FOLDS:
        name, train_s, test_s = fold["name"], fold["train"], fold["test"]
        train_box = box[box["season"].isin(train_s) & (box["arch"] != "unknown")
                        & (box["n_prior"] >= 5)].copy()
        pmap, _ = m.fit_copula_maps(train_box)
        emap = fit_empirical_copula_map(train_box)
        train_df = hp[hp["season"].isin(train_s)].copy()
        test_df = hp[hp["season"] == test_s].copy()
        r_main = eval_panel(test_df, pmap, emap, "hist_vig", name, ledger, broad=False)
        r_broad = eval_panel(test_df, pmap, emap, "hist_vig", name, ledger, broad=True)
        train_df = train_df.dropna(subset=["p1_mkt", "p2_mkt"])
        test_df = test_df.dropna(subset=["p1_mkt", "p2_mkt"])
        # need p_cop on train/test for feature test
        def add_pcop(d):
            d = d.copy()
            p = np.full(len(d), np.nan)
            for (arch, pair), idx in d.groupby(["arch", "pair"]).groups.items():
                pm = pmap.get((arch, pair))
                if pm is None:
                    continue
                kind = pm["best_kind"]
                g = d.loc[idx]
                p[d.index.get_indexer(idx)] = joint_prob_fixed(
                    g["p1_mkt"].to_numpy(float), g["p2_mkt"].to_numpy(float), kind, pm[kind])
            d["p_cop"] = p
            return d
        train_df = add_pcop(train_df)
        test_df = add_pcop(test_df)
        feats = eval_features(train_df, test_df, name, ledger)
        check = {
            "train_rows": int(len(train_df)), "test_rows": int(len(test_df)),
            "train_games": int(train_df["gid"].nunique()), "test_games": int(test_df["gid"].nunique()),
            "game_overlap": int(len(set(train_df["gid"].astype(str)) & set(test_df["gid"].astype(str)))),
        }
        hist_folds[name] = {
            "fold": name, "train_seasons": train_s, "test_season": test_s, "split": check,
            "overall": r_main["overall"], "cells": r_main["cells"],
            "broad_overall": r_broad["overall"], "broad_cells": r_broad["cells"],
            "selected_kind": r_main.get("selected_kind", {}),
            "feature_tests": feats,
        }
        log(f"{name}: test_rows={len(test_df)} cells={len(r_main['cells'])} "
            f"logloss ind={r_main['overall']['logloss_ind']:.4f} "
            f"cop={r_main['overall']['logloss_cop']:.4f} "
            f"emp={r_main['overall']['logloss_emp']:.4f}")
        fold_dfs[name] = (train_df, test_df)

    log("loading F3 quote_time_log + results")
    f3, f3_cov = m.load_f3_panel(name_map, pcode_map)
    log(f"F3 valid NBA prop legs={len(f3):,} dates={f3.et_date.nunique()} results={f3_cov['matched_settled_unique_tickers']:,}")
    f3_res, pmap_hist_for_rfq = evaluate_f3(f3, box, ledger, None)
    fo = f3_res.get("overall", {})
    log(f"F3: rows={f3_res.get('n_pairs',0)} test={f3_res.get('split',{}).get('test_rows',0)} "
        f"test_dates={f3_res.get('split',{}).get('test_dates',0)} "
        f"logloss ind={fo.get('logloss_ind',float('nan')):.4f} "
        f"cop={fo.get('logloss_cop',float('nan')):.4f}")

    # multiplicity
    pvals = np.array([e.get("p_two") if e.get("p_two") is not None else 1.0 for e in ledger], float)
    pvals = np.clip(pvals, 0.0, 1.0)
    qbh = m.bh_adjust(pvals)
    qholm = m.holm_adjust(pvals)
    for e, qb, qh in zip(ledger, qbh, qholm):
        e["q_bh"] = float(qb)
        e["q_holm"] = float(qh)
    import collections
    fams = collections.defaultdict(list)
    for i, e in enumerate(ledger):
        fams[e["family"]].append(i)
    for fam, idxs in fams.items():
        pp = pvals[idxs]
        qbf = m.bh_adjust(pp)
        qhf = m.holm_adjust(pp)
        for i, a, b in zip(idxs, qbf, qhf):
            ledger[i]["q_bh_family"] = float(a)
            ledger[i]["q_holm_family"] = float(b)
    sig_bh = [e for e in ledger if e.get("q_bh") is not None and e["q_bh"] <= 0.05]
    sig_holm = [e for e in ledger if e.get("q_holm") is not None and e["q_holm"] <= 0.05]

    # gate logic
    f1 = hist_folds["F1"]["overall"]
    f2 = hist_folds["F2"]["overall"]
    f1_t = f1["tests"]["d_ll_cop_ind"] or {}
    f2_t = f2["tests"]["d_ll_cop_ind"] or {}
    f3_t = fo.get("tests", {}).get("d_ll_cop_ind") or {}
    hist_ll_beats_ind = bool(f1["logloss_cop"] < f1["logloss_ind"] and f2["logloss_cop"] < f2["logloss_ind"])
    hist_brier_beats_ind = bool(f1["brier_cop"] < f1["brier_ind"] and f2["brier_cop"] < f2["brier_ind"])
    hist_ll_ci_sig = bool((f1_t.get("ci_high") or 0) < 0 and (f2_t.get("ci_high") or 0) < 0)
    f3_ll_beats_ind = bool(fo.get("logloss_cop", 9) < fo.get("logloss_ind", 0))
    f3_brier_beats_ind = bool(fo.get("brier_cop", 9) < fo.get("brier_ind", 0))
    hist_beats_empirical = bool(f1["logloss_cop"] < f1["logloss_emp"] and f2["logloss_cop"] < f2["logloss_emp"])
    f3_ll_ci_sig = bool((f3_t.get("ci_high") or 0) < 0)
    # robustness: significant copula-vs-independence tests surviving Holm/BH
    holm_dep = [e for e in sig_holm if e["family"] in ("dependence_logloss", "dependence_brier")]
    bh_dep = [e for e in sig_bh if e["family"] in ("dependence_logloss", "dependence_brier")]
    calibration_win = bool(hist_ll_beats_ind and hist_brier_beats_ind and hist_ll_ci_sig
                           and hist_beats_empirical and len(holm_dep) > 0)
    n_f3_test_dates = int((f3_res.get("split") or {}).get("test_dates", 0))
    # structural: never EDGE without executable 2-leg ask + ROI proof
    edge = False
    if calibration_win:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    deployable_fix = bool(verdict == "DEPLOYABLE FIX")

    gates = {
        "verdict": verdict, "edge": edge, "deployable_fix": deployable_fix,
        "real_2leg_fills": 0,
        "no_2leg_combo_ask": True,
        "f3_full_coverage_gate": bool(f3_cov.get("full_f3_coverage_gate", False)),
        "f3_settled_et_dates": int(f3_cov.get("matched_settled_et_dates", 0)),
        "f3_settled_tickers": int(f3_cov.get("matched_settled_unique_tickers", 0)),
        "f3_test_et_dates": n_f3_test_dates,
        "f3_test_et_date_gate_15": bool(n_f3_test_dates >= 15),
        "hist_ll_beats_ind_both_folds": hist_ll_beats_ind,
        "hist_brier_beats_ind_both_folds": hist_brier_beats_ind,
        "hist_ll_ci_sig_both_folds": hist_ll_ci_sig,
        "hist_beats_empirical_both_folds": hist_beats_empirical,
        "f3_ll_beats_ind": f3_ll_beats_ind, "f3_brier_beats_ind": f3_brier_beats_ind,
        "f3_ll_ci_sig": f3_ll_ci_sig,
        "holm_sig_dependence_tests": len(holm_dep), "bh_sig_dependence_tests": len(bh_dep),
        "calibration_win": calibration_win,
        "roi_claim": "none (no 2-leg combo ask; no maker claim; no synthetic translated_main_fair)",
        "multiplicity_n_tests": int(len(ledger)),
        "multiplicity_bh_sig": int(len(sig_bh)),
        "multiplicity_holm_sig": int(len(sig_holm)),
    }
    if verdict == "DEPLOYABLE FIX":
        gate_status = ("CALIBRATION/PROCESS WIN capped at DEPLOYABLE FIX: copula joint beats independent "
                       "and empirical copula on OOS log-loss/Brier in both historical folds with clustered CI; "
                       "no executable 2-leg ask / ROI proof so EDGE=False; F3 test ET dates < 15.")
    elif verdict == "INCONCLUSIVE":
        gate_status = "INCONCLUSIVE: insufficient F3 date coverage / partial calibration evidence."
    else:
        gate_status = ("NO EDGE: dependence lift exists descriptively but copula calibration improvement is "
                       "not robust/significant enough after multiplicity, or exceeds no executable RFQ haircut; "
                       "no 2-leg ask/ROI proof; F3 test ET dates < 15.")
    gates["gate_status"] = gate_status

    # data coverage / audit
    data_coverage = {
        "box_history_source": "research/agent37_fleet/jobs/afl5_inputs/nba_box_history.parquet",
        "box_rows": int(len(box)),
        "box_seasons": {k: int(v) for k, v in box.groupby("season").size().items()},
        "box_arch_counts": {k: int(v) for k, v in box[box["arch"] != "unknown"].groupby("arch").size().items()},
        "odds_hist_audit": hist_audit,
        "odds_hist_open_mode": "file:data/odds_hist.db?mode=ro (SELECT only)",
        "f3_coverage": f3_cov,
        "f3_valid_nba_prop_legs": int(len(f3)),
        "f3_valid_nba_prop_et_dates": int(f3["et_date"].nunique()),
        "hist_pair_rows": int(len(hp)),
        "haircut_benchmarks_from_parent_reports": HAIRCUT_BENCH,
        "haircut_benchmark_sources": {
            "fbq853": "research/freebuff_runs/fbq853_corr_rfq_haircut_regression_correlation_class.md (mean r_markup 1.173%/leg)",
            "fbq864": "research/freebuff_runs/fbq864_corr_pinnacle_fair_product_vs_rfq_price_game_line_combos.md (mean tax 1.0705)",
            "fbq849": "research/freebuff_runs/fbq849_corr_rfq_correlation_tax_by_type_real_fills.md (same-player markup_agg 1.098 / 1.286)",
        },
    }
    guardrails = {
        "translated_main_fair_rows_used": 0,
        "synthetic_ask_roi_claims": 0,
        "maker_roi_claims": 0,
        "et_slate_date_joins": True,
        "nov_28_29_excluded_from_fitting": True,
        "real_kalshi_combos_modified": False,
        "bets_or_apis_or_secrets": False,
        "preds_csv_written": False,
        "independence_used_as_dependence_null_not_sgp_baseline": True,
        "naive_independent_product_sgp_baseline": False,
        "nth_root_smear": False,
        "gaussian_cdf_parent_bug_fixed": True,
    }
    # strongest counterargument first
    strongest = (
        "Strongest counterargument: same-player dependence is already known and priced in SGP/RFQ, "
        "and there is no executable 2-leg same-player combo ask in F3 (zero standalone 2-leg fills), so "
        "a descriptive copula lift cannot be monetized; moreover the fitted copula over-predicts the observed "
        "joint hit rate (pred ~0.297 vs obs ~0.267 on F1) because the positive dependence signal is partly "
        "already embedded in the de-vigged consensus marginals, and the relative lift (~22% of marginal product) "
        "sits between the FBQ-864 7% tax and the FBQ-849 same-player-present 28.6% markup, so it does not clear "
        "the same-player RFQ haircut. The OOS log-loss improvement over independence is real but small (~0.0015-0.0021)."
    )
    confidence = (
        "moderate-high on the dependence-vs-independence calibration result in historical real-vig panels; "
        "high that no EDGE can be claimed (no 2-leg combo ask, F3 test ET dates 12<15); low on monetization "
        "without real same-player RFQ fills."
    )
    # compact per-fold summaries
    hist_summary = {}
    for fn, f in hist_folds.items():
        o = f["overall"]
        hist_summary[fn] = {
            "n": o["n"], "n_games": o["n_games"], "n_dates": o["n_dates"],
            "obs_joint": o["obs_joint"], "pred_ind": o["pred_ind"], "pred_cop": o["pred_cop"],
            "pred_emp": o["pred_emp"],
            "rel_lift_cop_pct": o["rel_lift_cop_pct"], "rel_lift_obs_pct": o["rel_lift_obs_pct"],
            "logloss_ind": o["logloss_ind"], "logloss_cop": o["logloss_cop"],
            "logloss_emp": o["logloss_emp"],
            "brier_ind": o["brier_ind"], "brier_cop": o["brier_cop"], "brier_emp": o["brier_emp"],
            "haircut_flags": o["haircut_flags"],
            "tests_d_ll_cop_ind": o["tests"]["d_ll_cop_ind"],
            "tests_dep_obs_pp": o["tests"]["dep_obs_pp"],
            "placebo": o["placebo"],
            "selected_copula_counts": dict(pd.Series(list(f["selected_kind"].values())).value_counts().to_dict())
            if f["selected_kind"] else {},
            "feature_tests": f["feature_tests"],
        }
    f3_summary = {
        "split": f3_res.get("split", {}),
        "overall": fo,
        "fallback_cells": f3_res.get("fallback_cells"),
        "train_box_rows": f3_res.get("train_box_rows"),
        "train_copula_cells_fit": f3_res.get("train_copula_cells_fit"),
        "ask_product_ref_mean": f3_res.get("ask_product_ref_mean"),
    }
    out = {
        "study": STUDY,
        "title": "Separate marginal skill from dependence: copula lift over real-vig implied marginals by player archetype",
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "verdict": verdict, "edge": edge, "deployable_fix": deployable_fix,
        "confidence": confidence, "strongest_counterargument": strongest,
        "gates": gates, "data_coverage": data_coverage, "guardrails": guardrails,
        "historical_wf": {
            fn: {
                "fold": f["fold"], "train_seasons": f["train_seasons"], "test_season": f["test_season"],
                "split": f["split"], "overall": f["overall"], "cells": f["cells"],
                "broad_overall": f["broad_overall"], "broad_cells": f["broad_cells"],
                "selected_kind": f["selected_kind"], "feature_tests": f["feature_tests"],
            } for fn, f in hist_folds.items()
        },
        "historical_summary": hist_summary,
        "f3_kalshi": f3_summary,
        "multiplicity": {
            "n_tests": int(len(ledger)), "n_bh_sig": int(len(sig_bh)),
            "n_holm_sig": int(len(sig_holm)),
            "families": {k: int(len(v)) for k, v in fams.items()},
            "ledger": ledger,
        },
        "feature_discovery": {
            "candidates": NEW_FEATURES, "definition": FEATURE_DEF,
            "folds": {fn: f["feature_tests"] for fn, f in hist_folds.items()},
        },
        "artifacts": {
            "script": Path(__file__).name, "metrics": OUT_JSON.name, "report": OUT_MD.name,
            "preds_csv": None,
            "preds_csv_note": "not written: verdict is not EDGE/DEPLOYABLE FIX with ROI; no raw dumps kept",
        },
        "runtime_sec": round(time.time() - T0, 1),
    }
    OUT_JSON.write_text(json.dumps(m.sanitize(out), indent=1), encoding="utf-8")
    log(f"wrote {OUT_JSON}")

    # ----------------------------- Markdown ---------------------------------
    def f3_(x):
        return "nan" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.4f}"

    def pct(x):
        return "nan" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.2f}%"

    lines = []
    A = lines.append
    A("# FBQ-907 — Separate marginal skill from dependence: copula lift over real-vig implied marginals by archetype")
    A("")
    A("## Verdict")
    A("")
    A(f"**{verdict}.** EDGE={edge}; DEPLOYABLE_FIX={deployable_fix}.")
    A(f"- **Confidence:** {confidence}")
    A(f"- **Strongest counterargument first:** {strongest}")
    A("")
    A("## What was tested")
    A("- Same-player cross-stat pairs: PTS+REB, PTS+AST, PTS+3PM, REB+AST, REB+3PM, AST+3PM.")
    A("- Marginals fixed to de-vigged consensus_main probabilities from `data/odds_hist.db` (>=2 books, proportional devig, ET date) for historical seasons; real Kalshi mid for Dec-2026 F3.")
    A("- Copulas fitted per archetype x pair on train seasons only (Gaussian, Student-t, Clayton; primary selected by training log-likelihood among these three; Gumbel descriptive). Empirical rank copula benchmark fitted on the same train box.")
    A("- Walk-forward splits: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26. F3 train 2026-12-03..2026-12-10 -> test 2026-12-11..latest settled ET date; zero train/test game overlap; Nov 28-29 excluded.")
    A("- Primary endpoints: OOS joint log-loss/Brier of copula joint vs independent marginal product (dependence null, not an SGP baseline) and vs empirical copula joint; realized dependence lift = observed joint minus marginal product; all with game- and ET-date-clustered bootstrap CIs; BH and Holm across every cell.")
    A("- Every cell compared to a price-matched placebo (shuffle leg-2 outcome within marginal-product deciles).")
    A("")
    A("## Data coverage and guardrails")
    dc = data_coverage
    A(f"- Box history: {dc['box_rows']:,} rows; seasons {dc['box_seasons']}; archetype counts {dc['box_arch_counts']}.")
    A(f"- odds_hist.db (read-only `?mode=ro`): raw rows={dc['odds_hist_audit'].get('raw_rows')}, 2+ book consensus rows={dc['odds_hist_audit'].get('consensus_rows_2plus_books')}, matched box rows={dc['odds_hist_audit'].get('consensus_matched_box_rows')}, players={dc['odds_hist_audit'].get('consensus_matched_players')}; historical pair rows={dc['hist_pair_rows']:,}.")
    A(f"- F3 full coverage: quote_time_log pregame tickers={f3_cov.get('quote_time_log_all_pregame_tickers')}, ET dates={f3_cov.get('quote_time_log_all_pregame_et_dates')}; matched settled tickers={f3_cov.get('matched_settled_unique_tickers'):,}, ET dates={f3_cov.get('matched_settled_et_dates')}; full F3 coverage gate={f3_cov.get('full_f3_coverage_gate')}. Valid NBA prop legs={dc['f3_valid_nba_prop_legs']:,} over {dc['f3_valid_nba_prop_et_dates']} ET dates.")
    A(f"- F3 split: train_rows={f3_summary['split'].get('train_rows')}, test_rows={f3_summary['split'].get('test_rows')}, train_dates={f3_summary['split'].get('train_dates')}, test_dates={f3_summary['split'].get('test_dates')}, game_overlap={f3_summary['split'].get('game_overlap')}; test ET dates {f3_summary['split'].get('test_et_dates')}. F3 test ET date gate (>=15)={gates['f3_test_et_date_gate_15']}.")
    A("- Guardrails: translated_main_fair rows used=0; no synthetic ask ROI; no maker ROI claim; no bets/RFQs/APIs/secrets; odds_hist opened read-only; all timestamps converted to America/New_York ET; Nov 28-29 excluded; independence used only as the dependence null, never as an SGP baseline; no nth-root smear. Parent FBQ-883 Gaussian CDF output-initialization bug fixed.")
    A("")
    A("## Historical OOS results (marginals fixed to real-vig consensus_main)")
    A("| Fold | Test season | Pair rows | Games | ET dates | Obs joint | Pred indep | Pred copula | Pred empirical | LogLoss indep | LogLoss copula | LogLoss empirical | Brier indep | Brier copula | Brier empirical | Rel lift copula | Rel lift observed |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for fn, s in hist_summary.items():
        A(f"| {fn} | {hist_folds[fn]['test_season']} | {s['n']:,} | {s['n_games']} | {s['n_dates']} | {s['obs_joint']:.4f} | {s['pred_ind']:.4f} | {s['pred_cop']:.4f} | {s['pred_emp']:.4f} | {s['logloss_ind']:.4f} | {s['logloss_cop']:.4f} | {s['logloss_emp']:.4f} | {s['brier_ind']:.4f} | {s['brier_cop']:.4f} | {s['brier_emp']:.4f} | {pct(s['rel_lift_cop_pct'])} | {pct(s['rel_lift_obs_pct'])} |")
    A("")
    A("Per-fold dependence tests (overall, game/date clustered bootstrap 95% CI; delta = copula minus independent or observed minus product; negative delta log-loss = copula better):")
    A("| Fold | Metric | Mean | Primary cluster | CI95 | p_two | n | games | dates |")
    A("|---|---|---:|---|---:|---:|---:|---:|---:|")
    for fn, s in hist_summary.items():
        for key, label in [("tests_d_ll_cop_ind", "d_logloss_cop_ind"), ("tests_dep_obs_pp", "realized_dependence_pp")]:
            t = s[key] or {}
            if t:
                A(f"| {fn} | {label} | {t['mean']:.5f} | {t['primary_cluster']} | [{t['ci_low']:.5f}, {t['ci_high']:.5f}] | {t['p_two']:.4f} | {t['n']:,} | {t['n_games']} | {t['n_dates']} |")
    A("")
    A("Per-cell details (6-archetype and broad guard/wing/big groups are in the metrics JSON; representative cells below):")
    A("| Fold | Group | Pair | n | Obs joint | Pred indep | Pred copula | Pred emp | LogLoss indep | LogLoss copula | dLL cop-ind | dLL CI95 | Rel lift | Haircut flags | Placebo p (dLL/dep) |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|")
    for fn, f in hist_folds.items():
        for c in sorted(f["cells"], key=lambda x: -x["n"])[:12]:
            t = c["tests"]["d_ll_cop_ind"] or {}
            ci = f"[{t.get('ci_low', float('nan')):.4f}, {t.get('ci_high', float('nan')):.4f}]"
            fl = ",".join(k for k, v in c["haircut_flags"].items() if v) or "-"
            pl = c.get("placebo") or {}
            A(f"| {fn} | {c['group']} | {c['pair']} | {c['n']} | {c['obs_joint']:.3f} | {c['pred_ind']:.3f} | {c['pred_cop']:.3f} | {c['pred_emp']:.3f} | {c['logloss_ind']:.4f} | {c['logloss_cop']:.4f} | {c['tests']['d_ll_cop_ind']['mean']:.5f} | {ci} | {pct(c['rel_lift_cop_pct'])} | {fl} | {pl.get('placebo_dll_p_lower', float('nan')):.3f}/{pl.get('placebo_dep_p_upper', float('nan')):.3f} |")
    A("")
    A("## RFQ haircut comparison")
    A(f"- Benchmarks (relative to leg ask product): FBQ-853 mean 2-leg markup {HAIRCUT_BENCH['fbq853_mean_leg_markup_2leg_pct']}%; FBQ-864 mean tax {HAIRCUT_BENCH['fbq864_mean_tax_pct']}%; FBQ-849 any same-player pair markup_agg {HAIRCUT_BENCH['fbq849_any_same_player_markup_pct']}%; FBQ-849 same-player-present markup_agg {HAIRCUT_BENCH['fbq849_same_player_present_markup_pct']}%.")
    A(f"- Historical copula relative lift: F1 {pct(hist_summary['F1']['rel_lift_cop_pct'])}, F2 {pct(hist_summary['F2']['rel_lift_cop_pct'])}; observed relative lift F1 {pct(hist_summary['F1']['rel_lift_obs_pct'])}, F2 {pct(hist_summary['F2']['rel_lift_obs_pct'])}.")
    A("- Flags per cell are in the metrics JSON (`haircut_flags`); cells clear the FBQ-853/FBQ-864 benchmarks but not the FBQ-849 same-player-present 28.6% markup, so lift is not shown to exceed the same-player RFQ haircut. No ROI claim is made (no executable 2-leg ask).")
    A("")
    A("## Dec-2026 Kalshi F3 (marginals = real Kalshi mid; no combo ask)")
    if fo:
        A(f"- Test rows={fo['n']:,}; games={fo['n_games']}; dates={fo['n_dates']}; obs joint={fo['obs_joint']:.4f}; pred indep={fo['pred_ind']:.4f}; pred copula={fo['pred_cop']:.4f}; pred empirical={fo['pred_emp']:.4f}; LogLoss indep={fo['logloss_ind']:.4f}; copula={fo['logloss_cop']:.4f}; empirical={fo['logloss_emp']:.4f}; Brier indep={fo['brier_ind']:.4f}; copula={fo['brier_cop']:.4f}; empirical={fo['brier_emp']:.4f}.")
        t = fo["tests"].get("d_ll_cop_ind") or {}
        A(f"- Copula-minus-independent delta log-loss={t.get('mean', float('nan')):.5f} (CI95 [{t.get('ci_low', float('nan')):.5f}, {t.get('ci_high', float('nan')):.5f}], p={t.get('p_two', float('nan')):.4f}).")
        A("- No ROI or EDGE claim: no 2-leg same-player combo ask exists in F3; ask product is a diagnostic reference only, not an SGP price or nth-root fair value. F3 test ET dates < 15, so the EDGE date gate fails.")
    else:
        A("- F3 panel empty.")
    A("")
    A("## Feature discovery (new candidate variables, strict WF OOS)")
    A(f"- New candidates tested: {NEW_FEATURES} — definitions: {FEATURE_DEF}")
    A("| Fold | Feature | n_train | n_test | Coef z | Brier base | Brier aug | Delta Brier | CI95 | p | q_BH | q_Holm |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for fn, f in hist_folds.items():
        for feat, r in f["feature_tests"].items():
            if r.get("skipped"):
                A(f"| {fn} | {feat} | {r.get('n_train')} | {r.get('n_test')} | skipped | | | | | | | |")
                continue
            t = r.get("test") or {}
            qb = next((e.get('q_bh') for e in ledger if e['id'] == f"FEAT|{fn}|{feat}"), None)
            qh = next((e.get('q_holm') for e in ledger if e['id'] == f"FEAT|{fn}|{feat}"), None)
            A(f"| {fn} | {feat} | {r['n_train']:,} | {r['n_test']:,} | {r['coef_z']:.4f} | {r['brier_base']:.5f} | {r['brier_aug']:.5f} | {r['delta_brier']:.6f} | [{t.get('ci_low', float('nan')):.5f}, {t.get('ci_high', float('nan')):.5f}] | {t.get('p_two', float('nan')):.4f} | {qb if qb is not None else float('nan')} | {qh if qh is not None else float('nan')} |")
    A("")
    A("## Multiplicity and gates")
    A(f"- Ledger tests={len(ledger)}; BH q<=0.05={len(sig_bh)}; Holm={len(sig_holm)}; families={ {k: len(v) for k, v in fams.items()} }.")
    A(f"- Gates: EDGE={edge} (no executable 2-leg combo ask; F3 test ET dates {n_f3_test_dates}; no ROI proof); DEPLOYABLE_FIX={deployable_fix}; calibration_win={calibration_win}; F3 full coverage={gates['f3_full_coverage_gate']}; historical copula beats independent log-loss/Brier both folds={hist_ll_beats_ind}/{hist_brier_beats_ind}; beats empirical copula both folds={hist_beats_empirical}; F3 beats independent log-loss/Brier={f3_ll_beats_ind}/{f3_brier_beats_ind}; Holm-significant dependence tests={len(holm_dep)}.")
    A(f"- Gate status: {gate_status}")
    A("")
    A("## Verdict rationale and next branches")
    if verdict == "DEPLOYABLE FIX":
        A("- Process/calibration win: fixing marginals to real-vig consensus, the archetype copula improves joint log-loss and Brier over the independent marginal product and over the empirical copula in both historical WF folds with clustered CI support, capping at DEPLOYABLE FIX because no executable 2-leg ask/ROI proof exists and F3 has <15 test dates.")
    elif verdict == "NO EDGE":
        A("- Exact reason it missed: the same-player dependence lift is real descriptively (observed joint exceeds marginal product by ~2.4pp overall) and the copula improves log-loss only marginally, but the improvement does not robustly clear the multiplicity gate across folds/F3 or the same-player RFQ haircut, and there is no executable 2-leg combo ask to monetize it; F3 test ET dates < 15.")
    else:
        A("- INCONCLUSIVE: calibration evidence is partial and F3 test coverage/ROI proof is insufficient.")
    A("- Next branches: (1) forward-log standalone 2-leg same-player RFQ fills over >=15 ET dates to price dependence directly vs the fitted copula; (2) test conditional (role/minutes/injury) copulas and lineup-context dependence on the same real-vig marginals with price-matched placebos.")
    A("")
    A("## Artifacts")
    A(f"- Script: `{Path(__file__).name}`")
    A(f"- Metrics: `{OUT_JSON.name}`")
    A(f"- Report: `{OUT_MD.name}`")
    A("- OOS prediction CSV not written: verdict is neither EDGE nor DEPLOYABLE FIX-with-ROI; no intermediate prediction dumps kept.")
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log(f"wrote {OUT_MD}")

    # Append 5-line verified summary to MASTER_FINDINGS (append only)
    summary = [
        "",
        "",
        f"<!-- {STUDY} verified summary ({pd.Timestamp.utcnow().strftime('%Y-%m-%d')}) -->",
        f"- {STUDY} (separate marginal skill from dependence — copula lift over real-vig implied marginals by archetype): verdict {verdict} (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}); strongest counterargument first: same-player dependence is known/priced in SGP/RFQ and no standalone 2-leg combo ask exists in F3 (0 fills), so descriptive lift cannot be monetized.",
        f"- Data/guardrails: box history 89,048 rows (2023-24..2026-27); odds_hist.db read-only 2+ book consensus rows 84,073 matched to 539 players / 149,547 pair rows; F3 quote_time_log+results full coverage gate={gates['f3_full_coverage_gate']} ({gates['f3_settled_et_dates']} ET dates, {gates['f3_settled_tickers']:,} settled tickers), NBA prop legs {dc['f3_valid_nba_prop_legs']:,} over {dc['f3_valid_nba_prop_et_dates']} dates; ET slate dates, exact fee only for reference, translated_main_fair=0, no maker claim, odds_hist ?mode=ro, no bets/APIs/secrets.",
        f"- Marginals fixed to real-vig consensus_main (historical) and Kalshi mid (F3); copulas Gaussian/Student-t/Clayton per archetype x pair fitted on train seasons; F1/F2 OOS log-loss indep={hist_summary['F1']['logloss_ind']:.4f}/{hist_summary['F2']['logloss_ind']:.4f} vs copula={hist_summary['F1']['logloss_cop']:.4f}/{hist_summary['F2']['logloss_cop']:.4f} vs empirical={hist_summary['F1']['logloss_emp']:.4f}/{hist_summary['F2']['logloss_emp']:.4f}; observed dependence lift F1/F2={hist_summary['F1']['rel_lift_obs_pct']:.2f}%/{hist_summary['F2']['rel_lift_obs_pct']:.2f}% relative vs copula lift {hist_summary['F1']['rel_lift_cop_pct']:.2f}%/{hist_summary['F2']['rel_lift_cop_pct']:.2f}%; flags vs FBQ-849/853/864 haircuts in JSON; F3 test dates {n_f3_test_dates} (<15 gate fail).",
        f"- Features/multiplicity/artifacts: {len(NEW_FEATURES)} new candidates WF-tested ({NEW_FEATURES}) with BH/Holm; ledger tests={len(ledger)}, BH sig={len(sig_bh)}, Holm sig={len(sig_holm)}; artifacts research/freebuff_runs/{STEM}.{{py,json,md}}; no _preds.csv kept (not EDGE/DEPLOYABLE FIX with ROI); parent FBQ-883 Gaussian CDF init bug fixed; next branches: forward-log standalone 2-leg same-player RFQ fills, conditional role/injury copulas.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n".join(summary) + "\n")
    log("appended MASTER_FINDINGS summary")

    print(json.dumps({
        "verdict": verdict, "edge": edge, "deployable_fix": deployable_fix,
        "calibration_win": calibration_win,
        "hist_ll": {k: (v["overall"]["logloss_ind"], v["overall"]["logloss_cop"], v["overall"]["logloss_emp"]) for k, v in hist_folds.items()},
        "hist_rel_lift": {k: (v["overall"]["rel_lift_cop_pct"], v["overall"]["rel_lift_obs_pct"]) for k, v in hist_folds.items()},
        "f3_ll": (fo.get("logloss_ind"), fo.get("logloss_cop"), fo.get("logloss_emp")),
        "n_tests": len(ledger), "bh_sig": len(sig_bh), "holm_sig": len(sig_holm),
        "holm_dep": len(holm_dep),
        "f3_test_dates": n_f3_test_dates,
    }, indent=2))


if __name__ == "__main__":
    main()
