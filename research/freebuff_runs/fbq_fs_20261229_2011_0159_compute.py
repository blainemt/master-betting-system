#!/usr/bin/env python3
"""FBQ-FS-20261229-2011-0159 (prop_markets_alt_lines; ALL) compute.

Runs in an Agent37 sandbox (or locally with AGENT37_INPUT_DIR / AGENT37_OUTPUT_DIR).
Reads compact inputs and writes results.json, multiple_testing_ledger.csv,
calibration_summary.csv, leakage_checks.json, near_miss_diagnostics.csv and a
few canonical OOS slices (deleted after frozen evaluation).

Research only. Real-vig historical asks / real Kalshi F3 asks only; no
translated_main_fair / synthetic asks; no SQLite; no bets/APIs; cutoff 2026-12-26.
"""
from __future__ import annotations

import json
import math
import os
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

T0 = time.time()
SEED = 20261229
B_BOOT = 1000
FEE_RATE = 0.07
MIN_N = 30
MAX_DATE = "2026-12-26"

IN_ENV = os.environ.get("AGENT37_INPUT_DIR")
OUT_ENV = os.environ.get("AGENT37_OUTPUT_DIR")
IN_DIR = Path(IN_ENV) if IN_ENV else Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_2011_0159_work/inputs")
OUT_DIR = Path(OUT_ENV) if OUT_ENV else Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261229_2011_0159_work")
OUT_DIR.mkdir(parents=True, exist_ok=True)
CANON_DIR = OUT_DIR / "canonical"
CANON_DIR.mkdir(parents=True, exist_ok=True)


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


def find_input(name):
    p = IN_DIR / name
    if p.exists():
        return p
    hits = sorted(Path(IN_DIR).rglob(name)) if IN_DIR.exists() else []
    if not hits:
        raise FileNotFoundError(f"missing input {name} under {IN_DIR}")
    return hits[0]


def safe(x, nd=8):
    try:
        v = float(x)
        if not np.isfinite(v):
            return None
        return round(v, nd)
    except Exception:
        return None


def fee_flat_dollar(ask):
    """Exact Kalshi taker fee for a flat-$1 stake (contracts=1/ask)."""
    a = np.clip(np.asarray(ask, float), 1e-6, 1 - 1e-6)
    c = 1.0 / a
    return np.ceil(FEE_RATE * c * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.asarray(x, float)
    out = np.empty_like(x)
    pos = x >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-x[pos]))
    ex = np.exp(x[~pos])
    out[~pos] = ex / (1.0 + ex)
    return out


