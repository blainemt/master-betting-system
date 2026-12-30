#!/usr/bin/env python3
"""FBQ-FS-20261229-1803-0134 (other_research; focus ALL): cross-sport player-prop
near-miss line inversion and inverse-side walk-forward compute.

New variants vs prior near-miss studies (0009/0033 NBA props; 0062 game lines;
0019 game-line ladder rungs):
  - Cross-sport player props: NFL and NHL added (NBA re-checked).
  - Both directions: inverse of the near-miss losing side AND fade of it.
  - Multiple near-miss lookbacks: prior game, last 2 games, both last 2, +/-1.5.
  - Context variants: short rest, mean-reversion vs momentum on last 5, B2B.
  - Walk-forward folds F1(2024-25), F2(2025-26), F3(Dec-2026 Kalshi main/all rungs).
  - GLM + HistGradientBoosting models for P(over) and P(near-miss), calibration,
    Brier skill vs real-vig fair / Kalshi mid, cluster bootstrap, global BH/Holm.

Inputs (AGENT37_INPUT_DIR or --input-dir):
  hist_alt_panel.parquet          hist prop ladder (main rungs used), real-vig consensus asks
  f3_alt_panel.parquet            Dec-2026 real Kalshi prop ladder (ET slate dates)
  box_compact.parquet             NBA box scores 2023-24..2026-27 (ET date_et)
  batch19_box.parquet             NBA box scores incl 2026-12-26
  nhl_box_player_games.parquet    NHL 2026-27 player box scores

Research only. No SQLite/DB opened; no bets/APIs; no git changes. Data <= 2026-12-26.
Designed for Agent37 Tier 2. Writes compact eval JSONs/CSVs and (temporary) canonical
prediction parquet files to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import time
import unicodedata
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

SEED = 2026122918
MAX_DATE = "2026-12-26"
MIN_N_BH = 30
PRICE_LO, PRICE_HI = 0.10, 0.90
SMOKE = "--smoke" in sys.argv
B_BOOT = 60 if SMOKE else 1000
HGB_ITERS = 20 if SMOKE else 150
T0 = time.time()


def log(msg: str) -> None:
    print(f"[run {time.time() - T0:6.1f}s] {msg}", flush=True)


def resolve_dirs():
    arg_in = arg_out = None
    for i, a in enumerate(sys.argv):
        if a == "--input-dir" and i + 1 < len(sys.argv):
            arg_in = sys.argv[i + 1]
        if a == "--out-dir" and i + 1 < len(sys.argv):
            arg_out = sys.argv[i + 1]
    base_in = Path(arg_in or os.environ.get("AGENT37_INPUT_DIR", "."))
    out = Path(arg_out or os.environ.get("AGENT37_OUTPUT_DIR", str(base_in / "out")))
    out.mkdir(parents=True, exist_ok=True)
    return base_in, out


IN_BASE, OUT = resolve_dirs()
log(f"IN_BASE={IN_BASE} OUT={OUT} smoke={SMOKE}")


def find_file(name: str) -> str:
    for c in [IN_BASE / name, IN_BASE / "inputs" / name]:
        if c.exists():
            return str(c)
    for root, dirs, files in os.walk(IN_BASE):
        if name in files:
            return os.path.join(root, name)
    raise FileNotFoundError(name)


# ------------------------------------------------------------------ helpers
def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, np.bool_):
        return bool(o)
    if o is None or o is pd.NA:
        return None
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def wilson_ci(k, n, z=1.959963984540054):
    if n <= 0:
        return [None, None]
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return [float(c - h), float(c + h)]


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp, kind="mergesort")
    ranked = pp[order]
    adj = ranked * len(pp) / np.arange(1, len(pp) + 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.clip(adj, 0.0, 1.0)
    tmp = np.empty_like(adj)
    tmp[order] = adj
    out[ok] = tmp
    out[~ok] = 1.0
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp, kind="mergesort")
    ranked = pp[order]
    k = len(ranked)
    adj = ranked * (k - np.arange(k))
    adj = np.minimum(1.0, np.maximum.accumulate(adj))
    tmp = np.empty_like(adj)
    tmp[order] = adj
    out[ok] = tmp
    out[~ok] = 1.0
    return out


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode("ascii")
    s = s.lower().replace("-", " ").replace("'", "").replace(".", " ")
    return re.sub(r"\s+", " ", s).strip()


def name_parts(full):
    toks = norm_name(full).split()
    while len(toks) > 1 and toks[-1] in ("jr", "sr", "ii", "iii", "iv"):
        toks = toks[:-1]
    if not toks:
        return "", ""
    return toks[0][:1], toks[-1]


def oe_roi(hit, price):
    """Exact Kalshi taker fee for flat-$1 stake (contracts = 1/p)."""
    hit = np.asarray(hit, dtype=float)
    p = np.asarray(price, dtype=float)
    c = 1.0 / p
    fee = np.ceil(np.round(0.07 * c * p * (1 - p) * 100.0, 6) - 1e-9) / 100.0
    profit_pre = c * (hit - p)
    cap_pre = c * p
    profit_post = profit_pre - fee
    cap_post = cap_pre + fee
    return profit_pre, cap_pre, profit_post, cap_post


def bootstrap_roi_cluster(hit, price, clusters, B=B_BOOT, seed=SEED):
    hit = np.asarray(hit, dtype=float)
    p = np.asarray(price, dtype=float)
    if len(hit) == 0:
        return {"roi_pre": None, "roi_post": None, "ci_game": [None, None],
                "p_le0": None, "n_clusters": 0}
    pre, cap_pre, post, cap_post = oe_roi(hit, p)
    roi_pre = float(pre.sum() / cap_pre.sum())
    roi_post = float(post.sum() / cap_post.sum())
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    num = np.bincount(codes, weights=post, minlength=C)
    den = np.bincount(codes, weights=cap_post, minlength=C)
    if C < 2:
        return {"roi_pre": roi_pre, "roi_post": roi_post, "ci_game": [None, None],
                "p_le0": None, "n_clusters": int(C)}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num_b = num[idx].sum(axis=1)
    den_b = den[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        stats_b = num_b / den_b
    stats_b = stats_b[np.isfinite(stats_b)]
    if len(stats_b) == 0:
        return {"roi_pre": roi_pre, "roi_post": roi_post, "ci_game": [None, None],
                "p_le0": None, "n_clusters": int(C)}
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    p_le0 = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1))
    return {"roi_pre": roi_pre, "roi_post": roi_post,
            "ci_game": [float(lo), float(hi)], "p_le0": p_le0, "n_clusters": int(C)}


def boot_mean_diff_cluster(vals, clusters, B=B_BOOT, seed=SEED):
    """Cluster-bootstrap two-sided p and CI for mean(vals) vs 0."""
    vals = np.asarray(vals, dtype=float)
    if len(vals) == 0:
        return {"mean": None, "ci": [None, None], "p_two": None}
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    s = np.bincount(codes, weights=vals, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    obs = float(vals.mean())
    if C < 2:
        return {"mean": obs, "ci": [None, None], "p_two": None}
    rng = np.random.default_rng(seed + C * 7)
    idx = rng.integers(0, C, size=(B, C))
    s_b = s[idx].sum(axis=1)
    n_b = n[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = s_b / n_b
    out = out[np.isfinite(out)]
    if len(out) == 0:
        return {"mean": obs, "ci": [None, None], "p_two": None}
    lo, hi = np.percentile(out, [2.5, 97.5])
    p_le0 = float((np.sum(out <= 0) + 1) / (len(out) + 1))
    p_ge0 = float((np.sum(out >= 0) + 1) / (len(out) + 1))
    return {"mean": obs, "ci": [float(lo), float(hi)],
            "p_two": float(min(1.0, 2 * min(p_le0, p_ge0))),
            "p_le0": p_le0, "p_ge0": p_ge0}


def calibration_stats(p, y, n_bins=10):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = p[ok], y[ok]
    if len(p) == 0:
        return None
    p = np.clip(p, 1e-6, 1 - 1e-6)
    edges = np.linspace(0, 1, n_bins + 1)
    bins = []
    ece = 0.0
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        m = (p >= lo) & (p < hi if i < n_bins - 1 else p <= hi)
        if m.sum() == 0:
            continue
        mp = float(p[m].mean())
        hr = float(y[m].mean())
        bins.append({"bin": f"[{lo:.1f},{hi:.1f})", "n": int(m.sum()),
                     "mean_pred": round(mp, 6), "hit_rate": round(hr, 6)})
        ece += (m.sum() / len(p)) * abs(mp - hr)
    eps = 1e-12
    log_loss = float(-np.mean(y * np.log(np.clip(p, eps, 1 - eps)) +
                             (1 - y) * np.log(np.clip(1 - p, eps, 1 - eps))))
    brier = float(np.mean((p - y) ** 2))
    cal_int = cal_slope = None
    try:
        from sklearn.linear_model import LogisticRegression

        z = logit(p).reshape(-1, 1)
        lr = LogisticRegression(C=1e6, max_iter=1000)
        lr.fit(z, y.astype(int))
        cal_int = float(lr.intercept_[0])
        cal_slope = float(lr.coef_[0][0])
    except Exception:
        pass
    auc = None
    try:
        from sklearn.metrics import roc_auc_score

        if len(np.unique(y)) > 1:
            auc = float(roc_auc_score(y, p))
    except Exception:
        pass
    return {"n": int(len(p)), "mean_pred": float(p.mean()), "hit_rate": float(y.mean()),
            "brier": brier, "log_loss": log_loss, "ece_10bin": float(ece),
            "cal_intercept": cal_int, "cal_slope": cal_slope, "auc": auc, "bins": bins}


# ------------------------------------------------------------------ load inputs
def build_box_data():
    bc = pd.read_parquet(find_file("box_compact.parquet"))
    b19 = pd.read_parquet(find_file("batch19_box.parquet"))
    bc["date_et"] = bc["date_et"].astype(str)
    bc = bc[bc["date_et"] <= MAX_DATE].copy()
    bc["min"] = pd.to_numeric(bc["min"], errors="coerce")
    bc = bc[(bc["min"] > 0) & (bc["dnp"] != 1)].copy()
    for c in ["pts", "reb", "ast", "tpm"]:
        bc[c] = pd.to_numeric(bc[c], errors="coerce")
    bc["pid"] = bc["pid"].astype(str)
    bc["gid"] = bc["gid"].astype(str)
    bc["nn"] = bc["nn"].astype(str)
    bc["team"] = bc["team"].astype(str)
    bc["sport"] = "NBA"
    bc = bc[["gid", "pid", "date_et", "team", "nn", "pts", "reb", "ast", "tpm"]]

    b19["date"] = b19["date"].astype(str)
    b19 = b19[b19["date"] <= MAX_DATE].copy()
    b19["minutes"] = pd.to_numeric(b19["minutes"], errors="coerce")
    b19 = b19[(b19["dnp"] != True) & (b19["minutes"] > 0)].copy()
    for c in ["pts", "reb", "ast", "tpm"]:
        b19[c] = pd.to_numeric(b19[c], errors="coerce")
    b19["nn"] = b19["player"].map(norm_name)
    b19["pid"] = b19["pid"].astype(str)
    b19["gid"] = b19["game_id"].astype(str)
    b19["team"] = b19["team"].astype(str)
    b19f = b19[["gid", "pid", "date", "team", "nn", "pts", "reb", "ast", "tpm"]].rename(
        columns={"date": "date_et"})
    box_nba = pd.concat([bc, b19f], ignore_index=True)
    box_nba = box_nba.drop_duplicates(["gid", "pid"], keep="last").reset_index(drop=True)
    box_nba["date_et"] = box_nba["date_et"].astype(str)

    nhl = pd.read_parquet(find_file("nhl_box_player_games.parquet"))
    nhl["date"] = nhl["date"].astype(str)
    nhl = nhl[nhl["date"] <= MAX_DATE].copy()
    nhl["pid"] = nhl["pid"].astype(str)
    nhl["team"] = nhl["team"].astype(str)
    for c in ["pts", "sog"]:
        nhl[c] = pd.to_numeric(nhl[c], errors="coerce")
    nhl["fi"] = nhl["player"].map(lambda s: name_parts(s)[0])
    nhl["ln"] = nhl["player"].map(lambda s: name_parts(s)[1])
    return box_nba, nhl


def load_hist(box_nba, nhl_box):
    h = pd.read_parquet(find_file("hist_alt_panel.parquet"))
    h["date"] = h["date"].astype(str)
    h = h[h["date"] <= MAX_DATE].copy()
    # historical real-vig check on all rows
    fair_eq_ask_all = float((h["fair_yes"] - h["ask_yes"]).abs().lt(1e-6).mean())
    hm = h[h["rung_bucket"] == "main"].copy()
    hm["line"] = pd.to_numeric(hm["line"], errors="coerce")
    hm["actual"] = pd.to_numeric(hm["actual"], errors="coerce")
    hm["y"] = pd.to_numeric(hm["y_yes"], errors="coerce")
    hm = hm[hm["line"].notna() & hm["actual"].notna() & hm["y"].isin([0, 1])].copy()
    half = np.isclose((hm["line"] * 2) % 2, 1)
    dropped_nonhalf = int((~half).sum())
    hm = hm[half].copy()
    consistent = (hm["actual"] > hm["line"]).astype(int) == hm["y"].astype(int)
    mismatch = int((~consistent).sum())
    hm = hm[consistent].copy()
    hm["source"] = "hist"
    hm["sport"] = hm["sport"].astype(str)
    hm["market"] = hm["market"].astype(str)
    hm["pid"] = hm["pid"].astype(str)
    hm["gid"] = hm["gid"].astype(str)
    hm["p_fair"] = pd.to_numeric(hm["fair_yes"], errors="coerce").clip(1e-4, 1 - 1e-4)
    hm["ask_over"] = pd.to_numeric(hm["ask_yes"], errors="coerce")
    hm["ask_under"] = pd.to_numeric(hm["ask_no"], errors="coerce")
    hm["main_flag"] = True
    hm["y_yes"] = hm["y"].astype(float)
    audit = {
        "rows_all_rungs": int(len(h)),
        "rows_main_used": int(len(hm)),
        "date_min": str(hm["date"].min()),
        "date_max": str(hm["date"].max()),
        "seasons": {str(k): int(v) for k, v in hm["season"].astype(str).value_counts().items()},
        "by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in hm.groupby(["sport", "market"]).size().items()},
        "by_sport": {str(k): int(v) for k, v in hm["sport"].value_counts().items()},
        "y_consistency": 1.0,
        "dropped_outcome_mismatch": mismatch,
        "dropped_nonhalf_lines": dropped_nonhalf,
        "fair_eq_ask_rate_all_rungs": fair_eq_ask_all,
        "fair_eq_ask_rate_main": float((hm["p_fair"] - hm["ask_over"]).abs().lt(1e-6).mean()),
        "date_semantics": "slate date from projection_cache derived panel (no UTC[:10] slicing)",
    }
    return hm, audit


def load_f3(box_nba, nhl_box):
    f = pd.read_parquet(find_file("f3_alt_panel.parquet"))
    f["date"] = f["date"].astype(str)
    f = f[f["date"] <= MAX_DATE].copy()
    f["line"] = pd.to_numeric(f["line"], errors="coerce")
    f["y"] = pd.to_numeric(f["y_yes"], errors="coerce")
    f = f[f["line"].notna() & f["y"].isin([0, 1])].copy()
    half = np.isclose((f["line"] * 2) % 2, 1)
    dropped_nonhalf = int((~half).sum())
    f = f[half].copy()
    f["sport"] = f["sport"].astype(str)
    f["market"] = f["market"].astype(str)
    f["gid"] = f["game_id"].astype(str)
    f["team"] = f["team"].astype(str)
    f["nn"] = f["player"].map(norm_name)
    f["fi"] = f["player"].map(lambda s: name_parts(s)[0])
    f["ln"] = f["player"].map(lambda s: name_parts(s)[1])

    # ---- NBA identity + actual via box (gid + normalized name)
    map_nba = box_nba.drop_duplicates(["gid", "nn"])[["gid", "nn", "pid"]]
    box_nba_long = []
    for mk in ["pts", "reb", "ast", "tpm"]:
        t = box_nba[["gid", "pid", mk]].rename(columns={mk: "actual"}).copy()
        t["market"] = mk
        box_nba_long.append(t)
    box_nba_long = pd.concat(box_nba_long, ignore_index=True)

    # ---- NHL identity + actual via box (date+team+first initial+last name)
    key_nhl = nhl_box.drop_duplicates(["date", "team", "fi", "ln"])[
        ["date", "team", "fi", "ln", "pid"]]
    nhl_long = []
    for mk in ["pts", "sog"]:
        t = nhl_box[["pid", "date", mk]].rename(columns={mk: "actual"}).copy()
        t["market"] = mk
        nhl_long.append(t)
    nhl_long = pd.concat(nhl_long, ignore_index=True)

    parts = []
    fn = f[f["sport"] == "NBA"].merge(map_nba, on=["gid", "nn"], how="left")
    fn = fn.merge(box_nba_long, on=["gid", "pid", "market"], how="left")
    parts.append(fn)
    fh = f[f["sport"] == "NHL"].merge(key_nhl, on=["date", "team", "fi", "ln"], how="left")
    fh = fh.merge(nhl_long, on=["pid", "date", "market"], how="left")
    parts.append(fh)
    f3 = pd.concat(parts, ignore_index=True)
    # keep only NBA/NHL (no other sports in panel)
    f3 = f3[f3["sport"].isin(["NBA", "NHL"])].copy()
    n_before = int(len(f3))
    unmatched_pid = int(f3["pid"].isna().sum())
    unmatched_actual = int(f3["actual"].isna().sum())
    f3 = f3[f3["pid"].notna() & f3["actual"].notna()].copy()
    consistent = (f3["actual"] > f3["line"]).astype(int) == f3["y"].astype(int)
    mismatch = int((~consistent).sum())
    f3 = f3[consistent].copy()
    f3["source"] = "f3"
    f3["pid"] = f3["pid"].astype(str)
    f3["p_fair"] = pd.to_numeric(f3.get("mid_yes", f3.get("fair_yes")), errors="coerce").clip(1e-4, 1 - 1e-4)
    f3["ask_over"] = pd.to_numeric(f3["ask_yes"], errors="coerce")
    f3["ask_under"] = pd.to_numeric(f3["ask_no"], errors="coerce")
    f3["main_flag"] = f3["rung_bucket"].astype(str) == "main"
    f3["y_yes"] = f3["y"].astype(float)
    audit = {
        "rows_raw_valid": n_before,
        "rows_used_all_rungs": int(len(f3)),
        "rows_used_main": int(f3["main_flag"].sum()),
        "excluded_unmatched_pid": unmatched_pid,
        "excluded_unmatched_actual": unmatched_actual,
        "excluded_outcome_mismatch": mismatch,
        "dropped_nonhalf_lines": dropped_nonhalf,
        "dates": int(f3["date"].nunique()),
        "date_min": str(f3["date"].min()),
        "date_max": str(f3["date"].max()),
        "games": int(f3["gid"].nunique()),
        "by_sport": {str(k): int(v) for k, v in f3["sport"].value_counts().items()},
        "main_by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in
                                 f3[f3["main_flag"]].groupby(["sport", "market"]).size().items()},
        "date_semantics": "ET slate_date from game_start_utc -> America/New_York (0039 prep); no UTC[:10] slicing",
        "ask_source": "real Kalshi yes/no asks (bid/ask spread <= 0.05 filter from 0039 prep)",
    }
    return f3, audit


# ------------------------------------------------------------------ prior features
FEAT_COLS = [
    "has_prior", "n_prior", "prior_actual", "prior_gap", "prior_nm_low", "prior_nm_high",
    "prior_nm_any", "far15_low", "far15_high", "last2_mean", "last2_gap", "last2_nm_low",
    "last2_nm_high", "last2_nm_any", "both_nm_low", "both_nm_high", "both_nm_any",
    "last3_mean", "last3_std", "last5_mean", "last5_std", "last10_mean", "last10_std",
    "rest_days", "b2b", "games_7d", "over_rate5", "line_gap5",
]


def build_prior_log(hist_main, box_nba, nhl_box):
    rows = []
    # NBA from box scores (all games)
    for mk in ["pts", "reb", "ast", "tpm"]:
        t = box_nba[["pid", "date_et", mk]].rename(columns={"date_et": "date", mk: "actual"}).copy()
        t = t[t["actual"].notna()]
        t["sport"] = "NBA"
        t["market"] = mk
        rows.append(t[["sport", "pid", "market", "date", "actual"]])
    # NFL from hist main rows
    hf = hist_main[hist_main["sport"] == "NFL"][["sport", "pid", "market", "date", "actual"]]
    rows.append(hf)
    # NHL from hist main rows
    hh = hist_main[hist_main["sport"] == "NHL"][["sport", "pid", "market", "date", "actual"]]
    rows.append(hh)
    # NHL 2026-27 from box
    for mk in ["pts", "sog"]:
        t = nhl_box[["pid", "date", mk]].rename(columns={mk: "actual"}).copy()
        t = t[t["actual"].notna()]
        t["sport"] = "NHL"
        t["market"] = mk
        rows.append(t[["sport", "pid", "market", "date", "actual"]])
    logdf = pd.concat(rows, ignore_index=True)
    logdf["date"] = logdf["date"].astype(str)
    logdf = logdf[(logdf["date"] <= MAX_DATE) & logdf["actual"].notna()].copy()
    logdf["pid"] = logdf["pid"].astype(str)
    # agreement check hist NHL vs box on overlap
    overlap = hist_main.merge(
        nhl_box.melt(id_vars=["pid", "date"], value_vars=["pts", "sog"], var_name="market",
                     value_name="box_actual"),
        on=["pid", "date", "market"], how="inner")
    overlap = overlap[overlap["sport"] == "NHL"]
    agree = float((overlap["actual"] == overlap["box_actual"]).mean()) if len(overlap) else None
    # dedupe (sport,pid,market,date) keeping box/nhl last (box appended after hist)
    logdf = logdf.drop_duplicates(["sport", "pid", "market", "date"], keep="last")
    logdf = logdf.sort_values(["sport", "pid", "market", "date"]).reset_index(drop=True)
    log_dict = {}
    for (sport, pid, market), g in logdf.groupby(["sport", "pid", "market"], sort=False):
        dates = g["date"].to_numpy(dtype=object)
        acts = g["actual"].to_numpy(dtype=float)
        days = pd.to_datetime(dates).to_numpy(dtype="datetime64[D]").astype(int)
        log_dict[(sport, pid, market)] = (dates, days, acts)
    return log_dict, {"log_rows": int(len(logdf)), "log_keys": int(len(log_dict)),
                      "nhl_hist_box_overlap_rows": int(len(overlap)),
                      "nhl_hist_box_agree_rate": agree}


def compute_prior_features(df, log_dict):
    n = len(df)
    F = {c: np.full(n, np.nan, dtype=float) for c in FEAT_COLS}
    for c in ["has_prior", "prior_nm_low", "prior_nm_high", "prior_nm_any", "far15_low",
              "far15_high", "last2_nm_low", "last2_nm_high", "last2_nm_any", "both_nm_low",
              "both_nm_high", "both_nm_any", "b2b"]:
        F[c] = np.zeros(n, dtype=float)
    violations = 0
    covered = 0
    row_days_all = pd.to_datetime(df["date"].astype(str)).to_numpy(dtype="datetime64[D]").astype(int)
    for (sport, pid, market), g in df.groupby(["sport", "pid", "market"], sort=False):
        key = (str(sport), str(pid), str(market))
        if key not in log_dict:
            continue
        ld, ld_day, la = log_dict[key]
        idx = g.index.to_numpy()
        dates_s = g["date"].astype(str).to_numpy(dtype=object)
        lines = g["line"].to_numpy(dtype=float)
        pos = np.searchsorted(ld, dates_s, side="left") - 1
        rdays = row_days_all[idx]
        for r in range(len(idx)):
            j = pos[r]
            if j < 0:
                continue
            ridx = idx[r]
            date_i = dates_s[r]
            if ld[j] >= date_i:
                violations += 1
                continue
            covered += 1
            ln = float(lines[r])
            pa = float(la[j])
            F["has_prior"][ridx] = 1.0
            F["n_prior"][ridx] = float(j + 1)
            F["prior_actual"][ridx] = pa
            F["prior_gap"][ridx] = pa - ln
            pl = abs(pa - (ln - 0.5)) < 1e-9
            ph = abs(pa - (ln + 0.5)) < 1e-9
            F["prior_nm_low"][ridx] = 1.0 if pl else 0.0
            F["prior_nm_high"][ridx] = 1.0 if ph else 0.0
            F["prior_nm_any"][ridx] = 1.0 if (pl or ph) else 0.0
            F["far15_low"][ridx] = 1.0 if abs(pa - (ln - 1.5)) < 1e-9 else 0.0
            F["far15_high"][ridx] = 1.0 if abs(pa - (ln + 1.5)) < 1e-9 else 0.0
            l2 = la[max(0, j - 1): j + 1]
            l3 = la[max(0, j - 2): j + 1]
            l5 = la[max(0, j - 4): j + 1]
            l10 = la[max(0, j - 9): j + 1]
            F["last2_mean"][ridx] = float(l2.mean())
            F["last2_gap"][ridx] = float(l2.mean() - ln)
            l2l = bool(np.any(np.abs(l2 - (ln - 0.5)) < 1e-9))
            l2h = bool(np.any(np.abs(l2 - (ln + 0.5)) < 1e-9))
            F["last2_nm_low"][ridx] = 1.0 if l2l else 0.0
            F["last2_nm_high"][ridx] = 1.0 if l2h else 0.0
            F["last2_nm_any"][ridx] = 1.0 if (l2l or l2h) else 0.0
            bl = len(l2) == 2 and bool(np.all(np.abs(l2 - (ln - 0.5)) < 1e-9))
            bh = len(l2) == 2 and bool(np.all(np.abs(l2 - (ln + 0.5)) < 1e-9))
            F["both_nm_low"][ridx] = 1.0 if bl else 0.0
            F["both_nm_high"][ridx] = 1.0 if bh else 0.0
            F["both_nm_any"][ridx] = 1.0 if (bl or bh) else 0.0
            F["last3_mean"][ridx] = float(l3.mean())
            F["last3_std"][ridx] = float(l3.std()) if len(l3) > 1 else np.nan
            F["last5_mean"][ridx] = float(l5.mean())
            F["last5_std"][ridx] = float(l5.std()) if len(l5) > 1 else np.nan
            F["last10_mean"][ridx] = float(l10.mean())
            F["last10_std"][ridx] = float(l10.std()) if len(l10) > 1 else np.nan
            rest = float(rdays[r] - ld_day[j])
            F["rest_days"][ridx] = rest
            F["b2b"][ridx] = 1.0 if rest <= 1 else 0.0
            within = ld_day[: j + 1] >= (rdays[r] - 7)
            F["games_7d"][ridx] = float(within.sum())
            F["over_rate5"][ridx] = float(np.mean(l5 > ln))
            F["line_gap5"][ridx] = float(ln - l5.mean())
    feats = pd.DataFrame(F, index=df.index)
    feats["has_prior"] = feats["has_prior"].astype(float)
    audit = {"legs_total": int(n), "legs_with_prior_log": int(covered),
             "prior_coverage": float(covered / n) if n else None,
             "prior_feature_violations": int(violations)}
    return feats, audit


# ------------------------------------------------------------------ rules / eval
def rule_sides(g, rule):
    n = len(g)
    side = np.full(n, "", dtype=object)
    pl = g["prior_nm_low"].to_numpy(bool)
    ph = g["prior_nm_high"].to_numpy(bool)
    pany = g["prior_nm_any"].to_numpy(bool)
    l2l = g["last2_nm_low"].to_numpy(bool)
    l2h = g["last2_nm_high"].to_numpy(bool)
    bl = g["both_nm_low"].to_numpy(bool)
    bh = g["both_nm_high"].to_numpy(bool)
    f15l = g["far15_low"].to_numpy(bool)
    f15h = g["far15_high"].to_numpy(bool)
    rest = g["rest_days"].to_numpy(float)
    l5 = g["last5_mean"].to_numpy(float)
    line = g["line"].to_numpy(float)

    def inv_mask(low, high, out):
        out[low] = "under"
        out[high] = "over"

    def fade_mask(low, high, out):
        out[low] = "over"
        out[high] = "under"

    if rule == "R1_inv":
        inv_mask(pl, ph, side)
    elif rule == "R1_fade":
        fade_mask(pl, ph, side)
    elif rule == "R2_last2_inv":
        # direction from any near-miss in last 2; if both sides appear, use latest game
        both = l2l & l2h
        l2l2 = l2l & ~l2h
        l2h2 = l2h & ~l2l
        inv_mask(l2l2, l2h2, side)
        side[both] = np.where(pl[both], "under", np.where(ph[both], "over", ""))
    elif rule == "R2_last2_fade":
        both = l2l & l2h
        l2l2 = l2l & ~l2h
        l2h2 = l2h & ~l2l
        fade_mask(l2l2, l2h2, side)
        side[both] = np.where(pl[both], "over", np.where(ph[both], "under", ""))
    elif rule == "R3_both_inv":
        inv_mask(bl, bh, side)
    elif rule == "R3_both_fade":
        fade_mask(bl, bh, side)
    elif rule == "R4_far15_inv":
        inv_mask(f15l, f15h, side)
    elif rule == "R4_far15_fade":
        fade_mask(f15l, f15h, side)
    elif rule == "R5_shortrest_inv":
        m = pany & np.isfinite(rest) & (rest <= 4)
        inv_mask(pl & m, ph & m, side)
    elif rule == "R5_shortrest_fade":
        m = pany & np.isfinite(rest) & (rest <= 4)
        fade_mask(pl & m, ph & m, side)
    elif rule == "R6_meanrevert":
        m1 = pl & np.isfinite(l5) & (l5 > line)
        m2 = ph & np.isfinite(l5) & (l5 < line)
        side[m1] = "over"
        side[m2] = "under"
    elif rule == "R6_momentum":
        m1 = pl & np.isfinite(l5) & (l5 <= line)
        m2 = ph & np.isfinite(l5) & (l5 >= line)
        side[m1] = "under"
        side[m2] = "over"
    elif rule == "R7_b2b_inv":
        m = pany & (g["b2b"].to_numpy(float) == 1)
        inv_mask(pl & m, ph & m, side)
    elif rule == "R7_b2b_fade":
        m = pany & (g["b2b"].to_numpy(float) == 1)
        fade_mask(pl & m, ph & m, side)
    elif rule == "ALWAYS_UNDER":
        side[:] = "under"
    elif rule == "ALWAYS_OVER":
        side[:] = "over"
    return side


def bet_table(g, side):
    n = len(g)
    valid = side != ""
    price = np.full(n, np.nan)
    fair_side = np.full(n, np.nan)
    y_side = np.full(n, np.nan)
    over = side == "over"
    under = side == "under"
    price[over] = g.loc[over, "ask_over"].to_numpy(float)
    price[under] = g.loc[under, "ask_under"].to_numpy(float)
    fair_side[over] = g.loc[over, "p_fair"].to_numpy(float)
    fair_side[under] = 1.0 - g.loc[under, "p_fair"].to_numpy(float)
    y_side[over] = g.loc[over, "y"].to_numpy(float)
    y_side[under] = 1.0 - g.loc[under, "y"].to_numpy(float)
    keep = (valid & np.isfinite(price) & (price >= PRICE_LO) & (price <= PRICE_HI)
            & np.isfinite(fair_side) & np.isfinite(y_side))
    return {
        "side": side[keep], "price": price[keep], "fair_side": fair_side[keep],
        "hit": y_side[keep].astype(float), "gids": g.loc[keep, "gid"].astype(str).to_numpy(),
        "dates": g.loc[keep, "date"].astype(str).to_numpy(),
    }


LEDGER = []


def add_ledger(**kw):
    LEDGER.append(kw)


def evaluate_rule(g, rule, split, scope, variant_type="rule"):
    g = g.reset_index(drop=True)
    side = rule_sides(g, rule)
    bt = bet_table(g, side)
    n = int(len(bt["hit"]))
    if n == 0:
        return None
    hit = bt["hit"]
    price = bt["price"]
    hit_rate = float(hit.mean())
    mean_price = float(price.mean())
    mean_fair = float(bt["fair_side"].mean())
    pre, cap_pre, post, cap_post = oe_roi(hit, price)
    roi_pre = float(pre.sum() / cap_pre.sum())
    roi_post = float(post.sum() / cap_post.sum())
    insufficient = n < MIN_N_BH
    p_val = None
    ci = [None, None]
    p_le0 = None
    n_games = int(pd.Series(bt["gids"]).nunique())
    n_dates = int(pd.Series(bt["dates"]).nunique())
    if not insufficient:
        br = bootstrap_roi_cluster(hit, price, bt["gids"], B=B_BOOT,
                                   seed=SEED + 100 + len(LEDGER))
        p_val = br["p_le0"]
        p_le0 = br["p_le0"]
        ci = br["ci_game"]
    rec = {
        "variant_id": f"{rule}_{split}_{scope}",
        "variant_type": variant_type,
        "family": "prop_near_miss_rule",
        "description": f"player-prop near-miss rule {rule} split={split} scope={scope}",
        "split": split, "scope": scope,
        "n": n, "n_games": n_games, "n_dates": n_dates,
        "hit_rate": hit_rate, "mean_price": mean_price, "mean_fair": mean_fair,
        "roi_pre_fee": roi_pre, "roi_post_fee": roi_post,
        "roi_post_ci95_gid": ci, "p_roi_le0": p_le0,
        "insufficient_n": insufficient,
        "test_type": "hypothesis_test",
        "p_value": p_val,
        "p_type": "one_sided_cluster_roi_le0" if not insufficient else "insufficient_n",
        "note": "real ask price band 0.10-0.90; exact Kalshi taker fee; cluster by game",
    }
    add_ledger(**rec)
    return rec


# ------------------------------------------------------------------ models
NUM_COLS = [
    "fair_logit", "line", "has_prior", "prior_gap", "prior_nm_low", "prior_nm_high",
    "last2_gap", "last2_nm_low", "last2_nm_high", "both_nm_low", "both_nm_high",
    "far15_low", "far15_high", "last3_mean", "last5_mean", "last10_mean",
    "last5_std", "last10_std", "n_prior", "rest_days", "b2b", "games_7d",
    "over_rate5", "line_gap5",
]
CAT_COLS = ["sport_market"]


def make_design(tr, frames, num_cols, cat_cols):
    tr = tr.copy()
    med = {}
    for c in num_cols:
        v = pd.to_numeric(tr[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
        med[c] = float(v.median()) if v.notna().any() else 0.0
    levels = {c: sorted(tr[c].astype(str).unique()) for c in cat_cols}

    def transform(d):
        cols = []
        for c in num_cols:
            v = pd.to_numeric(d[c], errors="coerce").replace([np.inf, -np.inf], np.nan).fillna(med[c])
            cols.append(v.to_numpy(dtype=float))
        for c in cat_cols:
            vals = d[c].astype(str).to_numpy()
            for lv in levels[c]:
                cols.append((vals == lv).astype(float))
        return np.column_stack(cols)

    return transform(tr), [transform(d) for d in frames], med, levels


def fit_models(tr, test_frames, target_col):
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.calibration import CalibratedClassifierCV

    Xtr, Xte_list, med, levels = make_design(tr, test_frames, NUM_COLS, CAT_COLS)
    ytr = tr[target_col].astype(int).to_numpy()
    sc = StandardScaler().fit(Xtr)
    lr = LogisticRegression(max_iter=2000, C=1.0, solver="lbfgs")
    lr.fit(sc.transform(Xtr), ytr)
    p_lr_tr = lr.predict_proba(sc.transform(Xtr))[:, 1]
    p_lr_te = [lr.predict_proba(sc.transform(X))[:, 1] for X in Xte_list]
    hgb = HistGradientBoostingClassifier(max_iter=HGB_ITERS, max_depth=4, learning_rate=0.05,
                                         min_samples_leaf=40, random_state=SEED)
    hgb_cal = CalibratedClassifierCV(hgb, cv=2 if SMOKE else 3, method="sigmoid")
    hgb_cal.fit(Xtr, ytr)
    p_hgb_tr = hgb_cal.predict_proba(Xtr)[:, 1]
    p_hgb_te = [hgb_cal.predict_proba(X)[:, 1] for X in Xte_list]
    return {"glm": p_lr_te, "hgb": p_hgb_te, "glm_train": p_lr_tr,
            "hgb_train": p_hgb_tr, "n_train": len(tr)}


def fit_nm_baseline(tr, test_frames, alpha=20.0):
    gmean = float(tr["near_miss_any"].mean()) if len(tr) else 0.5
    mkt = tr.groupby("market")["near_miss_any"].mean().to_dict()
    mkt_s = {}
    for k, v in mkt.items():
        nk = int((tr["market"] == k).sum())
        mkt_s[str(k)] = float((v * nk + alpha * gmean) / (nk + alpha))
    cell = tr.groupby(["market", "line"])["near_miss_any"].agg(["sum", "size"]).reset_index()
    cell_map = {}
    for _, r in cell.iterrows():
        key = (str(r["market"]), round(float(r["line"]), 1))
        mp = mkt_s.get(str(r["market"]), gmean)
        cell_map[key] = float((r["sum"] + alpha * mp) / (r["size"] + alpha))
    out = []
    for te in test_frames:
        arr = np.empty(len(te), dtype=float)
        mks = te["market"].astype(str).to_numpy()
        lns = te["line"].to_numpy(float)
        for i in range(len(te)):
            key = (mks[i], round(float(lns[i]), 1))
            arr[i] = cell_map.get(key, mkt_s.get(mks[i], gmean))
        out.append(arr)
    return out, {"global_mean": gmean, "market_smoothed": mkt_s, "n_cells": len(cell_map)}


def fit_glm_simple(tr, test_frames, num_cols, cat_cols):
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    Xtr, Xte_list, med, levels = make_design(tr, test_frames, num_cols, cat_cols)
    ytr = tr["y"].astype(int).to_numpy()
    sc = StandardScaler().fit(Xtr)
    lr = LogisticRegression(max_iter=2000, C=1.0, solver="lbfgs")
    lr.fit(sc.transform(Xtr), ytr)
    return [lr.predict_proba(sc.transform(X))[:, 1] for X in Xte_list]


# ------------------------------------------------------------------ main
def main():
    log("loading box data")
    box_nba, nhl_box = build_box_data()
    log(f"box NBA rows={len(box_nba)} dates={box_nba.date_et.min()}..{box_nba.date_et.max()} "
        f"| NHL rows={len(nhl_box)} dates={nhl_box.date.min()}..{nhl_box.date.max()}")
    log("loading hist + F3")
    hist_main, hist_audit = load_hist(box_nba, nhl_box)
    f3_all, f3_audit = load_f3(box_nba, nhl_box)
    log(f"hist main={len(hist_main)} | f3 all={len(f3_all)} main={int(f3_all.main_flag.sum())}")

    log("building prior player-game log")
    log_dict, log_audit = build_prior_log(hist_main, box_nba, nhl_box)
    log(f"prior log rows={log_audit['log_rows']} keys={log_audit['log_keys']} "
        f"nhl_hist_box_agree={log_audit['nhl_hist_box_agree_rate']}")

    # common columns
    common = ["source", "sport", "market", "gid", "pid", "date", "season", "line", "actual",
              "y", "main_flag", "p_fair", "ask_over", "ask_under", "player", "ticker"]
    for c in common:
        if c not in hist_main.columns:
            hist_main[c] = np.nan
        if c not in f3_all.columns:
            f3_all[c] = np.nan
    hist_main["season"] = hist_main["season"].astype(str)
    f3_all["season"] = f3_all["season"].astype(str)
    hist_main["player"] = hist_main["player"].astype(str)
    f3_all["player"] = f3_all["player"].astype(str)
    hist_main["ticker"] = ""
    f3_all["ticker"] = f3_all["ticker"].astype(str)
    legs = pd.concat([hist_main[common], f3_all[common]], ignore_index=True)
    legs["date"] = legs["date"].astype(str)
    legs["gid"] = legs["gid"].astype(str)
    legs["pid"] = legs["pid"].astype(str)
    legs["market"] = legs["market"].astype(str)
    legs["sport"] = legs["sport"].astype(str)
    legs["source"] = legs["source"].astype(str)
    legs["main_flag"] = legs["main_flag"].astype(bool)
    legs["sport_market"] = legs["sport"] + "_" + legs["market"]
    legs["fair_logit"] = logit(legs["p_fair"].to_numpy(float))
    legs["near_miss_any"] = (np.abs(legs["actual"].to_numpy(float)
                                     - legs["line"].to_numpy(float)) == 0.5).astype(float)

    log("computing strictly-prior features")
    feats, causal_audit = compute_prior_features(legs, log_dict)
    legs = pd.concat([legs, feats], axis=1)
    log(f"prior coverage={causal_audit['prior_coverage']:.3f} "
        f"violations={causal_audit['prior_feature_violations']}")

    if SMOKE:
        # keep chronological structure, reduce rows for quick logic test
        rng = np.random.default_rng(SEED)
        keep_idx = []
        for (src, season), gg in legs.groupby(["source", "season"], sort=False):
            idx = gg.index.to_numpy()
            if len(idx) > 2500:
                idx = rng.choice(idx, size=2500, replace=False)
            keep_idx.extend(idx.tolist())
        legs = legs.sort_index().loc[sorted(keep_idx)].reset_index(drop=True)
        log(f"SMOKE subset legs={len(legs)}")

    hist_all = legs[legs["source"] == "hist"].copy()
    f3_main = legs[(legs["source"] == "f3") & legs["main_flag"]].copy()
    f3_allrows = legs[legs["source"] == "f3"].copy()
    seasons = ["2023-24", "2024-25", "2025-26"]
    hist_by_season = {s: hist_all[hist_all["season"] == s].copy() for s in seasons}
    f1_train = hist_all[hist_all["season"] == "2023-24"].copy()
    f1_test = hist_by_season["2024-25"]
    f2_train = hist_all[hist_all["season"].isin(["2023-24", "2024-25"])].copy()
    f2_test = hist_by_season["2025-26"]
    f3_train = hist_all[hist_all["date"] <= "2026-11-30"].copy()
    hist_oos = pd.concat([f1_test, f2_test], ignore_index=True)

    # fold checks
    def fold_check(tr, te_list):
        tr_g = set(tr["gid"].astype(str))
        te_g = set().union(*[set(t["gid"].astype(str)) for t in te_list])
        tr_max = str(tr["date"].max())
        te_min = min(str(t["date"].min()) for t in te_list)
        return {"n_train": int(len(tr)), "train_max_date": tr_max,
                "test_min_date": te_min, "chronological_ok": bool(tr_max < te_min),
                "train_gids": len(tr_g), "test_gids": len(te_g),
                "gid_overlap": int(len(tr_g & te_g))}

    fold_audit = {
        "F1": fold_check(f1_train, [f1_test]),
        "F2": fold_check(f2_train, [f2_test]),
        "F3": fold_check(f3_train, [f3_main, f3_allrows]),
    }

    # ------------------------------------------------------------------ near-miss diagnostics
    def nm_block(d):
        n = len(d)
        if n == 0:
            return {"n": 0}
        y = d["y"].to_numpy(float)
        actual = d["actual"].to_numpy(float)
        line = d["line"].to_numpy(float)
        margin = actual - line
        nm = np.isclose(np.abs(margin), 0.5)
        nm_over = (y == 0) & np.isclose(margin, -0.5)
        nm_under = (y == 1) & np.isclose(margin, 0.5)
        n_over_loss = int((y == 0).sum())
        n_under_loss = int((y == 1).sum())
        inv_price = np.concatenate([
            d.loc[nm_over, "ask_under"].to_numpy(float),
            d.loc[nm_under, "ask_over"].to_numpy(float),
        ])
        inv_price = inv_price[np.isfinite(inv_price) & (inv_price > 0.01) & (inv_price < 0.99)]
        inv = None
        if len(inv_price) > 0:
            pre, cap_pre, post, cap_post = oe_roi(np.ones(len(inv_price)), inv_price)
            inv = {
                "n": int(len(inv_price)), "hit_rate": 1.0,
                "mean_price": float(inv_price.mean()),
                "roi_pre_fee": float(pre.sum() / cap_pre.sum()),
                "roi_post_fee": float(post.sum() / cap_post.sum()),
            }
        return {
            "n": int(n), "n_games": int(d["gid"].nunique()), "n_dates": int(d["date"].nunique()),
            "near_miss_any_n": int(nm.sum()), "near_miss_any_share": float(nm.mean()),
            "nm_over_loss_n": int(nm_over.sum()), "nm_over_loss_share_of_all": float(nm_over.mean()),
            "nm_under_loss_n": int(nm_under.sum()), "nm_under_loss_share_of_all": float(nm_under.mean()),
            "over_loss_n": n_over_loss, "under_loss_n": n_under_loss,
            "over_loss_near_miss_share": float(nm_over.sum() / n_over_loss) if n_over_loss else None,
            "under_loss_near_miss_share": float(nm_under.sum() / n_under_loss) if n_under_loss else None,
            "inverse_conditional_near_miss_n": int(len(inv_price)),
            "inverse_conditional_near_miss": inv,
        }

    diag_splits = [
        ("hist_all", hist_all),
        ("hist_2023-24", hist_by_season["2023-24"]),
        ("hist_2024-25", hist_by_season["2024-25"]),
        ("hist_2025-26", hist_by_season["2025-26"]),
        ("hist_oos", hist_oos),
        ("f3_main", f3_main),
        ("f3_all", f3_allrows),
    ]
    nm_diag = {}
    diag_rows = []
    for name, d in diag_splits:
        blk = nm_block(d)
        nm_diag[name] = blk
        diag_rows.append({"split": name, "scope": "ALL", **{k: v for k, v in blk.items()
                                                              if not isinstance(v, dict)}})
        add_ledger(variant_id=f"nm_diag_{name}", variant_type="diagnostic",
                   family="near_miss_diagnostic", description=f"near-miss diagnostics {name}",
                   split=name, scope="ALL", n=blk.get("n", 0), n_games=blk.get("n_games"),
                   n_dates=blk.get("n_dates"), hit_rate=blk.get("near_miss_any_share"),
                   mean_price=None, mean_fair=None, roi_pre_fee=None, roi_post_fee=None,
                   p_value=None, p_type="diagnostic", insufficient_n=False,
                   test_type="diagnostic",
                   note=f"over_loss_nm={blk.get('over_loss_near_miss_share')} "
                        f"under_loss_nm={blk.get('under_loss_near_miss_share')} "
                        f"inv_roi_post={(blk.get('inverse_conditional_near_miss') or {}).get('roi_post_fee')}")
    nm_diag_by_sport = {}
    for name, d in [("hist_all", hist_all), ("hist_oos", hist_oos),
                    ("f3_main", f3_main), ("f3_all", f3_allrows)]:
        nm_diag_by_sport[name] = {}
        for sp in sorted(d["sport"].unique()):
            dd = d[d["sport"] == sp]
            blk = nm_block(dd)
            nm_diag_by_sport[name][sp] = blk
            diag_rows.append({"split": name, "scope": sp, **{k: v for k, v in blk.items()
                                                              if not isinstance(v, dict)}})
    nm_diag_by_market = {}
    for name, d in [("hist_all", hist_all), ("f3_main", f3_main)]:
        nm_diag_by_market[name] = {}
        for mk in sorted(d["market"].unique()):
            blk = nm_block(d[d["market"] == mk])
            nm_diag_by_market[name][mk] = blk
    log(f"near-miss diagnostics done; hist_all share={nm_diag['hist_all']['near_miss_any_share']:.4f} "
        f"f3_main share={nm_diag['f3_main']['near_miss_any_share']:.4f}")

    # ------------------------------------------------------------------ rule evaluation
    RULES = [
        "R1_inv", "R1_fade", "R2_last2_inv", "R2_last2_fade", "R3_both_inv",
        "R3_both_fade", "R4_far15_inv", "R4_far15_fade", "R5_shortrest_inv",
        "R5_shortrest_fade", "R6_meanrevert", "R6_momentum", "R7_b2b_inv",
        "R7_b2b_fade", "ALWAYS_UNDER", "ALWAYS_OVER",
    ]
    eval_splits = [
        ("hist_all", hist_all), ("F1", f1_test), ("F2", f2_test), ("hist_oos", hist_oos),
        ("F3_main", f3_main), ("F3_all", f3_allrows),
    ]
    rule_records = []
    for split_name, sdf in eval_splits:
        scopes = [("ALL", sdf)] + [(sp, sdf[sdf["sport"] == sp]) for sp in
                                   sorted(sdf["sport"].unique())]
        for scope, d in scopes:
            if len(d) == 0:
                continue
            for rule in RULES:
                rec = evaluate_rule(d, rule, split_name, scope)
                if rec is not None:
                    rule_records.append(rec)
    log(f"rule cells evaluated={len(rule_records)}")

    # walk-forward direction variants (choose direction from hist_oos ROI, apply to F3_main)
    wf_records = []
    hist_oos_map = {(r["variant_id"]): r for r in rule_records if r["split"] == "hist_oos" and r["scope"] == "ALL"}
    for base_rule, opp_rule in [("R1_inv", "R1_fade"), ("R1_fade", "R1_inv"),
                                ("R2_last2_inv", "R2_last2_fade"),
                                ("R3_both_inv", "R3_both_fade")]:
        key = f"{base_rule}_hist_oos_ALL"
        if key not in hist_oos_map:
            continue
        roi_hist = hist_oos_map[key].get("roi_post_fee")
        chosen = base_rule if (roi_hist is not None and roi_hist > 0) else opp_rule
        rec = evaluate_rule(f3_main, chosen, "F3_main", "ALL", variant_type="wf_rule")
        if rec is not None:
            rec["variant_id"] = f"wf_{base_rule}_dir_from_hist_oos"
            rec["description"] = (f"walk-forward direction: hist_oos {base_rule} roi={roi_hist:.4f} "
                                  f"-> apply {chosen} on F3_main")
            rec["note"] = f"direction_chosen={chosen}; hist_oos_roi={roi_hist}"
            # update last ledger row variant_id/description/note
            LEDGER[-1].update({"variant_id": rec["variant_id"],
                               "variant_type": "wf_rule",
                               "description": rec["description"], "note": rec["note"]})
            rule_records.append(rec)
            wf_records.append(rec)
    log(f"wf direction variants={len(wf_records)}")

    # ------------------------------------------------------------------ models
    model_records = []
    calibration_rows = []
    model_frames = {}
    for fold_name, tr, test_frames, frame_names in [
        ("F1", f1_train, [f1_test], ["F1"]),
        ("F2", f2_train, [f2_test], ["F2"]),
        ("F3", f3_train, [f3_main, f3_allrows], ["F3_main", "F3_all"]),
    ]:
        tr = tr.copy()
        tfs = [t.copy() for t in test_frames]
        m_over = fit_models(tr, tfs, "y")
        m_nm = fit_models(tr, tfs, "near_miss_any")
        p_base_nm_list, base_meta = fit_nm_baseline(tr, tfs)
        thr_nm_glm = float(np.quantile(m_nm["glm_train"], 0.90)) if len(m_nm["glm_train"]) else None
        thr_nm_hgb = float(np.quantile(m_nm["hgb_train"], 0.90)) if len(m_nm["hgb_train"]) else None
        for j, (tf, fname) in enumerate(zip(tfs, frame_names)):
            tf["p_over_glm"] = m_over["glm"][j]
            tf["p_over_hgb"] = m_over["hgb"][j]
            tf["p_nm_glm"] = m_nm["glm"][j]
            tf["p_nm_hgb"] = m_nm["hgb"][j]
            tf["p_base_nm"] = p_base_nm_list[j]
            tf["fold"] = fname
            model_frames[fname] = tf
            y = tf["y"].to_numpy(float)
            nm = tf["near_miss_any"].to_numpy(float)
            gid = tf["gid"].to_numpy()
            fair = tf["p_fair"].to_numpy(float)
            # calibration baselines + models
            for target_name, yv, base_p in [("side_hit_over", y, fair),
                                            ("near_miss_any", nm, tf["p_base_nm"].to_numpy(float))]:
                sources = [("market_fair" if target_name == "side_hit_over" else "market_line_base", base_p)]
                if target_name == "side_hit_over":
                    sources.append(("market_ask", tf["ask_over"].to_numpy(float)))
                sources += [("model_glm", tf["p_over_glm"].to_numpy(float) if target_name == "side_hit_over" else tf["p_nm_glm"].to_numpy(float)),
                            ("model_hgb", tf["p_over_hgb"].to_numpy(float) if target_name == "side_hit_over" else tf["p_nm_hgb"].to_numpy(float))]
                for src, p_pred in sources:
                    cs = calibration_stats(p_pred, yv)
                    if cs is not None:
                        calibration_rows.append({
                            "fold": fname, "scope": "POOLED", "target": target_name,
                            "prob_source": src, "n": cs["n"], "mean_pred": cs["mean_pred"],
                            "hit_rate": cs["hit_rate"], "brier": cs["brier"],
                            "log_loss": cs["log_loss"], "ece_10bin": cs["ece_10bin"],
                            "cal_intercept": cs["cal_intercept"], "cal_slope": cs["cal_slope"],
                            "auc": cs["auc"], "note": "",
                        })
                for mname, p_pred in [("glm", tf["p_over_glm"].to_numpy(float) if target_name == "side_hit_over" else tf["p_nm_glm"].to_numpy(float)),
                                      ("hgb", tf["p_over_hgb"].to_numpy(float) if target_name == "side_hit_over" else tf["p_nm_hgb"].to_numpy(float))]:
                    cs = calibration_stats(p_pred, yv)
                    brier_base = float(np.mean((base_p - yv) ** 2))
                    brier_model = float(np.mean((p_pred - yv) ** 2))
                    dBrier = brier_model - brier_base
                    diff = (p_pred - yv) ** 2 - (base_p - yv) ** 2
                    br = boot_mean_diff_cluster(diff, gid, B=B_BOOT, seed=SEED + 301 + len(model_records))
                    skill = (1.0 - brier_model / brier_base) if brier_base > 0 else None
                    rec = {
                        "variant_id": f"model_{mname}_{target_name}_{fname}_POOLED",
                        "variant_type": "model", "family": f"prop_near_miss_model_{target_name}",
                        "description": f"walk-forward {mname} {target_name} fold={fname} pooled",
                        "split": fname, "scope": "POOLED",
                        "n": int(len(tf)), "n_games": int(tf["gid"].nunique()),
                        "n_dates": int(tf["date"].nunique()),
                        "hit_rate": float(yv.mean()) if target_name == "side_hit_over" else None,
                        "mean_price": None, "mean_fair": None,
                        "roi_pre_fee": None, "roi_post_fee": None,
                        "brier": brier_model, "brier_base": brier_base, "dbrier": dBrier,
                        "brier_skill_vs_base": skill,
                        "ece_10bin": cs["ece_10bin"] if cs else None,
                        "cal_slope": cs["cal_slope"] if cs else None,
                        "p_value": br["p_two"], "p_type": "two_sided_cluster_dbrier",
                        "insufficient_n": len(tf) < MIN_N_BH,
                        "test_type": "hypothesis_test",
                        "note": f"baseline={'market_fair' if target_name == 'side_hit_over' else 'smoothed_market_line'}",
                    }
                    add_ledger(**rec)
                    model_records.append(rec)

        # by-sport models on F3_main only
        if fold_name == "F3":
            for sp in ["NBA", "NHL"]:
                tr_sp = tr[tr["sport"] == sp].copy()
                te_sp = f3_main[f3_main["sport"] == sp].copy()
                if len(tr_sp) < 50 or len(te_sp) < 10:
                    continue
                m_over_sp = fit_models(tr_sp, [te_sp], "y")
                m_nm_sp = fit_models(tr_sp, [te_sp], "near_miss_any")
                p_base_nm_sp, _ = fit_nm_baseline(tr_sp, [te_sp])
                te_sp["p_over_glm"] = m_over_sp["glm"][0]
                te_sp["p_over_hgb"] = m_over_sp["hgb"][0]
                te_sp["p_nm_glm"] = m_nm_sp["glm"][0]
                te_sp["p_nm_hgb"] = m_nm_sp["hgb"][0]
                te_sp["p_base_nm"] = p_base_nm_sp[0]
                y = te_sp["y"].to_numpy(float)
                nm = te_sp["near_miss_any"].to_numpy(float)
                fair = te_sp["p_fair"].to_numpy(float)
                gid = te_sp["gid"].to_numpy()
                for target_name, yv, base_p in [("side_hit_over", y, fair),
                                                ("near_miss_any", nm, te_sp["p_base_nm"].to_numpy(float))]:
                    for mname, p_pred in [("glm", te_sp["p_over_glm"].to_numpy(float) if target_name == "side_hit_over" else te_sp["p_nm_glm"].to_numpy(float)),
                                          ("hgb", te_sp["p_over_hgb"].to_numpy(float) if target_name == "side_hit_over" else te_sp["p_nm_hgb"].to_numpy(float))]:
                        cs = calibration_stats(p_pred, yv)
                        brier_base = float(np.mean((base_p - yv) ** 2))
                        brier_model = float(np.mean((p_pred - yv) ** 2))
                        dBrier = brier_model - brier_base
                        diff = (p_pred - yv) ** 2 - (base_p - yv) ** 2
                        br = boot_mean_diff_cluster(diff, gid, B=B_BOOT, seed=SEED + 701 + len(model_records))
                        rec = {
                            "variant_id": f"model_{mname}_{target_name}_F3_main_{sp}",
                            "variant_type": "model",
                            "family": f"prop_near_miss_model_{target_name}",
                            "description": f"walk-forward {mname} {target_name} F3_main sport={sp}",
                            "split": "F3_main", "scope": sp,
                            "n": int(len(te_sp)), "n_games": int(te_sp["gid"].nunique()),
                            "n_dates": int(te_sp["date"].nunique()),
                            "hit_rate": float(yv.mean()) if target_name == "side_hit_over" else None,
                            "mean_price": None, "mean_fair": None,
                            "roi_pre_fee": None, "roi_post_fee": None,
                            "brier": brier_model, "brier_base": brier_base, "dbrier": dBrier,
                            "brier_skill_vs_base": (1.0 - brier_model / brier_base) if brier_base > 0 else None,
                            "ece_10bin": cs["ece_10bin"] if cs else None,
                            "cal_slope": cs["cal_slope"] if cs else None,
                            "p_value": br["p_two"], "p_type": "two_sided_cluster_dbrier",
                            "insufficient_n": len(te_sp) < MIN_N_BH,
                            "test_type": "hypothesis_test",
                            "note": f"by-sport model; baseline={'market_fair' if target_name == 'side_hit_over' else 'smoothed_market_line'}",
                        }
                        add_ledger(**rec)
                        model_records.append(rec)
        log(f"fold {fold_name} models done (model_rows={len(model_records)})")

    # ------------------------------------------------------------------ feature residual tests
    feat_records = []
    cand_feats = ["prior_nm_any", "prior_gap", "last2_gap", "last2_nm_any", "both_nm_any",
                  "far15_low", "far15_high", "last5_mean", "last5_std", "rest_days",
                  "over_rate5", "line_gap5"]
    base_num = ["fair_logit", "line", "has_prior"]
    for fold_name, tr, te in [("F1", f1_train, f1_test), ("F2", f2_train, f2_test),
                              ("F3_main", f3_train, f3_main)]:
        tr = tr.copy()
        te = te.copy()
        p_base = fit_glm_simple(tr, [te], base_num, CAT_COLS)[0]
        y = te["y"].to_numpy(float)
        gid = te["gid"].to_numpy()
        brier_base = float(np.mean((p_base - y) ** 2))
        for cf in cand_feats:
            p_full = fit_glm_simple(tr, [te], base_num + [cf], CAT_COLS)[0]
            brier_full = float(np.mean((p_full - y) ** 2))
            dBrier = brier_full - brier_base
            diff = (p_full - y) ** 2 - (p_base - y) ** 2
            br = boot_mean_diff_cluster(diff, gid, B=B_BOOT, seed=SEED + 1201 + len(feat_records))
            rec = {
                "variant_id": f"feat_{cf}_{fold_name}",
                "variant_type": "feature_residual",
                "family": "prop_near_miss_feature",
                "description": f"GLM base+{cf} vs base on {fold_name}",
                "split": fold_name, "scope": "POOLED",
                "n": int(len(te)), "n_games": int(te["gid"].nunique()),
                "n_dates": int(te["date"].nunique()),
                "hit_rate": None, "mean_price": None, "mean_fair": None,
                "roi_pre_fee": None, "roi_post_fee": None,
                "brier": brier_full, "brier_base": brier_base, "dbrier": dBrier,
                "p_value": br["p_two"], "p_type": "two_sided_cluster_dbrier",
                "insufficient_n": len(te) < MIN_N_BH,
                "test_type": "hypothesis_test",
                "note": "negative dBrier = feature improves Brier",
            }
            add_ledger(**rec)
            feat_records.append(rec)
    log(f"feature residual rows={len(feat_records)}")

    # ------------------------------------------------------------------ model-edge strategy variants (F3_main, HGB+GLM)
    edge_records = []
    tf = model_frames["F3_main"].copy().reset_index(drop=True)
    for mname in ["glm", "hgb"]:
        p_over = tf[f"p_over_{mname}"].to_numpy(float)
        fair = tf["p_fair"].to_numpy(float)
        gap = p_over - fair
        for th in [0.02, 0.05]:
            for direction in ["follow", "fade"]:
                side = np.full(len(tf), "", dtype=object)
                if direction == "follow":
                    side[gap > th] = "over"
                    side[gap < -th] = "under"
                else:
                    side[gap > th] = "under"
                    side[gap < -th] = "over"
                bt = bet_table(tf, side)
                n = len(bt["hit"])
                if n == 0:
                    continue
                hit = bt["hit"]
                price = bt["price"]
                pre, cap_pre, post, cap_post = oe_roi(hit, price)
                roi_pre = float(pre.sum() / cap_pre.sum())
                roi_post = float(post.sum() / cap_post.sum())
                insufficient = n < MIN_N_BH
                p_val = None
                ci = [None, None]
                if not insufficient:
                    br = bootstrap_roi_cluster(hit, price, bt["gids"], B=B_BOOT,
                                               seed=SEED + 1501 + len(edge_records))
                    p_val = br["p_le0"]
                    ci = br["ci_game"]
                rec = {
                    "variant_id": f"model_edge_{mname}_{direction}_th{int(th*100)}_{'F3_main'}",
                    "variant_type": "model_edge", "family": "prop_near_miss_model_edge",
                    "description": f"F3_main model {mname} {direction} edge threshold {th:.2f}",
                    "split": "F3_main", "scope": "ALL",
                    "n": int(n), "n_games": int(pd.Series(bt["gids"]).nunique()),
                    "n_dates": int(pd.Series(bt["dates"]).nunique()),
                    "hit_rate": float(hit.mean()), "mean_price": float(price.mean()),
                    "mean_fair": float(bt["fair_side"].mean()),
                    "roi_pre_fee": roi_pre, "roi_post_fee": roi_post,
                    "roi_post_ci95_gid": ci,
                    "p_value": p_val, "p_type": "one_sided_cluster_roi_le0" if not insufficient else "insufficient_n",
                    "insufficient_n": insufficient, "test_type": "hypothesis_test",
                    "note": "model-selected side vs real Kalshi ask; price band 0.10-0.90",
                }
                add_ledger(**rec)
                edge_records.append(rec)
    log(f"model-edge rows={len(edge_records)}")

    # ------------------------------------------------------------------ canonical OOS slices
    oos_parts = []
    for frame_name, split_name in [("F1", "F1"), ("F2", "F2"), ("F3_main", "F3_main")]:
        d = model_frames[frame_name].copy()
        d["split"] = split_name
        oos_parts.append(d)
    oos = pd.concat(oos_parts, ignore_index=True)
    # ensure columns present
    for c in ["prior_nm_low", "prior_nm_high", "last2_nm_low", "last2_nm_high", "both_nm_low",
              "both_nm_high", "far15_low", "far15_high"]:
        if c not in oos.columns:
            oos[c] = 0.0

    def build_canonical(rules_list, fname):
        parts = []
        for split_name in ["F1", "F2", "F3_main"]:
            dd = oos[oos["split"] == split_name].copy().reset_index(drop=True)
            if len(dd) == 0:
                continue
            side = np.full(len(dd), "", dtype=object)
            for rule in rules_list:
                s = rule_sides(dd, rule)
                m = side == ""
                side[m & (s != "")] = s[m & (s != "")]
            bt = bet_table(dd, side)
            # build side-level frame on kept rows
            keep = (side != "")
            price = np.where(side == "over", dd["ask_over"].to_numpy(float),
                             dd["ask_under"].to_numpy(float))
            fair = np.where(side == "over", dd["p_fair"].to_numpy(float),
                            1.0 - dd["p_fair"].to_numpy(float))
            yside = np.where(side == "over", dd["y"].to_numpy(float),
                             1.0 - dd["y"].to_numpy(float))
            p_hgb = np.where(side == "over", dd["p_over_hgb"].to_numpy(float),
                             1.0 - dd["p_over_hgb"].to_numpy(float))
            p_glm = np.where(side == "over", dd["p_over_glm"].to_numpy(float),
                             1.0 - dd["p_over_glm"].to_numpy(float))
            ok = (keep & np.isfinite(price) & (price >= PRICE_LO) & (price <= PRICE_HI)
                  & np.isfinite(yside) & np.isfinite(p_hgb) & np.isfinite(p_glm))
            out = pd.DataFrame({
                "date": dd.loc[ok, "date"].astype(str).to_numpy(),
                "outcome": yside[ok].astype(int),
                "p_market": price[ok].astype(float),
                "p_model": p_hgb[ok].astype(float),
                "p_model_glm": p_glm[ok].astype(float),
                "p_fair_side": fair[ok].astype(float),
                "gid": dd.loc[ok, "gid"].astype(str).to_numpy(),
                "pid": dd.loc[ok, "pid"].astype(str).to_numpy(),
                "sport": dd.loc[ok, "sport"].astype(str).to_numpy(),
                "market": dd.loc[ok, "market"].astype(str).to_numpy(),
                "line": dd.loc[ok, "line"].to_numpy(float),
                "side": side[ok],
                "split": split_name,
                "source": dd.loc[ok, "source"].astype(str).to_numpy(),
                "season": dd.loc[ok, "season"].astype(str).to_numpy(),
            })
            parts.append(out)
        if not parts:
            return None
        out = pd.concat(parts, ignore_index=True)
        out = out.drop_duplicates(["gid", "pid", "market", "line"], keep="first").reset_index(drop=True)
        out.to_parquet(OUT / fname, index=False)
        return out

    def canon_metrics(out, pcol, label):
        y = out["outcome"].to_numpy(float)
        pm = out["p_market"].to_numpy(float)
        pp = out[pcol].to_numpy(float)
        gid = out["gid"].to_numpy()
        cs = calibration_stats(pp, y)
        b_model = float(np.mean((pp - y) ** 2))
        b_mkt = float(np.mean((pm - y) ** 2))
        pre, cap_pre, post, cap_post = oe_roi(y, pm)
        br = bootstrap_roi_cluster(y, pm, gid, B=B_BOOT, seed=SEED + 601)
        return {
            "label": label, "n": int(len(out)), "hit_rate": float(y.mean()),
            "brier": b_model, "brier_model": b_model, "brier_market": b_mkt,
            "brier_skill_vs_market": float(1.0 - b_model / b_mkt) if b_mkt > 0 else None,
            "log_loss": cs["log_loss"], "ece_10bin": cs["ece_10bin"],
            "cal_intercept": cs["cal_intercept"], "cal_slope": cs["cal_slope"],
            "roi_pre_fee": float(pre.sum() / cap_pre.sum()),
            "roi_post_fee": float(post.sum() / cap_post.sum()),
            "roi_post_ci95_gid": br["ci_game"], "p_roi_le0": br["p_le0"],
            "dates": int(out["date"].nunique()), "n_games": int(out["gid"].nunique()),
        }

    canon_slice = build_canonical(["R1_inv"], "oos_canonical_r1inv_rows.parquet")
    ext_slice = build_canonical(["R1_inv", "R2_last2_inv", "R3_both_inv", "R4_far15_inv"],
                                "oos_canonical_extended_inverse_rows.parquet")
    canon_summary = None
    ext_summary = None
    if canon_slice is not None and len(canon_slice) > 0:
        canon_summary = {
            "n": int(len(canon_slice)),
            "description": "OOS F1(2024-25)+F2(2025-26)+F3_main(Dec-2026) rows where R1_inv fires "
                           "(prior game stat at today's line -/+0.5 -> inverse side), real ask, price 0.10-0.90",
            "hgb": canon_metrics(canon_slice, "p_model", "hgb"),
            "glm": canon_metrics(canon_slice, "p_model_glm", "glm"),
            "raw_rule": canon_metrics(canon_slice, "p_fair_side", "raw_rule"),
            "brier_fair_side": float(np.mean((canon_slice["p_fair_side"].to_numpy(float)
                                              - canon_slice["outcome"].to_numpy(float)) ** 2)),
            "by_sport": {sp: int(v) for sp, v in canon_slice["sport"].value_counts().items()},
            "by_split": {sp: int(v) for sp, v in canon_slice["split"].value_counts().items()},
        }
        for lab, pc in [("hgb", "p_model"), ("glm", "p_model_glm"), ("raw_rule", "p_fair_side")]:
            m = canon_summary[lab]
            add_ledger(variant_id=f"canonical_r1inv_{lab}", variant_type="canonical",
                       family="prop_near_miss_canonical",
                       description=f"canonical OOS R1_inv slice ({lab})",
                       split="OOS_F1F2F3", scope="ALL",
                       n=m["n"], n_games=m["n_games"], n_dates=m["dates"],
                       hit_rate=m["hit_rate"], mean_price=None, mean_fair=None,
                       roi_pre_fee=m["roi_pre_fee"], roi_post_fee=m["roi_post_fee"],
                       brier=m["brier"], brier_base=m["brier_market"],
                       dbrier=m["brier"] - m["brier_market"],
                       p_value=m["p_roi_le0"], p_type="one_sided_cluster_roi_le0",
                       insufficient_n=m["n"] < MIN_N_BH, test_type="hypothesis_test",
                       note=f"canonical R1_inv {lab}; brier_skill_vs_market={m['brier_skill_vs_market']}")
        log(f"canonical R1_inv n={len(canon_slice)} dates={canon_slice['date'].nunique()} "
            f"roi_post(hgb)={canon_summary['hgb']['roi_post_fee']:.4f}")
    if ext_slice is not None and len(ext_slice) > 0:
        ext_summary = {
            "n": int(len(ext_slice)),
            "description": "OOS F1+F2+F3_main union of R1_inv, R2_last2_inv, R3_both_inv, R4_far15_inv inverse rules, "
                           "one bet per leg, real ask, price 0.10-0.90",
            "hgb": canon_metrics(ext_slice, "p_model", "hgb"),
            "glm": canon_metrics(ext_slice, "p_model_glm", "glm"),
            "raw_rule": canon_metrics(ext_slice, "p_fair_side", "raw_rule"),
            "brier_fair_side": float(np.mean((ext_slice["p_fair_side"].to_numpy(float)
                                              - ext_slice["outcome"].to_numpy(float)) ** 2)),
            "by_sport": {sp: int(v) for sp, v in ext_slice["sport"].value_counts().items()},
            "by_split": {sp: int(v) for sp, v in ext_slice["split"].value_counts().items()},
        }
        for lab, pc in [("hgb", "p_model"), ("glm", "p_model_glm"), ("raw_rule", "p_fair_side")]:
            m = ext_summary[lab]
            add_ledger(variant_id=f"canonical_extended_{lab}", variant_type="canonical",
                       family="prop_near_miss_canonical",
                       description=f"canonical OOS extended inverse slice ({lab})",
                       split="OOS_F1F2F3", scope="ALL",
                       n=m["n"], n_games=m["n_games"], n_dates=m["dates"],
                       hit_rate=m["hit_rate"], mean_price=None, mean_fair=None,
                       roi_pre_fee=m["roi_pre_fee"], roi_post_fee=m["roi_post_fee"],
                       brier=m["brier"], brier_base=m["brier_market"],
                       dbrier=m["brier"] - m["brier_market"],
                       p_value=m["p_roi_le0"], p_type="one_sided_cluster_roi_le0",
                       insufficient_n=m["n"] < MIN_N_BH, test_type="hypothesis_test",
                       note=f"canonical extended {lab}; brier_skill_vs_market={m['brier_skill_vs_market']}")
        log(f"canonical extended n={len(ext_slice)} dates={ext_slice['date'].nunique()} "
            f"roi_post(hgb)={ext_summary['hgb']['roi_post_fee']:.4f}")

    # ------------------------------------------------------------------ ledger finalize
    led = pd.DataFrame(LEDGER)
    led["p_value"] = pd.to_numeric(led.get("p_value"), errors="coerce")
    is_test = led["test_type"] == "hypothesis_test"
    led["p_for_bh"] = np.where(is_test, led["p_value"], np.nan)
    insuff = led.get("insufficient_n", False)
    if isinstance(insuff, pd.Series):
        led.loc[is_test & led["p_for_bh"].isna() & insuff.astype(bool), "p_for_bh"] = 1.0
    q_bh_g = np.full(len(led), np.nan)
    q_holm_g = np.full(len(led), np.nan)
    mask_g = led["p_for_bh"].notna().to_numpy()
    if mask_g.any():
        q_bh_g[mask_g] = bh_adjust(led.loc[mask_g, "p_for_bh"].to_numpy(float))
        q_holm_g[mask_g] = holm_adjust(led.loc[mask_g, "p_for_bh"].to_numpy(float))
    led["q_bh_global"] = q_bh_g
    led["q_holm_global"] = q_holm_g
    q_bh_f = np.full(len(led), np.nan)
    q_holm_f = np.full(len(led), np.nan)
    for fam, g in led.groupby("family"):
        mm = g["p_for_bh"].notna().to_numpy()
        if mm.any():
            idx = g.index[mm]
            q_bh_f[idx] = bh_adjust(g.loc[mm, "p_for_bh"].to_numpy(float))
            q_holm_f[idx] = holm_adjust(g.loc[mm, "p_for_bh"].to_numpy(float))
    led["q_bh_family"] = q_bh_f
    led["q_holm_family"] = q_holm_f
    cols = ["variant_id", "variant_type", "family", "description", "split", "scope", "n",
            "n_games", "n_dates", "hit_rate", "mean_price", "mean_fair", "roi_pre_fee",
            "roi_post_fee", "brier", "brier_base", "dbrier", "p_value", "p_type",
            "p_for_bh", "q_bh_global", "q_holm_global", "q_bh_family", "q_holm_family",
            "insufficient_n", "test_type", "note"]
    for c in cols:
        if c not in led.columns:
            led[c] = np.nan
    led = led[cols]
    for c in ["n", "n_games", "n_dates"]:
        led[c] = pd.to_numeric(led[c], errors="coerce").astype("Int64")
    led.to_csv(OUT / "multiple_testing_ledger.csv", index=False)
    pd.DataFrame(calibration_rows).to_csv(OUT / "calibration_summary.csv", index=False)
    pd.DataFrame(diag_rows).to_csv(OUT / "near_miss_diagnostics.csv", index=False)

    test_led = led[led["test_type"] == "hypothesis_test"]
    diag_led = led[led["test_type"] == "diagnostic"]
    qtest = pd.to_numeric(test_led["q_bh_global"], errors="coerce")
    families = {fam: {"rows": int(len(g)),
                      "hypothesis_tests": int((g["test_type"] == "hypothesis_test").sum())}
                for fam, g in led.groupby("family")}
    pos = test_led[(pd.to_numeric(test_led["roi_post_fee"], errors="coerce") > 0)]
    pos_sig = pos[pd.to_numeric(pos["q_bh_global"], errors="coerce") <= 0.05]
    mt = {
        "n_ledger_rows": int(len(led)),
        "n_hypothesis_tests": int(len(test_led)),
        "n_diagnostic_rows": int(len(diag_led)),
        "n_insufficient_cells": int(test_led["insufficient_n"].astype(bool).sum()),
        "families": families,
        "global_bh_q_le_005": int((qtest <= 0.05).sum()),
        "global_holm_q_le_005": int((pd.to_numeric(test_led["q_holm_global"], errors="coerce") <= 0.05).sum()),
        "min_global_bh_q": float(qtest.min()) if len(test_led) else None,
        "positive_roi_rows": int(len(pos)),
        "positive_roi_rows_bh_sig": int(len(pos_sig)),
        "best_positive_roi_q": float(pd.to_numeric(pos["q_bh_global"], errors="coerce").min()) if len(pos) else None,
    }

    top_variants = sorted(
        [r for r in rule_records if r.get("n", 0) >= MIN_N_BH],
        key=lambda x: x.get("roi_post_fee", -9), reverse=True)[:20]

    leakage = {
        "data_cutoff_et": MAX_DATE,
        "hist_date_range": [hist_audit["date_min"], hist_audit["date_max"]],
        "f3_date_range": [f3_audit["date_min"], f3_audit["date_max"]],
        "f3_dates_from_et_conversion": f3_audit["date_semantics"],
        "hist_date_semantics": hist_audit["date_semantics"],
        "folds": fold_audit,
        "prior_feature_logic": "strictly earlier ET date via searchsorted(side='left')-1 per (sport,pid,market); same-date and future games excluded",
        "prior_feature_violations": causal_audit["prior_feature_violations"],
        "y_consistency_hist": hist_audit["y_consistency"],
        "f3_outcome_checks": {
            "unmatched_pid": f3_audit["excluded_unmatched_pid"],
            "unmatched_actual": f3_audit["excluded_unmatched_actual"],
            "outcome_mismatch_excluded": f3_audit["excluded_outcome_mismatch"],
        },
        "nhl_hist_box_agree": log_audit["nhl_hist_box_agree_rate"],
        "no_synthetic_ask": {
            "hist_fair_eq_ask_rate": hist_audit["fair_eq_ask_rate_all_rungs"],
            "hist_main_fair_eq_ask_rate": hist_audit["fair_eq_ask_rate_main"],
            "f3_source": "real Kalshi yes/no bids/asks (mid_yes used only as fair baseline)",
            "translated_main_fair_used": False,
            "fs_parlay_legs_used": False,
        },
        "no_maker_roi_claim": True,
        "taker_only": True,
        "no_sqlite_opened": True,
        "multiple_testing_correction": "global BH-FDR and Holm across all finite hypothesis p-values; diagnostics excluded",
        "disclaimer": "near-miss inverse conditional returns are post-game selected diagnostics, not tradable edge",
    }

    results = {
        "study_id": "FBQ-FS-20261229-1803-0134",
        "family": "other_research",
        "focus_sport": "ALL",
        "objective": "Cross-sport (NBA/NFL/NHL) player-prop near-miss line inversion and inverse-side walk-forward test",
        "generated_pt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "data_cutoff_et": MAX_DATE,
        "new_variants_proposed_and_tested": {
            "rules": "16 near-miss follow/fade rules x 6 splits x up to 4 sport scopes (prior game, last2, both last2, +/-1.5, short-rest, mean-reversion/momentum, B2B, always-over/under baselines)",
            "directions": "inverse of near-miss losing side AND fade of it (both directions)",
            "models": "GLM + HistGradientBoosting walk-forward (F1/F2/F3, pooled + F3 by-sport) for P(over) and P(near-miss)",
            "feature_residuals": "12 candidate features added to GLM base on F1/F2/F3_main",
            "model_edge_rules": "F3_main GLM/HGB follow/fade thresholds 2c/5c (real Kalshi asks)",
            "walk_forward_gates": "4 direction-selection variants learned from hist_oos ROI applied to F3_main",
            "canonical_oos": "R1_inv and extended inverse union canonical slices (HGB/GLM/raw)",
        },
        "sample": {
            "hist_main_used": len(hist_main),
            "hist_by_sport": hist_audit["by_sport"],
            "hist_by_sport_market": hist_audit["by_sport_market"],
            "f3_all_rungs_used": len(f3_all),
            "f3_main_used": int(f3_main.__len__()),
            "f3_by_sport": f3_audit["by_sport"],
            "f3_main_by_sport_market": f3_audit["main_by_sport_market"],
            "prior_log": log_audit,
            "prior_features": causal_audit,
            "hist_audit": hist_audit,
            "f3_audit": f3_audit,
        },
        "fold_checks": fold_audit,
        "near_miss_diagnostics": {
            "splits": nm_diag,
            "by_sport": nm_diag_by_sport,
            "by_market": nm_diag_by_market,
        },
        "rule_top_positive": top_variants,
        "rule_count": len(rule_records),
        "model_records": model_records,
        "feature_residual_records": feat_records,
        "model_edge_records": edge_records,
        "wf_rule_records": wf_records,
        "canonical_oos_slice": canon_summary,
        "canonical_extended_slice": ext_summary,
        "multiple_testing": mt,
        "calibration_f3_main": [r for r in calibration_rows if r["fold"] == "F3_main" and r["scope"] == "POOLED"],
        "leakage_checks": leakage,
        "paths": {
            "ledger": str(OUT / "multiple_testing_ledger.csv"),
            "calibration": str(OUT / "calibration_summary.csv"),
            "diagnostics": str(OUT / "near_miss_diagnostics.csv"),
            "canonical_preds": str(OUT / "oos_canonical_r1inv_rows.parquet"),
            "canonical_extended_preds": str(OUT / "oos_canonical_extended_inverse_rows.parquet"),
        },
    }
    with open(OUT / "results.json", "w") as fh:
        json.dump(clean(results), fh, indent=2)
    with open(OUT / "leakage_checks.json", "w") as fh:
        json.dump(clean(leakage), fh, indent=2)

    log(f"results written; ledger={len(led)} rows; hypothesis_tests={len(test_led)}; "
        f"bh_sig={mt['global_bh_q_le_005']} pos_sig={mt['positive_roi_rows_bh_sig']}")
    print("\n=== NEAR-MISS DIAGNOSTICS ===")
    for k in ["hist_all", "hist_oos", "f3_main", "f3_all"]:
        b = nm_diag[k]
        inv = b.get("inverse_conditional_near_miss") or {}
        print(k, "n", b.get("n"), "nm_share", round(b.get("near_miss_any_share", 0), 4),
              "over_loss_nm", round(b.get("over_loss_near_miss_share") or 0, 4),
              "under_loss_nm", round(b.get("under_loss_near_miss_share") or 0, 4),
              "inv_roi_post", round(inv.get("roi_post_fee") or 0, 4))
    print("\n=== MODEL F3_main (pooled) ===")
    for r in model_records:
        if r["split"] == "F3_main" and r["scope"] == "POOLED":
            print(r["variant_id"], "n", r["n"], "brier", round(r["brier"], 5),
                  "base", round(r["brier_base"], 5), "dB", round(r["dbrier"], 6),
                  "p", round(r["p_value"], 4) if r["p_value"] is not None else None)
    print("\n=== TOP RULE CELLS (n>=30, sorted by ROI post) ===")
    for r in top_variants[:12]:
        print(r["variant_id"], "n", r["n"], "hit", round(r["hit_rate"], 4),
              "price", round(r["mean_price"], 4), "roi_post", round(r["roi_post_fee"], 4),
              "p", round(r["p_value"], 4) if r["p_value"] is not None else None,
              "q", round(float(led.loc[led["variant_id"] == r["variant_id"], "q_bh_global"].iloc[0]), 4))
    print("\n=== CANONICAL ===")
    if canon_summary:
        print(json.dumps(clean(canon_summary), indent=2)[:1800])
    log("done")


if __name__ == "__main__":
    main()
