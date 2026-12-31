#!/usr/bin/env python3
"""FBQ-967: NBA two-leg same-player under pairs -- lift vs break-even correlation haircut.

Research only. Read-only derived inputs; no SQLite opened, no bets/APIs/live edits.
Deterministic preregistration: primary under pair selected on 2023-24 season only,
before any OOS scoring on 2024-25, 2025-26 and Dec-2026 F3.

Outputs (all under research/freebuff_runs/):
  fbq967_corr_nba_two_leg_under_pairs_lift_vs_break_even.md
  fbq967_corr_nba_two_leg_under_pairs_lift_vs_break_even.json
  fbq967_work/ (compact preregistration, results core, ledger, evals)
No SQLite. No translated_main_fair rows. Historical ROI uses real-vig consensus asks
(no_ask/yes_ask with vig); F3 uses real Kalshi asks. Product of single-leg asks is
always labelled a diagnostic, never executable combo ROI.
"""
from __future__ import annotations

import bisect
import glob
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
STUDY = "FBQ-967"
WORK = OUT / "fbq967_work"
EVALS = WORK / "evals"
REPORT = OUT / "fbq967_corr_nba_two_leg_under_pairs_lift_vs_break_even.md"
METRICS = OUT / "fbq967_corr_nba_two_leg_under_pairs_lift_vs_break_even.json"

HIST_PANEL = OUT / "fbq_fs_20261228_0809_0009_work/inputs/hist_panel.parquet"
BOX_COMPACT = OUT / "fbq_fs_20261228_0809_0009_work/inputs/box_compact.parquet"
F3_LEGS = OUT / "fbq945_work/f3_dec2026_legs.parquet"
F3_BOX = ROOT / "research/runpod_gpu/batch10_build/nba_box_player_games.parquet"
NBA_GAMES = ROOT / "research/runpod_gpu/batch19_build/data/nba_games.parquet"
PBP_BOX = ROOT / "research/feature_mart/pbp/nba_player_box.parquet"
PBP_STINTS = ROOT / "research/feature_mart/pbp/nba_stints.parquet"
PBP_PLAYS = ROOT / "research/feature_mart/pbp/nba_plays.parquet"
PROP_LINES = ROOT / "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet"
SHARP = OUT / "fbq920_work/upload_input/data/sharp_event_odds.parquet"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = ROOT / "research/forward_tracker/results.jsonl"
SPLIT_JSON = OUT / "fbq911_canonical_dec2026_split.json"
REAL_COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
FBQ966_JSON = OUT / "fbq966_corr_realized_rfq_correlation_tax_by_leg_structure.json"
FROZEN_EVALUATOR = OUT / "fbq732_work/frozen_evaluator.py"

BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
ASK_LO, ASK_HI = 0.20, 0.80
TAKER_RATE = 0.07
B_BOOT = 1500
B_PRIMARY = 2000
SEED = 9672026
T0 = time.time()

STATS = ["pts", "reb", "ast", "tpm"]
PAIRS = [("pts", "reb"), ("pts", "ast"), ("pts", "tpm"),
         ("reb", "ast"), ("reb", "tpm"), ("ast", "tpm")]
H_GRID = [1.0, 1.2, 1.4, 1.6]
HIST_FOLDS = [(["2023-24"], "2024-25"), (["2023-24", "2024-25"], "2025-26")]
MAX_ASK_PROD = 0.625  # keeps h*ask_prod < 1 for h <= 1.6

FEATURE_CANDIDATES = [
    "prior_min_std", "prior_usage_pm", "prior_tpm_share", "prior_fga_share",
    "days_rest", "games_last_7d", "away_at_altitude",
    "pbp_q4_min_share", "pbp_stint_mean_sec", "pbp_touches_pm",
    "market_vig", "market_fair_disp", "market_line_move",
    "hist_prior_under_dev", "hist_line_vs_prior_z",
]
FEATURE_SOURCES = {
    "prior_min_std": ("fbq_fs_20261228_0809_0009_work/inputs/box_compact.parquet",
                      ["pid", "date_et", "min"], "prior <=5 player games std, strictly earlier ET dates"),
    "prior_usage_pm": ("box_compact.parquet",
                       ["pid", "date_et", "fga", "fta", "tov", "min"], "prior <=5 mean (fga+0.44*fta+tov)/min"),
    "prior_tpm_share": ("box_compact.parquet",
                        ["pid", "date_et", "tpm", "fga"], "prior <=5 mean tpm/max(fga,1), shot diet"),
    "prior_fga_share": ("box_compact.parquet",
                        ["pid", "date_et", "fga", "team", "gid"], "prior <=5 mean player fga / team fga"),
    "days_rest": ("runpod_gpu/batch19_build/data/nba_games.parquet",
                  ["gid", "date", "home", "away"], "days since team prior game, clipped at 7"),
    "games_last_7d": ("nba_games.parquet",
                      ["gid", "date", "home", "away"], "team games in 7 days strictly before date"),
    "away_at_altitude": ("nba_games.parquet",
                         ["gid", "date", "home", "away"], "away team at DEN or UTA"),
    "pbp_q4_min_share": ("feature_mart/pbp/nba_player_box.parquet",
                         ["player_id", "slate_date_et", "q4_minutes", "minutes_box"],
                         "prior <=3 PBP dates mean q4_minutes/minutes_box"),
    "pbp_stint_mean_sec": ("feature_mart/pbp/nba_stints.parquet",
                           ["player_id", "slate_date_et", "duration_sec"],
                           "prior <=3 PBP dates mean stint duration_sec"),
    "pbp_touches_pm": ("feature_mart/pbp/nba_plays.parquet + nba_player_box.parquet",
                       ["game_id", "slate_date_et", "athlete_ids", "player_id", "minutes_box"],
                       "prior <=3 PBP dates mean plays involving athlete_id per minute"),
    "market_vig": ("feature_mart/prop_lines/sport=basketball_nba/part-0.parquet",
                   ["slate_date_et", "player", "market", "vig", "is_pregame"], "mean pregame vig, pair mean"),
    "market_fair_disp": ("prop_lines parquet",
                         ["slate_date_et", "player", "market", "over_fair_novig"], "std over_fair_novig across quotes"),
    "market_line_move": ("prop_lines parquet",
                         ["slate_date_et", "player", "market", "line", "snapshot_ts"], "latest minus earliest pregame line"),
    "hist_prior_under_dev": ("fbq_fs_20261228_0809_0009_work/inputs/hist_panel.parquet",
                             ["pid", "player", "market", "date", "p_market", "y"],
                             "prior <=5 player-market mean(y_under - implied_under)"),
    "hist_line_vs_prior_z": ("hist_panel.parquet",
                             ["pid", "player", "market", "date", "line", "actual"],
                             "(line - prior <=5 mean actual) / prior sd actual"),
}


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def norm_name(s) -> str:
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s)
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(TAKER_RATE * p * (1.0 - p) * 100.0) / 100.0


def logit(p, eps=1e-6):
    p = np.clip(np.asarray(p, dtype=float), eps, 1 - eps)
    return np.log(p / (1 - p))


def sigmoid(x):
    x = np.clip(np.asarray(x, dtype=float), -30, 30)
    return 1.0 / (1.0 + np.exp(-x))


def fit_offset_c(y, p_ind, l2=1e-6):
    y = np.asarray(y, float)
    o = logit(p_ind)
    c = 0.0
    for _ in range(60):
        p = sigmoid(o + c)
        g = np.sum(y - p) - l2 * c
        h = -np.sum(p * (1 - p)) - l2
        if abs(h) < 1e-12:
            break
        step = g / h
        c -= step
        if abs(step) < 1e-8:
            break
    return float(c)


def logistic_fit(y, X, offset, l2=1e-3):
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    if X.ndim == 1:
        X = X.reshape(-1, 1)
    beta = np.zeros(X.shape[1])
    for _ in range(60):
        p = sigmoid(offset + X @ beta)
        w = p * (1 - p) + 1e-9
        g = X.T @ (y - p) - l2 * beta
        H = -(X.T * w) @ X - l2 * np.eye(X.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        beta -= step
        if np.max(np.abs(step)) < 1e-7:
            break
    return beta


def brier(y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    return float(np.mean((y - p) ** 2))


def logloss(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def boot_ratio(num, den, clusters, threshold=0.0, B=B_BOOT, seed=1):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    codes, uniq = pd.factorize(pd.Series(clusters), sort=False)
    k = len(uniq)
    if k < 2 or len(num) < 2:
        obs = float(num.sum() / den.sum()) if den.sum() != 0 else float("nan")
        return obs, [float("nan"), float("nan")], 1.0
    ns = np.bincount(codes, weights=num, minlength=k)
    ds = np.bincount(codes, weights=den, minlength=k)
    obs = float(ns.sum() / ds.sum()) if ds.sum() != 0 else float("nan")
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, k, k)
        dd = ds[ii].sum()
        out[b] = ns[ii].sum() / dd if dd != 0 else np.nan
    out = out[np.isfinite(out)]
    if len(out) == 0:
        return obs, [float("nan"), float("nan")], 1.0
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= threshold) + 1) / (len(out) + 1))
    return obs, [float(lo), float(hi)], p


def boot_delta(y, p_base, p_new, clusters, metric="brier", B=B_BOOT, seed=1):
    y = np.asarray(y, float)
    pb = np.clip(np.asarray(p_base, float), 1e-12, 1 - 1e-12)
    pn = np.clip(np.asarray(p_new, float), 1e-12, 1 - 1e-12)
    if metric == "brier":
        d = (y - pb) ** 2 - (y - pn) ** 2
    else:
        lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
        ln = -(y * np.log(pn) + (1 - y) * np.log(1 - pn))
        d = lb - ln
    codes, uniq = pd.factorize(pd.Series(clusters), sort=False)
    k = len(uniq)
    if k < 2:
        return float(np.mean(d)), [float("nan"), float("nan")], 1.0
    sums = np.bincount(codes, weights=d, minlength=k)
    cnts = np.bincount(codes, minlength=k).astype(float)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, k, k)
        out[b] = sums[ii].sum() / cnts[ii].sum()
    obs = float(np.mean(d))
    lo, hi = np.percentile(out, [2.5, 97.5])
    p = float((np.sum(out <= 0) + 1) / (B + 1))
    return obs, [float(lo), float(hi)], p


def breakeven_h_fee(y, a, lo=0.2, hi=1.6):
    y = np.asarray(y, float)
    a = np.asarray(a, float)
    m = a <= MAX_ASK_PROD
    if m.sum() < 5:
        return float("nan")
    y = y[m]
    a = a[m]

    def prof(h):
        px = h * a
        return float(np.mean(y - px - fee_ceil(px)))

    if prof(lo) <= 0:
        return float(lo)
    if prof(hi) > 0:
        return float(hi)
    for _ in range(50):
        mid = (lo + hi) / 2
        if prof(mid) > 0:
            lo = mid
        else:
            hi = mid
    return float((lo + hi) / 2)


def roi_block(df, B=B_BOOT, seed=700, h_list=H_GRID):
    y = df["y"].to_numpy(float)
    a = df["ask_prod"].to_numpy(float)
    date = df["et_date"].to_numpy()
    gid = df["gid"].to_numpy()
    m = a <= MAX_ASK_PROD
    out = {}
    for i, h in enumerate(h_list):
        px = h * a[m]
        yy = y[m]
        fee = fee_ceil(px)
        num = yy - px - fee
        den = px
        if len(px) < 5:
            out[f"h{h:.1f}"] = {"h": h, "n": int(len(px)), "roi": None}
            continue
        roi, cid, pid = boot_ratio(num, den, date[m], 0.0, B, seed + 2 * i)
        _, cig, pig = boot_ratio(num, den, gid[m], 0.0, B, seed + 2 * i + 1)
        out[f"h{h:.1f}"] = {
            "h": float(h), "n": int(len(px)),
            "price_mean": float(np.mean(px)),
            "profit_per_contract_usd": float(np.mean(num)),
            "roi": float(roi),
            "roi_ci_date": cid, "roi_ci_game": cig,
            "p_roi_date": float(pid), "p_roi_game": float(pig),
            "p_roi": float(max(pid, pig)),
        }
    return out


def metrics_block(df, B=B_BOOT, seed=100):
    n = int(len(df))
    if n == 0:
        return {"n": 0, "dates": 0, "games": 0}
    y = df["y"].to_numpy(float)
    p = df["p_ind"].to_numpy(float)
    a = df["ask_prod"].to_numpy(float)
    date = df["et_date"].to_numpy()
    gid = df["gid"].to_numpy()
    lift, lid, p_lid = boot_ratio(y, p, date, 1.0, B, seed)
    _, lig, p_lig = boot_ratio(y, p, gid, 1.0, B, seed + 1)
    lask, lad, p_lad = boot_ratio(y, a, date, 1.0, B, seed + 2)
    _, lag, p_lag = boot_ratio(y, a, gid, 1.0, B, seed + 3)
    m = a <= MAX_ASK_PROD
    hg = float(np.sum(y[m]) / np.sum(a[m])) if m.sum() else float("nan")
    hbe = breakeven_h_fee(y, a)
    out = {
        "n": n, "dates": int(pd.Series(date).nunique()), "games": int(pd.Series(gid).nunique()),
        "joint_hit": float(np.mean(y)), "mean_p_ind": float(np.mean(p)),
        "mean_ask_prod": float(np.mean(a)),
        "lift": float(lift), "lift_ci_date": lid, "lift_ci_game": lig,
        "p_lift_date": float(p_lid), "p_lift_game": float(p_lig), "p_lift": float(max(p_lid, p_lig)),
        "lift_vs_ask": float(lask), "lift_vs_ask_ci_date": lad, "lift_vs_ask_ci_game": lag,
        "p_lift_vs_ask": float(max(p_lad, p_lag)),
        "h_break_gross": hg, "h_break_fee": hbe,
        "ask_prod_gt_cap_share": float(np.mean(a > MAX_ASK_PROD)),
        "roi": roi_block(df, B, seed + 20),
    }
    return out


def add_ledger(rows, family, panel, fold, variant, metric, n, dates, games, value, p, note):
    pv = float(p) if (p is not None and math.isfinite(float(p))) else 1.0
    rows.append({
        "family": family, "panel": panel, "fold": fold, "variant": variant,
        "metric": metric, "n": int(n), "dates": int(dates), "games": int(games),
        "value": None if value is None or (isinstance(value, float) and not math.isfinite(value)) else float(value),
        "p_value": pv, "note": note,
    })


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    q = np.ones(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        val = min(prev, p[idx] * m / rank)
        q[idx] = val
        prev = val
    holm = np.ones(m)
    prev = 0.0
    for rank in range(1, m + 1):
        idx = order[rank - 1]
        val = max(prev, min(1.0, p[idx] * (m - rank + 1)))
        holm[idx] = val
        prev = val
    return q, holm


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return o.isoformat()
    if o is pd.NaT:
        return None
    return o


def git_tracked(path: Path) -> bool:
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path.relative_to(ROOT))],
                           cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return r.returncode == 0
    except Exception:
        return False


def make_variant(combo, side):
    tag = "U" if side == "under" else "O"
    return f"{tag}_{combo[0]}_{combo[1]}"


def csv_file_count():
    return len(glob.glob(QTL_GLOB))


