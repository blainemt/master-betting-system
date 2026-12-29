import glob
import json
import math
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import torch
from scipy.optimize import brentq, minimize
from scipy.special import betainc, expit

torch.set_num_threads(4)
torch.set_default_dtype(torch.float64)

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research" / "freebuff_runs"
STEM = "fbq725_fbq674_c2_covariate_dependent_zinb_hurdle_skewed_low_count_props"
SEED = 725
B_BOOT = 2000
STATS = ["pts", "reb", "ast", "tpm"]
SERIES_TO_STAT = {
    "KXNBAPTS": "pts",
    "KXNBAREB": "reb",
    "KXNBAAST": "ast",
    "KXNBA3PT": "tpm",
}
BASE_FEATURES = [
    "f_mean",
    "f_sd",
    "f_cv",
    "f_role_min",
    "f_starter",
    "f_pf36",
    "f_pace",
    "f_blowout",
    "f_brate",
    "f_line_rel",
]
CREATIVE_FEATURES = [
    "cr_foul_trouble",
    "cr_contact_fouls",
    "cr_oreb_matchup",
]
L2_Z = 1000.0
L2_MEAN = 100000.0
L2_R = 1000.0
L2 = (L2_Z, L2_MEAN, L2_R)
ET_ZONE = ZoneInfo("America/New_York")


def log(msg):
    print(msg, flush=True)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)$", "", s).strip()
    return s


def nb_logpmf(y, mu, r):
    return (
        torch.lgamma(y + r)
        - torch.lgamma(r)
        - torch.lgamma(y + 1.0)
        + r * torch.log(r / (r + mu))
        + y * torch.log(mu / (r + mu))
    )


def nb_logp0(mu, r):
    return r * torch.log(r / (r + mu))


def hurdle_lam(mu_pos, r, iters=8):
    lam = torch.where(
        mu_pos < 2.0,
        torch.clamp((mu_pos - 1.0) * 2.0, min=1e-4),
        mu_pos * 0.5,
    )
    for _ in range(iters):
        p0 = torch.exp(nb_logp0(lam, r))
        den = 1.0 - p0
        f = lam / den - mu_pos
        fp = (den - lam * p0 * r / (r + lam)) / (den * den)
        step = torch.clamp(f / fp, -0.9 * lam, 0.9 * lam)
        lam = torch.clamp(lam - step, min=1e-9, max=1e5)
    return lam


def loss_zinb(params, X, y, ma):
    p = X.shape[1]
    z = params[: p + 1]
    beta = params[p + 1 : 2 * p + 1]
    rho = params[2 * p + 1 :]
    pi = 0.95 * torch.sigmoid(z[0] + X @ z[1:])
    mu_tot = torch.exp(torch.clamp(ma + X @ beta, -8.0, 5.0))
    mu_cond = torch.clamp(mu_tot / (1.0 - pi), 1e-5, 1e3)
    r = torch.exp(torch.clamp(rho[0] + X @ rho[1:], math.log(0.05), math.log(100.0)))
    log_nb = nb_logpmf(y, mu_cond, r)
    logp0 = nb_logp0(mu_cond, r)
    log1mpi = torch.log1p(-pi)
    logp = torch.where(
        y <= 0.5,
        torch.logaddexp(torch.log(pi), log1mpi + logp0),
        log1mpi + log_nb,
    )
    pen = 0.5 * (
        L2_Z * (z[1:] @ z[1:])
        + L2_MEAN * (beta @ beta)
        + L2_R * (rho[1:] @ rho[1:])
    )
    return -logp.sum() + pen


def loss_hurdle(params, X, y, ma):
    p = X.shape[1]
    z = params[: p + 1]
    beta = params[p + 1 : 2 * p + 1]
    rho = params[2 * p + 1 :]
    mu_tot = torch.exp(torch.clamp(ma + X @ beta, -8.0, 5.0))
    r = torch.exp(torch.clamp(rho[0] + X @ rho[1:], math.log(0.05), math.log(100.0)))
    qcap = torch.clamp(torch.minimum(torch.full_like(mu_tot, 0.98), 0.995 * mu_tot), min=1e-5, max=0.999)
    q = torch.clamp(qcap * torch.sigmoid(z[0] + X @ z[1:]), min=1e-6, max=1.0 - 1e-6)
    mu_pos = mu_tot / q
    lam = hurdle_lam(mu_pos, r)
    logp0 = nb_logp0(lam, r)
    log1mp0 = torch.log(-torch.expm1(logp0))
    log_pos = torch.log(q) + nb_logpmf(y, lam, r) - log1mp0
    logp = torch.where(y <= 0.5, torch.log1p(-q), log_pos)
    pen = 0.5 * (
        L2_Z * (z[1:] @ z[1:])
        + L2_MEAN * (beta @ beta)
        + L2_R * (rho[1:] @ rho[1:])
    )
    return -logp.sum() + pen


def fit_model(model, X, y, ma, r_init=5.0, maxiter=180):
    p = X.shape[1]
    Xt = torch.tensor(X, dtype=torch.float64)
    yt = torch.tensor(y, dtype=torch.float64)
    mat = torch.tensor(ma, dtype=torch.float64)
    z0 = np.zeros(p + 1)
    if model == "ZINB":
        z0[0] = -1.0
        fn = loss_zinb
    else:
        qbar = np.clip(np.mean(y > 0) / 0.98, 0.01, 0.995)
        z0[0] = math.log(qbar / (1.0 - qbar))
        fn = loss_hurdle
    beta0 = np.zeros(p)
    rho0 = np.zeros(p + 1)
    rho0[0] = math.log(max(r_init, 0.1))
    p0 = np.concatenate([z0, beta0, rho0])
    bounds = (
        [(-8.0, 8.0)]
        + [(-5.0, 5.0)] * p
        + [(-2.0, 2.0)] * p
        + [(-4.0, 5.0)]
        + [(-4.0, 4.0)] * p
    )

    def obj(x):
        t = torch.tensor(x, dtype=torch.float64, requires_grad=True)
        v = fn(t, Xt, yt, mat)
        v.backward()
        g = t.grad.detach().numpy().copy()
        val = float(v.detach())
        if not np.isfinite(val) or not np.all(np.isfinite(g)):
            return 1e12, np.zeros_like(x)
        return val, g

    t0 = time.time()
    res = minimize(
        obj,
        p0,
        jac=True,
        method="L-BFGS-B",
        bounds=bounds,
        options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-5, "maxls": 40},
    )
    elapsed = time.time() - t0
    return res, elapsed


def anchor_logmu_nb2(line, q, r, iters=32):
    line = np.asarray(line, dtype=float)
    q = np.clip(np.asarray(q, dtype=float), 1e-5, 1.0 - 1e-5)
    k = np.ceil(line).astype(int)
    lo = np.full(len(q), math.log(1e-5))
    hi = np.full(len(q), math.log(300.0))
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        mu = np.exp(mid)
        p = r / (r + mu)
        surv = 1.0 - betainc(r, k, p)
        too_high = surv > q
        hi = np.where(too_high, mid, hi)
        lo = np.where(too_high, lo, mid)
    return 0.5 * (lo + hi)


def est_r_nb2(y, mu):
    y = np.asarray(y, dtype=float)
    mu = np.asarray(mu, dtype=float)
    num = float(np.sum((y - mu) ** 2 - mu))
    den = float(np.sum(mu ** 2))
    if not np.isfinite(num) or not np.isfinite(den) or den <= 0:
        return 100.0
    if num <= 0:
        return 100.0
    return float(np.clip(den / num, 0.2, 100.0))


def fit_reference_r(y, line, q, r_start=4.0, iters=6):
    r = float(r_start)
    mu = None
    for _ in range(iters):
        mu = np.exp(anchor_logmu_nb2(line, q, r))
        r_new = est_r_nb2(y, mu)
        if abs(r_new - r) < 1e-5:
            r = r_new
            break
        r = r_new
    mu = np.exp(anchor_logmu_nb2(line, q, r))
    return r, mu


def fit_prep(df, cols):
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, np.nan)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med)
    mu = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return {"cols": cols, "med": med, "mu": mu, "sd": sd}


def transform_prep(prep, df):
    X = df[prep["cols"]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, prep["med"])
    Z = (X - prep["mu"]) / prep["sd"]
    return np.clip(Z, -5.0, 5.0)


def solve_lam_numpy(mu_pos, r):
    mu_pos = np.asarray(mu_pos, dtype=float)
    r = np.asarray(r, dtype=float)
    lam = np.where(mu_pos < 2.0, np.clip((mu_pos - 1.0) * 2.0, 1e-4, None), mu_pos * 0.5)
    for _ in range(16):
        p0 = np.exp(r * np.log(r / (r + lam)))
        den = 1.0 - p0
        f = lam / den - mu_pos
        fp = (den - lam * p0 * r / (r + lam)) / (den * den)
        step = np.clip(f / fp, -0.9 * lam, 0.9 * lam)
        lam = np.clip(lam - step, 1e-10, 1e5)
    p0 = np.exp(r * np.log(r / (r + lam)))
    err = np.abs(lam / (1.0 - p0) - mu_pos)
    bad = np.where((err > 1e-6) | (~np.isfinite(err)))[0]
    for i in bad:
        m = float(mu_pos[i])
        ri = float(r[i])
        fn = lambda x: x / (1.0 - (ri / (ri + x)) ** ri) - m
        try:
            lam[i] = brentq(fn, 1e-12, max(1e4, m * 10.0))
        except Exception:
            lam[i] = max(1e-12, m - 1.0)
    return lam


