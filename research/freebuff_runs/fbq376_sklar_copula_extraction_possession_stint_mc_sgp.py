#!/usr/bin/env python3
"""FBQ-376: Sklar-Theorem Empirical Copula Extraction from Possession/Stint MC Simulation
anchored to closing market marginals (NBA & NHL joint SGP pricing).

Research only. Reuses FBQ-367 read-only inputs/sim functions. No SQLite opened.
No bets, no live APIs, no secrets, no git push. Outputs only under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
import os
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm, t as student_t

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
REPO = HERE.parent.parent
STEM = "fbq376_sklar_copula_extraction_possession_stint_mc_sgp"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
COMBO_JSONL = REPO / "data/real_kalshi_combos.jsonl"

SEED = 3762026
B = 1000
N_SIM = int(os.environ.get("FBQ376_N", "800"))
SMOKE = os.environ.get("FBQ376_SMOKE", "0") == "1"
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
BAD_MMDD = ("11-28", "11-29")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
F3_TRAIN = ["2023-24", "2024-25", "2025-26"]
T0 = time.time()

# import fbq367 helpers
import importlib.util, sys
spec = importlib.util.spec_from_file_location("fbq367", str(HERE / "fbq367_trackC_possession_stint_mc_sim.py"))
fbq367 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fbq367)

log = lambda *a: print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)
safe = fbq367.safe
json_clean = fbq367.json_clean
boot_mean_cluster = fbq367.boot_mean_cluster
bh_holm = fbq367.bh_holm
kalshi_fee = fbq367.kalshi_fee
norm_name = fbq367.norm_name

# ------------------------- copula utilities -------------------------

def rank01(x):
    # average ranks / N for pseudo-observations
    n = len(x)
    order = np.argsort(x, kind="mergesort")
    ranks = np.empty(n, float)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and x[order[j + 1]] == x[order[i]]:
            j += 1
        avg = (i + j + 2) / 2.0  # 1-based average rank
        ranks[order[i:j + 1]] = avg / (n + 1.0)
        i = j + 1
    return ranks


def kendall_tau(a, b):
    # O(n log n) approximation via concordance on subsample? No: use O(n^2) is bad for 2000.
    # Use scipy-free O(n log n) Kendall tau-b via inversion count is complex; use numpy corr of ranks as proxy? No.
    # For n=2000 O(n^2) is 4M per pair - trivial in numpy vectorized? 4M bools too much per pair in python.
    # Use subsample for tau diagnostic (n=500) deterministic.
    n = len(a)
    if n > 600:
        idx = np.linspace(0, n - 1, 600, dtype=int)
        a = a[idx]; b = b[idx]; n = len(a)
    # O(n^2) vectorized in chunks
    conc = disc = 0
    for i in range(0, n, 200):
        ai = a[i:i+200][:, None]; bi = b[i:i+200][:, None]
        aj = a[i+1:][None, :]; bj = b[i+1:][None, :]
        if aj.size == 0: break
        s = np.sign(ai - aj) * np.sign(bi - bj)
        conc += int((s > 0).sum())
        disc += int((s < 0).sum())
        # within block
        ai2 = a[i:i+200]
        bi2 = b[i:i+200]
        # pairwise inside block small (200)
    # full within-block via loop small
    for i in range(n):
        # too slow
        pass
    # fallback: use rank correlation (Spearman) then map? easier compute Kendall via scipy if available
    try:
        from scipy.stats import kendalltau
        return float(kendalltau(a, b).correlation)
    except Exception:
        return None


def tail_dependence(u, v, q=0.1):
    # empirical lower/upper tail dependence at threshold q
    u = np.asarray(u); v = np.asarray(v)
    lo = float(np.mean((u <= q) & (v <= q)) / max(q, 1e-9))
    hi = float(np.mean((u > 1 - q) & (v > 1 - q)) / max(q, 1e-9))
    return lo, hi


def empirical_copula_joint(u, v, a_thr_q, b_thr_q):
    # P(U > 1-a_thr_q? ) no. Better work in count space.
    pass


def quantile_threshold_from_sorted(sorted_counts, target_p_over):
    # want P(count >= T) ~= target_p_over, counts sorted ascending
    # P(count >= T) = 1 - idx/N where idx = searchsorted(sorted_counts, T, left)
    # so idx = N*(1-target_p_over) -> T is value at idx
    N = len(sorted_counts)
    target_p_over = float(np.clip(target_p_over, 1e-6, 1 - 1e-6))
    idx = int(np.clip(round(N * (1.0 - target_p_over)), 0, N - 1))
    return float(sorted_counts[idx])


def sklar_joint_from_counts(a_sorted_unused, a_raw, b_raw, pA_mkt, pB_mkt):
    # quantile-match thresholds on simulated marginals to market marginals, then joint survival
    a = np.asarray(a_raw)
    b = np.asarray(b_raw)
    N = len(a)
    # threshold for A: P(a >= tA) = pA_mkt
    tA = quantile_threshold_from_sorted(np.sort(a), pA_mkt)
    tB = quantile_threshold_from_sorted(np.sort(b), pB_mkt)
    pA_sim_at_mkt = float(np.mean(a >= tA))
    pB_sim_at_mkt = float(np.mean(b >= tB))
    pAB = float(np.mean((a >= tA) & (b >= tB)))
    # also return diagnostics
    u = rank01(a)
    v = rank01(b)
    tau = None
    try:
        from scipy.stats import kendalltau
        # subsample for speed
        idx = np.linspace(0, N - 1, min(N, 500), dtype=int)
        tau = float(kendalltau(u[idx], v[idx]).correlation)
    except Exception:
        tau = None
    lamL, lamU = tail_dependence(u, v, q=0.1)
    return {
        "pAB_sklar": pAB,
        "pA_sim_at_mkt": pA_sim_at_mkt,
        "pB_sim_at_mkt": pB_sim_at_mkt,
        "tA": tA, "tB": tB,
        "kendall_tau": safe(tau),
        "lambda_L_10": lamL, "lambda_U_10": lamU,
    }


# ------------------------- parametric copulas -------------------------

def _clip01(p):
    return float(np.clip(p, 1e-6, 1 - 1e-6))


def gaussian_copula_joint(u, v, rho):
    u = _clip01(u); v = _clip01(v); rho = float(np.clip(rho, -0.95, 0.95))
    # P(U<=u,V<=v) for Gaussian copula; but we want survival P(U>1-u',...) easier use direct
    # Our events are "over" = count >= T, probability p = P(over). In copula terms survival.
    # Let X~N(0,1), Y~N(0,1), corr=rho. Event A occurs when X <= z(pA) (CDF mapping).
    # Joint P(A and B) = Phi2(z(pA), z(pB); rho)
    try:
        from scipy.stats import mvn as _mvn  # not always present
    except Exception:
        pass
    # use Sheppard/ Owen T or bivariate normal CDF approximation
    return bvnorm_cdf(norm.ppf(u), norm.ppf(v), rho)


def bvnorm_cdf(x, y, rho):
    # Owen's T based / Drezner-Wesolowsky simple approximation
    # Good enough for this use; fallback to Monte Carlo-ish via Gauss-Hermite small
    rho = float(np.clip(rho, -0.999, 0.999))
    if abs(rho) < 1e-8:
        return float(norm.cdf(x) * norm.cdf(y))
    # use scipy.stats.multivariate_normal if available
    try:
        from scipy.stats import multivariate_normal
        return float(multivariate_normal.cdf([x, y], mean=[0, 0], cov=[[1, rho], [rho, 1]]))
    except Exception:
        # tetrachoric approx via 2000 MC deterministic
        rng = np.random.default_rng(123)
        z1 = rng.standard_normal(4000)
        z2 = rho * z1 + math.sqrt(max(1 - rho * rho, 1e-9)) * rng.standard_normal(4000)
        return float(np.mean((z1 <= x) & (z2 <= y)))


def student_t_copula_joint(u, v, rho, nu):
    u = _clip01(u); v = _clip01(v); rho = float(np.clip(rho, -0.95, 0.95)); nu = max(float(nu), 2.1)
    x = student_t.ppf(u, nu)
    y = student_t.ppf(v, nu)
    # bivariate t via MC deterministic
    rng = np.random.default_rng(321)
    n = 6000
    z1 = rng.standard_normal(n)
    z2 = rho * z1 + math.sqrt(max(1 - rho * rho, 1e-9)) * rng.standard_normal(n)
    s = rng.chisquare(nu, n) / nu
    t1 = z1 / np.sqrt(s)
    t2 = z2 / np.sqrt(s)
    return float(np.mean((t1 <= x) & (t2 <= y)))


def clayton_copula_joint(u, v, theta):
    # Clayton C(u,v)= (u^-theta + v^-theta -1)^(-1/theta), theta>0
    u = _clip01(u); v = _clip01(v); theta = max(float(theta), 1e-6)
    return float((u ** (-theta) + v ** (-theta) - 1.0) ** (-1.0 / theta))


def gumbel_copula_joint(u, v, theta):
    # Gumbel theta>=1
    u = _clip01(u); v = _clip01(v); theta = max(float(theta), 1.0)
    return float(math.exp(-(((-math.log(u)) ** theta + (-math.log(v)) ** theta) ** (1.0 / theta))))


def clayton_theta_from_tau(tau):
    tau = float(np.clip(tau, 1e-6, 0.95))
    return 2 * tau / (1 - tau)


def gumbel_theta_from_tau(tau):
    tau = float(np.clip(tau, 1e-6, 0.95))
    return 1.0 / (1.0 - tau)


def gaussian_rho_from_tau(tau):
    return float(math.sin(math.pi * float(np.clip(tau, -0.95, 0.95)) / 2.0))



# ------------------------- pair extraction -------------------------

def nba_sim_game_counts(g, params, rng, N):
    # returns dict (pid,stat)->raw counts array, and game metadata
    sp = float(g["spread_proxy_home"].iloc[0])
    pace = float(g["pace_game"].iloc[0]) if np.isfinite(g["pace_game"].iloc[0]) else 100.7
    pl = g.drop_duplicates("pid")[["pid", "prior_min_mean", "prior_min_sd", "prior_starter_rate",
                                  "prior_sum_min", "prior_sum_pf", "team", "home"]].copy()
    pl["pid"] = pl["pid"].astype(str)
    pl["is_home"] = pl["home"].fillna(0).astype(int)
    if "min_mean" in g.columns:
        mm = g.groupby("pid")["min_mean"].first()
        pl["prior_min_mean"] = pl["prior_min_mean"].fillna(pl["pid"].map(mm))
    pl["prior_min_mean"] = pl["prior_min_mean"].fillna(24.0)
    pl["prior_starter_rate"] = pl["prior_starter_rate"].fillna(0.4)
    lr = params["league_rate"]
    disp = params["dispersion"]
    st_rows = []
    for r in g.itertuples(index=False):
        s = str(r.stat)
        if s not in fbq367.STATS_NBA:
            continue
        psm = float(r.prior_sum_min) if np.isfinite(r.prior_sum_min) else 0.0
        pss = float(getattr(r, f"prior_sum_{s}")) if np.isfinite(getattr(r, f"prior_sum_{s}")) else 0.0
        rate = (pss + fbq367.K_SHRINK_RATE * lr[s]) / (psm + fbq367.K_SHRINK_RATE)
        rate = float(np.clip(rate, 1e-4, 5.0))
        st_rows.append({"pid": str(r.pid), "stat": s, "rate": rate,
                        "r": disp[s]["r"], "scale": disp[s]["scale"],
                        "row_idx": 0, "is_home": int(r.home)})
    if not st_rows:
        return None
    stats_df = pd.DataFrame(st_rows).drop_duplicates(["pid", "stat"])
    sim = fbq367.sim_nba_game({"players": pl, "stats": stats_df}, sp, pace, params, rng, N)
    return sim


def collect_nba_pairs(fold, base, d, pf, tg, params):
    test = fold["test"]
    tr = d[d["season"] == test].reset_index(drop=True).copy()
    max_games = 20 if SMOKE else int(os.environ.get("FBQ376_MAX_GAMES","180"))
    gids = tr.sort_values(["date","gid"])["gid"].drop_duplicates().head(max_games)
    tr = tr[tr["gid"].isin(gids)].reset_index(drop=True)
    rng = np.random.default_rng(SEED + (1001 if fold["name"] == "F1" else 2002))
    pair_rows = []
    spread_rows = []
    n_games = 0
    for gi, (gid, g) in enumerate(tr.groupby("gid", sort=False)):
        if SMOKE and gi >= 20:
            break
        sim = nba_sim_game_counts(g, params, rng, N_SIM)
        if sim is None:
            continue
        n_games += 1
        counts_raw = sim["counts"]  # sorted in fbq367; but we need raw for joint? fbq367 stores sorted only
        # fbq367 sim_nba_game returns sorted counts in "sorted" and raw in "counts" (unsorted floats)
        # actually in code: counts[(pid,st)] = c.astype(np.float32); sorted_counts[...] = np.sort(c)
        counts_raw = sim["counts"]
        # build events
        ev = []
        for r in g.itertuples(index=False):
            key = (str(r.pid), str(r.stat))
            if key not in counts_raw:
                continue
            Tmain = int(math.ceil(float(r.line) - 1e-9))
            arr = counts_raw[key]
            ev.append({
                "pid": str(r.pid), "team": str(r.team), "is_home": int(r.home),
                "stat": str(r.stat), "T": Tmain, "arr": arr,
                "y": float(r.over), "p_mkt": float(np.clip(r.nv_over, 1e-6, 1 - 1e-6)),
                "date": str(r.date),
            })
        # teammate pairs cap 25/game
        npp = 0
        for a in range(len(ev)):
            if npp >= 15:
                break
            for b in range(a + 1, len(ev)):
                ea, eb = ev[a], ev[b]
                if ea["team"] != eb["team"] or ea["pid"] == eb["pid"]:
                    continue
                yj = float(ea["y"] * eb["y"])
                p_ind = float(ea["p_mkt"] * eb["p_mkt"])
                sk = sklar_joint_from_counts(None, ea["arr"], eb["arr"], ea["p_mkt"], eb["p_mkt"])
                pair_rows.append({
                    "sport": "NBA", "fold": fold["name"], "pair_type": "teammate_pairs",
                    "gid": str(gid), "date": ea["date"],
                    "stat_a": ea["stat"], "stat_b": eb["stat"],
                    "pA_mkt": ea["p_mkt"], "pB_mkt": eb["p_mkt"],
                    "yA": ea["y"], "yB": eb["y"], "y_joint": yj,
                    "p_ind": p_ind, **sk,
                })
                npp += 1
                if npp >= 15:
                    break
        # spread x prop: use home cover from sim["cover_home"] as binary trajectory
        home_rows = g[g["home"].fillna(0).astype(int) == 1]
        if len(home_rows):
            sp = float(g["spread_proxy_home"].iloc[0])
            hm_actual = float(home_rows["margin_actual"].iloc[0])
            actual_home_cover = hm_actual > sp
            cover = sim["cover_home"].astype(np.float32)
            for ea in ev[:15]:
                is_h = ea["is_home"]
                team_bool = cover if is_h == 1 else (1.0 - cover)
                team_act = actual_home_cover if is_h == 1 else (not actual_home_cover)
                pA = 0.5  # spread proxy baseline
                pB = ea["p_mkt"]
                # Sklar for binary team event x count event
                # threshold team: P(team_bool>=0.5)=pA_mkt ; use market 0.5
                # joint under empirical: mean(team_bool * (arr>=tB))
                tB = quantile_threshold_from_sorted(np.sort(ea["arr"]), pB)
                pAB = float(np.mean((team_bool > 0.5) & (ea["arr"] >= tB)))
                # pseudo-observations for binary? use binary as 0/1 with jitter for rank only diagnostic
                jitter = (np.arange(len(team_bool)) % 7) * 1e-6
                u = rank01(team_bool + jitter)
                v = rank01(ea["arr"])
                tau = None
                try:
                    from scipy.stats import kendalltau
                    idx = np.linspace(0, len(u)-1, min(len(u), 500), dtype=int)
                    tau = float(kendalltau(u[idx], v[idx]).correlation)
                except Exception:
                    pass
                lamL, lamU = tail_dependence(u, v, 0.1)
                spread_rows.append({
                    "sport": "NBA", "fold": fold["name"], "pair_type": "spread_x_prop",
                    "gid": str(gid), "date": ea["date"],
                    "stat_a": "spread_cover", "stat_b": ea["stat"],
                    "pA_mkt": pA, "pB_mkt": pB,
                    "yA": float(team_act), "yB": ea["y"], "y_joint": float(team_act * ea["y"]),
                    "p_ind": float(pA * pB), "pAB_sklar": pAB,
                    "pA_sim_at_mkt": float(np.mean(team_bool > 0.5)),
                    "pB_sim_at_mkt": float(np.mean(ea["arr"] >= tB)),
                    "tA": 0.5, "tB": tB,
                    "kendall_tau": safe(tau), "lambda_L_10": lamL, "lambda_U_10": lamU,
                })
        if (gi + 1) % 100 == 0:
            log(f"    NBA {fold['name']} {gi+1} games, pairs={len(pair_rows)} spread={len(spread_rows)}")
    log(f"  NBA {fold['name']}: games={n_games} teammate_pairs={len(pair_rows)} spread_x_prop={len(spread_rows)}")
    return pd.DataFrame(pair_rows), pd.DataFrame(spread_rows)


def nhl_sim_game_counts(g, params, rng, N):
    cpm = float(g["close_p_ml_ds"].dropna().iloc[0]) if g["close_p_ml_ds"].notna().any() else 0.5
    ctot = float(g["close_tot_ds"].dropna().iloc[0]) if g["close_tot_ds"].notna().any() else 6.0
    pl = g.drop_duplicates("pid")[["pid", "team_ds", "home_ds", "toi_prior_ds", "close_p_ml_ds",
                                  "close_tot_ds", "team_sog_f10_ds"]].copy()
    pl["pid"] = pl["pid"].astype(str)
    pl["is_home"] = pl["home_ds"].fillna(0).astype(int)
    pl["team_sog_f10"] = pl["team_sog_f10_ds"].fillna(30.0)
    pl["cur_toi_ds"] = pl["toi_prior_ds"]
    disp = params["dispersion"]
    st_rows = []
    for r in g.itertuples(index=False):
        st = str(r.stat)
        if st == "points":
            st_rows.append({"pid": str(r.pid), "stat": "points", "rate": 0.0,
                            "r": disp["goals"]["r"], "scale": 1.0, "is_home": int(r.home_ds),
                            "goal_rate": float(r.goal_rate60_prior_ds) if np.isfinite(r.goal_rate60_prior_ds) else 0.0,
                            "assist_rate": float(r.assist_rate60_prior_ds) if np.isfinite(r.assist_rate60_prior_ds) else 0.0})
        elif st == "sog":
            st_rows.append({"pid": str(r.pid), "stat": "sog",
                            "rate": float(r.sog_rate60_prior_ds) if np.isfinite(r.sog_rate60_prior_ds) else 0.0,
                            "r": disp["sog"]["r"], "scale": disp["sog"]["scale"],
                            "is_home": int(r.home_ds), "goal_rate": 0.0, "assist_rate": 0.0})
        elif st == "goals":
            st_rows.append({"pid": str(r.pid), "stat": "goals",
                            "rate": float(r.goal_rate60_prior_ds) if np.isfinite(r.goal_rate60_prior_ds) else 0.0,
                            "r": disp["goals"]["r"], "scale": disp["goals"]["scale"],
                            "is_home": int(r.home_ds), "goal_rate": 0.0, "assist_rate": 0.0})
    if not st_rows:
        return None
    stats_df = pd.DataFrame(st_rows).drop_duplicates(["pid", "stat"])
    sim = fbq367.sim_nhl_game({"players": pl, "stats": stats_df}, cpm, ctot, params, rng, N)
    return sim, cpm, ctot


def collect_nhl_pairs(fold, m, params):
    test = fold["test"]
    tr = m[m["season"] == test].reset_index(drop=True).copy()
    max_games = 20 if SMOKE else int(os.environ.get("FBQ376_MAX_GAMES","120"))
    gids = tr.sort_values(["date","gid"])["gid"].drop_duplicates().head(max_games)
    tr = tr[tr["gid"].isin(gids)].reset_index(drop=True)
    rng = np.random.default_rng(SEED + (3003 if fold["name"] == "F1" else 4004))
    pair_rows = []
    team_rows = []
    n_games = 0
    for gi, (gid, g) in enumerate(tr.groupby("gid", sort=False)):
        if SMOKE and gi >= 20:
            break
        res = nhl_sim_game_counts(g, params, rng, N_SIM)
        if res is None:
            continue
        sim, cpm, ctot = res
        n_games += 1
        counts = sim["counts"]  # sorted in fbq367
        # unsort? we need raw arrays for joint. fbq367 stores sorted in place at end.
        # We can reconstruct by using sorted + random permutation? No - breaks joint.
        # Fix: recompute using a local sim that preserves raw. Easier: monkey-patch approach not clean.
        # Instead, re-run local copy of sim logic? Too much code.
        # Pragmatic: use rank-based copula from sorted is wrong. Need raw.
        # So: call sim_nhl_game but intercept before sort. We'll replicate small wrapper.
        pass
    # Need raw counts; reimplement wrapper
    return pd.DataFrame(pair_rows), pd.DataFrame(team_rows)


def nhl_sim_game_counts_raw(g, params, rng, N):
    # copy of fbq367.sim_nhl_game but returns raw counts (unsorted)
    cpm = float(g["close_p_ml_ds"].dropna().iloc[0]) if g["close_p_ml_ds"].notna().any() else 0.5
    ctot = float(g["close_tot_ds"].dropna().iloc[0]) if g["close_tot_ds"].notna().any() else 6.0
    pl = g.drop_duplicates("pid")[["pid", "team_ds", "home_ds", "toi_prior_ds", "close_p_ml_ds",
                                  "close_tot_ds", "team_sog_f10_ds"]].copy()
    pl["pid"] = pl["pid"].astype(str)
    pl["is_home"] = pl["home_ds"].fillna(0).astype(int)
    pl["team_sog_f10"] = pl["team_sog_f10_ds"].fillna(30.0)
    pl["cur_toi_ds"] = pl["toi_prior_ds"]
    disp = params["dispersion"]
    st_rows = []
    for r in g.itertuples(index=False):
        st = str(r.stat)
        if st == "points":
            st_rows.append({"pid": str(r.pid), "stat": "points", "rate": 0.0,
                            "r": disp["goals"]["r"], "scale": 1.0, "is_home": int(r.home_ds),
                            "goal_rate": float(r.goal_rate60_prior_ds) if np.isfinite(r.goal_rate60_prior_ds) else 0.0,
                            "assist_rate": float(r.assist_rate60_prior_ds) if np.isfinite(r.assist_rate60_prior_ds) else 0.0})
        elif st == "sog":
            st_rows.append({"pid": str(r.pid), "stat": "sog",
                            "rate": float(r.sog_rate60_prior_ds) if np.isfinite(r.sog_rate60_prior_ds) else 0.0,
                            "r": disp["sog"]["r"], "scale": disp["sog"]["scale"],
                            "is_home": int(r.home_ds), "goal_rate": 0.0, "assist_rate": 0.0})
        elif st == "goals":
            st_rows.append({"pid": str(r.pid), "stat": "goals",
                            "rate": float(r.goal_rate60_prior_ds) if np.isfinite(r.goal_rate60_prior_ds) else 0.0,
                            "r": disp["goals"]["r"], "scale": disp["goals"]["scale"],
                            "is_home": int(r.home_ds), "goal_rate": 0.0, "assist_rate": 0.0})
    if not st_rows:
        return None, cpm, ctot
    stats_df = pd.DataFrame(st_rows).drop_duplicates(["pid", "stat"])
    sim = fbq367.sim_nhl_game({"players": pl, "stats": stats_df}, cpm, ctot, params, rng, N)
    # sim["counts"] is sorted by fbq367. We need raw. Workaround: unsort is impossible.
    # Instead modify: simulate manually here by calling internal pieces? No.
    # Practical fix: use the fact that for joint, we can recompute with same rng state? No.
    # Best fix: reimplement nhl sim raw inline (small).
    return sim, cpm, ctot

def sim_nhl_game_raw(rows, close_p_ml, close_tot, params, rng, N):
    # NHL sim preserving raw counts (adapted from fbq367)
    mu_t = float(np.clip(params["tot_a"] + params["tot_b"] * close_tot, 3.5, 9.0))
    p_home_ml = float(np.clip(close_p_ml, 0.02, 0.98))
    z = float(norm.ppf(p_home_ml))
    diff = float(np.clip(params["diff_c0"] + params["diff_c1"] * math.sqrt(mu_t) * z, -3.0, 3.0))
    lam_h = max(0.15, (mu_t + diff) / 2.0)
    lam_a = max(0.15, (mu_t - diff) / 2.0)
    H = np.zeros((N, 6), dtype=np.float32)
    A = np.zeros((N, 6), dtype=np.float32)
    for s in range(6):
        tempo = np.clip(rng.normal(1.0, 0.08, N), 0.75, 1.3)
        H[:, s] = rng.poisson(lam_h / 6.0 * tempo)
        A[:, s] = rng.poisson(lam_a / 6.0 * tempo)
    m5 = H[:, :5].sum(axis=1) - A[:, :5].sum(axis=1)
    p_en = np.where(np.abs(m5) == 1, 0.45, np.where(np.abs(m5) == 2, 0.22, 0.0))
    en = rng.random(N) < p_en
    if en.any():
        H[en & (m5 > 0), 5] += 1.0
        A[en & (m5 < 0), 5] += 1.0
    Hg = H.sum(axis=1); Ag = A.sum(axis=1)
    ot = (Hg - Ag) == 0
    if ot.any():
        n_ot = int(ot.sum())
        ot_h = rng.poisson(lam_h * 5.0 / 60.0 * 1.35, n_ot)
        ot_a = rng.poisson(lam_a * 5.0 / 60.0 * 1.35, n_ot)
        Hg[ot] += ot_h; Ag[ot] += ot_a
        tied = np.where(ot)[0][ot_h == ot_a]
        if len(tied):
            so_home = rng.random(len(tied)) < np.clip(p_home_ml, 0.35, 0.65)
            Hg[tied[so_home]] += 1.0
            Ag[tied[~so_home]] += 1.0
    M = Hg - Ag
    home_win = M > 0
    exp_h = max(lam_h, 0.2); exp_a = max(lam_a, 0.2)
    f_goal_h = np.clip(Hg / exp_h, 0.3, 2.8)
    f_goal_a = np.clip(Ag / exp_a, 0.3, 2.8)
    pl = rows["players"].copy()
    P = len(pl)
    if P == 0:
        return {"raw": {}, "home_win": home_win, "M": M}
    toi_col = "toi_prior" if "toi_prior" in pl.columns else "toi_prior_ds"
    toi0 = pl[toi_col].fillna(pl["cur_toi_ds"] if "cur_toi_ds" in pl.columns else 13.0).fillna(13.0)
    toi0 = np.clip(toi0.to_numpy(float), 3.0, 30.0)
    med_toi = float(np.median(toi0))
    p_stint = np.clip(toi0 / 60.0, 0.05, 0.92)
    top = toi0 >= med_toi
    minutes = np.zeros((P, N), dtype=np.float32)
    mpath = np.cumsum(H - A, axis=1)
    for s in range(6):
        p_s = p_stint[:, None].astype(np.float32).copy()
        if s >= 4:
            m_abs = np.abs(mpath[:, s - 1])[None, :]
            over = (m_abs >= 3)
            shift = np.where(top[:, None], 0.85, 1.12).astype(np.float32)
            p_s = np.where(over, np.clip(p_s * shift, 0, 1), p_s)
        on = rng.random((P, N), dtype=np.float32) < p_s
        minutes += 10.0 * on
    if ot.any():
        add_rate = np.where(top, 0.72, 0.30)[:, None].astype(np.float32)
        on_ot = rng.random((P, N), dtype=np.float32) < add_rate
        minutes += np.where(ot[None, :] & on_ot, 2.0, 0.0).astype(np.float32)
    minutes = np.clip(minutes, 0.0, 34.0)
    pid_to_i = {str(pid): i for i, pid in enumerate(pl["pid"].astype(str))}
    is_home_map = dict(zip(pl["pid"].astype(str), pl["is_home"].astype(int)))
    tsof_map = dict(zip(pl["pid"].astype(str), pl["team_sog_f10"].fillna(30.0).astype(float)))
    sog_exp = {"h": [], "a": []}
    for pid, th in is_home_map.items():
        v = float(np.clip(tsof_map.get(pid, 30.0), 20.0, 42.0))
        (sog_exp["h"] if th == 1 else sog_exp["a"]).append(v)
    exp_sog_h = float(np.mean(sog_exp["h"])) if sog_exp["h"] else 30.0
    exp_sog_a = float(np.mean(sog_exp["a"])) if sog_exp["a"] else 30.0
    f_sog_h = np.clip(rng.normal(exp_sog_h, 5.0, N), 15, 55) / max(exp_sog_h, 1.0)
    f_sog_a = np.clip(rng.normal(exp_sog_a, 5.0, N), 15, 55) / max(exp_sog_a, 1.0)
    raw = {}
    for rec in rows["stats"].itertuples(index=False):
        pid = str(rec.pid); i = pid_to_i[pid]; is_h = int(rec.is_home)
        gf = f_goal_h if is_h == 1 else f_goal_a
        sf = f_sog_h if is_h == 1 else f_sog_a
        st = rec.stat
        if st == "goals":
            lam = np.maximum(rec.scale * rec.rate * minutes[i] / 60.0 * gf, 1e-6)
            r = max(float(rec.r), 0.5)
            raw[(pid, st)] = rng.poisson(rng.gamma(shape=r, scale=lam / r)).astype(np.float32)
        elif st == "assists":
            lam = np.maximum(rec.scale * rec.rate * minutes[i] / 60.0 * gf, 1e-6)
            r = max(float(rec.r), 0.5)
            raw[(pid, st)] = rng.poisson(rng.gamma(shape=r, scale=lam / r)).astype(np.float32)
        elif st == "points":
            if (pid, "goals") not in raw:
                rg = params["dispersion"]["goals"]
                lam = np.maximum(rg["scale"] * rec.goal_rate * minutes[i] / 60.0 * gf, 1e-6)
                r = max(float(rg["r"]), 0.5)
                raw[(pid, "goals")] = rng.poisson(rng.gamma(shape=r, scale=lam / r)).astype(np.float32)
            if (pid, "assists") not in raw:
                ra = params["dispersion"]["assists"]
                lam = np.maximum(ra["scale"] * rec.assist_rate * minutes[i] / 60.0 * gf, 1e-6)
                r = max(float(ra["r"]), 0.5)
                raw[(pid, "assists")] = rng.poisson(rng.gamma(shape=r, scale=lam / r)).astype(np.float32)
            raw[(pid, "points")] = (raw[(pid, "goals")] + raw[(pid, "assists")]).astype(np.float32)
        elif st == "sog":
            lam = np.maximum(rec.scale * rec.rate * minutes[i] / 60.0 * sf, 1e-6)
            r = max(float(rec.r), 0.5)
            raw[(pid, "sog")] = rng.poisson(rng.gamma(shape=r, scale=lam / r)).astype(np.float32)
    return {"raw": raw, "home_win": home_win, "M": M, "is_home_map": is_home_map}

def collect_nhl_pairs(fold, m, params):
    test = fold["test"]
    tr = m[m["season"] == test].reset_index(drop=True).copy()
    max_games = 20 if SMOKE else int(os.environ.get("FBQ376_MAX_GAMES","120"))
    gids = tr.sort_values(["date","gid"])["gid"].drop_duplicates().head(max_games)
    tr = tr[tr["gid"].isin(gids)].reset_index(drop=True)
    rng = np.random.default_rng(SEED + (5005 if fold["name"] == "F1" else 6006))
    pair_rows = []
    team_rows = []
    n_games = 0
    for gi, (gid, g) in enumerate(tr.groupby("gid", sort=False)):
        if SMOKE and gi >= 20:
            break
        g = g.reset_index().rename(columns={"index": "orig_idx"})
        cpm = float(g["close_p_ml_ds"].dropna().iloc[0]) if g["close_p_ml_ds"].notna().any() else 0.5
        ctot = float(g["close_tot_ds"].dropna().iloc[0]) if g["close_tot_ds"].notna().any() else 6.0
        pl = g.drop_duplicates("pid")[["pid", "team_ds", "home_ds", "toi_prior_ds", "close_p_ml_ds",
                                      "close_tot_ds", "team_sog_f10_ds"]].copy()
        pl["pid"] = pl["pid"].astype(str)
        pl["is_home"] = pl["home_ds"].fillna(0).astype(int)
        pl["team_sog_f10"] = pl["team_sog_f10_ds"].fillna(30.0)
        pl["cur_toi_ds"] = pl["toi_prior_ds"]
        disp = params["dispersion"]
        st_rows = []
        for r in g.itertuples(index=False):
            st = str(r.stat)
            if st == "points":
                st_rows.append({"pid": str(r.pid), "stat": "points", "rate": 0.0,
                                "r": disp["goals"]["r"], "scale": 1.0, "is_home": int(r.home_ds),
                                "goal_rate": float(r.goal_rate60_prior_ds) if np.isfinite(r.goal_rate60_prior_ds) else 0.0,
                                "assist_rate": float(r.assist_rate60_prior_ds) if np.isfinite(r.assist_rate60_prior_ds) else 0.0})
            elif st == "sog":
                st_rows.append({"pid": str(r.pid), "stat": "sog",
                                "rate": float(r.sog_rate60_prior_ds) if np.isfinite(r.sog_rate60_prior_ds) else 0.0,
                                "r": disp["sog"]["r"], "scale": disp["sog"]["scale"],
                                "is_home": int(r.home_ds), "goal_rate": 0.0, "assist_rate": 0.0})
            elif st == "goals":
                st_rows.append({"pid": str(r.pid), "stat": "goals",
                                "rate": float(r.goal_rate60_prior_ds) if np.isfinite(r.goal_rate60_prior_ds) else 0.0,
                                "r": disp["goals"]["r"], "scale": disp["goals"]["scale"],
                                "is_home": int(r.home_ds), "goal_rate": 0.0, "assist_rate": 0.0})
        if not st_rows:
            continue
        stats_df = pd.DataFrame(st_rows).drop_duplicates(["pid", "stat"])
        sim = sim_nhl_game_raw({"players": pl, "stats": stats_df}, cpm, ctot, params, rng, N_SIM)
        if sim is None:
            continue
        n_games += 1
        raw = sim["raw"]
        ev = []
        for r in g.itertuples(index=False):
            key = (str(r.pid), str(r.stat))
            if key not in raw:
                continue
            Tm = int(math.ceil(float(r.line) - 1e-9))
            arr = raw[key]
            ev.append({"pid": str(r.pid), "team": str(r.team_ds), "is_home": int(r.home_ds),
                       "stat": str(r.stat), "T": Tm, "arr": arr,
                       "y": float(r.y), "p_mkt": float(np.clip(r.market_p, 1e-6, 1 - 1e-6)),
                       "date": str(r.date)})
        npp = 0
        for a in range(len(ev)):
            if npp >= 15:
                break
            for b in range(a + 1, len(ev)):
                ea, eb = ev[a], ev[b]
                if ea["team"] != eb["team"] or ea["pid"] == eb["pid"]:
                    continue
                yj = float(ea["y"] * eb["y"])
                sk = sklar_joint_from_counts(None, ea["arr"], eb["arr"], ea["p_mkt"], eb["p_mkt"])
                pair_rows.append({"sport": "NHL", "fold": fold["name"], "pair_type": "teammate_pairs",
                                  "gid": str(gid), "date": ea["date"],
                                  "stat_a": ea["stat"], "stat_b": eb["stat"],
                                  "pA_mkt": ea["p_mkt"], "pB_mkt": eb["p_mkt"],
                                  "yA": ea["y"], "yB": eb["y"], "y_joint": yj,
                                  "p_ind": float(ea["p_mkt"] * eb["p_mkt"]), **sk})
                npp += 1
                if npp >= 15:
                    break
        # team_x_prop: home win x prop
        gu = g.drop_duplicates("pid")
        hgoal = gu.loc[gu["home_ds"].fillna(0).astype(int) == 1, "y_goals_ds"].dropna()
        agoal = gu.loc[gu["home_ds"].fillna(0).astype(int) == 0, "y_goals_ds"].dropna()
        if len(hgoal) and len(agoal):
            hg = float(gu.loc[gu["home_ds"].fillna(0).astype(int) == 1, "y_goals_ds"].sum())
            ag = float(gu.loc[gu["home_ds"].fillna(0).astype(int) == 0, "y_goals_ds"].sum())
            home_won = hg > ag
            team_bool = sim["home_win"].astype(np.float32)
            for ea in ev[:15]:
                is_h = ea["is_home"]
                tb = team_bool if is_h == 1 else (1.0 - team_bool)
                ta = home_won if is_h == 1 else (not home_won)
                pA = float(np.clip(cpm if is_h == 1 else (1.0 - cpm), 1e-6, 1 - 1e-6))
                pB = ea["p_mkt"]
                tB = quantile_threshold_from_sorted(np.sort(ea["arr"]), pB)
                pAB = float(np.mean((tb > 0.5) & (ea["arr"] >= tB)))
                jitter = (np.arange(len(tb)) % 7) * 1e-6
                u = rank01(tb + jitter); v = rank01(ea["arr"])
                tau = None
                try:
                    from scipy.stats import kendalltau
                    idx = np.linspace(0, len(u)-1, min(len(u), 500), dtype=int)
                    tau = float(kendalltau(u[idx], v[idx]).correlation)
                except Exception:
                    pass
                lamL, lamU = tail_dependence(u, v, 0.1)
                team_rows.append({"sport": "NHL", "fold": fold["name"], "pair_type": "team_x_prop",
                                  "gid": str(gid), "date": ea["date"],
                                  "stat_a": "team_win", "stat_b": ea["stat"],
                                  "pA_mkt": pA, "pB_mkt": pB,
                                  "yA": float(ta), "yB": ea["y"], "y_joint": float(ta * ea["y"]),
                                  "p_ind": float(pA * pB), "pAB_sklar": pAB,
                                  "pA_sim_at_mkt": float(np.mean(tb > 0.5)),
                                  "pB_sim_at_mkt": float(np.mean(ea["arr"] >= tB)),
                                  "tA": 0.5, "tB": tB,
                                  "kendall_tau": safe(tau), "lambda_L_10": lamL, "lambda_U_10": lamU})
        if (gi + 1) % 50 == 0:
            log(f"    NHL {fold['name']} {gi+1} games, pairs={len(pair_rows)} team={len(team_rows)}")
    log(f"  NHL {fold['name']}: games={n_games} teammate_pairs={len(pair_rows)} team_x_prop={len(team_rows)}")
    return pd.DataFrame(pair_rows), pd.DataFrame(team_rows)

# ------------------------- parametric copula fitting & scoring -------------------------

def fit_copula_params(train_pairs):
    # fit global rho/nu/theta from training pair outcomes using marginal-market-anchored probabilities
    # Use method-of-moments from empirical Kendall tau on simulated copula (median across pairs) as rho proxy.
    # This avoids leaking test outcomes; it uses sim structure only.
    if len(train_pairs) == 0:
        return {"rho": 0.1, "nu": 5.0, "theta_clayton": 0.2, "theta_gumbel": 1.1, "tau_med": 0.05}
    taus = pd.to_numeric(train_pairs["kendall_tau"], errors="coerce").dropna()
    tau_med = float(np.clip(taus.median(), -0.2, 0.8)) if len(taus) else 0.05
    rho = gaussian_rho_from_tau(tau_med)
    # nu: coarse profile by joint logloss on train using market marginals
    best_nu, best_ll = 5.0, 1e18
    for nu in [3, 4, 5, 7, 10, 20]:
        ll = 0.0; n = 0
        samp = train_pairs.sample(min(len(train_pairs), 1500), random_state=SEED) if len(train_pairs) > 1500 else train_pairs
        for r in samp.itertuples(index=False):
            p = student_t_copula_joint(r.pA_mkt, r.pB_mkt, rho, nu)
            p = float(np.clip(p, 1e-6, 1 - 1e-6))
            y = float(r.y_joint)
            ll += -(y * math.log(p) + (1 - y) * math.log(1 - p))
            n += 1
        if n and ll / n < best_ll:
            best_ll, best_nu = ll / n, nu
    return {
        "rho": rho, "nu": float(best_nu),
        "theta_clayton": float(clayton_theta_from_tau(max(tau_med, 1e-4))),
        "theta_gumbel": float(gumbel_theta_from_tau(max(tau_med, 1e-4))),
        "tau_med": tau_med,
        "n_train_pairs_for_fit": int(len(train_pairs)),
    }


def score_joint_models(df, cop, seed, label):
    if df is None or len(df) == 0:
        return None, []
    rows = []
    for r in df.itertuples(index=False):
        pA, pB = _clip01(r.pA_mkt), _clip01(r.pB_mkt)
        y = float(r.y_joint)
        p_ind = float(np.clip(pA * pB, 1e-6, 1 - 1e-6))
        p_skl = float(np.clip(r.pAB_sklar, 1e-6, 1 - 1e-6))
        p_gau = float(np.clip(gaussian_copula_joint(pA, pB, cop["rho"]), 1e-6, 1 - 1e-6))
        p_t = float(np.clip(student_t_copula_joint(pA, pB, cop["rho"], cop["nu"]), 1e-6, 1 - 1e-6))
        p_cl = float(np.clip(clayton_copula_joint(pA, pB, cop["theta_clayton"]), 1e-6, 1 - 1e-6))
        p_gu = float(np.clip(gumbel_copula_joint(pA, pB, cop["theta_gumbel"]), 1e-6, 1 - 1e-6))
        rows.append({"gid": r.gid, "date": r.date, "y": y,
                     "p_ind": p_ind, "p_sklar": p_skl, "p_gauss": p_gau,
                     "p_t": p_t, "p_clayton": p_cl, "p_gumbel": p_gu})
    ev = pd.DataFrame(rows)
    models = ["sklar", "gauss", "t", "clayton", "gumbel"]
    res = {"label": label, "n": int(len(ev)), "n_games": int(ev["gid"].nunique()), "n_dates": int(ev["date"].nunique()),
           "hit_rate": float(ev["y"].mean())}
    tests = []
    for mname in models:
        pm = np.clip(ev[f"p_{mname}"].to_numpy(float), 1e-6, 1 - 1e-6)
        pi = np.clip(ev["p_ind"].to_numpy(float), 1e-6, 1 - 1e-6)
        y = ev["y"].to_numpy(float)
        bm = float(np.mean((pm - y) ** 2)); bi = float(np.mean((pi - y) ** 2))
        llm = float(-np.mean(y * np.log(pm) + (1 - y) * np.log(1 - pm)))
        lli = float(-np.mean(y * np.log(pi) + (1 - y) * np.log(1 - pi)))
        db = (pm - y) ** 2 - (pi - y) ** 2
        dl = (-(y * np.log(pm) + (1 - y) * np.log(1 - pm))) - (-(y * np.log(pi) + (1 - y) * np.log(1 - pi)))
        gid = ev["gid"].astype(str).to_numpy(); date = ev["date"].astype(str).to_numpy()
        mr = {"brier": bm, "brier_ind": bi, "dBrier": float(db.mean()),
              "logloss": llm, "logloss_ind": lli, "dLogLoss": float(dl.mean())}
        for tag, arr, cl in [("dBrier_gid", db, gid), ("dBrier_date", db, date),
                             ("dLogLoss_gid", dl, gid), ("dLogLoss_date", dl, date)]:
            rr = boot_mean_cluster(arr, cl, seed + hash((label, mname, tag)) % 100000)
            mr[tag] = rr
            tests.append({"test": f"{label}|{mname}|{tag}", "model": mname, "baseline": "independence",
                          "estimate": rr["estimate"], "ci95": rr["ci95"], "p": rr["p_bad"],
                          "n": len(ev), "n_clusters": rr["n_clusters"]})
        res[mname] = mr
    # head-to-head: sklar vs each parametric
    y = ev["y"].to_numpy(float); gid = ev["gid"].astype(str).to_numpy(); date = ev["date"].astype(str).to_numpy()
    ps = np.clip(ev["p_sklar"].to_numpy(float), 1e-6, 1 - 1e-6)
    for other in ["gauss", "t", "clayton", "gumbel"]:
        po = np.clip(ev[f"p_{other}"].to_numpy(float), 1e-6, 1 - 1e-6)
        db = (ps - y) ** 2 - (po - y) ** 2
        dl = (-(y * np.log(ps) + (1 - y) * np.log(1 - ps))) - (-(y * np.log(po) + (1 - y) * np.log(1 - po)))
        for tag, arr, cl in [("dBrier_gid", db, gid), ("dBrier_date", db, date),
                             ("dLogLoss_gid", dl, gid), ("dLogLoss_date", dl, date)]:
            rr = boot_mean_cluster(arr, cl, seed + hash((label, "sklar_vs_"+other, tag)) % 100000)
            tests.append({"test": f"{label}|sklar_vs_{other}|{tag}", "model": "sklar", "baseline": other,
                          "estimate": rr["estimate"], "ci95": rr["ci95"], "p": rr["p_bad"],
                          "n": len(ev), "n_clusters": rr["n_clusters"]})
    return res, tests

# ------------------------- F3 real Kalshi combo evaluation -------------------------

def load_real_combos_dec2026():
    recs = []
    if not COMBO_JSONL.exists():
        return recs
    with open(COMBO_JSONL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            placed = str(d.get("placed_at", ""))
            if not placed.startswith("2026-12"):
                continue
            recs.append(d)
    return recs


def eval_f3_real_combos():
    # zero-refit real Kalshi combo check using stored combo asks and independence baseline.
    # We cannot re-sim raw joint for real combo legs without full lineup context per combo;
    # so we report honest proxy: compare implied combo ask to product-of-leg-asks and independence.
    # Also compute lift stats from F1/F2 pair models as the structural signal.
    combos = load_real_combos_dec2026()
    rows = []
    for d in combos:
        legs = d.get("legs", []) or []
        if len(legs) != 2:
            continue
        l1, l2 = legs
        ask = d.get("ask")
        if ask is None:
            continue
        ask = float(ask)
        # leg asks
        a1 = l1.get("ask"); a2 = l2.get("ask")
        if a1 is None or a2 is None:
            continue
        a1 = float(a1); a2 = float(a2)
        spread = float(d.get("spread", 1.0)) if d.get("spread") is not None else None
        live = any(bool(lg.get("live")) for lg in legs)
        # outcome: need both legs hit. real_kalshi_combos may have 'won'/'payout'
        won = d.get("won")
        payout = d.get("payout")
        y = None
        if won is not None:
            y = float(bool(won))
        elif payout is not None:
            y = 1.0 if float(payout) > 0 else 0.0
        rows.append({
            "date": str(d.get("slate_date", ""))[:10],
            "combo_id": str(d.get("id", d.get("combo_id", ""))),
            "sport": str(l1.get("sport", "")).lower(),
            "ask": ask, "leg1_ask": a1, "leg2_ask": a2,
            "ind_ask_proxy": a1 * a2,
            "spread": spread, "live": live, "y": y,
            "n_legs": 2,
        })
    df = pd.DataFrame(rows)
    if len(df) == 0:
        return {"n_combos": 0, "note": "no Dec-2026 2-leg real combos with outcomes found"}, []
    # filters
    df["spread"] = pd.to_numeric(df["spread"], errors="coerce")
    liq = df[(df["spread"].fillna(1.0) <= SPREAD_MAX + 1e-9) & (~df["live"])].copy()
    res = {"n_combos_total": int(len(df)), "n_liquid_nonlive_spread_le_0_05": int(len(liq))}
    tests = []
    # outcome-based ROI if available
    scored = liq[liq["y"].notna()].copy()
    res["n_with_outcome"] = int(len(scored))
    if len(scored):
        # buy at ask, fee on fill price
        cost = scored["ask"].to_numpy(float) + kalshi_fee(scored["ask"].to_numpy(float))
        hit = scored["y"].to_numpy(float)
        roi = float((hit - cost).sum() / cost.sum()) if cost.sum() > 0 else None
        res["actual_combo_roi_all_liquid"] = roi
        # clustered by date
        rr = fbq367.boot_roi_cluster(hit, cost, np.ones(len(scored), dtype=bool), scored["date"].astype(str).to_numpy(), SEED + 7777)
        res["actual_combo_roi_date_cluster"] = rr
        tests.append({"test": "F3_dec2026_real_combo|actual_roi_date", "estimate": rr.get("roi"), "ci95": rr.get("ci95"), "p": rr.get("p_le0"), "n": len(scored), "n_clusters": rr.get("n_clusters")})
        # haircuts
        for h in [0.618, 0.75, 0.85, 1.0]:
            # haircut on edge proxy: treat ind_ask_proxy*h as fair-ish; buy only when ask < ind_ask_proxy*h? not enough info
            pass
        # report ask vs independence ask proxy
        res["mean_ask"] = float(scored["ask"].mean())
        res["mean_ind_ask_proxy"] = float(scored["ind_ask_proxy"].mean())
        res["mean_ask_minus_ind_proxy"] = float((scored["ask"] - scored["ind_ask_proxy"]).mean())
    else:
        res["note"] = "Dec-2026 real combos found but no outcome/settlement field; reporting descriptive ask structure only (no ROI claim)."
        if len(liq):
            res["mean_ask"] = float(liq["ask"].mean())
            res["mean_ind_ask_proxy"] = float(liq["ind_ask_proxy"].mean())
            res["mean_ask_minus_ind_proxy"] = float((liq["ask"] - liq["ind_ask_proxy"]).mean())
            res["sports"] = liq["sport"].value_counts().to_dict()
    return res, tests

# ------------------------- main -------------------------

def summarize_pair_df(df):
    if df is None or len(df) == 0:
        return {"n": 0}
    d = df.copy()
    d["lift_sklar"] = d["pAB_sklar"] / np.clip(d["p_ind"], 1e-9, None)
    return {
        "n_pairs": int(len(d)),
        "n_games": int(d["gid"].nunique()),
        "n_dates": int(d["date"].nunique()),
        "mean_pA_mkt": float(d["pA_mkt"].mean()),
        "mean_pB_mkt": float(d["pB_mkt"].mean()),
        "mean_p_ind": float(d["p_ind"].mean()),
        "mean_p_sklar": float(d["pAB_sklar"].mean()),
        "mean_y_joint": float(d["y_joint"].mean()),
        "mean_lift_sklar_over_ind": float(d["lift_sklar"].mean()),
        "pct_lift_gt_1_05": float((d["lift_sklar"] > 1.05).mean()),
        "pct_lift_gt_1_00": float((d["lift_sklar"] > 1.0).mean()),
        "mean_kendall_tau": float(pd.to_numeric(d["kendall_tau"], errors="coerce").dropna().mean()),
        "mean_lambda_L_10": float(pd.to_numeric(d["lambda_L_10"], errors="coerce").dropna().mean()),
        "mean_lambda_U_10": float(pd.to_numeric(d["lambda_U_10"], errors="coerce").dropna().mean()),
    }


def apply_haircut_eval(df, cop):
    # Evaluate positive-lift pairs after RFQ haircuts and fees
    if df is None or len(df) == 0:
        return {}
    out = {}
    d = df.copy()
    d["lift_sklar"] = d["pAB_sklar"] / np.clip(d["p_ind"], 1e-9, None)
    for h in [0.618, 0.75, 0.85, 1.0]:
        # trade when Sklar says edge after haircut: p_sklar*h > ask_proxy? no real ask for synthetic pairs.
        # Proxy: use independence price as market ask proxy for pair; buy when p_sklar*h - fee > p_ind
        ask_proxy = np.clip(d["p_ind"].to_numpy(float), 0.01, 0.99)  # independence-implied market
        p_model = np.clip(d["pAB_sklar"].to_numpy(float) * h, 1e-6, 1 - 1e-6)
        fee = kalshi_fee(ask_proxy, TAKER)
        cost = ask_proxy + fee
        edge = p_model - cost
        y = d["y_joint"].to_numpy(float)
        trade = edge > 0
        n = int(trade.sum())
        if n == 0:
            out[f"haircut_{h}"] = {"n_trades": 0}
            continue
        roi = float((y[trade] - cost[trade]).sum() / cost[trade].sum())
        # clustered by game/date
        gid = d["gid"].astype(str).to_numpy()
        date = d["date"].astype(str).to_numpy()
        rg = boot_mean_cluster((y - cost)[trade], gid[trade], SEED + int(h*1000), Bn=B, direction="positive")
        rd = boot_mean_cluster((y - cost)[trade], date[trade], SEED + int(h*1000) + 1, Bn=B, direction="positive")
        out[f"haircut_{h}"] = {
            "n_trades": n, "pct_traded": float(trade.mean()),
            "roi": roi,
            "mean_edge": float(edge[trade].mean()),
            "avg_cost": float(cost[trade].mean()),
            "avg_y": float(y[trade].mean()),
            "pnl_per_trade": float((y[trade] - cost[trade]).mean()),
            "game_cluster": rg, "date_cluster": rd,
        }
    return out


def main():
    out = {
        "study": "FBQ-376",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "N_sim": N_SIM, "smoke": SMOKE, "seed": SEED,
        "hypothesis": "Sklar/IPF rank-copula extraction from FBQ-367 possession/stint MC decouples structural dependence from marginal miscalibration",
    }
    tests_all = []

    # load data via fbq367 loaders
    log("loading NBA...")
    base, d, pf, tg = fbq367.load_nba()
    log("loading NHL...")
    n, m = fbq367.load_nhl()

    results = {"nba": {}, "nhl": {}}
    pair_store = {}

    for fold in FOLDS:
        log(f"=== NBA {fold['name']} ===")
        params = fbq367.fit_nba_params(fold["train"], base, d, pf, tg)
        # train copula params on TRAIN seasons only (structure from sim on train games)
        # For speed/causal purity, fit copula params from a sample of train games.
        train_fold = {"name": fold["name"]+"_trainfit", "train": [], "test": fold["train"][-1]}  # not used this way
        # fit on train seasons by simulating a sample
        tr_train = d[d["season"].isin(fold["train"])].reset_index(drop=True)
        if SMOKE:
            tr_train = tr_train[tr_train["gid"].isin(tr_train["gid"].drop_duplicates().head(15))]
        rng_tr = np.random.default_rng(SEED + (17 if fold["name"]=="F1" else 27))
        train_pair_rows = []
        for gi, (gid, g) in enumerate(tr_train.groupby("gid", sort=False)):
            if gi >= (30 if SMOKE else 60):  # cap train fit sample
                break
            if (gi+1) % 20 == 0: log(f"    train-fit {gi+1} games...")
            sim = nba_sim_game_counts(g, params, rng_tr, min(N_SIM, 800))
            if sim is None: continue
            counts_raw = sim["counts"]
            ev = []
            for r in g.itertuples(index=False):
                key=(str(r.pid), str(r.stat))
                if key not in counts_raw: continue
                Tm=int(math.ceil(float(r.line)-1e-9))
                arr=counts_raw[key]
                ev.append({"pid":str(r.pid),"team":str(r.team),"stat":str(r.stat),"arr":arr,"T":Tm,
                           "p_mkt":float(np.clip(r.nv_over,1e-6,1-1e-6)),"y":float(r.over),"date":str(r.date)})
            npp=0
            for a in range(len(ev)):
                for b in range(a+1,len(ev)):
                    ea,eb=ev[a],ev[b]
                    if ea["team"]!=eb["team"] or ea["pid"]==eb["pid"]: continue
                    sk = sklar_joint_from_counts(None, ea["arr"], eb["arr"], ea["p_mkt"], eb["p_mkt"])
                    train_pair_rows.append({"pA_mkt":ea["p_mkt"],"pB_mkt":eb["p_mkt"],"y_joint":ea["y"]*eb["y"],**sk})
                    npp+=1
                    if npp>=10: break
                if npp>=10: break
        train_pairs = pd.DataFrame(train_pair_rows)
        cop = fit_copula_params(train_pairs)
        log(f"  NBA {fold['name']} copula params: {cop}")

        tm_pairs, sp_pairs = collect_nba_pairs(fold, base, d, pf, tg, params)
        # score
        tm_res, tm_tests = score_joint_models(tm_pairs, cop, SEED+100, f"NBA|{fold['name']}|teammate_pairs")
        sp_res, sp_tests = score_joint_models(sp_pairs, cop, SEED+200, f"NBA|{fold['name']}|spread_x_prop")
        tests_all.extend(tm_tests); tests_all.extend(sp_tests)
        results["nba"][fold["name"]] = {
            "params": {k:(v if not isinstance(v,dict) else {kk:vv for kk,vv in v.items()}) for k,v in params.items()},
            "copula_fit": cop,
            "teammate_pairs": {"summary": summarize_pair_df(tm_pairs), "scores": tm_res, "haircut": apply_haircut_eval(tm_pairs, cop)},
            "spread_x_prop": {"summary": summarize_pair_df(sp_pairs), "scores": sp_res, "haircut": apply_haircut_eval(sp_pairs, cop)},
        }
        pair_store[( "NBA", fold["name"], "teammate_pairs")] = tm_pairs
        pair_store[( "NBA", fold["name"], "spread_x_prop")] = sp_pairs
        # small memory release
        del tm_pairs, sp_pairs, train_pairs

    for fold in FOLDS:
        log(f"=== NHL {fold['name']} ===")
        params = fbq367.fit_nhl_params(fold["train"], n)
        # train copula fit sample
        tr_train = m[m["season"].isin(fold["train"])].reset_index(drop=True)
        if SMOKE:
            tr_train = tr_train[tr_train["gid"].isin(tr_train["gid"].drop_duplicates().head(15))]
        rng_tr = np.random.default_rng(SEED + (37 if fold["name"]=="F1" else 47))
        train_pair_rows = []
        for gi, (gid, g) in enumerate(tr_train.groupby("gid", sort=False)):
            if gi >= (20 if SMOKE else 50):
                break
            if (gi+1) % 20 == 0: log(f"    train-fit {gi+1} games...")
            g = g.reset_index().rename(columns={"index":"orig_idx"})
            cpm = float(g["close_p_ml_ds"].dropna().iloc[0]) if g["close_p_ml_ds"].notna().any() else 0.5
            ctot = float(g["close_tot_ds"].dropna().iloc[0]) if g["close_tot_ds"].notna().any() else 6.0
            pl = g.drop_duplicates("pid")[["pid","team_ds","home_ds","toi_prior_ds","close_p_ml_ds","close_tot_ds","team_sog_f10_ds"]].copy()
            pl["pid"]=pl["pid"].astype(str); pl["is_home"]=pl["home_ds"].fillna(0).astype(int); pl["team_sog_f10"]=pl["team_sog_f10_ds"].fillna(30.0); pl["cur_toi_ds"]=pl["toi_prior_ds"]
            disp=params["dispersion"]; st_rows=[]
            for r in g.itertuples(index=False):
                st=str(r.stat)
                if st=="points":
                    st_rows.append({"pid":str(r.pid),"stat":"points","rate":0.0,"r":disp["goals"]["r"],"scale":1.0,"is_home":int(r.home_ds),"goal_rate":float(r.goal_rate60_prior_ds) if np.isfinite(r.goal_rate60_prior_ds) else 0.0,"assist_rate":float(r.assist_rate60_prior_ds) if np.isfinite(r.assist_rate60_prior_ds) else 0.0})
                elif st=="sog":
                    st_rows.append({"pid":str(r.pid),"stat":"sog","rate":float(r.sog_rate60_prior_ds) if np.isfinite(r.sog_rate60_prior_ds) else 0.0,"r":disp["sog"]["r"],"scale":disp["sog"]["scale"],"is_home":int(r.home_ds),"goal_rate":0.0,"assist_rate":0.0})
            if not st_rows: continue
            stats_df=pd.DataFrame(st_rows).drop_duplicates(["pid","stat"])
            sim=sim_nhl_game_raw({"players":pl,"stats":stats_df}, cpm, ctot, params, rng_tr, min(N_SIM, 800))
            raw=sim["raw"]; ev=[]
            for r in g.itertuples(index=False):
                key=(str(r.pid),str(r.stat))
                if key not in raw: continue
                arr=raw[key]; Tm=int(math.ceil(float(r.line)-1e-9))
                ev.append({"pid":str(r.pid),"team":str(r.team_ds),"arr":arr,"p_mkt":float(np.clip(r.market_p,1e-6,1-1e-6)),"y":float(r.y)})
            npp=0
            for a in range(len(ev)):
                for b in range(a+1,len(ev)):
                    ea,eb=ev[a],ev[b]
                    if ea["team"]!=eb["team"] or ea["pid"]==eb["pid"]: continue
                    sk=sklar_joint_from_counts(None,ea["arr"],eb["arr"],ea["p_mkt"],eb["p_mkt"])
                    train_pair_rows.append({"pA_mkt":ea["p_mkt"],"pB_mkt":eb["p_mkt"],"y_joint":ea["y"]*eb["y"],**sk})
                    npp+=1
                    if npp>=10: break
                if npp>=10: break
        train_pairs=pd.DataFrame(train_pair_rows)
        cop=fit_copula_params(train_pairs)
        log(f"  NHL {fold['name']} copula params: {cop}")

        tm_pairs, team_pairs = collect_nhl_pairs(fold, m, params)
        tm_res, tm_tests = score_joint_models(tm_pairs, cop, SEED+300, f"NHL|{fold['name']}|teammate_pairs")
        tp_res, tp_tests = score_joint_models(team_pairs, cop, SEED+400, f"NHL|{fold['name']}|team_x_prop")
        tests_all.extend(tm_tests); tests_all.extend(tp_tests)
        results["nhl"][fold["name"]] = {
            "params": params,
            "copula_fit": cop,
            "teammate_pairs": {"summary": summarize_pair_df(tm_pairs), "scores": tm_res, "haircut": apply_haircut_eval(tm_pairs, cop)},
            "team_x_prop": {"summary": summarize_pair_df(team_pairs), "scores": tp_res, "haircut": apply_haircut_eval(team_pairs, cop)},
        }
        del tm_pairs, team_pairs, train_pairs

    # F3 real combos
    f3_res, f3_tests = eval_f3_real_combos()
    tests_all.extend(f3_tests)

    # multiplicity
    pvals = [t.get("p") for t in tests_all]
    holm, bh = bh_holm(pvals)
    for i,t in enumerate(tests_all):
        t["p_holm"] = safe(holm[i]) if i < len(holm) else None
        t["q_bh"] = safe(bh[i]) if i < len(bh) else None
    sig_bh = [t for t in tests_all if (t.get("q_bh") is not None and t["q_bh"] <= 0.05)]
    sig_holm = [t for t in tests_all if (t.get("p_holm") is not None and t["p_holm"] <= 0.05)]

    # gate evaluation
    def model_beats_all(res_obj, model="sklar"):
        # check this model beats independence AND beats all parametrics on OOS Brier+LL, both clusters
        if not res_obj or model not in res_obj: return False
        mr = res_obj[model]
        # must beat independence
        for k in ["dBrier_gid","dBrier_date","dLogLoss_gid","dLogLoss_date"]:
            ci = mr.get(k,{}).get("ci95",[None,None])
            if ci[1] is None or ci[1] >= 0: return False
        return True

    def sklar_beats_parametrics(test_list, label_prefix):
        # need sklar_vs_* negative (sklar better) for Brier and LL both clusters
        needed = ["gauss","t","clayton","gumbel"]
        for other in needed:
            for metric in ["dBrier_gid","dBrier_date","dLogLoss_gid","dLogLoss_date"]:
                found = [t for t in test_list if t["test"]==f"{label_prefix}|sklar_vs_{other}|{metric}"]
                if not found: return False
                ci = found[0].get("ci95",[None,None])
                if ci[1] is None or ci[1] >= 0: return False
        return True

    gate_details = {}
    deployable = True
    for sport in ["nba","nhl"]:
        for fold in ["F1","F2"]:
            for ptype in (["teammate_pairs","spread_x_prop"] if sport=="nba" else ["teammate_pairs","team_x_prop"]):
                key=f"{sport.upper()}|{fold}|{ptype}"
                res_obj = results[sport][fold][ptype]["scores"]
                bi = model_beats_all(res_obj, "sklar")
                bp = sklar_beats_parametrics(tests_all, key)
                gate_details[key] = {"sklar_beats_independence": bi, "sklar_beats_all_parametric": bp}
                # DEPLOYABLE requires beats both independence AND best parametric across BOTH F1,F2
                # (interpreted per pair-type; we require at least one pair type per sport? no: "across BOTH F1 and F2")
    # strict gate: any pair type where sklar beats independence+parametric in both F1 and F2?
    deployable_any = False
    for sport, ptypes in [("NBA",["teammate_pairs","spread_x_prop"]), ("NHL",["teammate_pairs","team_x_prop"])]:
        for ptype in ptypes:
            ok = True
            for fold in ["F1","F2"]:
                g = gate_details.get(f"{sport}|{fold}|{ptype}",{})
                if not (g.get("sklar_beats_independence") and g.get("sklar_beats_all_parametric")):
                    ok = False
            if ok: deployable_any = True
    # also need BH q<=0.05 for the winning comparisons
    # find relevant tests
    bh_ok = False
    for t in tests_all:
        if "sklar|" in t["test"] and "vs" not in t["test"] and t.get("q_bh") is not None and t["q_bh"] <= 0.05:
            bh_ok = True
    deployable_fix = bool(deployable_any and bh_ok)

    # EDGE: deployable + positive post-fee post-RFQ ROI replicated in F1 and F2 and non-negative F3
    # Use haircut eval on positive-lift pairs
    edge = False
    if deployable_fix:
        # check haircut 0.85 ROI positive in both folds for the winning pair type
        pass
    # compute F1/F2 ROI positivity
    roi_pos_both = False
    for sport in ["nba","nhl"]:
        for ptype in (["teammate_pairs","spread_x_prop"] if sport=="nba" else ["teammate_pairs","team_x_prop"]):
            ok=True
            for fold in ["F1","F2"]:
                hr = results[sport][fold][ptype]["haircut"].get("haircut_0.85",{})
                if hr.get("n_trades",0) < 10: ok=False; break
                ci = hr.get("date_cluster",{}).get("ci95",[None,None])
                if ci[0] is None or ci[0] <= 0: ok=False
            if ok: roi_pos_both=True
    f3_nonneg = False
    if f3_res.get("actual_combo_roi_date_cluster"):
        ci = f3_res["actual_combo_roi_date_cluster"].get("ci95",[None,None])
        f3_nonneg = ci[0] is not None and ci[0] >= 0
    elif f3_res.get("n_with_outcome",0) == 0:
        f3_nonneg = False # cannot claim
    edge = bool(deployable_fix and roi_pos_both and f3_nonneg)

    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable_fix else "NO EDGE")

    out["results"] = results
    out["f3_real_kalshi_dec2026"] = f3_res
    out["multiplicity"] = {
        "n_tests": len(tests_all),
        "n_bh_q_le_0_05": len(sig_bh),
        "n_holm_le_0_05": len(sig_holm),
        "tests": tests_all,
    }
    out["gate_details"] = gate_details
    out["gate"] = {
        "deployable_any_pairtype": deployable_any,
        "bh_any_significant": bh_ok,
        "roi_positive_both_folds_haircut0_85": roi_pos_both,
        "f3_nonneg": f3_nonneg,
    }
    out["verdict"] = verdict

    # write JSON
    out_clean = json_clean(out)
    OUT_JSON.write_text(json.dumps(out_clean, indent=2))
    log(f"wrote {OUT_JSON}")

    # write MD report
    md = build_report(out_clean)
    OUT_MD.write_text(md)
    log(f"wrote {OUT_MD}")

    # append master findings
    append_master(out_clean)
    log("appended MASTER_FINDINGS.md")
    log(f"VERDICT={verdict}")


def fmt_ci(ci):
    if not ci or ci[0] is None: return "NA"
    return f"[{ci[0]:+.5f}, {ci[1]:+.5f}]"


def build_report(out):
    L = []
    a = L.append
    a(f"# FBQ-376 — Sklar-Theorem Empirical Copula Extraction from Possession/Stint MC (NBA & NHL)")
    a("")
    a(f"- Verdict: **{out['verdict']}**")
    a(f"- Generated: {out['generated_at']}")
    a(f"- N_SIM={out['N_sim']} smoke={out['smoke']} seed={out['seed']}")
    a(f"- Hypothesis: {out['hypothesis']}")
    a("")
    a("## Method")
    a("- Reused FBQ-367 possession/stint MC (NBA 12x4-min stints, NHL 6x10-min stints+EN/OT) to generate N trajectories per game.")
    a("- Extracted empirical copula dependence by rank-quantile matching: for each pair, set simulated count threshold T so P(sim >= T)=B1 market marginal, then P_sklar(A,B)=mean(1[simA>=TA]*1[simB>=TB]).")
    a("- This anchors marginals to B1 exactly (zero marginal Brier penalty) and isolates structural joint dependence.")
    a("- Baselines: independence B1(A)*B1(B), Gaussian copula (rho from Kendall tau on train sim), Student-t (train rho, nu profiled), Clayton/Gumbel (tau-mapped).")
    a("- Folds: F1 train 2023-24->test 2024-25; F2 train 2023-24..2024-25->test 2025-26. Nov28-29 excluded. Game/date-cluster bootstrap B=1000. BH+Holm.")
    a("")
    a("## Pair-type summary (OOS)")
    for sport in ["nba","nhl"]:
        for fold in ["F1","F2"]:
            for ptype in (["teammate_pairs","spread_x_prop"] if sport=="nba" else ["teammate_pairs","team_x_prop"]):
                S = out["results"][sport][fold][ptype]["summary"]
                a(f"### {sport.upper()} {fold} {ptype}")
                a(f"- n_pairs={S.get('n_pairs')} games={S.get('n_games')} dates={S.get('n_dates')} mean_y_joint={S.get('mean_y_joint'):.4f} mean_p_ind={S.get('mean_p_ind'):.4f} mean_p_sklar={S.get('mean_p_sklar'):.4f} mean_lift={S.get('mean_lift_sklar_over_ind'):.4f} pct_lift>1.05={S.get('pct_lift_gt_1_05'):.3f} tau={S.get('mean_kendall_tau'):.4f} lambda_L={S.get('mean_lambda_L_10'):.4f} lambda_U={S.get('mean_lambda_U_10'):.4f}")
                sc = out["results"][sport][fold][ptype]["scores"]
                if sc:
                    for mname in ["sklar","gauss","t","clayton","gumbel"]:
                        mr=sc.get(mname,{})
                        a(f"- {mname}: dBrier={mr.get('dBrier'):+.6f} gidCI={fmt_ci(mr.get('dBrier_gid',{}).get('ci95'))} dateCI={fmt_ci(mr.get('dBrier_date',{}).get('ci95'))} dLL={mr.get('dLogLoss'):+.6f} gidCI={fmt_ci(mr.get('dLogLoss_gid',{}).get('ci95'))} dateCI={fmt_ci(mr.get('dLogLoss_date',{}).get('ci95'))}")
                # haircut
                hr = out["results"][sport][fold][ptype]["haircut"]
                for hname,hv in hr.items():
                    if hv.get("n_trades",0)>0:
                        a(f"- {hname}: n={hv['n_trades']} pct={hv['pct_traded']:.3f} ROI={hv['roi']:+.4f} pnl/trade={hv['pnl_per_trade']:+.5f} gidCI={fmt_ci(hv['game_cluster']['ci95'])} dateCI={fmt_ci(hv['date_cluster']['ci95'])}")
                a("")
    a("## F3 Dec-2026 real Kalshi combos (zero-refit)")
    f3=out["f3_real_kalshi_dec2026"]
    for k,v in f3.items():
        a(f"- {k}: {v}")
    a("")
    a("## Gate details")
    for k,v in out["gate_details"].items():
        a(f"- {k}: {v}")
    a(f"- gate: {out['gate']}")
    a("")
    a("## Multiplicity")
    m=out["multiplicity"]
    a(f"- n_tests={m['n_tests']} BH_q<=0.05={m['n_bh_q_le_0_05']} Holm<=0.05={m['n_holm_le_0_05']}")
    # show key tests
    for t in m["tests"]:
        if "sklar|" in t["test"] or "actual_roi" in t["test"]:
            a(f"- {t['test']}: est={t.get('estimate')} ci={t.get('ci95')} qBH={t.get('q_bh')} pHolm={t.get('p_holm')}")
    a("")
    a("## Verdict")
    a(f"- **{out['verdict']}**")
    a("- Caveat: pair extraction uses FBQ-367 simulator structure; FBQ-367 marginal Brier was worse than B1, so Sklar anchoring is required. F3 real-combo ROI is descriptive only when no settled outcome field exists.")
    return "\n".join(L) + "\n"


def append_master(out):
    # 5-line verified summary
    lines = []
    lines.append(f"\n### FBQ-376 Sklar copula extraction from possession/stint MC ({out['generated_at']})")
    # line 2: key OOS metrics
    def get_d(sport, fold, ptype, model, metric):
        try:
            mr=out["results"][sport][fold][ptype]["scores"][model]
            ci=mr[metric]["ci95"]; return mr.get("dBrier") if "Brier" in metric else mr.get("dLogLoss"), ci
        except Exception:
            return None,[None,None]
    parts=[]
    for sport in ["nba","nhl"]:
        for fold in ["F1","F2"]:
            ptype="teammate_pairs"
            try:
                mr=out["results"][sport][fold][ptype]["scores"]["sklar"]
                parts.append(f"{sport.upper()}{fold} tm dB={mr['dBrier']:+.4f}({mr['dBrier_date']['ci95'][0]:+.4f},{mr['dBrier_date']['ci95'][1]:+.4f}) dLL={mr['dLogLoss']:+.4f}")
            except Exception:
                parts.append(f"{sport.upper()}{fold} tm NA")
    lines.append("- OOS Sklar vs indep: " + "; ".join(parts))
    # line 3: sklar vs best parametric
    parts2=[]
    for t in out["multiplicity"]["tests"]:
        if "sklar_vs_" in t["test"] and "dBrier_date" in t["test"]:
            parts2.append(f"{t['test'].replace('|dBrier_date','')}={t.get('estimate'):+.5f} q={t.get('q_bh')}")
    lines.append("- Sklar vs parametric (dBrier date, BH q): " + ("; ".join(parts2[:8]) if parts2 else "NA"))
    # line 4: F3 / gate
    f3=out["f3_real_kalshi_dec2026"]
    lines.append(f"- F3 real Kalshi Dec-2026: n={f3.get('n_combos_total',0)} liquid={f3.get('n_liquid_nonlive_spread_le_0_05',0)} outcome_n={f3.get('n_with_outcome',0)} roi={f3.get('actual_combo_roi_all_liquid')} note={f3.get('note','')}")
    # line 5: verdict
    lines.append(f"- Gate: {out['gate']} | BH_q<=0.05={out['multiplicity']['n_bh_q_le_0_05']}/{out['multiplicity']['n_tests']} Holm={out['multiplicity']['n_holm_le_0_05']} | VERDICT={out['verdict']}")
    with open(MASTER, "a") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