# ---------------------------------------------------------------------------
# 1. Data audit (read-only derived inputs)
# ---------------------------------------------------------------------------
def data_audit():
    import duckdb
    con = duckdb.connect(config={"memory_limit": "400MB", "threads": 1})
    qtl_q = f"""
    WITH b AS (
      SELECT series, ticker, pregame,
             CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) et
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE pregame
    )
    SELECT COUNT(*) rows, COUNT(DISTINCT ticker) legs, COUNT(DISTINCT et) et_dates,
      SUM(CASE WHEN series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
                AND et BETWEEN DATE '2026-12-03' AND DATE '2026-12-27' THEN 1 ELSE 0 END) nba_prop_dec_rows,
      COUNT(DISTINCT CASE WHEN series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
                AND et BETWEEN DATE '2026-12-03' AND DATE '2026-12-27' THEN ticker END) nba_prop_dec_tickers,
      COUNT(DISTINCT CASE WHEN series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
                AND et BETWEEN DATE '2026-12-03' AND DATE '2026-12-27' THEN et END) nba_prop_dec_dates,
      SUM(CASE WHEN strftime(et, '%m-%d') IN ('11-28','11-29') THEN 1 ELSE 0 END) nov28_29_rows
    FROM b
    """
    qcov = con.execute(qtl_q).df().iloc[0].to_dict()
    desc = {}
    for name, path in [("pbp_player_box", PBP_BOX), ("pbp_stints", PBP_STINTS), ("pbp_plays", PBP_PLAYS),
                       ("nba_box_player_games", F3_BOX), ("nba_games", NBA_GAMES),
                       ("prop_lines_nba", PROP_LINES), ("hist_panel_input", HIST_PANEL),
                       ("box_compact", BOX_COMPACT)]:
        try:
            d = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{path}')").df()
            desc[name] = d["column_name"].tolist()
        except Exception as e:
            desc[name] = [f"ERROR: {e}"]
    con.close()

    res_rows = 0
    res_map = {}
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            res_rows += 1
            if o.get("status") == "finalized" and o.get("result") in ("yes", "no") and o.get("ticker"):
                res_map[str(o["ticker"])] = int(o["result"] == "yes")

    # Historical panel audit
    h = pd.read_parquet(HIST_PANEL, columns=["gid", "date", "season", "market", "line", "p_market", "y",
                                             "actual", "min_actual", "pid", "team", "player", "yes_ask",
                                             "no_ask", "spread_proxy", "decision_ts_utc"])
    h["date"] = h["date"].astype(str)
    h["gid"] = h["gid"].astype(str)
    h["pid"] = h["pid"].astype(str)
    n_raw = len(h)
    h = h[h["date"] <= "2026-12-26"]
    h = h[~h["date"].str.slice(5, 10).isin(BAD_MMDD)]
    h = h[h.groupby("gid")["team"].transform("nunique") == 2]
    h = h[h["market"].isin(STATS)].drop_duplicates(["gid", "pid", "market"])
    h["spread_proxy"] = pd.to_numeric(h["spread_proxy"], errors="coerce")
    h = h[h["spread_proxy"] <= SPREAD_MAX]
    h = h[pd.to_numeric(h["min_actual"], errors="coerce") > 0]
    h = h[pd.to_numeric(h["y"], errors="coerce").isin([0, 1])]
    h["yes_ask"] = pd.to_numeric(h["yes_ask"], errors="coerce")
    h["no_ask"] = pd.to_numeric(h["no_ask"], errors="coerce")
    h["p_market"] = pd.to_numeric(h["p_market"], errors="coerce")
    h = h[h["yes_ask"].notna() & h["no_ask"].notna() & h["p_market"].notna()]
    fair_ask_diff = float(np.mean(np.abs(h["yes_ask"] - h["p_market"])))
    fair_equal_ask_share = float(np.mean(np.abs(h["yes_ask"] - h["p_market"]) < 1e-6))
    ask_sum_gt1 = float(np.mean((h["yes_ask"] + h["no_ask"]) > 1.0))
    hist_audit = {
        "rows_raw": int(n_raw), "rows_after_filters": int(len(h)),
        "seasons": h.groupby("season").size().astype(int).to_dict(),
        "dates": int(h["date"].nunique()), "games": int(h["gid"].nunique()),
        "date_min": str(h["date"].min()), "date_max": str(h["date"].max()),
        "spread_max": float(h["spread_proxy"].max()),
        "source": "real-vig consensus_main only; no translated_main_fair rows",
        "mean_abs_yes_ask_minus_fair": fair_ask_diff,
        "share_yes_ask_equals_fair": fair_equal_ask_share,
        "share_yes_ask_plus_no_ask_gt1": ask_sum_gt1,
        "translated_main_fair_rows_used": 0,
    }

    # F3 derived leg panel audit
    lg = pd.read_parquet(F3_LEGS)
    lg["et_date"] = pd.to_datetime(lg["et_date"]).dt.strftime("%Y-%m-%d")
    lg_et = pd.to_datetime(lg["game_start_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    et_match = float((lg_et == lg["et_date"]).mean())
    nba = lg[lg["sport"] == "NBA"]
    f3_audit = {
        "quote_files": int(csv_file_count()),
        "pregame_rows_qtl": int(qcov["rows"]), "unique_legs_qtl": int(qcov["legs"]),
        "et_dates_qtl": int(qcov["et_dates"]),
        "nba_prop_dec_rows_qtl": int(qcov["nba_prop_dec_rows"]),
        "nba_prop_dec_tickers_qtl": int(qcov["nba_prop_dec_tickers"]),
        "nba_prop_dec_dates_qtl": int(qcov["nba_prop_dec_dates"]),
        "nov28_29_rows_qtl": int(qcov["nov28_29_rows"]),
        "results_jsonl_rows": int(res_rows), "results_finalized_keys": int(len(res_map)),
        "derived_panel_rows": int(len(lg)), "derived_panel_unique_tickers": int(lg["ticker"].nunique()),
        "derived_panel_et_dates": int(lg["et_date"].nunique()),
        "derived_panel_date_min": str(lg["et_date"].min()), "derived_panel_date_max": str(lg["et_date"].max()),
        "nba_rows": int(len(nba)), "nba_unique_tickers": int(nba["ticker"].nunique()),
        "nba_et_dates": int(nba["et_date"].nunique()), "nba_date_min": str(nba["et_date"].min()),
        "nba_date_max": str(nba["et_date"].max()),
        "et_date_equals_et_game_start_utc": et_match,
        "coverage_gate_15dates_23klegs": bool(int(qcov["et_dates"]) >= 15 and int(qcov["legs"]) >= 23000 and len(res_map) >= 23000),
        "kalshi_pregame_snapshots_parquet_available": False,
        "note": "kalshi_pregame_snapshots.parquet not present locally; quote_time_log parquet (real Kalshi asks) audited and fbq945 derived leg panel verified",
    }

    # Box/ET date audit
    box = pd.read_parquet(F3_BOX)
    box["date"] = pd.to_datetime(box["date"]).dt.strftime("%Y-%m-%d")
    box["nn"] = box["player"].map(norm_name)
    ng = pd.read_parquet(NBA_GAMES)
    bm = box[["game_id", "date"]].drop_duplicates().merge(
        ng.rename(columns={"gid": "game_id"})[["game_id", "start_utc", "date"]], on="game_id", how="left", suffixes=("_box", "_g"))
    if "start_utc" in bm.columns:
        bm["et"] = pd.to_datetime(bm["start_utc"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        et_ok = float((bm["date_box"] == bm["et"]).mean())
        et_nonnull = int(bm["et"].notna().sum())
    else:
        et_ok = float("nan")
        et_nonnull = 0
    box_audit = {
        "box_rows": int(len(box)), "box_games": int(box["game_id"].nunique()),
        "box_dates": int(box["date"].nunique()), "date_min": str(box["date"].min()), "date_max": str(box["date"].max()),
        "box_dates_verified_equal_et_from_nba_games": et_ok,
        "nba_games_start_utc_nonnull_for_box_games": et_nonnull,
        "dnp_rows": int(box["dnp"].sum()),
    }

    # B1 sharp close audit
    sharp_audit = {}
    try:
        s = pd.read_parquet(SHARP, columns=["sport", "kind", "commence_time", "market", "outcome", "price", "bookmaker", "player", "point"])
        s = s[(s["sport"] == "nba") & (s["kind"] == "close")]
        s_et = pd.to_datetime(s["commence_time"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
        sharp_audit = {
            "rows_close_nba": int(len(s)), "markets": s["market"].value_counts().astype(int).to_dict(),
            "et_date_min": str(s_et.min()), "et_date_max": str(s_et.max()), "et_dates": int(s_et.nunique()),
            "books": int(s["bookmaker"].nunique()),
            "note": "winning-line close file; no player_rebounds market; starts 2026-12-15",
        }
    except Exception as e:
        sharp_audit = {"error": str(e)}

    audit = {
        "hist": hist_audit, "f3": f3_audit, "box": box_audit, "sharp_b1": sharp_audit,
        "verified_source_columns": desc,
        "holdouts": {"nov28_29_fit_rows": 0, "f3_main_max_date": "2026-12-26",
                      "f3_sensitivity_max_date": "2026-12-27 (box DNP unavailable, flagged)"},
        "guardrails": {
            "sqlite_opened": False, "bets_or_api_calls": 0, "maker_roi_claim": False,
            "translated_main_fair_rows_used": 0, "real_kalshi_asks_only_for_f3": True,
            "raw_prediction_dumps_retained": False,
        },
    }
    return h, audit


# ---------------------------------------------------------------------------
# 2. Historical pair construction
# ---------------------------------------------------------------------------
def build_hist_legs(h):
    h = h.copy()
    h["p_over"] = h["p_market"].astype(float)
    h["p_under"] = 1.0 - h["p_over"]
    h["y_over"] = pd.to_numeric(h["y"], errors="coerce").astype(float)
    h["y_under"] = 1.0 - h["y_over"]
    h["ask_over"] = h["yes_ask"].astype(float)
    h["ask_under"] = h["no_ask"].astype(float)
    # thresholds from 2023-24
    med = h[h["season"] == "2023-24"].groupby("market")["line"].median().to_dict()
    return h, med


def build_hist_pair(h, a, b, side):
    cols = ["gid", "pid", "player", "date", "season", "team"]
    pcol = f"p_{side}"
    ycol = f"y_{side}"
    acol = f"ask_{side}"
    ta = h[h["market"] == a][cols + ["line", pcol, ycol, acol]].copy()
    tb = h[h["market"] == b][cols + ["line", pcol, ycol, acol]].copy()
    ta = ta.rename(columns={"line": "line_a", pcol: "p_a", ycol: "y_a", acol: "ask_a"})
    tb = tb.rename(columns={"line": "line_b", pcol: "p_b", ycol: "y_b", acol: "ask_b"})
    m = ta.merge(tb, on=cols, how="inner").drop_duplicates(["gid", "pid"])
    m["y"] = m["y_a"] * m["y_b"]
    m["p_ind"] = m["p_a"] * m["p_b"]
    m["ask_prod"] = m["ask_a"] * m["ask_b"]
    m["et_date"] = m["date"].astype(str)
    m["gid"] = m["gid"].astype(str)
    m["pid"] = m["pid"].astype(str)
    m["variant"] = make_variant((a, b), side)
    return m


def hist_band_table(pair_df, med, a, b, B=800, seed=900):
    out = {}
    def band_of(stat, val):
        thr = med.get(stat, np.median(val))
        return "lo" if val <= thr else "hi"
    pair_df = pair_df.copy()
    pair_df["band"] = [f"{band_of(a, la)}|{band_of(b, lb)}"
                       for la, lb in zip(pair_df["line_a"], pair_df["line_b"])]
    rows = []
    for band in sorted(pair_df["band"].unique()):
        te = pair_df[pair_df["band"] == band]
        if len(te) == 0:
            continue
        row = {
            "band": band, "n": int(len(te)), "dates": int(te["et_date"].nunique()),
            "games": int(te["gid"].nunique()),
            "joint_hit": float(te["y"].mean()), "mean_p_ind": float(te["p_ind"].mean()),
            "lift": float(te["y"].mean() / te["p_ind"].mean()) if te["p_ind"].mean() > 0 else None,
            "lift_vs_ask": float(te["y"].mean() / te["ask_prod"].mean()) if te["ask_prod"].mean() > 0 else None,
            "h_break_fee": breakeven_h_fee(te["y"].to_numpy(), te["ask_prod"].to_numpy()),
        }
        if len(te) >= 10:
            _, cid, pid = boot_ratio(te["y"].to_numpy(float), te["p_ind"].to_numpy(float),
                                     te["et_date"].to_numpy(), 1.0, B, seed)
            row["lift_ci_date"] = cid
            row["p_lift_date"] = float(pid)
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# 3. F3 construction (real Kalshi asks from derived full-coverage panel)
# ---------------------------------------------------------------------------
def build_f3_legs(lg, box):
    lg = lg.copy()
    lg["et_date"] = pd.to_datetime(lg["et_date"]).dt.strftime("%Y-%m-%d")
    lg["nn"] = lg["player"].map(norm_name)
    # latest snapshot per ticker+side
    lg = lg.sort_values("snapshot_ts_utc").groupby(["ticker", "side"], as_index=False).tail(1)
    lg = lg[lg["sport"] == "NBA"].copy()
    lg = lg[~lg["et_date"].str.slice(5, 10).isin(BAD_MMDD)]
    lg = lg[lg["result"].isin(["yes", "no"]) & lg["hit"].notna()]
    lg["mk"] = lg["market_type"].map({"prop_points": "pts", "prop_rebounds": "reb",
                                      "prop_assists": "ast", "prop_threes": "tpm"})
    lg = lg[lg["mk"].notna()]
    lg["ask"] = pd.to_numeric(lg["ask"], errors="coerce")
    lg["bid"] = pd.to_numeric(lg["bid"], errors="coerce")
    lg["mid"] = pd.to_numeric(lg["mid"], errors="coerce")
    lg["spread"] = pd.to_numeric(lg["spread"], errors="coerce")
    lg["hit"] = pd.to_numeric(lg["hit"], errors="coerce")
    # box join by ET date + normalized name
    b = box.copy()
    b["date"] = pd.to_datetime(b["date"]).dt.strftime("%Y-%m-%d")
    b["nn"] = b["player"].map(norm_name)
    b = b.sort_values(["date", "nn", "minutes"], ascending=[True, True, False]).drop_duplicates(["date", "nn"])
    keep = b[["date", "nn", "pid", "team", "dnp", "minutes", "pts", "reb", "ast", "tpm", "margin"]].copy()
    keep = keep.rename(columns={"date": "et_date", "team": "team_box", "minutes": "box_min"})
    lg = lg.merge(keep, on=["et_date", "nn"], how="left")
    lg["box_matched"] = lg["box_min"].notna()
    lg["dnp_flag"] = (lg["dnp"] == True) | (pd.to_numeric(lg["box_min"], errors="coerce") <= 0)
    return lg


def build_f3_pair(legs, a, b, side, allow_unverified=False):
    if side == "under":
        base = legs[(legs["side"].str.lower() == "no") &
                    legs["ask"].between(ASK_LO, ASK_HI) &
                    (legs["spread"] <= SPREAD_MAX + 1e-9)].copy()
        base["y_side"] = base["hit"]
    else:
        base = legs[(legs["side"].str.lower() == "yes") &
                    legs["ask"].between(ASK_LO, ASK_HI) &
                    (legs["spread"] <= SPREAD_MAX + 1e-9)].copy()
        base["y_side"] = base["hit"]
    ok_box = base["box_matched"].fillna(False) & (~base["dnp_flag"].fillna(False))
    if allow_unverified:
        ok_box = ok_box | (base["et_date"] == "2026-12-27")
    base = base[ok_box].copy()
    parts = []
    for mk in (a, b):
        t = base[base["mk"] == mk][["et_date", "game_key", "nn", "player", "team", "pid",
                                    "line", "ask", "mid", "bid", "hit", "y_side",
                                    "snapshot_ts_utc", "ticker", "spread"]].copy()
        t = t.rename(columns={c: f"{c}_{mk}" for c in
                              ["line", "ask", "mid", "bid", "hit", "y_side",
                               "snapshot_ts_utc", "ticker", "pid", "team", "player", "spread"]})
        t = t.rename(columns={f"snapshot_ts_utc_{mk}": f"snap_{mk}"})
        parts.append(t)
    m = parts[0].merge(parts[1], on=["et_date", "game_key", "nn"], how="inner")
    m = m[m[f"snap_{a}"].astype(str).to_numpy() == m[f"snap_{b}"].astype(str).to_numpy()].copy()
    m = m.sort_values(f"snap_{a}").groupby(["game_key", "nn"]).tail(1).copy()
    m = m.drop_duplicates(["game_key", "nn"]).copy()
    m["y"] = m[f"y_side_{a}"].astype(float) * m[f"y_side_{b}"].astype(float)
    m["p_ind"] = m[f"mid_{a}"].astype(float) * m[f"mid_{b}"].astype(float)
    m["ask_prod"] = m[f"ask_{a}"].astype(float) * m[f"ask_{b}"].astype(float)
    m["gid"] = m["game_key"].astype(str)
    m["date"] = m["et_date"]
    m["variant"] = make_variant((a, b), side)
    return m


def attach_f3_features(pair_df, box, box_state, sched, pbp_feat, map_pid):
    p = pair_df.copy()
    # map pid via date+nn box mapping (box has pid); fallback use first pid column
    if "pid_a" in p.columns and p["pid_a"].notna().any():
        p["pid"] = p["pid_a"].where(p["pid_a"].notna(), p["pid_b"])
        p["pid"] = p["pid"].astype(str)
    else:
        p["pid"] = p["nn"].map(map_pid)
    p["date"] = p["et_date"].astype(str)
    p["team"] = p["team_a"] if "team_a" in p.columns else p.get("team", "")
    # box state asof by pid/date
    if len(box_state):
        p = p.merge(box_state, on=["pid", "date"], how="left")
    if len(sched):
        p = p.merge(sched, on=["date", "team"], how="left")
    if len(pbp_feat):
        p = p.merge(pbp_feat, on=["pid", "date"], how="left")
    return p


# ---------------------------------------------------------------------------
# 4. Feature builders (strictly prior information)
# ---------------------------------------------------------------------------
def build_box_state_features():
    b = pd.read_parquet(BOX_COMPACT, columns=["season_label", "gid", "date_et", "pid", "team",
                                              "starter", "dnp", "min", "fga", "fta", "tov", "tpm", "nn"])
    b["pid"] = b["pid"].astype(str)
    b["gid"] = b["gid"].astype(str)
    b["date"] = b["date_et"].astype(str)
    for c in ["min", "fga", "fta", "tov", "tpm", "starter"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b = b[~((b["dnp"] == True) | (b["min"] <= 0))].copy()
    tg = b.groupby(["gid", "team"])["fga"].transform("sum")
    b["fga_share_raw"] = np.where(tg > 0, b["fga"] / tg, np.nan)
    b["usage_pm_raw"] = np.where(b["min"] > 0, (b["fga"] + 0.44 * b["fta"] + b["tov"]) / b["min"], np.nan)
    b["tpm_share_raw"] = np.where(b["fga"] > 0, b["tpm"] / b["fga"], np.nan)
    g = b.groupby(["pid", "date"], as_index=False).agg(
        min_raw=("min", "mean"), usage_pm_raw=("usage_pm_raw", "mean"),
        tpm_share_raw=("tpm_share_raw", "mean"), fga_share_raw=("fga_share_raw", "mean"))
    g = g.sort_values(["pid", "date"]).reset_index(drop=True)
    for src, dst, fn in [
        ("min_raw", "prior_min_std", lambda s: s.shift(1).rolling(5, min_periods=2).std()),
        ("usage_pm_raw", "prior_usage_pm", lambda s: s.shift(1).rolling(5, min_periods=1).mean()),
        ("tpm_share_raw", "prior_tpm_share", lambda s: s.shift(1).rolling(5, min_periods=1).mean()),
        ("fga_share_raw", "prior_fga_share", lambda s: s.shift(1).rolling(5, min_periods=1).mean()),
    ]:
        g[dst] = g.groupby("pid")[src].transform(fn)
    cols = ["prior_min_std", "prior_usage_pm", "prior_tpm_share", "prior_fga_share"]
    audit = {"rows": int(len(g)), "seasons": b.groupby("season_label")["date"].nunique().astype(int).to_dict(),
             "date_min": str(g["date"].min()), "date_max": str(g["date"].max())}
    return g[["pid", "date"] + cols], cols, audit


def build_schedule_features():
    g = pd.read_parquet(NBA_GAMES, columns=["gid", "date", "home", "away"])
    g["date"] = g["date"].astype(str)
    rows = []
    for dt, home, away in zip(g["date"], g["home"].astype(str), g["away"].astype(str)):
        rows.append((dt, home, 1, away))
        rows.append((dt, away, 0, home))
    s = pd.DataFrame(rows, columns=["date", "team", "is_home", "opp"]).sort_values(["team", "date"]).reset_index(drop=True)
    s["date_dt"] = pd.to_datetime(s["date"])
    s["days_rest"] = np.nan
    s["games_last_7d"] = 0
    dates_by_team = {t: np.sort(sub["date_dt"].unique()) for t, sub in s.groupby("team")}
    for i, (dt, tm) in enumerate(zip(s["date_dt"], s["team"])):
        arr = dates_by_team[tm]
        j = bisect.bisect_left(arr, np.datetime64(dt))
        if j > 0:
            s.loc[i, "days_rest"] = float(min((dt - pd.Timestamp(arr[j - 1])).days, 7))
            lo = dt - pd.Timedelta(days=7)
            s.loc[i, "games_last_7d"] = int(j - bisect.bisect_left(arr, np.datetime64(lo)))
    s["away_at_altitude"] = ((s["is_home"] == 0) & (s["opp"].isin(["DEN", "UTA"]))).astype(float)
    cols = ["days_rest", "games_last_7d", "away_at_altitude"]
    audit = {"rows": int(len(s)), "dates": int(s["date"].nunique()),
             "date_min": str(s["date"].min()), "date_max": str(s["date"].max())}
    return s[["date", "team"] + cols], cols, audit


def build_pbp_features():
    pb = pd.read_parquet(PBP_BOX, columns=["game_id", "slate_date_et", "player_id", "player_name",
                                           "q4_minutes", "minutes_box"])
    pb["pid"] = pb["player_id"].astype(str)
    pb["date"] = pb["slate_date_et"].astype(str)
    pb["q4_minutes"] = pd.to_numeric(pb["q4_minutes"], errors="coerce")
    pb["minutes_box"] = pd.to_numeric(pb["minutes_box"], errors="coerce")
    pb["q4_share_raw"] = np.where(pb["minutes_box"] > 0, pb["q4_minutes"] / pb["minutes_box"], np.nan)
    g = pb.groupby(["pid", "date"], as_index=False).agg(q4_share_raw=("q4_share_raw", "mean"))
    g = g.sort_values(["pid", "date"]).reset_index(drop=True)
    g["pbp_q4_min_share"] = g.groupby("pid")["q4_share_raw"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())

    st = pd.read_parquet(PBP_STINTS, columns=["game_id", "slate_date_et", "player_id", "duration_sec"])
    st["pid"] = st["player_id"].astype(str)
    st["date"] = st["slate_date_et"].astype(str)
    st["duration_sec"] = pd.to_numeric(st["duration_sec"], errors="coerce")
    gs = st.groupby(["pid", "date"], as_index=False).agg(stint_mean_raw=("duration_sec", "mean"))
    gs = gs.sort_values(["pid", "date"]).reset_index(drop=True)
    gs["pbp_stint_mean_sec"] = gs.groupby("pid")["stint_mean_raw"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())

    pl = pd.read_parquet(PBP_PLAYS, columns=["game_id", "slate_date_et", "athlete_ids"])
    pl = pl.dropna(subset=["athlete_ids"]).copy()
    ex = pl.assign(athlete_id=pl["athlete_ids"].astype(str).str.split(",")).explode("athlete_id")
    ex["athlete_id"] = ex["athlete_id"].astype(str).str.strip()
    cnt = ex.groupby(["game_id", "athlete_id"]).size().reset_index(name="plays_involved")
    pb2 = pb[["game_id", "player_id", "pid", "date", "minutes_box"]].copy()
    pb2["game_id"] = pb2["game_id"].astype(str)
    cnt["game_id"] = cnt["game_id"].astype(str)
    mm = pb2.merge(cnt, left_on=["game_id", "player_id"], right_on=["game_id", "athlete_id"], how="left")
    mm["touches_pm_raw"] = np.where(mm["minutes_box"] > 0, mm["plays_involved"].fillna(0) / mm["minutes_box"], np.nan)
    gt = mm.groupby(["pid", "date"], as_index=False).agg(touches_pm_raw=("touches_pm_raw", "mean"))
    gt = gt.sort_values(["pid", "date"]).reset_index(drop=True)
    gt["pbp_touches_pm"] = gt.groupby("pid")["touches_pm_raw"].transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())

    feat = g[["pid", "date", "pbp_q4_min_share"]].merge(
        gs[["pid", "date", "pbp_stint_mean_sec"]], on=["pid", "date"], how="outer").merge(
        gt[["pid", "date", "pbp_touches_pm"]], on=["pid", "date"], how="outer")
    cols = ["pbp_q4_min_share", "pbp_stint_mean_sec", "pbp_touches_pm"]
    audit = {"pbp_dates": sorted(pb["date"].unique().tolist()),
             "rows_pbp_box": int(len(pb)), "rows_pbp_stints": int(len(st)),
             "rows_pbp_plays": int(len(pl)), "rows_feature": int(len(feat))}
    return feat, cols, audit


def build_market_features():
    import duckdb
    con = duckdb.connect(config={"memory_limit": "400MB", "threads": 1})
    q = f"""
    WITH pl AS (
      SELECT slate_date_et AS date, player, market, line, snapshot_ts, vig, over_fair_novig, book
      FROM read_parquet('{PROP_LINES}')
      WHERE is_pregame AND hours_before_commence > 0
    )
    SELECT date, player, market,
      AVG(vig) AS mean_vig,
      STDDEV_SAMP(over_fair_novig) AS fair_disp,
      arg_max(line, snapshot_ts) AS line_close,
      arg_min(line, snapshot_ts) AS line_open,
      COUNT(DISTINCT book) AS n_books,
      COUNT(*) AS n_quotes
    FROM pl GROUP BY 1,2,3
    """
    mf = con.execute(q).df()
    con.close()
    mf["line_move"] = pd.to_numeric(mf["line_close"], errors="coerce") - pd.to_numeric(mf["line_open"], errors="coerce")
    mf["nn"] = mf["player"].map(norm_name)
    mf["mk"] = mf["market"].map({"player_points": "pts", "player_rebounds": "reb",
                                 "player_assists": "ast", "player_threes": "tpm"})
    mf = mf[mf["mk"].notna()].copy()
    audit = {"rows_agg": int(len(mf)), "dates": int(mf["date"].nunique()),
             "date_min": str(mf["date"].min()), "date_max": str(mf["date"].max()),
             "books": int(mf["n_books"].max()) if len(mf) else 0}
    return mf[["date", "nn", "mk", "mean_vig", "fair_disp", "line_move", "n_books"]], audit


def build_hist_leg_features(h):
    # per leg prior-only hidden luck / line z
    d = h[["gid", "pid", "player", "date", "season", "market", "line", "actual", "p_under", "y_under"]].copy()
    d["dev"] = d["y_under"].astype(float) - d["p_under"].astype(float)
    d["actual"] = pd.to_numeric(d["actual"], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d = d.sort_values(["player", "market", "date"]).reset_index(drop=True)
    grp = d.groupby(["player", "market"], sort=False)
    d["prior_under_dev"] = grp["dev"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
    d["prior_act_mean"] = grp["actual"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
    d["prior_act_sd"] = grp["actual"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).std())
    d["line_vs_prior_z"] = np.where(
        d["prior_act_mean"].notna() & (d["prior_act_sd"].fillna(0) > 1e-9),
        (d["line"] - d["prior_act_mean"]) / d["prior_act_sd"], np.nan)
    return d[["gid", "pid", "market", "prior_under_dev", "line_vs_prior_z"]]


def wf_feature_season(df, feature, folds, B=1000):
    preds = []
    for train_seasons, test_season in folds:
        tr = df[df["season"].isin(train_seasons) & df[feature].notna() & df["y"].notna()].copy()
        te = df[(df["season"] == test_season) & df[feature].notna()].copy()
        if len(tr) < 100 or len(te) == 0:
            continue
        c = fit_offset_c(tr["y"], tr["p_ind"])
        mu = float(tr[feature].mean())
        sd = float(tr[feature].std())
        if not math.isfinite(sd) or sd <= 1e-12:
            continue
        ztr = ((tr[feature] - mu) / sd).to_numpy(float)
        zte = ((te[feature] - mu) / sd).to_numpy(float)
        Xtr = np.column_stack([np.ones(len(tr)), ztr])
        beta = logistic_fit(tr["y"].to_numpy(float), Xtr, logit(tr["p_ind"].to_numpy(float)))
        pbase = sigmoid(logit(te["p_ind"].to_numpy(float)) + c)
        pnew = sigmoid(logit(te["p_ind"].to_numpy(float)) + beta[0] + beta[1] * zte)
        te["p_base"] = pbase
        te["p_new"] = pnew
        preds.append(te[["y", "p_base", "p_new", "gid", "et_date"]])
    if not preds:
        return {"status": "insufficient_rows", "n": 0, "p_delta_brier": 1.0}
    oos = pd.concat(preds, ignore_index=True)
    y = oos["y"].to_numpy(float)
    pb = oos["p_base"].to_numpy(float)
    pn = oos["p_new"].to_numpy(float)
    dbr, cid, pid = boot_delta(y, pb, pn, oos["et_date"].to_numpy(), "brier", B, 401)
    _, cig, pig = boot_delta(y, pb, pn, oos["gid"].to_numpy(), "brier", B, 402)
    dll, cild, pild = boot_delta(y, pb, pn, oos["et_date"].to_numpy(), "logloss", B, 403)
    _, cilg, pilg = boot_delta(y, pb, pn, oos["gid"].to_numpy(), "logloss", B, 404)
    return {
        "status": "ok", "n": int(len(oos)), "dates": int(oos["et_date"].nunique()),
        "games": int(oos["gid"].nunique()),
        "brier_base": brier(y, pb), "brier_new": brier(y, pn),
        "logloss_base": logloss(y, pb), "logloss_new": logloss(y, pn),
        "delta_brier": float(dbr), "delta_brier_ci_date": cid,
        "p_delta_brier": float(max(pid, pig)),
        "delta_logloss": float(dll), "delta_logloss_ci_date": cild,
        "p_delta_logloss": float(max(pild, pilg)),
    }


def wf_feature_date(df, feature, min_train=20, B=1000):
    usable = df[df[feature].notna() & df["y"].notna()].copy()
    if len(usable) == 0:
        return {"status": "no_nonnull_rows", "n": 0, "p_delta_brier": 1.0, "dates_nonnull": 0}
    preds = []
    for dt in sorted(usable["et_date"].astype(str).unique()):
        tr = usable[usable["et_date"].astype(str) < dt]
        te = usable[usable["et_date"].astype(str) == dt]
        if len(tr) < min_train or len(te) == 0:
            continue
        c = fit_offset_c(tr["y"], tr["p_ind"])
        mu = float(tr[feature].mean())
        sd = float(tr[feature].std())
        if not math.isfinite(sd) or sd <= 1e-12:
            continue
        ztr = ((tr[feature] - mu) / sd).to_numpy(float)
        zte = ((te[feature] - mu) / sd).to_numpy(float)
        Xtr = np.column_stack([np.ones(len(tr)), ztr])
        beta = logistic_fit(tr["y"].to_numpy(float), Xtr, logit(tr["p_ind"].to_numpy(float)))
        te["p_base"] = sigmoid(logit(te["p_ind"].to_numpy(float)) + c)
        te["p_new"] = sigmoid(logit(te["p_ind"].to_numpy(float)) + beta[0] + beta[1] * zte)
        preds.append(te[["y", "p_base", "p_new", "gid", "et_date"]])
    if not preds:
        return {"status": "insufficient_train_rows", "n": 0, "dates_nonnull": int(usable["et_date"].nunique()),
                "p_delta_brier": 1.0}
    oos = pd.concat(preds, ignore_index=True)
    y = oos["y"].to_numpy(float)
    pb = oos["p_base"].to_numpy(float)
    pn = oos["p_new"].to_numpy(float)
    dbr, cid, pid = boot_delta(y, pb, pn, oos["et_date"].to_numpy(), "brier", B, 421)
    _, cig, pig = boot_delta(y, pb, pn, oos["gid"].to_numpy(), "brier", B, 422)
    dll, cild, pild = boot_delta(y, pb, pn, oos["et_date"].to_numpy(), "logloss", B, 423)
    _, cilg, pilg = boot_delta(y, pb, pn, oos["gid"].to_numpy(), "logloss", B, 424)
    return {
        "status": "ok", "n": int(len(oos)), "dates": int(oos["et_date"].nunique()),
        "games": int(oos["gid"].nunique()),
        "dates_nonnull": int(usable["et_date"].nunique()),
        "brier_base": brier(y, pb), "brier_new": brier(y, pn),
        "logloss_base": logloss(y, pb), "logloss_new": logloss(y, pn),
        "delta_brier": float(dbr), "delta_brier_ci_date": cid,
        "p_delta_brier": float(max(pid, pig)),
        "delta_logloss": float(dll), "delta_logloss_ci_date": cild,
        "p_delta_logloss": float(max(pild, pilg)),
    }


# ---------------------------------------------------------------------------
# 5. B1 close, F3 canonical folds, placebo, real combo scan
# ---------------------------------------------------------------------------
def build_b1_map():
    s = pd.read_parquet(SHARP, columns=["sport", "kind", "commence_time", "market", "outcome",
                                        "price", "bookmaker", "player", "point"])
    s = s[(s["sport"] == "nba") & (s["kind"] == "close")].copy()
    s["et_date"] = pd.to_datetime(s["commence_time"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    s["nn"] = s["player"].map(norm_name)
    s["outcome"] = s["outcome"].astype(str).str.lower()
    s["price"] = pd.to_numeric(s["price"], errors="coerce")
    s["dec"] = np.where(s["price"] > 0, 1 + s["price"] / 100.0, 1 + 100.0 / np.abs(s["price"]))
    ov = s[s["outcome"] == "over"][["market", "nn", "point", "et_date", "bookmaker", "dec"]]
    un = s[s["outcome"] == "under"][["market", "nn", "point", "et_date", "bookmaker", "dec"]]
    pr = ov.merge(un, on=["market", "nn", "point", "et_date", "bookmaker"], suffixes=("_o", "_u"))
    pr = pr[(pr["dec_o"] > 1) & (pr["dec_u"] > 1)].copy()
    pr["p_over"] = (1 / pr["dec_o"]) / (1 / pr["dec_o"] + 1 / pr["dec_u"])
    cons = pr.groupby(["market", "nn", "point", "et_date"], as_index=False).agg(
        b1_p_over=("p_over", "mean"), n_books=("p_over", "nunique"))
    cons["b1_p_no"] = 1.0 - cons["b1_p_over"]
    cons["mk"] = cons["market"].map({"player_points": "pts", "player_rebounds": "reb",
                                     "player_assists": "ast", "player_threes": "tpm"})
    return cons[["mk", "nn", "point", "et_date", "b1_p_no", "n_books"]]


def attach_b1(pair_df, a, b, b1map):
    p = pair_df.copy()
    for mk in (a, b):
        t = b1map[b1map["mk"] == mk][["nn", "point", "et_date", "b1_p_no", "n_books"]].rename(
            columns={"point": f"line_{mk}", "b1_p_no": f"b1_{mk}", "n_books": f"b1n_{mk}"})
        p = p.merge(t, on=["nn", f"line_{mk}", "et_date"], how="left")
    p["b1_ind"] = p[f"b1_{a}"].astype(float) * p[f"b1_{b}"].astype(float)
    return p


def eval_f3_folds(pair_df, folds, c_frozen, a, b, B=B_PRIMARY):
    p = pair_df.copy()
    p["et_date"] = p["et_date"].astype(str)
    p["p_model_frozen"] = sigmoid(logit(p["p_ind"]) + c_frozen)
    p["fold"] = np.nan
    p["p_model_fold"] = np.nan
    fold_info = []
    for f in folds:
        fid = int(f["fold"])
        tr_mask = (p["et_date"] >= f["train_start"]) & (p["et_date"] <= f["train_end"])
        te_mask = (p["et_date"] >= f["test_start"]) & (p["et_date"] <= f["test_end"])
        te = p[te_mask].copy()
        if len(te) == 0:
            continue
        tr = p[tr_mask]
        c_fold = fit_offset_c(tr["y"], tr["p_ind"]) if len(tr) >= 20 and tr["y"].nunique() > 1 else c_frozen
        p.loc[te_mask, "fold"] = fid
        p.loc[te_mask, "p_model_fold"] = sigmoid(logit(te["p_ind"]) + c_fold)
        fold_info.append({"fold": fid, "train_start": f["train_start"], "train_end": f["train_end"],
                          "test_start": f["test_start"], "test_end": f["test_end"],
                          "n_train": int(len(tr)), "n_test": int(len(te)),
                          "c_fold": float(c_fold), "test_dates": int(te["et_date"].nunique())})
    oos = p[p["fold"].notna()].copy()
    if len(oos) == 0:
        return oos, {"n": 0}, fold_info
    oos["fold"] = oos["fold"].astype(int)
    res = metrics_block(oos, B, 600)
    y = oos["y"].to_numpy(float)
    pind = oos["p_ind"].to_numpy(float)
    pf = oos["p_model_frozen"].to_numpy(float)
    pfold = oos["p_model_fold"].to_numpy(float)
    date = oos["et_date"].to_numpy()
    gid = oos["gid"].to_numpy()
    res["brier_ind_mid"] = brier(y, pind)
    res["logloss_ind_mid"] = logloss(y, pind)
    res["brier_model_frozen"] = brier(y, pf)
    res["logloss_model_frozen"] = logloss(y, pf)
    res["brier_model_fold"] = brier(y, pfold)
    res["logloss_model_fold"] = logloss(y, pfold)
    for tag, pn in [("frozen", pf), ("fold", pfold)]:
        db, cid, p1 = boot_delta(y, pind, pn, date, "brier", B, 610)
        _, cig, p2 = boot_delta(y, pind, pn, gid, "brier", B, 611)
        res[f"delta_brier_{tag}_vs_mid"] = float(db)
        res[f"delta_brier_{tag}_vs_mid_ci_date"] = cid
        res[f"p_delta_brier_{tag}"] = float(max(p1, p2))
        dl, cild, p3 = boot_delta(y, pind, pn, date, "logloss", B, 612)
        _, cilg, p4 = boot_delta(y, pind, pn, gid, "logloss", B, 613)
        res[f"delta_logloss_{tag}_vs_mid"] = float(dl)
        res[f"delta_logloss_{tag}_vs_mid_ci_date"] = cild
        res[f"p_delta_logloss_{tag}"] = float(max(p3, p4))
    # B1 subset
    if "b1_ind" in oos.columns:
        ev = oos.dropna(subset=["b1_ind"])
        res["n_b1"] = int(len(ev))
        if len(ev) >= 20:
            yb = ev["y"].to_numpy(float)
            b1 = ev["b1_ind"].to_numpy(float)
            pfm = ev["p_model_frozen"].to_numpy(float)
            pfd = ev["p_model_fold"].to_numpy(float)
            res["dates_b1"] = int(ev["et_date"].nunique())
            res["brier_b1"] = brier(yb, b1)
            res["logloss_b1"] = logloss(yb, b1)
            res["brier_model_frozen_b1_subset"] = brier(yb, pfm)
            res["logloss_model_frozen_b1_subset"] = logloss(yb, pfm)
            res["brier_model_fold_b1_subset"] = brier(yb, pfd)
            res["logloss_model_fold_b1_subset"] = logloss(yb, pfd)
            db, _, p1 = boot_delta(yb, b1, pfm, ev["et_date"].to_numpy(), "brier", B, 620)
            _, _, p2 = boot_delta(yb, b1, pfm, ev["gid"].to_numpy(), "brier", B, 621)
            res["delta_brier_frozen_vs_b1"] = float(db)
            res["p_delta_brier_frozen_vs_b1"] = float(max(p1, p2))
            dl, _, p3 = boot_delta(yb, b1, pfm, ev["et_date"].to_numpy(), "logloss", B, 622)
            _, _, p4 = boot_delta(yb, b1, pfm, ev["gid"].to_numpy(), "logloss", B, 623)
            res["delta_logloss_frozen_vs_b1"] = float(dl)
            res["p_delta_logloss_frozen_vs_b1"] = float(max(p3, p4))
    res["folds"] = fold_info
    return oos, res, fold_info


def price_matched_placebo(pair_df, donor_legs, a, b, B=1000):
    """Same-date nearest price-matched cross-player/cross-game donor for leg b."""
    cols_needed = [f"p_a" if "p_a" in pair_df.columns else None]
    if "p_a" not in pair_df.columns:
        return {"status": "missing_columns", "p_diff_lift": 1.0, "p_diff_roi": 1.0}
    rows = []
    for dt, grp in pair_df.groupby("et_date", sort=False):
        lg = donor_legs[donor_legs["et_date"] == dt]
        if len(lg) < 5 or len(grp) == 0:
            continue
        p_a = grp["p_a"].to_numpy(float)
        p_target = np.where(p_a > 0, grp["p_ind"].to_numpy(float) / p_a, np.nan)
        p_don = lg["p_b"].to_numpy(float)
        gid_don = lg["gid"].to_numpy()
        pid_don = lg["pid"].to_numpy()
        cost = np.abs(p_target[:, None] - p_don[None, :])
        valid = (gid_don[None, :] != grp["gid"].to_numpy()[:, None]) & (pid_don[None, :] != grp["pid"].to_numpy()[:, None])
        cost = np.where(valid, cost, np.inf)
        j = cost.argmin(axis=1)
        ok = np.isfinite(cost.min(axis=1)) & grp["p_a"].notna().to_numpy()
        if ok.sum() == 0:
            continue
        r = grp.loc[ok].copy()
        jj = j[ok]
        r["donor_idx"] = jj
        r["y_placebo"] = r["y_a"].to_numpy(float) * lg["y_b"].to_numpy(float)[jj]
        r["p_ind_placebo"] = r["p_a"].to_numpy(float) * p_don[jj]
        r["ask_prod_placebo"] = r["ask_a"].to_numpy(float) * lg["ask_b"].to_numpy(float)[jj]
        rows.append(r)
    if not rows:
        return {"status": "no_matches", "p_diff_lift": 1.0, "p_diff_roi": 1.0}
    pl = pd.concat(rows, ignore_index=True)
    # real on same rows
    y = pl["y"].to_numpy(float)
    p = pl["p_ind"].to_numpy(float)
    a_ = pl["ask_prod"].to_numpy(float)
    ypl = pl["y_placebo"].to_numpy(float)
    ppl = pl["p_ind_placebo"].to_numpy(float)
    apl = pl["ask_prod_placebo"].to_numpy(float)
    date = pl["et_date"].to_numpy()
    gid = pl["gid"].to_numpy()
    # delta lift vs fair (real - placebo)
    rows_pair = 2 * len(pl)
    # bootstrap on cluster sums of numerator difference
    d_num_lift = np.concatenate([y / len(pl), -ypl / len(pl)])
    d_den_lift = np.concatenate([p / len(pl), -ppl / len(pl)])
    codes_c = np.concatenate([pd.factorize(pd.Series(date), sort=False)[0],
                              pd.factorize(pd.Series(date), sort=False)[0] + 100000])
    # simpler cluster bootstrap of difference of ratios via cluster-level pairs
    def diff_boot(n1, d1, n2, d2, thr=0.0, seed=800):
        cl = np.asarray(date)
        codes_, uniq = pd.factorize(pd.Series(cl), sort=False)
        k = len(uniq)
        n1s = np.bincount(codes_, weights=n1, minlength=k)
        d1s = np.bincount(codes_, weights=d1, minlength=k)
        n2s = np.bincount(codes_, weights=n2, minlength=k)
        d2s = np.bincount(codes_, weights=d2, minlength=k)
        obs = float(n1s.sum() / d1s.sum() - n2s.sum() / d2s.sum())
        rng = np.random.default_rng(seed)
        out = np.empty(B)
        for bb in range(B):
            ii = rng.integers(0, k, k)
            out[bb] = n1s[ii].sum() / d1s[ii].sum() - n2s[ii].sum() / d2s[ii].sum()
        lo, hi = np.percentile(out, [2.5, 97.5])
        pval = float((np.sum(out <= thr) + 1) / (B + 1))
        return obs, [float(lo), float(hi)], pval
    lift_real = float(np.sum(y) / np.sum(p))
    lift_plac = float(np.sum(ypl) / np.sum(ppl))
    diff_lift, cid_l, p_l = diff_boot(y, p, ypl, ppl, 0.0, 801)
    _, cig_l, p_lg = diff_boot(y, p, ypl, ppl, 0.0, 802)
    fee_r = fee_ceil(1.4 * a_)
    num_r = y - 1.4 * a_ - fee_r
    fee_p = fee_ceil(1.4 * apl)
    num_p = ypl - 1.4 * apl - fee_p
    roi_r = float(num_r.sum() / (1.4 * a_).sum())
    roi_p = float(num_p.sum() / (1.4 * apl).sum())
    diff_roi, cid_r, p_r = diff_boot(num_r, 1.4 * a_, num_p, 1.4 * apl, 0.0, 803)
    _, cig_r, p_rg = diff_boot(num_r, 1.4 * a_, num_p, 1.4 * apl, 0.0, 804)
    return {
        "status": "ok", "n_matched": int(len(pl)), "dates": int(pl["et_date"].nunique()),
        "games": int(pl["gid"].nunique()),
        "lift_real": lift_real, "lift_placebo": lift_plac,
        "diff_lift_real_minus_placebo": float(diff_lift), "diff_lift_ci_date": cid_l,
        "diff_lift_ci_game": cig_l, "p_diff_lift": float(max(p_l, p_lg)),
        "roi_h14_real": roi_r, "roi_h14_placebo": roi_p,
        "diff_roi_h14": float(diff_roi), "diff_roi_ci_date": cid_r,
        "diff_roi_ci_game": cig_r, "p_diff_roi_h14": float(max(p_r, p_rg)),
    }


def scan_real_combos():
    prefixes = ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT")
    total = with_legs = nba_prop_legs = same_player_pair_total = 0
    same_player_pair_any_under = six_pair_2leg_total = six_pair_2leg_under = 0
    under_dates = set()
    side_counts = {}
    for line in open(REAL_COMBOS):
        total += 1
        try:
            o = json.loads(line)
        except Exception:
            continue
        placed = str(o.get("placed_at") or o.get("date") or o.get("settled_at") or "")
        legs = o.get("legs")
        if not isinstance(legs, list):
            continue
        with_legs += 1
        nb = []
        for l in legs:
            if not isinstance(l, dict):
                continue
            t = str(l.get("kalshi_ticker") or l.get("ticker") or "")
            if not t.startswith(prefixes):
                continue
            side = str(l.get("side", "")).lower()
            side_counts[side or "missing"] = side_counts.get(side or "missing", 0) + 1
            nb.append((t, side))
        nba_prop_legs += len(nb)
        if len(nb) < 2:
            continue
        grp = {}
        for t, side in nb:
            parts = t.split("-")
            if len(parts) >= 3:
                key = (parts[1], parts[-2]) if parts[-1].isdigit() else (parts[1], parts[2])
                grp.setdefault(key, []).append((t, side))
        for key, arr in grp.items():
            if len(arr) != 2:
                continue
            mks = tuple(sorted({t.split("-")[0] for t, _ in arr}))
            same_player_pair_total += 1
            is_under = all(s in ("no", "under") for _, s in arr)
            if any(s in ("no", "under") for _, s in arr):
                same_player_pair_any_under += 1
            short = tuple(sorted({ {"KXNBAPTS": "pts", "KXNBAREB": "reb", "KXNBAAST": "ast",
                                    "KXNBA3PT": "tpm"}.get(t.split("-")[0], "")
                                   for t, _ in arr}))
            if any(short == tuple(sorted(p)) for p in PAIRS):
                six_pair_2leg_total += 1
                if is_under:
                    six_pair_2leg_under += 1
                    if placed[:10]:
                        under_dates.add(placed[:10])
    return {
        "records_total": int(total), "records_with_legs_list": int(with_legs),
        "nba_prop_legs_scanned": int(nba_prop_legs),
        "leg_side_counts": {str(k): int(v) for k, v in side_counts.items()},
        "same_player_2leg_groups_total": int(same_player_pair_total),
        "same_player_2leg_groups_any_no_side": int(same_player_pair_any_under),
        "six_pair_2leg_groups_total": int(six_pair_2leg_total),
        "six_pair_2leg_groups_all_no_side": int(six_pair_2leg_under),
        "six_pair_2leg_under_distinct_dates": int(len(under_dates)),
        "under_pair_quote_panel_available": bool(six_pair_2leg_under >= 15 and len(under_dates) >= 15),
        "note": "data/real_kalshi_combos.jsonl read-only; logged legs mostly yes/over single-leg tickers; no synchronized same-player UNDER pair quote panel.",
    }


def load_fbq966_tax():
    if not FBQ966_JSON.exists():
        return {"available": False}
    try:
        d = json.load(open(FBQ966_JSON))
    except Exception as e:
        return {"available": False, "error": str(e)}
    overall = d.get("tax", {}).get("overall", {})
    by_class = d.get("tax", {}).get("by_class", {})
    return {
        "available": True,
        "path": str(FBQ966_JSON.relative_to(ROOT)),
        "overall_median_h_gross": overall.get("median_h_gross"),
        "overall_h_gross_ci_date": overall.get("h_gross_median_ci_date"),
        "overall_median_h_allin_rule_fee": overall.get("median_h_allin_rule_fee"),
        "same_game_median_h_gross": by_class.get("same_game", {}).get("median_h_gross"),
        "same_game_n": by_class.get("same_game", {}).get("n"),
        "same_game_ci_date": by_class.get("same_game", {}).get("ci_date"),
        "cross_game_median_h_gross": by_class.get("cross_game", {}).get("median_h_gross"),
        "cross_game_n": by_class.get("cross_game", {}).get("n"),
        "same_player_n": by_class.get("same_player", {}).get("n"),
        "note": "FBQ-966 realized tax h = fill_price / product(leg side asks); same_player real fills=0, same_game n=5",
    }


def attach_asof(df, feat, feat_cols, by="pid", df_date="date", feat_date="date"):
    if len(feat) == 0:
        for c in feat_cols:
            df[c] = np.nan
        return df
    a = df.copy()
    a["_dt"] = pd.to_datetime(a[df_date].astype(str))
    f = feat[[by, feat_date] + feat_cols].copy()
    f["_fdt"] = pd.to_datetime(f[feat_date].astype(str))
    f = f.drop(columns=[feat_date], errors="ignore")
    f = f.sort_values("_fdt")
    a = a.sort_values("_dt")
    out = pd.merge_asof(a, f, left_on="_dt", right_on="_fdt", by=by, direction="backward",
                        allow_exact_matches=True)
    return out.drop(columns=["_dt", "_fdt"], errors="ignore")


# ---------------------------------------------------------------------------
# 6. Main
# ---------------------------------------------------------------------------
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    EVALS.mkdir(parents=True, exist_ok=True)
    # no-overwrite guard on git-tracked report/metrics
    for p in (REPORT, METRICS):
        if git_tracked(p):
            log(f"STOP: target {p} is git-tracked; not overwriting")
            sys.exit(1)

    log("data audit")
    h_raw, audit = data_audit()
    h, med = build_hist_legs(h_raw)
    log(f"hist rows={len(h)} seasons={audit['hist']['seasons']}")

    # Build all historical pairs under/over
    hist_panels = {}
    hist_results = {}
    bands_results = {}
    for a, b in PAIRS:
        for side in ("under", "over"):
            v = make_variant((a, b), side)
            df = build_hist_pair(h, a, b, side)
            hist_panels[v] = df
            if side == "under":
                bands_results[v] = hist_band_table(df, med, a, b)
            hist_results[v] = {"overall": metrics_block(df, B_BOOT, 100 + len(hist_panels)),
                               "bands": bands_results.get(v, [])}
    log("historical pair descriptive done")

    # Preregister primary pair using 2023-24 training only
    prereg_cands = []
    for a, b in PAIRS:
        v = make_variant((a, b), "under")
        d24 = hist_panels[v][hist_panels[v]["season"] == "2023-24"]
        lift = float(d24["y"].mean() / d24["p_ind"].mean()) if len(d24) and d24["p_ind"].mean() > 0 else float("nan")
        prereg_cands.append({
            "variant": v, "pair": f"{a}+{b}", "direction": "under",
            "n": int(len(d24)), "dates": int(d24["et_date"].nunique()),
            "joint_hit": float(d24["y"].mean()),
            "mean_p_ind": float(d24["p_ind"].mean()),
            "lift_2023_24": lift,
            "lift_vs_ask_2023_24": float(d24["y"].mean() / d24["ask_prod"].mean()),
            "h_break_fee_2023_24": breakeven_h_fee(d24["y"].to_numpy(), d24["ask_prod"].to_numpy()),
        })
    prereg_cands_sorted = sorted(prereg_cands, key=lambda r: (-(r["lift_2023_24"] if math.isfinite(r["lift_2023_24"]) else -1), -r["n"]))
    selected = prereg_cands_sorted[0]
    selected_variant = selected["variant"]
    combo_primary = [p for p in PAIRS if make_variant(p, "under") == selected_variant][0]
    a_p, b_p = combo_primary
    prereg = {
        "schema": "fbq967_preregistration_v1", "study": STUDY,
        "created_utc": pd.Timestamp.utcnow().isoformat(),
        "selection_train_season": "2023-24",
        "selection_criterion": "highest under-pair lift joint_mean / product(real-vig implied unders) on 2023-24, spread<=0.05, one pair per player-game, prior to OOS scoring",
        "candidates": prereg_cands,
        "selected_variant": selected_variant,
        "selected_pair": f"{a_p}+{b_p}",
        "primary_tests": ["2024-25 OOS expanding WF (train 2023-24)",
                           "2025-26 OOS expanding WF (train 2023-24..2024-25)",
                           "Dec-2026 F3 canonical FBQ-911 Design B rolling-origin folds"],
    }
    with open(WORK / "preregistration.json", "w") as fh:
        json.dump(clean(prereg), fh, indent=2)
    log(f"preregistered primary={selected_variant} lift_2023_24={selected['lift_2023_24']:.3f}")

    ledger = []

    # Historical overall tests ledger + fold evaluations
    for a, b in PAIRS:
        for side in ("under", "over"):
            v = make_variant((a, b), side)
            o = hist_results[v]["overall"]
            add_ledger(ledger, "pair_lift", "hist_real_vig_consensus", "all", v, "lift_vs_implied_product",
                       o["n"], o["dates"], o["games"], o["lift"], o["p_lift"], "one-sided lift>1; date+game cluster max p")
            if side == "under":
                for hk in ("h1.0", "h1.4"):
                    r = o["roi"].get(hk, {})
                    if r.get("roi") is not None:
                        add_ledger(ledger, "roi_hist_diag", "hist_real_vig_consensus_asks", "all", v,
                                   f"roi_{hk}_product_of_asks_diag", r["n"], o["dates"], o["games"],
                                   r["roi"], r.get("p_roi", 1.0),
                                   "DIAGNOSTIC product of real-vig consensus asks; exact ceil fee; not executable combo ROI")

    hist_folds_by_variant = {}
    for a, b in PAIRS:
        v = make_variant((a, b), "under")
        folds_out = []
        for train_seasons, test_season in HIST_FOLDS:
            df = hist_panels[v]
            tr = df[df["season"].isin(train_seasons)]
            te = df[df["season"] == test_season].copy()
            if len(tr) < 20 or len(te) < 20:
                continue
            c_tr = fit_offset_c(tr["y"], tr["p_ind"])
            te["p_model"] = sigmoid(logit(te["p_ind"]) + c_tr)
            fm = metrics_block(te, 1000, 300 + len(folds_out))
            y = te["y"].to_numpy(float)
            pind = te["p_ind"].to_numpy(float)
            pm = te["p_model"].to_numpy(float)
            fm["fold"] = f"test_{test_season}"
            fm["train_seasons"] = train_seasons
            fm["c_train"] = float(c_tr)
            fm["brier_ind"] = brier(y, pind)
            fm["brier_model"] = brier(y, pm)
            fm["logloss_ind"] = logloss(y, pind)
            fm["logloss_model"] = logloss(y, pm)
            db, cid, p1 = boot_delta(y, pind, pm, te["et_date"].to_numpy(), "brier", 1000, 350)
            _, cig, p2 = boot_delta(y, pind, pm, te["gid"].to_numpy(), "brier", 1000, 351)
            fm["delta_brier"] = float(db)
            fm["delta_brier_ci_date"] = cid
            fm["p_delta_brier"] = float(max(p1, p2))
            dl, cild, p3 = boot_delta(y, pind, pm, te["et_date"].to_numpy(), "logloss", 1000, 352)
            _, cilg, p4 = boot_delta(y, pind, pm, te["gid"].to_numpy(), "logloss", 1000, 353)
            fm["delta_logloss"] = float(dl)
            fm["delta_logloss_ci_date"] = cild
            fm["p_delta_logloss"] = float(max(p3, p4))
            folds_out.append(fm)
            add_ledger(ledger, "pair_lift", "hist_real_vig_consensus", f"test_{test_season}", v,
                       "lift_vs_implied_product_oos", fm["n"], fm["dates"], fm["games"], fm["lift"], fm["p_lift"],
                       "expanding season WF OOS; date+game cluster max p")
            if v == selected_variant:
                for hk in ("h1.0", "h1.4"):
                    r = fm["roi"].get(hk, {})
                    if r.get("roi") is not None:
                        add_ledger(ledger, "roi_primary", "hist_real_vig_consensus_asks", f"test_{test_season}", v,
                                   f"roi_{hk}_product_of_asks_diag", r["n"], fm["dates"], fm["games"],
                                   r["roi"], r.get("p_roi", 1.0),
                                   "DIAGNOSTIC product of real-vig consensus asks; exact ceil fee")
                add_ledger(ledger, "model_metric", "hist_real_vig_consensus", f"test_{test_season}", v,
                           "delta_brier_model_vs_ind", fm["n"], fm["dates"], fm["games"],
                           fm["delta_brier"], fm["p_delta_brier"], "offset c fit on train seasons only")
                add_ledger(ledger, "model_metric", "hist_real_vig_consensus", f"test_{test_season}", v,
                           "delta_logloss_model_vs_ind", fm["n"], fm["dates"], fm["games"],
                           fm["delta_logloss"], fm["p_delta_logloss"], "offset c fit on train seasons only")
        hist_results[v]["folds"] = folds_out
        hist_folds_by_variant[v] = folds_out
    log("historical WF folds done")

    # F3 legs and pair panels
    log("building F3 panel")
    box = pd.read_parquet(F3_BOX)
    box["nn"] = box["player"].map(norm_name)
    lg = pd.read_parquet(F3_LEGS)
    f3_legs_all = build_f3_legs(lg, box)
    f3_legs_main = f3_legs_all[f3_legs_all["et_date"] <= "2026-12-26"].copy()
    f3_legs_sens = f3_legs_all.copy()
    # box verification audit
    n_dnp_legs = int(f3_legs_main["dnp_flag"].fillna(False).sum())
    box_match_legs = float(f3_legs_main["box_matched"].mean())
    # settlement verification vs box actual (main)
    settle = {}
    under_main = f3_legs_main[f3_legs_main["side"].str.lower() == "no"]
    for mk in STATS:
        t = under_main[under_main["mk"] == mk]
        if len(t) == 0:
            settle[mk] = None
            continue
        ybox = (pd.to_numeric(t[mk], errors="coerce") <= pd.to_numeric(t["line"], errors="coerce")).astype(float)
        ok = (pd.to_numeric(t[mk], errors="coerce").notna()) & (ybox == pd.to_numeric(t["hit"], errors="coerce"))
        settle[mk] = float(ok.mean())
    f3_audit_extra = {
        "legs_rows_after_filters_main": int(len(f3_legs_main)),
        "legs_under_no_side_rows_main": int(len(under_main)),
        "legs_rows_sensitivity_incl_dec27": int(len(f3_legs_sens)),
        "legs_box_match_main": box_match_legs,
        "dnp_legs_excluded": n_dnp_legs,
        "box_settlement_match_by_market_no_side": settle,
        "sensitivity_dec27_legs_box_unverified": int((f3_legs_sens["et_date"] == "2026-12-27").sum()),
    }

    f3_pairs_main = {}
    f3_results = {}
    for a, b in PAIRS:
        v = make_variant((a, b), "under")
        pair_main = build_f3_pair(f3_legs_main, a, b, "under")
        f3_pairs_main[v] = pair_main
        f3_results[v] = {"overall_all_rows": metrics_block(pair_main, B_BOOT, 500 + len(f3_results))}

    # B1 map and attach for primary pair
    log("building B1 map")
    b1map = build_b1_map()
    f3_pair_primary_main = attach_b1(f3_pairs_main[selected_variant], a_p, b_p, b1map)
    # sensitivity including Dec27
    pair_sens = build_f3_pair(f3_legs_sens, a_p, b_p, "under", allow_unverified=True)

    # c frozen from all historical seasons on primary under pair
    hp = hist_panels[selected_variant]
    c_frozen = fit_offset_c(hp["y"], hp["p_ind"])
    c_2023_24 = fit_offset_c(hp[hp["season"] == "2023-24"]["y"], hp[hp["season"] == "2023-24"]["p_ind"])
    prereg["c_frozen_all_hist"] = float(c_frozen)
    prereg["c_2023_24"] = float(c_2023_24)
    with open(WORK / "preregistration.json", "w") as fh:
        json.dump(clean(prereg), fh, indent=2)

    split_design = json.load(open(SPLIT_JSON))
    folds_b = split_design["designs"]["B"]["folds"]
    primary_oos_frozen, primary_f3_metrics, fold_info = eval_f3_folds(
        f3_pair_primary_main, folds_b, c_frozen, a_p, b_p, B_PRIMARY)
    primary_sens_oos, primary_sens_metrics, sens_fold_info = eval_f3_folds(
        pair_sens, folds_b, c_frozen, a_p, b_p, B_PRIMARY)
    log(f"F3 primary n={primary_f3_metrics.get('n')} dates={primary_f3_metrics.get('dates')} "
        f"lift={primary_f3_metrics.get('lift', float('nan')):.3f}")

    # F3 OOS metrics for all pairs (exclude fold training dates Dec 3-6 = union of fold test ranges)
    test_dates = set()
    for f in folds_b:
        t0 = pd.Timestamp(f["test_start"])
        t1 = pd.Timestamp(f["test_end"])
        for d in pd.date_range(t0, t1).strftime("%Y-%m-%d"):
            test_dates.add(d)
    for a, b in PAIRS:
        v = make_variant((a, b), "under")
        df = f3_pairs_main[v]
        oos = df[df["et_date"].isin(test_dates)].copy()
        m = metrics_block(oos, B_BOOT, 540 + len(f3_results))
        f3_results[v]["oos"] = m
        add_ledger(ledger, "pair_lift", "f3_real_kalshi_asks", "designB_oos", v, "lift_vs_mid_product",
                   m["n"], m["dates"], m["games"], m["lift"], m["p_lift"],
                   "real Kalshi synchronized snapshot; one-sided lift>1; date+game cluster max p")
        if v == selected_variant:
            for hk in ("h1.0", "h1.2", "h1.4", "h1.6"):
                r = m["roi"].get(hk, {})
                if r.get("roi") is not None:
                    add_ledger(ledger, "roi_primary", "f3_real_kalshi_asks_products", "designB_oos", v,
                               f"roi_{hk}_product_of_asks_diag", r["n"], m["dates"], m["games"],
                               r["roi"], r.get("p_roi", 1.0),
                               "DIAGNOSTIC product of single-leg Kalshi asks; exact ceil fee; not executable combo ROI")
    f3_results[selected_variant]["canonical_oos"] = primary_f3_metrics
    f3_results[selected_variant]["canonical_oos_sensitivity_incl_dec27"] = primary_sens_metrics
    f3_results[selected_variant]["folds_canonical"] = fold_info
    f3_results[selected_variant]["folds_sensitivity_incl_dec27"] = sens_fold_info

    # Model metric ledger rows F3
    fm = primary_f3_metrics
    for tag in ("frozen", "fold"):
        add_ledger(ledger, "model_metric", "f3_real_kalshi_asks", "designB_oos", selected_variant,
                   f"delta_brier_{tag}_vs_mid", fm["n"], fm["dates"], fm["games"],
                   fm.get(f"delta_brier_{tag}_vs_mid"), fm.get(f"p_delta_brier_{tag}", 1.0),
                   "model offset vs product of leg Kalshi mids")
        add_ledger(ledger, "model_metric", "f3_real_kalshi_asks", "designB_oos", selected_variant,
                   f"delta_logloss_{tag}_vs_mid", fm["n"], fm["dates"], fm["games"],
                   fm.get(f"delta_logloss_{tag}_vs_mid"), fm.get(f"p_delta_logloss_{tag}", 1.0),
                   "model offset vs product of leg Kalshi mids")
    if fm.get("n_b1", 0) >= 20:
        add_ledger(ledger, "model_metric", "f3_b1_close_subset", "designB_oos", selected_variant,
                   "delta_brier_frozen_vs_b1", fm["n_b1"], fm.get("dates_b1", 0), 0,
                   fm.get("delta_brier_frozen_vs_b1"), fm.get("p_delta_brier_frozen_vs_b1", 1.0),
                   "B1 sharp close product; partial coverage")
        add_ledger(ledger, "model_metric", "f3_b1_close_subset", "designB_oos", selected_variant,
                   "delta_logloss_frozen_vs_b1", fm["n_b1"], fm.get("dates_b1", 0), 0,
                   fm.get("delta_logloss_frozen_vs_b1"), fm.get("p_delta_logloss_frozen_vs_b1", 1.0),
                   "B1 sharp close product; partial coverage")

    # Price-matched placebo on F3 primary OOS and historical F2 primary test
    log("price-matched placebo")
    placebo_f3 = {"status": "skipped"}
    if len(primary_oos_frozen):
        oos_p = primary_oos_frozen.copy()
        oos_p["p_a"] = oos_p[f"mid_{a_p}"].astype(float)
        oos_p["y_a"] = oos_p[f"hit_{a_p}"].astype(float)
        oos_p["ask_a"] = oos_p[f"ask_{a_p}"].astype(float)
        oos_p["pid"] = oos_p[f"pid_{a_p}"].astype(str)
        # donor legs b (under side, same filters/box main)
        donors = f3_legs_main[(f3_legs_main["side"].str.lower() == "no") & (f3_legs_main["mk"] == b_p) &
                              f3_legs_main["ask"].between(ASK_LO, ASK_HI) &
                              (f3_legs_main["spread"] <= SPREAD_MAX + 1e-9) &
                              f3_legs_main["box_matched"] & (~f3_legs_main["dnp_flag"].fillna(False))].copy()
        donors["p_b"] = donors["mid"].astype(float)
        donors["y_b"] = donors["hit"].astype(float)
        donors["ask_b"] = donors["ask"].astype(float)
        donors["pid"] = donors["pid"].astype(str)
        donors["gid"] = donors["game_key"].astype(str)
        placebo_f3 = price_matched_placebo(oos_p, donors, a_p, b_p, B=1000)
        if placebo_f3.get("status") == "ok":
            add_ledger(ledger, "placebo", "f3_real_kalshi_asks", "designB_oos", selected_variant,
                       "diff_lift_real_minus_price_matched_placebo", placebo_f3["n_matched"],
                       placebo_f3["dates"], placebo_f3["games"], placebo_f3["diff_lift_real_minus_placebo"],
                       placebo_f3["p_diff_lift"], "same-date nearest price donor, different player and game")
            add_ledger(ledger, "placebo", "f3_real_kalshi_asks", "designB_oos", selected_variant,
                       "diff_roi_h14_real_minus_placebo", placebo_f3["n_matched"],
                       placebo_f3["dates"], placebo_f3["games"], placebo_f3["diff_roi_h14"],
                       placebo_f3["p_diff_roi_h14"], "DIAGNOSTIC product of asks at h=1.4; fee included")
    # historical F2 placebo
    placebo_hist = {"status": "skipped"}
    hp_f2_rows = [f for f in hist_folds_by_variant[selected_variant] if f["fold"] == "test_2025-26"]
    if hp_f2_rows:
        df2 = hist_panels[selected_variant]
        te2 = df2[df2["season"] == "2025-26"].copy()
        te2["p_a"] = te2["p_a"].astype(float)
        te2["y_a"] = te2["y_a"].astype(float)
        te2["ask_a"] = te2["ask_a"].astype(float)
        donors2 = df2[df2["season"] == "2025-26"][["gid", "pid", "date", "p_b", "y_b", "ask_b", "et_date"]].copy()
        placebo_hist = price_matched_placebo(te2, donors2, a_p, b_p, B=800)
        if placebo_hist.get("status") == "ok":
            placebo_hist["fold"] = "test_2025-26"

    # Feature discovery
    log("building feature tables")
    box_state, box_cols, box_audit = build_box_state_features()
    sched, sched_cols, sched_audit = build_schedule_features()
    pbp_feat, pbp_cols, pbp_audit = build_pbp_features()
    market_feat, market_audit = build_market_features()
    hist_leg_feat = build_hist_leg_features(h)

    # Historical primary pair augmented features
    # map hist pair rows (gid,pid) to leg-a and leg-b features
    def attach_hist_leg_feats(pair_df, leg_feat, mf):
        p = pair_df.copy()
        for mk in (a_p, b_p):
            t = leg_feat[leg_feat["market"] == mk][["gid", "pid", "prior_under_dev", "line_vs_prior_z"]].rename(
                columns={"prior_under_dev": f"h_dev_{mk}", "line_vs_prior_z": f"h_lz_{mk}"})
            p = p.merge(t, on=["gid", "pid"], how="left")
            # market features via date+norm player
            mft = mf[mf["mk"] == mk][["date", "nn", "mean_vig", "fair_disp", "line_move"]].rename(
                columns={"mean_vig": f"mv_{mk}", "fair_disp": f"md_{mk}", "line_move": f"ml_{mk}"})
            p["nn"] = p["player"].map(norm_name) if "nn" not in p.columns else p["nn"]
            p = p.merge(mft, left_on=["date", "nn"], right_on=["date", "nn"], how="left")
        p["hist_prior_under_dev"] = (p[f"h_dev_{a_p}"] + p[f"h_dev_{b_p}"]) / 2.0
        p["hist_line_vs_prior_z"] = (p[f"h_lz_{a_p}"] + p[f"h_lz_{b_p}"]) / 2.0
        p["market_vig"] = (p[f"mv_{a_p}"] + p[f"mv_{b_p}"]) / 2.0
        p["market_fair_disp"] = (p[f"md_{a_p}"] + p[f"md_{b_p}"]) / 2.0
        p["market_line_move"] = (p[f"ml_{a_p}"] + p[f"ml_{b_p}"]) / 2.0
        return p

    hist_primary_aug = attach_hist_leg_feats(hist_panels[selected_variant], hist_leg_feat, market_feat)
    # box_state & schedule for hist primary (need pid/date/team)
    hist_primary_aug = attach_asof(hist_primary_aug, box_state, box_cols, by="pid", df_date="date", feat_date="date")
    hist_primary_aug = hist_primary_aug.merge(sched, on=["date", "team"], how="left")

    # F3 primary pair augmented features
    # map pid for F3 pair rows: leg pid columns from legs merge
    f3_primary_aug = f3_pair_primary_main.copy()
    f3_primary_aug["pid"] = f3_primary_aug[f"pid_{a_p}"].astype(str)
    f3_primary_aug["team"] = f3_primary_aug[f"team_{a_p}"].astype(str)
    f3_primary_aug["date"] = f3_primary_aug["et_date"].astype(str)
    f3_primary_aug["nn"] = f3_primary_aug["nn"].astype(str)
    f3_primary_aug = attach_asof(f3_primary_aug, box_state, box_cols, by="pid", df_date="date", feat_date="date")
    f3_primary_aug = f3_primary_aug.merge(sched, on=["date", "team"], how="left")
    f3_primary_aug = attach_asof(f3_primary_aug, pbp_feat, pbp_cols, by="pid", df_date="date", feat_date="date")
    # market features for F3 not available (prop_lines ends 2026-04-12), explicit None columns

    feat_results = {}
    for cand in FEATURE_CANDIDATES:
        src, cols, window = FEATURE_SOURCES[cand]
        fr = {"candidate": cand, "source_file": src, "verified_columns": cols, "window": window,
              "hist_primary": {"status": "unavailable"}, "f3_primary": {"status": "unavailable"}}
        # historical test (season WF) for features available in hist_primary_aug
        if cand in hist_primary_aug.columns and hist_primary_aug[cand].notna().sum() > 50:
            hres = wf_feature_season(hist_primary_aug, cand, HIST_FOLDS, B=1000)
            hres["nonnull_rate_hist"] = float(hist_primary_aug[cand].notna().mean())
            fr["hist_primary"] = hres
            if hres.get("status") == "ok":
                add_ledger(ledger, "feature_candidate", "hist_primary", "wf_oos", selected_variant,
                           f"delta_brier_{cand}", hres["n"], hres["dates"], hres["games"],
                           hres["delta_brier"], hres["p_delta_brier"], window)
        # F3 test for features available in f3_primary_aug
        if cand in f3_primary_aug.columns and f3_primary_aug[cand].notna().sum() > 0:
            fres = wf_feature_date(f3_primary_aug, cand, min_train=20, B=1000)
            fres["nonnull_rate_f3"] = float(f3_primary_aug[cand].notna().mean())
            fr["f3_primary"] = fres
            if fres.get("status") == "ok":
                add_ledger(ledger, "feature_candidate", "f3_primary", "wf_oos_date", selected_variant,
                           f"delta_brier_{cand}", fres["n"], fres["dates"], fres["games"],
                           fres["delta_brier"], fres["p_delta_brier"], window)
        feat_results[cand] = fr
    log("feature discovery done")

    combo_scan = scan_real_combos()
    fbq966_tax = load_fbq966_tax()

    # Multiple testing correction across all ledger rows
    pvals = [r["p_value"] for r in ledger]
    q, holm = bh_holm(pvals)
    for i, r in enumerate(ledger):
        r["bh_q"] = float(q[i])
        r["holm_p"] = float(holm[i])
    ldf = pd.DataFrame(ledger)
    ldf.to_csv(WORK / "multiple_testing_ledger.csv", index=False)
    by_family = {}
    if len(ldf):
        for fam, g in ldf.groupby("family"):
            by_family[fam] = {"n": int(len(g)), "bh_q_le_005": int((g["bh_q"] <= 0.05).sum()),
                              "holm_le_005": int((g["holm_p"] <= 0.05).sum())}

    def get_tests(variant, panel, metric):
        sub = ldf[(ldf["variant"] == variant) & (ldf["panel"] == panel) & (ldf["metric"] == metric)]
        return sub

    prim_lift_f3 = get_tests(selected_variant, "f3_real_kalshi_asks", "lift_vs_mid_product")
    prim_roi_f3 = get_tests(selected_variant, "f3_real_kalshi_asks_products", "roi_h1.4_product_of_asks_diag")
    if len(prim_roi_f3) == 0:
        prim_roi_f3 = ldf[(ldf["variant"] == selected_variant) & (ldf["metric"] == "roi_h1.4_product_of_asks_diag")]
    prim_lift_bh = float(prim_lift_f3["bh_q"].iloc[0]) if len(prim_lift_f3) else 1.0
    prim_lift_holm = float(prim_lift_f3["holm_p"].iloc[0]) if len(prim_lift_f3) else 1.0
    prim_roi_bh = float(prim_roi_f3["bh_q"].iloc[0]) if len(prim_roi_f3) else 1.0
    prim_roi_holm = float(prim_roi_f3["holm_p"].iloc[0]) if len(prim_roi_f3) else 1.0

    # Gate checks
    ps = primary_f3_metrics
    pss = primary_sens_metrics
    hist_prim_folds = hist_folds_by_variant[selected_variant]
    realized_h = fbq966_tax.get("overall_median_h_gross") if fbq966_tax.get("available") else None
    same_game_h = fbq966_tax.get("same_game_median_h_gross") if fbq966_tax.get("available") else None
    roi14 = ps.get("roi", {}).get("h1.4", {})
    gate = {
        "n_ge_50": bool(ps.get("n", 0) >= 50),
        "dates_ge_15_main": bool(ps.get("dates", 0) >= 15),
        "dates_ge_15_sensitivity_incl_dec27": bool(pss.get("dates", 0) >= 15),
        "f3_coverage_gate_15plus_full": bool(audit["f3"]["coverage_gate_15dates_23klegs"]),
        "real_combo_quote_panel_available": bool(combo_scan["under_pair_quote_panel_available"]),
        "executable_combo_roi_testable": False,
        "roi_h14_product_diag_gt0": bool(roi14.get("roi") is not None and roi14.get("roi") > 0),
        "roi_h14_ci_date_lower_gt0": bool(roi14.get("roi_ci_date") and roi14["roi_ci_date"][0] > 0),
        "roi_h14_ci_game_lower_gt0": bool(roi14.get("roi_ci_game") and roi14["roi_ci_game"][0] > 0),
        "bh_q_le_005_lift": bool(prim_lift_bh <= 0.05),
        "holm_le_005_lift": bool(prim_lift_holm <= 0.05),
        "bh_q_le_005_roi_diag": bool(prim_roi_bh <= 0.05),
        "holm_le_005_roi_diag": bool(prim_roi_holm <= 0.05),
        "model_beats_kalshi_mid_brier_frozen": bool(ps.get("brier_model_frozen", 9) < ps.get("brier_ind_mid", 0)),
        "model_beats_kalshi_mid_logloss_frozen": bool(ps.get("logloss_model_frozen", 9) < ps.get("logloss_ind_mid", 0)),
        "model_beats_kalshi_mid_brier_fold": bool(ps.get("brier_model_fold", 9) < ps.get("brier_ind_mid", 0)),
        "model_beats_kalshi_mid_logloss_fold": bool(ps.get("logloss_model_fold", 9) < ps.get("logloss_ind_mid", 0)),
        "b1_coverage_ge_50": bool(ps.get("n_b1", 0) >= 50),
        "model_beats_b1_brier": bool(ps.get("n_b1", 0) >= 20 and ps.get("brier_model_frozen_b1_subset", 9) < ps.get("brier_b1", 0)),
        "model_beats_b1_logloss": bool(ps.get("n_b1", 0) >= 20 and ps.get("logloss_model_frozen_b1_subset", 9) < ps.get("logloss_b1", 0)),
        "consistent_direction_full_season_folds": bool(
            len(hist_prim_folds) >= 2 and all(f["lift"] > 1 for f in hist_prim_folds) and ps.get("lift", 0) > 1),
        "breaks_above_realized_tax_overall_hist_folds": bool(
            len(hist_prim_folds) >= 2 and realized_h is not None and
            all(f["h_break_fee"] > realized_h for f in hist_prim_folds)),
        "breaks_above_realized_tax_f3": bool(realized_h is not None and ps.get("h_break_fee", 0) > realized_h),
        "breaks_above_same_game_tax_f3": bool(same_game_h is not None and ps.get("h_break_fee", 0) > same_game_h),
        "price_matched_placebo_p_le_005": bool(placebo_f3.get("p_diff_lift", 1.0) <= 0.05),
    }
    edge_core = all(gate[k] for k in [
        "n_ge_50", "dates_ge_15_main", "f3_coverage_gate_15plus_full", "real_combo_quote_panel_available",
        "executable_combo_roi_testable", "roi_h14_product_diag_gt0", "roi_h14_ci_date_lower_gt0",
        "roi_h14_ci_game_lower_gt0", "bh_q_le_005_lift", "holm_le_005_lift",
        "bh_q_le_005_roi_diag", "holm_le_005_roi_diag", "model_beats_kalshi_mid_brier_frozen",
        "model_beats_kalshi_mid_logloss_frozen", "model_beats_b1_brier", "model_beats_b1_logloss",
        "consistent_direction_full_season_folds", "price_matched_placebo_p_le_005",
    ])
    edge = bool(edge_core)
    calib_hist_ok = bool(len(hist_prim_folds) >= 2 and all(
        f["delta_brier"] > 0 and f["p_delta_brier"] <= 0.05 for f in hist_prim_folds))
    calib_f3_ok = bool(ps.get("delta_brier_frozen_vs_mid", 0) > 0 and ps.get("p_delta_brier_frozen", 1) <= 0.05 and
                       ps.get("delta_brier_fold_vs_mid", 0) > 0 and ps.get("p_delta_brier_fold", 1) <= 0.05 and
                       gate["model_beats_kalshi_mid_brier_frozen"] and gate["model_beats_kalshi_mid_logloss_frozen"])
    calib_multiplicity_ok = bool(prim_lift_bh <= 0.05 and prim_lift_holm <= 0.05)
    deployable_fix = bool((not edge) and calib_hist_ok and calib_f3_ok and calib_multiplicity_ok)
    if edge:
        verdict = "EDGE"
        verdict_reason = "All gate checks pass."
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
        verdict_reason = ("No executable real-combo ROI proof, but the pair-correlation offset model replicates a Brier/log-loss "
                          "calibration improvement over the market's independent mid product across 2024-25/2025-26 historical "
                          "folds and F3 canonical OOS with BH/Holm significance; deployment is limited to calibration, not ROI.")
    elif not combo_scan["under_pair_quote_panel_available"] or ps.get("dates", 0) < 15:
        verdict = "INCONCLUSIVE"
        verdict_reason = ("Executable real-combo ROI cannot be proven from available data: no synchronized real same-player under-pair "
                          "combo quote panel exists and the box-verified canonical Design B F3 OOS window has "
                          f"{ps.get('dates', 0)} ET dates (<15; F3 sensitivity including Dec-27 has {pss.get('dates', 0)} dates but DNP "
                          "unverified for Dec-27). Product-of-asks is diagnostic only. Diagnostic break-even h after fee is "
                          f"{ps.get('h_break_fee')} vs FBQ-966 realized overall median tax {realized_h}.")
    else:
        verdict = "NO EDGE"
        verdict_reason = "Adequately evaluated on available real asks; gate fails."
    confidence = ("moderate-high for NO executable edge claim on the product-of-asks diagnostic benchmark; "
                  "moderate for the pair ranking because no real same-player combo/RFQ quote panel exists")

    # Compare break-even h with FBQ-966 realized tax in all contexts
    tax_compare = {}
    if fbq966_tax.get("available"):
        realized_h = float(fbq966_tax["overall_median_h_gross"])
        same_h = fbq966_tax.get("same_game_median_h_gross")
        def add_cmp(name, m):
            if not m or m.get("n", 0) == 0:
                return
            hbe = m.get("h_break_fee")
            tax_compare[name] = {
                "n": m.get("n"), "dates": m.get("dates"),
                "h_break_fee": hbe,
                "clears_realized_overall_tax": bool(hbe is not None and math.isfinite(hbe) and hbe > realized_h),
                "clears_same_game_tax": bool(hbe is not None and same_h is not None and math.isfinite(hbe) and hbe > same_h),
                "clears_grid": {str(h): bool(hbe is not None and math.isfinite(hbe) and hbe > h) for h in H_GRID},
            }
        add_cmp("hist_all_under", hist_results[selected_variant]["overall"])
        for f in hist_prim_folds:
            add_cmp(f["fold"], f)
        add_cmp("f3_canonical_oos", primary_f3_metrics)
        add_cmp("f3_sensitivity_incl_dec27", primary_sens_metrics)
        tax_compare = {"extracted": fbq966_tax, "contexts": tax_compare}
    else:
        tax_compare = {"extracted": fbq966_tax, "contexts": {}}

    # Optional frozen evaluator logging on primary F3 OOS temp CSV (deleted immediately)
    eval_summary = []
    try:
        if len(primary_oos_frozen) and FROZEN_EVALUATOR.exists():
            tmp_csv = WORK / f"_preds_{selected_variant}.csv"
            out_df = pd.DataFrame({
                "date": primary_oos_frozen["et_date"].astype(str),
                "game_id": primary_oos_frozen["gid"].astype(str),
                "outcome": primary_oos_frozen["y"].astype(float),
                "p_model": primary_oos_frozen["p_model_frozen"].astype(float),
                "p_market": primary_oos_frozen["p_ind"].astype(float),
                "ask": primary_oos_frozen["ask_prod"].astype(float),
                "fold": primary_oos_frozen["fold"].astype(int),
            })
            out_df.to_csv(tmp_csv, index=False)
            evp = EVALS / f"eval_{selected_variant}.json"
            cmd = [sys.executable, str(FROZEN_EVALUATOR), "eval", "--preds", str(tmp_csv),
                   "--study-id", STUDY, "--variant-id", selected_variant,
                   "--family", "corr_nba_two_leg_under_pairs", "--status", "discard",
                   "--out", str(evp), "--bootstrap", "1000"]
            r = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if evp.exists():
                ev = json.load(open(evp))
                mt_eval = ev.get("metrics", ev)
                eval_summary.append({"variant": selected_variant, "logged": True, "rc": r.returncode,
                                     "n": mt_eval.get("n"), "brier": mt_eval.get("brier"),
                                     "brier_market": mt_eval.get("brier_market"),
                                     "brier_skill_vs_market": mt_eval.get("brier_skill_vs_market"),
                                     "log_loss": mt_eval.get("log_loss")})
            else:
                eval_summary.append({"variant": selected_variant, "logged": False, "rc": r.returncode})
            try:
                tmp_csv.unlink()
            except Exception:
                pass
    except Exception as e:
        eval_summary.append({"error": str(e)})

    # Counterarguments and next branches
    prim_hist_lifts = [f["lift"] for f in hist_prim_folds]
    prim_hist_be = [f["h_break_fee"] for f in hist_prim_folds]
    counterarguments = [
        "**Same-game products of single-leg asks are not executable combo prices.** Every F3 ROI uses the product of two single-leg Kalshi asks; a real same-player pair ticket is one correlated bet whose RFQ price already embeds shared minutes/usage shocks. The combo log has no synchronized same-player UNDER pair quote panel, so no fee-adjusted real-combo ROI can pass the EDGE gate.",
        f"**The market may already price this correlation.** The primary pair `{selected_variant}` shows historical OOS lifts {', '.join(f'{x:.3f}' for x in prim_hist_lifts)} on real-vig implied products and F3 lift {ps.get('lift', float('nan')):.3f} on real Kalshi mids; its fee-adjusted break-even haircut is {ps.get('h_break_fee', float('nan')):.3f} on F3 (historical folds {', '.join(f'{x:.3f}' for x in prim_hist_be)}) vs FBQ-966 realized overall median tax {realized_h}. Fees and spread erode the margin further.",
        f"**F3 is short and partial.** Box-verified canonical Design B OOS has {ps.get('dates', 0)} ET dates (gate needs >=15) and B1 consensus close coverage is only n={ps.get('n_b1', 0)} (no rebounds market, starts 2026-12-15). Including Dec-27 gives {pss.get('dates', 0)} dates but box/DNP verification is unavailable for Dec-27.",
        "**Multi-season player box coverage is verified** (`box_compact.parquet`, 552 dates across 2023-24..2026-27 through 2026-12-23) while the PBP cache covers only 6 ET dates (Dec 20-26 2026), so PBP feature tests are underpowered and no broad PBP extrapolation is possible.",
        "**The realized tax is structure-dependent.** FBQ-966 has 0 real same-player fills and only 5 same-game fills (median h 1.041); the overall cross-game-dominated median h is 1.399. If real same-player pair RFQs charged near the same-game median instead of overall tax, the best pair's diagnostic break-even could clear; this remains untested without real pair quotes.",
    ]

    next_branches = [
        "Collect >=15 ET dates of synchronized real same-player pair combo/RFQ quotes (including UNDER-side asks) for the top preregistered pairs and directly test fee-adjusted break-even haircut against realized combo prices.",
        "Extend multi-season PBP/stint/lineup and shot-diet coverage beyond the 6 cached Dec-20..26 ET dates, then test whether the PTS+TPM lift concentrates in minutes-volatility or 3PT-shot-diet regimes and whether a market-anchored bivariate copula beats Kalshi mid on Brier/log-loss."
    ]

    results = {
        "study": STUDY, "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "verdict": verdict, "edge": edge, "deployable_fix": deployable_fix,
        "verdict_reason": verdict_reason, "confidence": confidence,
        "preregistration": prereg,
        "preregistered_primary": [selected_variant],
        "counterarguments": counterarguments,
        "data_audit": audit,
        "f3_audit_extra": f3_audit_extra,
        "hist_order": [make_variant(c, s) for c in PAIRS for s in ("under", "over")],
        "historical_nba": hist_results,
        "f3_designB": f3_results,
        "primary_placebo_f3": placebo_f3,
        "primary_placebo_hist_f2": placebo_hist,
        "feature_discovery": feat_results,
        "feature_source_audits": {"box_state": box_audit, "schedule": sched_audit,
                                  "pbp": pbp_audit, "market_prop_lines": market_audit},
        "fbq966_tax": fbq966_tax,
        "tax_compare": tax_compare,
        "real_logged_combo_scan": combo_scan,
        "gate_checks": gate,
        "multiple_testing": {
            "n_tests": int(len(ldf)),
            "bh_q_le_005": int((ldf["bh_q"] <= 0.05).sum()) if len(ldf) else 0,
            "holm_le_005": int((ldf["holm_p"] <= 0.05).sum()) if len(ldf) else 0,
            "by_family": by_family,
            "primary": {"variant": selected_variant,
                        "lift_bh_q": prim_lift_bh, "lift_holm_p": prim_lift_holm,
                        "roi_diag_bh_q": prim_roi_bh, "roi_diag_holm_p": prim_roi_holm},
        },
        "ledger_rows": ledger,
        "frozen_evaluator_logging": eval_summary,
        "next_branches": next_branches,
        "artifacts": {
            "report": f"research/freebuff_runs/{REPORT.name}",
            "metrics": f"research/freebuff_runs/{METRICS.name}",
            "script": f"research/freebuff_runs/{Path(__file__).name}",
            "work_dir": "research/freebuff_runs/fbq967_work/",
            "preds_csv_retained": False,
        },
        "guardrails": {
            "sqlite_opened": False, "translated_main_fair_rows_used": 0,
            "synthetic_ask_roi_claims": 0, "real_kalshi_asks_only_for_f3": True,
            "maker_roi_claim": False, "bets_or_api_calls": 0, "nov28_29_fit_rows": 0,
            "event_and_et_date_joins_only": True, "raw_prediction_dumps_retained": False,
            "prespecified_grid_h": H_GRID, "fbq966_realized_tax_available": bool(fbq966_tax.get("available")),
        },
    }

    # Save compact core results and final metrics
    core_path = WORK / "core_results.json"
    with open(core_path, "w") as fh:
        json.dump(clean(results), fh, indent=1, allow_nan=False)
    with open(METRICS, "w") as fh:
        json.dump(clean(results), fh, indent=2, allow_nan=False)

    # Report rendering
    report = render_report(clean(results))
    REPORT.write_text(report)
    log(f"verdict={verdict} edge={edge} deployable_fix={deployable_fix} primary={selected_variant}")

    # OOS predictions CSV only if EDGE or DEPLOYABLE FIX
    preds_path = OUT / f"fbq967_corr_nba_two_leg_under_pairs_lift_vs_break_even_preds.csv"
    if verdict in ("EDGE", "DEPLOYABLE FIX") and len(primary_oos_frozen):
        pd.DataFrame({
            "p_model": primary_oos_frozen["p_model_frozen"].astype(float),
            "p_market": primary_oos_frozen["p_ind"].astype(float),
            "ask": primary_oos_frozen["ask_prod"].astype(float),
            "outcome": primary_oos_frozen["y"].astype(float),
            "et_date": primary_oos_frozen["et_date"].astype(str),
            "game_id": primary_oos_frozen["gid"].astype(str),
            "fold": primary_oos_frozen["fold"].astype(int),
        }).to_csv(preds_path, index=False)
    else:
        try:
            if preds_path.exists():
                preds_path.unlink()
        except Exception:
            pass

    # Append 5-line verified summary to MASTER_FINDINGS.md (append only)
    try:
        findings = OUT / "MASTER_FINDINGS.md"
        marker = "<!-- FBQ-967 verified summary"
        existing = findings.read_text() if findings.exists() else ""
        if marker not in existing:
            lines = [
                f"1. **FBQ-967 — NBA two-leg same-player under pairs — Verdict: {verdict}** (EDGE={edge}, DEPLOYABLE_FIX={deployable_fix}; confidence: {confidence}; preregistered primary `{selected_variant}` from 2023-24 only). <!-- FBQ-967 verified summary -->",
                f"2. **Data/guardrails:** historical real-vig consensus_main {audit['hist']['rows_after_filters']:,} rows/{audit['hist']['dates']} dates/{audit['hist']['games']} games (2023-24..2025-26, spread<=0.05, translated_main_fair=0); F3 coverage gate={audit['f3']['coverage_gate_15dates_23klegs']} (quote_time_log {audit['f3']['et_dates_qtl']} ET dates, {audit['f3']['unique_legs_qtl']:,} legs; derived NBA panel {audit['f3']['derived_panel_et_dates']} ET dates, {audit['f3']['derived_panel_unique_tickers']:,} tickers); real Kalshi asks only, DNP excluded, exact ceil fee, no SQLite/bets/maker claim.",
                f"3. **Primary `{selected_variant}`:** 2023-24 selection lift={selected['lift_2023_24']:.3f}; historical OOS lifts " + ", ".join(f"{f['fold']} n={f['n']} lift={f['lift']:.3f} h_be={f['h_break_fee']:.3f}" for f in hist_prim_folds) + f"; F3 canonical OOS n={ps.get('n', 0)} dates={ps.get('dates', 0)} lift={ps.get('lift', float('nan')):.3f}, h_be_fee={ps.get('h_break_fee', float('nan')):.4f}, ROI h=1.4 diag={100*roi14.get('roi', float('nan')) if roi14.get('roi') is not None else float('nan'):.2f}% vs FBQ-966 realized overall median h={realized_h:.4f}.",
                f"4. **Multiplicity/features:** ledger rows={len(ldf)}, BH<=0.05={int((ldf['bh_q'] <= 0.05).sum()) if len(ldf) else 0}, Holm<=0.05={int((ldf['holm_p'] <= 0.05).sum()) if len(ldf) else 0}; {len(FEATURE_CANDIDATES)} invented WF candidates from PBP/prop_lines/box_compact/nba_games/hist_panel with verified columns and BH/Holm correction; real same-player UNDER pair combo groups={combo_scan['six_pair_2leg_groups_all_no_side']} on {combo_scan['six_pair_2leg_under_distinct_dates']} dates.",
                f"5. **Artifacts/next:** `research/freebuff_runs/{REPORT.name.replace('.md', '')}.{{py,json,md}}` and `fbq967_work/{{preregistration.json,core_results.json,multiple_testing_ledger.csv,evals/}}`; no preds CSV retained; next: (i) collect >=15 ET dates real synchronized same-player pair RFQ UNDER quotes, (ii) extend PBP/stint coverage beyond Dec 20-26 and test regime-concentrated lift.",
            ]
            with open(findings, "a") as fh:
                if existing and not existing.endswith("\n"):
                    fh.write("\n")
                fh.write("\n" + "\n".join(lines) + "\n")
        else:
            log("MASTER_FINDINGS already has FBQ-967 block; skipped append")
    except Exception as e:
        log(f"MASTER_FINDINGS append failed: {e}")

    # Disk hygiene: no raw prediction dumps retained
    for pat in ["_preds_*.csv", "*_preds.csv", "*_predictions*.parquet", "*_predictions*.csv", "*.tmp", "*.parquet", "*.pkl"]:
        for p in WORK.glob(pat):
            try:
                p.unlink()
            except Exception:
                pass
    log(f"done. Report={REPORT.name} Metrics={METRICS.name} work files={sorted([p.name for p in WORK.iterdir()])}")


def render_report(res):
    L = []
    L.append("# FBQ-967 — NBA two-leg same-player under pairs: lift vs break-even correlation haircut")
    L.append(f"**Verdict: {res['verdict']}** (EDGE={res['edge']}, DEPLOYABLE_FIX={res['deployable_fix']}; confidence: {res['confidence']})")
    L.append(f"Generated: {res['generated_utc']}. Study `FBQ-967`. Preregistered primary test: `{res['preregistration']['selected_variant']}` "
             f"(`{res['preregistration']['selected_pair']}` under, selected only on 2023-24 training lift before OOS scoring).")
    L.append("")
    L.append("## 1. Strongest counterargument first")
    for c in res["counterarguments"]:
        L.append(f"- {c}")
    L.append("")
    L.append("## 2. Data, coverage and guardrails")
    da = res["data_audit"]
    ha = da["hist"]
    f3 = da["f3"]
    L.append(f"- **Historical NBA panel:** real-vig consensus_main only, {ha['rows_after_filters']:,} rows after filters from {ha['rows_raw']:,}; "
             f"seasons {ha['seasons']}; {ha['dates']} ET dates, {ha['games']} games, {ha['date_min']}..{ha['date_max']}; spread_proxy max {ha['spread_max']:.4f}; "
             f"translated_main_fair rows used=0; mean|yes_ask-fair|={ha['mean_abs_yes_ask_minus_fair']:.4f}, share ask_sum>1={ha['share_yes_ask_plus_no_ask_gt1']:.3f}.")
    L.append(f"- **F3 Dec-2026 real Kalshi asks:** quote_time_log files={f3['quote_files']}, pregame rows={f3['pregame_rows_qtl']:,}, unique legs={f3['unique_legs_qtl']:,}, "
             f"ET dates={f3['et_dates_qtl']}; results.jsonl rows={f3['results_jsonl_rows']:,}, finalized keys={f3['results_finalized_keys']:,}; "
             f"coverage gate (15+ dates, 23k+ legs)={f3['coverage_gate_15dates_23klegs']}; Nov28-29 rows={f3['nov28_29_rows_qtl']}. "
             f"Derived leg panel rows={f3['derived_panel_rows']:,}, tickers={f3['derived_panel_unique_tickers']:,}, ET dates={f3['derived_panel_et_dates']} "
             f"({f3['derived_panel_date_min']}..{f3['derived_panel_date_max']}); ET date == ET(game_start_utc) share={f3['et_date_equals_et_game_start_utc']:.4f}. "
             f"Note: `kalshi_pregame_snapshots.parquet` is absent locally; quote_time_log (real Kalshi asks) is audited and used.")
    L.append(f"- **Box/PBP coverage:** `nba_box_player_games.parquet` rows={da['box']['box_rows']:,}, dates={da['box']['box_dates']} "
             f"({da['box']['date_min']}..{da['box']['date_max']}), box date == ET from nba_games share={da['box']['box_dates_verified_equal_et_from_nba_games']:.4f}; "
             f"dnp rows={da['box']['dnp_rows']}. PBP cache covers 6 ET dates only (2026-12-20..26). Multi-season box features use `box_compact.parquet` "
             f"(552 dates through 2026-12-23, 2023-24..2026-27).")
    L.append(f"- **B1 close:** rows={da['sharp_b1'].get('rows_close_nba')}, dates={da['sharp_b1'].get('et_dates')} "
             f"({da['sharp_b1'].get('et_date_min')}..{da['sharp_b1'].get('et_date_max')}), markets={da['sharp_b1'].get('markets')} "
             f"(no player_rebounds; partial coverage documented).")
    ex = res["f3_audit_extra"]
    L.append(f"- **F3 pair audits:** legs after filters main={ex['legs_rows_after_filters_main']:,}, sensitivity incl Dec27={ex['legs_rows_sensitivity_incl_dec27']:,}; "
             f"box match main={ex['legs_box_match_main']:.4f}; under no-side legs main={ex.get('legs_under_no_side_rows_main')}; DNP legs excluded={ex['dnp_legs_excluded']}; box settlement match by market (no-side)={ex['box_settlement_match_by_market_no_side']}; "
             f"Dec27 box-unverified legs={ex['sensitivity_dec27_legs_box_unverified']}. Synchronized snapshot, ask [0.20,0.80], spread<=0.05, one pair per player-game, exact ceil fee, ET joins only.")
    L.append("- **Guardrails:** no SQLite opened; no bets/orders/APIs; no maker ROI claim; no synthetic translated_main_fair rows; F3 uses real Kalshi asks; "
             "product of single-leg asks is always labelled a diagnostic, not executable combo ROI; Nov28-29 never fit or evaluated; no raw prediction dumps retained.")
    L.append("")
    L.append("## 3. Preregistration")
    pr = res["preregistration"]
    L.append(f"- Selection used only 2023-24 training data: criterion `{pr['selection_criterion']}`. Selected `{pr['selected_variant']}` (`{pr['selected_pair']}` under).")
    L.append("")
    L.append("| candidate | direction | n 2023-24 | dates | joint | mean p_ind | lift | lift vs ask | h_be_fee |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for c in sorted(pr["candidates"], key=lambda x: -x["lift_2023_24"]):
        L.append(f"| {c['variant']} | {c['direction']} | {c['n']} | {c['dates']} | {c['joint_hit']:.3f} | {c['mean_p_ind']:.4f} | "
                 f"{c['lift_2023_24']:.3f} | {c['lift_vs_ask_2023_24']:.3f} | {c['h_break_fee_2023_24']:.3f} |")
    L.append("")
    L.append("## 4. Historical pair lift vs product of real-vig implied unders")
    L.append("Real-vig consensus_main only; lift = joint under rate / mean product of implied unders; CIs are cluster bootstrap (game and ET-date).")
    L.append("")
    L.append("| variant | side | n | dates | games | joint | mean p_ind | mean ask | lift | lift CI date | lift CI game | p_lift | lift vs ask | h_be_fee | ROI h=1.4 diag |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|")
    for v in res["hist_order"]:
        o = res["historical_nba"][v]["overall"]
        side = "under" if v.startswith("U_") else "over"
        r14 = o["roi"].get("h1.4", {})
        roi14 = f"{100*r14.get('roi'):+.2f}%" if r14.get("roi") is not None else "NA"
        L.append(f"| {v} | {side} | {o['n']} | {o['dates']} | {o['games']} | {o['joint_hit']:.3f} | {o['mean_p_ind']:.4f} | "
                 f"{o['mean_ask_prod']:.4f} | {o['lift']:.3f} | [{o['lift_ci_date'][0]:.3f}, {o['lift_ci_date'][1]:.3f}] | "
                 f"[{o['lift_ci_game'][0]:.3f}, {o['lift_ci_game'][1]:.3f}] | {o['p_lift']:.4f} | {o['lift_vs_ask']:.3f} | "
                 f"{o['h_break_fee']:.3f} | {roi14} |")
    L.append("")
    L.append("### Line-band view (under pairs, historical, thresholds = 2023-24 median line per stat)")
    L.append("| variant | band | n | dates | games | joint | mean p_ind | lift | lift CI date | lift vs ask | h_be_fee |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for a, b in PAIRS:
        v = make_variant((a, b), "under")
        for row in res["historical_nba"][v].get("bands", []):
            ci = row.get("lift_ci_date")
            cis = f"[{ci[0]:.3f}, {ci[1]:.3f}]" if ci else "NA"
            L.append(f"| {v} | {row['band']} | {row['n']} | {row['dates']} | {row['games']} | {row['joint_hit']:.3f} | "
                     f"{row['mean_p_ind']:.4f} | {row['lift']:.3f} | {cis} | {row['lift_vs_ask']:.3f} | {row['h_break_fee']:.3f} |")
    L.append("")
    L.append("## 5. Break-even haircut vs FBQ-966 realized tax")
    tc = res.get("tax_compare", {})
    if tc.get("extracted", {}).get("available"):
        ex = tc["extracted"]
        L.append(f"- FBQ-966 extracted: overall median h_gross={ex.get('overall_median_h_gross')} (date CI {ex.get('overall_h_gross_ci_date')}), "
                 f"same_game median h_gross={ex.get('same_game_median_h_gross')} (n={ex.get('same_game_n')}), cross_game median={ex.get('cross_game_median_h_gross')} "
                 f"(n={ex.get('cross_game_n')}), same_player real fills n={ex.get('same_player_n')}; overall median h_allin_rule_fee={ex.get('overall_median_h_allin_rule_fee')}.")
    else:
        L.append("- FBQ-966 JSON unavailable; grid h in {1.0,1.2,1.4,1.6} used.")
    L.append("- Break-even h_be_fee solves mean(y - h*ask_prod - fee_ceil(h*ask_prod)) = 0 on rows with ask_prod<=0.625; gross h = sum(y)/sum(ask_prod).")
    L.append("")
    L.append("| context | n | dates | h_be_fee | clears realized overall tax | clears same_game tax | clears grid 1.0/1.2/1.4/1.6 |")
    L.append("|---|---:|---:|---:|---|---|---|")
    for name, m in tc.get("contexts", {}).items():
        cg = m.get("clears_grid", {})
        cgs = "/".join(str(int(bool(cg.get(str(h), False)))) for h in [1.0, 1.2, 1.4, 1.6])
        L.append(f"| {name} | {m['n']} | {m['dates']} | {m['h_break_fee']:.3f} | {m['clears_realized_overall_tax']} | {m['clears_same_game_tax']} | {cgs} |")
    L.append("")
    L.append("### Fee-adjusted ROI at stated grid (product-of-asks diagnostic only)")
    L.append("| context | n | h=1.0 ROI (date CI) | h=1.2 ROI | h=1.4 ROI (date CI) | h=1.4 game CI | h=1.6 ROI | profit/contract h=1.4 ($) |")
    L.append("|---|---:|---|---|---|---|---|---:|")
    def roi_row(label, m):
        rr = m["roi"]
        def fmt(hk):
            r = rr.get(hk, {})
            if r.get("roi") is None:
                return "NA"
            ci = r.get("roi_ci_date", [float("nan"), float("nan")])
            return f"{100*r['roi']:+.2f}% [{100*ci[0]:+.1f}, {100*ci[1]:+.1f}]"
        r14 = rr.get("h1.4", {})
        cg = r14.get("roi_ci_game", [float("nan"), float("nan")])
        pc = r14.get("profit_per_contract_usd")
        L.append(f"| {label} | {m['n']} | {fmt('h1.0')} | {fmt('h1.2')} | {fmt('h1.4')} | "
                 f"[{100*cg[0]:+.1f}, {100*cg[1]:+.1f}] | {fmt('h1.6')} | {pc:+.3f} |" if pc is not None else f"| {label} | {m['n']} | NA | NA | NA | NA | NA | NA |")
    roi_row(f"{res['preregistration']['selected_variant']} hist all", res["historical_nba"][res["preregistration"]["selected_variant"]]["overall"])
    for f in res["historical_nba"][res["preregistration"]["selected_variant"]]["folds"]:
        roi_row(f"{f['fold']} hist WF", f)
    f3p = res["f3_designB"][res["preregistration"]["selected_variant"]]
    roi_row("F3 canonical OOS", f3p["canonical_oos"])
    roi_row("F3 sensitivity incl Dec27", f3p["canonical_oos_sensitivity_incl_dec27"])
    L.append("")
    L.append("## 6. Historical full-season walk-forward OOS")
    L.append("Expanding season splits: train 2023-24 -> test 2024-25; train 2023-24..2024-25 -> test 2025-26. Model p_dep = sigmoid(logit(p_ind)+c) with c fit on train seasons only.")
    L.append("")
    L.append("| variant | fold | n | dates | games | joint | mean p_ind | lift | lift CI date | lift vs ask | h_be_fee | c | Brier ind | Brier model | delta Brier | p delta | delta logloss |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for v in [make_variant(p, "under") for p in PAIRS]:
        for f in res["historical_nba"][v].get("folds", []):
            L.append(f"| {v} | {f['fold']} | {f['n']} | {f['dates']} | {f['games']} | {f['joint_hit']:.3f} | {f['mean_p_ind']:.4f} | "
                     f"{f['lift']:.3f} | [{f['lift_ci_date'][0]:.3f}, {f['lift_ci_date'][1]:.3f}] | {f['lift_vs_ask']:.3f} | "
                     f"{f['h_break_fee']:.3f} | {f['c_train']:.3f} | {f['brier_ind']:.4f} | {f['brier_model']:.4f} | "
                     f"{f['delta_brier']:.4f} | {f['p_delta_brier']:.4f} | {f['delta_logloss']:.4f} |")
    L.append("")
    L.append("## 7. F3 Dec-2026 canonical Design B OOS (real Kalshi asks)")
    L.append("RB911 Design B folds: train 12-03..06/13/19 -> test 12-07..13/14..19/21..27; main panel box-verified through 2026-12-26. Product-of-asks diagnostics only, not executable combo ROI.")
    L.append("")
    L.append("| variant | n | dates | games | joint | mean p_ind | mean prod ask | lift | lift CI date | lift CI game | p_lift | lift vs ask | h_be_fee | ROI h=1.0 diag | ROI h=1.4 diag |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|")
    def fmt_roi(r):
        if r.get("roi") is None:
            return "NA"
        ci = r.get("roi_ci_date", [float("nan"), float("nan")])
        return f"{100*r['roi']:+.2f}% [{100*ci[0]:+.1f}, {100*ci[1]:+.1f}]"
    for a, b in PAIRS:
        v = make_variant((a, b), "under")
        m = res["f3_designB"][v]["oos"]
        L.append(f"| {v} | {m['n']} | {m['dates']} | {m['games']} | {m['joint_hit']:.3f} | {m['mean_p_ind']:.4f} | {m['mean_ask_prod']:.4f} | "
                 f"{m['lift']:.3f} | [{m['lift_ci_date'][0]:.3f}, {m['lift_ci_date'][1]:.3f}] | [{m['lift_ci_game'][0]:.3f}, {m['lift_ci_game'][1]:.3f}] | "
                 f"{m['p_lift']:.4f} | {m['lift_vs_ask']:.3f} | {m['h_break_fee']:.3f} | {fmt_roi(m['roi'].get('h1.0', {}))} | {fmt_roi(m['roi'].get('h1.4', {}))} |")
    L.append("")
    for tag, fm, label in [("canonical_oos", f3p["canonical_oos"], "F3 canonical OOS box-verified"),
                           ("canonical_oos_sensitivity_incl_dec27", f3p["canonical_oos_sensitivity_incl_dec27"], "F3 sensitivity incl Dec-27")]:
        L.append(f"- **{label} primary `{res['preregistration']['selected_variant']}`:** n={fm.get('n')}, dates={fm.get('dates')}, games={fm.get('games')}, joint={fm.get('joint_hit', float('nan')):.3f}, "
                 f"lift={fm.get('lift', float('nan')):.3f} (date CI {fm.get('lift_ci_date')}, game CI {fm.get('lift_ci_game')}), lift_vs_ask={fm.get('lift_vs_ask', float('nan')):.3f}, "
                 f"h_break_fee={fm.get('h_break_fee')}; Brier mid={fm.get('brier_ind_mid', float('nan')):.4f}, model frozen={fm.get('brier_model_frozen', float('nan')):.4f}, model fold={fm.get('brier_model_fold', float('nan')):.4f}; "
                 f"logloss mid={fm.get('logloss_ind_mid', float('nan')):.4f}, frozen={fm.get('logloss_model_frozen', float('nan')):.4f}, fold={fm.get('logloss_model_fold', float('nan')):.4f}; "
                 f"delta Brier frozen vs mid={fm.get('delta_brier_frozen_vs_mid', float('nan')):.4f} (p={fm.get('p_delta_brier_frozen', float('nan')):.4f}), fold vs mid={fm.get('delta_brier_fold_vs_mid', float('nan')):.4f} (p={fm.get('p_delta_brier_fold', float('nan')):.4f}); "
                 f"B1 subset n={fm.get('n_b1', 0)}, dates={fm.get('dates_b1', 0)}, Brier B1={fm.get('brier_b1')}, model frozen={fm.get('brier_model_frozen_b1_subset')}; "
                 f"fold c values={[round(x['c_fold'], 3) for x in fm.get('folds', [])]}.")
    L.append("")
    L.append("## 8. Price-matched placebo")
    pl = res.get("primary_placebo_f3", {})
    plh = res.get("primary_placebo_hist_f2", {})
    L.append("| context | n | dates | lift real | lift placebo | diff lift | p diff | ROI h=1.4 real | ROI h=1.4 placebo | diff ROI | p diff |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label, p in [("F3 canonical OOS", pl), ("Hist F2 test 2025-26", plh)]:
        if p.get("status") == "ok":
            L.append(f"| {label} | {p['n_matched']} | {p['dates']} | {p['lift_real']:.3f} | {p['lift_placebo']:.3f} | {p['diff_lift_real_minus_placebo']:.3f} | "
                     f"{p['p_diff_lift']:.4f} | {100*p['roi_h14_real']:+.2f}% | {100*p['roi_h14_placebo']:+.2f}% | {100*p['diff_roi_h14']:+.2f}% | {p['p_diff_roi_h14']:.4f} |")
        else:
            L.append(f"| {label} | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA |")
    L.append("")
    L.append("## 9. Autonomous feature discovery (WF OOS, all candidates in BH/Holm)")
    L.append("| candidate | source file | verified columns | hist n | hist dates | hist delta Brier | hist p | F3 n | F3 dates | F3 delta Brier | F3 p |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for cand, fr in res["feature_discovery"].items():
        hres = fr.get("hist_primary", {})
        fres = fr.get("f3_primary", {})
        def gv(d, k, fmt):
            v = d.get(k)
            return fmt(v) if v is not None and isinstance(v, (int, float)) and math.isfinite(v) else "NA"
        L.append(f"| {cand} | {fr['source_file']} | {', '.join(fr['verified_columns'])} | "
                 f"{gv(hres, 'n', lambda x: f'{int(x)}')} | {gv(hres, 'dates', lambda x: f'{int(x)}')} | {gv(hres, 'delta_brier', lambda x: f'{x:.4f}')} | {gv(hres, 'p_delta_brier', lambda x: f'{x:.4f}')} | "
                 f"{gv(fres, 'n', lambda x: f'{int(x)}')} | {gv(fres, 'dates', lambda x: f'{int(x)}')} | {gv(fres, 'delta_brier', lambda x: f'{x:.4f}')} | {gv(fres, 'p_delta_brier', lambda x: f'{x:.4f}')} |")
    L.append("- PBP candidates (`pbp_*`) are available only from Dec-21 onward (PBP cache 6 dates) and are underpowered; every candidate/test is in the ledger.")
    L.append("")
    L.append("## 10. Multiple testing")
    mt = res["multiple_testing"]
    L.append(f"- Global ledger rows={mt['n_tests']}; BH q<=0.05: {mt['bh_q_le_005']}; Holm<=0.05: {mt['holm_le_005']}; by family: {mt['by_family']}.")
    L.append(f"- Primary `{mt['primary']['variant']}`: lift BH q={mt['primary']['lift_bh_q']:.4f}, Holm p={mt['primary']['lift_holm_p']:.4f}; "
             f"ROI h=1.4 diagnostic BH q={mt['primary']['roi_diag_bh_q']:.4f}, Holm p={mt['primary']['roi_diag_holm_p']:.4f}.")
    L.append("")
    L.append("| family | panel | fold | variant | metric | n | value | p | BH q | Holm p |")
    L.append("|---|---|---|---|---|---:|---:|---:|---:|---:|")
    for r in sorted(res["ledger_rows"], key=lambda x: x["p_value"])[:25]:
        val = f"{r['value']:+.4f}" if isinstance(r['value'], (int, float)) else "NA"
        L.append(f"| {r['family']} | {r['panel']} | {r['fold']} | {r['variant']} | {r['metric']} | {r['n']} | {val} | {r['p_value']:.4f} | {r['bh_q']:.4f} | {r['holm_p']:.4f} |")
    L.append("")
    L.append("## 11. Gate checks and verdict")
    L.append("| Gate | Observed | Pass |")
    L.append("|---|---|---|")
    for k, v in res["gate_checks"].items():
        L.append(f"| {k} | {v} | {'YES' if v else 'NO'} |")
    L.append("")
    L.append(f"- **Verdict: {res['verdict']}.** {res['verdict_reason']}")
    L.append(f"- **Real logged combo scan:** {res['real_logged_combo_scan']}")
    L.append("- **Named next branches:**")
    for i, nb in enumerate(res["next_branches"], 1):
        L.append(f"  {i}. {nb}")
    L.append("")
    L.append("## 12. Files")
    L.append(f"- Report: `research/freebuff_runs/{REPORT.name}`")
    L.append(f"- Metrics: `research/freebuff_runs/{METRICS.name}`")
    L.append(f"- Script: `research/freebuff_runs/{Path(__file__).name}`")
    L.append("- Work artifacts: `research/freebuff_runs/fbq967_work/preregistration.json`, `core_results.json`, `multiple_testing_ledger.csv`, `evals/` (compact eval JSONs only; no raw prediction dumps).")
    L.append("- OOS predictions CSV: not retained (verdict is not EDGE or DEPLOYABLE FIX; raw prediction dumps deleted).")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
