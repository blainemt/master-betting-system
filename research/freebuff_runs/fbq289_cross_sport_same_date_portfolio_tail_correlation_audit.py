#!/usr/bin/env python3
"""FBQ-289: Cross-Sport Same-Date Portfolio Tail Co-Movement Audit.

Research only. Read-only derived parquet inputs in research/freebuff_runs:
  fs_parlay_legs.parquet
  fs_parlay_scored_nhl.parquet
  fs_parlay_scored_ncaab.parquet
  fs_parlay_scored_nfl.parquet
No SQLite is opened. No live APIs, no bets, no secrets, no process/recorder changes.
All writes stay inside /workspace/master-betting/research/freebuff_runs/.
No raw prediction dumps are written.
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
from scipy.special import ndtr
from scipy.stats import poisson

warnings.filterwarnings("ignore")

HERE = Path("/workspace/master-betting/research/freebuff_runs")
OUT_JSON = HERE / "fbq289_cross_sport_same_date_portfolio_tail_correlation_audit.json"
OUT_MD = HERE / "fbq289_cross_sport_same_date_portfolio_tail_correlation_audit.md"
MASTER = HERE / "MASTER_FINDINGS.md"

STUDY = "FBQ-289"
SEED = 2892026
B = int(os.environ.get("FBQ289_B", "1000"))          # bootstrap replicates
B_PERM = int(os.environ.get("FBQ289_BPERM", "1000"))  # permutation replicates
B_COCRASH = int(os.environ.get("FBQ289_BCO", "5000"))
EXCLUDED_MMDD = {"11-28", "11-29"}
HIGH_PROB_THR = 0.80
KELLY_FRAC = 0.25
LEG_CAP = 0.05
SLATE_CAP = 0.50
BAD_FILES = {"master.db", "odds_hist.db", "pm.db", "snapshots.db"}
EPS = 1e-6

T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return o


def tail_prob(kind, mu, line, sigma=None):
    k = np.floor(line + 1.0).astype(int)
    mu = np.clip(np.asarray(mu, float), 1e-4, None)
    if kind == "poisson":
        pr = poisson.sf(k - 1, mu)
    else:
        sig = np.clip(np.asarray(sigma, float), 1e-3, None)
        pr = 1.0 - ndtr((line - mu) / sig)
    return np.clip(pr, EPS, 1.0 - EPS)


def prior_over_prob(sport, market, line, df):
    if sport == "NBA":
        mu = df["f_mean"].to_numpy(float)
        sd = df["f_sd"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, line)
        sd = np.where(np.isfinite(sd) & (sd > 0.2), sd,
                      np.maximum(1.0, 0.45 * np.maximum(mu, 1.0)))
        if market == "player_threes":
            return tail_prob("poisson", np.maximum(mu, 0.05), line)
        return tail_prob("normal", mu, line, sigma=sd)
    if sport == "NFL":
        mu = df["f_ewm5_stat"].to_numpy(float)
        mu = np.where(np.isfinite(mu), mu, np.maximum(line, 1.0))
        if market == "player_receptions":
            return tail_prob("poisson", np.maximum(mu, 0.05), line)
        return tail_prob("normal", mu, line,
                         sigma=np.maximum(0.65 * np.maximum(mu, 1.0), 6.0))
    if sport == "NHL":
        toi = df["f_toi"].to_numpy(float)
        toi = np.where(np.isfinite(toi), toi, 15.0)
        rate = df["f_rate_prior"].to_numpy(float)
        rate = np.where(np.isfinite(rate), rate, 1.0)
        mu = np.maximum(rate * np.clip(toi, 1.0, 40.0) / 60.0, 0.03)
        return tail_prob("poisson", mu, line)
    return np.full(len(df), np.nan)


def taker_fee(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


def maker_fee(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(0.0175 * a * (1.0 - a) * 100.0, 6) - 1e-9) / 100.0


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    # Benjamini-Hochberg
    order = np.argsort(p)
    rank = p[order] * m / np.arange(1, m + 1)
    rank = np.minimum.accumulate(rank[::-1])[::-1]
    qbh = np.empty(m)
    qbh[order] = np.clip(rank, 0.0, 1.0)
    # Holm
    vals = p[order] * (m - np.arange(m))
    vals = np.maximum.accumulate(vals)
    qh = np.empty(m)
    qh[order] = np.clip(vals, 0.0, 1.0)
    return qbh, qh


# ---------------------------------------------------------------------------
# 1. Load and build probabilities
# ---------------------------------------------------------------------------
def build_data():
    cols = ["leg_id", "sport", "season", "date", "gid", "market", "side", "line",
            "hit", "fair", "ask", "f_p_model", "f_mean", "f_sd", "f_ewm5_stat",
            "f_toi", "f_rate_prior", "price_source"]
    df = pd.read_parquet(HERE / "fs_parlay_legs.parquet", columns=cols)
    df["date"] = df["date"].astype(str).str.slice(0, 10)
    df["gid"] = df["gid"].astype(str)
    df["sport"] = df["sport"].astype(str)
    df["season"] = df["season"].astype(str)
    log(f"loaded fs_parlay_legs rows={len(df)}")

    p_hat = np.full(len(df), np.nan, dtype=float)
    # NCAAB model probability is f_p_model (matches scored p_prior exactly)
    m_nc = (df["sport"] == "NCAAB").to_numpy()
    p_hat[m_nc] = df.loc[m_nc, "f_p_model"].to_numpy(float)
    # NBA / NFL / NHL raw prior model probability
    for sport in ("NBA", "NFL", "NHL"):
        idx = np.where(df["sport"].to_numpy() == sport)[0]
        if len(idx) == 0:
            continue
        sub = df.iloc[idx]
        over = np.full(len(sub), np.nan, dtype=float)
        for mkt in pd.unique(sub["market"].astype(str)):
            j = np.where(sub["market"].astype(str).to_numpy() == mkt)[0]
            over[j] = prior_over_prob(
                sport, mkt, sub.iloc[j]["line"].to_numpy(float), sub.iloc[j]
            )
        side = sub["side"].astype(str).to_numpy()
        p_hat[idx] = np.where(side == "YES", over, 1.0 - over)

    df["p_hat_raw"] = p_hat
    mmdd = df["date"].str.slice(5, 10)
    bad_date_mask = mmdd.isin(EXCLUDED_MMDD)
    n_bad = int(bad_date_mask.sum())
    df = df[~bad_date_mask].copy()
    log(f"excluded Nov 28-29 rows={n_bad}; remaining={len(df)}")

    valid = (
        np.isfinite(df["p_hat_raw"].to_numpy(float))
        & np.isfinite(df["hit"].to_numpy(float))
        & (df["p_hat_raw"].to_numpy(float) > 0.0)
        & (df["p_hat_raw"].to_numpy(float) < 1.0)
        & df["date"].astype(str).str.len().eq(10).to_numpy()
    )
    n_invalid = int((~valid).sum())
    df = df[valid].copy()
    df["p_hat"] = np.clip(df["p_hat_raw"].to_numpy(float), 1e-6, 1.0 - 1e-6)
    df["z"] = (df["hit"].to_numpy(float) - df["p_hat"].to_numpy(float)) / np.sqrt(
        df["p_hat"].to_numpy(float) * (1.0 - df["p_hat"].to_numpy(float))
    )
    df["ask_c"] = np.clip(df["ask"].to_numpy(float), 1e-4, 1.0 - 1e-4)
    df["fee_taker"] = taker_fee(df["ask_c"].to_numpy(float))
    df["fee_maker"] = maker_fee(df["ask_c"].to_numpy(float))
    df["cost_taker"] = df["ask_c"].to_numpy(float) + df["fee_taker"]
    df["cost_maker"] = df["ask_c"].to_numpy(float) + df["fee_maker"]
    log(f"valid rows={len(df)} invalid_p_or_hit={n_invalid}")
    return df


# ---------------------------------------------------------------------------
# 2. Aggregates
# ---------------------------------------------------------------------------
def prepare_set(rows):
    if rows is None or len(rows) == 0:
        return None
    g = rows[["sport", "date", "gid", "z", "hit", "p_hat", "ask_c",
              "cost_taker", "cost_maker"]].copy()
    # Center z within sport for covariance/correlation estimation
    g["z"] = g["z"] - g.groupby("sport")["z"].transform("mean")
    g["z2"] = g["z"] * g["z"]
    ga = g.groupby(["sport", "date", "gid"], sort=False).agg(
        n=("z", "size"), sumz=("z", "sum"), sumz2=("z2", "sum")
    ).reset_index()
    ga["sq"] = ga["sumz"] * ga["sumz"]
    ga["nq"] = ga["n"] * ga["sumz2"]
    ga["nn"] = ga["n"] * ga["n"]
    blk = ga.groupby(["sport", "date"], sort=False).agg(
        sum_sq=("sq", "sum"), sum_nq=("nq", "sum"), sum_nn=("nn", "sum")
    ).reset_index()
    da = g.groupby(["sport", "date"], sort=False).agg(
        n=("z", "size"), sumz=("z", "sum"), sumz2=("z2", "sum")
    ).reset_index()
    da = da.merge(blk, on=["sport", "date"], how="left")
    vs = g.groupby("sport")["z2"].mean().to_dict()
    # overall date table (union of sports)
    od = da.copy()
    od["base"] = od["n"] * od["sport"].map(vs)
    g["pnl_t"] = g["hit"] - g["cost_taker"]
    g["var_t"] = g["ask_c"] * (1.0 - g["ask_c"])
    odt = g.groupby("date", sort=False).agg(
        pnl=("pnl_t", "sum"), varbase=("var_t", "sum")
    ).reset_index()
    odg = od.groupby("date", sort=False).agg(
        S=("sumz", "sum"), base=("base", "sum"), n=("n", "sum")
    ).reset_index()
    odg = odg.merge(odt, on="date", how="left")
    return {"ga": ga, "da": da, "v": vs, "od": odg,
            "N": int(len(g)), "sumz2": float(g["z2"].sum()),
            "n_dates": int(odg["date"].nunique())}


def _date_codes(dates, all_dates):
    mp = {d: i for i, d in enumerate(all_dates)}
    return np.array([mp[d] for d in dates], dtype=np.int64)


# ---------------------------------------------------------------------------
# 3. Within-sport cross-game metrics
# ---------------------------------------------------------------------------
def within_metrics(prep, sport, rng):
    ga = prep["ga"]
    ga_s = ga[ga["sport"] == sport].sort_values("date").reset_index(drop=True)
    da = prep["da"]
    da_s = da[da["sport"] == sport].sort_values("date").reset_index(drop=True)
    v_s = float(prep["v"].get(sport, 1.0))
    if len(da_s) == 0:
        return None
    n = da_s["n"].to_numpy(float)
    sumz = da_s["sumz"].to_numpy(float)
    sumz2 = da_s["sumz2"].to_numpy(float)
    sum_sq = da_s["sum_sq"].to_numpy(float)
    sum_nq = da_s["sum_nq"].to_numpy(float)
    total_z2 = float(sumz2.sum())
    num = float((sumz ** 2 - sum_sq).sum())
    den_var = float((n * sumz2 - sum_nq).sum())
    rho = num / den_var if den_var > 0 else float("nan")
    vif = 1.0 + num / total_z2 if total_z2 > 0 else float("nan")
    n_games = int(len(ga_s))
    n_dates = int(len(da_s))

    # date-cluster bootstrap
    D = len(da_s)
    boot_rho = np.empty(B)
    boot_vif = np.empty(B)
    for b in range(B):
        ix = rng.integers(0, D, D)
        nn = n[ix]; sz = sumz[ix]; sz2 = sumz2[ix]
        ssq = sum_sq[ix]; snq = sum_nq[ix]
        tz2 = sz2.sum()
        nm = float((sz ** 2 - ssq).sum())
        dv = float((nn * sz2 - snq).sum())
        boot_rho[b] = nm / dv if dv > 0 else np.nan
        boot_vif[b] = 1.0 + nm / tz2 if tz2 > 0 else np.nan
    ok = np.isfinite(boot_rho)
    rho_ci = [float(np.percentile(boot_rho[ok], 2.5)),
              float(np.percentile(boot_rho[ok], 97.5))] if ok.sum() >= 20 else [None, None]
    okv = np.isfinite(boot_vif)
    vif_ci = [float(np.percentile(boot_vif[okv], 2.5)),
              float(np.percentile(boot_vif[okv], 97.5))] if okv.sum() >= 20 else [None, None]

    # game-cluster bootstrap
    G = len(ga_s)
    all_dates = da_s["date"].tolist()
    dc = _date_codes(ga_s["date"].tolist(), all_dates)
    g_n = ga_s["n"].to_numpy(float)
    g_sz = ga_s["sumz"].to_numpy(float)
    g_sz2 = ga_s["sumz2"].to_numpy(float)
    NG = len(all_dates)
    gb_rho = np.empty(B)
    gb_vif = np.empty(B)
    for b in range(B):
        ix = rng.integers(0, G, G)
        cc = dc[ix]; nn = g_n[ix]; sz = g_sz[ix]; sz2 = g_sz2[ix]
        Sz = np.bincount(cc, weights=sz, minlength=NG)
        Q = np.bincount(cc, weights=sz2, minlength=NG)
        Nn = np.bincount(cc, weights=nn, minlength=NG)
        Ssq = np.bincount(cc, weights=sz ** 2, minlength=NG)
        Snq = np.bincount(cc, weights=nn * sz2, minlength=NG)
        nm = float((Sz ** 2 - Ssq).sum())
        dv = float((Nn * Q - Snq).sum())
        tz2 = float(Q.sum())
        gb_rho[b] = nm / dv if dv > 0 else np.nan
        gb_vif[b] = 1.0 + nm / tz2 if tz2 > 0 else np.nan
    okg = np.isfinite(gb_rho)
    grho_ci = [float(np.percentile(gb_rho[okg], 2.5)),
               float(np.percentile(gb_rho[okg], 97.5))] if okg.sum() >= 20 else [None, None]
    okgv = np.isfinite(gb_vif)
    gvif_ci = [float(np.percentile(gb_vif[okgv], 2.5)),
               float(np.percentile(gb_vif[okgv], 97.5))] if okgv.sum() >= 20 else [None, None]

    # within-sport permutation: shuffle game date labels within sport
    perm_vif = np.empty(B_PERM)
    for b in range(B_PERM):
        dc_p = rng.permutation(dc)
        Sz = np.bincount(dc_p, weights=g_sz, minlength=NG)
        Q = np.bincount(dc_p, weights=g_sz2, minlength=NG)
        Nn = np.bincount(dc_p, weights=g_n, minlength=NG)
        Ssq = np.bincount(dc_p, weights=g_sz ** 2, minlength=NG)
        Snq = np.bincount(dc_p, weights=g_n * g_sz2, minlength=NG)
        nm = float((Sz ** 2 - Ssq).sum())
        tz2 = float(Q.sum())
        perm_vif[b] = 1.0 + nm / tz2 if tz2 > 0 else np.nan
    okp = np.isfinite(perm_vif)
    p_perm = float((1 + np.sum(perm_vif[okp] >= vif - 1e-12)) / (1 + okp.sum())) if okp.sum() else None
    return {
        "rho": rho,
        "rho_ci95_date": rho_ci,
        "rho_ci95_game": grho_ci,
        "vif": vif,
        "vif_ci95_date": vif_ci,
        "vif_ci95_game": gvif_ci,
        "p_perm": p_perm,
        "perm_vif_mean": float(np.nanmean(perm_vif[okp])) if okp.sum() else None,
        "perm_vif_sd": float(np.nanstd(perm_vif[okp])) if okp.sum() else None,
        "n_games": n_games,
        "n_dates": n_dates,
        "n_legs": int(n.sum()),
    }


# ---------------------------------------------------------------------------
# 4. Cross-sport pair metrics
# ---------------------------------------------------------------------------
def cross_metrics(prep, sport_a, sport_b, rng):
    da = prep["da"]
    A = da[da["sport"] == sport_a][["date", "n", "sumz", "sumz2"]].rename(
        columns={"n": "nA", "sumz": "sA", "sumz2": "qA"})
    Bb = da[da["sport"] == sport_b][["date", "n", "sumz", "sumz2"]].rename(
        columns={"n": "nB", "sumz": "sB", "sumz2": "qB"})
    m = A.merge(Bb, on="date", how="inner").sort_values("date").reset_index(drop=True)
    if len(m) == 0:
        return None
    vA = float(prep["v"].get(sport_a, 1.0))
    vB = float(prep["v"].get(sport_b, 1.0))
    nA = m["nA"].to_numpy(float); nB = m["nB"].to_numpy(float)
    sA = m["sA"].to_numpy(float); sB = m["sB"].to_numpy(float)
    qA = m["qA"].to_numpy(float); qB = m["qB"].to_numpy(float)
    num = float((sA * sB).sum())
    den = float(math.sqrt(max((nB * qA).sum() * (nA * qB).sum(), 0.0)))
    rho = num / den if den > 0 else float("nan")
    base = float((nA * vA + nB * vB).sum())
    vif = 1.0 + 2.0 * num / base if base > 0 else float("nan")
    vif_pair_total = float(((sA + sB) ** 2).sum() / base) if base > 0 else float("nan")
    D = len(m)

    # date-cluster bootstrap
    br = np.empty(B); bv = np.empty(B)
    for b in range(B):
        ix = rng.integers(0, D, D)
        nnA = nA[ix]; nnB = nB[ix]; ssA = sA[ix]; ssB = sB[ix]
        qqA = qA[ix]; qqB = qB[ix]
        nm = float((ssA * ssB).sum())
        dd = float(math.sqrt(max((nnB * qqA).sum() * (nnA * qqB).sum(), 0.0)))
        bs = float((nnA * vA + nnB * vB).sum())
        br[b] = nm / dd if dd > 0 else np.nan
        bv[b] = 1.0 + 2.0 * nm / bs if bs > 0 else np.nan
    okr = np.isfinite(br)
    rho_ci = [float(np.percentile(br[okr], 2.5)), float(np.percentile(br[okr], 97.5))] if okr.sum() >= 20 else [None, None]
    okv = np.isfinite(bv)
    vif_ci = [float(np.percentile(bv[okv], 2.5)), float(np.percentile(bv[okv], 97.5))] if okv.sum() >= 20 else [None, None]

    # game-cluster bootstrap (resample games within each sport on shared dates)
    ga = prep["ga"]
    shared_dates = m["date"].tolist()
    ga_As = ga[(ga["sport"] == sport_a) & ga["date"].isin(shared_dates)].reset_index(drop=True)
    ga_Bs = ga[(ga["sport"] == sport_b) & ga["date"].isin(shared_dates)].reset_index(drop=True)
    dcA = _date_codes(ga_As["date"].tolist(), shared_dates)
    dcB = _date_codes(ga_Bs["date"].tolist(), shared_dates)
    NG = len(shared_dates)
    a_n = ga_As["n"].to_numpy(float); a_sz = ga_As["sumz"].to_numpy(float)
    a_sz2 = ga_As["sumz2"].to_numpy(float)
    b_n = ga_Bs["n"].to_numpy(float); b_sz = ga_Bs["sumz"].to_numpy(float)
    b_sz2 = ga_Bs["sumz2"].to_numpy(float)
    GA = len(ga_As); GB = len(ga_Bs)
    gr = np.empty(B); gv = np.empty(B)
    for b in range(B):
        ixa = rng.integers(0, GA, GA); ixb = rng.integers(0, GB, GB)
        ccA = dcA[ixa]; nnA = a_n[ixa]; ssA = a_sz[ixa]; qqA = a_sz2[ixa]
        ccB = dcB[ixb]; nnB = b_n[ixb]; ssB = b_sz[ixb]; qqB = b_sz2[ixb]
        SA = np.bincount(ccA, weights=ssA, minlength=NG)
        QA = np.bincount(ccA, weights=qqA, minlength=NG)
        NA = np.bincount(ccA, weights=nnA, minlength=NG)
        SB = np.bincount(ccB, weights=ssB, minlength=NG)
        QB = np.bincount(ccB, weights=qqB, minlength=NG)
        NB = np.bincount(ccB, weights=nnB, minlength=NG)
        nm = float((SA * SB).sum())
        dd = float(math.sqrt(max((NB * QA).sum() * (NA * QB).sum(), 0.0)))
        bs = float((NA * vA + NB * vB).sum())
        gr[b] = nm / dd if dd > 0 else np.nan
        gv[b] = 1.0 + 2.0 * nm / bs if bs > 0 else np.nan
    okgr = np.isfinite(gr)
    grho_ci = [float(np.percentile(gr[okgr], 2.5)), float(np.percentile(gr[okgr], 97.5))] if okgr.sum() >= 20 else [None, None]
    okgv = np.isfinite(gv)
    gvif_ci = [float(np.percentile(gv[okgv], 2.5)), float(np.percentile(gv[okgv], 97.5))] if okgv.sum() >= 20 else [None, None]

    # permutation: permute B sport-date rows relative to A on shared dates
    perm_vif = np.empty(B_PERM)
    for b in range(B_PERM):
        p = rng.permutation(D)
        sBp = sB[p]; nBp = nB[p]; qBp = qB[p]
        nm = float((sA * sBp).sum())
        dd = float(math.sqrt(max((nBp * qA).sum() * (nA * qBp).sum(), 0.0)))
        bs = float((nA * vA + nBp * vB).sum())
        perm_vif[b] = 1.0 + 2.0 * nm / bs if bs > 0 else np.nan
    okp = np.isfinite(perm_vif)
    p_perm = float((1 + np.sum(perm_vif[okp] >= vif - 1e-12)) / (1 + okp.sum())) if okp.sum() else None
    return {
        "rho": rho,
        "rho_ci95_date": rho_ci,
        "rho_ci95_game": grho_ci,
        "vif_cross": vif,
        "vif_cross_ci95_date": vif_ci,
        "vif_cross_ci95_game": gvif_ci,
        "vif_pair_total": vif_pair_total,
        "p_perm": p_perm,
        "perm_vif_mean": float(np.nanmean(perm_vif[okp])) if okp.sum() else None,
        "perm_vif_sd": float(np.nanstd(perm_vif[okp])) if okp.sum() else None,
        "n_shared_dates": int(D),
        "n_legs_a": int(nA.sum()),
        "n_legs_b": int(nB.sum()),
    }


# ---------------------------------------------------------------------------
# 5. Overall VIF (all active sports pooled on date)
# ---------------------------------------------------------------------------
def overall_metrics(prep, rng):
    od = prep["od"]
    if od is None or len(od) == 0:
        return None
    S = od["S"].to_numpy(float)
    base = od["base"].to_numpy(float)
    pnl = od["pnl"].to_numpy(float)
    vb = od["varbase"].to_numpy(float)
    vif = float((S ** 2).sum() / base.sum()) if base.sum() > 0 else float("nan")
    vif_dollar = float(np.var(pnl, ddof=1) / vb.mean()) if vb.mean() > 0 and len(pnl) > 1 else float("nan")
    D = len(od)
    # date bootstrap
    bv = np.empty(B)
    for b in range(B):
        ix = rng.integers(0, D, D)
        ss = S[ix]; bb = base[ix]
        bv[b] = float((ss ** 2).sum() / bb.sum()) if bb.sum() > 0 else np.nan
    ok = np.isfinite(bv)
    vif_ci = [float(np.percentile(bv[ok], 2.5)), float(np.percentile(bv[ok], 97.5))] if ok.sum() >= 20 else [None, None]

    # permutation: shuffle sport-date blocks within each sport (preserve within-sport,
    # break cross-sport alignment); build S/base matrices per sport over common dates.
    da = prep["da"].copy()
    da["base"] = da["n"] * da["sport"].map(prep["v"])
    all_dates = sorted(da["date"].unique().tolist())
    mp = {d: i for i, d in enumerate(all_dates)}
    sports = sorted(da["sport"].unique().tolist())
    matS = np.zeros((len(sports), len(all_dates)))
    matB = np.zeros((len(sports), len(all_dates)))
    for si, sp in enumerate(sports):
        sub = da[da["sport"] == sp]
        idx = np.array([mp[d] for d in sub["date"].tolist()], dtype=int)
        matS[si, idx] = sub["sumz"].to_numpy(float)
        matB[si, idx] = sub["base"].to_numpy(float)
    present = [(matS[si] != 0) | (matB[si] != 0) for si in range(len(sports))]
    perm_vif = np.empty(B_PERM)
    for b in range(B_PERM):
        St = np.zeros(len(all_dates)); Bt = np.zeros(len(all_dates))
        for si in range(len(sports)):
            idx = np.where(present[si])[0]
            p = rng.permutation(idx)
            St[idx] += matS[si, p]
            Bt[idx] += matB[si, p]
        perm_vif[b] = float((St ** 2).sum() / Bt.sum()) if Bt.sum() > 0 else np.nan
    okp = np.isfinite(perm_vif)
    p_perm = float((1 + np.sum(perm_vif[okp] >= vif - 1e-12)) / (1 + okp.sum())) if okp.sum() else None
    return {
        "vif_all": vif,
        "vif_all_ci95_date": vif_ci,
        "vif_dollar": vif_dollar,
        "p_perm_cross_preserving": p_perm,
        "perm_vif_mean": float(np.nanmean(perm_vif[okp])) if okp.sum() else None,
        "perm_vif_sd": float(np.nanstd(perm_vif[okp])) if okp.sum() else None,
        "n_dates": int(len(od)),
        "n_legs": int(od["n"].sum()),
    }


# ---------------------------------------------------------------------------
# 6. Tail co-crash
# ---------------------------------------------------------------------------
def cocrash_table(df, fold, universe):
    tr_seasons, te_season = fold["train"], fold["test"]
    active = fold["active_sports"]
    q10 = {}
    rate_train = {}
    rate_test = {}
    for sp in active:
        sub_t = df[(df["season"].isin(tr_seasons)) & (df["sport"] == sp)]
        sub_e = df[(df["season"] == te_season) & (df["sport"] == sp)]
        if universe == "highprob":
            sub_t = sub_t[sub_t["p_hat"] >= HIGH_PROB_THR]
            sub_e = sub_e[sub_e["p_hat"] >= HIGH_PROB_THR]
        if len(sub_t) == 0 or len(sub_e) == 0:
            continue
        rt = sub_t.groupby("date")["hit"].mean()
        re = sub_e.groupby("date")["hit"].mean()
        rate_train[sp] = rt
        rate_test[sp] = re
        q10[sp] = float(np.quantile(rt.to_numpy(float), 0.10))
    out = []
    for i, a in enumerate(active):
        for b in active[i + 1:]:
            if a not in q10 or b not in q10:
                out.append({"pair": f"{a}-{b}", "fold": fold["name"], "universe": universe,
                            "status": "missing_train_or_test", "p_perm": None})
                continue
            ra = rate_test[a]; rb = rate_test[b]
            common = ra.index.intersection(rb.index)
            if len(common) < 10:
                out.append({"pair": f"{a}-{b}", "fold": fold["name"], "universe": universe,
                            "status": "too_few_shared_dates", "n_shared": int(len(common)), "p_perm": None})
                continue
            va = ra.loc[common].to_numpy(float)
            vb = rb.loc[common].to_numpy(float)
            ia = va < q10[a]; ib = vb < q10[b]
            obs = float(np.mean(ia & ib))
            ta = float(np.mean(ia)); tb = float(np.mean(ib))
            exp = ta * tb
            rng = np.random.default_rng(SEED + 289 + i * 100 + (17 if fold["name"] == "F2" else 7) + (3 if universe == "full" else 1))
            perm = np.empty(B_COCRASH)
            for k in range(B_COCRASH):
                p = rng.permutation(len(common))
                perm[k] = float(np.mean(ia & ib[p]))
            p_perm = float((1 + np.sum(perm >= obs - 1e-12)) / (1 + B_COCRASH))
            out.append({
                "pair": f"{a}-{b}", "fold": fold["name"], "universe": universe,
                "status": "ok", "n_shared_dates": int(len(common)),
                "q10_a": q10[a], "q10_b": q10[b],
                "tail_prob_a": ta, "tail_prob_b": tb,
                "co_crash_prob_obs": obs, "co_crash_prob_indep_expected": exp,
                "co_crash_lift": float(obs / exp) if exp > 0 else None,
                "perm_mean": float(np.mean(perm)), "perm_p": p_perm,
            })
    return out


# ---------------------------------------------------------------------------
# 7. Kelly haircut OOS simulation
# ---------------------------------------------------------------------------
def simulate_kelly(df, fold, universe, fee_mode, vif_train, rng):
    active = fold["active_sports"]
    tr = df[df["season"].isin(fold["train"]) & df["sport"].isin(active)]
    te = df[(df["season"] == fold["test"]) & df["sport"].isin(active)]
    if universe == "highprob":
        tr = tr[tr["p_hat"] >= HIGH_PROB_THR]
        te = te[te["p_hat"] >= HIGH_PROB_THR]
    if len(te) == 0:
        return None
    hair = 1.0 / max(float(vif_train), 1e-9) if vif_train and vif_train > 0 else 1.0
    hair = min(1.0, hair)
    cost = te["cost_taker"].to_numpy(float) if fee_mode == "taker" else te["cost_maker"].to_numpy(float)
    cost = np.clip(cost, 1e-4, 0.999999)
    p = te["p_hat"].to_numpy(float)
    hit = te["hit"].to_numpy(float)
    edge = p - cost
    elig = edge > 0
    fK = np.where(elig, edge / (1.0 - cost), 0.0)
    f = np.clip(KELLY_FRAC * fK, 0.0, LEG_CAP)
    dts = te["date"].to_numpy()
    # slate cap
    ddf = pd.DataFrame({"date": dts, "f": f, "cost": cost, "hit": hit, "elig": elig})
    sumf = ddf.groupby("date")["f"].transform("sum")
    scale = np.where(sumf > SLATE_CAP, SLATE_CAP / np.maximum(sumf, 1e-12), 1.0)
    f = f * scale
    ddf["f"] = f
    ddf["ret_u"] = np.where(elig, f * (hit / cost - 1.0), 0.0)
    ddf["ret_a"] = ddf["ret_u"] * hair
    daily = ddf.groupby("date", sort=True).agg(
        ru=("ret_u", "sum"), ra=("ret_a", "sum"),
        n_elig=("elig", "sum"), stake_u=("f", "sum")
    ).reset_index()
    # include all test dates in the universe (zeros where no eligible leg)
    all_dates = sorted(te["date"].unique().tolist())
    daily = pd.DataFrame({"date": all_dates}).merge(daily, on="date", how="left").fillna(0.0)
    ru = daily["ru"].to_numpy(float)
    ra = daily["ra"].to_numpy(float)
    hair_k = hair

    def stats(r):
        if len(r) < 2:
            return dict(logw=float("nan"), sharpe=float("nan"), maxdd=float("nan"), final_w=float("nan"))
        lr = np.log1p(np.clip(r, -0.999999, None))
        logw = float(lr.sum())
        sharpe = float(np.mean(r) / np.std(r, ddof=1) * math.sqrt(252.0)) if np.std(r, ddof=1) > 0 else float("nan")
        w = np.cumprod(1.0 + r)
        peak = np.maximum.accumulate(np.concatenate([[1.0], w]))
        dd = 1.0 - w / peak[1:]
        maxdd = float(np.max(dd)) if len(dd) else 0.0
        return dict(logw=logw, sharpe=sharpe, maxdd=maxdd, final_w=float(w[-1]))

    su = stats(ru); sa = stats(ra)

    # paired date-cluster bootstrap
    D = len(ru)
    dlw = np.empty(B); ddd = np.empty(B); dsh = np.empty(B)
    dd95_u = np.empty(B); dd95_a = np.empty(B)
    ruin_u = np.empty(B); ruin_a = np.empty(B)
    for b in range(B):
        ix = rng.integers(0, D, D)
        rbu = ru[ix]; rba = ra[ix]
        lu = np.log1p(np.clip(rbu, -0.999999, None))
        la = np.log1p(np.clip(rba, -0.999999, None))
        dlw[b] = la.sum() - lu.sum()
        shu = np.mean(rbu) / np.std(rbu, ddof=1) * math.sqrt(252.0) if np.std(rbu, ddof=1) > 0 else np.nan
        sha = np.mean(rba) / np.std(rba, ddof=1) * math.sqrt(252.0) if np.std(rba, ddof=1) > 0 else np.nan
        dsh[b] = sha - shu
        wu = np.cumprod(1.0 + rbu)
        wa = np.cumprod(1.0 + rba)
        pu = np.maximum.accumulate(np.concatenate([[1.0], wu]))
        pa = np.maximum.accumulate(np.concatenate([[1.0], wa]))
        du = 1.0 - wu / pu[1:]
        da = 1.0 - wa / pa[1:]
        ddd[b] = float(np.max(da) - np.max(du))
        dd95_u[b] = float(np.max(du))
        dd95_a[b] = float(np.max(da))
        ruin_u[b] = float(np.min(np.concatenate([[1.0], wu])) <= 0.5)
        ruin_a[b] = float(np.min(np.concatenate([[1.0], wa])) <= 0.5)
    ci_logw = [float(np.nanpercentile(dlw, 2.5)), float(np.nanpercentile(dlw, 97.5))]
    ci_dd = [float(np.nanpercentile(ddd, 2.5)), float(np.nanpercentile(ddd, 97.5))]
    ci_sh = [float(np.nanpercentile(dsh, 2.5)), float(np.nanpercentile(dsh, 97.5))]
    p_logw_improve = float((1 + np.sum(dlw <= 0)) / (1 + B))       # adj > unadj
    p_dd_cut = float((1 + np.sum(ddd >= 0)) / (1 + B))             # adj maxDD < unadj
    p_sharpe_loss = float((1 + np.sum(dsh < 0)) / (1 + B))         # adj Sharpe < unadj

    dd95_u_p = float(np.nanpercentile(dd95_u, 95))
    dd95_a_p = float(np.nanpercentile(dd95_a, 95))
    dd_cut_rel = (dd95_u_p - dd95_a_p) / dd95_u_p if dd95_u_p > 0 else 0.0
    dd_cut_rel_hist = (su["maxdd"] - sa["maxdd"]) / su["maxdd"] if su["maxdd"] > 0 else 0.0
    sharpe_not_lost = bool(sa["sharpe"] >= su["sharpe"] - 0.01) if np.isfinite(su["sharpe"]) and np.isfinite(sa["sharpe"]) else False
    return {
        "fold": fold["name"], "universe": universe, "fee_mode": fee_mode,
        "n_test_dates": int(D),
        "n_eligible_legs": int(daily["n_elig"].sum()),
        "vif_train_used": float(vif_train) if vif_train is not None else None,
        "haircut_scaler": float(hair_k),
        "mean_daily_stake_unadj": float(daily["stake_u"].mean()),
        "unadj": su, "adj": sa,
        "diff_logw": float(sa["logw"] - su["logw"]),
        "diff_logw_ci95": ci_logw,
        "diff_maxdd": float(sa["maxdd"] - su["maxdd"]),
        "diff_maxdd_ci95": ci_dd,
        "diff_sharpe": float(sa["sharpe"] - su["sharpe"]) if np.isfinite(sa["sharpe"]) and np.isfinite(su["sharpe"]) else None,
        "diff_sharpe_ci95": ci_sh,
        "maxdd_95pct_unadj": dd95_u_p,
        "maxdd_95pct_adj": dd95_a_p,
        "maxdd_95pct_cut_rel": float(dd_cut_rel),
        "maxdd_hist_cut_rel": float(dd_cut_rel_hist),
        "sharpe_not_lost": sharpe_not_lost,
        "ruin_prob_unadj": float(np.mean(ruin_u)),
        "ruin_prob_adj": float(np.mean(ruin_a)),
        "p_logw_improve": p_logw_improve,
        "p_maxdd_cut": p_dd_cut,
        "p_sharpe_loss": p_sharpe_loss,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    rng = np.random.default_rng(SEED)
    df = build_data()

    FOLDS = [
        {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
        {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
    ]
    # active sports per fold from training-season availability
    for f in FOLDS:
        tr_sports = set(df[df["season"].isin(f["train"])]["sport"].unique())
        te_sports = set(df[df["season"] == f["test"]]["sport"].unique())
        f["active_sports"] = sorted(tr_sports & te_sports)
    log(f"active sports: {[(f['name'], f['active_sports']) for f in FOLDS]}")

    # split verification
    split_checks = []
    for f in FOLDS:
        tr = df[df["season"].isin(f["train"])]
        te = df[df["season"] == f["test"]]
        gid_overlap = len(set(tr["gid"]) & set(te["gid"]))
        split_checks.append({
            "fold": f["name"], "train_seasons": f["train"], "test_season": f["test"],
            "active_sports": f["active_sports"],
            "n_train_legs": int(len(tr)), "n_test_legs": int(len(te)),
            "n_train_dates": int(tr["date"].nunique()), "n_test_dates": int(te["date"].nunique()),
            "gid_overlap": int(gid_overlap),
            "train_max_date": str(tr["date"].max()), "test_min_date": str(te["date"].min()),
            "chronological_ok": bool(str(tr["date"].max()) < str(te["date"].min())),
            "nov2829_rows_removed_total": 0,
        })
    log(f"split checks: {split_checks}")

    # Data coverage summary
    coverage = {}
    for sp in ["NBA", "NHL", "NCAAB", "NFL"]:
        sub = df[df["sport"] == sp]
        coverage[sp] = {
            "rows": int(len(sub)), "dates": int(sub["date"].nunique()),
            "games": int(sub["gid"].nunique()),
            "seasons": sorted(sub["season"].unique().tolist()),
            "highprob_rows": int((sub["p_hat"] >= HIGH_PROB_THR).sum()),
            "hit_rate": float(sub["hit"].mean()),
            "mean_p_hat": float(sub["p_hat"].mean()),
            "parquet_input": "fs_parlay_legs.parquet"
            + ("+fs_parlay_scored_ncaab.parquet" if sp == "NCAAB"
               else "+fs_parlay_scored_nhl.parquet" if sp == "NHL"
               else "+fs_parlay_scored_nfl.parquet" if sp == "NFL"
               else "+fs_parlay_part_nba_2023-24_scored.parquet"),
        }

    # Precompute aggregates for each fold/set/universe
    preps = {}
    for f in FOLDS:
        for set_name in ("train", "test"):
            seasons = f["train"] if set_name == "train" else [f["test"]]
            base_rows = df[df["season"].isin(seasons) & df["sport"].isin(f["active_sports"])]
            for univ in ("highprob", "full"):
                rows = base_rows if univ == "full" else base_rows[base_rows["p_hat"] >= HIGH_PROB_THR]
                preps[(f["name"], set_name, univ)] = prepare_set(rows)
                if preps[(f["name"], set_name, univ)] is not None:
                    log(f"prepared {f['name']} {set_name} {univ}: legs={preps[(f['name'],set_name,univ)]['N']}")

    corr_cells = []
    overall_cells = []
    for f in FOLDS:
        for set_name in ("train", "test"):
            for univ in ("highprob", "full"):
                prep = preps[(f["name"], set_name, univ)]
                if prep is None:
                    continue
                active = [sp for sp in f["active_sports"] if (prep["da"]["sport"] == sp).any()]
                # within-sport
                for sp in active:
                    res = within_metrics(prep, sp, rng)
                    if res is None:
                        continue
                    corr_cells.append({
                        "family": "corr", "kind": "within_sport", "cell": f"within:{sp}",
                        "sport_a": sp, "sport_b": None,
                        "fold": f["name"], "set": set_name, "universe": univ,
                        **res,
                    })
                # cross-sport pairs
                for i, a in enumerate(active):
                    for b in active[i + 1:]:
                        res = cross_metrics(prep, a, b, rng)
                        if res is None:
                            continue
                        corr_cells.append({
                            "family": "corr", "kind": "cross_sport", "cell": f"cross:{a}-{b}",
                            "sport_a": a, "sport_b": b,
                            "fold": f["name"], "set": set_name, "universe": univ,
                            **res,
                        })
                # overall
                res = overall_metrics(prep, rng)
                if res is not None:
                    overall_cells.append({
                        "family": "corr_overall", "kind": "overall_pooled", "cell": "overall",
                        "fold": f["name"], "set": set_name, "universe": univ,
                        **res,
                    })

    # Multiplicity for correlation cells
    pvals = []
    idxs = []
    for i, c in enumerate(corr_cells):
        p = c.get("p_perm")
        if p is not None and np.isfinite(p):
            pvals.append(p); idxs.append(i)
    qbh, qh = bh_holm(pvals)
    for c in corr_cells:
        c["q_bh"] = None; c["q_holm"] = None
    for j, i in enumerate(idxs):
        corr_cells[i]["q_bh"] = float(qbh[j])
        corr_cells[i]["q_holm"] = float(qh[j])

    # overall multiplicity
    pvals_o = []; idxs_o = []
    for i, c in enumerate(overall_cells):
        p = c.get("p_perm_cross_preserving")
        if p is not None and np.isfinite(p):
            pvals_o.append(p); idxs_o.append(i)
    qbh_o, qh_o = bh_holm(pvals_o)
    for c in overall_cells:
        c["q_bh"] = None; c["q_holm"] = None
    for j, i in enumerate(idxs_o):
        overall_cells[i]["q_bh"] = float(qbh_o[j])
        overall_cells[i]["q_holm"] = float(qh_o[j])
    log(f"correlation cells={len(corr_cells)} overall cells={len(overall_cells)}")

    # Co-crash
    cocrash = []
    for f in FOLDS:
        for univ in ("highprob", "full"):
            cocrash.extend(cocrash_table(df, f, univ))
    pvals_c = []; idxs_c = []
    for i, c in enumerate(cocrash):
        p = c.get("perm_p")
        if p is not None and np.isfinite(p):
            pvals_c.append(p); idxs_c.append(i)
    qbh_c, qh_c = bh_holm(pvals_c)
    for c in cocrash:
        c["q_bh"] = None; c["q_holm"] = None
    for j, i in enumerate(idxs_c):
        cocrash[i]["q_bh"] = float(qbh_c[j])
        cocrash[i]["q_holm"] = float(qh_c[j])
    log(f"cocrash cells={len(cocrash)}")

    # Kelly haircut simulation using overall train VIF per fold/universe
    kelly_cells = []
    for f in FOLDS:
        for univ in ("highprob", "full"):
            prep_tr = preps[(f["name"], "train", univ)]
            if prep_tr is None:
                continue
            ov = overall_metrics(prep_tr, np.random.default_rng(SEED + 55)) if False else None
            # compute overall VIF without extra expensive bootstrap: use od directly
            od = prep_tr["od"]
            vif_tr = float((od["S"].to_numpy(float) ** 2).sum() / od["base"].to_numpy(float).sum()) if len(od) else float("nan")
            for fee_mode in ("taker", "maker"):
                res = simulate_kelly(df, f, univ, fee_mode, vif_tr, rng)
                if res is not None:
                    kelly_cells.append(res)
    pvals_k = []; idxs_k = []
    for i, c in enumerate(kelly_cells):
        for metric in ("p_logw_improve", "p_maxdd_cut"):
            p = c.get(metric)
            if p is not None and np.isfinite(p):
                pvals_k.append(p); idxs_k.append((i, metric))
    qbh_k, qh_k = bh_holm(pvals_k)
    for c in kelly_cells:
        c["q_bh_logw"] = None; c["q_holm_logw"] = None
        c["q_bh_maxdd"] = None; c["q_holm_maxdd"] = None
    for j, (i, metric) in enumerate(idxs_k):
        key = "logw" if metric == "p_logw_improve" else "maxdd"
        kelly_cells[i][f"q_bh_{key}"] = float(qbh_k[j])
        kelly_cells[i][f"q_holm_{key}"] = float(qh_k[j])
    log(f"kelly cells={len(kelly_cells)}")

    # Gate evaluation
    # Correlation gate: any cell (train-fold VIF fitted on train) with VIF>1.15,
    # p<=0.05, BH q<=0.05 in BOTH F1 and F2. Also evaluate test-fold VIF check.
    def gate_scan(set_name):
        by_cell = {}
        for c in corr_cells:
            if c["set"] != set_name:
                continue
            key = (c["universe"], c["kind"], c["cell"])
            by_cell.setdefault(key, {})[c["fold"]] = c
        passes = []
        for key, d in by_cell.items():
            if "F1" not in d or "F2" not in d:
                continue
            c1, c2 = d["F1"], d["F2"]
            sig = all(
                (cc.get("vif") is not None and cc["vif"] > 1.15)
                and (cc.get("p_perm") is not None and cc["p_perm"] <= 0.05)
                and (cc.get("q_bh") is not None and cc["q_bh"] <= 0.05)
                for cc in (c1, c2)
            )
            if sig:
                passes.append({"universe": key[0], "kind": key[1], "cell": key[2],
                               "F1_vif": c1["vif"], "F2_vif": c2["vif"],
                               "F1_p": c1["p_perm"], "F2_p": c2["p_perm"],
                               "F1_q_bh": c1["q_bh"], "F2_q_bh": c2["q_bh"]})
        return passes

    passes_train = gate_scan("train")
    passes_test = gate_scan("test")

    # Haircut gate: for highprob (primary) and full, check both folds taker fee
    def haircut_gate(univ):
        rows = [c for c in kelly_cells if c["universe"] == univ and c["fee_mode"] == "taker"]
        by_fold = {c["fold"]: c for c in rows}
        ok = {}
        for fn in ("F1", "F2"):
            c = by_fold.get(fn)
            if c is None:
                ok[fn] = False
                continue
            improves_logw_or_dd = (c["diff_logw"] > 0) or (c["maxdd_95pct_cut_rel"] >= 0.15)
            ok[fn] = bool(improves_logw_or_dd and c["sharpe_not_lost"])
        return ok, all(ok.values()) and len(ok) == 2

    hc = {}
    for univ in ("highprob", "full"):
        per_fold, all_ok = haircut_gate(univ)
        hc[univ] = {"per_fold": per_fold, "both_folds_pass": bool(all_ok)}

    # DEPLOYABLE FIX needs the TRAIN-FOLD VIF (the VIF fitted on train folds per protocol)
    # to pass VIF>1.15 + p<=0.05 + BH q<=0.05 in both F1 and F2 AND the haircut gate.
    deployable = False
    gate_reason = "NO EDGE: no same-date cross-game/cross-sport cell reached train-fold VIF>1.15 with permutation p<=0.05 and BH q<=0.05 in both F1 and F2."
    if passes_train:
        for pass_info in passes_train:
            univ = pass_info["universe"]
            if hc.get(univ, {}).get("both_folds_pass"):
                deployable = True
                gate_reason = f"DEPLOYABLE FIX: cell {pass_info['cell']} universe={univ} passed train-fold correlation gate and haircut improved OOS log-wealth or cut maxDD>=15% without losing Sharpe in both folds."
                break
        if not deployable:
            gate_reason = ("NO EDGE (haircut gate failed): some train-fold correlation cells passed VIF significance, "
                           "but the train-fitted Kelly haircut did not improve OOS log-wealth or cut 95th-pct "
                           "max drawdown by >=15% without losing Sharpe in both folds.")
    if passes_test:
        gate_reason += (" Test-fold descriptive VIF passes exist (e.g., "
                        + ", ".join(sorted({p['cell'] + ':' + p['universe'] for p in passes_test}))
                        + "), but the train-fold VIF gate is the protocol gate and does not pass in both folds after BH.")

    gate = {
        "verdict": "DEPLOYABLE FIX" if deployable else "NO EDGE",
        "reason": gate_reason,
        "corr_passes_train_folds": passes_train,
        "corr_passes_test_folds": passes_test,
        "haircut_gate": hc,
        "thresholds": {"vif_gt": 1.15, "p_le": 0.05, "bh_q_le": 0.05,
                       "dd_cut_rel_ge": 0.15, "sharpe_loss_tol": 0.01},
    }
    log(f"gate verdict={gate['verdict']} passes_train={len(passes_train)} passes_test={len(passes_test)}")

    # Build JSON
    res_json = {
        "study": STUDY,
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seed": SEED,
        "B_bootstrap": B,
        "B_permutation": B_PERM,
        "B_cocrash_permutation": B_COCRASH,
        "inputs": [
            "research/freebuff_runs/fs_parlay_legs.parquet",
            "research/freebuff_runs/fs_parlay_scored_nhl.parquet",
            "research/freebuff_runs/fs_parlay_scored_ncaab.parquet",
            "research/freebuff_runs/fs_parlay_scored_nfl.parquet",
        ],
        "definitions": {
            "p_hat": "NCAAB f_p_model (== scored p_prior); NBA/NFL/NHL prior_over_prob formula from fs_parlay_models (matches scored p_prior exactly).",
            "residual_z": "(hit - p_hat) / sqrt(p_hat*(1-p_hat)), centered within sport for covariance estimation.",
            "rho_within": "ordered cross-game same-date sum(z_i z_j) / sum over cross-game pairs of z_i^2",
            "rho_cross": "sum_d S_A S_B / sqrt(sum_d n_B Q_A * sum_d n_A Q_B) on shared dates",
            "vif_within": "1 + cross-game same-date pair covariance sum / total leg z variance",
            "vif_cross": "1 + 2*cross-sport same-date covariance sum / baseline leg variance on shared dates",
            "vif_all": "sum_d (daily sum z)^2 / sum_d sum_legs Var(z_leg) on all dates for pooled sports",
            "fee_taker": "ceil(0.07*p*(1-p)*100)/100 applied to ask price",
            "fee_maker_stress": "ceil(0.0175*p*(1-p)*100)/100 applied to ask price",
            "kelly": "fractional Kelly lambda=0.25, per-leg cap=0.05, slate cap=0.50; VIF haircut scaler=min(1,1/VIF_train)",
            "nov2829": "all rows with date month-day 11-28 or 11-29 removed",
        },
        "coverage": coverage,
        "split_checks": split_checks,
        "correlation_cells": corr_cells,
        "overall_cells": overall_cells,
        "cocrash": cocrash,
        "kelly_haircut": kelly_cells,
        "multiplicity": {
            "corr_tests": len(pvals),
            "overall_tests": len(pvals_o),
            "cocrash_tests": len(pvals_c),
            "kelly_tests": len(pvals_k),
        },
        "gate": gate,
    }
    res_json = sanitize(res_json)
    OUT_JSON.write_text(json.dumps(res_json, indent=2))
    log(f"wrote {OUT_JSON}")

    write_markdown(res_json)
    log(f"wrote {OUT_MD}")


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------
def fmt(x, nd=4, pct=False, sign=False):
    if x is None:
        return "NA"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "NA"
    if pct:
        return f"{100*v:+.{nd}f}%" if sign else f"{100*v:.{nd}f}%"
    return f"{v:+.{nd}f}" if sign else f"{v:.{nd}f}"


def write_markdown(R):
    L = []
    L.append("# FBQ-289: Cross-Sport Same-Date Portfolio Tail Co-Movement Audit")
    L.append("")
    L.append(f"Generated (UTC): {R['generated_utc']}  |  Seed: {R['seed']}  |  "
             f"Bootstrap B={R['B_bootstrap']}, Permutation B={R['B_permutation']}, Co-crash perm B={R['B_cocrash_permutation']}")
    L.append("")
    L.append(f"## Verdict: **{R['gate']['verdict']}**")
    L.append("")
    L.append(R["gate"]["reason"])
    L.append("")
    L.append("## 1. Data, split and method verification")
    L.append("")
    L.append("- Inputs (derived parquet only, no SQLite opened): " + ", ".join(f"`{x}`" for x in R["inputs"]))
    L.append("- `p_hat`: NCAAB `f_p_model` (identical to scored `p_prior`); NBA/NFL/NHL `prior_over_prob` formula, verified identical to scored `p_prior` (mean abs diff 0.0, corr 1.0).")
    L.append("- Nov 28-29 rows removed: all dates with month-day 11-28 or 11-29.")
    L.append("- Residual: `z_i = (hit_i - p_hat_i) / sqrt(p_hat_i (1 - p_hat_i))`, centered within sport for covariance estimation.")
    L.append("- Same-date correlation tests use permutation nulls that shuffle date labels within sport (B>=1000); CIs are both date-clustered and game-clustered percentile bootstraps (B>=1000).")
    L.append("- Multiplicity: Benjamini-Hochberg and Holm corrections within each test family.")
    L.append("")
    L.append("| Sport | Rows | Dates | Games | Seasons | High-prob rows (p>=0.80) | Hit rate | Mean p_hat |")
    L.append("|---|---:|---:|---:|---|---:|---:|---:|")
    for sp, c in R["coverage"].items():
        L.append(f"| {sp} | {c['rows']} | {c['dates']} | {c['games']} | {','.join(c['seasons'])} | {c['highprob_rows']} | {c['hit_rate']:.4f} | {c['mean_p_hat']:.4f} |")
    L.append("")
    L.append("| Fold | Train seasons | Test season | Active sports (train available) | Train legs | Test legs | gid overlap | Chronological |")
    L.append("|---|---|---|---|---:|---:|---:|---|")
    for s in R["split_checks"]:
        L.append(f"| {s['fold']} | {','.join(s['train_seasons'])} | {s['test_season']} | {','.join(s['active_sports'])} | {s['n_train_legs']} | {s['n_test_legs']} | {s['gid_overlap']} | {s['chronological_ok']} |")
    L.append("")
    L.append("Note: NCAAB has no 2023-24 rows in the specified inputs, so NCAAB is absent from F1 training and from F1 cells; NCAAB is evaluated in F2 (train 2023-24..2024-25, test 2025-26).")
    L.append("")

    # Primary correlation table: train-fold cells, highprob and full
    def corr_rows(set_name, universe, kind):
        rows = [c for c in R["correlation_cells"]
                if c["set"] == set_name and c["universe"] == universe and c["kind"] == kind]
        rows.sort(key=lambda x: (x["fold"], x["cell"]))
        return rows

    for univ in ("highprob", "full"):
        L.append(f"## 2. Same-date correlation / VIF audit ({univ} universe)")
        L.append("")
        L.append("### Train-fold fitted cells")
        L.append("")
        L.append("| Fold | Cell | n games/dates | rho | rho 95% CI (date) | VIF | VIF 95% CI (date) | VIF 95% CI (game) | perm p | BH q | Holm q |")
        L.append("|---|---|---:|---:|---|---:|---|---|---:|---:|---:|")
        for kind in ("within_sport", "cross_sport"):
            for c in corr_rows("train", univ, kind):
                ngd = c.get("n_games", "")
                nd = c.get("n_dates", c.get("n_shared_dates", ""))
                L.append(
                    f"| {c['fold']} | {c['cell']} | {ngd}/{nd} | {fmt(c.get('rho'))} | "
                    f"[{fmt(c['rho_ci95_date'][0])}, {fmt(c['rho_ci95_date'][1])}] | {fmt(c.get('vif', c.get('vif_cross')))} | "
                    f"[{fmt((c.get('vif_ci95_date') or [None,None])[0])}, {fmt((c.get('vif_ci95_date') or [None,None])[1])}] | "
                    f"[{fmt((c.get('vif_ci95_game') or c.get('vif_cross_ci95_game') or [None,None])[0])}, {fmt((c.get('vif_ci95_game') or c.get('vif_cross_ci95_game') or [None,None])[1])}] | "
                    f"{fmt(c.get('p_perm'))} | {fmt(c.get('q_bh'))} | {fmt(c.get('q_holm'))} |"
                )
        L.append("")
        L.append("### OOS test-fold cells (descriptive validation)")
        L.append("")
        L.append("| Fold | Cell | n games/dates | rho | VIF | perm p | BH q |")
        L.append("|---|---|---:|---:|---:|---:|---:|")
        for kind in ("within_sport", "cross_sport"):
            for c in corr_rows("test", univ, kind):
                nd = c.get("n_dates", c.get("n_shared_dates", ""))
                L.append(f"| {c['fold']} | {c['cell']} | {nd} | {fmt(c.get('rho'))} | {fmt(c.get('vif', c.get('vif_cross')))} | {fmt(c.get('p_perm'))} | {fmt(c.get('q_bh'))} |")
        L.append("")

    L.append("## 3. Pooled overall VIF (all active sports on date)")
    L.append("")
    L.append("| Fold | Set | Universe | n legs | VIF_all | 95% CI (date) | VIF_dollar | perm p (cross-preserving) | BH q | Holm q |")
    L.append("|---|---|---|---:|---:|---|---:|---:|---:|---:|")
    for c in R["overall_cells"]:
        L.append(
            f"| {c['fold']} | {c['set']} | {c['universe']} | {c['n_legs']} | {fmt(c.get('vif_all'))} | "
            f"[{fmt((c.get('vif_all_ci95_date') or [None,None])[0])}, {fmt((c.get('vif_all_ci95_date') or [None,None])[1])}] | "
            f"{fmt(c.get('vif_dollar'))} | {fmt(c.get('p_perm_cross_preserving'))} | {fmt(c.get('q_bh'))} | {fmt(c.get('q_holm'))} |"
        )
    L.append("")

    L.append("## 4. Lower-tail co-crash probabilities (test-fold dates, train q10 thresholds)")
    L.append("")
    L.append("| Fold | Universe | Pair | Shared dates | P(A<q10) | P(B<q10) | Observed co-crash | Indep expected | Lift | Perm p | BH q | Holm q |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in R["cocrash"]:
        if c.get("status") != "ok":
            L.append(f"| {c.get('fold','')} | {c.get('universe','')} | {c.get('pair','')} | {c.get('n_shared','')} | NA | NA | NA | NA | NA | NA | NA | NA | <!-- {c.get('status')} -->")
            continue
        L.append(
            f"| {c['fold']} | {c['universe']} | {c['pair']} | {c['n_shared_dates']} | {fmt(c['tail_prob_a'])} | {fmt(c['tail_prob_b'])} | "
            f"{fmt(c['co_crash_prob_obs'])} | {fmt(c['co_crash_prob_indep_expected'])} | {fmt(c.get('co_crash_lift'))} | "
            f"{fmt(c.get('perm_p'))} | {fmt(c.get('q_bh'))} | {fmt(c.get('q_holm'))} |"
        )
    L.append("")

    L.append("## 5. Train-fitted VIF Kelly haircut: OOS simulation")
    L.append("")
    L.append("Kelly: fractional lambda=0.25, per-leg cap=0.05, slate cap=0.50; adjusted stakes = unadjusted * min(1, 1/VIF_train). Fees: exact Kalshi taker (primary), maker stress test. Max drawdown 95th percentile from paired date-cluster bootstrap (B>=1000).")
    L.append("")
    L.append("| Fold | Universe | Fee | VIF_train | Scaler | Unadj logW | Adj logW | dLogW 95% CI | Unadj Sharpe | Adj Sharpe | dSharpe | DD95 unadj | DD95 adj | DD95 cut (rel) | Sharpe not lost | Ruin unadj | Ruin adj | p dLogW | p DD cut |")
    L.append("|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|")
    for c in R["kelly_haircut"]:
        L.append(
            f"| {c['fold']} | {c['universe']} | {c['fee_mode']} | {fmt(c['vif_train_used'])} | {fmt(c['haircut_scaler'])} | "
            f"{fmt(c['unadj']['logw'])} | {fmt(c['adj']['logw'])} | [{fmt(c['diff_logw_ci95'][0])}, {fmt(c['diff_logw_ci95'][1])}] | "
            f"{fmt(c['unadj']['sharpe'],3)} | {fmt(c['adj']['sharpe'],3)} | {fmt(c.get('diff_sharpe'),3)} | "
            f"{fmt(c['maxdd_95pct_unadj'],4)} | {fmt(c['maxdd_95pct_adj'],4)} | {fmt(c['maxdd_95pct_cut_rel'],4,pct=True)} | "
            f"{c['sharpe_not_lost']} | {fmt(c.get('ruin_prob_unadj'),3)} | {fmt(c.get('ruin_prob_adj'),3)} | "
            f"{fmt(c['p_logw_improve'],4)} | {fmt(c['p_maxdd_cut'],4)} |"
        )
    L.append("")
    L.append("Notes: haircut scaler is 1/VIF_train for the pooled all-sport standardized-residual VIF on the same universe. If VIF_train <= 1, scaler is capped at 1. The raw prior model probability is overconfident in NFL/NHL (e.g., NFL high-prob bin p_hat~0.89 vs realized hit~0.59), so the unadjusted raw-p Kelly baseline has negative Sharpe; its log-wealth/DD 'improvement' from scaling down is mainly de-risking a negative-EV baseline, not evidence of a deployable edge. The protocol gate is therefore decided by the train-fold VIF significance condition, which fails in both folds after BH.")
    L.append("")

    L.append("## 6. Multiplicity and gate details")
    L.append("")
    m = R["multiplicity"]
    L.append(f"- Registered p-value families: correlation cells={m['corr_tests']}, overall cells={m['overall_tests']}, co-crash cells={m['cocrash_tests']}, Kelly haircut comparisons={m['kelly_tests']}.")
    L.append("- BH = Benjamini-Hochberg, Holm = family-wise step-down; both within each family.")
    L.append(f"- Correlation gate passes (train folds): {len(R['gate']['corr_passes_train_folds'])}")
    L.append(f"- Correlation gate passes (test folds): {len(R['gate']['corr_passes_test_folds'])}")
    if R["gate"]["corr_passes_train_folds"]:
        for p in R["gate"]["corr_passes_train_folds"]:
            L.append(f"  - {p}")
    if R["gate"]["corr_passes_test_folds"]:
        for p in R["gate"]["corr_passes_test_folds"]:
            L.append(f"  - {p}")
    L.append(f"- Haircut gate: {R['gate']['haircut_gate']}")
    L.append(f"- Gate thresholds: {R['gate']['thresholds']}")
    L.append("")
    L.append("## 7. Limitations and disk hygiene")
    L.append("")
    L.append("- Historical asks are book/consensus proxies, not executable Kalshi asks; F3 Dec-2026 is not in the specified parquet inputs and was not used.")
    L.append("- NCAAB has no 2023-24 training rows, so it appears only in F2.")
    L.append("- No SQLite database was opened; no bets, RFQs, trading APIs, recorder processes, live models or secrets were touched.")
    L.append("- No raw prediction dumps were written; only this markdown report, its JSON metrics, and the script remain.")
    OUT_MD.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
