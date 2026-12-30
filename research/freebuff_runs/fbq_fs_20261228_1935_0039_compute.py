#!/usr/bin/env python3
"""FBQ-FS-20261228-1935-0039 — prop_markets_alt_lines (ALL sports) compute.

Walk-forward tests of pre-registered prop alt-line variants across NBA/NHL/NFL
historical real-vig consensus ladders + Dec-2026 real Kalshi prop quotes.
Also calibration, leak-free ladder model, near-miss diagnostics and a full
multiple-testing ledger.

Runs in Agent37 sandbox (or local with AGENT37_INPUT_DIR / AGENT37_OUTPUT_DIR).
Inputs (compact parquets built by prep):
  hist_alt_panel.parquet, f3_alt_panel.parquet, coverage_audit.json, meta.json
Outputs:
  results.json, multiple_testing_ledger.csv, calibration_summary.csv,
  canonical_oos_rows.parquet (for frozen_evaluator)
"""
from __future__ import annotations

import glob
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

T0 = time.time()
SEED = 20261228
B_BOOT = 2000
FEE_RATE = 0.07
MIN_N = 30
PRIMARY_VARIANT = "N2_near_no"

IN_ENV = os.environ.get("AGENT37_INPUT_DIR")
OUT_ENV = os.environ.get("AGENT37_OUTPUT_DIR")
IN_DIR = Path(IN_ENV) if IN_ENV else Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261228_1935_0039_work/inputs")
OUT_DIR = Path(OUT_ENV) if OUT_ENV else Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261228_1935_0039_work")
OUT_DIR.mkdir(parents=True, exist_ok=True)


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


def fee_dollar(ask):
    """Exact Kalshi taker fee for a flat-$1 stake: contracts = 1/ask."""
    a = np.clip(np.asarray(ask, float), 1e-6, 1 - 1e-6)
    return np.ceil(FEE_RATE * (1.0 / a) * a * (1.0 - a) * 100.0 - 1e-12) / 100.0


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
# load + side expansion
# ---------------------------------------------------------------------------
def load_panels():
    hist = pd.read_parquet(find_input("hist_alt_panel.parquet"))
    f3 = pd.read_parquet(find_input("f3_alt_panel.parquet"))
    hist["gid"] = hist["gid"].astype(str)
    f3["gid"] = f3["game_id"].astype(str)
    hist["src"] = "hist"
    f3["src"] = "f3"
    # unify columns
    f3["main_line"] = pd.to_numeric(f3["main_line"], errors="coerce")
    f3["offset"] = pd.to_numeric(f3["offset"], errors="coerce")
    f3["ask_no"] = pd.to_numeric(f3["ask_no"], errors="coerce")
    f3["ask_yes"] = pd.to_numeric(f3["ask_yes"], errors="coerce")
    f3["fair_yes"] = pd.to_numeric(f3["fair_yes"], errors="coerce")
    f3["y_yes"] = pd.to_numeric(f3["y_yes"], errors="coerce")
    cols = ["src", "sport", "market", "gid", "date", "season", "line", "main_line",
            "offset", "rung_bucket", "sign", "ask_yes", "ask_no", "fair_yes", "y_yes"]
    hist = hist[cols].copy()
    f3 = f3[cols].copy()
    return hist, f3


def make_sides(rungs):
    """Expand rung-level rows to side-level rows (yes + no)."""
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
    s["ask"] = pd.to_numeric(s["ask"], errors="coerce")
    s["fair"] = pd.to_numeric(s["fair"], errors="coerce")
    s["y"] = pd.to_numeric(s["y"], errors="coerce")
    ok = (s["ask"].between(0.02, 0.98) & s["fair"].between(1e-4, 1 - 1e-4)
          & s["y"].isin([0.0, 1.0]))
    s = s[ok].copy()
    s["fee"] = fee_dollar(s["ask"].to_numpy())
    s["cap_post"] = 1.0 + s["fee"]
    s["profit_pre"] = s["y"].to_numpy() * (1.0 / s["ask"].to_numpy() - 1.0) - (1.0 - s["y"].to_numpy())
    s["profit_post"] = s["profit_pre"] - s["fee"]
    s["roi_row"] = s["profit_post"] / s["cap_post"]
    s["hit_minus_fair"] = s["y"] - s["fair"]
    s["gid"] = s["gid"].astype(str)
    s["date"] = s["date"].astype(str)
    return s


# ---------------------------------------------------------------------------
# bootstrap / cluster helpers
# ---------------------------------------------------------------------------
def _codes(cl):
    codes, uniq = pd.factorize(pd.Series(cl).astype(str), sort=False)
    return codes, len(uniq)


def boot_roi(post, cap, clusters, B=B_BOOT, seed=SEED):
    post = np.asarray(post, float)
    cap = np.asarray(cap, float)
    n = len(post)
    if n == 0:
        return [None, None], None
    codes, G = _codes(clusters)
    if G < 2:
        return [None, None], None
    pc = np.bincount(codes, weights=post, minlength=G)
    cc = np.bincount(codes, weights=cap, minlength=G)
    rng = np.random.default_rng(seed)
    # chunked to keep memory small
    draws = []
    remaining = B
    while remaining > 0:
        b = min(500, remaining)
        idx = rng.integers(0, G, size=(b, G))
        num = pc[idx].sum(1)
        den = cc[idx].sum(1)
        md = den > 0
        draws.append(num[md] / den[md])
        remaining -= b
    draws = np.concatenate(draws) if draws else np.array([])
    if len(draws) == 0:
        return [None, None], None
    lo, hi = np.quantile(draws, [0.025, 0.975])
    p_le0 = float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return [float(lo), float(hi)], p_le0