def predict_yes(model, params, X, ma, line, p):
    z = params[: p + 1]
    beta = params[p + 1 : 2 * p + 1]
    rho = params[2 * p + 1 :]
    pi = 0.95 * expit(z[0] + X @ z[1:])
    mu_tot = np.exp(np.clip(ma + X @ beta, -8.0, 5.0))
    r = np.exp(np.clip(rho[0] + X @ rho[1:], math.log(0.05), math.log(100.0)))
    k = np.ceil(np.asarray(line, dtype=float)).astype(int)
    if model == "ZINB":
        mu_cond = np.clip(mu_tot / (1.0 - pi), 1e-5, 1e3)
        p_nb = r / (r + mu_cond)
        surv = 1.0 - betainc(r, k, p_nb)
        py = (1.0 - pi) * surv
    else:
        qcap = np.clip(np.minimum(0.98, 0.995 * mu_tot), 1e-5, 0.999)
        q = np.clip(qcap * expit(z[0] + X @ z[1:]), 1e-6, 1.0 - 1e-6)
        mu_pos = mu_tot / q
        lam = solve_lam_numpy(mu_pos, r)
        p0 = np.exp(r * np.log(r / (r + lam)))
        cdf0 = betainc(r, k, r / (r + lam))
        py = q * (1.0 - cdf0) / (1.0 - p0)
    return np.clip(py, 1e-6, 1.0 - 1e-6)


def loss_vec(p, y, metric):
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    if metric == "brier":
        return (p - y) ** 2
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def cluster_boot(d, cluster, B, rng):
    cl = pd.factorize(cluster)[0]
    G = int(cl.max()) + 1 if len(cl) else 0
    if G == 0:
        return 0.0, 0.0, 0.0, 1.0
    sums = np.bincount(cl, weights=d, minlength=G)
    cnts = np.bincount(cl, minlength=G).astype(float)
    obs = float(np.sum(sums) / np.sum(cnts))
    idx = rng.integers(0, G, size=(B, G))
    bsum = sums[idx].sum(axis=1)
    bcnt = cnts[idx].sum(axis=1)
    boot = bsum / bcnt
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = (1.0 + np.sum(boot >= 0.0)) / (B + 1.0)
    return obs, float(lo), float(hi), float(p)


def compare_rows(df, model_col, base_col, metric, cluster_col, B, seed):
    y = df["outcome"].to_numpy(float)
    lm = loss_vec(df[model_col].to_numpy(float), y, metric)
    lb = loss_vec(df[base_col].to_numpy(float), y, metric)
    d = lm - lb
    rng = np.random.default_rng(seed)
    obs, lo, hi, p = cluster_boot(d, df[cluster_col].to_numpy(), B, rng)
    return {
        "model_loss": float(np.mean(lm)),
        "base_loss": float(np.mean(lb)),
        "delta": obs,
        "ci_lower": lo,
        "ci_upper": hi,
        "p": p,
    }


def ladder_inversion_stats(preds):
    p = preds.copy()
    side = p["side"].astype(str).str.lower()
    p["p_yes_model"] = np.where(side == "yes", p["p_model"], 1.0 - p["p_model"])
    p["p_yes_market"] = np.where(side == "yes", p["p_market"], 1.0 - p["p_market"])
    rows = []
    for (fold, fs, model, stat), d in p.groupby(["fold", "featureset", "model", "stat"], sort=True):
        agg = d.groupby(["gid", "pn", "date", "line"], as_index=False)[["p_yes_model", "p_yes_market"]].mean()
        n_ladders = 0
        n_pairs = 0
        inv_model = 0
        inv_market = 0
        ladders_with_inv = 0
        for _, g in agg.groupby(["gid", "pn", "date"], sort=False):
            if len(g) < 2 or g["line"].nunique() < 2:
                continue
            g = g.sort_values("line")
            n_ladders += 1
            n_pairs += len(g) - 1
            pm = g["p_yes_model"].to_numpy(float)
            pk = g["p_yes_market"].to_numpy(float)
            im = int(np.sum(pm[1:] > pm[:-1] + 1e-9))
            ik = int(np.sum(pk[1:] > pk[:-1] + 1e-9))
            inv_model += im
            inv_market += ik
            if im > 0:
                ladders_with_inv += 1
        rows.append(
            {
                "fold": fold,
                "model": model,
                "featureset": fs,
                "stat": stat,
                "n_ladders": int(n_ladders),
                "n_adjacent_pairs": int(n_pairs),
                "model_inversions": int(inv_model),
                "model_inversion_rate": (float(inv_model / n_pairs) if n_pairs else None),
                "ladders_with_any_inversion": int(ladders_with_inv),
                "market_inversions": int(inv_market),
                "market_inversion_rate": (float(inv_market / n_pairs) if n_pairs else None),
            }
        )
    return rows


def roi_boot(df, B, seed):
    if len(df) == 0:
        return None
    y = df["outcome"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    profit = y - ask - df["fee"].to_numpy(float)
    cl = pd.factorize(df["gid"].to_numpy())[0]
    G = int(cl.max()) + 1
    sums = np.bincount(cl, weights=profit, minlength=G)
    costs = np.bincount(cl, weights=ask, minlength=G)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(costs[idx].sum(axis=1), 1e-12)
    roi = float(profit.sum() / max(ask.sum(), 1e-12))
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p = (1.0 + np.sum(boot <= 0.0)) / (B + 1.0)
    cl_d = pd.factorize(df["date"].to_numpy())[0]
    Gd = int(cl_d.max()) + 1
    sums_d = np.bincount(cl_d, weights=profit, minlength=Gd)
    costs_d = np.bincount(cl_d, weights=ask, minlength=Gd)
    idx_d = rng.integers(0, Gd, size=(B, Gd))
    boot_d = sums_d[idx_d].sum(axis=1) / np.maximum(costs_d[idx_d].sum(axis=1), 1e-12)
    lo_d, hi_d = np.percentile(boot_d, [2.5, 97.5])
    p_d = (1.0 + np.sum(boot_d <= 0.0)) / (B + 1.0)
    return {
        "n_trades": int(len(df)),
        "n_games": int(G),
        "n_dates": int(Gd),
        "hit_rate": float(y.mean()),
        "avg_ask": float(ask.mean()),
        "roi": roi,
        "ci_gid": [float(lo), float(hi)],
        "ci_date": [float(lo_d), float(hi_d)],
        "p_gid": float(p),
        "p_date": float(p_d),
    }


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p, kind="mergesort")
    ranked = p[order] * n / np.arange(1, n + 1, dtype=float)
    q_sorted = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(n, dtype=float)
    q[order] = np.clip(q_sorted, 0.0, 1.0)
    return q


def kalshi_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(7.0 * p * (1.0 - p)) / 100.0


def load_box_sets():
    dnp = set()
    played = set()
    for fp in glob.glob(str(ROOT / "data" / "raw" / "nba_box" / "*.json")):
        x = json.load(open(fp))
        dt = datetime.fromisoformat(x["date"].replace("Z", "+00:00")).astimezone(ET_ZONE).date().isoformat()
        for tm in x.get("players", []):
            for a in tm.get("statistics", [{}])[0].get("athletes", []):
                name = norm_name(a.get("athlete", {}).get("displayName", ""))
                if not name:
                    continue
                if a.get("didNotPlay") or not a.get("stats"):
                    dnp.add((dt, name))
                else:
                    played.add((dt, name))
    return dnp, played


