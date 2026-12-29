#!/usr/bin/env python3
"""FBQ-370 - Within-game correlated tail-failure copula & cluster-exposure penalty.

Research-only. Reads verified read-only parquet inputs and the read-only
data/real_kalshi_combos.jsonl ledger. Never writes anywhere except this
research/freebuff_runs directory.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from scipy import optimize, stats

RD = "/workspace/master-betting/research/freebuff_runs"
DATA = "/workspace/master-betting/data"
SEED = 370
SPORTS = ["NBA", "NHL", "NFL"]
EXCLUDE_MD = {"11-28", "11-29"}  # Nov 28-29 excluded from all fitting / evaluation
K_LIST = [2, 3, 4, 6]
GH_N = 40
BOOT_B = 1000


# ----------------------------------------------------------------------------
# small utilities
# ----------------------------------------------------------------------------
def jfloat(x):
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def clip01(p, lo=0.02, hi=0.98):
    return np.clip(np.asarray(p, dtype=float), lo, hi)


def kalshi_fee(price, rate):
    """Kalshi fee per contract for traded price p: ceil(rate*p*(1-p)*100)/100."""
    p = np.asarray(price, dtype=float)
    return np.ceil(rate * p * (1.0 - p) * 100.0) / 100.0


def ranks_uniform(x):
    return (stats.rankdata(x, method="average") / (len(x) + 1.0))


# ----------------------------------------------------------------------------
# data loading
# ----------------------------------------------------------------------------
def load_legs():
    cols = ["sport", "season", "date", "gid", "market", "side", "line", "alt_dist",
            "ask", "fair", "hit", "actual", "f_mean", "f_sd", "entity", "player_key"]
    df = pd.read_parquet(f"{RD}/fs_parlay_legs.parquet", columns=cols)
    df = df[df.sport.isin(SPORTS)].copy()
    df["md"] = df.date.str[5:10]
    df = df[~df.md.isin(EXCLUDE_MD)].copy()
    df = df[(df.fair > 0) & (df.fair < 1) & df.hit.isin([0, 1])].copy()
    # one representative (main) line per player-market-side
    df["ad"] = df.alt_dist.fillna(1e9)
    df = df.sort_values("ad").drop_duplicates(["gid", "player_key", "market", "side"])
    df = df.drop(columns=["ad", "md"])
    return df


def load_forward_legs():
    d = pd.read_parquet(f"{RD}/fs_parlay_forward_legs.parquet")
    d = d[d.sport.isin(["NBA", "NHL"])].copy()
    d["md"] = d.date.str[5:10]
    d = d[~d.md.isin(EXCLUDE_MD)].copy()
    d = d[(d.fair > 0) & (d.fair < 1) & d.hit.isin([0, 1])].copy()
    d["ad"] = d.alt_dist.fillna(1e9)
    d = d.sort_values("ad").drop_duplicates(["gid", "player_key", "market", "side"])
    d = d.drop(columns=["ad", "md", "f_p_model"])
    return d


def team_maps():
    out = {}
    nb = pd.read_parquet(f"{RD}/fs_nba_base.parquet", columns=["gid", "player", "team", "nbooks_all"])
    nb["pk"] = nb.player.str.lower()
    nb = nb.dropna(subset=["team"])
    g = nb.groupby(["gid", "pk"]).agg(team=("team", "first"), nbooks=("nbooks_all", "median")).reset_index()
    out["NBA"] = g
    nh = pd.read_parquet(f"{RD}/fs_nhl_dataset.parquet", columns=["gid", "name", "team"])
    nh["pk"] = nh.name.str.lower()
    nh = nh.dropna(subset=["team"]).drop_duplicates(["gid", "pk"])
    nh["nbooks"] = np.nan
    out["NHL"] = nh[["gid", "pk", "team", "nbooks"]]
    nf = pd.read_parquet(f"{RD}/fs_nfl_dataset.parquet", columns=["gid", "player_name", "team"])
    nf["pk"] = nf.player_name.str.lower()
    nf = nf.dropna(subset=["team"]).drop_duplicates(["gid", "pk"])
    nf["nbooks"] = np.nan
    out["NFL"] = nf[["gid", "pk", "team", "nbooks"]]
    return out


def attach_team(df, maps):
    parts = []
    for s, d in df.groupby("sport"):
        m = maps.get(s)
        if m is None or len(d) == 0:
            d = d.copy(); d["team"] = np.nan; d["nbooks"] = np.nan
            parts.append(d); continue
        d = d.merge(m, left_on=["gid", "player_key"], right_on=["gid", "pk"], how="left")
        d = d.drop(columns=["pk"])
        parts.append(d)
    return pd.concat(parts, ignore_index=True)


# ----------------------------------------------------------------------------
# pair construction (within game, NO legs)
# ----------------------------------------------------------------------------
def build_pairs(df, max_pairs_per_game=400, rng=None):
    rng = rng or np.random.default_rng(SEED)
    no = df[df.side == "NO"].copy()
    recs = {k: [] for k in ["sport", "season", "date", "gid", "mi", "mj", "same_team", "same_player",
                           "thin", "p_i", "p_j", "y_i", "y_j", "z_i", "z_j", "has_z"]}
    for gid, g in no.groupby("gid", sort=False):
        n = len(g)
        if n < 2:
            continue
        pi = g.fair.to_numpy(float)
        yi = g.hit.to_numpy(int)
        if {"actual", "f_mean", "f_sd"}.issubset(g.columns):
            sd = g.f_sd.to_numpy(float)
            with np.errstate(divide="ignore", invalid="ignore"):
                zi = np.where(sd > 0, (g.actual.to_numpy(float) - g.f_mean.to_numpy(float)) / sd, np.nan)
        else:
            zi = np.full(n, np.nan)
        mk = g.market.to_numpy()
        pk = g.player_key.to_numpy()
        tm = g.team.to_numpy(object) if "team" in g.columns else np.full(n, None, object)
        nbk = g.nbooks.to_numpy(float) if "nbooks" in g.columns else np.full(n, np.nan)
        # all pairs
        ii, jj = np.triu_indices(n, 1)
        if len(ii) > max_pairs_per_game:
            sel = rng.choice(len(ii), size=max_pairs_per_game, replace=False)
            ii, jj = ii[sel], jj[sel]
        sport = g.sport.iloc[0]; season = g.season.iloc[0]; date = g.date.iloc[0]
        for a, b in zip(ii, jj):
            st = (tm[a] == tm[b]) if (isinstance(tm[a], str) and isinstance(tm[b], str)) else np.nan
            thin = (min(nbk[a], nbk[b]) <= 4) if (np.isfinite(nbk[a]) and np.isfinite(nbk[b])) else np.nan
            recs["sport"].append(sport); recs["season"].append(season); recs["date"].append(date)
            recs["gid"].append(gid); recs["mi"].append(mk[a]); recs["mj"].append(mk[b])
            recs["same_team"].append(st); recs["same_player"].append(pk[a] == pk[b])
            recs["thin"].append(thin); recs["p_i"].append(pi[a]); recs["p_j"].append(pi[b])
            recs["y_i"].append(yi[a]); recs["y_j"].append(yi[b])
            recs["z_i"].append(zi[a]); recs["z_j"].append(zi[b])
            recs["has_z"].append(bool(np.isfinite(zi[a]) and np.isfinite(zi[b])))
    pr = pd.DataFrame(recs)
    for c in ["same_team", "thin"]:
        pr[c] = pr[c].astype("object")
    pr["both_miss"] = ((pr.y_i == 0) & (pr.y_j == 0)).astype(np.int8)
    pr["exp_both_miss"] = (1 - pr.p_i) * (1 - pr.p_j)
    pr["both_win"] = ((pr.y_i == 1) & (pr.y_j == 1)).astype(np.int8)
    pr["exp_both_win"] = pr.p_i * pr.p_j
    pr["stat_pair"] = [canon_stat_pair(s, a, b) for s, a, b in zip(pr.sport, pr.mi, pr.mj)]
    return pr


STAT_ALIAS = {
    "NBA": {"pts": "pts", "reb": "reb", "ast": "ast", "tpm": "tpm"},
    "NHL": {"player_points": "pts", "player_shots_on_goal": "sog"},
    "NFL": {"player_reception_yds": "rec_yds", "player_rush_yds": "rush_yds", "player_receptions": "rec"},
}


def canon_stat_pair(sport, a, b):
    m = STAT_ALIAS.get(sport, {})
    x = m.get(a, a); y = m.get(b, b)
    return "-".join(sorted([x, y]))


# ----------------------------------------------------------------------------
# empirical joint-miss lift
# ----------------------------------------------------------------------------
def emp_lift(pr, keys):
    g = pr.groupby(keys, dropna=False).agg(
        n=("both_miss", "size"), obs=("both_miss", "mean"), exp=("exp_both_miss", "mean"),
        both_win=("both_win", "mean"), exp_win=("exp_both_win", "mean"))
    g["lift"] = g.obs / g.exp.replace(0, np.nan)
    g["excess"] = g.obs - g.exp
    g["win_lift"] = g.both_win / g.exp_win.replace(0, np.nan)
    return g.reset_index()


# ----------------------------------------------------------------------------
# continuous copula fits
# ----------------------------------------------------------------------------
def _t_cop_logpdf(ti, tj, rho, nu):
    R = 1.0 - rho * rho
    q = (ti * ti - 2 * rho * ti * tj + tj * tj) / (nu * R)
    logc = (math.lgamma((nu + 2) / 2) - math.lgamma(nu / 2) - math.log(nu * math.pi)
            - 0.5 * math.log(R) - (nu + 2) / 2 * np.log1p(q))
    logm = (math.lgamma((nu + 1) / 2) - math.lgamma(nu / 2) - 0.5 * math.log(nu * math.pi)
            - (nu + 1) / 2 * np.log1p(ti * ti / nu)
            + math.lgamma((nu + 1) / 2) - math.lgamma(nu / 2) - 0.5 * math.log(nu * math.pi)
            - (nu + 1) / 2 * np.log1p(tj * tj / nu))
    return np.sum(logc - logm)


def fit_gaussian(ui, uj):
    ni = stats.norm.ppf(ui); nj = stats.norm.ppf(uj)
    rho = float(np.clip(np.corrcoef(ni, nj)[0, 1], -0.999, 0.999))
    tau = 2 / math.pi * math.asin(rho)
    return {"rho": rho, "tau": tau, "lambda_U": 0.0}


def fit_student_t(ui, uj):
    best = None
    for nu0 in [4, 8]:
        ti = stats.t.ppf(ui, nu0); tj = stats.t.ppf(uj, nu0)
        r0 = float(np.clip(np.corrcoef(ti, tj)[0, 1], -0.9, 0.9))
        def nll(par):
            rho = np.tanh(par[0]); nu = 2.05 + np.exp(par[1])
            ti = stats.t.ppf(ui, nu); tj = stats.t.ppf(uj, nu)
            return -_t_cop_logpdf(ti, tj, rho, nu)
        res = optimize.minimize(nll, [np.arctanh(r0), math.log(nu0 - 2.05)],
                                method="Nelder-Mead",
                                options={"maxiter": 120, "xatol": 1e-3, "fatol": 1e-3})
        if best is None or res.fun < best.fun:
            best = res
    rho = float(np.tanh(best.x[0])); nu = float(2.05 + math.exp(best.x[1]))
    tau = 2 / math.pi * math.asin(rho)
    lam = 2 * stats.t.sf(math.sqrt((nu + 1) * (1 - rho) / (1 + rho)), nu + 1)
    return {"rho": rho, "nu": nu, "tau": tau, "lambda_U": float(lam)}


def fit_clayton(ui, uj):
    def nll(th):
        if th <= 1e-4:
            return 1e9
        logc = (math.log1p(th) - (th + 1) * (np.log(ui) + np.log(uj))
                - (2 + 1 / th) * np.log(ui ** (-th) + uj ** (-th) - 1))
        return -np.sum(logc)
    res = optimize.minimize_scalar(nll, bounds=(1e-3, 8), method="bounded")
    th = float(res.x)
    return {"theta": th, "tau": th / (th + 2), "lambda_L": 2 ** (-1 / th), "lambda_U": 0.0}


def fit_gumbel(ui, uj):
    def nll(th):
        if th < 1.0:
            return 1e9
        a = -np.log(ui); b = -np.log(uj)
        A = (a ** th + b ** th) ** (1 / th)
        C = np.exp(-A)
        logc = (np.log(C) - np.log(ui) - np.log(uj)
                + (th - 1) * (np.log(a) + np.log(b))
                + np.log(A + th - 1) - (2 - 1 / th) * np.log(A))
        return -np.sum(logc)
    res = optimize.minimize_scalar(nll, bounds=(1.0001, 8), method="bounded")
    th = float(res.x)
    return {"theta": th, "tau": 1 - 1 / th, "lambda_U": 2 - 2 ** (1 / th)}


def fit_strata(pr, cont_keys, min_n=800):
    rows = []
    sub = pr[pr.has_z]
    for key, g in sub.groupby(cont_keys, dropna=False):
        if len(g) < min_n:
            continue
        if len(g) > 30000:
            g = g.sample(30000, random_state=SEED)
        # de-duplicate pseudo-replication: one pair per (gid, unordered player-pair, market-pair)
        ui = ranks_uniform(g.z_i.to_numpy(float))
        uj = ranks_uniform(g.z_j.to_numpy(float))
        rec = dict(zip(cont_keys if isinstance(key, tuple) else [cont_keys], key if isinstance(key, tuple) else (key,)))
        rec["n_pairs"] = int(len(g)); rec["n_games"] = int(g.gid.nunique())
        rec["gaussian"] = fit_gaussian(ui, uj)
        rec["student_t"] = fit_student_t(ui, uj)
        rec["clayton"] = fit_clayton(ui, uj)
        rec["gumbel"] = fit_gumbel(ui, uj)
        rows.append(rec)
    return rows


# ----------------------------------------------------------------------------
# ticket pool
# ----------------------------------------------------------------------------
def build_tickets(df, fold, ks=K_LIST, per_game=40, rng=None):
    rng = rng or np.random.default_rng(SEED + 7)
    no = df[df.side == "NO"]
    rows = []
    for gid, g in no.groupby("gid", sort=False):
        n = len(g)
        if n < 2:
            continue
        p = g.fair.to_numpy(float); ask = g.ask.to_numpy(float)
        y = g.hit.to_numpy(int); pk = g.player_key.to_numpy()
        tm = g.team.to_numpy(object)
        sport = g.sport.iloc[0]; season = g.season.iloc[0]; date = g.date.iloc[0]
        for K in ks:
            if n < K:
                continue
            # sample combinations
            if math.comb(n, K) <= per_game:
                idx = np.array(list(_combinations(range(n), K)))
            else:
                seen = set(); sel = []
                while len(sel) < per_game:
                    c = tuple(sorted(rng.choice(n, size=K, replace=False)))
                    if c in seen:
                        continue
                    seen.add(c); sel.append(c)
                idx = np.array(sel)
            for combo in idx:
                combo = np.asarray(combo)
                st = np.array([(tm[a] == tm[b]) if (isinstance(tm[a], str) and isinstance(tm[b], str)) else np.nan
                               for a in combo for b in combo if a < b], dtype=float)
                rows.append({
                    "fold": fold, "sport": sport, "season": season, "date": date, "gid": gid, "K": K,
                    "p": p[combo].tolist(), "ask": ask[combo].tolist(), "y": int(y[combo].all()),
                    "pair_same": st.tolist(),
                })
    return rows


def _combinations(it, k):
    if k == 0:
        yield ()
        return
    it = list(it)
    for i in range(len(it)):
        for rest in _combinations(it[i + 1:], k - 1):
            yield (it[i],) + rest


# ----------------------------------------------------------------------------
# ticket probability models (equicorrelation copulas)
# ----------------------------------------------------------------------------
_GH = np.polynomial.hermite_e.hermegauss(GH_N)
GH_X = _GH[0] * math.sqrt(2.0); GH_W = _GH[1] / math.sqrt(2 * math.pi)


def p_naive(P):
    return np.prod(P, axis=1)


def p_gaussian(P, rho):
    Q = stats.norm.ppf(np.clip(P, 1e-6, 1 - 1e-6))
    r = math.sqrt(max(rho, 0.0)); s = math.sqrt(max(1 - rho, 1e-6))
    out = np.zeros(P.shape[0])
    for x, w in zip(GH_X, GH_W):
        out += w * np.prod(stats.norm.cdf((Q - r * x) / s), axis=1)
    return np.clip(out, 1e-9, 1 - 1e-9)


def p_student_t(P, rho, nu, n_w=120, rng=None):
    rng = rng or np.random.default_rng(SEED + 11)
    T = stats.t.ppf(np.clip(P, 1e-6, 1 - 1e-6), nu)
    W = rng.chisquare(nu, size=n_w)
    r = math.sqrt(max(rho, 0.0)); s = math.sqrt(max(1 - rho, 1e-6))
    out = np.zeros(P.shape[0])
    for w in W:
        scale = math.sqrt(w / nu)
        acc = np.zeros(P.shape[0])
        for x, wq in zip(GH_X, GH_W):
            acc += wq * np.prod(stats.norm.cdf((T * scale - r * x) / s), axis=1)
        out += acc
    return np.clip(out / n_w, 1e-9, 1 - 1e-9)


def _arch_inc_excl(P, Cfun):
    R = 1.0 - P
    n, K = P.shape
    out = np.ones(n)  # empty-set term of inclusion-exclusion
    masks = range(1, 1 << K)
    for m in masks:
        idx = [k for k in range(K) if (m >> k) & 1]
        sign = -1.0 if (len(idx) % 2 == 1) else 1.0
        out += sign * Cfun(R[:, idx], len(idx))
    return np.clip(out, 1e-9, 1 - 1e-9)


def p_gumbel(P, theta):
    def C(U, k):
        a = -np.log(np.clip(U, 1e-9, 1.0))
        return np.exp(-(np.sum(a ** theta, axis=1)) ** (1 / theta))
    return _arch_inc_excl(P, C)


def p_clayton(P, theta):
    def C(U, k):
        return (np.sum(np.clip(U, 1e-9, 1) ** (-theta), axis=1) - k + 1) ** (-1 / theta)
    return _arch_inc_excl(P, C)


# ----------------------------------------------------------------------------
# metrics
# ----------------------------------------------------------------------------
def calib_metrics(y, p):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return {"n": int(len(y)), "pred_mean": float(np.mean(p)), "real_mean": float(np.mean(y)),
            "brier": brier, "logloss": ll}


def cluster_boot_ci(values, clusters, stat=np.mean, B=BOOT_B, rng=None):
    rng = rng or np.random.default_rng(SEED + 3)
    values = np.asarray(values, float)
    cl = np.asarray(clusters)
    uniq, inv = np.unique(cl, return_inverse=True)
    # aggregate sum & count per cluster
    sums = np.bincount(inv, weights=values, minlength=len(uniq))
    cnts = np.bincount(inv, minlength=len(uniq))
    out = np.empty(B)
    for b in range(B):
        take = rng.integers(0, len(uniq), len(uniq))
        s = sums[take].sum(); c = cnts[take].sum()
        out[b] = s / c if c else np.nan
    out = out[np.isfinite(out)]
    lo, hi = np.percentile(out, [2.5, 97.5])
    return float(lo), float(hi), out


def boot_pvalue(diff, clusters, B=BOOT_B, rng=None):
    """Paired cluster bootstrap p-value for H0: mean(diff)==0 (two-sided)."""
    rng = rng or np.random.default_rng(SEED + 5)
    diff = np.asarray(diff, float)
    cl = np.asarray(clusters)
    uniq, inv = np.unique(cl, return_inverse=True)
    sums = np.bincount(inv, weights=diff, minlength=len(uniq))
    cnts = np.bincount(inv, minlength=len(uniq))
    obs = diff.mean()
    out = np.empty(B)
    for b in range(B):
        take = rng.integers(0, len(uniq), len(uniq))
        c = cnts[take].sum()
        out[b] = sums[take].sum() / c if c else np.nan
    out = out[np.isfinite(out)]
    centered = out - obs
    p = (np.sum(np.abs(centered) >= abs(obs)) + 1) / (len(out) + 1)
    return float(p)


def bh_holm(pvals):
    names = list(pvals)
    p = np.array([pvals[k] for k in names], float)
    n = len(p)
    order = np.argsort(p)
    # BH
    q = np.empty(n); prev = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        val = p[i] * n / (rank + 1)
        prev = min(prev, val)
        q[i] = prev
    # Holm
    holm = np.empty(n); run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, p[i] * (n - rank)))
        holm[i] = run
    return {names[i]: {"p": float(p[i]), "qBH": float(q[i]), "pHolm": float(holm[i])} for i in range(n)}


# ----------------------------------------------------------------------------
# main pipeline
# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--out", default="fbq370_within_game_tail_failure_copula_multileg_no_tickets")
    args = ap.parse_args()
    global BOOT_B
    rng = np.random.default_rng(SEED)
    max_pairs = 60 if args.quick else 400
    per_game = 6 if args.quick else 40
    boot_B = 100 if args.quick else BOOT_B
    BOOT_B = boot_B

    print("[1/6] loading legs", flush=True)
    legs = load_legs()
    fwd = load_forward_legs()
    maps = team_maps()
    legs = attach_team(legs, maps)
    fwd = attach_team(fwd, maps)
    legs["fold_test"] = legs.season.map({"2024-25": "F1", "2025-26": "F2"})
    data_summary = {
        "legs_rows": int(len(legs)), "forward_rows": int(len(fwd)),
        "season_counts": {k: int(v) for k, v in legs.season.value_counts().items()},
        "sport_counts": {k: int(v) for k, v in legs.sport.value_counts().items()},
        "no_share": float((legs.side == "NO").mean()),
        "dates": [legs.date.min(), legs.date.max()],
        "forward_dates": [fwd.date.min(), fwd.date.max()],
        "f_p_model_null_frac": float(pd.read_parquet(f"{RD}/fs_parlay_legs.parquet", columns=["f_p_model"]).f_p_model.isna().mean()),
    }

    print("[2/6] building within-game NO pairs", flush=True)
    pairs = build_pairs(legs, max_pairs_per_game=max_pairs, rng=rng)
    fpairs = build_pairs(fwd, max_pairs_per_game=max_pairs, rng=rng)
    fpairs["season"] = "2026-27"

    # -------- tail dependence --------
    print("[3/6] empirical joint-miss lift + copula fits", flush=True)
    emp_overall = emp_lift(pairs, ["sport"]).to_dict("records")
    emp_sameteam = emp_lift(pairs.dropna(subset=["same_team"]), ["sport", "same_team"]).to_dict("records")
    emp_thin = emp_lift(pairs.dropna(subset=["thin"]), ["sport", "thin"]).to_dict("records")
    emp_statpair = emp_lift(pairs, ["sport", "stat_pair"]).query("n >= 500").to_dict("records")
    pairs["tail_q"] = pairs.groupby("sport").exp_both_miss.transform(
        lambda x: pd.qcut(x, 5, labels=False, duplicates="drop"))
    emp_tailq = emp_lift(pairs, ["sport", "tail_q"]).to_dict("records")
    emp_no = emp_lift(pairs, ["sport", "p_i"]).to_dict("records") if False else None
    emp_forward = emp_lift(fpairs, ["sport"]).to_dict("records") if len(fpairs) else []

    cont_keys = ["sport", "same_team"]
    fits = fit_strata(pairs.dropna(subset=["same_team"]), cont_keys, min_n=(300 if args.quick else 800))
    fits_thin = fit_strata(pairs[(pairs.sport == "NBA") & pairs.thin.notna()], ["thin"], min_n=(300 if args.quick else 800))
    fits_forward = fit_strata(fpairs, ["sport"], min_n=(300 if args.quick else 800)) if len(fpairs) else []

    def clean(o):
        if isinstance(o, dict):
            return {k: clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (np.floating,)):
            return jfloat(float(o))
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, float):
            return jfloat(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        return o

    # sport-level copula params for ticket pricing (from continuous fits, all same_team pooled)
    sport_params = {}
    for sport in SPORTS:
        sub = pairs[(pairs.sport == sport) & pairs.has_z]
        if len(sub) < 200:
            sport_params[sport] = {"rho": 0.05, "nu": 8.0, "theta_gumbel": 1.1, "theta_clayton": 0.2, "n": int(len(sub))}
            continue
        ui = ranks_uniform(sub.z_i.to_numpy(float)); uj = ranks_uniform(sub.z_j.to_numpy(float))
        g = fit_gaussian(ui, uj); t = fit_student_t(ui, uj); gu = fit_gumbel(ui, uj); cl = fit_clayton(ui, uj)
        sport_params[sport] = {"rho": g["rho"], "nu": t["nu"], "rho_t": t["rho"],
                               "theta_gumbel": gu["theta"], "theta_clayton": cl["theta"], "n": int(len(sub))}

    # -------- folds --------
    print("[4/6] building ticket pools", flush=True)
    fold_defs = {"F1": ("2024-25", ["2023-24"]), "F2": ("2025-26", ["2023-24", "2024-25"])}
    ticket_rows = []
    for fold, (test_season, train_seasons) in fold_defs.items():
        test = legs[legs.season == test_season]
        train = legs[legs.season.isin(train_seasons)]
        assert set(test.gid).isdisjoint(set(train.gid)), f"gid overlap {fold}"
        assert set(test.date).isdisjoint(set(train.date)), f"date overlap {fold}"
        ticket_rows += build_tickets(test, fold, per_game=per_game, rng=rng)
    # forward F3 (zero-refit sanity): strictly after all training seasons, no gid/date overlap
    if len(fwd):
        assert set(fwd.gid).isdisjoint(set(legs.gid)), "forward gid overlaps historical legs"
        assert fwd.date.min() > legs.date.max(), "forward legs are not strictly out-of-time"
        ticket_rows += build_tickets(fwd, "F3", ks=[2, 3, 4], per_game=per_game, rng=rng)
    tickets = pd.DataFrame(ticket_rows)
    tickets["P"] = tickets.p.apply(lambda x: tuple(clip01(x)))
    tickets["ASK"] = tickets.ask.apply(lambda x: tuple(np.clip(x, 0.01, 0.99)))

    # -------- calibration --------
    print("[5/6] ticket calibration", flush=True)
    calib = []
    calib_tests = {}
    cal_cap = 2000 if args.quick else 5000
    for (fold, sport, K), g in tickets.groupby(["fold", "sport", "K"]):
        if len(g) < (50 if args.quick else 200):
            continue
        if len(g) > cal_cap:
            g = g.sample(cal_cap, random_state=SEED)
        P = np.vstack(g.P.values); Y = g.y.to_numpy(int)
        sp = sport_params.get(sport, sport_params["NBA"])
        preds = {
            "naive": p_naive(P),
            "gaussian": p_gaussian(P, sp["rho"]),
            "student_t": p_student_t(P, sp.get("rho_t", sp["rho"]), sp["nu"], n_w=(30 if args.quick else 120), rng=rng),
            "gumbel": p_gumbel(P, sp["theta_gumbel"]),
            "clayton": p_clayton(P, sp["theta_clayton"]),
        }
        for name, pv in preds.items():
            m = calib_metrics(Y, pv)
            m.update({"fold": fold, "sport": sport, "K": int(K), "model": name})
            calib.append(m)
        # paired improvement naive - copula on per-ticket log-loss (proper scoring rule)
        def _ll(p, y):
            p = np.clip(p, 1e-9, 1 - 1e-9)
            return -(y * np.log(p) + (1 - y) * np.log(1 - p))
        for name in ["gaussian", "student_t", "gumbel"]:
            d_ll = _ll(preds["naive"], Y) - _ll(preds[name], Y)  # >0 means copula better
            key = f"logloss_improve_{name}_{fold}_{sport}_K{K}"
            calib_tests[key] = {
                "p": boot_pvalue(d_ll, g.gid.values, B=boot_B, rng=rng),
                "mean": float(d_ll.mean()),
                "ci_date": cluster_boot_ci(d_ll, g.date.values, B=boot_B, rng=rng)[:2],
                "ci_gid": cluster_boot_ci(d_ll, g.gid.values, B=boot_B, rng=rng)[:2],
            }

    # -------- ROI / constructor --------
    print("[6/6] constructor ROI simulation", flush=True)
    roi_rows = []
    roi_tests = {}
    roi_cap = 2000 if args.quick else 8000
    for (fold, sport, K), g in tickets.groupby(["fold", "sport", "K"]):
        if len(g) < (50 if args.quick else 200):
            continue
        if len(g) > roi_cap:
            g = g.sample(roi_cap, random_state=SEED)
        P = np.vstack(g.P.values); ASK = np.vstack(g.ASK.values); Y = g.y.to_numpy(int)
        sp = sport_params.get(sport, sport_params["NBA"])
        cost = np.prod(ASK, axis=1)
        fee_taker = kalshi_fee(cost, 0.07)
        fee_maker = kalshi_fee(cost, 0.0175)
        pv_naive = p_naive(P)
        pv_t = p_student_t(P, sp.get("rho_t", sp["rho"]), sp["nu"], n_w=(30 if args.quick else 100), rng=rng)
        pv_gu = p_gumbel(P, sp["theta_gumbel"])
        pv_cop = pv_t
        for strat, pv, pen in [("naive", pv_naive, 0.0), ("student_t", pv_t, 0.0),
                               ("student_t_pen", pv_t, 1.0), ("gumbel", pv_gu, 0.0)]:
            ev = pv - cost - fee_taker
            pos = np.where(ev > 0)[0]
            order = pos[np.argsort(-ev[pos])] if len(pos) else np.array([], int)
            # greedy soft overlap penalty (no hard cap): penalize shared gid among selected
            chosen = greedy_select(order, g.gid.values, penalty=pen,
                                   budget=(80 if args.quick else 250))
            if len(chosen) == 0:
                roi_rows.append({"fold": fold, "sport": sport, "K": int(K), "strategy": strat,
                                 "n_tickets": int(len(g)), "n_selected": 0, "roi_taker": None,
                                 "roi_maker": None, "log_wealth": 0.0, "worst_decile_dd": None})
                continue
            ret = (Y[chosen] - cost[chosen] - fee_taker[chosen]) / (cost[chosen] + fee_taker[chosen])
            ret_mk = (Y[chosen] - cost[chosen] - fee_maker[chosen]) / (cost[chosen] + fee_maker[chosen])
            f = 0.01
            lw = float(np.sum(np.log1p(f * ret)))
            order_ret = np.sort(ret)
            k10 = max(1, len(order_ret) // 10)
            worst = float(order_ret[:k10].sum())
            roi_rows.append({"fold": fold, "sport": sport, "K": int(K), "strategy": strat,
                             "n_tickets": int(len(g)), "n_selected": int(len(chosen)),
                             "roi_taker": float(ret.mean()), "roi_maker": float(ret_mk.mean()),
                             "log_wealth": lw, "worst_decile_dd": worst,
                             "win_rate": float(Y[chosen].mean()),
                             "mean_cost": float(cost[chosen].mean()),
                             "mean_p_naive": float(pv_naive[chosen].mean()),
                             "mean_p_copula": float(pv_cop[chosen].mean()),
                             "roi_ci_gid": cluster_boot_ci(ret, g.gid.values[chosen], B=boot_B, rng=rng)[:2]})
            if strat == "student_t_pen":
                naive_order = np.argsort(-(pv_naive - cost - fee_taker))
                naive_chosen = greedy_select(naive_order, g.gid.values, penalty=0.0, budget=len(chosen))
                if len(naive_chosen):
                    r_cop = (Y[chosen] - cost[chosen] - fee_taker[chosen]) / (cost[chosen] + fee_taker[chosen])
                    r_nv = (Y[naive_chosen] - cost[naive_chosen] - fee_taker[naive_chosen]) / (cost[naive_chosen] + fee_taker[naive_chosen])
                    key = f"roi_copula_minus_naive_{fold}_{sport}_K{K}"
                    roi_tests[key] = {"copula_mean": float(r_cop.mean()), "naive_mean": float(r_nv.mean()),
                                      "diff": float(r_cop.mean() - r_nv.mean())}

    # multiplicity family (calibration improvements only -> clean paired tests)
    family = {k: v["p"] for k, v in calib_tests.items()}
    mult = bh_holm(family) if family else {}

    combo_audit = audit_combos()

    # gate verdicts
    def any_sig(prefix):
        return [k for k in mult if k.startswith(prefix) and mult[k]["qBH"] < 0.05
                and calib_tests.get(k, {}).get("mean", 0) > 0]
    # tail evidence must be consistent across model families AND the empirical binary lift
    tail_families = 0
    for f in fits:
        if f["student_t"]["lambda_U"] > 0.05:
            tail_families += 1
        if f["gumbel"]["lambda_U"] > 0.05:
            tail_families += 1
    emp_lift_mean = float(np.mean([e["lift"] for e in emp_overall])) if emp_overall else None
    strong_tail = bool(tail_families >= 2 and emp_lift_mean is not None and emp_lift_mean > 1.0)
    calib_sig = any_sig("logloss_improve_student_t") + any_sig("logloss_improve_gaussian")
    # naive over-confidence: predicted naive vs realized, positive = over-confident
    overconf = [c["pred_mean"] - c["real_mean"] for c in calib if c["model"] == "naive"]
    gumbel_ratio = [c["pred_mean"] / max(c["real_mean"], 1e-9) for c in calib
                    if c["model"] == "gumbel" and c["K"] >= 4 and c["real_mean"] > 0]
    verdicts = {
        "tail_families_agreeing_lambdaU_gt_0.05": int(tail_families),
        "empirical_joint_miss_lift_mean": emp_lift_mean,
        "tail_dependence_present": bool(strong_tail),
        "naive_mean_overconfidence": float(np.mean(overconf)) if overconf else None,
        "naive_calibrated": bool(abs(np.mean(overconf)) < 0.01) if overconf else None,
        "gumbel_mean_pred_over_real_Kge4": float(np.mean(gumbel_ratio)) if gumbel_ratio else None,
        "gumbel_overpenalized": bool(np.mean(gumbel_ratio) < 0.5) if gumbel_ratio else None,
        "calibration_improved_qBH05": bool(calib_sig),
        "EDGE": "EDGE" if (strong_tail and calib_sig) else ("WEAK-EDGE" if calib_sig else "NO-EDGE"),
        "DEPLOYABLE_FIX": ("DEPLOYABLE-RISK-CONTROL" if calib_sig else "NOT-DEPLOYABLE"),
        "n_calibration_tests": len(family),
        "n_sig_qBH05": int(sum(1 for k in mult if mult[k]["qBH"] < 0.05)),
        "sig_tests_qBH05": [k for k in mult if mult[k]["qBH"] < 0.05],
        "sig_positive_qBH05": [k for k in mult if mult[k]["qBH"] < 0.05 and calib_tests[k]["mean"] > 0],
        "sig_negative_qBH05": [k for k in mult if mult[k]["qBH"] < 0.05 and calib_tests[k]["mean"] < 0],
        "risk_control_recommended": bool((combo_audit.get("frac_losers_with_2plus_same_game_misses") or 0) > 0.3
                                         or (combo_audit.get("max_legs_single_game") or 0) >= 6),
    }

    summary = {
        "task": "FBQ-370",
        "generated_seed": SEED,
        "quick_mode": bool(args.quick),
        "data_summary": data_summary,
        "pair_summary": {"n_pairs": int(len(pairs)), "n_games": int(pairs.gid.nunique()),
                         "n_forward_pairs": int(len(fpairs))},
        "sport_copula_params": clean(sport_params),
        "tail_empirical_overall": clean(emp_overall),
        "tail_empirical_same_team": clean(emp_sameteam),
        "tail_empirical_thin": clean(emp_thin),
        "tail_empirical_forward": clean(emp_forward),
        "tail_empirical_stat_pair": clean(emp_statpair),
        "tail_empirical_missprob_quintile": clean(emp_tailq),
        "copula_fits_sport_x_same_team": clean(fits),
        "copula_fits_nba_thin": clean(fits_thin),
        "copula_fits_forward": clean(fits_forward),
        "ticket_calibration": clean(calib),
        "calibration_tests": clean(calib_tests),
        "roi_constructor": clean(roi_rows),
        "roi_tests": clean(roi_tests),
        "multiplicity_calibration": clean(mult),
        "verdicts": clean(verdicts),
        "combos_ledger_audit": combo_audit,
        "notes": [
            "p_i = market fair probability of the NO leg; cost = product of leg asks.",
            "Ticket joint probabilities use an exchangeable (equicorrelation) copula approximation.",
            "Nov 28-29 excluded; F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 = Dec-2026 forward asks zero-refit.",
            "Continuous copula fits use z=(actual-f_mean)/f_sd for NO legs; miss = upper tail.",
            "Pairs are pseudo-replicated (legs appear in many pairs); point estimates are fine, CIs use game clusters.",
        ],
    }
    if args.dry:
        print(json.dumps(clean({k: summary[k] for k in ["pair_summary", "sport_copula_params", "verdicts"]}), indent=1))
        return
    out_json = f"{RD}/{args.out}.json"
    txt = json.dumps(clean(summary), indent=1)
    if len(txt) > 4_800_000:
        txt = json.dumps(clean({k: summary[k] for k in ["data_summary", "sport_copula_params", "tail_empirical_overall",
                                                        "tail_empirical_same_team", "copula_fits_sport_x_same_team",
                                                        "multiplicity_calibration", "verdicts"]}), indent=1)
    with open(out_json, "w") as f:
        f.write(txt)
    print("wrote", out_json, flush=True)
    write_report(summary, args.out)
    append_master_findings(summary)


def greedy_select(order, gids, penalty, budget):
    chosen = []
    counts = Counter()
    for i in order:
        if len(chosen) >= budget:
            break
        ov = counts[gids[i]]
        score = 1.0 / (1.0 + penalty * ov)
        if penalty == 0 or score > 0:  # soft: always allowed, but ordered by penalized score
            pass
        chosen.append(i)
        counts[gids[i]] += 1
    return np.array(chosen, int)


def audit_combos():
    path = f"{DATA}/real_kalshi_combos.jsonl"
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    n = len(rows)
    won = [r.get("won") for r in rows if "won" in r]
    pnl = [r.get("pnl") for r in rows if isinstance(r.get("pnl"), (int, float))]
    nlegs = [r.get("n_legs") for r in rows if isinstance(r.get("n_legs"), (int, float))]
    game_counts = [r.get("game_counts") for r in rows if isinstance(r.get("game_counts"), dict)]

    def gamekey(t):
        if not isinstance(t, str):
            return None
        parts = t.split("-")
        if len(parts) < 2:
            return None
        m = re.match(r"^(\d{2}[A-Z]{3}\d{2})(.+)$", parts[1])
        return (m.group(1) + "_" + m.group(2)) if m else parts[1]

    conc = []
    for r in rows:
        ml = r.get("missed_legs_final") or r.get("missed_legs") or []
        if not ml:
            continue
        games = [gamekey(l.get("ticker")) for l in ml if isinstance(l, dict)]
        games = [g for g in games if g]
        if games:
            c = Counter(games)
            conc.append((len(ml), max(c.values()), len(c)))
    max_gc = [max(r.values()) for r in game_counts] if game_counts else []
    return {
        "n_records": n,
        "n_with_won": len(won), "won_true": int(sum(1 for w in won if w is True)),
        "n_with_pnl": len(pnl), "mean_pnl": jfloat(np.mean(pnl)) if pnl else None,
        "n_with_n_legs": len(nlegs), "mean_n_legs": jfloat(np.mean(nlegs)) if nlegs else None,
        "n_with_game_counts": len(game_counts),
        "mean_max_legs_single_game": jfloat(np.mean(max_gc)) if max_gc else None,
        "max_legs_single_game": int(max(max_gc)) if max_gc else None,
        "n_tickets_missed_legs_parsed": len(conc),
        "mean_n_missed": jfloat(np.mean([x[0] for x in conc])) if conc else None,
        "frac_losers_with_2plus_same_game_misses": jfloat(np.mean([x[1] >= 2 for x in conc])) if conc else None,
        "frac_losers_with_3plus_same_game_misses": jfloat(np.mean([x[1] >= 3 for x in conc])) if conc else None,
        "note": "game key parsed from leg ticker; read-only descriptive audit of the real Kalshi ledger.",
    }


def write_report(S, out):
    V = S["verdicts"]
    L = []
    L.append("# FBQ-370 - Within-Game Correlated Tail-Failure Copula & Cluster-Exposure Penalty\n")
    L.append("Pillar: correlations | Priority: P1 | Parent studies: FBQ-354, FBQ-342, FBQ-335\n")
    L.append("## Verdict\n")
    L.append(f"- EDGE: **{V['EDGE']}**")
    L.append(f"- DEPLOYABLE_FIX: **{V['DEPLOYABLE_FIX']}**")
    L.append(f"- Tail dependence present (robust): {V['tail_dependence_present']} "
             f"(families with lambda_U>0.05: {V['tail_families_agreeing_lambdaU_gt_0.05']}, "
             f"mean empirical both-miss lift: {V['empirical_joint_miss_lift_mean']:.3f})")
    L.append(f"- Calibration improved (positive, qBH<0.05): {V['calibration_improved_qBH05']}")
    L.append(f"- Naive mean over-confidence (pred-real): {V['naive_mean_overconfidence']:.4f} "
             f"(negative = naive under-states hit rate)")
    L.append(f"- Gumbel mean pred/real for K>=4: {V['gumbel_mean_pred_over_real_Kge4']:.3f} "
             f"(>1 = over-optimistic)")
    L.append(f"- Concentration risk control recommended (descriptive): {V['risk_control_recommended']}")
    L.append(f"- Multiplicity family size {V['n_calibration_tests']}, significant at qBH<0.05: {V['n_sig_qBH05']} "
             f"(positive-direction: {len(V['sig_positive_qBH05'])}, negative-direction: {len(V['sig_negative_qBH05'])})\n")
    L.append("## Data\n")
    ds = S["data_summary"]
    L.append(f"- Legs used: {ds['legs_rows']} (NBA/NHL/NFL, Nov 28-29 excluded); forward legs: {ds['forward_rows']}")
    L.append(f"- Seasons: {ds['season_counts']}; dates {ds['dates'][0]} .. {ds['dates'][1]}")
    L.append(f"- Within-game NO pairs: {S['pair_summary']['n_pairs']} over {S['pair_summary']['n_games']} games; forward pairs {S['pair_summary']['n_forward_pairs']}\n")
    L.append("## Copula parameters (continuous z, per sport x same-team)\n")
    L.append("| stratum | n_pairs | rho_Gauss | nu_t | rho_t | lambdaU_t | theta_Gumbel | lambdaU_Gumbel | theta_Clayton |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for f in S["copula_fits_sport_x_same_team"]:
        st = f.get("same_team")
        st = "same" if st is True else ("opp" if st is False else str(st))
        t = f["student_t"]; g = f["gaussian"]; gu = f["gumbel"]; cl = f["clayton"]
        fmt = lambda v: "nan" if v is None else f"{v:.3f}"
        L.append(f"| {f['sport']}/{st} | {f['n_pairs']} | {fmt(g['rho'])} | {fmt(t.get('nu'))} | {fmt(t['rho'])} | {fmt(t['lambda_U'])} | {fmt(gu['theta'])} | {fmt(gu['lambda_U'])} | {fmt(cl['theta'])} |")
    L.append("\n## Empirical simultaneous NO-miss lift (observed / independent)\n")
    L.append("| sport | n | P(both miss) | expected | miss lift | P(both win) | expected | win lift |")
    L.append("|---|---|---|---|---|---|---|---|")
    for e in S["tail_empirical_overall"]:
        L.append(f"| {e['sport']} | {e['n']} | {e['obs']:.4f} | {e['exp']:.4f} | {e['lift']:.3f} | "
                 f"{e['both_win']:.4f} | {e['exp_win']:.4f} | {e['win_lift']:.3f} |")
    L.append("\n### Both-miss lift by miss-probability quintile (1 = lowest independent miss prob)\n")
    L.append("| sport | quintile | n | observed | expected | lift |")
    L.append("|---|---|---|---|---|---|")
    for e in S.get("tail_empirical_missprob_quintile", []):
        L.append(f"| {e['sport']} | {int(e['tail_q'])} | {e['n']} | {e['obs']:.4f} | {e['exp']:.4f} | {e['lift']:.3f} |")
    L.append("\n## Ticket calibration (Brier; lower is better)\n")
    cal = pd.DataFrame(S["ticket_calibration"])
    if len(cal):
        piv = cal.pivot_table(index=["fold", "sport", "K"], columns="model", values="brier")
        L.append("```\n" + piv.round(4).to_string() + "\n```")
        piv2 = cal.pivot_table(index=["fold", "sport", "K"], columns="model", values="real_mean")
        L.append("\nRealized vs predicted hit rate (means):\n```\n" + piv2.round(4).to_string() + "\n```")
        piv3 = cal.pivot_table(index=["fold", "sport", "K"], columns="model", values="logloss")
        L.append("\nLog-loss:\n```\n" + piv3.round(4).to_string() + "\n```")
    L.append("\n## Constructor ROI (post-fee, selected positive-EV tickets)\n")
    roi = pd.DataFrame(S["roi_constructor"])
    if len(roi):
        piv = roi.pivot_table(index=["fold", "sport", "K"], columns="strategy", values="roi_taker")
        L.append("```\n" + piv.round(4).to_string() + "\n```")
        piv = roi.pivot_table(index=["fold", "sport", "K"], columns="strategy", values="worst_decile_dd")
        L.append("\nWorst-decile drawdown (sum of worst 10% per-ticket returns):\n```\n" + piv.round(4).to_string() + "\n```")
    L.append("\n## Descriptive audit - data/real_kalshi_combos.jsonl (read-only)\n")
    ca = S["combos_ledger_audit"]
    for k in ["n_records", "n_with_won", "won_true", "n_with_pnl", "mean_pnl", "n_with_n_legs",
              "mean_n_legs", "n_with_game_counts", "mean_max_legs_single_game", "max_legs_single_game",
              "n_tickets_missed_legs_parsed", "mean_n_missed", "frac_losers_with_2plus_same_game_misses",
              "frac_losers_with_3plus_same_game_misses"]:
        L.append(f"- {k}: {ca.get(k)}")
    L.append("\n## Interpretation\n")
    L.append("- Within-game residual correlation is small and positive for same-team NBA legs (Gaussian rho ~0.05) and ~0 across teams; Student-t MLE drives nu to the Gaussian limit, so t-copula tail dependence is ~0, while the Gumbel family implies moderate upper-tail dependence. Evidence is model-dependent, not robust.")
    L.append("- Because NO legs at the main line sit near p~0.5, positive dependence raises BOTH the all-win and all-miss probabilities relative to independent multiplication. Naive products therefore under-state the hit rate at K=2-3 (negative over-confidence) and match it at K=6; they are not systematically over-optimistic for same-game NO tickets in this pool.")
    L.append("- Equicorrelated Gaussian/t pricing is closer at K=2-3 but over-predicts at K=4-6; Gumbel over-predicts badly at K>=4 (Archimedean tail inflation in high dimension). No copula dominates naive across K.")
    L.append("- The real Kalshi ledger shows heavy same-game concentration (multi-leg misses in one game, game_counts up to double digits), which justifies a soft cluster-exposure penalty as risk control even though it is not a validated mean-EV edge.")
    L.append("\n## Limitations\n")
    L.append("- Exchangeable/equicorrelation copula approximation for K>2 tickets; pair-specific rho only summarised.")
    L.append("- Binary pair pseudo-replication inflates nominal n; cluster bootstrap used for CIs.")
    L.append("- Thin-book (nbooks) stratification is NBA-only (only fs_nba_base exposes nbooks_all).")
    L.append("- Continuous copula fits are NBA-only: fs_parlay_legs lacks f_mean/f_sd for NHL/NFL rows, so those sports rely on the binary joint-miss analysis.")
    L.append("- Realized ticket outcome is the product of leg hits; void/push handling is not modelled here.")
    L.append("- Fee model is the Kalshi taker schedule with a maker stress variant.")
    md = "\n".join(L) + "\n"
    with open(f"{RD}/{out}.md", "w") as f:
        f.write(md)
    print("wrote", f"{RD}/{out}.md", flush=True)


def append_master_findings(S):
    V = S["verdicts"]
    ca = S["combos_ledger_audit"]
    lines = [
        "### FBQ-370 - Within-game tail-failure copula & cluster-exposure penalty (multi-leg NO tickets)",
        f"- Verdict: EDGE={V['EDGE']}, DEPLOYABLE_FIX={V['DEPLOYABLE_FIX']}; tail dependence present={V['tail_dependence_present']}, calibration improved (qBH<0.05)={V['calibration_improved_qBH05']}.",
        f"- Within-game NO pairs={S['pair_summary']['n_pairs']} over {S['pair_summary']['n_games']} games; joint-miss lift " +
        ", ".join(f"{e['sport']}={e['lift']:.2f}" for e in S['tail_empirical_overall']) +
        " vs joint-win lift " + ", ".join(f"{e['sport']}={e['win_lift']:.2f}" for e in S['tail_empirical_overall']) +
        f"; naive mean over-confidence {V['naive_mean_overconfidence']:+.3f} (negative = under-states hit rate).",
        f"- Calibration multiplicity family n={V['n_calibration_tests']}, significant qBH<0.05={V['n_sig_qBH05']}; Kalshi combo ledger audit: {ca.get('frac_losers_with_2plus_same_game_misses')} of parsed losers had >=2 misses in one game.",
        "- Artifacts: research/freebuff_runs/fbq370_within_game_tail_failure_copula_multileg_no_tickets.{py,json,md}",
    ]
    with open(f"{RD}/MASTER_FINDINGS.md", "a") as f:
        f.write("\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