def cluster_t(x, clusters):
    x = np.asarray(x, float)
    cl = np.asarray(clusters)
    n = len(x)
    if n < 2:
        return None, 0
    df = pd.DataFrame({"x": x, "g": pd.Series(cl).astype(str).to_numpy()})
    S = df.groupby("g")["x"].agg(["sum", "count"])
    G = len(S)
    if G < 2:
        return None, G
    m = float(x.mean())
    T = S["sum"].to_numpy() - S["count"].to_numpy() * m
    var = (G / (G - 1)) * float((T ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    return (float(m / se) if se > 0 else None), int(G)


def p_from_t(t, nclust, two_sided=True):
    if t is None or not np.isfinite(t) or nclust is None or nclust < 2:
        return None
    if two_sided:
        return float(2.0 * stats.t.sf(abs(t), df=max(nclust - 1, 1)))
    return float(stats.t.sf(t, df=max(nclust - 1, 1)) if t > 0 else 1.0)


def eval_cell(g, kind, variant_id, fold, subset, side, note=""):
    """Compute metrics for one strategy/calibration cell."""
    n = int(len(g))
    if n == 0:
        return None
    games = int(g["gid"].nunique())
    dates = int(g["date"].nunique())
    ask = g["ask"].to_numpy(float)
    fair = g["fair"].to_numpy(float)
    y = g["y"].to_numpy(float)
    post = g["profit_post"].to_numpy(float)
    cap = g["cap_post"].to_numpy(float)
    roi_port = float(post.sum() / cap.sum()) if cap.sum() > 0 else None
    roi_pre = float(g["profit_pre"].sum() / n) if n else None
    roi_row = g["roi_row"].to_numpy(float)
    t_g, G_g = cluster_t(roi_row, g["gid"].to_numpy())
    t_d, G_d = cluster_t(roi_row, g["date"].to_numpy())
    p_g = p_from_t(t_g, G_g, two_sided=True)
    p_one_g = p_from_t(t_g, G_g, two_sided=False)
    p_d = p_from_t(t_d, G_d, two_sided=True)
    ci_g, p_le0 = boot_roi(post, cap, g["gid"].to_numpy())
    ci_d, p_le0_d = boot_roi(post, cap, g["date"].to_numpy())
    hit_fair = float((y - fair).mean())
    # hit-fair cluster test (for calibration rows)
    t_hf_g, G_hf = cluster_t(y - fair, g["gid"].to_numpy())
    p_hf = p_from_t(t_hf_g, G_hf, two_sided=True)
    return {
        "test_type": kind,
        "variant_id": variant_id,
        "fold": fold,
        "subset": subset,
        "side": side,
        "n": n,
        "n_games": games,
        "n_dates": dates,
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
        "p_le0_game_boot": safe(p_le0),
        "cluster_t_game": safe(t_g),
        "cluster_t_date": safe(t_d),
        "p_value": safe(p_g),
        "p_one_sided": safe(p_one_g),
        "p_value_date": safe(p_d),
        "hit_minus_fair_p": safe(p_hf),
        "insufficient_n": bool(n < MIN_N),
        "note": note,
    }


# ---------------------------------------------------------------------------
# leak-free logistic ladder model (numpy IRLS)
# ---------------------------------------------------------------------------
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
    for sm in ["NBA|pts", "NBA|reb", "NBA|ast", "NBA|tpm", "NHL|pts", "NHL|sog",
               "NFL|rec_yds", "NFL|rec", "NFL|rush_yds"]:
        col = ((r["sport"].astype(str) + "|" + r["market"].astype(str)) == sm).to_numpy(float)
        cols.append(col)
        names.append("sm_" + sm.replace("|", "_"))
    X = np.column_stack(cols + [np.ones(len(r))])
    names = names + ["intercept"]
    return X, names


def fit_logit(X, y, lam=1.0, iters=30):
    n, d = X.shape
    pen = np.eye(d) * lam
    pen[-1, -1] = 0.0
    beta = np.zeros(d)
    for it in range(iters):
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


def ece_table(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, bins - 1)
    tot = 0.0
    rows = []
    for b in range(bins):
        m = idx == b
        nb = int(m.sum())
        if nb == 0:
            continue
        conf = float(p[m].mean())
        acc = float(y[m].mean())
        tot += nb / len(p) * abs(acc - conf)
        rows.append({"bin": f"[{edges[b]:.1f},{edges[b+1]:.1f})", "n": nb,
                     "mean_pred": round(conf, 4), "hit_rate": round(acc, 4),
                     "diff_pp": round(100 * (acc - conf), 2)})
    return float(tot), rows


def fit_calibration(p, y):
    """logistic calibration y ~ a + b*logit(p); return intercept, slope."""
    z = logit(p)
    X = np.column_stack([z, np.ones(len(z))])
    beta = fit_logit(X, np.asarray(y, float), lam=0.0, iters=25)
    return float(beta[1]), float(beta[0])


# ---------------------------------------------------------------------------
# variant definitions (pre-registered)
# ---------------------------------------------------------------------------
def define_variants(side_df, rung_df):
    """Return list of (variant_id, mask on side_df, side_label, note).

    A variant mask selects side-rows; each rung contributes one chosen side at
    most (bands are disjoint on ask since yes_ask + no_ask > 1).
    """
    V = []
    ask = side_df["ask"].to_numpy(float)
    b = side_df["rung_bucket"].astype(str).to_numpy()
    sg = side_df["sign"].astype(str).to_numpy()
    sd = side_df["side"].astype(str).to_numpy()
    sport = side_df["sport"].astype(str).to_numpy()
    market = side_df["market"].astype(str).to_numpy()
    is_alt = np.isin(b, ["near", "far"])

    def add(vid, mask, side_label, note):
        V.append((vid, np.asarray(mask, bool), side_label, note))

    # baselines
    add("B1_main_yes", (b == "main") & (sd == "yes"), "yes", "main-line YES baseline")
    add("B2_main_no", (b == "main") & (sd == "no"), "no", "main-line NO/inverse baseline")
    # near-miss (ladder-adjacent) alt rung, both signs / sides
    add("N1_near_yes", (b == "near") & (sd == "yes"), "yes", "near-miss alt rung YES")
    add("N2_near_no", (b == "near") & (sd == "no"), "no", "near-miss alt rung inverse NO (PRIMARY)")
    add("N3_near_lower_yes", (b == "near") & (sg == "lower") & (sd == "yes"), "yes",
        "near lower rung (easier over) YES")
    add("N4_near_lower_no", (b == "near") & (sg == "lower") & (sd == "no"), "no",
        "near lower rung inverse NO")
    add("N5_near_higher_yes", (b == "near") & (sg == "higher") & (sd == "yes"), "yes",
        "near higher rung YES")
    add("N6_near_higher_no", (b == "near") & (sg == "higher") & (sd == "no"), "no",
        "near higher rung inverse NO (high-prob side)")
    # far alt rungs
    add("F1_far_yes", (b == "far") & (sd == "yes"), "yes", "far alt rung YES")
    add("F2_far_no", (b == "far") & (sd == "no"), "no", "far alt rung inverse NO")
    add("F3_far_lower_yes", (b == "far") & (sg == "lower") & (sd == "yes"), "yes", "far lower YES")
    add("F4_far_lower_no", (b == "far") & (sg == "lower") & (sd == "no"), "no", "far lower NO")
    add("F5_far_higher_yes", (b == "far") & (sg == "higher") & (sd == "yes"), "yes", "far higher YES")
    add("F6_far_higher_no", (b == "far") & (sg == "higher") & (sd == "no"), "no", "far higher NO")
    # high-probability alt-leg boosters (family best territory, walk-forward)
    add("H1_highprob_near_80_90", (b == "near") & (ask >= 0.80) & (ask <= 0.90), "band",
        "near rung high-prob side 80-90c")
    add("H2_highprob_near_90_96", (b == "near") & (ask > 0.90) & (ask <= 0.96), "band",
        "near rung high-prob side 90-96c")
    add("H3_highprob_far_80_90", (b == "far") & (ask >= 0.80) & (ask <= 0.90), "band",
        "far rung high-prob side 80-90c")
    add("H4_highprob_far_90_96", (b == "far") & (ask > 0.90) & (ask <= 0.96), "band",
        "far rung high-prob side 90-96c")
    add("H5_alt_exreb_80_90", is_alt & (ask >= 0.80) & (ask <= 0.90)
        & ~((sport == "NBA") & (market == "reb")), "band",
        "alt high-prob side 80-90c excluding NBA rebounds")
    # cheap inverse / favourite-longshot tails
    add("I1_cheap_near_04_20", (b == "near") & (ask >= 0.04) & (ask <= 0.20), "band",
        "near rung cheap longshot 4-20c")
    add("I2_cheap_far_04_20", (b == "far") & (ask >= 0.04) & (ask <= 0.20), "band",
        "far rung cheap longshot 4-20c")
    add("I3_mid_alt_35_65_yes", is_alt & (sd == "yes") & (ask >= 0.35) & (ask <= 0.65), "yes",
        "alt mid-band YES 35-65c")
    add("I4_mid_alt_35_65_no", is_alt & (sd == "no") & (ask >= 0.35) & (ask <= 0.65), "no",
        "alt mid-band NO 35-65c")
    # WIN85 continuity: NBA prop YES 85-90c, all / ex-REB
    add("W1_nba_prop_85_90_yes", (sport == "NBA") & (sd == "yes") & (ask >= 0.85) & (ask <= 0.90),
        "yes", "NBA prop YES ask 85-90c (WIN85 territory)")
    add("W2_nba_prop_exreb_85_90_yes", (sport == "NBA") & (sd == "yes") & (ask >= 0.85) & (ask <= 0.90)
        & (market != "reb"), "yes", "NBA prop YES 85-90c ex-REB")
    return V


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    log(f"IN_DIR={IN_DIR} OUT_DIR={OUT_DIR}")
    hist, f3 = load_panels()
    log(f"hist rungs={len(hist):,} f3 rungs={len(f3):,}")

    # fold assignment on rung-level (used by model & sides)
    # hist seasons: 2023-24 (train F1), 2024-25 (test F1), 2025-26 (test F2),
    # train F2 = {2023-24,2024-25}, train F3 = all hist seasons incl 2026-27 partial.
    def folds_for(df, src):
        if src == "hist":
            s = df["season"].astype(str)
            f1 = s == "2024-25"
            f2 = s == "2025-26"
            oos_hist = f1 | f2
            f3t = pd.Series(False, index=df.index)
            return f1.to_numpy(), f2.to_numpy(), f3t.to_numpy(), oos_hist.to_numpy()
        else:
            z = np.zeros(len(df), bool)
            o = np.ones(len(df), bool)
            return z, z, o, z

    h_rung = hist.copy()
    f_rung = f3.copy()
    hf1, hf2, _, hoos = folds_for(h_rung, "hist")
    _, _, ff3, _ = folds_for(f_rung, "f3")
    h_rung["fold_f1"] = hf1
    h_rung["fold_f2"] = hf2
    h_rung["fold_f3"] = False
    h_rung["fold_oos_hist"] = hoos
    f_rung["fold_f1"] = False
    f_rung["fold_f2"] = False
    f_rung["fold_f3"] = ff3
    f_rung["fold_oos_hist"] = False
    cols = ["src", "sport", "market", "gid", "date", "season", "line", "main_line",
            "offset", "rung_bucket", "sign", "ask_yes", "ask_no", "fair_yes", "y_yes",
            "fold_f1", "fold_f2", "fold_f3", "fold_oos_hist"]
    rungs = pd.concat([h_rung[cols], f_rung[cols]], ignore_index=True)

    # leakage checks --------------------------------------------------------
    leak = {}
    tr1_g = set(h_rung.loc[h_rung["season"].astype(str) == "2023-24", "gid"].astype(str))
    te1_g = set(h_rung.loc[hf1, "gid"].astype(str))
    tr2_g = set(h_rung.loc[h_rung["season"].astype(str).isin(["2023-24", "2024-25"]), "gid"].astype(str))
    te2_g = set(h_rung.loc[hf2, "gid"].astype(str))
    tr3_dmax = str(hist["date"].max())
    leak["f1_train_gids"] = len(tr1_g)
    leak["f1_test_gids"] = len(te1_g)
    leak["f1_gid_overlap"] = len(tr1_g & te1_g)
    leak["f2_gid_overlap"] = len(tr2_g & te2_g)
    tr1_d = pd.to_datetime(h_rung.loc[h_rung["season"].astype(str) == "2023-24", "date"], errors="coerce")
    te1_d = pd.to_datetime(h_rung.loc[hf1, "date"], errors="coerce")
    leak["f1_train_date_max"] = str(tr1_d.max().date())
    leak["f1_test_date_min"] = str(te1_d.min().date())
    tr2_d = pd.to_datetime(h_rung.loc[h_rung["season"].astype(str).isin(["2023-24", "2024-25"]), "date"], errors="coerce")
    te2_d = pd.to_datetime(h_rung.loc[hf2, "date"], errors="coerce")
    leak["f2_train_date_max"] = str(tr2_d.max().date())
    leak["f2_test_date_min"] = str(te2_d.min().date())
    leak["f3_train_date_max"] = tr3_dmax
    leak["f3_test_date_min"] = str(f3["date"].min())
    leak["f3_gid_overlap"] = len(set(hist["gid"].astype(str)) & set(f3["gid"].astype(str)))
    leak["max_date_used"] = str(max(hist["date"].max(), f3["date"].max()))
    leak["max_date_ok_le_2026_12_26"] = bool(leak["max_date_used"] <= "2026-12-26")
    leak["hist_overround_ask_yes_plus_no"] = safe(
        float((hist["ask_yes"] + hist["ask_no"]).mean()))
    leak["f3_overround_ask_yes_plus_no"] = safe(
        float((f3["ask_yes"] + f3["ask_no"]).mean()))
    leak["hist_y_consistency"] = float((hist["y_yes"] == (hist["y_yes"] > 0.5)).mean())
    log(f"leakage: {leak}")

    # side-level frames
    sides = make_sides(rungs)
    sides["fold_f1"] = sides["fold_f1"].astype(bool)
    sides["fold_f2"] = sides["fold_f2"].astype(bool)
    sides["fold_f3"] = sides["fold_f3"].astype(bool)
    sides["fold_oos_hist"] = sides["fold_oos_hist"].astype(bool)
    log(f"side rows (valid)={len(sides):,}")

    # ladder model (fit per fold on training rungs) -------------------------
    X_all, feat_names = build_features(rungs)
    y_all = rungs["y_yes"].to_numpy(float)
    season_all = rungs["season"].astype(str).to_numpy()
    src_all = rungs["src"].astype(str).to_numpy()

    def train_mask(fold):
        if fold == "F1":
            return (src_all == "hist") & (season_all == "2023-24")
        if fold == "F2":
            return (src_all == "hist") & np.isin(season_all, ["2023-24", "2024-25"])
        if fold == "F3":
            return src_all == "hist"  # all hist <= 2026-10-20, before Dec-2026 test
        return None

    def test_mask(fold):
        if fold == "F1":
            return (src_all == "hist") & (season_all == "2024-25")
        if fold == "F2":
            return (src_all == "hist") & (season_all == "2025-26")
        if fold == "F3":
            return src_all == "f3"
        return None

    model_records = []
    p_model_yes_all = np.full(len(rungs), np.nan)
    for fold in ["F1", "F2", "F3"]:
        tr = train_mask(fold)
        te = test_mask(fold)
        Xtr, ytr = X_all[tr], y_all[tr]
        mu = Xtr.mean(0)
        sd = Xtr.std(0)
        sd[sd < 1e-9] = 1.0
        # don't standardize intercept column
        mu[-1] = 0.0
        sd[-1] = 1.0
        Xtr_s = (Xtr - mu) / sd
        beta = fit_logit(Xtr_s, ytr, lam=2.0, iters=30)
        Xte_s = (X_all[te] - mu) / sd
        p_te = sigmoid(Xte_s @ beta)
        p_model_yes_all[te] = p_te
        y_te = y_all[te]
        fair_te = rungs.loc[te, "fair_yes"].to_numpy(float)
        ask_te = rungs.loc[te, "ask_yes"].to_numpy(float)
        b_fair = brier(fair_te, y_te)
        b_model = brier(p_te, y_te)
        ece, bins_tbl = ece_table(p_te, y_te, 10)
        cal_i, cal_s = fit_calibration(p_te, y_te)
        model_records.append({
            "fold": fold,
            "n_train": int(tr.sum()),
            "n_test": int(te.sum()),
            "n_test_games": int(rungs.loc[te, "gid"].nunique()),
            "n_test_dates": int(rungs.loc[te, "date"].nunique()),
            "brier_model": safe(b_model),
            "brier_market_fair_yes": safe(b_fair),
            "brier_market_ask_yes": safe(brier(ask_te, y_te)),
            "brier_skill_vs_fair_yes": safe(1.0 - b_model / b_fair) if b_fair > 0 else None,
            "log_loss_model": safe(logloss(p_te, y_te)),
            "log_loss_market_fair_yes": safe(logloss(fair_te, y_te)),
            "ece_10bin_model": safe(ece),
            "cal_intercept": safe(cal_i),
            "cal_slope": safe(cal_s),
            "hit_rate_yes": safe(y_te.mean()),
            "fair_yes_mean": safe(fair_te.mean()),
            "model_yes_mean": safe(p_te.mean()),
            "beta_norm": safe(float(np.linalg.norm(beta))),
        })
        log(f"model {fold}: n_test={int(te.sum()):,} brier_skill_vs_fair="
            f"{model_records[-1]['brier_skill_vs_fair_yes']}")

    # attach model probability (side) to side rows
    # match rung-level model p to side rows by rung index ordering: make_sides built
    # yes block then no block, but after filtering we need a key. Add rung_id before.
    # Rebuild sides with rung_id to attach correctly.
    rungs = rungs.reset_index(drop=True)
    rungs["rung_id"] = np.arange(len(rungs))
    rungs["p_model_yes"] = p_model_yes_all
    sides = make_sides(rungs)
    sides["fold_f1"] = sides["fold_f1"].astype(bool)
    sides["fold_f2"] = sides["fold_f2"].astype(bool)
    sides["fold_f3"] = sides["fold_f3"].astype(bool)
    sides["fold_oos_hist"] = sides["fold_oos_hist"].astype(bool)
    sides["p_model"] = np.where(sides["side"].astype(str).to_numpy() == "yes",
                                sides["p_model_yes"].to_numpy(float),
                                1.0 - sides["p_model_yes"].to_numpy(float))

    # ------------------------------------------------------------------ variants
    fold_masks = {
        "F1": sides["fold_f1"].to_numpy(),
        "F2": sides["fold_f2"].to_numpy(),
        "F3": sides["fold_f3"].to_numpy(),
        "OOS_hist": sides["fold_oos_hist"].to_numpy(),
    }
    variants = define_variants(sides, rungs)
    log(f"pre-registered variants: {len(variants)}")

    ledger = []
    by_variant_fold = {}
    for vid, vmask, side_label, note in variants:
        for fold in ["F1", "F2", "F3", "OOS_hist"]:
            m = vmask & fold_masks[fold]
            g = sides.loc[m]
            if len(g) == 0:
                continue
            rec = eval_cell(g, "strategy_roi", vid, fold,
                            subset=f"bucket={vid.split('_')[1] if '_' in vid else 'all'}",
                            side=side_label, note=note)
            if rec is not None:
                ledger.append(rec)
                by_variant_fold[(vid, fold)] = rec
        m = vmask
        log(f"variant {vid}: total side rows={int(m.sum()):,}")

    # ------------------------------------------------------------------ calibration
    cal_rows = []
    bands = [(-0.001, 0.10), (0.10, 0.20), (0.20, 0.30), (0.30, 0.40), (0.40, 0.50),
             (0.50, 0.60), (0.60, 0.70), (0.70, 0.80), (0.80, 0.90), (0.90, 1.001)]
    fold_names = ["F1", "F2", "F3", "OOS_hist"]
    for fold in fold_names:
        fm = fold_masks[fold]
        for bucket in ["main", "near", "far"]:
            for sd in ["yes", "no"]:
                g = sides.loc[fm & (sides["rung_bucket"] == bucket) & (sides["side"] == sd)]
                if len(g) == 0:
                    continue
                # aggregate row (band='all')
                rec = eval_cell(g, "calibration", f"CAL_{bucket}_{sd}", fold,
                                subset=f"bucket={bucket}|band=all", side=sd,
                                note="hit vs real-vig fair (yes-side fair=devig; no-side fair=1-fair)")
                if rec is not None:
                    cal_rows.append(rec)
                    ledger.append(rec)
                # price-band breakdown (descriptive; in CSV; not separate ledger tests)
                ask = g["ask"].to_numpy(float)
                y = g["y"].to_numpy(float)
                fair = g["fair"].to_numpy(float)
                for lo, hi in bands:
                    bm = (ask >= lo) & (ask < hi)
                    if bm.sum() == 0:
                        continue
                    bb = g.loc[bm]
                    cal_rows.append({
                        "test_type": "calibration_band",
                        "variant_id": f"CAL_{bucket}_{sd}",
                        "fold": fold,
                        "subset": f"bucket={bucket}|ask=[{lo:.2f},{hi:.2f})",
                        "side": sd,
                        "n": int(bm.sum()),
                        "n_games": int(bb["gid"].nunique()),
                        "n_dates": int(bb["date"].nunique()),
                        "ask_mean": safe(bb["ask"].mean()),
                        "fair_mean": safe(bb["fair"].mean()),
                        "hit_rate": safe(y[bm].mean()),
                        "hit_minus_fair": safe(float((y[bm] - fair[bm]).mean())),
                        "hit_minus_fair_pp": safe(100 * float((y[bm] - fair[bm]).mean())),
                        "roi_post_fee": safe(float(bb["profit_post"].sum() / bb["cap_post"].sum())),
                        "brier_fair": safe(brier(fair[bm], y[bm])),
                        "brier_ask": safe(brier(ask[bm], y[bm])),
                        "insufficient_n": bool(int(bm.sum()) < MIN_N),
                    })

    # add MODEL OOS tests to ledger
    for mr in model_records:
        ledger.append({
            "test_type": "model_oos",
            "variant_id": "M_model_ladder_logit",
            "fold": mr["fold"],
            "subset": "rung_level_yes",
            "side": "yes",
            "n": mr["n_test"],
            "n_games": mr["n_test_games"],
            "n_dates": mr["n_test_dates"],
            "ask_mean": mr.get("brier_market_ask_yes"),
            "fair_mean": mr.get("brier_market_fair_yes"),
            "hit_rate": mr.get("hit_rate_yes"),
            "hit_minus_fair": safe((mr["model_yes_mean"] or 0) - (mr["fair_yes_mean"] or 0)),
            "hit_minus_fair_pp": None,
            "roi_post_fee": None,
            "roi_boot95_game": [None, None],
            "roi_boot95_date": [None, None],
            "p_le0_game_boot": None,
            "cluster_t_game": None,
            "cluster_t_date": None,
            "p_value": None,
            "p_one_sided": None,
            "p_value_date": None,
            "hit_minus_fair_p": None,
            "insufficient_n": bool(mr["n_test"] < 200),
            "note": f"model Brier skill vs fair YES = {mr['brier_skill_vs_fair_yes']}; "
                    f"model Brier={mr['brier_model']} vs fair={mr['brier_market_fair_yes']}",
            "brier_model": mr["brier_model"],
            "brier_fair": mr["brier_market_fair_yes"],
            "brier_skill_vs_fair": mr["brier_skill_vs_fair_yes"],
            "cal_slope": mr["cal_slope"],
            "cal_intercept": mr["cal_intercept"],
            "ece_10bin": mr["ece_10bin_model"],
        })

    # ------------------------------------------------------------------ model-based strategy variants
    # add M1-M4 after model p_model attached
    def add_model_variants(ledger, by_variant_fold):
        sd = sides["side"].astype(str).to_numpy()
        b = sides["rung_bucket"].astype(str).to_numpy()
        is_alt = np.isin(b, ["near", "far"])
        edge = sides["p_model"].to_numpy(float) - sides["fair"].to_numpy(float)
        # choose per-rung best side: use edge>0 side
        # For simplicity take side rows where edge >= threshold (can include both sides
        # of a rung only if they disagree with fair in opposite directions, which is rare)
        mvars = [
            ("M1_alt_model_edge02", is_alt & (edge >= 0.02), "model_selected"),
            ("M2_alt_model_edge05", is_alt & (edge >= 0.05), "model_selected"),
            ("M3_near_model_edge02", (b == "near") & (edge >= 0.02), "model_selected"),
            ("M4_alt_model_neg_edge02", is_alt & (edge <= -0.02), "model_selected_inverse"),
        ]
        for vid, vmask, side_label in mvars:
            for fold in ["F1", "F2", "F3", "OOS_hist"]:
                m = vmask & fold_masks[fold]
                g = sides.loc[m]
                if len(g) == 0:
                    continue
                rec = eval_cell(g, "strategy_roi", vid, fold,
                                subset="alt", side=side_label,
                                note="leak-free logistic ladder recalibration edge selection")
                if rec is not None:
                    ledger.append(rec)
                    by_variant_fold[(vid, fold)] = rec
        return ledger, by_variant_fold

    ledger, by_variant_fold = add_model_variants(ledger, by_variant_fold)

    # ------------------------------------------------------------------ near-miss diagnostics (hist, post-game)
    near_miss = {}
    hist_r = rungs[rungs["src"] == "hist"].copy()
    # actual = line + 0.5 if y_yes=1? we did not store actual in rungs cols; need actual
    # recompute from hist panel: y_yes and line -> actual unknown; reload actual column
    hist_full = pd.read_parquet(find_input("hist_alt_panel.parquet"))
    hist_full["actual"] = pd.to_numeric(hist_full["actual"], errors="coerce")
    hist_full["line"] = pd.to_numeric(hist_full["line"], errors="coerce")
    hist_full["abs_gap"] = (hist_full["actual"] - hist_full["line"]).abs()
    # map folds via season
    def hist_fold_of(season):
        season = str(season)
        if season == "2024-25":
            return "F1"
        if season == "2025-26":
            return "F2"
        if season in ("2023-24",):
            return "train"
        return "other"
    hist_full["fold"] = hist_full["season"].astype(str).map(hist_fold_of)
    hist_full["nm_half"] = (hist_full["abs_gap"] - 0.5).abs() < 1e-6
    for fold in ["F1", "F2", "train"]:
        sub = hist_full[hist_full["fold"] == fold]
        if len(sub) == 0:
            continue
        near_miss[fold] = {}
        for bucket in ["main", "near", "far"]:
            sb = sub[sub["rung_bucket"] == bucket]
            if len(sb) == 0:
                continue
            # yes-side near-miss share: actual = line - 0.5 (over loses by 0.5 -> NO wins)
            over_loss_nm = (sb["actual"] < sb["line"] - 1e-9) & sb["nm_half"]
            under_loss_nm = (sb["actual"] > sb["line"] + 1e-9) & sb["nm_half"]
            near_miss[fold][bucket] = {
                "n_rungs": int(len(sb)),
                "near_miss_any_share": safe(sb["nm_half"].mean()),
                "over_loss_near_miss_share": safe(over_loss_nm.mean()),
                "under_loss_near_miss_share": safe(under_loss_nm.mean()),
                "mean_abs_gap": safe(sb["abs_gap"].mean()),
            }
    # by sport/market near-miss share (hist F1+F2+train pooled alt rungs)
    alt_h = hist_full[hist_full["rung_bucket"].isin(["near", "far"])]
    nm_by_sm = {}
    for (sport, market), g in alt_h.groupby(["sport", "market"]):
        nm_by_sm[f"{sport}|{market}"] = {
            "n_rungs": int(len(g)),
            "near_miss_any_share": safe(g["nm_half"].mean()),
        }

    # ladder monotonicity check (F3 single-market ladder)
    viol = {}
    for sport in sorted(f3["sport"].unique()):
        gs = f3[f3["sport"] == sport]
        n_grp = 0
        n_viol = 0
        for gk, g in gs.groupby("grp_key"):
            g = g.sort_values("line")
            if len(g) < 2:
                continue
            n_grp += 1
            vals = g["fair_yes"].to_numpy(float)
            if np.any(np.diff(vals) > 1e-9):
                n_viol += 1
        viol[sport] = {"ladders_ge2": int(n_grp), "monotonicity_violations": int(n_viol),
                       "violation_share": safe(n_viol / n_grp) if n_grp else None}

    # ------------------------------------------------------------------ multiple testing
    led = pd.DataFrame(ledger)
    led["p_for_bh"] = pd.to_numeric(led.get("p_value"), errors="coerce")
    # calibration rows use hit_minus_fair_p as p if p_value missing
    if "hit_minus_fair_p" in led.columns:
        led["p_for_bh"] = led["p_for_bh"].fillna(pd.to_numeric(led["hit_minus_fair_p"], errors="coerce"))
    # model rows have no p; set p=1.0? they are tests; compute approximate p from Brier skill?
    # Give model rows p=1.0 (not significant) unless we run a test; mark as descriptive model checks.
    # We'll instead not count model rows in BH multiplicity (test_type=='model_oos' descriptive),
    # BUT still list them in ledger for transparency.
    led["in_multiplicity"] = led["test_type"].isin(["strategy_roi", "calibration"])
    pvals = led.loc[led["in_multiplicity"], "p_for_bh"].to_numpy(float)
    m_tests = int(np.isfinite(pvals).sum())
    q_bh = np.full(len(led), np.nan)
    q_holm = np.full(len(led), np.nan)
    if m_tests > 0:
        idxs = np.where(led["in_multiplicity"].to_numpy() & np.isfinite(led["p_for_bh"].to_numpy(float)))[0]
        pv = led.loc[idxs, "p_for_bh"].to_numpy(float)
        order = np.argsort(pv, kind="mergesort")
        ranks = np.arange(1, len(pv) + 1)
        bh = pv[order] * len(pv) / ranks
        bh = np.minimum.accumulate(bh[::-1])[::-1]
        bh = np.clip(bh, 0, 1)
        q_bh[idxs[order]] = bh
        holm = np.maximum.accumulate((len(pv) - ranks + 1) * pv[order])
        holm = np.clip(holm, 0, 1)
        q_holm[idxs[order]] = holm
    led["q_bh"] = q_bh
    led["q_holm"] = q_holm

    # verdict per strategy row
    def verdict_row(r):
        if r["test_type"] != "strategy_roi":
            return "CALIBRATION" if r["test_type"] == "calibration" else "MODEL_CHECK"
        if bool(r.get("insufficient_n", False)):
            return "INSUFFICIENT_N"
        q = r.get("q_bh")
        roi = r.get("roi_post_fee")
        t = r.get("cluster_t_game")
        if q is not None and np.isfinite(q) and q <= 0.05 and roi is not None and roi > 0 and t is not None and t >= 2.5:
            return "CANDIDATE"
        if roi is not None and roi > 0:
            return "POSITIVE_NOT_SIG"
        return "NO_EDGE"

    led["verdict"] = led.apply(verdict_row, axis=1)
    led.to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)

    cal_df = pd.DataFrame([{k: v for k, v in r.items()} for r in cal_rows])
    cal_df.to_csv(OUT_DIR / "calibration_summary.csv", index=False)

    # ------------------------------------------------------------------ canonical OOS rows for frozen evaluator (primary variant)
    pv_mask = None
    for vid, vmask, side_label, note in variants:
        if vid == PRIMARY_VARIANT:
            pv_mask = vmask
            break
    plus_mask = None
    for vid, vmask, side_label, note in variants:
        if vid == "N1_near_yes":
            plus_mask = vmask
            break
    all_oos = fold_masks["F1"] | fold_masks["F2"] | fold_masks["F3"]
    canon = sides.loc[pv_mask & all_oos].copy()
    canon["fold"] = np.where(canon["fold_f3"], "F3", np.where(canon["fold_f2"], "F2", "F1"))
    canon_out = canon[["date", "gid", "y", "ask", "fair", "p_model", "side",
                       "sport", "market", "rung_bucket", "sign", "fold"]].copy()
    canon_out = canon_out.rename(columns={"y": "outcome", "ask": "p_market"})
    canon_out.to_parquet(OUT_DIR / "canonical_oos_rows.parquet", index=False)
    log(f"canonical primary [{PRIMARY_VARIANT}] OOS rows={len(canon_out):,}")

    # also save F3-only primary for optional second canonical? keep compact.

    # ------------------------------------------------------------------ results JSON
    full_ledger = led.to_dict("records")

    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return safe(o)
        if isinstance(o, float):
            return safe(o)
        if pd.isna(o) if not isinstance(o, (list, dict)) else False:
            return None
        return o

    strategy_rows = [r for r in full_ledger if r["test_type"] == "strategy_roi"]
    # top positive
    strat_sorted = sorted(strategy_rows,
                          key=lambda r: (r.get("roi_post_fee") if r.get("roi_post_fee") is not None else -9),
                          reverse=True)
    cal_agg = [r for r in full_ledger if r["test_type"] == "calibration"]
    cal_sig = [r for r in cal_agg if r.get("q_bh") is not None and np.isfinite(r.get("q_bh", np.nan))
               and r["q_bh"] <= 0.05]
    strat_sig_pos = [r for r in strategy_rows if r.get("q_bh") is not None
                     and np.isfinite(r.get("q_bh", np.nan)) and r["q_bh"] <= 0.05
                     and (r.get("roi_post_fee") or -1) > 0]
    strat_sig_neg = [r for r in strategy_rows if r.get("q_bh") is not None
                     and np.isfinite(r.get("q_bh", np.nan)) and r["q_bh"] <= 0.05
                     and (r.get("roi_post_fee") or 0) <= 0]

    meta = {}
    try:
        meta = json.load(open(find_input("meta.json")))
    except Exception:
        pass
    cov = {}
    try:
        cov = json.load(open(find_input("coverage_audit.json")))
    except Exception:
        pass

    res = {
        "study_id": "FBQ-FS-20261228-1935-0039",
        "family": "prop_markets_alt_lines",
        "title": "Prop alt-line near-miss rungs and their inverse side: walk-forward calibration and real-ask ROI across NBA/NHL/NFL (historical real-vig consensus + Dec-2026 real Kalshi props)",
        "seed": SEED,
        "bootstrap_B": B_BOOT,
        "primary_variant": PRIMARY_VARIANT,
        "folds": {
            "F1": "train 2023-24 -> test 2024-25 (historical real-vig consensus)",
            "F2": "train 2023-24+2024-25 -> test 2025-26 (historical real-vig consensus)",
            "F3": "train all historical (<=2026-10-20) -> test Dec-2026 real Kalshi props (zero refit)",
            "OOS_hist": "union of F1 and F2 test rows (2024-25 + 2025-26)",
        },
        "data_coverage": {"hist": {k: meta.get(k) for k in ["hist_rows", "hist_alt_rows", "hist_pairs", "hist_dates", "hist_date_min", "hist_date_max", "hist_by_sport_market", "hist_buckets", "hist_seasons", "issues"]},
                          "f3": {k: meta.get(k) for k in ["f3_rows", "f3_buckets", "f3_by_sport_market", "f3_games", "f3_dates", "f3_box_crosscheck"]},
                          "f3_coverage_audit": cov},
        "leakage_checks": leak,
        "ladder_model": model_records,
        "near_miss_diagnostics_hist": near_miss,
        "near_miss_by_sport_market_hist": nm_by_sm,
        "f3_ladder_monotonicity": viol,
        "multiplicity": {
            "n_ledger_rows": int(len(led)),
            "n_formal_tests_in_multiplicity": m_tests,
            "test_types": led["test_type"].value_counts().to_dict(),
            "n_strategy_rows": len(strategy_rows),
            "n_calibration_rows": len(cal_agg),
            "bh_q_le_0_05": int((led["q_bh"] <= 0.05).sum()) if "q_bh" in led else 0,
            "holm_q_le_0_05": int((led["q_holm"] <= 0.05).sum()) if "q_holm" in led else 0,
            "strategy_positive_bh_sig": len(strat_sig_pos),
            "strategy_negative_bh_sig": len(strat_sig_neg),
            "calibration_bh_sig": len(cal_sig),
            "note": "BH/Holm computed over all formal strategy_roi + calibration tests (two-sided p from game-clustered t on per-row ROI or hit-fair); model_oos rows listed for transparency but excluded from multiplicity; calibration band rows are descriptive (not multiplicity).",
        },
        "strategy_results_top": clean(strat_sorted[:15]),
        "strategy_results_worst": clean(strat_sorted[-10:]),
        "strategy_positive_bh_sig": clean(strat_sig_pos),
        "calibration_bh_sig": clean(cal_sig),
        "calibration_aggregate": clean(cal_agg),
        "ledger_rows": clean(full_ledger),
    }
    with open(OUT_DIR / "results.json", "w") as fh:
        json.dump(clean(res), fh, indent=2)
    log(f"wrote results.json ledger_rows={len(led):,} formal_tests={m_tests} "
        f"strat_pos_sig={len(strat_sig_pos)} strat_neg_sig={len(strat_sig_neg)}")
    log("compute done")


if __name__ == "__main__":
    main()