# ---------------------------------------------------------------------------
# metrics / bootstrap / cluster tests
# ---------------------------------------------------------------------------
def cluster_t(x, clusters):
    x = np.asarray(x, float)
    if len(x) < 2:
        return None, None, None, 0
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    G = len(uniq)
    if G < 2:
        return None, None, None, G
    n = len(x)
    m = float(x.mean())
    sums = np.bincount(codes, weights=x, minlength=G)
    counts = np.bincount(codes, minlength=G).astype(float)
    T = sums - counts * m
    var = (G / (G - 1.0)) * float((T ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    t = m / se if se > 0 else None
    if t is None:
        return None, None, None, G
    p_two = float(2.0 * stats.t.sf(abs(t), df=max(G - 1, 1)))
    p_one = float(stats.t.sf(t, df=max(G - 1, 1)) if t > 0 else 1.0)
    return float(t), p_two, p_one, int(G)


def boot_roi(post, cap, clusters, B=B_BOOT, seed=SEED):
    post = np.asarray(post, float)
    cap = np.asarray(cap, float)
    n = len(post)
    if n == 0:
        return [None, None], None
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return [None, None], None
    num = np.bincount(codes, weights=post, minlength=C)
    den = np.bincount(codes, weights=cap, minlength=C)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        d = den[ii].sum()
        stats_b[b] = num[ii].sum() / d if d > 0 else np.nan
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return [None, None], None
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_le0 = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    return [float(lo), float(hi)], p_le0


def eval_cell(g, test_type, variant_id, fold, side_label, note="", in_bh=True):
    n = int(len(g))
    if n == 0:
        return None
    ask = g["ask"].to_numpy(float)
    fair = g["fair"].to_numpy(float)
    y = g["y"].to_numpy(float)
    post = g["profit_post"].to_numpy(float)
    cap = g["cap_post"].to_numpy(float)
    pre = g["profit_pre"].to_numpy(float)
    roi_row = g["roi_row"].to_numpy(float)
    roi_port = float(post.sum() / cap.sum()) if cap.sum() > 0 else None
    roi_pre = float(pre.sum() / cap.sum()) if cap.sum() > 0 else None
    gid = g["gid"].astype(str).to_numpy()
    date = g["date"].astype(str).to_numpy()
    t_g, p2_g, p1_g, G_g = cluster_t(roi_row, gid)
    t_d, p2_d, p1_d, G_d = cluster_t(roi_row, date)
    seed = (zlib.crc32(f"{variant_id}|{fold}|{test_type}".encode()) + SEED) % (2 ** 31 - 1)
    ci_g, ple0_g = boot_roi(post, cap, gid, B=B_BOOT, seed=seed)
    ci_d, ple0_d = boot_roi(post, cap, date, B=B_BOOT, seed=seed + 7)
    hit_fair = float((y - fair).mean())
    t_hf, p_hf, _, _ = cluster_t(y - fair, gid)
    return {
        "test_type": test_type,
        "variant_id": variant_id,
        "fold": fold,
        "side": side_label,
        "n": n,
        "n_games": int(G_g),
        "n_dates": int(G_d),
        "ask_mean": safe(ask.mean()),
        "fair_mean": safe(fair.mean()),
        "hit_rate": safe(y.mean()),
        "hit_minus_fair": safe(hit_fair),
        "hit_minus_fair_pp": safe(100.0 * hit_fair),
        "roi_pre_fee": safe(roi_pre),
        "roi_post_fee": safe(roi_port),
        "roi_mean_row": safe(roi_row.mean()),
        "roi_boot95_game": ci_g,
        "roi_boot95_date": ci_d,
        "p_le0_game_boot": safe(ple0_g),
        "p_le0_date_boot": safe(ple0_d),
        "cluster_t_game": safe(t_g),
        "cluster_t_date": safe(t_d),
        "p_value_date_two": safe(p2_d),
        "p_value_date_one": safe(p1_d),
        "p_value_game_two": safe(p2_g),
        "p_value_game_one": safe(p1_g),
        "hit_minus_fair_p": safe(p_hf),
        "brier_ask": safe(float(np.mean((ask - y) ** 2))),
        "brier_fair": safe(float(np.mean((fair - y) ** 2))),
        "insufficient_n": bool(n < MIN_N),
        "in_bh": bool(in_bh),
        "note": note,
    }


# ---------------------------------------------------------------------------
# logistic ladder model
# ---------------------------------------------------------------------------
SM_KEYS = ["NBA|pts", "NBA|reb", "NBA|ast", "NBA|tpm", "NHL|pts", "NHL|sog",
           "NFL|rec_yds", "NFL|rec", "NFL|rush_yds"]


def build_features(r):
    fl = logit(r["fair_yes"].to_numpy(float))
    off = np.clip(pd.to_numeric(r["offset"], errors="coerce").fillna(0).to_numpy(float), -6, 6)
    abs_off = np.abs(off)
    lower = (r["sign"].astype(str) == "lower").to_numpy(float)
    higher = (r["sign"].astype(str) == "higher").to_numpy(float)
    near = (r["rung_bucket"].astype(str) == "near").to_numpy(float)
    far = (r["rung_bucket"].astype(str) == "far").to_numpy(float)
    cols = [fl, off, abs_off, lower, higher, near, far, fl * off, fl * fl]
    names = ["fl", "off", "abs_off", "lower", "higher", "near", "far", "fl_off", "fl2"]
    sm = (r["sport"].astype(str) + "|" + r["market"].astype(str)).to_numpy()
    for k in SM_KEYS:
        cols.append((sm == k).astype(float))
        names.append("sm_" + k.replace("|", "_"))
    X = np.column_stack(cols + [np.ones(len(r))])
    names = names + ["intercept"]
    return X, names


def fit_logit(X, y, lam=1.0, iters=30):
    n, d = X.shape
    pen = np.eye(d) * lam
    pen[-1, -1] = 0.0
    beta = np.zeros(d)
    for _ in range(iters):
        p = sigmoid(X @ beta)
        w = np.clip(p * (1 - p), 1e-9, None)
        g = X.T @ (y - p) - pen @ beta
        H = (X.T * w) @ X + pen
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta = beta + step
        if np.max(np.abs(step)) < 1e-7:
            break
    return beta


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece_10bin(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, bins - 1)
    tot = 0.0
    for b in range(bins):
        m = idx == b
        nb = int(m.sum())
        if nb == 0:
            continue
        tot += nb * abs(float(p[m].mean()) - float(y[m].mean()))
    return float(tot / len(p)) if len(p) else None


def fit_calibration(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    if len(p) < 20 or y.min() == y.max():
        return None, None
    X = np.column_stack([logit(p), np.ones(len(p))])
    beta = fit_logit(X, y, lam=0.0, iters=25)
    return float(beta[1]), float(beta[0])


# ---------------------------------------------------------------------------
# load panels
# ---------------------------------------------------------------------------
def make_sides(rungs):
    yes = rungs.copy()
    yes["side"] = "yes"
    yes["ask"] = yes["ask_yes"]
    yes["fair"] = yes["fair_yes"]
    yes["y"] = yes["y_yes"]
    no = rungs.copy()
    no["side"] = "no"
    no["ask"] = no["ask_no"]
    no["fair"] = 1.0 - no["fair_yes"]
    no["y"] = 1.0 - no["y_yes"]
    s = pd.concat([yes, no], ignore_index=True)
    for c in ["ask", "fair", "y"]:
        s[c] = pd.to_numeric(s[c], errors="coerce")
    ok = (s["ask"].between(0.02, 0.98) & s["fair"].between(1e-4, 1 - 1e-4)
          & s["y"].isin([0.0, 1.0]))
    s = s[ok].copy()
    fee = fee_flat_dollar(s["ask"].to_numpy())
    s["fee"] = fee
    s["cap_post"] = 1.0 + s["fee"]
    s["profit_pre"] = s["y"].to_numpy() * (1.0 / s["ask"].to_numpy() - 1.0) - (1.0 - s["y"].to_numpy())
    s["profit_post"] = s["profit_pre"] - s["fee"]
    s["roi_row"] = s["profit_post"] / s["cap_post"]
    s["gid"] = s["gid"].astype(str)
    s["date"] = s["date"].astype(str)
    return s


def add_violation_flags(rungs):
    """Ladder monotonicity violations vs the player-game-market main fair_yes."""
    main = rungs[rungs["rung_bucket"] == "main"][["gid", "pid", "market", "src", "fair_yes"]].copy()
    main = main.rename(columns={"fair_yes": "main_fair_yes"})
    main = main.drop_duplicates(["gid", "pid", "market", "src"])
    r = rungs.merge(main, on=["gid", "pid", "market", "src"], how="left")
    r["higher_violation"] = (r["sign"] == "higher") & (r["fair_yes"] > r["main_fair_yes"] + 1e-6)
    r["lower_violation"] = (r["sign"] == "lower") & (r["fair_yes"] < r["main_fair_yes"] - 1e-6)
    return r


def build_prior_features(hist):
    """Strictly-prior player-game features from historical main rows only."""
    m = hist[hist["rung_bucket"] == "main"][
        ["sport", "pid", "market", "gid", "date", "main_line", "actual"]
    ].copy()
    m["date_dt"] = pd.to_datetime(m["date"], errors="coerce")
    m = m.sort_values(["sport", "pid", "market", "date_dt", "gid"]).reset_index(drop=True)
    grp = m.groupby(["sport", "pid", "market"], sort=False)
    m["prior_actual"] = grp["actual"].shift(1)
    m["prior_date"] = grp["date_dt"].shift(1)
    m["rest_days"] = (m["date_dt"] - m["prior_date"]).dt.days
    # prior row must be strictly earlier date
    m.loc[~(m["prior_date"] < m["date_dt"]), ["prior_actual", "rest_days"]] = np.nan
    m["prior_under_nm"] = (m["prior_actual"] == m["main_line"] - 0.5)
    m["prior_over_nm"] = (m["prior_actual"] == m["main_line"] + 0.5)
    m["prior_hot"] = m["prior_actual"] > m["main_line"]
    m["prior_cold"] = m["prior_actual"] < m["main_line"]
    m["prior_exists"] = m["prior_actual"].notna()
    cols = ["gid", "pid", "market", "prior_actual", "rest_days", "prior_under_nm",
            "prior_over_nm", "prior_hot", "prior_cold", "prior_exists"]
    pf = m[cols].copy()
    return pf


def define_generic_variants(sdf):
    """Generic rung/side variants on the combined hist + f3_alt side frame."""
    V = []
    ask = sdf["ask"].to_numpy(float)
    b = sdf["rung_bucket"].astype(str).to_numpy()
    sg = sdf["sign"].astype(str).to_numpy()
    sd = sdf["side"].astype(str).to_numpy()
    sport = sdf["sport"].astype(str).to_numpy()
    market = sdf["market"].astype(str).to_numpy()
    line = pd.to_numeric(sdf["line"], errors="coerce").to_numpy(float)
    books = pd.to_numeric(sdf.get("books", pd.Series(np.nan, index=sdf.index)), errors="coerce").to_numpy(float)
    hviol = sdf["higher_violation"].fillna(False).to_numpy(bool)
    lviol = sdf["lower_violation"].fillna(False).to_numpy(bool)
    p_under = sdf["prior_under_nm"].fillna(False).to_numpy(bool)
    p_over = sdf["prior_over_nm"].fillna(False).to_numpy(bool)
    p_hot = sdf["prior_hot"].fillna(False).to_numpy(bool)
    p_cold = sdf["prior_cold"].fillna(False).to_numpy(bool)
    rest = pd.to_numeric(sdf.get("rest_days", pd.Series(np.nan, index=sdf.index)), errors="coerce").to_numpy(float)
    is_alt = np.isin(b, ["near", "far"])

    def add(vid, mask, side_label, note):
        V.append({"vid": vid, "mask": np.asarray(mask, bool), "side": side_label, "note": note})

    # baselines
    add("V01_main_yes", (b == "main") & (sd == "yes"), "yes", "main-line YES baseline")
    add("V02_main_no", (b == "main") & (sd == "no"), "no", "main-line NO/inverse baseline")
    # near-miss / adjacent rung and exact inverse side
    add("V03_near_yes", (b == "near") & (sd == "yes"), "yes", "adjacent-rung (near-miss line) YES")
    add("V04_near_no", (b == "near") & (sd == "no"), "no", "adjacent-rung inverse NO")
    add("V05_near_lower_yes", (b == "near") & (sg == "lower") & (sd == "yes"), "yes", "near lower rung (easier over) YES")
    add("V06_near_lower_no", (b == "near") & (sg == "lower") & (sd == "no"), "no", "near lower rung inverse NO")
    add("V07_near_higher_yes", (b == "near") & (sg == "higher") & (sd == "yes"), "yes", "near higher rung YES")
    add("V08_near_higher_no", (b == "near") & (sg == "higher") & (sd == "no"), "no", "near higher rung inverse NO (high-prob side)")
    # high-probability alt bands
    add("V09_near_highprob_80_90", (b == "near") & (ask >= 0.80) & (ask <= 0.90), "band", "near rung side ask 80-90c")
    add("V10_near_highprob_90_96", (b == "near") & (ask > 0.90) & (ask <= 0.96), "band", "near rung side ask 90-96c")
    add("V11_far_highprob_80_90", (b == "far") & (ask >= 0.80) & (ask <= 0.90), "band", "far rung side ask 80-90c")
    add("V12_far_highprob_90_96", (b == "far") & (ask > 0.90) & (ask <= 0.96), "band", "far rung side ask 90-96c")
    # WIN85 continuity: NBA props ex-REB; NBA REB 3.5-4.5 85-90c
    add("V13_alt_nba_exreb_85_90_yes",
        is_alt & (sport == "NBA") & (market != "reb") & (sd == "yes") & (ask >= 0.85) & (ask <= 0.90),
        "yes", "alt NBA prop YES 85-90c excl. rebounds (WIN85 ex-REB)")
    add("V14_nba_reb_35_45_85_90_yes",
        (sport == "NBA") & (market == "reb") & (sd == "yes") & (line >= 3.5) & (line <= 4.5)
        & (ask >= 0.85) & (ask <= 0.90),
        "yes", "NBA KXNBAREB line 3.5-4.5 YES 85-90c (WIN85 replication)")
    # consensus book count filters (hist only)
    add("V15_near_lower_yes_books_ge3",
        (b == "near") & (sg == "lower") & (sd == "yes") & (books >= 3),
        "yes", "near lower YES where consensus books>=3")
    add("V16_near_lower_yes_books_le2",
        (b == "near") & (sg == "lower") & (sd == "yes") & (books <= 2),
        "yes", "near lower YES where consensus books<=2")
    # ladder monotonicity violations
    add("V17_higher_violation_no", hviol & (sd == "no"), "no",
        "higher rung with fair_yes >= main fair_yes -> buy NO (broken ladder)")
    add("V18_lower_violation_yes", lviol & (sd == "yes"), "yes",
        "lower rung with fair_yes <= main fair_yes -> buy YES (broken ladder)")
    # prior-game near-miss / momentum context (hist only)
    add("V19_near_lower_yes_prior_under_nm",
        (b == "near") & (sg == "lower") & (sd == "yes") & p_under,
        "yes", "near lower YES after prior game = today main line - 0.5")
    add("V20_near_higher_no_prior_under_nm",
        (b == "near") & (sg == "higher") & (sd == "no") & p_under,
        "no", "near higher NO after prior game = today main line - 0.5 (inverse)")
    add("V21_near_lower_yes_prior_over_nm",
        (b == "near") & (sg == "lower") & (sd == "yes") & p_over,
        "yes", "near lower YES after prior game = today main line + 0.5")
    add("V22_near_higher_no_prior_over_nm",
        (b == "near") & (sg == "higher") & (sd == "no") & p_over,
        "no", "near higher NO after prior game = today main line + 0.5 (inverse)")
    add("V23_near_lower_yes_rest_le1",
        (b == "near") & (sg == "lower") & (sd == "yes") & (rest <= 1),
        "yes", "near lower YES on <=1 rest day (back-to-back/short rest)")
    add("V24_near_higher_no_rest_le1",
        (b == "near") & (sg == "higher") & (sd == "no") & (rest <= 1),
        "no", "near higher NO on <=1 rest day")
    add("V25_near_lower_yes_prior_hot",
        (b == "near") & (sg == "lower") & (sd == "yes") & p_hot,
        "yes", "near lower YES after prior game actual > today main line")
    add("V26_near_higher_no_prior_cold",
        (b == "near") & (sg == "higher") & (sd == "no") & p_cold,
        "no", "near higher NO after prior game actual < today main line")
    return V


def define_game_variants(gdf):
    """NCAAB extreme/near alt spread & total and ALL-sport game alt high-prob."""
    V = []
    ask = gdf["ask"].to_numpy(float)
    sd = gdf["side"].astype(str).to_numpy()
    sport = gdf["sport"].astype(str).to_numpy()
    series = gdf["series"].astype(str).to_numpy()
    rank = pd.to_numeric(gdf["main_line_rank"], errors="coerce").to_numpy(float)
    ticker = gdf["ticker"].astype(str).to_numpy()
    is_game = np.isin(series, ["KXNBASPREAD", "KXNBATOTAL", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL",
                               "KXNFLSPREAD", "KXNFLTOTAL", "KXNHLSPREAD", "KXNHLTOTAL"])

    def ticker_set(mask_yes):
        return set(ticker[mask_yes & (sd == "yes")])

    def inv_no(mask_yes):
        ts = ticker_set(mask_yes)
        return np.array([(s == "no") and (t in ts) for s, t in zip(sd, ticker)], dtype=bool)

    def add(vid, mask, side_label, note):
        V.append({"vid": vid, "mask": np.asarray(mask, bool), "side": side_label, "note": note})

    m_sp_ext_90 = (sport == "NCAAB") & (series == "KXNCAAMBSPREAD") & (rank >= 10) & (sd == "yes") & (ask >= 0.90) & (ask <= 0.96)
    m_sp_mid_90 = (sport == "NCAAB") & (series == "KXNCAAMBSPREAD") & (rank >= 5) & (rank <= 9) & (sd == "yes") & (ask >= 0.90) & (ask <= 0.96)
    m_sp_all_90 = (sport == "NCAAB") & (series == "KXNCAAMBSPREAD") & (sd == "yes") & (ask >= 0.90) & (ask <= 0.96)
    m_sp_near = (sport == "NCAAB") & (series == "KXNCAAMBSPREAD") & (rank == 2) & (sd == "yes")
    m_tot_ext_90 = (sport == "NCAAB") & (series == "KXNCAAMBTOTAL") & (rank >= 10) & (sd == "yes") & (ask >= 0.90) & (ask <= 0.96)
    m_tot_near = (sport == "NCAAB") & (series == "KXNCAAMBTOTAL") & (rank == 2) & (sd == "yes")
    m_all_ext_90 = is_game & (rank >= 10) & (sd == "yes") & (ask >= 0.90) & (ask <= 0.96)
    m_all_near = is_game & (rank == 2) & (sd == "yes")
    add("G01_ncaab_spread_extreme_90_96_yes", m_sp_ext_90, "yes",
        "NCAAB spread extreme rung (rank>=10) YES 90-96c (WIN85 replication)")
    add("G02_ncaab_spread_midalt_90_96_yes", m_sp_mid_90, "yes",
        "NCAAB spread mid-alt rung (rank 5-9) YES 90-96c")
    add("G03_ncaab_spread_all_90_96_yes", m_sp_all_90, "yes",
        "NCAAB spread all rungs YES 90-96c")
    add("G04_ncaab_spread_extreme_inverse_no", inv_no(m_sp_ext_90), "no",
        "exact inverse NO on the G01 extreme spread tickers")
    add("G05_ncaab_spread_near_yes", m_sp_near, "yes",
        "NCAAB spread adjacent-rung (rank=2, near-miss line) YES all asks")
    add("G06_ncaab_spread_near_inverse_no", inv_no(m_sp_near), "no",
        "exact inverse NO on the G05 near spread tickers")
    add("G07_ncaab_total_extreme_90_96_yes", m_tot_ext_90, "yes",
        "NCAAB total extreme rung YES 90-96c")
    add("G08_ncaab_total_extreme_inverse_no", inv_no(m_tot_ext_90), "no",
        "exact inverse NO on the G07 extreme total tickers")
    add("G09_ncaab_total_near_yes", m_tot_near, "yes",
        "NCAAB total adjacent-rung (rank=2, near-miss line) YES all asks")
    add("G10_ncaab_total_near_inverse_no", inv_no(m_tot_near), "no",
        "exact inverse NO on the G09 near total tickers")
    add("G11_allgame_alt_extreme_90_96_yes", m_all_ext_90, "yes",
        "ALL-sport game spread/total extreme rung YES 90-96c")
    add("G12_allgame_alt_extreme_inverse_no", inv_no(m_all_ext_90), "no",
        "exact inverse NO on the G11 tickers")
    add("G13_allgame_alt_near_yes", m_all_near, "yes",
        "ALL-sport game spread/total adjacent-rung (rank=2) YES all asks")
    add("G14_allgame_alt_near_inverse_no", inv_no(m_all_near), "no",
        "exact inverse NO on the G13 tickers")
    return V


def bh_holm(pvals):
    """Return BH q-values and Holm p-values for an array with possible NaNs."""
    p = np.asarray(pvals, float)
    m = len(p)
    q = np.full(m, np.nan)
    holm = np.full(m, np.nan)
    fin = np.isfinite(p)
    idx = np.where(fin)[0]
    mm = len(idx)
    if mm == 0:
        return q, holm
    order = idx[np.argsort(p[idx])]
    ps = p[order]
    q_s = ps * mm / np.arange(1, mm + 1)
    for i in range(mm - 2, -1, -1):
        q_s[i] = min(q_s[i], q_s[i + 1])
    q[order] = np.clip(q_s, 0, 1)
    h_s = np.empty(mm)
    run = 0.0
    for i in range(mm):
        val = min(1.0, (mm - i) * ps[i])
        run = max(run, val)
        h_s[i] = run
    holm[order] = h_s
    return q, holm


def main():
    global B_BOOT, MIN_N, OUT_DIR, CANON_DIR
    smoke = os.environ.get("FBQ_SMOKE", "0") == "1"
    log(f"IN_DIR={IN_DIR} OUT_DIR={OUT_DIR} smoke={smoke}")
    hist = pd.read_parquet(find_input("hist_alt_panel.parquet"))
    f3 = pd.read_parquet(find_input("f3_alt_panel.parquet"))
    f3g = pd.read_parquet(find_input("f3_full_panel.parquet"))
    if smoke:
        hist = hist.sample(min(3000, len(hist)), random_state=1).reset_index(drop=True)
        f3 = f3.sample(min(2000, len(f3)), random_state=2).reset_index(drop=True)
        f3g = f3g.sample(min(4000, len(f3g)), random_state=3).reset_index(drop=True)
        B_BOOT = 40
        MIN_N = 5
        OUT_DIR = Path(os.environ.get("FBQ_SMOKE_OUT", "/tmp/fbq_smoke_out"))
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        CANON_DIR = OUT_DIR / "canonical"
        CANON_DIR.mkdir(parents=True, exist_ok=True)
    cov = json.loads((IN_DIR / "coverage_audit.json").read_text()) if (IN_DIR / "coverage_audit.json").exists() else {}
    log(f"loaded hist={len(hist):,} f3_prop={len(f3):,} f3_full={len(f3g):,}")

    # unify rung frames
    hist["gid"] = hist["gid"].astype(str)
    f3["gid"] = f3["game_id"].astype(str)
    hcols = ["sport", "market", "gid", "pid", "player", "date", "season", "line", "main_line",
             "offset", "rung_bucket", "sign", "ask_yes", "ask_no", "fair_yes", "y_yes",
             "actual", "books"]
    h = hist[hcols].copy()
    h["src"] = "hist"
    h["pid"] = h["pid"].astype(str)
    fcols = ["sport", "market", "gid", "grp_key", "ticker", "player", "date", "season", "line", "main_line",
             "offset", "rung_bucket", "sign", "ask_yes", "ask_no", "fair_yes", "y_yes"]
    f = f3[fcols].copy()
    f["src"] = "f3"
    f["pid"] = f["grp_key"].astype(str)
    f = f.drop(columns=["grp_key"])
    f["actual"] = np.nan
    f["books"] = np.nan
    rungs = pd.concat([h, f], ignore_index=True)
    for c in ["line", "main_line", "offset", "ask_yes", "ask_no", "fair_yes", "y_yes", "actual", "books"]:
        rungs[c] = pd.to_numeric(rungs[c], errors="coerce")
    rungs["date"] = rungs["date"].astype(str)
    rungs["season"] = rungs["season"].astype(str)

    # fold flags
    rungs["fold_F1"] = (rungs["src"] == "hist") & (rungs["season"] == "2024-25")
    rungs["fold_F2"] = (rungs["src"] == "hist") & (rungs["season"] == "2025-26")
    rungs["fold_F3"] = (rungs["src"] == "hist") & (rungs["season"] == "2026-27")
    rungs["fold_OOS_hist"] = rungs["fold_F1"] | rungs["fold_F2"] | rungs["fold_F3"]
    rungs["fold_F3_DEC"] = rungs["src"] == "f3"
    rungs["rung_idx"] = np.arange(len(rungs))

    # leakage checks (before adding features)
    leak = {}
    tr1_g = set(hist.loc[hist["season"].astype(str) == "2023-24", "gid"].astype(str))
    te1_g = set(hist.loc[hist["season"].astype(str) == "2024-25", "gid"].astype(str))
    tr2_g = set(hist.loc[hist["season"].astype(str).isin(["2023-24", "2024-25"]), "gid"].astype(str))
    te2_g = set(hist.loc[hist["season"].astype(str) == "2025-26", "gid"].astype(str))
    tr3_g = set(hist.loc[hist["season"].astype(str).isin(["2023-24", "2024-25", "2025-26"]), "gid"].astype(str))
    te3_g = set(hist.loc[hist["season"].astype(str) == "2026-27", "gid"].astype(str))
    leak["f1_gid_overlap"] = len(tr1_g & te1_g)
    leak["f2_gid_overlap"] = len(tr2_g & te2_g)
    leak["f3_gid_overlap"] = len(tr3_g & te3_g)
    leak["f1_train_date_max"] = str(hist.loc[hist["season"].astype(str) == "2023-24", "date"].max())
    leak["f1_test_date_min"] = str(hist.loc[hist["season"].astype(str) == "2024-25", "date"].min())
    leak["f2_train_date_max"] = str(hist.loc[hist["season"].astype(str).isin(["2023-24", "2024-25"]), "date"].max())
    leak["f2_test_date_min"] = str(hist.loc[hist["season"].astype(str) == "2025-26", "date"].min())
    leak["f3_train_date_max"] = str(hist.loc[hist["season"].astype(str).isin(["2023-24", "2024-25", "2025-26"]), "date"].max())
    leak["f3_test_date_min"] = str(hist.loc[hist["season"].astype(str) == "2026-27", "date"].min())
    leak["f3_train_date_max"] = str(hist["date"].max())
    leak["f3_test_date_min"] = str(f3["date"].min())
    leak["f3dec_gid_overlap"] = len(set(hist["gid"].astype(str)) & set(f3["gid"].astype(str)))
    leak["max_date_hist"] = str(hist["date"].max())
    leak["max_date_f3_prop"] = str(f3["date"].max())
    leak["max_date_f3_full"] = str(f3g["date"].max()) if "date" in f3g.columns else None
    leak["max_date_used"] = max([x for x in [leak["max_date_hist"], leak["max_date_f3_prop"], leak["max_date_f3_full"]] if x])
    leak["max_date_ok_le_2026_12_26"] = bool(leak["max_date_used"] <= MAX_DATE)
    leak["hist_y_consistency"] = float((hist["y_yes"].astype(float) == (hist["actual"] > hist["line"]).astype(float)).mean())
    leak["fair_eq_ask_rate_hist"] = float((hist["fair_yes"] - hist["ask_yes"]).abs().lt(1e-6).mean())
    leak["fair_eq_ask_rate_f3_prop"] = float((f3["fair_yes"] - f3["ask_yes"]).abs().lt(1e-6).mean())
    leak["fair_eq_ask_rate_f3_full"] = float((f3g["fair_yes"] - f3g["ask_yes"]).abs().lt(1e-6).mean()) if len(f3g) else None
    leak["translated_main_fair_used"] = False
    leak["fs_parlay_legs_used"] = False
    leak["sqlite_opened"] = False
    leak["maker_roi_claim"] = False
    leak["all_hist_fair_ask_diff_mean"] = safe(float((hist["fair_yes"] - hist["ask_yes"]).mean()))
    leak["all_f3_prop_fair_ask_diff_mean"] = safe(float((f3["fair_yes"] - f3["ask_yes"]).mean()))

    # add ladder violation flags
    rungs = add_violation_flags(rungs)

    # prior-game context for hist main rows, merge into rungs
    pf = build_prior_features(hist)
    rungs = rungs.merge(pf, on=["gid", "pid", "market"], how="left")
    # coverage / strict-prior check
    hist_r = rungs[rungs["src"] == "hist"]
    prior_cov = float(hist_r["prior_exists"].fillna(False).mean())
    leak["prior_feature_coverage_hist_share"] = safe(prior_cov)
    rest_viol = int(((hist_r["rest_days"].notna()) & (hist_r["rest_days"] <= 0)).sum())
    leak["prior_rest_days_nonpositive_violations"] = rest_viol
    log(f"prior feature coverage={prior_cov:.4f} violations={rest_viol}")

    # build game side frame from f3_full
    f3g = f3g.copy()
    f3g["date"] = f3g["date"].astype(str)
    f3g["gid"] = f3g["game_key"].astype(str)
    g_yes = f3g.copy()
    g_yes["side"] = "yes"; g_yes["ask"] = g_yes["ask_yes"]; g_yes["fair"] = g_yes["fair_yes"]; g_yes["y"] = g_yes["y_yes"]
    g_no = f3g.copy()
    g_no["side"] = "no"; g_no["ask"] = g_no["ask_no"]; g_no["fair"] = 1.0 - g_no["fair_yes"]; g_no["y"] = 1.0 - g_no["y_yes"]
    game = pd.concat([g_yes, g_no], ignore_index=True)
    for c in ["ask", "fair", "y", "main_line_rank"]:
        game[c] = pd.to_numeric(game[c], errors="coerce")
    game = game[game["ask"].between(0.02, 0.98) & game["y"].isin([0.0, 1.0])].copy()
    game["pid"] = ""
    game["market"] = game["series"]
    game["rung_bucket"] = np.where(game["main_line_rank"] == 1, "main",
                          np.where(game["main_line_rank"] == 2, "near", "far"))
    game["sign"] = "game"
    game["src"] = "f3_game"
    game["fold_F3_DEC"] = True
    game["fold_F3_EARLY"] = game["date"] <= "2026-12-15"
    game["fold_F3_LATE"] = game["date"] >= "2026-12-16"
    game["fold_F1"] = False; game["fold_F2"] = False; game["fold_F3"] = False; game["fold_OOS_hist"] = False
    game["higher_violation"] = False; game["lower_violation"] = False
    game["prior_exists"] = False
    game["prior_under_nm"] = False; game["prior_over_nm"] = False; game["prior_hot"] = False; game["prior_cold"] = False
    game["rest_days"] = np.nan
    game["books"] = np.nan
    fee_g = fee_flat_dollar(game["ask"].to_numpy())
    game["fee"] = fee_g
    game["cap_post"] = 1.0 + game["fee"]
    game["profit_pre"] = game["y"].to_numpy() * (1.0 / game["ask"].to_numpy() - 1.0) - (1.0 - game["y"].to_numpy())
    game["profit_post"] = game["profit_pre"] - game["fee"]
    game["roi_row"] = game["profit_post"] / game["cap_post"]
    game["ticker"] = game["ticker"].astype(str)
    log(f"game side rows={len(game):,} series={game['series'].nunique()} dates={game['date'].nunique()}")

    # side frame for props
    sides = make_sides(rungs)
    for c in ["fold_F1", "fold_F2", "fold_F3", "fold_OOS_hist", "fold_F3_DEC"]:
        sides[c] = sides[c].astype(bool)
    log(f"prop side rows={len(sides):,} (hist={int((sides['src']=='hist').sum()):,} f3={int((sides['src']=='f3').sum()):,})")

    # ---------------- model fit per fold (rungs) ----------------
    X_all, feat_names = build_features(rungs)
    y_all = rungs["y_yes"].to_numpy(float)
    src_all = rungs["src"].astype(str).to_numpy()
    season_all = rungs["season"].astype(str).to_numpy()
    fold_mask_r = {
        "F1": (src_all == "hist") & (season_all == "2024-25"),
        "F2": (src_all == "hist") & (season_all == "2025-26"),
        "F3": (src_all == "hist") & (season_all == "2026-27"),
        "F3_DEC": (src_all == "f3"),
    }
    train_mask_r = {
        "F1": (src_all == "hist") & (season_all == "2023-24"),
        "F2": (src_all == "hist") & np.isin(season_all, ["2023-24", "2024-25"]),
        "F3": (src_all == "hist") & np.isin(season_all, ["2023-24", "2024-25", "2025-26"]),
        "F3_DEC": (src_all == "hist"),
    }
    p_model_yes = np.full(len(rungs), np.nan)
    model_records = []
    for fold in ["F1", "F2", "F3", "F3_DEC"]:
        tr = train_mask_r[fold]
        te = fold_mask_r[fold]
        if te.sum() == 0 or tr.sum() == 0:
            continue
        Xtr, ytr = X_all[tr], y_all[tr]
        mu = Xtr.mean(0)
        sd = Xtr.std(0)
        sd[sd < 1e-9] = 1.0
        mu[-1] = 0.0; sd[-1] = 1.0
        Xtr_s = (Xtr - mu) / sd
        beta = fit_logit(Xtr_s, ytr, lam=2.0, iters=30)
        Xte_s = (X_all[te] - mu) / sd
        p_te = sigmoid(Xte_s @ beta)
        p_model_yes[te] = p_te
        y_te = y_all[te]
        fair_te = rungs.loc[te, "fair_yes"].to_numpy(float)
        ask_te = rungs.loc[te, "ask_yes"].to_numpy(float)
        b_fair = brier(fair_te, y_te)
        b_model = brier(p_te, y_te)
        b_ask = brier(ask_te, y_te)
        cal_i, cal_s = fit_calibration(p_te, y_te)
        rec = {
            "fold": fold,
            "n_train": int(tr.sum()),
            "n_test": int(te.sum()),
            "n_test_games": int(rungs.loc[te, "gid"].nunique()),
            "n_test_dates": int(rungs.loc[te, "date"].nunique()),
            "brier_model": safe(b_model),
            "brier_fair": safe(b_fair),
            "brier_ask": safe(b_ask),
            "brier_skill_vs_fair": safe(1.0 - b_model / b_fair) if b_fair > 0 else None,
            "brier_skill_vs_ask": safe(1.0 - b_model / b_ask) if b_ask > 0 else None,
            "logloss_model": safe(logloss(p_te, y_te)),
            "logloss_fair": safe(logloss(fair_te, y_te)),
            "logloss_ask": safe(logloss(ask_te, y_te)),
            "ece_10bin_model": safe(ece_10bin(p_te, y_te)),
            "ece_10bin_fair": safe(ece_10bin(fair_te, y_te)),
            "cal_intercept_model": safe(cal_i),
            "cal_slope_model": safe(cal_s),
            "hit_rate_yes": safe(y_te.mean()),
            "fair_yes_mean": safe(fair_te.mean()),
            "model_yes_mean": safe(p_te.mean()),
            "beta_logit_fair": safe(beta[0]),
            "beta_norm": safe(float(np.linalg.norm(beta))),
        }
        model_records.append(rec)
        log(f"model {fold}: n_test={rec['n_test']} brier_model={rec['brier_model']} "
            f"brier_fair={rec['brier_fair']} skill={rec['brier_skill_vs_fair']}")
    rungs["p_model_yes"] = p_model_yes
    sides = sides.merge(rungs[["rung_idx", "p_model_yes"]], on="rung_idx", how="left")
    sides["p_model"] = np.where(sides["side"] == "yes", sides["p_model_yes"], 1.0 - sides["p_model_yes"])
    sides["model_edge"] = sides["p_model"] - sides["fair"]

    # ---------------- evaluate generic variants ----------------
    ledger = []
    by_vf = {}
    variants = define_generic_variants(sides)
    generic_folds = ["F1", "F2", "F3", "OOS_hist", "F3_DEC"]
    for v in variants:
        vid = v["vid"]
        base_mask = v["mask"]
        for fold in generic_folds:
            fm = sides["fold_" + fold].to_numpy(bool)
            m = base_mask & fm
            g = sides.loc[m]
            if len(g) == 0:
                continue
            rec = eval_cell(g, "strategy_roi", vid, fold, v["side"], v["note"], in_bh=True)
            if rec is not None:
                ledger.append(rec)
                by_vf[(vid, fold)] = rec
        log(f"variant {vid}: n_all={int(base_mask.sum()):,}")

    # ---------------- evaluate model-edge variants ----------------
    mvars = [
        ("M1_alt_model_edge02", np.isin(sides["rung_bucket"].astype(str), ["near", "far"]) & (sides["model_edge"] >= 0.02),
         "model_selected", "alt rung side with model edge >= 2pp"),
        ("M2_alt_model_edge05", np.isin(sides["rung_bucket"].astype(str), ["near", "far"]) & (sides["model_edge"] >= 0.05),
         "model_selected", "alt rung side with model edge >= 5pp"),
        ("M3_near_model_edge02", (sides["rung_bucket"].astype(str) == "near") & (sides["model_edge"] >= 0.02),
         "model_selected", "near rung side with model edge >= 2pp"),
        ("M4_near_lower_model_edge02", (sides["rung_bucket"].astype(str) == "near")
         & (sides["sign"].astype(str) == "lower") & (sides["model_edge"] >= 0.02),
         "model_selected", "near lower rung side with model edge >= 2pp"),
    ]
    for vid, msk, side_label, note in mvars:
        msk = msk.fillna(False).to_numpy(bool) & sides["p_model"].notna().to_numpy()
        for fold in ["F1", "F2", "F3", "F3_DEC"]:
            fm = sides["fold_" + fold].to_numpy(bool)
            g = sides.loc[msk & fm]
            if len(g) == 0:
                continue
            rec = eval_cell(g, "model_strategy", vid, fold, side_label, note, in_bh=True)
            if rec is not None:
                ledger.append(rec)
                by_vf[(vid, fold)] = rec
        log(f"model variant {vid}: n_all={int(msk.sum()):,}")

    # ---------------- evaluate F3 game-line variants ----------------
    gvars = define_game_variants(game)
    game_folds = ["F3_DEC", "F3_EARLY", "F3_LATE"]
    for v in gvars:
        vid = v["vid"]
        base_mask = v["mask"]
        for fold in game_folds:
            fm = game["fold_" + fold].to_numpy(bool)
            g = game.loc[base_mask & fm]
            if len(g) == 0:
                continue
            rec = eval_cell(g, "strategy_roi", vid, fold, v["side"], v["note"], in_bh=True)
            if rec is not None:
                ledger.append(rec)
                by_vf[(vid, fold)] = rec
        log(f"game variant {vid}: n_all={int(base_mask.sum()):,}")

    # ---------------- calibration summary ----------------
    cal_rows = []
    bands = [(-0.01, 0.20, "<20c"), (0.20, 0.35, "20-35c"), (0.35, 0.50, "35-50c"),
             (0.50, 0.65, "50-65c"), (0.65, 0.80, "65-80c"), (0.80, 0.90, "80-90c"),
             (0.90, 0.96, "90-96c"), (0.96, 1.01, "96c+")]
    sd_props = sides
    for fold in generic_folds:
        sf = sd_props[sd_props["fold_" + fold]]
        if len(sf) == 0:
            continue
        for bucket in ["main", "near", "far"]:
            sb = sf[sf["rung_bucket"].astype(str) == bucket]
            for s in ["yes", "no"]:
                ss = sb[sb["side"].astype(str) == s]
                if len(ss) == 0:
                    continue
                group_b = [("all", ss)] + [(nm, ss[ss["ask"].between(lo, hi, inclusive="left")]) for lo, hi, nm in bands]
                for nm, gg in group_b:
                    if len(gg) == 0:
                        continue
                    yv = gg["y"].to_numpy(float)
                    av = gg["ask"].to_numpy(float)
                    fv = gg["fair"].to_numpy(float)
                    cal_rows.append({
                        "fold": fold, "bucket": bucket, "side": s, "band": nm,
                        "n": int(len(gg)), "n_games": int(gg["gid"].nunique()),
                        "n_dates": int(gg["date"].nunique()),
                        "mean_ask": safe(av.mean()), "mean_fair": safe(fv.mean()),
                        "hit_rate": safe(yv.mean()),
                        "hit_minus_fair_pp": safe(100.0 * float((yv - fv).mean())),
                        "brier_fair": safe(brier(fv, yv)), "brier_ask": safe(brier(av, yv)),
                        "roi_post_fee": safe(float(gg["profit_post"].sum() / gg["cap_post"].sum())),
                    })
    cal_df = pd.DataFrame(cal_rows)

    # overall calibration per fold (prop + game)
    cal_overall = []
    for fold in generic_folds:
        sf = sides[sides["fold_" + fold]]
        if len(sf) == 0:
            continue
        yv = sf["y"].to_numpy(float)
        fv = sf["fair"].to_numpy(float)
        av = sf["ask"].to_numpy(float)
        ci_f, cs_f = fit_calibration(fv, yv)
        ci_a, cs_a = fit_calibration(av, yv)
        cal_overall.append({
            "panel": "props", "fold": fold, "n": int(len(sf)),
            "mean_ask": safe(av.mean()), "mean_fair": safe(fv.mean()), "hit_rate": safe(yv.mean()),
            "brier_fair": safe(brier(fv, yv)), "brier_ask": safe(brier(av, yv)),
            "ece_fair": safe(ece_10bin(fv, yv)), "ece_ask": safe(ece_10bin(av, yv)),
            "cal_slope_fair": safe(cs_f), "cal_intercept_fair": safe(ci_f),
            "cal_slope_ask": safe(cs_a), "cal_intercept_ask": safe(ci_a),
            "roi_post_fee": safe(float(sf["profit_post"].sum() / sf["cap_post"].sum())),
        })
    for fold in game_folds:
        sg = game[game["fold_" + fold]]
        if len(sg) == 0:
            continue
        yv = sg["y"].to_numpy(float)
        fv = sg["fair"].to_numpy(float)
        av = sg["ask"].to_numpy(float)
        ci_f, cs_f = fit_calibration(fv, yv)
        ci_a, cs_a = fit_calibration(av, yv)
        cal_overall.append({
            "panel": "f3_game_lines", "fold": fold, "n": int(len(sg)),
            "mean_ask": safe(av.mean()), "mean_fair": safe(fv.mean()), "hit_rate": safe(yv.mean()),
            "brier_fair": safe(brier(fv, yv)), "brier_ask": safe(brier(av, yv)),
            "ece_fair": safe(ece_10bin(fv, yv)), "ece_ask": safe(ece_10bin(av, yv)),
            "cal_slope_fair": safe(cs_f), "cal_intercept_fair": safe(ci_f),
            "cal_slope_ask": safe(cs_a), "cal_intercept_ask": safe(ci_a),
            "roi_post_fee": safe(float(sg["profit_post"].sum() / sg["cap_post"].sum())),
        })

    # ---------------- near-miss outcome diagnostics (hist) ----------------
    nm_rows = []
    hist_r_full = hist.copy()
    hist_r_full["abs_gap"] = (hist_r_full["actual"] - hist_r_full["line"]).abs()
    hist_r_full["nm_half"] = (hist_r_full["abs_gap"] - 0.5).abs() < 1e-6
    hist_r_full["over_loss_nm"] = (hist_r_full["actual"] < hist_r_full["line"] - 1e-9) & hist_r_full["nm_half"]
    hist_r_full["under_loss_nm"] = (hist_r_full["actual"] > hist_r_full["line"] + 1e-9) & hist_r_full["nm_half"]
    season_fold = {"2024-25": "F1", "2025-26": "F2", "2026-27": "F3", "2023-24": "train"}
    hist_r_full["fold"] = hist_r_full["season"].astype(str).map(season_fold)
    for fold in ["F1", "F2", "F3", "train"]:
        sub = hist_r_full[hist_r_full["fold"] == fold]
        if len(sub) == 0:
            continue
        for bucket in ["main", "near", "far"]:
            sb = sub[sub["rung_bucket"] == bucket]
            if len(sb) == 0:
                continue
            # conditional inverse post-fee ROI (diagnostic; post-game selected)
            inv_ask = np.where(sb["over_loss_nm"], sb["ask_no"], np.where(sb["under_loss_nm"], sb["ask_yes"], np.nan))
            inv_mask = np.isfinite(inv_ask) & (inv_ask > 0) & (inv_ask < 1)
            fee = fee_flat_dollar(inv_ask[inv_mask]) if inv_mask.any() else np.array([])
            post = (1.0 - inv_ask[inv_mask] - fee) if inv_mask.any() else np.array([])
            cap = (1.0 + fee) if inv_mask.any() else np.array([])
            inv_roi = float(post.sum() / cap.sum()) if cap.sum() > 0 else None
            nm_rows.append({
                "fold": fold, "bucket": bucket, "n_rungs": int(len(sb)),
                "near_miss_any_share": safe(sb["nm_half"].mean()),
                "over_loss_nm_share": safe(sb["over_loss_nm"].mean()),
                "under_loss_nm_share": safe(sb["under_loss_nm"].mean()),
                "mean_abs_gap": safe(sb["abs_gap"].mean()),
                "inverse_cond_n": int(inv_mask.sum()),
                "inverse_cond_post_fee_roi": safe(inv_roi),
                "caveat": "post-game selected diagnostic only; excluded from EDGE/multiplicity",
            })
    # by sport/market near-miss share (hist alt rungs pooled)
    alt_h = hist_r_full[hist_r_full["rung_bucket"].isin(["near", "far"])]
    nm_by_sm = {}
    for (sp, mk), g in alt_h.groupby(["sport", "market"]):
        nm_by_sm[f"{sp}|{mk}"] = {
            "n_rungs": int(len(g)),
            "near_miss_any_share": safe(g["nm_half"].mean()),
            "mean_abs_gap": safe(g["abs_gap"].mean()),
        }
    nm_df = pd.DataFrame(nm_rows)

    # ---------------- exact inverse-side diagnostics ----------------
    def ask_sum_diag(df, label):
        a = pd.to_numeric(df["ask_yes"], errors="coerce") + pd.to_numeric(df["ask_no"], errors="coerce")
        a = a[np.isfinite(a)]
        return {
            "panel": label, "n_rungs": int(len(a)),
            "ask_yes_plus_no_mean": safe(a.mean()),
            "ask_yes_plus_no_min": safe(a.min()),
            "ask_yes_plus_no_max": safe(a.max()),
            "share_negative_vig_lt1": safe(float((a < 1.0 - 1e-9).mean())),
            "n_negative_vig": int((a < 1.0 - 1e-9).sum()),
        }
    inv_diag = [ask_sum_diag(hist, "hist"), ask_sum_diag(f3, "f3_prop"), ask_sum_diag(f3g, "f3_full")]

    # monotonicity violation rates (hist and f3)
    viol_summary = {}
    for src in ["hist", "f3"]:
        rr = rungs[rungs["src"] == src]
        alt = rr[rr["rung_bucket"].isin(["near", "far"])]
        viol_summary[src] = {
            "n_alt_rungs": int(len(alt)),
            "higher_violation_rate": safe(float(alt["higher_violation"].mean())) if len(alt) else None,
            "lower_violation_rate": safe(float(alt["lower_violation"].mean())) if len(alt) else None,
        }

    # add calibration aggregate rows to the ledger as non-formal diagnostics
    for row in cal_rows:
        if row.get("band") != "all":
            continue
        ledger.append({
            "test_type": "calibration_band",
            "variant_id": f"CAL_{row['bucket']}_{row['side']}",
            "fold": row["fold"],
            "side": row["side"],
            "n": row["n"],
            "n_games": row["n_games"],
            "n_dates": row["n_dates"],
            "ask_mean": row["mean_ask"],
            "fair_mean": row["mean_fair"],
            "hit_rate": row["hit_rate"],
            "hit_minus_fair_pp": row["hit_minus_fair_pp"],
            "roi_pre_fee": None,
            "roi_post_fee": row["roi_post_fee"],
            "roi_boot95_game": [None, None],
            "roi_boot95_date": [None, None],
            "p_le0_game_boot": None,
            "p_le0_date_boot": None,
            "cluster_t_game": None,
            "cluster_t_date": None,
            "p_value_date_two": None,
            "p_value_date_one": None,
            "insufficient_n": bool(row["n"] < MIN_N),
            "in_bh": False,
            "note": f"calibration diagnostic bucket={row['bucket']} side={row['side']}",
        })

    # ---------------- multiple testing ----------------
    formal = [r for r in ledger if r.get("in_bh")]
    p2 = np.array([r["p_value_date_two"] if r.get("p_value_date_two") is not None else np.nan for r in formal], float)
    p1 = np.array([r["p_value_date_one"] if r.get("p_value_date_one") is not None else np.nan for r in formal], float)
    q2, h2 = bh_holm(p2)
    q1, h1 = bh_holm(p1)
    for i, r in enumerate(formal):
        r["bh_q_two_sided"] = safe(q2[i]) if np.isfinite(q2[i]) else None
        r["holm_p_two_sided"] = safe(h2[i]) if np.isfinite(h2[i]) else None
        r["bh_q_one_sided"] = safe(q1[i]) if np.isfinite(q1[i]) else None
        r["holm_p_one_sided"] = safe(h1[i]) if np.isfinite(h1[i]) else None
    # mark diagnostics
    for r in ledger:
        if not r.get("in_bh"):
            r.setdefault("bh_q_two_sided", None)
            r.setdefault("holm_p_two_sided", None)
            r.setdefault("bh_q_one_sided", None)
            r.setdefault("holm_p_one_sided", None)
    led_df = pd.DataFrame(ledger)
    # column order
    front = ["test_type", "variant_id", "fold", "side", "n", "n_games", "n_dates",
             "ask_mean", "fair_mean", "hit_rate", "hit_minus_fair_pp", "roi_pre_fee",
             "roi_post_fee", "roi_boot95_game", "roi_boot95_date", "p_le0_game_boot",
             "p_le0_date_boot", "cluster_t_game", "cluster_t_date", "p_value_date_two",
             "p_value_date_one", "bh_q_two_sided", "holm_p_two_sided", "bh_q_one_sided",
             "holm_p_one_sided", "insufficient_n", "in_bh", "note"]
    for c in front:
        if c not in led_df.columns:
            led_df[c] = None
    led_df = led_df[front + [c for c in led_df.columns if c not in front]]
    led_df.to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)
    cal_df.to_csv(OUT_DIR / "calibration_summary.csv", index=False)
    nm_df.to_csv(OUT_DIR / "near_miss_diagnostics.csv", index=False)
    (OUT_DIR / "leakage_checks.json").write_text(json.dumps(leak, indent=2, default=str))

    # top formal cells
    def row_compact(r):
        keys = ["variant_id", "fold", "side", "n", "n_games", "n_dates", "ask_mean",
                "hit_rate", "hit_minus_fair_pp", "roi_pre_fee", "roi_post_fee",
                "roi_boot95_game", "roi_boot95_date", "cluster_t_game", "cluster_t_date",
                "p_value_date_two", "p_value_date_one", "bh_q_two_sided", "holm_p_two_sided",
                "bh_q_one_sided", "holm_p_one_sided", "insufficient_n", "note"]
        return {k: r.get(k) for k in keys}
    formal_sorted_roi = sorted(formal, key=lambda r: (r.get("roi_post_fee") if r.get("roi_post_fee") is not None else -9e9), reverse=True)
    formal_pos = [r for r in formal if (r.get("roi_post_fee") or -1) > 0]
    q2_vals = [r["bh_q_two_sided"] for r in formal if r.get("bh_q_two_sided") is not None]
    h2_vals = [r["holm_p_two_sided"] for r in formal if r.get("holm_p_two_sided") is not None]
    q1_vals = [r["bh_q_one_sided"] for r in formal if r.get("bh_q_one_sided") is not None]
    cert = []
    for r in formal:
        if (r.get("roi_post_fee") or -1) <= 0:
            continue
        if (r.get("n") or 0) < 50 or (r.get("n_dates") or 0) < 15:
            continue
        ci_g = r.get("roi_boot95_game") or [None, None]
        ci_d = r.get("roi_boot95_date") or [None, None]
        if ci_g[0] is None or ci_d[0] is None:
            continue
        if ci_g[0] > 0 and ci_d[0] > 0 and (r.get("bh_q_two_sided") or 1) <= 0.05 and (r.get("holm_p_two_sided") or 1) <= 0.05:
            cert.append(row_compact(r))

    mt_summary = {
        "n_ledger_rows_total": int(len(led_df)),
        "n_formal_cells": int(len(formal)),
        "n_diagnostic_rows": int((~led_df["in_bh"].astype(bool)).sum()),
        "n_negative_or_zero_roi_formal": int(sum(1 for r in formal if (r.get("roi_post_fee") or -1) <= 0)),
        "n_positive_roi_formal": int(len(formal_pos)),
        "n_bh_le_0.05_two_sided": int(sum(1 for r in formal if (r.get("bh_q_two_sided") is not None and r["bh_q_two_sided"] <= 0.05))),
        "n_holm_le_0.05_two_sided": int(sum(1 for r in formal if (r.get("holm_p_two_sided") is not None and r["holm_p_two_sided"] <= 0.05))),
        "n_bh_le_0.05_one_sided": int(sum(1 for r in formal if (r.get("bh_q_one_sided") is not None and r["bh_q_one_sided"] <= 0.05))),
        "min_bh_q_two_sided": min(q2_vals) if q2_vals else None,
        "min_holm_p_two_sided": min(h2_vals) if h2_vals else None,
        "min_bh_q_one_sided": min(q1_vals) if q1_vals else None,
        "n_certified_edge_cells": int(len(cert)),
        "certified_edge_cells": cert,
    }

    # ---------------- canonical OOS slices (for frozen_evaluator) ----------------
    def save_canon(name, g):
        if len(g) == 0:
            return None
        d = pd.DataFrame({
            "date": g["date"].astype(str).to_numpy(),
            "outcome": g["y"].to_numpy(float),
            "p_market": g["ask"].to_numpy(float),
            "p_model": g["fair"].to_numpy(float),
            "game_id": g["gid"].astype(str).to_numpy(),
            "split": "test",
        })
        p = CANON_DIR / f"{name}.parquet"
        d.to_parquet(p, index=False)
        return {"name": name, "n": int(len(d)), "path": str(p)}

    canon = []
    masks = {v["vid"]: v["mask"] for v in variants}
    for name, vid, fold, frame, fmask in [
        ("canon_near_lower_yes_hist_oos", "V05_near_lower_yes", "OOS_hist", sides, masks.get("V05_near_lower_yes")),
        ("canon_near_lower_no_hist_oos", "V06_near_lower_no", "OOS_hist", sides, masks.get("V06_near_lower_no")),
        ("canon_near_yes_hist_oos", "V03_near_yes", "OOS_hist", sides, masks.get("V03_near_yes")),
        ("canon_near_no_hist_oos", "V04_near_no", "OOS_hist", sides, masks.get("V04_near_no")),
        ("canon_near_lower_yes_f3dec", "V05_near_lower_yes", "F3_DEC", sides, masks.get("V05_near_lower_yes")),
        ("canon_near_lower_no_f3dec", "V06_near_lower_no", "F3_DEC", sides, masks.get("V06_near_lower_no")),
    ]:
        if fmask is None:
            continue
        m = fmask & frame["fold_" + fold].to_numpy(bool)
        c = save_canon(name, frame.loc[m])
        if c:
            c["variant_id"] = vid; c["fold"] = fold
            canon.append(c)
    gmasks = {v["vid"]: v["mask"] for v in gvars}
    for name, vid, fold in [
        ("canon_ncaab_spread_extreme_yes_f3", "G01_ncaab_spread_extreme_90_96_yes", "F3_DEC"),
        ("canon_ncaab_spread_extreme_no_f3", "G04_ncaab_spread_extreme_inverse_no", "F3_DEC"),
    ]:
        gm = gmasks.get(vid)
        if gm is None:
            continue
        c = save_canon(name, game.loc[gm & game["fold_" + fold].to_numpy(bool)])
        if c:
            c["variant_id"] = vid; c["fold"] = fold
            canon.append(c)

    # ---------------- sample / results JSON ----------------
    sample = {
        "hist_rungs": int(len(hist)),
        "hist_side_rows": int((sides["src"] == "hist").sum()),
        "hist_by_season": {str(k): int(v) for k, v in hist["season"].astype(str).value_counts().sort_index().items()},
        "hist_by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in hist.groupby(["sport", "market"]).size().items()},
        "hist_buckets": {str(k): int(v) for k, v in hist["rung_bucket"].value_counts().items()},
        "f3_prop_rungs": int(len(f3)),
        "f3_prop_by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in f3.groupby(["sport", "market"]).size().items()},
        "f3_prop_buckets": {str(k): int(v) for k, v in f3["rung_bucket"].value_counts().items()},
        "f3_full_rows_side_yes": int(len(f3g)),
        "f3_game_side_rows": int(len(game)),
        "f3_game_by_sport_series": {f"{k[0]}|{k[1]}": int(v) for k, v in f3g.groupby(["sport", "series"]).size().items()},
        "fold_sizes_props": {f: int(sides["fold_" + f].sum()) for f in generic_folds},
        "fold_sizes_game": {f: int(game["fold_" + f].sum()) for f in game_folds},
    }
    verdict = "NO EDGE" if len(cert) == 0 else "EDGE-CANDIDATE"
    results = {
        "study_id": "FBQ-FS-20261229-2011-0159",
        "family": "prop_markets_alt_lines",
        "focus_sport": "ALL",
        "objective": ("New walk-forward prop alt-line variants (adjacent-rung near-miss lines, exact inverse "
                      "sides, high-probability alt floors, ladder monotonicity violations, prior-game near-miss "
                      "context, book-count splits, model-edge selection, NCAAB/all-sport extreme alt game lines) "
                      "on real-vig historical ladders + Dec-2026 real Kalshi quotes."),
        "generated_pt": time.strftime("%Y-%m-%d %H:%M:%S PT"),
        "data_cutoff_et": MAX_DATE,
        "verdict": verdict,
        "verdict_reason": (
            "No formal cell satisfies the EDGE gate (positive post-fee ROI, n>=50, >=15 ET dates, both "
            "game/date cluster bootstrap CI lower>0, BH q<=0.05 and Holm<=0.05); near-miss inverse conditional "
            "returns are post-game selected diagnostics only." if len(cert) == 0 else "See certified_edge_cells"),
        "n_new_variants_tested": int(len(variants) + len(mvars) + len(gvars)),
        "model_records": model_records,
        "calibration_overall": cal_overall,
        "multiple_testing": mt_summary,
        "top_formal_by_roi": [row_compact(r) for r in formal_sorted_roi[:20]],
        "positive_roi_formal": [row_compact(r) for r in formal_pos[:30]],
        "leakage_checks": leak,
        "fold_checks": {
            "generic_folds": generic_folds,
            "generic_fold_definition": ("F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; "
                                        "F3 train 2023-24..2025-26 -> test 2026-27 partial (NHL Oct 2026); "
                                        "OOS_hist = F1+F2+F3; F3_DEC = hist<=2026-10-20 -> Dec-2026 real Kalshi props"),
            "game_folds": game_folds,
            "game_fold_definition": "Dec-2026 real Kalshi game alt lines: full 03..26, early 03..15, late 16..26 (fixed rules)",
        },
        "near_miss_diagnostics_hist": nm_rows,
        "near_miss_by_sport_market_hist_alt": nm_by_sm,
        "inverse_side_diagnostics": inv_diag,
        "monotonicity_violation_summary": viol_summary,
        "canonical_slices": canon,
        "sample": sample,
        "coverage_gate": cov.get("multi_date_gate_15dates_23klegs"),
        "coverage_audit": cov,
        "limitations": [
            "Historical panel has real-vig consensus asks (fair != ask) but no bid/ask spread column; spread<=0.05 filter applied only to F3 real Kalshi quotes.",
            "NFL props exist only in the historical panel; F3 Dec-2026 has no NFL player-prop quotes (NFL game spread/total only, 12 dates).",
            "Prior-game/rest/book-count context variants are evaluable only in historical folds; F3 Dec-2026 prop panel has no prior box log attached.",
            "Near-miss outcome diagnostics (|actual-line|=0.5) require actual stats; F3 alt panels only carry settled yes/no outcomes, so those diagnostics are historical-only.",
            "NCAAB extreme/near alt spread/total variants are single-window Dec-2026 real-Kalshi evaluations (no multi-season real-ask NCAAB alt-ladder history available), not independent season replication.",
            "No maker ROI/EDGE claim; taker-only with exact Kalshi ceil fee.",
        ],
        "next_branches": [
            "Source multi-season real-ask NCAAB alt spread/total ladder history to test extreme-alt high-prob asks out-of-window.",
            "Log F3 prior box/role features for prop alt rungs to test the near-miss prior-game context variants on real Kalshi asks.",
            "Test ladder curvature with simultaneous multi-rung price constraints when depth/size fields are available.",
        ],
    }
    (OUT_DIR / "results.json").write_text(json.dumps(results, indent=2, default=str))
    log(f"formal cells={mt_summary['n_formal_cells']} positive_roi={mt_summary['n_positive_roi_formal']} "
        f"certified={mt_summary['n_certified_edge_cells']} min_q={mt_summary['min_bh_q_two_sided']}")
    log(f"top by ROI: {[ (r['variant_id'], r['fold'], r['n'], r['roi_post_fee']) for r in formal_sorted_roi[:8] ]}")


if __name__ == "__main__":
    main()
