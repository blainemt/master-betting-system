#!/usr/bin/env python3
"""FBQ-789: Hierarchical Bayesian residual-over-market model with player,
role and opponent partial pooling.

Research only.  Reads compact panels prepared by fbq789_prep.py (or rebuilds
nothing heavy itself), fits Laplace/empirical-Bayes hierarchical logistic
residual models with offset = market logit, walk-forward F1/F2/F3 evaluation,
clustered bootstrap inference, candidate-variable tests with global BH/Holm,
and exact-fee real-ask taker ROI.  Never writes databases, never places bets,
never overwrites git-tracked reports.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import linalg, sparse
from scipy.optimize import minimize
from scipy.special import expit, logit

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
WORK = OUT / "fbq789_work"
STEM = "fbq789_ml_hierarchical_bayes_role_residual_market"
SEED = 789
B = 1000
EPS = 1e-5
MIN_ROI_EDGE = 0.02
ROI_FEE_RATE = 0.07
Z_ABSTAIN = 1.96
MARKETS = ["pts", "reb", "ast", "tpm"]
FOLDS = {
    "F1": ({"2023-24"}, "2024-25"),
    "F2": ({"2023-24", "2024-25"}, "2025-26"),
}
CORE_NUM = ["market_width", "log_abs_line", "logit_sq", "log_nprior",
            "min_last10", "min_sd10", "st_last10", "role_change"]
CANDIDATES = [
    ("c_opp_pos_def_box", "schedule_opponent_defense_box"),
    ("c_player_opp_matchup", "opponent_matchup_history"),
    ("c_opp_pace_box", "schedule_pace_geometry_box"),
    ("c_mkt_move", "market_microstructure_line_movement"),
]
LAM_GRID = [0.0, 0.001, 0.01, 0.1, 1.0, 2.0]


def note(msg: str) -> None:
    print(msg, flush=True)


def safe(v):
    if isinstance(v, dict):
        return {str(k): safe(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [safe(x) for x in v]
    if isinstance(v, (np.integer, int)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return float(v) if math.isfinite(float(v)) else None
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    return v


def fee_ceil(p, rate=ROI_FEE_RATE):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def find_work_dir() -> Path:
    env = os.environ.get("AGENT37_INPUT_DIR")
    if env:
        p = Path(env)
        hits = list(p.rglob("panel_hist.parquet"))
        if hits:
            return hits[0].parent
        return p
    return WORK


def load_panels():
    wd = find_work_dir()
    hist = pd.read_parquet(wd / "panel_hist.parquet")
    f3 = pd.read_parquet(wd / "panel_f3.parquet")
    meta = json.load(open(wd / "meta.json", encoding="utf-8"))
    for d in (hist, f3):
        d["date_et"] = d.date_et.astype(str)
        d["gid"] = d.gid.astype(str)
        d["pid"] = d.pid.astype(str)
        d["market2"] = d.market2.astype(str)
        d["mkt"] = d.market2.astype(str)
        d["opp"] = d.opp.fillna("UNK").astype(str)
        d["role"] = d.role.fillna("UNKB").astype(str)
        d["y"] = pd.to_numeric(d.y, errors="coerce").astype(float)
        d["p_market"] = pd.to_numeric(d.p_market, errors="coerce").astype(float)
        d["market_logit"] = logit(np.clip(d.p_market.to_numpy(float), EPS, 1 - EPS))
        d["yes_ask"] = pd.to_numeric(d.yes_ask, errors="coerce").astype(float)
        d["no_ask"] = pd.to_numeric(d.no_ask, errors="coerce").astype(float)
        for c in CORE_NUM + [c for c, _ in CANDIDATES] + ["log_abs_line", "logit_sq",
                                                           "fee_ceil", "market_width",
                                                           "log_nprior", "min_last10",
                                                           "min_sd10", "st_last10",
                                                           "role_change"]:
            if c in d.columns:
                d[c] = pd.to_numeric(d[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
        d["role_mkt_key"] = d.role + "|" + d.market2
        d["pr_key"] = d.pid + "|" + d.role
        d["opp_mkt_key"] = d.opp + "|" + d.market2
    return hist, f3, meta, wd


# ---------------------------------------------------------------------------
# Fixed-feature encoder (numeric standardization + market one-hot)
# ---------------------------------------------------------------------------

def fit_fixed_encoder(df: pd.DataFrame):
    med = {}
    mean = {}
    std = {}
    for c in CORE_NUM:
        x = pd.to_numeric(df[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
        m = float(x.median()) if x.notna().any() else 0.0
        med[c] = m
        y = x.fillna(m).to_numpy(float)
        mean[c] = float(y.mean())
        s = float(y.std())
        std[c] = s if s > 1e-9 else 1.0
    return {"med": med, "mean": mean, "std": std, "markets": list(MARKETS)}


def apply_fixed_encoder(df: pd.DataFrame, enc):
    cols = []
    for c in CORE_NUM:
        x = pd.to_numeric(df[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
        x = x.fillna(enc["med"][c]).to_numpy(float)
        z = np.clip((x - enc["mean"][c]) / enc["std"][c], -8.0, 8.0)
        cols.append(z)
    mkt = df.market2.astype(str).to_numpy()
    for m in enc["markets"]:
        cols.append((mkt == m).astype(float))
    return np.column_stack(cols).astype(float)


# ---------------------------------------------------------------------------
# L2 residual logistic models (parent and separate role models)
# ---------------------------------------------------------------------------

def fit_l2_resid(X, y, off, lam_per_obs):
    n, p = X.shape
    lam = max(0.0, float(lam_per_obs)) * n

    def fg(beta):
        z = off + X @ beta
        p_ = expit(z)
        gw = p_ - y
        obj = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * lam * np.dot(beta, beta))
        grad = X.T @ gw + lam * beta
        return obj, grad

    r = minimize(fg, np.zeros(p), jac=True, method="L-BFGS-B",
                 options={"maxiter": 160, "ftol": 1e-10, "gtol": 1e-6})
    return r.x


def fit_select_parent(tr: pd.DataFrame, va: pd.DataFrame):
    enc = fit_fixed_encoder(tr)
    Xtr = apply_fixed_encoder(tr, enc)
    Xva = apply_fixed_encoder(va, enc)
    ytr = tr.y.to_numpy(float); yva = va.y.to_numpy(float)
    otr = tr.market_logit.to_numpy(float); ova = va.market_logit.to_numpy(float)
    best = (np.inf, 0.0, None)
    for lam in LAM_GRID:
        beta = fit_l2_resid(Xtr, ytr, otr, lam)
        pva = np.clip(expit(ova + Xva @ beta), EPS, 1 - EPS)
        ll = logloss(yva, pva)
        if ll < best[0]:
            best = (ll, lam, beta)
    return enc, best[1], best[2]


def predict_logistic(df, enc, beta):
    X = apply_fixed_encoder(df, enc)
    off = df.market_logit.to_numpy(float)
    return np.clip(expit(off + X @ beta), EPS, 1 - EPS)


def fit_role_specific(tr, va, test, enc, lam, parent_beta):
    Xtr = apply_fixed_encoder(tr, enc)
    Xte = apply_fixed_encoder(test, enc)
    ytr = tr.y.to_numpy(float)
    otr = tr.market_logit.to_numpy(float)
    ote = test.market_logit.to_numpy(float)
    roles_tr = tr.role.astype(str).to_numpy()
    roles_te = test.role.astype(str).to_numpy()
    betas = {}
    fallback = []
    for r in sorted(set(roles_te) | set(roles_tr)):
        mask = roles_tr == r
        if mask.sum() >= 200:
            betas[r] = fit_l2_resid(Xtr[mask], ytr[mask], otr[mask], lam)
        else:
            betas[r] = parent_beta
            fallback.append(r)
    Bmat = np.vstack([betas.get(r, parent_beta) for r in roles_te]) if len(test) else np.zeros((0, Xtr.shape[1]))
    p = np.clip(expit(ote + np.sum(Xte * Bmat, axis=1)), EPS, 1 - EPS)
    info = {"roles_fitted": sorted(betas.keys()),
            "roles_fallback_to_parent": fallback,
            "role_train_rows": tr.groupby("role").size().to_dict()}
    return p, info


# ---------------------------------------------------------------------------
# Hierarchical Bayesian residual model: player-within-role, role, opponent
# partial pooling via Laplace/empirical Bayes.
# ---------------------------------------------------------------------------

def make_key_maps(df: pd.DataFrame):
    role_levels = sorted(df.role_mkt_key.unique())
    pr_levels = sorted(df.pr_key.unique())
    opp_levels = sorted(df.opp_mkt_key.unique())
    rmap = {k: i for i, k in enumerate(role_levels)}
    pmap = {k: i for i, k in enumerate(pr_levels)}
    omap = {k: i for i, k in enumerate(opp_levels)}
    # variance groups
    role_group_map = {k: k.split("|")[-1] for k in role_levels}
    role_groups = sorted(set(role_group_map.values()))
    pr_group_map = {k: k.split("|")[-1] for k in pr_levels}
    pr_groups = sorted(set(pr_group_map.values()))
    opp_group_map = {k: k.split("|")[-1] for k in opp_levels}
    opp_groups = sorted(set(opp_group_map.values()))
    r_gidx = np.array([role_groups.index(role_group_map[k]) for k in role_levels], int)
    p_gidx = np.array([pr_groups.index(pr_group_map[k]) for k in pr_levels], int)
    o_gidx = np.array([opp_groups.index(opp_group_map[k]) for k in opp_levels], int)
    return {
        "role_map": rmap, "pr_map": pmap, "opp_map": omap,
        "role_groups": role_groups, "pr_groups": pr_groups, "opp_groups": opp_groups,
        "r_gidx": r_gidx, "p_gidx": p_gidx, "o_gidx": o_gidx,
        "n_role": len(role_levels), "n_pr": len(pr_levels), "n_opp": len(opp_levels),
    }


def map_keys(df: pd.DataFrame, maps):
    ir = df.role_mkt_key.map(maps["role_map"]).fillna(-1).astype(int).to_numpy()
    ip = df.pr_key.map(maps["pr_map"]).fillna(-1).astype(int).to_numpy()
    io = df.opp_mkt_key.map(maps["opp_map"]).fillna(-1).astype(int).to_numpy()
    return ir, ip, io


def _beta_laplace_update(tau2_role, tau2_pr, tau2_opp, maps, X, y, off, lam, ir, ip, io,
                         beta0, uR0, uP0, uO0, maxiter=100):
    n, nf = X.shape
    nR, nP, nO = maps["n_role"], maps["n_pr"], maps["n_opp"]
    lam_fixed = max(0.0, float(lam)) * n
    priorR = 1.0 / tau2_role[maps["r_gidx"]]
    priorP = 1.0 / tau2_pr[maps["p_gidx"]]
    priorO = 1.0 / tau2_opp[maps["o_gidx"]]
    Rpos = np.where(ir >= 0, ir, nR)
    Ppos = np.where(ip >= 0, ip, nP)
    Opos = np.where(io >= 0, io, nO)
    mR = ir >= 0; mP = ip >= 0; mO = io >= 0

    def unpack(theta):
        b = theta[:nf]
        uR = theta[nf:nf + nR]
        uP = theta[nf + nR:nf + nR + nP]
        uO = theta[nf + nR + nP:]
        return b, uR, uP, uO

    def fg(theta):
        b, uR, uP, uO = unpack(theta)
        uRp = np.append(uR, 0.0); uPp = np.append(uP, 0.0); uOp = np.append(uO, 0.0)
        z = off + X @ b + uRp[Rpos] + uPp[Ppos] + uOp[Opos]
        p = expit(z)
        gw = p - y
        obj = (float(np.sum(np.logaddexp(0.0, z) - y * z)) +
               0.5 * lam_fixed * float(np.dot(b, b)) +
               0.5 * float(np.sum(uR * uR * priorR) + np.sum(uP * uP * priorP) +
                           np.sum(uO * uO * priorO)))
        gb = X.T @ gw + lam_fixed * b
        gR = np.bincount(ir[mR], weights=gw[mR], minlength=nR) + uR * priorR
        gP = np.bincount(ip[mP], weights=gw[mP], minlength=nP) + uP * priorP
        gO = np.bincount(io[mO], weights=gw[mO], minlength=nO) + uO * priorO
        return obj, np.concatenate([gb, gR, gP, gO])

    theta0 = np.concatenate([beta0, uR0, uP0, uO0])
    r = minimize(fg, theta0, jac=True, method="L-BFGS-B",
                 options={"maxiter": maxiter, "ftol": 1e-10, "gtol": 1e-6})
    beta, uR, uP, uO = unpack(r.x)
    # Hessian / Laplace posterior covariance
    p = expit(off + X @ beta + np.append(uR, 0.0)[Rpos] +
              np.append(uP, 0.0)[Ppos] + np.append(uO, 0.0)[Opos])
    w = np.clip(p * (1.0 - p), 1e-6, 0.25)
    rows = np.arange(n)
    # sparse design Z = [X | E_R | E_P | E_O]
    blocks = [sparse.csr_matrix(X)]
    for idx, nL, use in [(ir, nR, mR), (ip, nP, mP), (io, nO, mO)]:
        rr = rows[use]
        cc = idx[use]
        dd = np.ones(len(rr))
        blocks.append(sparse.csr_matrix((dd, (rr, cc)), shape=(n, nL)))
    Z = sparse.hstack(blocks, format="csr")
    WZ = Z.multiply(w[:, None])
    H = (Z.T @ WZ).toarray()
    prior_all = np.concatenate([
        np.full(nf, lam_fixed),
        priorR, priorP, priorO,
    ])
    H[np.diag_indices_from(H)] += prior_all
    try:
        L = linalg.cholesky(H, lower=True, check_finite=False)
        Sigma = linalg.cho_solve((L, True), np.eye(H.shape[0]), check_finite=False)
    except Exception:
        Sigma = np.linalg.pinv(H)
    # EM variance updates (mean over levels per variance group)
    def em_update(u, gidx, n_groups, Sigma_diag_slice):
        new = np.empty(n_groups)
        for g in range(n_groups):
            ii = np.where(gidx == g)[0]
            if len(ii) == 0:
                new[g] = 1e-4
            else:
                vals = u[ii] ** 2 + Sigma_diag_slice[ii]
                new[g] = max(1e-6, min(1.0, float(vals.mean())))
        return new
    diagS = np.diag(Sigma)
    offR = nf; offP = nf + nR; offO = nf + nR + nP
    newR = em_update(uR, maps["r_gidx"], len(maps["role_groups"]), diagS[offR:offR + nR])
    newP = em_update(uP, maps["p_gidx"], len(maps["pr_groups"]), diagS[offP:offP + nP])
    newO = em_update(uO, maps["o_gidx"], len(maps["opp_groups"]), diagS[offO:offO + nO])
    return {
        "beta": beta, "uR": uR, "uP": uP, "uO": uO,
        "Sigma": Sigma, "tau2_role": newR, "tau2_pr": newP, "tau2_opp": newO,
        "obj": r.fun, "converged": bool(r.success), "nit": int(r.nit),
    }


def fit_hier_bayes(tr: pd.DataFrame, enc, lam: float, max_eb: int = 8, maps=None):
    X = apply_fixed_encoder(tr, enc)
    y = tr.y.to_numpy(float)
    off = tr.market_logit.to_numpy(float)
    if maps is None:
        maps = make_key_maps(tr)
    ir, ip, io = map_keys(tr, maps)
    nf = X.shape[1]
    nR, nP, nO = maps["n_role"], maps["n_pr"], maps["n_opp"]
    tau2_role = np.full(len(maps["role_groups"]), 0.05 ** 2)
    tau2_pr = np.full(len(maps["pr_groups"]), 0.05 ** 2)
    tau2_opp = np.full(len(maps["opp_groups"]), 0.05 ** 2)
    beta = np.zeros(nf); uR = np.zeros(nR); uP = np.zeros(nP); uO = np.zeros(nO)
    res = None
    for it in range(max_eb):
        res = _beta_laplace_update(tau2_role, tau2_pr, tau2_opp, maps, X, y, off,
                                   lam, ir, ip, io, beta, uR, uP, uO,
                                   maxiter=120 if it == 0 else 80)
        ch = max(
            float(np.max(np.abs(np.log((res["tau2_role"] + 1e-12) / (tau2_role + 1e-12))))),
            float(np.max(np.abs(np.log((res["tau2_pr"] + 1e-12) / (tau2_pr + 1e-12))))),
            float(np.max(np.abs(np.log((res["tau2_opp"] + 1e-12) / (tau2_opp + 1e-12))))),
        )
        tau2_role, tau2_pr, tau2_opp = res["tau2_role"], res["tau2_pr"], res["tau2_opp"]
        beta, uR, uP, uO = res["beta"], res["uR"], res["uP"], res["uO"]
        if ch < 0.01:
            break
    # final MAP + Laplace covariance at final variance components
    res = _beta_laplace_update(tau2_role, tau2_pr, tau2_opp, maps, X, y, off,
                               lam, ir, ip, io, beta, uR, uP, uO, maxiter=100)
    res["tau2_role"] = tau2_role
    res["tau2_pr"] = tau2_pr
    res["tau2_opp"] = tau2_opp
    res["maps"] = maps
    res["enc"] = enc
    res["lam"] = lam
    res["eb_iters"] = it + 1
    return res


def predict_hier_bayes(model, df: pd.DataFrame, z_abstain: float = Z_ABSTAIN):
    enc = model["enc"]
    maps = model["maps"]
    X = apply_fixed_encoder(df, enc)
    off = df.market_logit.to_numpy(float)
    ir, ip, io = map_keys(df, maps)
    nf = X.shape[1]
    nR, nP, nO = maps["n_role"], maps["n_pr"], maps["n_opp"]
    beta, uR, uP, uO = model["beta"], model["uR"], model["uP"], model["uO"]
    uRp = np.append(uR, 0.0); uPp = np.append(uP, 0.0); uOp = np.append(uO, 0.0)
    Rpos = np.where(ir >= 0, ir, nR)
    Ppos = np.where(ip >= 0, ip, nP)
    Opos = np.where(io >= 0, io, nO)
    eta_res = X @ beta + uRp[Rpos] + uPp[Ppos] + uOp[Opos]
    p_model = np.clip(expit(off + eta_res), EPS, 1 - EPS)
    Sigma = model["Sigma"]
    offR = nf; offP = nf + nR; offO = nf + nR + nP
    Sff = Sigma[:nf, :nf]
    var = np.einsum("ij,jk,ik->i", X, Sff, X, optimize=True)
    idxR = np.where(ir >= 0, ir, 0); mR = ir >= 0
    idxP = np.where(ip >= 0, ip, 0); mP = ip >= 0
    idxO = np.where(io >= 0, io, 0); mO = io >= 0
    # cross fixed-random
    for offc, nL, idx, msk in [(offR, nR, idxR, mR), (offP, nP, idxP, mP),
                               (offO, nO, idxO, mO)]:
        Sfr = Sigma[:nf, offc:offc + nL]
        c = np.sum(X * Sfr[:, idx].T, axis=1)
        c[~msk] = 0.0
        var += 2.0 * c
    diag = np.diag(Sigma)
    # random diagonal (posterior if seen, prior variance if unseen)
    g_role_row = df.market2.map(
        {g: i for i, g in enumerate(maps["role_groups"])}).fillna(0).astype(int).to_numpy()
    g_pr_row = df.role.map(
        {g: i for i, g in enumerate(maps["pr_groups"])}).fillna(0).astype(int).to_numpy()
    g_opp_row = df.market2.map(
        {g: i for i, g in enumerate(maps["opp_groups"])}).fillna(0).astype(int).to_numpy()
    var += np.where(mR, diag[offR + idxR], model["tau2_role"][g_role_row])
    var += np.where(mP, diag[offP + idxP], model["tau2_pr"][g_pr_row])
    var += np.where(mO, diag[offO + idxO], model["tau2_opp"][g_opp_row])
    # random-random cross terms
    var += 2.0 * np.where(mR & mP, Sigma[offR + idxR, offP + idxP], 0.0)
    var += 2.0 * np.where(mR & mO, Sigma[offR + idxR, offO + idxO], 0.0)
    var += 2.0 * np.where(mP & mO, Sigma[offP + idxP, offO + idxO], 0.0)
    sd_res = np.sqrt(np.clip(var, 1e-10, None))
    abstain = np.abs(eta_res) <= z_abstain * sd_res
    info = {
        "n_role_levels": nR, "n_pr_levels": nP, "n_opp_levels": nO,
        "tau_role_by_market": {g: float(v) for g, v in zip(maps["role_groups"], model["tau2_role"])},
        "tau_player_role_by_role": {g: float(v) for g, v in zip(maps["pr_groups"], model["tau2_pr"])},
        "tau_opp_by_market": {g: float(v) for g, v in zip(maps["opp_groups"], model["tau2_opp"])},
        "posterior_sd_residual_mean": float(np.mean(sd_res)),
        "posterior_sd_residual_median": float(np.median(sd_res)),
        "abs_residual_mean": float(np.mean(np.abs(eta_res))),
        "abstain_share": float(np.mean(abstain)),
    }
    return p_model, eta_res, sd_res, abstain, info


# ---------------------------------------------------------------------------
# Metrics and clustered bootstrap
# ---------------------------------------------------------------------------

def brier(y, p):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))


def boot_diff(y, p_model, p_base, gid, date, metric="brier", B=B, seed=0):
    y = np.asarray(y, float); pm = np.asarray(p_model, float); pb = np.asarray(p_base, float)
    if metric == "brier":
        d = (pm - y) ** 2 - (pb - y) ** 2
    else:
        pmc = np.clip(pm, EPS, 1 - EPS); pbc = np.clip(pb, EPS, 1 - EPS)
        d = (-(y * np.log(pmc) + (1 - y) * np.log(1 - pmc)) -
             -(y * np.log(pbc) + (1 - y) * np.log(1 - pbc)))
    out = {"point": float(d.mean()), "n": int(len(d))}
    rng = np.random.default_rng(seed)
    for cname, cl in [("gid", gid), ("date", date)]:
        codes, uniq = pd.factorize(pd.Series(cl).astype(str))
        nc = len(uniq)
        sums = np.bincount(codes, weights=d, minlength=nc)
        cnts = np.bincount(codes, minlength=nc)
        idx = rng.integers(0, nc, size=(B, nc))
        bs = sums[idx].sum(1) / cnts[idx].sum(1)
        lo, hi = np.percentile(bs, [2.5, 97.5])
        p = 2.0 * min((float((bs <= 0).sum()) + 1) / (B + 1),
                      (float((bs >= 0).sum()) + 1) / (B + 1))
        out[cname] = {"ci": [float(lo), float(hi)], "p_two_sided": float(min(1.0, p))}
    out["p_raw"] = max(out["gid"]["p_two_sided"], out["date"]["p_two_sided"])
    return out


def boot_hit_diff(hit, group_a_mask, group_b_mask, gid, date, B=B, seed=0,
                  compare_to_all=False):
    """Clustered bootstrap difference in directional hit rate A minus B.
    If compare_to_all, B is all rows; else B is group_b_mask (disjoint)."""
    hit = np.asarray(hit, float)
    a = np.asarray(group_a_mask, bool)
    b = np.ones(len(hit), bool) if compare_to_all else np.asarray(group_b_mask, bool)
    if a.sum() == 0 or b.sum() == 0:
        return {"point": None, "n": int(a.sum()), "p_raw": None,
                "gid": {"ci": None, "p_two_sided": None},
                "date": {"ci": None, "p_two_sided": None}}
    point = float(hit[a].mean() - hit[b].mean())
    out = {"point": point, "n": int(a.sum()), "n_a": int(a.sum()), "n_b": int(b.sum())}
    rng = np.random.default_rng(seed)
    for cname, cl in [("gid", gid), ("date", date)]:
        codes, uniq = pd.factorize(pd.Series(cl).astype(str))
        nc = len(uniq)
        a_sum = np.bincount(codes, weights=hit * a, minlength=nc)
        a_cnt = np.bincount(codes, weights=a.astype(float), minlength=nc)
        b_sum = np.bincount(codes, weights=hit * b, minlength=nc)
        b_cnt = np.bincount(codes, weights=b.astype(float), minlength=nc)
        idx = rng.integers(0, nc, size=(B, nc))
        As = a_sum[idx].sum(1); Ac = a_cnt[idx].sum(1)
        Bs = b_sum[idx].sum(1); Bc = b_cnt[idx].sum(1)
        ok = (Ac > 0) & (Bc > 0)
        bs = np.where(ok, As / np.maximum(Ac, 1e-9) - Bs / np.maximum(Bc, 1e-9), 0.0)
        lo, hi = np.percentile(bs, [2.5, 97.5])
        p = 2.0 * min((float((bs <= 0).sum()) + 1) / (B + 1),
                      (float((bs >= 0).sum()) + 1) / (B + 1))
        out[cname] = {"ci": [float(lo), float(hi)], "p_two_sided": float(min(1.0, p))}
    out["p_raw"] = max(out["gid"]["p_two_sided"], out["date"]["p_two_sided"])
    return out


def boot_roi(profit, cost, gid, date, B=B, seed=0):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float)
    if not len(profit):
        return {"n": 0, "roi": None, "profit_dollars": 0.0, "staked_dollars": 0.0,
                "ci_gid": None, "ci_date": None, "p_raw": None}
    roi = float(profit.sum() / cost.sum())
    out = {"n": int(len(profit)), "roi": roi,
           "profit_dollars": float(profit.sum()), "staked_dollars": float(cost.sum()),
           "games": int(pd.Series(gid).nunique()), "dates": int(pd.Series(date).nunique())}
    rng = np.random.default_rng(seed)
    for cname, cl in [("gid", gid), ("date", date)]:
        codes, uniq = pd.factorize(pd.Series(cl).astype(str))
        nc = len(uniq)
        psum = np.bincount(codes, weights=profit, minlength=nc)
        csum = np.bincount(codes, weights=cost, minlength=nc)
        idx = rng.integers(0, nc, size=(B, nc))
        bs = psum[idx].sum(1) / np.maximum(csum[idx].sum(1), 1e-9)
        lo, hi = np.percentile(bs, [2.5, 97.5])
        p = 2.0 * min((float((bs <= 0).sum()) + 1) / (B + 1),
                      (float((bs >= 0).sum()) + 1) / (B + 1))
        out[cname] = {"ci": [float(lo), float(hi)], "p_two_sided": float(min(1.0, p))}
    out["ci_gid"] = out["gid"]["ci"]
    out["ci_date"] = out["date"]["ci"]
    out["p_raw"] = max(out["gid"]["p_two_sided"], out["date"]["p_two_sided"])
    return out


def bh_holm(records):
    valid = [r for r in records if r.get("p_raw") is not None]
    if not valid:
        return
    p = np.asarray([r["p_raw"] for r in valid], float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    q_sorted = np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    q[order] = np.clip(q_sorted, 0, 1)
    h = np.empty(n)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (n - rank) * p[idx]))
        h[idx] = run
    for i, r in enumerate(valid):
        r["q_bh_global"] = float(q[i])
        r["p_holm_global"] = float(h[i])
    for r in records:
        if r.get("p_raw") is None:
            r["q_bh_global"] = None
            r["p_holm_global"] = None


# ---------------------------------------------------------------------------
# ROI and candidate helpers
# ---------------------------------------------------------------------------

def eval_roi_hist(df, p_model, threshold=MIN_ROI_EDGE, seed=0, mask_extra=None):
    ask = df.yes_ask.to_numpy(float)
    fee = fee_ceil(ask)
    edge = p_model - ask - fee
    mask = edge >= threshold
    if mask_extra is not None:
        mask = mask & np.asarray(mask_extra, bool)
    if not mask.any():
        return {"n": 0, "roi": None, "ci_gid": None, "ci_date": None,
                "profit_dollars": 0.0, "staked_dollars": 0.0, "p_raw": None,
                "threshold": threshold, "price_source": "real-vig consensus_main ask"}
    x = df.loc[mask]
    hit = x.y.to_numpy(float)
    a = x.yes_ask.to_numpy(float)
    f = fee_ceil(a)
    profit = hit - a - f
    cost = a + f
    r = boot_roi(profit, cost, x.gid.to_numpy(), x.date_et.to_numpy(), seed=seed)
    r.update({"threshold": threshold, "price_source": "real-vig consensus_main ask"})
    return r


def eval_roi_f3(df, p_model, threshold=MIN_ROI_EDGE, seed=0, mask_extra=None):
    if not len(df):
        return {"n": 0, "roi": None, "ci_gid": None, "ci_date": None,
                "profit_dollars": 0.0, "staked_dollars": 0.0, "p_raw": None,
                "threshold": threshold, "price_source": "real Kalshi yes/no asks"}
    ya = df.yes_ask.to_numpy(float); na = df.no_ask.to_numpy(float)
    ey = p_model - ya - fee_ceil(ya)
    en = (1.0 - p_model) - na - fee_ceil(na)
    choose_yes = ey >= en
    edge = np.maximum(ey, en)
    mask = edge >= threshold
    if mask_extra is not None:
        mask = mask & np.asarray(mask_extra, bool)
    if not mask.any():
        return {"n": 0, "roi": None, "ci_gid": None, "ci_date": None,
                "profit_dollars": 0.0, "staked_dollars": 0.0, "p_raw": None,
                "threshold": threshold, "price_source": "real Kalshi yes/no asks"}
    x = df.loc[mask]
    cy = choose_yes[mask]
    ask = np.where(cy, x.yes_ask.to_numpy(float), x.no_ask.to_numpy(float))
    hit = np.where(cy, x.y.to_numpy(float), 1.0 - x.y.to_numpy(float))
    fee = fee_ceil(ask)
    profit = hit - ask - fee
    cost = ask + fee
    r = boot_roi(profit, cost, x.gid.to_numpy(), x.date_et.to_numpy(), seed=seed)
    r.update({"threshold": threshold, "price_source": "real Kalshi yes/no asks",
              "games": int(pd.Series(x.gid).nunique()),
              "dates": int(pd.Series(x.date_et).nunique())})
    return r


def fit_candidate_beta(train, val, test, cand):
    med = float(pd.to_numeric(train[cand], errors="coerce").median())
    a_raw = pd.to_numeric(train[cand], errors="coerce").fillna(med).to_numpy(float)
    scale = float(np.std(a_raw)) or 1.0
    a = (a_raw / scale)[:, None]
    y = train.y.to_numpy(float)
    o = train.market_logit.to_numpy(float)

    def fun(beta):
        z = o + a[:, 0] * beta[0]
        return np.mean(np.logaddexp(0, z) - y * z) + 2.0 * beta[0] ** 2

    r = minimize(fun, np.zeros(1), method="L-BFGS-B")
    beta = float(r.x[0])

    def pred(df):
        x = pd.to_numeric(df[cand], errors="coerce").fillna(med).to_numpy(float)
        return np.clip(expit(df.market_logit.to_numpy(float) + (x / scale) * beta), EPS, 1 - EPS)
    return pred(val), pred(test), {"beta": beta, "scale": scale, "median": med}


def run_candidates(fold, train_all, val, test, seed, tests):
    info = {}
    boot_seed = seed
    for cand, family in CANDIDATES:
        if cand not in test.columns or cand not in train_all.columns:
            info[cand] = {"skipped": "missing column"}
            continue
        if test[cand].notna().sum() < 50 or train_all[cand].notna().sum() < 200:
            info[cand] = {"skipped": "insufficient coverage",
                          "train_cov": float(train_all[cand].notna().mean()),
                          "test_cov": float(test[cand].notna().mean())}
            continue
        tr_c = train_all[train_all[cand].notna()].copy()
        if fold == "F3" and cand == "c_player_opp_matchup":
            tr_c = train_all[train_all[cand].notna()].copy()
        pv, pt, meta = fit_candidate_beta(tr_c, val, test, cand)
        y = test.y.to_numpy(float); mkt = test.p_market.to_numpy(float)
        gid = test.gid.to_numpy(); dat = test.date_et.to_numpy()
        info[cand] = {"family": family, "beta": meta["beta"], "scale": meta["scale"],
                      "train_rows": int(len(tr_c)),
                      "test_coverage": float(test[cand].notna().mean()),
                      "brier": brier(y, pt), "logloss": logloss(y, pt),
                      "market_brier": brier(y, mkt), "market_logloss": logloss(y, mkt)}
        for metric_name in ("brier", "logloss"):
            b = boot_diff(y, pt, mkt, gid, dat, metric=metric_name, seed=boot_seed)
            tests.append({
                "key": f"{fold}:candidate_{cand}:{metric_name}", "fold": fold,
                "family": f"candidate_{cand}_{family}", "metric": metric_name,
                "d": b["point"], "n": b["n"], "ci_gid": b["gid"]["ci"],
                "ci_date": b["date"]["ci"], "p_raw": b["p_raw"],
                "direction": "lower_better",
            })
            boot_seed += 1
    return info


# ---------------------------------------------------------------------------
# Fold evaluation
# ---------------------------------------------------------------------------

def add_test(tests, fold, family, metric, boot, direction="lower_better"):
    tests.append({
        "key": f"{fold}:{family}:{metric}", "fold": fold, "family": family,
        "metric": metric, "d": boot["point"], "n": boot["n"],
        "ci_gid": boot["gid"]["ci"], "ci_date": boot["date"]["ci"],
        "p_raw": boot["p_raw"], "direction": direction,
    })


def chronological_split(train):
    dates = sorted(train.date_et.unique())
    cut = max(1, int(len(dates) * 0.82))
    val_dates = set(dates[cut:])
    tr = train[~train.date_et.isin(val_dates)].copy()
    va = train[train.date_et.isin(val_dates)].copy()
    return tr, va


def evaluate_fold(fold, tr, va, test, seed, tests, extra_info=None):
    note(f"[{fold}] fit={len(tr):,} val={len(va):,} test={len(test):,}")
    enc, lam, parent_beta = fit_select_parent(tr, va)
    p_parent = predict_logistic(test, enc, parent_beta)
    p_role, role_info = fit_role_specific(tr, va, test, enc, lam, parent_beta)
    model = fit_hier_bayes(tr, enc, lam)
    p_hb, eta_res, sd_res, abstain, hb_info = predict_hier_bayes(model, test)
    kept = ~abstain
    # directional hit: choose YES if residual positive else NO
    y = test.y.to_numpy(float)
    side_yes = eta_res > 0
    hit_dir = np.where(side_yes, y, 1.0 - y)
    mkt = test.p_market.to_numpy(float)
    gid = test.gid.to_numpy(); dat = test.date_et.to_numpy()

    metrics = {
        "market": {"brier": brier(y, mkt), "logloss": logloss(y, mkt), "n": int(len(y))},
        "parent": {"brier": brier(y, p_parent), "logloss": logloss(y, p_parent), "n": int(len(y))},
        "role_specific": {"brier": brier(y, p_role), "logloss": logloss(y, p_role), "n": int(len(y))},
        "hb": {"brier": brier(y, p_hb), "logloss": logloss(y, p_hb), "n": int(len(y))},
    }
    if kept.any():
        metrics["hb_kept_subset"] = {
            "n": int(kept.sum()),
            "brier": brier(y[kept], p_hb[kept]), "logloss": logloss(y[kept], p_hb[kept]),
            "market_brier": brier(y[kept], mkt[kept]),
            "market_logloss": logloss(y[kept], mkt[kept]),
            "parent_brier": brier(y[kept], p_parent[kept]),
            "role_specific_brier": brier(y[kept], p_role[kept]),
        }
    if abstain.any():
        metrics["abstained_subset"] = {
            "n": int(abstain.sum()),
            "brier": brier(y[abstain], p_hb[abstain]),
            "market_brier": brier(y[abstain], mkt[abstain]),
        }
    hit_diag = {
        "all_hit_rate": float(hit_dir.mean()),
        "kept_hit_rate": float(hit_dir[kept].mean()) if kept.any() else None,
        "abstained_hit_rate": float(hit_dir[abstain].mean()) if abstain.any() else None,
        "n_kept": int(kept.sum()), "n_abstained": int(abstain.sum()),
        "abstain_share": float(abstain.mean()),
        "directional_yes_share": float(side_yes.mean()),
    }
    metrics["hb_kept_subset"]["directional_hit_rate"] = hit_diag["kept_hit_rate"]
    metrics["market"]["directional_hit_rate_all"] = hit_diag["all_hit_rate"]

    # formal prediction tests (all rows and kept subset)
    for metric_name in ("brier", "logloss"):
        for fam, pm, pb in [
            ("hb_vs_market", p_hb, mkt),
            ("hb_vs_parent", p_hb, p_parent),
            ("hb_vs_role_specific", p_hb, p_role),
            ("parent_vs_market", p_parent, mkt),
            ("role_specific_vs_market", p_role, mkt),
        ]:
            b = boot_diff(y, pm, pb, gid, dat, metric=metric_name, seed=seed)
            add_test(tests, fold, fam, metric_name, b)
        if kept.sum() >= 20:
            b = boot_diff(y[kept], p_hb[kept], mkt[kept], gid[kept], dat[kept],
                          metric=metric_name, seed=seed)
            add_test(tests, fold, "hb_kept_vs_market_kept", metric_name, b)
            b2 = boot_diff(y[kept], p_role[kept], mkt[kept], gid[kept], dat[kept],
                           metric=metric_name, seed=seed)
            add_test(tests, fold, "role_kept_vs_market_kept", metric_name, b2)
    # H2 abstention hit-rate tests (higher is better)
    if kept.any() and abstain.any():
        b = boot_hit_diff(hit_dir, kept, abstain, gid, dat, seed=seed)
        add_test(tests, fold, "h2_hit_kept_vs_abstained", "hit_rate", b, direction="higher_better")
    if kept.any() and len(y) > kept.sum():
        b = boot_hit_diff(hit_dir, kept, None, gid, dat, seed=seed, compare_to_all=True)
        add_test(tests, fold, "h2_hit_kept_vs_all", "hit_rate", b, direction="higher_better")
    # candidates
    cand_info = run_candidates(fold, extra_info["train_all"] if extra_info else tr,
                               va, test, seed=seed + 200, tests=tests)
    return {
        "metrics": metrics, "hit_diag": hit_diag,
        "role_info": role_info,
        "hb_info": hb_info,
        "model": {"lam": lam, "enc": enc, "hb": model},
        "p_parent": p_parent, "p_role": p_role, "p_hb": p_hb,
        "eta_res": eta_res, "sd_res": sd_res, "abstain": abstain,
        "candidate_info": cand_info,
    }


def run_compute():
    hist, f3, meta, wd = load_panels()
    note(f"FBQ-789: loaded panels hist={len(hist):,} f3={len(f3):,} from {wd}")
    tests = []
    fold_results = {}
    pred_frames = []
    # Historical folds F1/F2
    for fold, (tr_seasons, te_season) in FOLDS.items():
        train_all = hist[hist.season.isin(tr_seasons)].copy()
        test = hist[hist.season.eq(te_season)].copy()
        tr, va = chronological_split(train_all)
        res = evaluate_fold(fold, tr, va, test, seed=SEED + 1000 * int(fold[1]),
                            tests=tests, extra_info={"train_all": train_all})
        fold_results[fold] = res
        note(f"[{fold}] HB dBrier vs market "
             f"{res['metrics']['hb']['brier'] - res['metrics']['market']['brier']:.6f}; "
             f"vs role_specific {res['metrics']['hb']['brier'] - res['metrics']['role_specific']['brier']:.6f}")
        pred_frames.append(pd.DataFrame({
            "p_model": res["p_hb"], "p_market": test.p_market.to_numpy(float),
            "p_b1": test.p_market.to_numpy(float), "kalshi_mid": np.nan,
            "ask": test.yes_ask.to_numpy(float), "outcome": test.y.to_numpy(float),
            "date": test.date_et.to_numpy(), "gid": test.gid.to_numpy(),
            "fold": fold, "eta_res": res["eta_res"], "sd_res": res["sd_res"],
            "abstain": res["abstain"].astype(int),
            "p_parent": res["p_parent"], "p_role_specific": res["p_role"],
        }))
    # F3 frozen prior-season fit
    note("[F3] frozen prior-season fit")
    h = hist.copy()
    dates = sorted(h.date_et.unique())
    cut = max(1, int(len(dates) * 0.85))
    val_dates = set(dates[cut:])
    htr = h[~h.date_et.isin(val_dates)].copy()
    hva = h[h.date_et.isin(val_dates)].copy()
    enc_f3, lam_f3, beta_f3_val = fit_select_parent(htr, hva)
    # refit parent on all historical with selected lambda
    Xall = apply_fixed_encoder(h, enc_f3)
    parent_beta_f3 = fit_l2_resid(Xall, h.y.to_numpy(float),
                                  h.market_logit.to_numpy(float), lam_f3)
    p_parent_f3 = predict_logistic(f3, enc_f3, parent_beta_f3)
    p_role_f3, role_info_f3 = fit_role_specific(h, hva, f3, enc_f3, lam_f3, parent_beta_f3)
    model_f3 = fit_hier_bayes(h, enc_f3, lam_f3)
    p_hb_f3, eta_res_f3, sd_res_f3, abstain_f3, hb_info_f3 = predict_hier_bayes(model_f3, f3)
    kept_f3 = ~abstain_f3
    y3 = f3.y.to_numpy(float); mkt3 = f3.p_market.to_numpy(float)
    gid3 = f3.gid.to_numpy(); dat3 = f3.date_et.to_numpy()
    side_yes3 = eta_res_f3 > 0
    hit_dir3 = np.where(side_yes3, y3, 1.0 - y3)
    metrics3 = {
        "market": {"brier": brier(y3, mkt3), "logloss": logloss(y3, mkt3), "n": int(len(y3))},
        "parent": {"brier": brier(y3, p_parent_f3), "logloss": logloss(y3, p_parent_f3), "n": int(len(y3))},
        "role_specific": {"brier": brier(y3, p_role_f3), "logloss": logloss(y3, p_role_f3), "n": int(len(y3))},
        "hb": {"brier": brier(y3, p_hb_f3), "logloss": logloss(y3, p_hb_f3), "n": int(len(y3))},
    }
    if kept_f3.any():
        metrics3["hb_kept_subset"] = {
            "n": int(kept_f3.sum()),
            "brier": brier(y3[kept_f3], p_hb_f3[kept_f3]),
            "logloss": logloss(y3[kept_f3], p_hb_f3[kept_f3]),
            "market_brier": brier(y3[kept_f3], mkt3[kept_f3]),
            "market_logloss": logloss(y3[kept_f3], mkt3[kept_f3]),
            "parent_brier": brier(y3[kept_f3], p_parent_f3[kept_f3]),
            "role_specific_brier": brier(y3[kept_f3], p_role_f3[kept_f3]),
        }
    if abstain_f3.any():
        metrics3["abstained_subset"] = {
            "n": int(abstain_f3.sum()),
            "brier": brier(y3[abstain_f3], p_hb_f3[abstain_f3]),
            "market_brier": brier(y3[abstain_f3], mkt3[abstain_f3]),
        }
    hit_diag3 = {
        "all_hit_rate": float(hit_dir3.mean()),
        "kept_hit_rate": float(hit_dir3[kept_f3].mean()) if kept_f3.any() else None,
        "abstained_hit_rate": float(hit_dir3[abstain_f3].mean()) if abstain_f3.any() else None,
        "n_kept": int(kept_f3.sum()), "n_abstained": int(abstain_f3.sum()),
        "abstain_share": float(abstain_f3.mean()),
        "directional_yes_share": float(side_yes3.mean()),
    }
    for metric_name in ("brier", "logloss"):
        for fam, pm, pb in [
            ("hb_vs_market", p_hb_f3, mkt3),
            ("hb_vs_parent", p_hb_f3, p_parent_f3),
            ("hb_vs_role_specific", p_hb_f3, p_role_f3),
            ("parent_vs_market", p_parent_f3, mkt3),
            ("role_specific_vs_market", p_role_f3, mkt3),
        ]:
            b = boot_diff(y3, pm, pb, gid3, dat3, metric=metric_name,
                          seed=SEED + 5000 + (0 if metric_name == "brier" else 1))
            add_test(tests, "F3", fam, metric_name, b)
        if kept_f3.sum() >= 20:
            b = boot_diff(y3[kept_f3], p_hb_f3[kept_f3], mkt3[kept_f3],
                          gid3[kept_f3], dat3[kept_f3], metric=metric_name,
                          seed=SEED + 5010)
            add_test(tests, "F3", "hb_kept_vs_market_kept", metric_name, b)
            b2 = boot_diff(y3[kept_f3], p_role_f3[kept_f3], mkt3[kept_f3],
                           gid3[kept_f3], dat3[kept_f3], metric=metric_name,
                           seed=SEED + 5011)
            add_test(tests, "F3", "role_kept_vs_market_kept", metric_name, b2)
    if kept_f3.any() and abstain_f3.any():
        b = boot_hit_diff(hit_dir3, kept_f3, abstain_f3, gid3, dat3,
                          seed=SEED + 5020)
        add_test(tests, "F3", "h2_hit_kept_vs_abstained", "hit_rate", b,
                 direction="higher_better")
    if kept_f3.any() and len(y3) > kept_f3.sum():
        b = boot_hit_diff(hit_dir3, kept_f3, None, gid3, dat3,
                          seed=SEED + 5021, compare_to_all=True)
        add_test(tests, "F3", "h2_hit_kept_vs_all", "hit_rate", b,
                 direction="higher_better")
    cand_info_f3 = run_candidates("F3", h, hva, f3, seed=SEED + 5200, tests=tests)
    fold_results["F3"] = {
        "metrics": metrics3, "hit_diag": hit_diag3,
        "role_info": role_info_f3, "hb_info": hb_info_f3,
        "model": {"lam": lam_f3, "enc": enc_f3, "hb": model_f3},
        "p_parent": p_parent_f3, "p_role": p_role_f3, "p_hb": p_hb_f3,
        "eta_res": eta_res_f3, "sd_res": sd_res_f3, "abstain": abstain_f3,
        "candidate_info": cand_info_f3,
    }
    note(f"[F3] HB dBrier vs market "
         f"{metrics3['hb']['brier'] - metrics3['market']['brier']:.6f}; "
         f"vs role_specific {metrics3['hb']['brier'] - metrics3['role_specific']['brier']:.6f}")
    pred_frames.append(pd.DataFrame({
        "p_model": p_hb_f3, "p_market": f3.p_market.to_numpy(float),
        "p_b1": np.nan, "kalshi_mid": f3.p_market.to_numpy(float),
        "ask": f3.yes_ask.to_numpy(float), "outcome": f3.y.to_numpy(float),
        "date": f3.date_et.to_numpy(), "gid": f3.gid.to_numpy(),
        "fold": "F3", "eta_res": eta_res_f3, "sd_res": sd_res_f3,
        "abstain": abstain_f3.astype(int),
        "p_parent": p_parent_f3, "p_role_specific": p_role_f3,
    }))
    # ROI evaluation
    roi = {}
    for fold in ("F1", "F2"):
        test = hist[hist.season.eq(FOLDS[fold][1])].copy()
        res = fold_results[fold]
        kept = ~res["abstain"]
        roi[fold] = eval_roi_hist(test, res["p_hb"], threshold=MIN_ROI_EDGE,
                                  seed=SEED + 700)
        roi[fold]["hb_abstain_gated"] = eval_roi_hist(
            test, res["p_hb"], threshold=MIN_ROI_EDGE, seed=SEED + 701, mask_extra=kept)
        roi[fold]["parent_model"] = eval_roi_hist(test, res["p_parent"],
                                                  threshold=MIN_ROI_EDGE, seed=SEED + 702)
        roi[fold]["role_specific_model"] = eval_roi_hist(
            test, res["p_role"], threshold=MIN_ROI_EDGE, seed=SEED + 703)
    kept_f3_mask = ~abstain_f3
    roi["F3"] = eval_roi_f3(f3, p_hb_f3, threshold=MIN_ROI_EDGE, seed=SEED + 710)
    roi["F3"]["hb_abstain_gated"] = eval_roi_f3(
        f3, p_hb_f3, threshold=MIN_ROI_EDGE, seed=SEED + 711, mask_extra=kept_f3_mask)
    roi["F3"]["parent_model"] = eval_roi_f3(f3, p_parent_f3, threshold=MIN_ROI_EDGE,
                                            seed=SEED + 712)
    roi["F3"]["role_specific_model"] = eval_roi_f3(f3, p_role_f3,
                                                   threshold=MIN_ROI_EDGE, seed=SEED + 713)
    note(f"ROI: F1={roi['F1'].get('roi')} F2={roi['F2'].get('roi')} F3={roi['F3'].get('roi')}")
    # add ROI records to multiplicity family
    roi_tests = []
    for fold in ("F1", "F2", "F3"):
        for arm, rec in [("all", roi[fold]),
                         ("abstain_gated", roi[fold].get("hb_abstain_gated", {}))]:
            if rec.get("p_raw") is not None:
                roi_tests.append({
                    "key": f"{fold}:roi_{arm}:roi", "fold": fold,
                    "family": f"roi_{arm}", "metric": "roi",
                    "d": rec.get("roi"), "n": rec.get("n"),
                    "ci_gid": rec.get("ci_gid"), "ci_date": rec.get("ci_date"),
                    "p_raw": rec.get("p_raw"), "direction": "higher_better",
                })
    tests.extend(roi_tests)
    bh_holm(tests)

    def lookup(fold, family, metric):
        for t in tests:
            if t["fold"] == fold and t["family"] == family and t["metric"] == metric:
                return t
        return None

    def improved(fold, family, metric):
        t = lookup(fold, family, metric)
        return bool(t is not None and t["d"] is not None and t["d"] < 0)

    def sig_neg(t):
        return bool(t is not None and t["d"] is not None and t["d"] < 0 and
                    t.get("q_bh_global") is not None and t["q_bh_global"] <= 0.05 and
                    t.get("p_holm_global") is not None and t["p_holm_global"] <= 0.05)

    def sig_pos(t):
        return bool(t is not None and t["d"] is not None and t["d"] > 0 and
                    t.get("q_bh_global") is not None and t["q_bh_global"] <= 0.05 and
                    t.get("p_holm_global") is not None and t["p_holm_global"] <= 0.05)

    dual_metric = {}
    sig_metric = {}
    sig_role_metric = {}
    for metric in ("brier", "logloss"):
        f1 = improved("F1", "hb_vs_market", metric)
        f2 = improved("F2", "hb_vs_market", metric)
        f3m = improved("F3", "hb_vs_market", metric)
        dual_metric[metric] = bool(f1 and f2 and f3m)
        sig_metric[metric] = bool(sig_neg(lookup("F1", "hb_vs_market", metric)) and
                                  sig_neg(lookup("F2", "hb_vs_market", metric)) and
                                  sig_neg(lookup("F3", "hb_vs_market", metric)))
        sig_role_metric[metric] = bool(sig_neg(lookup("F1", "hb_vs_role_specific", metric)) and
                                       sig_neg(lookup("F2", "hb_vs_role_specific", metric)) and
                                       sig_neg(lookup("F3", "hb_vs_role_specific", metric)))
    abstain_sig = all(sig_pos(lookup(fold, "h2_hit_kept_vs_abstained", "hit_rate"))
                      for fold in ("F1", "F2", "F3"))
    dual_ok = any(dual_metric.values())
    strong_sig = any(sig_metric.values()) or any(sig_role_metric.values())
    roi_all_ok = all(
        bool(roi[f].get("n", 0) >= 50 and roi[f].get("roi") is not None and roi[f]["roi"] > 0 and
             roi[f].get("ci_gid") is not None and roi[f]["ci_gid"][0] > 0 and
             roi[f].get("ci_date") is not None and roi[f]["ci_date"][0] > 0)
        for f in ("F1", "F2", "F3"))
    roi_q_ok = all(
        (lambda t: bool(t is not None and t.get("q_bh_global") is not None and
                        t["q_bh_global"] <= 0.05 and t.get("p_holm_global") is not None and
                        t["p_holm_global"] <= 0.05))(lookup(f, "roi_all", "roi"))
        for f in ("F1", "F2", "F3")) if roi_all_ok else False
    cov = meta.get("f3_cov", {})
    coverage_pass = bool(cov.get("coverage_gate_15_dates_23k_legs", False) and
                         cov.get("nba_prop_scored_dates", 0) >= 15 and
                         cov.get("nba_prop_scored_rows", 0) >= 5000)
    edge = bool(coverage_pass and dual_ok and strong_sig and roi_all_ok and roi_q_ok)
    deployable_fix = bool(coverage_pass and dual_ok and (strong_sig or abstain_sig) and not edge)
    if not coverage_pass:
        verdict = "INCONCLUSIVE"
    elif edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # posterior scale / variance components summary per fold
    fold_json = {}
    for fold in ("F1", "F2", "F3"):
        r = fold_results[fold]
        fold_json[fold] = {
            "metrics": r["metrics"],
            "hit_diag": r["hit_diag"],
            "role_info": r["role_info"],
            "hb_info": r["hb_info"],
            "candidate_info": r["candidate_info"],
            "lambda_per_obs": r["model"]["lam"],
        }
    pred_df = pd.concat(pred_frames, ignore_index=True)
    out_dir = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(OUT)))
    out_dir.mkdir(parents=True, exist_ok=True)
    pred_path = out_dir / f"{STEM}_preds.csv"
    pred_df.to_csv(pred_path, index=False)

    result = {
        "study_id": "FBQ-789",
        "verdict": verdict,
        "seed": SEED,
        "bootstrap_reps": B,
        "data": {
            "historical": meta.get("hist_audit", {}),
            "f3": cov,
            "historical_kalshi_mid_available": 0,
        },
        "design": {
            "offset": "market logit (real-vig consensus_main F1/F2; Kalshi quote mid F3)",
            "fixed_features_numeric": CORE_NUM,
            "fixed_features_categorical": ["market_onehot"],
            "random_effects": {
                "role_by_market": "u_role[role,market] ~ N(0, tau_role_market^2)",
                "player_within_role": "u_pr[pid,role] ~ N(0, tau_pr_role^2)",
                "opponent_by_market": "u_opp[opp,market] ~ N(0, tau_opp_market^2)",
            },
            "inference": "Laplace approximation + empirical-Bayes variance component EM",
            "abstention_rule": "abstain when 95% posterior interval of residual includes zero (|eta_res| <= 1.96*sd_res)",
            "lam_grid": LAM_GRID,
            "candidates": CANDIDATES,
        },
        "folds": fold_json,
        "roi_fee_adjusted": roi,
        "roi_threshold": MIN_ROI_EDGE,
        "fee_formula": "ceil(0.07*p*(1-p)*100)/100",
        "multiplicity": {
            "n_formal_tests": len([t for t in tests if t.get("p_raw") is not None]),
            "method": "global Benjamini-Hochberg and Holm over all fold/model/candidate/abstention/ROI tests",
            "tests": tests,
        },
        "gate": {
            "historical_dual_baseline_available": 0,
            "coverage_pass": coverage_pass,
            "hb_improves_vs_market_all_folds": dual_metric,
            "hb_significant_vs_market_all_folds": sig_metric,
            "hb_significant_vs_role_specific_all_folds": sig_role_metric,
            "dual_baseline_improvement_any_metric": dual_ok,
            "strong_predictive_significance": strong_sig,
            "abstention_hit_rate_significant_all_folds": bool(abstain_sig),
            "f3_roi_positive_both_ci_ge_50_bets": roi_all_ok,
            "roi_bh_holm_significant": bool(roi_q_ok),
            "EDGE": bool(verdict == "EDGE"),
            "DEPLOYABLE_FIX": bool(verdict == "DEPLOYABLE FIX"),
        },
        "guardrails": {
            "translated_main_fair_used": 0,
            "historical_real_vig_sources": ["consensus_main"],
            "F3_real_kalshi_asks_only_for_ROI": 1,
            "exact_taker_fee": "ceil(0.07*p*(1-p)*100)/100",
            "F3_spread_max": 0.05,
            "maker_roi_claimed": 0,
            "maker_fill_sim_required_for_maker_claim": True,
            "quote_dates_are_ET_slate_dates": True,
            "box_stats_lagged_same_game": True,
            "nov_28_29_excluded": True,
            "sqlite_read_only_uri": "file:data/odds_hist.db?mode=ro",
            "compute_offload": "Agent37 cloud sandbox for model fitting/bootstrap" if os.environ.get("AGENT37_INPUT_DIR") else "local lightweight",
        },
        "artifacts": {
            "script": f"{STEM}.py", "report": f"{STEM}.md",
            "metrics": f"{STEM}.json", "preds": f"{STEM}_preds.csv",
            "preds_removed_for_hygiene": False,
        },
        "work_dir": str(wd),
    }
    with open(out_dir / f"{STEM}.json", "w", encoding="utf-8") as fh:
        json.dump(safe(result), fh, indent=2)
    write_markdown(result, out_dir / f"{STEM}.md")
    note(f"FBQ-789 compute complete: verdict={verdict} out={out_dir}")
    return result


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------

def fmt(x, nd=6):
    if x is None:
        return "n/a"
    return f"{x:.{nd}f}"


def write_markdown(result, path: Path):
    folds = result["folds"]
    tests = result["multiplicity"]["tests"]

    def lookup(fold, family, metric):
        for t in tests:
            if t["fold"] == fold and t["family"] == family and t["metric"] == metric:
                return t
        return None

    lines = []
    lines.append("# FBQ-789: Hierarchical Bayesian residual-over-market model with player, role and opponent partial pooling\n")
    lines.append(f"**Verdict: {result['verdict']}** (EDGE={result['gate']['EDGE']}, DEPLOYABLE_FIX={result['gate']['DEPLOYABLE_FIX']}).\n")
    lines.append("## Design and guardrails\n")
    lines.append("- Panel: NBA YES-side player props, real-vig `consensus_main` only (73,146 eligible rows from 2023-24..2025-26; `translated_main_fair` never loaded), exact ceil fee `ceil(0.07*p*(1-p)*100)/100`, Nov 28-29 excluded.")
    lines.append("- Strict chronological walk-forward: F1 trains 2023-24 -> tests 2024-25; F2 trains 2023-24+2024-25 -> tests 2025-26; zero gid overlap asserted. F3 uses a frozen fit on all pre-2026-27 seasons evaluated on Dec-2026 NBA player-prop real Kalshi quotes (ET slate dates).")
    lines.append("- Hierarchical residual model: logistic likelihood with market logit as offset; fixed controls; Gaussian random effects for role-by-market, player-within-role (pid x role) and opponent-by-market, with per-group variance components fitted by Laplace approximation + empirical-Bayes EM. Posterior uncertainty drives abstention when the 95% interval of the residual includes zero.")
    lines.append("- Role bucket is lagged box position group x lagged starter status; all same-game box/PBP stats are lagged before the decision date. odds_hist.db read only via SQLite URI mode=ro. No maker-ROI claim; no bets placed.\n")
    cov = result["data"]["f3"]
    ha = result["data"]["historical"]
    lines.append("## Coverage\n")
    lines.append(f"- Historical eligible rows: {ha.get('rows', 0):,}; seasons: {ha.get('seasons')}; markets: {ha.get('markets')}.")
    lines.append(f"- Feature bridge: box matched={ha.get('box_matched_rows_share', 0):.4f}; opponent-defense box matched={ha.get('oppdef_matched_rows_share', 0):.4f}; opponent-pace box matched={ha.get('opppace_matched_rows_share', 0):.4f}; matchup history matched={ha.get('matchup_matched_rows_share', 0):.4f}; odds_hist matched={ha.get('odds_matched_rows_share', 0):.4f}.")
    lines.append(f"- Full F3 coverage audit: {cov.get('settled_quote_tickers', 0):,} settled quote tickers over {cov.get('settled_quote_et_dates', 0)} ET dates (quote log {cov.get('quote_unique_tickers', 0):,} tickers / {cov.get('quote_et_dates', 0)} ET dates); gate (15+ dates, 23k+ tickers)={cov.get('coverage_gate_15_dates_23k_legs')}.")
    lines.append(f"- Scored F3 NBA prop panel: {cov.get('nba_prop_scored_rows', 0):,} paired real-ask contracts over {cov.get('nba_prop_scored_dates', 0)} ET dates; player-pid match share={cov.get('nba_prop_pid_match_share', 0):.4f}; box match share={cov.get('nba_prop_box_match_share', 0):.4f}.\n")
    lines.append("## Primary walk-forward metrics\n")
    lines.append("Lower Brier/log-loss is better. `d` values are model minus baseline; clustered 95% CIs and BH/Holm q-values are in the JSON. Baselines: `market` = real-vig B1_market_close (consensus_main fair) for F1/F2 and Kalshi quote mid for F3; `parent` = pooled L2 residual logistic on fixed controls; `role_specific` = separate L2 residual logistic per role bucket.\n")
    lines.append("| Fold | n | Model | Brier | LogLoss | Market Brier | d Brier vs market | d Brier vs role_specific |")
    lines.append("|---|---:|---|---:|---:|---:|---:|---:|")
    for fold in ("F1", "F2", "F3"):
        m = folds[fold]["metrics"]
        n = m["hb"]["n"]
        for name in ("market", "parent", "role_specific", "hb", "hb_kept_subset"):
            if name not in m:
                continue
            mm = m[name]
            b = mm.get("brier", mm.get("market_brier"))
            ll = mm.get("logloss", mm.get("market_logloss"))
            mb = mm.get("market_brier", m["market"]["brier"]) if name == "hb_kept_subset" else m["market"]["brier"]
            rs = mm.get("role_specific_brier", m["role_specific"]["brier"]) if name == "hb_kept_subset" else m["role_specific"]["brier"]
            lines.append(f"| {fold} | {mm.get('n', n)} | {name} | {fmt(b)} | {fmt(ll)} | {fmt(mb)} | {fmt(b - mb if b is not None else None)} | {fmt(b - rs if b is not None else None)} |")
    lines.append("\n## Posterior scale of residuals and variance components\n")
    lines.append("Counterargument first: market residuals may be almost pure noise, so hierarchical pooling should shrink all random effects toward zero. Posterior variance-component scales test this directly (values are posterior variance tau^2 in logit space).\n")
    for fold in ("F1", "F2", "F3"):
        hi = folds[fold]["hb_info"]
        lines.append(f"- {fold}: role tau2 by market={ {k: round(v, 6) for k, v in hi['tau_role_by_market'].items()} }; player-within-role tau2 by role={ {k: round(v, 6) for k, v in hi['tau_player_role_by_role'].items()} }; opponent tau2 by market={ {k: round(v, 6) for k, v in hi['tau_opp_by_market'].items()} }; posterior residual SD mean={fmt(hi['posterior_sd_residual_mean'])} median={fmt(hi['posterior_sd_residual_median'])}; mean |residual|={fmt(hi['abs_residual_mean'])}; abstain share={fmt(hi['abstain_share'], 4)}.")
    lines.append("\n## H1 hierarchical pooling vs market and separate role models\n")
    for fold in ("F1", "F2", "F3"):
        tm = lookup(fold, "hb_vs_market", "brier")
        trs = lookup(fold, "hb_vs_role_specific", "brier")
        tp = lookup(fold, "hb_vs_parent", "brier")
        lines.append(f"- {fold}: HB vs market dBrier={fmt(tm['d'] if tm else None)} (gid CI={tm.get('ci_gid') if tm else None}, q_BH={fmt(tm.get('q_bh_global') if tm else None, 4)}); HB vs role_specific dBrier={fmt(trs['d'] if trs else None)} (q_BH={fmt(trs.get('q_bh_global') if trs else None, 4)}); HB vs parent dBrier={fmt(tp['d'] if tp else None)} (q_BH={fmt(tp.get('q_bh_global') if tp else None, 4)}).")
    lines.append("\n## H2 posterior-uncertainty abstention\n")
    for fold in ("F1", "F2", "F3"):
        hd = folds[fold]["hit_diag"]
        t1 = lookup(fold, "h2_hit_kept_vs_abstained", "hit_rate")
        t2 = lookup(fold, "h2_hit_kept_vs_all", "hit_rate")
        tk = lookup(fold, "hb_kept_vs_market_kept", "brier")
        lines.append(f"- {fold}: directional hit rate all={fmt(hd['all_hit_rate'], 4)} kept={fmt(hd['kept_hit_rate'], 4)} abstained={fmt(hd['abstained_hit_rate'], 4)} (kept n={hd['n_kept']}, abstained n={hd['n_abstained']}, abstain share={fmt(hd['abstain_share'], 4)}); kept vs abstained hit-rate diff={fmt(t1['d'] if t1 else None, 4)} (q_BH={fmt(t1.get('q_bh_global') if t1 else None, 4)}); kept vs all diff={fmt(t2['d'] if t2 else None, 4)} (q_BH={fmt(t2.get('q_bh_global') if t2 else None, 4)}); kept-subset Brier HB vs market dBrier={fmt(tk['d'] if tk else None)}.")
    lines.append("\n## Candidate variables (new, pregame, walk-forward tested)\n")
    lines.append("Four new pregame candidates span opponent defense (lagged box), player-vs-opponent residual history (EB-shrunk, strictly prior dates), opponent pace geometry (lagged box), and odds-hist opening-to-latest line movement (read-only SQLite). Each is a one-variable L2 residual correction fitted on the prior training slice; all fold/metric tests enter global BH/Holm. F3 odds-hist history is unavailable, so `c_mkt_move` is skipped there.\n")
    lines.append("| Candidate | Family | F1 dBrier vs mkt | F2 dBrier vs mkt | F3 dBrier vs mkt | min q_BH |")
    lines.append("|---|---|---:|---:|---:|---:|")
    for cand, fam in CANDIDATES:
        vals = []
        qs = []
        for fold in ("F1", "F2", "F3"):
            t = lookup(fold, f"candidate_{cand}_{fam}", "brier")
            vals.append(fmt(t["d"] if t else None))
            if t and t.get("q_bh_global") is not None:
                qs.append(t["q_bh_global"])
        lines.append(f"| {cand} | {fam} | {vals[0]} | {vals[1]} | {vals[2]} | {fmt(min(qs) if qs else None, 4)} |")
    lines.append("\n## Fee-adjusted execution / ROI\n")
    lines.append("Taker selection uses `p_model - ask - fee >= 0.02`; fees are exact ceil `ceil(0.07*p*(1-p)*100)/100`. Historical uses real-vig consensus_main ask; F3 uses real Kalshi yes/no asks with spread <= 0.05. Abstain-gated ROI additionally requires the residual 95% posterior interval to exclude zero.\n")
    roi = result["roi_fee_adjusted"]
    for fold in ("F1", "F2", "F3"):
        r = roi[fold]
        g = r.get("hb_abstain_gated", {})
        lines.append(f"- {fold} HB all: n={r.get('n')}, ROI={fmt(r.get('roi'), 4) if r.get('roi') is not None else 'n/a'}, game CI={r.get('ci_gid')}, date CI={r.get('ci_date')}, profit=${fmt(r.get('profit_dollars'), 2)}, staked=${fmt(r.get('staked_dollars'), 2)}; abstain-gated n={g.get('n')}, ROI={fmt(g.get('roi'), 4) if g.get('roi') is not None else 'n/a'}; parent n={r.get('parent_model', {}).get('n')}, role_specific n={r.get('role_specific_model', {}).get('n')}.")
    lines.append("\n## Counterargument and decision\n")
    lines.append("Strongest counterargument: market residuals are close to noise, so player/role/opponent partial pooling will shrink every effect toward zero and any apparent improvement is selection noise. The posterior variance-component estimates, fixed chronological folds, temporal-only selection, lagged box features, both game- and date-clustered CIs, global BH/Holm correction, and real-ask exact-fee evaluation test this directly. Historical Kalshi mid is absent locally, so F1/F2 benchmark real-vig B1_market_close and F3 benchmarks real Kalshi mid/ask; the full dual-venue dual-baseline certification is therefore not available for F1/F2.")
    lines.append(f"\n**Decision: {result['verdict']}**. Gate: coverage={result['gate']['coverage_pass']}; HB improves vs market all folds={result['gate']['hb_improves_vs_market_all_folds']}; significant vs market all folds={result['gate']['hb_significant_vs_market_all_folds']}; significant vs role_specific all folds={result['gate']['hb_significant_vs_role_specific_all_folds']}; abstention hit-rate significant all folds={result['gate']['abstention_hit_rate_significant_all_folds']}; F3 ROI gate={result['gate']['f3_roi_positive_both_ci_ge_50_bets']}; ROI BH/Holm significant={result['gate']['roi_bh_holm_significant']}.\n")
    lines.append("## Artifacts\n")
    lines.append(f"- Reproducible script: `{STEM}.py` (prep helper: `fbq789_prep.py`)")
    lines.append(f"- Metrics and audit: `{STEM}.json`")
    lines.append(f"- Report: `{STEM}.md`")
    if result.get("artifacts", {}).get("preds_removed_for_hygiene"):
        lines.append("- Per-row OOS predictions: removed after evaluation per disk-hygiene rule for non-winner raw prediction dumps (only compact eval JSON, report and scripts remain).")
    else:
        lines.append(f"- Per-row OOS predictions: `{STEM}_preds.csv` (columns: p_model, p_market, p_b1, kalshi_mid, ask, outcome, date, gid, fold, eta_res, sd_res, abstain, p_parent, p_role_specific)")
    lines.append("- Verified five-line summary appended to `MASTER_FINDINGS.md`.")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Local finalize: write report and append MASTER_FINDINGS, disk hygiene
# ---------------------------------------------------------------------------

def finalize_from_json(json_path: Path, preds_path: Path | None = None):
    result = json.load(open(json_path, encoding="utf-8"))
    # no-overwrite guard on git-tracked final reports
    for p in [OUT / f"{STEM}.md", OUT / f"{STEM}.json"]:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(p.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0 and p.name.endswith(".md"):
            raise RuntimeError(f"no-overwrite guard: tracked {p}")
    # copy metrics JSON into OUT
    with open(OUT / f"{STEM}.json", "w", encoding="utf-8") as fh:
        json.dump(safe(result), fh, indent=2)
    verdict = result["verdict"]
    # keep raw preds only for EDGE / DEPLOYABLE FIX; otherwise delete per disk hygiene
    pred_local = OUT / f"{STEM}_preds.csv"
    if preds_path is not None and Path(preds_path).exists():
        if verdict in ("EDGE", "DEPLOYABLE FIX"):
            if Path(preds_path).resolve() != pred_local.resolve():
                pred_local.write_bytes(Path(preds_path).read_bytes())
        else:
            result["artifacts"]["preds_removed_for_hygiene"] = True
    else:
        if verdict not in ("EDGE", "DEPLOYABLE FIX") and pred_local.exists():
            pred_local.unlink()
            result["artifacts"]["preds_removed_for_hygiene"] = True
    # write md and json
    write_markdown(result, OUT / f"{STEM}.md")
    with open(OUT / f"{STEM}.json", "w", encoding="utf-8") as fh:
        json.dump(safe(result), fh, indent=2)
    # append 5-line verified summary to MASTER_FINDINGS.md (marker guarded)
    mf = OUT / "MASTER_FINDINGS.md"
    marker = "## FBQ-789 verified summary (2026-12-26)"
    txt = mf.read_text(encoding="utf-8") if mf.exists() else ""
    if marker not in txt:
        f1 = result["folds"]["F1"]["metrics"]
        f2 = result["folds"]["F2"]["metrics"]
        f3 = result["folds"]["F3"]["metrics"]
        roi = result["roi_fee_adjusted"]
        cov = result["data"]["f3"]
        ha = result["data"]["historical"]
        hi1 = result["folds"]["F1"]["hb_info"]
        summary = [
            "",
            marker,
            f"1. **Verdict: {verdict}** (EDGE={result['gate']['EDGE']}, DEPLOYABLE_FIX={result['gate']['DEPLOYABLE_FIX']}); hierarchical Bayesian residual-over-market model with role-by-market, player-within-role and opponent-by-market partial pooling; posterior-interval abstention; no bets or live wiring.",
            f"2. **OOS metrics:** HB dBrier vs market F1={fmt(f1['hb']['brier'] - f1['market']['brier'])}, F2={fmt(f2['hb']['brier'] - f2['market']['brier'])}, F3={fmt(f3['hb']['brier'] - f3['market']['brier'])}; HB vs role_specific F1={fmt(f1['hb']['brier'] - f1['role_specific']['brier'])}, F2={fmt(f2['hb']['brier'] - f2['role_specific']['brier'])}, F3={fmt(f3['hb']['brier'] - f3['role_specific']['brier'])}; posterior residual SD mean F1={fmt(hi1.get('posterior_sd_residual_mean'))}, abstain share F1={fmt(hi1.get('abstain_share'), 4)}; clustered CIs and global BH/Holm in JSON.",
            f"3. **Coverage/guardrails:** historical NBA real-vig rows={ha.get('rows', 0):,} (2023-24..2025-26; zero F1/F2 gid overlap; Nov 28-29 excluded); F3 settled quote tickers={cov.get('settled_quote_tickers', 0):,}/{cov.get('settled_quote_et_dates', 0)} ET dates gate={cov.get('coverage_gate_15_dates_23k_legs')}; scored NBA prop F3 rows={cov.get('nba_prop_scored_rows', 0):,}/{cov.get('nba_prop_scored_dates', 0)} dates; translated_main_fair used=0; odds_hist SQLite mode=ro only; box stats lagged.",
            f"4. **ROI/abstention:** HB taker ROI F1={fmt(roi['F1'].get('roi'), 4)} (n={roi['F1'].get('n')}), F2={fmt(roi['F2'].get('roi'), 4)} (n={roi['F2'].get('n')}), F3 real-ask ROI={fmt(roi['F3'].get('roi'), 4)} (n={roi['F3'].get('n')}); abstain-gated F3 n={roi['F3'].get('hb_abstain_gated', {}).get('n')}; exact ceil fees; no maker-ROI claim.",
            f"5. **Artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`" + ("; non-winner raw preds removed per disk hygiene; no DB writes; no git commit/push." if result["artifacts"].get("preds_removed_for_hygiene") else f", `{STEM}_preds.csv`; no DB writes; no git commit/push."),
        ]
        with mf.open("a", encoding="utf-8") as fh:
            fh.write("\n".join(summary) + "\n")
        note("Appended 5-line summary to MASTER_FINDINGS.md")
    else:
        note("MASTER_FINDINGS.md already has FBQ-789 marker; append skipped")
    note(f"FBQ-789 finalize complete: verdict={verdict}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--finalize-json", default=None)
    ap.add_argument("--preds", default=None)
    args = ap.parse_args()
    if args.finalize_json:
        finalize_from_json(Path(args.finalize_json),
                           Path(args.preds) if args.preds else None)
    else:
        run_compute()


if __name__ == "__main__":
    main()