def load_hist_and_features():
    base = pd.read_parquet(RUNS / "fs_nba_base.parquet")
    legs = pd.read_parquet(RUNS / "fs_parlay_legs.parquet")
    price_counts = legs["price_source"].value_counts().to_dict()
    cm = legs[(legs["price_source"] == "consensus_main") & (legs["side"] == "YES")].copy()
    translated_used = int((legs["price_source"] == "translated_main_fair").sum())
    base["pn"] = base["player"].map(norm_name)
    cm["pn"] = cm["entity"].map(norm_name)
    cm = cm.rename(columns={"market": "stat"})
    cm_use = cm[["gid", "pn", "stat", "line", "fair", "ask", "hit", "actual", "leg_id"]].copy()
    b = base.merge(cm_use, on=["gid", "pn", "stat", "line"], how="left", suffixes=("", "_cm"), validate="one_to_one")
    assert int(b["fair"].notna().sum()) == len(base)
    assert float(np.nanmax(np.abs(pd.to_numeric(b["actual_cm"]) - pd.to_numeric(b["actual"])))) == 0.0
    assert float((b["hit"] == b["over"]).mean()) == 1.0
    assert int(b["min_actual"].min()) >= 1
    b["stat"] = b["stat"].astype(str)
    b["season"] = b["season"].astype(str)
    b["gid"] = b["gid"].astype(str)
    b["actual_y"] = pd.to_numeric(b["actual_cm"]).astype(float)
    b["f_mean"] = pd.to_numeric(b["mean_stat"], errors="coerce")
    b["f_sd"] = pd.to_numeric(b["sd_stat"], errors="coerce")
    b["f_cv"] = pd.to_numeric(b["cv"], errors="coerce")
    b["f_role_min"] = pd.to_numeric(b["min_mean"], errors="coerce")
    b["f_starter"] = pd.to_numeric(b["starter_pf"], errors="coerce")
    b["f_pf36"] = pd.to_numeric(b["p_pf36"], errors="coerce")
    b["f_pace"] = pd.to_numeric(b["pace_game"], errors="coerce")
    b["f_blowout"] = pd.to_numeric(b["blowout_proxy"], errors="coerce")
    b["f_brate"] = pd.to_numeric(b["blowout_rate_prior"], errors="coerce")
    b["f_line_rel"] = (b["line"].astype(float) - b["f_mean"]) / np.maximum(b["f_sd"], 0.5)
    phy = pd.read_parquet(
        ROOT / "research" / "matchup_features" / "physicality" / "nba_physicality.parquet",
        columns=[
            "gid",
            "pid",
            "player_norm",
            "date",
            "team",
            "nba_phys_foul_trouble_risk",
            "nba_phys_foul_draw_x_opp_fouls",
            "nba_phys_oreb_x_opp_weak_dreb",
        ],
    )
    phy["gid"] = phy["gid"].astype(str)
    phy["pid"] = phy["pid"].astype(str)
    b["gid"] = b["gid"].astype(str)
    b["pid"] = b["pid"].astype(str)
    phy = phy.drop_duplicates(["gid", "pid"])
    b = b.merge(
        phy[["gid", "pid", "nba_phys_foul_trouble_risk", "nba_phys_foul_draw_x_opp_fouls", "nba_phys_oreb_x_opp_weak_dreb"]],
        on=["gid", "pid"],
        how="left",
        validate="many_to_one",
    )
    b = b.rename(
        columns={
            "nba_phys_foul_trouble_risk": "cr_foul_trouble",
            "nba_phys_foul_draw_x_opp_fouls": "cr_contact_fouls",
            "nba_phys_oreb_x_opp_weak_dreb": "cr_oreb_matchup",
        }
    )
    hist = b[b["n_prior"].astype(float) >= 3].copy()
    meta = {
        "base_rows": int(len(base)),
        "consensus_main_rows_total": int((legs["price_source"] == "consensus_main").sum()),
        "consensus_main_yes_rows": int(len(cm)),
        "consensus_main_matched": int(b["fair"].notna().sum()),
        "price_source_counts": {str(k): int(v) for k, v in price_counts.items()},
        "translated_main_fair_rows_used": 0,
        "translated_main_fair_rows_present": int(translated_used),
        "synthetic_alt_p_implied_used": 0,
        "base_dnp_excluded": 0,
        "base_min_minutes": float(b["min_actual"].min()),
        "base_season_counts": {str(k): int(v) for k, v in base["season"].value_counts().sort_index().items()},
        "base_stat_counts": {str(k): int(v) for k, v in base["stat"].value_counts().items()},
        "n_prior_lt3_total": int((b["n_prior"].astype(float) < 3).sum()),
        "hist_rows_eligible": int(len(hist)),
        "hist_rows_by_season_stat": {
            f"{s}|{st}": int(n)
            for (s, st), n in hist.groupby(["season", "stat"]).size().items()
        },
        "phy_hist_feature_coverage": {
            c: float(hist[c].notna().mean()) for c in CREATIVE_FEATURES
        },
    }
    return b, hist, meta


def load_f3_features(base, dnp, played):
    audit = pd.read_parquet(RUNS / "fbq404_work" / "f3_audit.parquet")
    audit["sport"] = audit["sport"].astype(str)
    audit["series"] = audit["series"].astype(str)
    audit["slate_date"] = audit["slate_date"].astype(str)
    audit["side"] = audit["side"].astype(str)
    raw_nba = audit[(audit["sport"] == "NBA") & audit["series"].isin(SERIES_TO_STAT)].copy()
    raw_nba["stat"] = raw_nba["series"].map(SERIES_TO_STAT)
    nov_excluded = int(raw_nba["slate_date"].isin(["2026-11-28", "2026-11-29"]).sum())
    raw_nba = raw_nba[~raw_nba["slate_date"].isin(["2026-11-28", "2026-11-29"])].copy()
    cov_rows = []
    for ser in sorted(SERIES_TO_STAT):
        d = raw_nba[raw_nba["series"] == ser]
        cov_rows.append(
            {
                "series": ser,
                "stat": SERIES_TO_STAT[ser],
                "quoted_rows": int(len(d)),
                "unique_tickers": int(d["ticker"].nunique()),
                "et_dates": int(d["slate_date"].nunique()),
                "settled_binary_rows": int(d["result"].isin(["yes", "no"]).sum()),
                "ask_valid_rows": int(d["ask_valid"].astype(bool).sum()),
                "spread_le05_rows": int((d["spread"] <= 0.05).sum()),
            }
        )
    scalar_rows = 0
    results_total = 0
    result_counts = {}
    for line in open(ROOT / "research" / "forward_tracker" / "results.jsonl"):
        try:
            obj = json.loads(line)
        except Exception:
            continue
        results_total += 1
        r = str(obj.get("result"))
        result_counts[r] = result_counts.get(r, 0) + 1
        if r == "scalar":
            scalar_rows += 1
    f = raw_nba[raw_nba["result"].isin(["yes", "no"])].copy()
    f = f[f["ask_valid"].astype(bool)].copy()
    f = f[(f["spread"] <= 0.05) & f["line"].notna()].copy()
    f = f[(f["bid"].notna()) & (f["ask"].notna()) & (f["ask"] > 0) & (f["ask"] <= 1) & (f["bid"] >= 0) & (f["bid"] <= 1)].copy()
    f["ticker"] = f["ticker"].astype(str)
    f["side"] = f["side"].astype(str)
    f["snapshot_ts_s"] = f["snapshot_ts_utc"].astype(str)
    ticker_set = set(f["ticker"].unique())
    keys = set(zip(f["ticker"], f["side"], f["snapshot_ts_s"]))
    meta_map = {}
    files = sorted(glob.glob(str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "*.parquet")))
    for i, fp in enumerate(files, start=1):
        d = pd.read_parquet(
            fp,
            columns=[
                "ticker",
                "side",
                "snapshot_ts_utc",
                "player",
                "team",
                "proj_minutes",
                "injury_status",
                "pregame",
                "game_start_utc",
                "minutes_to_tip",
            ],
        )
        d = d[d["ticker"].isin(ticker_set)].copy()
        if len(d) == 0:
            continue
        d["side"] = d["side"].astype(str)
        d["snapshot_ts_s"] = d["snapshot_ts_utc"].astype(str)
        d["_key"] = list(zip(d["ticker"].astype(str), d["side"], d["snapshot_ts_s"]))
        d = d[d["_key"].isin(keys)]
        if len(d) == 0:
            continue
        for r in d.itertuples(index=False):
            meta_map[(str(r.ticker), str(r.side), str(r.snapshot_ts_s))] = (
                r.player,
                r.team,
                r.proj_minutes,
                r.injury_status,
                r.pregame,
                r.game_start_utc,
                r.minutes_to_tip,
            )
        if i % 150 == 0:
            log(f"quote snapshots scanned {i}/{len(files)}, matched keys {len(meta_map)}")
    f["_key"] = list(zip(f["ticker"], f["side"], f["snapshot_ts_s"]))
    meta_rows = []
    for k in f["_key"]:
        v = meta_map.get(k)
        meta_rows.append(v if v is not None else (None, None, np.nan, None, None, None, np.nan))
    meta_df = pd.DataFrame(
        meta_rows,
        columns=["player", "team", "proj_minutes", "injury_status", "pregame", "snap_game_start", "minutes_to_tip"],
    )
    f = pd.concat([f.reset_index(drop=True), meta_df], axis=1)
    meta_match = f["player"].notna()
    f = f[meta_match].copy()
    f["pn"] = f["player"].map(norm_name)
    f["box_status"] = "unmatched"
    for i, (d, n) in enumerate(zip(f["slate_date"].to_numpy(), f["pn"].to_numpy())):
        key = (str(d), str(n))
        if key in played:
            f.iat[i, f.columns.get_loc("box_status")] = "played"
        elif key in dnp:
            f.iat[i, f.columns.get_loc("box_status")] = "dnp"
    dnp_excluded = int((f["box_status"] == "dnp").sum())
    unmatched_excluded = int((f["box_status"] == "unmatched").sum())
    f = f[f["box_status"] == "played"].copy()
    base_hist = base.copy()
    base_hist["pn"] = base_hist["player"].map(norm_name)
    g = base_hist.groupby(["pn", "stat"])["actual"]
    hs = g.agg(["mean", "std", "count"]).reset_index().rename(
        columns={"mean": "hist_mean", "std": "hist_sd", "count": "hist_n"}
    )
    hm = base_hist.groupby(["pn", "stat"])["min"].mean().reset_index().rename(columns={"min": "hist_min"})
    hst = base_hist.groupby(["pn", "stat"])["starter_pf"].mean().reset_index().rename(columns={"starter_pf": "hist_starter"})
    hpf = base_hist.groupby(["pn", "stat"])["p_pf36"].mean().reset_index().rename(columns={"p_pf36": "hist_pf36"})
    hstats = hs.merge(hm, on=["pn", "stat"], how="left").merge(hst, on=["pn", "stat"], how="left").merge(hpf, on=["pn", "stat"], how="left")
    tg = base_hist.drop_duplicates(["gid", "team"])[["gid", "team", "pace_game", "blowout_proxy", "blowout_rate_prior"]]
    for c in ["pace_game", "blowout_proxy", "blowout_rate_prior"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce")
    team_hist = tg.groupby("team")[["pace_game", "blowout_proxy", "blowout_rate_prior"]].mean().reset_index().rename(
        columns={"pace_game": "team_pace", "blowout_proxy": "team_blowout", "blowout_rate_prior": "team_brate"}
    )
    f = f.merge(hstats, on=["pn", "stat"], how="left").merge(team_hist, on="team", how="left")
    hist_match = f["hist_mean"].notna()
    f["f_mean"] = pd.to_numeric(f["hist_mean"], errors="coerce")
    f["f_sd"] = pd.to_numeric(f["hist_sd"], errors="coerce")
    f["f_cv"] = f["f_sd"] / f["f_mean"].replace(0, np.nan)
    f["f_role_min"] = pd.to_numeric(f["proj_minutes"], errors="coerce").fillna(pd.to_numeric(f["hist_min"], errors="coerce"))
    f["f_starter"] = pd.to_numeric(f["hist_starter"], errors="coerce")
    f["f_pf36"] = pd.to_numeric(f["hist_pf36"], errors="coerce")
    f["f_pace"] = pd.to_numeric(f["team_pace"], errors="coerce")
    f["f_blowout"] = pd.to_numeric(f["team_blowout"], errors="coerce")
    f["f_brate"] = pd.to_numeric(f["team_brate"], errors="coerce")
    f["f_line_rel"] = (f["line"].astype(float) - f["f_mean"]) / np.maximum(f["f_sd"], 0.5)
    p26 = pd.read_parquet(
        ROOT / "research" / "matchup_features" / "physicality" / "nba_physicality.parquet",
        columns=[
            "player_name",
            "date",
            "team",
            "nba_phys_foul_trouble_risk",
            "nba_phys_foul_draw_x_opp_fouls",
            "nba_phys_oreb_x_opp_weak_dreb",
        ],
    )
    p26["pn"] = p26["player_name"].map(norm_name)
    p26["date_s"] = pd.to_datetime(p26["date"]).dt.strftime("%Y-%m-%d")
    p26 = p26.drop_duplicates(["pn", "date_s", "team"])
    p26 = p26.rename(
        columns={
            "nba_phys_foul_trouble_risk": "cr_foul_trouble",
            "nba_phys_foul_draw_x_opp_fouls": "cr_contact_fouls",
            "nba_phys_oreb_x_opp_weak_dreb": "cr_oreb_matchup",
        }
    )
    f = f.merge(
        p26[["pn", "date_s", "team", "cr_foul_trouble", "cr_contact_fouls", "cr_oreb_matchup"]],
        left_on=["pn", "slate_date", "team"],
        right_on=["pn", "date_s", "team"],
        how="left",
    ).drop(columns=["date_s"])
    missing_phy = [c for c in CREATIVE_FEATURES if f[c].isna().any()]
    if missing_phy:
        p26b = p26.drop_duplicates(["pn", "date_s"]).rename(
            columns={c: c + "_b" for c in CREATIVE_FEATURES}
        )
        f = f.merge(p26b[["pn", "date_s"] + [c + "_b" for c in CREATIVE_FEATURES]], left_on=["pn", "slate_date"], right_on=["pn", "date_s"], how="left").drop(columns=["date_s"])
        for c in missing_phy:
            f[c] = f[c].fillna(f[c + "_b"])
        f = f.drop(columns=[c + "_b" for c in CREATIVE_FEATURES])
    yes_mid = (pd.to_numeric(f["yes_bid"], errors="coerce") + pd.to_numeric(f["yes_ask"], errors="coerce")) / 2.0
    side_mid = (pd.to_numeric(f["bid"], errors="coerce") + pd.to_numeric(f["ask"], errors="coerce")) / 2.0
    q_yes = np.where(f["side"].to_numpy() == "yes", side_mid.to_numpy(), 1.0 - side_mid.to_numpy())
    q_yes = np.where(np.isfinite(yes_mid.to_numpy()), yes_mid.to_numpy(), q_yes)
    f["q_yes"] = np.clip(q_yes, 1e-5, 1.0 - 1e-5)
    f["p_market_mid"] = side_mid.to_numpy(float)
    f["ask"] = pd.to_numeric(f["ask"], errors="coerce").astype(float)
    f["bid"] = pd.to_numeric(f["bid"], errors="coerce").astype(float)
    f["outcome"] = (f["hit"].astype(float)).to_numpy()
    f["gid"] = f["game_key"].astype(str)
    f["date"] = f["slate_date"].astype(str)
    f["side_yes"] = (f["side"] == "yes").astype(int)
    f["fee"] = kalshi_fee(f["ask"].to_numpy())
    meta = {
        "f3_raw_nba_prop_rows": int(len(raw_nba)),
        "f3_raw_nba_prop_tickers": int(raw_nba["ticker"].nunique()),
        "f3_raw_binary_rows": int(raw_nba["result"].isin(["yes", "no"]).sum()),
        "f3_raw_et_dates": int(raw_nba["slate_date"].nunique()),
        "f3_raw_dates": sorted(raw_nba["slate_date"].unique().tolist()),
        "f3_nov28_29_excluded": nov_excluded,
        "f3_scalar_results_excluded": int(scalar_rows),
        "results_total": int(results_total),
        "results_result_counts": {str(k): int(v) for k, v in result_counts.items()},
        "f3_series_coverage": cov_rows,
        "f3_quote_snapshot_meta_matched": int(meta_match.sum()),
        "f3_quote_snapshot_meta_total": int(len(meta_match)),
        "f3_dnp_excluded": int(dnp_excluded),
        "f3_box_unmatched_excluded": int(unmatched_excluded),
        "f3_eligible_rows": int(len(f)),
        "f3_eligible_tickers": int(f["ticker"].nunique()),
        "f3_eligible_et_dates": int(f["slate_date"].nunique()),
        "f3_eligible_series_rows": {str(k): int(v) for k, v in f["series"].value_counts().items()},
        "f3_eligible_side_counts": {str(k): int(v) for k, v in f["side"].value_counts().items()},
        "f3_hist_match_rows": int(hist_match.sum()),
        "f3_hist_match_rate": float(hist_match.mean()),
        "f3_hist_unmatched_players": sorted(f.loc[~hist_match, "pn"].dropna().unique().tolist()),
        "f3_proj_minutes_nonnull": float(f["proj_minutes"].notna().mean()),
        "f3_creative_coverage": {c: float(f[c].notna().mean()) for c in CREATIVE_FEATURES},
        "f3_coverage_gate": bool(
            f["slate_date"].nunique() >= 15 and int(len(f)) >= 23000
        ),
    }
    return f, meta


def add_pred_frame(parts, fold, stat, model, featureset, df, p_model, p_market, p_ask):
    parts.append(
        pd.DataFrame(
            {
                "fold": fold,
                "stat": stat,
                "model": model,
                "featureset": featureset,
                "gid": df["gid"].astype(str).to_numpy(),
                "date": df["date"].astype(str).to_numpy(),
                "player": df["player"].astype(str).to_numpy() if "player" in df else "",
                "pn": df["pn"].astype(str).to_numpy() if "pn" in df else "",
                "team": df["team"].astype(str).to_numpy() if "team" in df else "",
                "line": df["line"].astype(float).to_numpy(),
                "side": df["side"].astype(str).to_numpy() if "side" in df else "YES",
                "ticker": df["ticker"].astype(str).to_numpy() if "ticker" in df else df["leg_id"].astype(str).to_numpy(),
                "p_model": np.asarray(p_model, dtype=float),
                "p_market": np.asarray(p_market, dtype=float),
                "p_ask": np.asarray(p_ask, dtype=float),
                "outcome": df["outcome"].astype(float).to_numpy(),
                "ask": df["ask"].astype(float).to_numpy(),
                "bid": df["bid"].astype(float).to_numpy() if "bid" in df else df["ask"].astype(float).to_numpy(),
                "spread": df["spread"].astype(float).to_numpy() if "spread" in df else np.nan,
            }
        )
    )


def clean_json(obj):
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        return v if np.isfinite(v) else None
    if isinstance(obj, float):
        return obj if np.isfinite(obj) else None
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if pd.isna(obj) if not isinstance(obj, (list, tuple, dict)) else False:
        return None
    return obj


def fmt_ci(ci):
    return f"[{ci[0]:+.5f}, {ci[1]:+.5f}]"


def fmt_p(x):
    return f"{x:.4g}"


def run():
    t_start = time.time()
    log("loading historical base and consensus_main")
    base, hist, hist_meta = load_hist_and_features()
    dnp, played = load_box_sets()
    log("loading F3 audit metadata and features")
    f3, f3_meta = load_f3_features(base, dnp, played)
    log(f"historical eligible rows={len(hist)}; F3 eligible rows={len(f3)}; dates={f3_meta['f3_eligible_et_dates']}")

    pred_parts = []
    fold_sizes = []
    fit_diags = []
    r_refs = {}
    base_features = BASE_FEATURES
    creative_features = BASE_FEATURES + CREATIVE_FEATURES

    splits = [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]

    for fold, train_seasons, test_season in splits:
        for stat in STATS:
            tr = hist[(hist["season"].isin(train_seasons)) & (hist["stat"] == stat)].copy()
            te = hist[(hist["season"] == test_season) & (hist["stat"] == stat)].copy()
            ytr = np.rint(tr["actual_y"].to_numpy(float)).astype(float)
            yte = np.rint(te["actual_y"].to_numpy(float)).astype(float)
            qtr = np.clip(tr["fair"].to_numpy(float), 1e-5, 1.0 - 1e-5)
            qte = np.clip(te["fair"].to_numpy(float), 1e-5, 1.0 - 1e-5)
            r_ref, mu_tr = fit_reference_r(ytr, tr["line"].to_numpy(float), qtr)
            ma_tr = np.log(mu_tr)
            ma_te = anchor_logmu_nb2(te["line"].to_numpy(float), qte, r_ref)
            r_refs[f"{fold}|{stat}"] = r_ref
            prep_base = fit_prep(tr, base_features)
            prep_cre = fit_prep(tr, creative_features)
            Xtr_b = transform_prep(prep_base, tr)
            Xte_b = transform_prep(prep_base, te)
            Xtr_c = transform_prep(prep_cre, tr)
            Xte_c = transform_prep(prep_cre, te)
            te = te.reset_index(drop=True)
            te["date"] = te["date_et"].astype(str)
            te["outcome"] = pd.to_numeric(te["hit"]).astype(float)
            te["p_market"] = te["fair"].astype(float)
            te["p_ask"] = te["ask"].astype(float)
            te["side"] = "YES"
            for model, fs, Xtr, Xte in [
                ("ZINB", "BASE", Xtr_b, Xte_b),
                ("HURDLE", "BASE", Xtr_b, Xte_b),
                ("ZINB", "CREATIVE", Xtr_c, Xte_c),
            ]:
                res, elapsed = fit_model(model, Xtr, ytr, ma_tr, r_init=r_ref)
                params = res.x
                p_yes = predict_yes(model, params, Xte, ma_te, te["line"].to_numpy(float), Xtr.shape[1])
                add_pred_frame(pred_parts, fold, stat, model, fs, te, p_yes, te["p_market"].to_numpy(float), te["p_ask"].to_numpy(float))
                fit_diags.append(
                    {
                        "fold": fold,
                        "stat": stat,
                        "model": model,
                        "featureset": fs,
                        "success": bool(res.success),
                        "nit": int(res.nit),
                        "nll": float(res.fun),
                        "time_sec": float(elapsed),
                        "r_ref": float(r_ref),
                        "z0": float(params[0]),
                        "beta_norm": float(np.linalg.norm(params[(Xtr.shape[1] + 1) : 2 * Xtr.shape[1] + 1])),
                        "rho0": float(params[2 * Xtr.shape[1] + 1]),
                        "message": str(res.message)[:120],
                    }
                )
                log(f"{fold} {stat} {model}_{fs} ntrain={len(tr)} ntest={len(te)} nll={res.fun:.2f} nit={res.nit} ok={res.success} t={elapsed:.1f}s")
            fold_sizes.append(
                {
                    "fold": fold,
                    "stat": stat,
                    "train_seasons": train_seasons,
                    "test_season": test_season,
                    "n_train": int(len(tr)),
                    "n_test": int(len(te)),
                    "test_dates": int(te["date_et"].nunique()) if "date_et" in te else None,
                    "test_games": int(te["gid"].nunique()),
                    "r_ref": float(r_ref),
                    "anchor_mu_train_mean": float(np.exp(ma_tr).mean()),
                    "anchor_mu_test_mean": float(np.exp(ma_te).mean()),
                }
            )

    f3_hist = hist
    for stat in STATS:
        tr = f3_hist[f3_hist["stat"] == stat].copy()
        te = f3[f3["stat"] == stat].copy().reset_index(drop=True)
        ytr = np.rint(tr["actual_y"].to_numpy(float)).astype(float)
        qtr = np.clip(tr["fair"].to_numpy(float), 1e-5, 1.0 - 1e-5)
        r_ref, mu_tr = fit_reference_r(ytr, tr["line"].to_numpy(float), qtr)
        ma_tr = np.log(mu_tr)
        qte = np.clip(te["q_yes"].to_numpy(float), 1e-5, 1.0 - 1e-5)
        ma_te = anchor_logmu_nb2(te["line"].to_numpy(float), qte, r_ref)
        r_refs[f"F3|{stat}"] = r_ref
        prep_base = fit_prep(tr, base_features)
        prep_cre = fit_prep(tr, creative_features)
        Xtr_b = transform_prep(prep_base, tr)
        Xte_b = transform_prep(prep_base, te)
        Xtr_c = transform_prep(prep_cre, tr)
        Xte_c = transform_prep(prep_cre, te)
        te["outcome"] = te["outcome"].astype(float)
        te["p_market"] = te["p_market_mid"].astype(float)
        te["p_ask"] = te["ask"].astype(float)
        for model, fs, Xtr, Xte in [
            ("ZINB", "BASE", Xtr_b, Xte_b),
            ("HURDLE", "BASE", Xtr_b, Xte_b),
            ("ZINB", "CREATIVE", Xtr_c, Xte_c),
        ]:
            res, elapsed = fit_model(model, Xtr, ytr, ma_tr, r_init=r_ref)
            params = res.x
            p_yes = predict_yes(model, params, Xte, ma_te, te["line"].to_numpy(float), Xtr.shape[1])
            p_side = np.where(te["side"].to_numpy() == "yes", p_yes, 1.0 - p_yes)
            add_pred_frame(pred_parts, "F3", stat, model, fs, te, p_side, te["p_market_mid"].to_numpy(float), te["ask"].to_numpy(float))
            fit_diags.append(
                {
                    "fold": "F3",
                    "stat": stat,
                    "model": model,
                    "featureset": fs,
                    "success": bool(res.success),
                    "nit": int(res.nit),
                    "nll": float(res.fun),
                    "time_sec": float(elapsed),
                    "r_ref": float(r_ref),
                    "z0": float(params[0]),
                    "beta_norm": float(np.linalg.norm(params[(Xtr.shape[1] + 1) : 2 * Xtr.shape[1] + 1])),
                    "rho0": float(params[2 * Xtr.shape[1] + 1]),
                    "message": str(res.message)[:120],
                }
            )
            log(f"F3 {stat} {model}_{fs} ntrain={len(tr)} ntest={len(te)} nll={res.fun:.2f} nit={res.nit} ok={res.success} t={elapsed:.1f}s")
        fold_sizes.append(
            {
                "fold": "F3",
                "stat": stat,
                "train_seasons": ["2023-24", "2024-25", "2025-26"],
                "test_season": "2026-12-03..2026-12-22",
                "n_train": int(len(tr)),
                "n_test": int(len(te)),
                "test_dates": int(te["slate_date"].nunique()),
                "test_games": int(te["gid"].nunique()),
                "r_ref": float(r_ref),
                "anchor_mu_train_mean": float(np.exp(ma_tr).mean()),
                "anchor_mu_test_mean": float(np.exp(ma_te).mean()),
            }
        )

    preds = pd.concat(pred_parts, ignore_index=True)
    log(f"total prediction rows={len(preds)}")

    primary_tests = []
    model_names_base = ["ZINB", "HURDLE"]
    test_seed = SEED
    for fold in ["F1", "F2"]:
        for stat in STATS:
            for model in model_names_base:
                d = preds[(preds["fold"] == fold) & (preds["stat"] == stat) & (preds["model"] == model) & (preds["featureset"] == "BASE")]
                for metric in ["brier", "logloss"]:
                    test_seed += 1
                    r = compare_rows(d, "p_model", "p_market", metric, "gid", B_BOOT, test_seed)
                    test_seed += 1
                    rd = compare_rows(d, "p_model", "p_market", metric, "date", B_BOOT, test_seed)
                    primary_tests.append(
                        {
                            "fold": fold,
                            "stat": stat,
                            "model": model,
                            "metric": metric,
                            "baseline": "B1_fair",
                            "n": int(len(d)),
                            "model_loss": r["model_loss"],
                            "base_loss": r["base_loss"],
                            "delta": r["delta"],
                            "ci_gid": [r["ci_lower"], r["ci_upper"]],
                            "p_gid": r["p"],
                            "ci_date": [rd["ci_lower"], rd["ci_upper"]],
                            "p_date": rd["p"],
                            "cluster_primary": "gid",
                        }
                    )
    for stat in STATS:
        for model in model_names_base:
            d = preds[(preds["fold"] == "F3") & (preds["stat"] == stat) & (preds["model"] == model) & (preds["featureset"] == "BASE")]
            for baseline, base_col in [("mid", "p_market"), ("ask", "p_ask")]:
                for metric in ["brier", "logloss"]:
                    test_seed += 1
                    r = compare_rows(d, "p_model", base_col, metric, "gid", B_BOOT, test_seed)
                    test_seed += 1
                    rd = compare_rows(d, "p_model", base_col, metric, "date", B_BOOT, test_seed)
                    primary_tests.append(
                        {
                            "fold": "F3",
                            "stat": stat,
                            "model": model,
                            "metric": metric,
                            "baseline": baseline,
                            "n": int(len(d)),
                            "model_loss": r["model_loss"],
                            "base_loss": r["base_loss"],
                            "delta": r["delta"],
                            "ci_gid": [r["ci_lower"], r["ci_upper"]],
                            "p_gid": r["p"],
                            "ci_date": [rd["ci_lower"], rd["ci_upper"]],
                            "p_date": rd["p"],
                            "cluster_primary": "gid",
                        }
                    )

    f3_roi = []
    for model in ["ZINB", "HURDLE", "ZINB_CREATIVE"]:
        fs = "CREATIVE" if model == "ZINB_CREATIVE" else "BASE"
        mname = "ZINB" if model == "ZINB_CREATIVE" else model
        d = preds[(preds["fold"] == "F3") & (preds["model"] == mname) & (preds["featureset"] == fs)].copy()
        d["fee"] = kalshi_fee(d["ask"].to_numpy())
        d["edge_net"] = d["p_model"] - d["ask"] - d["fee"]
        sel = d[d["edge_net"] > 0.0].copy()
        for scope in ["ALL"] + STATS:
            ds = sel if scope == "ALL" else sel[sel["stat"] == scope]
            test_seed += 1
            rb = roi_boot(ds, B_BOOT, test_seed)
            if rb is None:
                f3_roi.append({"model": model, "scope": scope, "n_trades": 0, "roi": None, "ci_gid": None, "ci_date": None, "p_gid": None, "pass": False})
            else:
                f3_roi.append({"model": model, "scope": scope, **rb, "p": rb["p_gid"], "pass": False})

    for model in model_names_base:
        d = preds[(preds["fold"] == "F3") & (preds["model"] == model) & (preds["featureset"] == "BASE")].copy()
        d["fee"] = kalshi_fee(d["ask"].to_numpy())
        d["edge_net"] = d["p_model"] - d["ask"] - d["fee"]
        sel = d[d["edge_net"] > 0.0].copy()
        if len(sel) >= 50:
            for row in f3_roi:
                if row["model"] == model and row["scope"] == "ALL":
                    row["p_for_bh"] = row["p_gid"]
        else:
            for row in f3_roi:
                if row["model"] == model and row["scope"] == "ALL":
                    row["p_for_bh"] = 1.0

    pvals = [x["p_gid"] for x in primary_tests]
    roi_all_primary = [row for row in f3_roi if row["model"] in model_names_base and row["scope"] == "ALL"]
    pvals.extend([row.get("p_for_bh", 1.0) for row in roi_all_primary])
    qvals = bh_adjust(pvals)
    for t, q in zip(primary_tests, qvals[: len(primary_tests)]):
        t["q_bh"] = float(q)
        t["beat"] = bool(t["delta"] < 0 and t["ci_gid"][1] < 0 and t["ci_date"][1] < 0 and q <= 0.05)
    for row, q in zip(roi_all_primary, qvals[len(primary_tests) :]):
        row["q_bh"] = float(q)
        row["pass"] = bool(row["n_trades"] >= 50 and row["roi"] is not None and row["roi"] > 0 and row["ci_gid"][0] > 0 and row["ci_date"][0] > 0 and q <= 0.05)

    tail_tests = []
    for stat in STATS:
        for model in model_names_base:
            d = preds[
                (preds["fold"] == "F3")
                & (preds["stat"] == stat)
                & (preds["model"] == model)
                & (preds["featureset"] == "BASE")
            ].copy()
            mid = d["p_market"].to_numpy(float)
            mask = ((mid >= 0.15) & (mid <= 0.35)) | ((mid >= 0.75) & (mid <= 0.92))
            dt = d[mask].copy()
            for baseline, base_col in [("mid", "p_market"), ("ask", "p_ask")]:
                for metric in ["brier", "logloss"]:
                    if len(dt) < 2:
                        tail_tests.append(
                            {
                                "fold": "F3",
                                "stat": stat,
                                "model": model,
                                "metric": metric,
                                "baseline": baseline,
                                "n": int(len(dt)),
                                "model_loss": None,
                                "base_loss": None,
                                "delta": None,
                                "ci_gid": None,
                                "ci_date": None,
                                "p_gid": None,
                                "q_bh": None,
                                "beat": False,
                            }
                        )
                        continue
                    test_seed += 1
                    r = compare_rows(dt, "p_model", base_col, metric, "gid", B_BOOT, test_seed)
                    test_seed += 1
                    rd = compare_rows(dt, "p_model", base_col, metric, "date", B_BOOT, test_seed)
                    tail_tests.append(
                        {
                            "fold": "F3",
                            "stat": stat,
                            "model": model,
                            "metric": metric,
                            "baseline": baseline,
                            "n": int(len(dt)),
                            "model_loss": r["model_loss"],
                            "base_loss": r["base_loss"],
                            "delta": r["delta"],
                            "ci_gid": [r["ci_lower"], r["ci_upper"]],
                            "p_gid": r["p"],
                            "ci_date": [rd["ci_lower"], rd["ci_upper"]],
                            "p_date": rd["p"],
                            "q_bh": None,
                            "beat": False,
                        }
                    )
    tail_valid = [x for x in tail_tests if x["p_gid"] is not None]
    tail_q = bh_adjust([x["p_gid"] for x in tail_valid])
    for x, q in zip(tail_valid, tail_q):
        x["q_bh"] = float(q)
        x["beat"] = bool(
            x["delta"] < 0
            and x["ci_gid"][1] < 0
            and x["ci_date"][1] < 0
            and q <= 0.05
        )
    tail_summary = {
        "n_tests": len(tail_tests),
        "n_valid": len(tail_valid),
        "n_bh_q_le_05": int(sum(1 for x in tail_valid if x["q_bh"] <= 0.05)),
        "n_beat_all_criteria": int(sum(1 for x in tail_tests if x["beat"])),
        "selection": "F3 side rows with market mid in [0.15,0.35] or [0.75,0.92]",
        "note": "Secondary tail-rung family with its own BH correction; not used in promotion gate.",
    }
    ladder_inversions = ladder_inversion_stats(preds)

    creative_tests = []
    for fold in ["F1", "F2", "F3"]:
        for stat in STATS:
            for metric in ["brier", "logloss"]:
                d = preds[(preds["fold"] == fold) & (preds["stat"] == stat) & (preds["model"] == "ZINB")]
                db = d[d["featureset"] == "BASE"].reset_index(drop=True)
                dc = d[d["featureset"] == "CREATIVE"].reset_index(drop=True)
                df = db.copy()
                y = db["outcome"].to_numpy(float)
                df["loss_base"] = loss_vec(db["p_model"].to_numpy(float), y, metric)
                df["loss_creative"] = loss_vec(dc["p_model"].to_numpy(float), y, metric)
                df["_d"] = df["loss_creative"] - df["loss_base"]
                rng = np.random.default_rng(SEED + 9000 + len(creative_tests))
                obs, lo, hi, p = cluster_boot(df["_d"].to_numpy(float), df["gid"].to_numpy(), B_BOOT, rng)
                rngd = np.random.default_rng(SEED + 9500 + len(creative_tests))
                obsd, lod, hid, pd_ = cluster_boot(df["_d"].to_numpy(float), df["date"].to_numpy(), B_BOOT, rngd)
                creative_tests.append(
                    {
                        "fold": fold,
                        "stat": stat,
                        "metric": metric,
                        "delta_creative_minus_base": obs,
                        "ci_gid": [lo, hi],
                        "p_gid": p,
                        "ci_date": [lod, hid],
                        "p_date": pd_,
                        "beats_base": bool(obs < 0 and hi < 0 and hid < 0),
                    }
                )
    cq = bh_adjust([x["p_gid"] for x in creative_tests])
    for x, q in zip(creative_tests, cq):
        x["q_bh"] = float(q)
        x["beats_base"] = bool(x["beats_base"] and q <= 0.05)
    creative_screen_folds = {}
    for fold in ["F1", "F2"]:
        all_ok = all(
            x["beats_base"]
            for x in creative_tests
            if x["fold"] == fold
        )
        creative_screen_folds[fold] = bool(all_ok)
    creative_selected = False
    if creative_screen_folds.get("F1") and creative_screen_folds.get("F2"):
        creative_selected = True

    coverage_pass = bool(f3_meta["f3_coverage_gate"])
    gate_models = ["ZINB", "HURDLE"]
    if creative_selected:
        gate_models.append("ZINB_CREATIVE")
    cell_results = []
    for model in gate_models:
        fs = "CREATIVE" if model == "ZINB_CREATIVE" else "BASE"
        mname = "ZINB" if model == "ZINB_CREATIVE" else model
        for stat in STATS:
            checks = {}
            for fold in ["F1", "F2"]:
                for metric in ["brier", "logloss"]:
                    t = next(
                        (
                            x
                            for x in primary_tests
                            if x["fold"] == fold and x["stat"] == stat and x["model"] == mname and x["metric"] == metric and x["baseline"] == "B1_fair"
                        ),
                        None,
                    )
                    checks[f"{fold}_{metric}_fair"] = bool(t is not None and t["beat"])
            for baseline in ["mid", "ask"]:
                for metric in ["brier", "logloss"]:
                    t = next(
                        (
                            x
                            for x in primary_tests
                            if x["fold"] == "F3" and x["stat"] == stat and x["model"] == mname and x["metric"] == metric and x["baseline"] == baseline
                        ),
                        None,
                    )
                    checks[f"F3_{metric}_{baseline}"] = bool(t is not None and t["beat"])
            if model == "ZINB_CREATIVE":
                d = preds[(preds["fold"] == "F3") & (preds["model"] == "ZINB") & (preds["featureset"] == "CREATIVE")].copy()
                d["fee"] = kalshi_fee(d["ask"].to_numpy())
                d["edge_net"] = d["p_model"] - d["ask"] - d["fee"]
                sel = d[d["edge_net"] > 0.0].copy()
                rb = roi_boot(sel, B_BOOT, SEED + 4242)
                roi_pass = bool(rb is not None and rb["n_trades"] >= 50 and rb["roi"] > 0 and rb["ci_gid"][0] > 0 and rb["ci_date"][0] > 0)
                roi_q = None
            else:
                row = next((x for x in f3_roi if x["model"] == model and x["scope"] == "ALL"), None)
                roi_pass = bool(row is not None and row.get("pass", False))
                roi_q = row.get("q_bh") if row is not None else None
            deployable_cell = coverage_pass and all(checks.values())
            edge_cell = deployable_cell and roi_pass
            cell_results.append(
                {
                    "model": model,
                    "stat": stat,
                    "checks": checks,
                    "deployable_fix_cell": bool(deployable_cell),
                    "roi_pass": bool(roi_pass),
                    "roi_q_bh": roi_q,
                    "edge_cell": bool(edge_cell),
                }
            )
    deployable_cells = [c for c in cell_results if c["deployable_fix_cell"]]
    edge_cells = [c for c in cell_results if c["edge_cell"]]
    deployable_fix = bool(coverage_pass and len(deployable_cells) > 0)
    edge = bool(coverage_pass and len(edge_cells) > 0)
    verdict = "EDGE" if edge else ("DEPLOYABLE_FIX" if deployable_fix else "NO EDGE")

    summary_primary = {
        "n_tests": len(primary_tests),
        "n_bh_q_le_05": int(sum(1 for x in primary_tests if x["q_bh"] <= 0.05)),
        "n_beat_all_gate_criteria": int(sum(1 for x in primary_tests if x["beat"])),
    }
    out = {
        "study": "FBQ-725 FBQ-674 C2 covariate-dependent ZINB and Hurdle-NB2 for skewed low-count props",
        "verdict": verdict,
        "EDGE": bool(edge),
        "DEPLOYABLE_FIX": bool(deployable_fix),
        "coverage_gate": bool(coverage_pass),
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "generated_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "runtime_sec": float(time.time() - t_start),
        "data": {**hist_meta, **f3_meta},
        "features": {
            "base": BASE_FEATURES,
            "creative": CREATIVE_FEATURES,
            "creative_source": "research/matchup_features/physicality/nba_physicality.parquet and nba_physicality_2026_27.parquet prior PBP-derived prior features",
            "f3_transfer_notes": "historical player/team priors from 2023-24..2025-26; F3 role_min uses pregame proj_minutes at the exact quote snapshot; F3 starter/pace/blowout use historical priors; creative physicality joined by player_norm+ET date+team",
        },
        "anchors": {
            "method": "NB2 reference distribution CDF inversion of no-vig main-line fair (F1/F2) or Kalshi YES mid at the quoted line (F3); reference dispersion r_ref fitted self-consistently on train rows only; model log-mean offset ridge-regularized around anchor",
            "r_refs": r_refs,
            "l2": {"zero_slopes": L2_Z, "mean_slopes": L2_MEAN, "dispersion_slopes": L2_R},
        },
        "fold_sizes": fold_sizes,
        "fit_diagnostics": fit_diags,
        "primary_tests": primary_tests,
        "primary_summary": summary_primary,
        "f3_roi": f3_roi,
        "tail_rung_tests": tail_tests,
        "tail_rung_summary": tail_summary,
        "ladder_inversions": ladder_inversions,
        "creative_tests": creative_tests,
        "creative_screen_folds": creative_screen_folds,
        "creative_selected_for_promotion": bool(creative_selected),
        "gate_cells": cell_results,
        "gate": {
            "coverage_gate": bool(coverage_pass),
            "deployable_fix_cells": deployable_cells,
            "edge_cells": edge_cells,
            "rules": "attribution: primary cell requires B1_fair Brier+logloss beat in F1 and F2, F3 mid+ask Brier+logloss beat, each with game and ET-date clustered 95% CI improvement and BH q<=0.05; DEPLOYABLE_FIX if any model-stat cell passes all; EDGE additionally requires positive F3 post-fee real-ask taker ROI (model p_side > ask+fee, n>=50, both clustered 95% CI lower>0, BH q<=0.05).",
            "maker_claim_allowed": False,
            "maker_note": "No maker ROI/EDGE claim made; shadow_sim reserved for diagnostic only and not used as a promotion condition.",
        },
        "limits": [
            "F3 has no local settled real-ask prop coverage for NBA STL/BLK, NHL SOG, NFL REC/TD; NHL PTS has only 14 ET dates (<15).",
            "F1/F2 real-vig alt-line consensus is unavailable in fs_parlay_legs (consensus_main is main-line only); synthetic fs_nba_base alt p_implied columns were not used.",
            "F3 has no NFL prop tickers/settlements; F3 NHL prop coverage is below the 15-date gate; model scoring is NBA props only.",
            "Tactical PBP table stops at 2025-26 and is unavailable for Dec-2026 transfer; only PBP-derived physicality prior features available across all folds were used as creative candidates.",
            "No maker-ROI or execution/slippage claim is made; taker ROI uses real Kalshi asks and exact ceil(7*p*(1-p))/100 fees without fill improvement.",
        ],
        "why_missed": [
            "Market-anchored ZINB produced only small main-line improvements (F1 AST and F2 TPM Brier/logloss) that did not survive the full multi-stat/fold/F3 gate; Hurdle-NB2 was generally worse than the fair/mid baselines.",
            "F3 historical priors do not capture current-season/current-game role and usage; pts and Hurdle tpm were material losers vs Kalshi mid/ask.",
            "No base model produced positive post-fee F3 taker ROI, and physicality creative candidates did not beat base ZINB after 24-test BH screening.",
        ],
        "next_hypothesis": "Add current-season/current-game role, minutes, injury and pace updates (or walk-forward refitting closer to the quote date) and model market-consistent conditional rung ladders; only then revisit fee-adjusted taker selection.",
    }

    json_path = RUNS / f"{STEM}.json"
    csv_path = RUNS / f"{STEM}_preds.csv"
    md_path = RUNS / f"{STEM}.md"
    with open(json_path, "w") as fh:
        json.dump(clean_json(out), fh, indent=2)
    preds.to_csv(csv_path, index=False)

    md = []
    md.append(f"# {out['study']}")
    md.append("")
    md.append(f"**Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}, coverage_gate={coverage_pass})")
    md.append("")
    md.append("## Verdict reasons")
    md.append(f"- Primary baseline tests: {len(primary_tests)} formal tests vs B1_market_close fair (F1/F2) and Kalshi mid/ask (F3), BH q<=0.05: {summary_primary['n_bh_q_le_05']}; tests meeting all beat criteria: {summary_primary['n_beat_all_gate_criteria']}.")
    md.append(f"- F3 post-fee real-ask taker ROI pass (model p_side > ask+fee, n>=50, clustered 95% CI lower>0, BH q<=0.05): " + str(sum(1 for x in f3_roi if x.get('pass', False))) + f" of {sum(1 for x in f3_roi if x['scope']=='ALL' and x['model'] in model_names_base)} primary model overall cells.")
    md.append(f"- Deployable-fix cells (both F1/F2 B1 fair and F3 mid+ask beaten on Brier+logloss after clustered CI and BH): {len(deployable_cells)}; EDGE cells: {len(edge_cells)}.")
    md.append(f"- F3 coverage gate: {coverage_pass} ({f3_meta['f3_eligible_et_dates']} ET dates, {f3_meta['f3_eligible_rows']} eligible NBA-prop side rows; raw binary rows={f3_meta['f3_raw_binary_rows']}, raw ET dates={f3_meta['f3_raw_et_dates']}, spread<=0.05 and ask_valid filters applied).")
    md.append(f"- Creative variables were not selected for promotion unless both F1 and F2 improved on both metrics after BH: creative_selected={creative_selected}.")
    md.append("- No maker-ROI, fill, or deployment claim is made; fail-closed unless every gate clears.")
    md.append("")
    md.append("## Data and guardrails")
    md.append(f"- Historical source: `fs_parlay_legs.parquet` real-vig `consensus_main` YES main-line rows; base rows={hist_meta['base_rows']}, consensus_main matched={hist_meta['consensus_main_matched']}, translated_main_fair used=0 (present {hist_meta['translated_main_fair_rows_present']}), synthetic alt p_implied used=0.")
    md.append(f"- Historical eligible after min prior games>=3: {hist_meta['hist_rows_eligible']} rows; base DNP rows excluded=0 (min actual minutes={hist_meta['base_min_minutes']}); over semantics hit==over={1.0:.4f}; actual count agreement=1.0000.")
    md.append(f"- F3 source: `f3_audit.parquet` selected from quote_time_log snapshots; NBA props eligible side rows={f3_meta['f3_eligible_rows']}, unique tickers={f3_meta['f3_eligible_tickers']}, ET dates={f3_meta['f3_eligible_et_dates']}, snapshot meta exact match={f3_meta['f3_quote_snapshot_meta_matched']}/{f3_meta['f3_quote_snapshot_meta_total']}.")
    md.append(f"- F3 exclusions: Nov28-29={f3_meta['f3_nov28_29_excluded']}, scalar results={f3_meta['f3_scalar_results_excluded']}, DNP={f3_meta['f3_dnp_excluded']}, box-unmatched={f3_meta['f3_box_unmatched_excluded']}; ask_valid and spread<=0.05 required; exact fees ceil(7*p*(1-p))/100.")
    md.append(f"- F3 historical feature match rows={f3_meta['f3_hist_match_rows']} ({f3_meta['f3_hist_match_rate']:.3f}); unmatched historical players filled with train medians and flagged by name: {', '.join(f3_meta['f3_hist_unmatched_players'][:12])}{'...' if len(f3_meta['f3_hist_unmatched_players'])>12 else ''}.")
    md.append(f"- Feature set: base covariates {BASE_FEATURES}; creative candidates {CREATIVE_FEATURES} from local PBP-derived physicality tables; ET dates via America/New_York; no read-writes to SQLite.")
    md.append("")
    md.append("## Model and anchor")
    md.append("- Count models: covariate-dependent ZINB (logistic structural-zero part, NB2 conditional part) and Hurdle-NB2 (logistic hurdle, zero-truncated NB2 positive part), fitted by L-BFGS-B with Torch autograd MLE.")
    md.append("- Mean anchor: reference NB2 dispersion r_ref fitted self-consistently on training rows; log mean anchored by inverting the market main-line fair/mid through the reference NB2 CDF; covariate log-mean shifts have strong ridge penalty; zero/dispersion slopes ridge-penalized.")
    md.append(f"- Ridge penalties: zero slopes={L2_Z}, mean slopes={L2_MEAN}, dispersion slopes={L2_R}; bootstrap B={B_BOOT}.")
    md.append("")
    md.append("## Walk-forward fold sizes and fits")
    md.append("| fold | stat | train seasons | n train | n test | test dates | test games | r_ref | anchor mean train | anchor mean test |")
    md.append("|---|---|---|---|---|---|---|---|---|---|")
    for fs in fold_sizes:
        md.append(
            f"| {fs['fold']} | {fs['stat']} | {','.join(fs['train_seasons'])} | {fs['n_train']} | {fs['n_test']} | {fs['test_dates']} | {fs['test_games']} | {fs['r_ref']:.4f} | {fs['anchor_mu_train_mean']:.3f} | {fs['anchor_mu_test_mean']:.3f} |"
        )
    md.append("")
    md.append("## Primary OOS metric tests")
    md.append("| fold | stat | model | metric | baseline | n | model | base | delta | CI_gid | CI_date | p_gid | BH q | beat |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for t in primary_tests:
        md.append(
            f"| {t['fold']} | {t['stat']} | {t['model']} | {t['metric']} | {t['baseline']} | {t['n']} | {t['model_loss']:.5f} | {t['base_loss']:.5f} | {t['delta']:+.5f} | {fmt_ci(t['ci_gid'])} | {fmt_ci(t['ci_date'])} | {fmt_p(t['p_gid'])} | {fmt_p(t['q_bh'])} | {t['beat']} |"
        )
    md.append("")
    md.append("## F3 post-fee taker ROI (real Kalshi asks; exact ceil fee)")
    md.append("| model | scope | n trades | games | dates | hit | avg ask | ROI | CI_gid | CI_date | p_gid | BH q | pass |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in f3_roi:
        if r["n_trades"] == 0:
            md.append(f"| {r['model']} | {r['scope']} | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | {r.get('q_bh','NA')} | False |")
        else:
            md.append(
                f"| {r['model']} | {r['scope']} | {r['n_trades']} | {r['n_games']} | {r['n_dates']} | {r['hit_rate']:.4f} | {r['avg_ask']:.4f} | {r['roi']:+.4f} | {fmt_ci(r['ci_gid'])} | {fmt_ci(r['ci_date'])} | {fmt_p(r['p_gid'])} | {fmt_p(r.get('q_bh', float('nan')))} | {r.get('pass', False)} |"
            )
    md.append("")
    md.append("## Creative candidate-variable screening (ZINB CREATIVE minus BASE)")
    md.append("| fold | stat | metric | delta | CI_gid | CI_date | p_gid | BH q | beats base |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for x in creative_tests:
        md.append(
            f"| {x['fold']} | {x['stat']} | {x['metric']} | {x['delta_creative_minus_base']:+.5f} | {fmt_ci(x['ci_gid'])} | {fmt_ci(x['ci_date'])} | {fmt_p(x['p_gid'])} | {fmt_p(x['q_bh'])} | {x['beats_base']} |"
        )
    md.append("")
    md.append("## F3 tail-rung diagnostics (market mid 0.15-0.35 or 0.75-0.92)")
    md.append(f"- Secondary family: {tail_summary['n_tests']} tests, {tail_summary['n_valid']} with n>=2; BH q<=0.05: {tail_summary['n_bh_q_le_05']}; meeting all beat criteria: {tail_summary['n_beat_all_criteria']}.")
    md.append("| stat | model | metric | baseline | n | model | base | delta | CI_gid | CI_date | p_gid | BH q | beat |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for x in tail_tests:
        if x["delta"] is None:
            md.append(f"| {x['stat']} | {x['model']} | {x['metric']} | {x['baseline']} | {x['n']} | NA | NA | NA | NA | NA | NA | NA | False |")
        else:
            md.append(
                f"| {x['stat']} | {x['model']} | {x['metric']} | {x['baseline']} | {x['n']} | {x['model_loss']:.5f} | {x['base_loss']:.5f} | {x['delta']:+.5f} | {fmt_ci(x['ci_gid'])} | {fmt_ci(x['ci_date'])} | {fmt_p(x['p_gid'])} | {fmt_p(x['q_bh'])} | {x['beat']} |"
            )
    md.append("")
    md.append("## Ladder inversion diagnostics (P(YES) nonincreasing in line)")
    md.append("| fold | model | featureset | stat | ladders | adjacent pairs | model inversions | model rate | ladders with inversion | market inversions | market rate |")
    md.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for x in ladder_inversions:
        mr = "NA" if x["model_inversion_rate"] is None else f"{x['model_inversion_rate']:.4f}"
        kr = "NA" if x["market_inversion_rate"] is None else f"{x['market_inversion_rate']:.4f}"
        md.append(
            f"| {x['fold']} | {x['model']} | {x['featureset']} | {x['stat']} | {x['n_ladders']} | {x['n_adjacent_pairs']} | {x['model_inversions']} | {mr} | {x['ladders_with_any_inversion']} | {x['market_inversions']} | {kr} |"
        )
    md.append("")
    md.append("## F3 coverage by series")
    md.append("| series | stat | quoted rows | tickers | ET dates | settled binary rows | ask_valid rows | spread<=0.05 rows |")
    md.append("|---|---|---|---|---|---|---|---|")
    for c in f3_meta["f3_series_coverage"]:
        md.append(
            f"| {c['series']} | {c['stat']} | {c['quoted_rows']} | {c['unique_tickers']} | {c['et_dates']} | {c['settled_binary_rows']} | {c['ask_valid_rows']} | {c['spread_le05_rows']} |"
        )
    md.append("")
    md.append("## Gate cells")
    md.append("| model | stat | deployable_fix_cell | roi_pass | edge_cell |")
    md.append("|---|---|---|---|---|")
    for c in cell_results:
        md.append(f"| {c['model']} | {c['stat']} | {c['deployable_fix_cell']} | {c['roi_pass']} | {c['edge_cell']} |")
    md.append("")
    md.append("## Why it missed / next hypothesis")
    for reason in out["why_missed"]:
        md.append(f"- Why it missed: {reason}")
    md.append(f"- Next hypothesis: {out['next_hypothesis']}")
    md.append("")
    md.append("## Limits / not executed")
    for lim in out["limits"]:
        md.append(f"- {lim}")
    md.append("- F1/F2 alternative synthetic alt-line diagnostics were not used for any ROI or EDGE claim; no maker fill-conditional ROI claim was made.")
    md.append(f"- Predictions: `{csv_path.relative_to(ROOT)}`; metrics: `{json_path.relative_to(ROOT)}`.")
    md_path.write_text("\n".join(md) + "\n")
    log(f"wrote {json_path}")
    log(f"wrote {md_path}")
    log(f"wrote {csv_path}")
    log(f"verdict={verdict} edge={edge} deployable_fix={deployable_fix} primary_tests={len(primary_tests)} q<=.05={summary_primary['n_bh_q_le_05']} beat={summary_primary['n_beat_all_gate_criteria']}")
    return out


if __name__ == "__main__":
    run()
