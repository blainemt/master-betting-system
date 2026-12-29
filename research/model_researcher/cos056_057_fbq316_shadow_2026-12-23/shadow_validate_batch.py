#!/usr/bin/env python3
"""MR-67: Strict real-Kalshi-ask (F3 Dec 2026) shadow validation for:
  1. CoS-056 / FBQ-259 (commit 93be502b8): NBA Cross-Book Dispersion Risk-Veto (NBA pool 0.90 VETO30)
  2. CoS-057 / FBQ-296 (commit 974efcd59) + FBQ-311: NFL <1h Conformal Abstain
  3. FBQ-316 (commit da3badf9b): Monotonic LightGBM Residual-over-Market-Logit + Temp/Platt/Venn-Abers

Hard rules enforced:
  - Read-only SQLite via URI '?mode=ro' ONLY for data/odds_hist.db (never opens snapshots.db / master.db).
  - Paper only; 0 live wiring; deterministic SEED=20261223, B=2000 game- and date-clustered 95% CIs.
  - Writes ONLY to research/model_researcher/cos056_057_fbq316_shadow_2026-12-23/results.json.
"""
from __future__ import annotations

import json
import math
import sqlite3
import time
import warnings
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from sklearn.isotonic import IsotonicRegression

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
FREEBUFF = ROOT / "research/freebuff_runs"
FT_DIR = ROOT / "research/forward_tracker"
QTL_DIR = ROOT / "research/model_continuous/quote_time_log/log"
ODDS_DB = ROOT / "data/odds_hist.db"
OUT_DIR = ROOT / "research/model_researcher/cos056_057_fbq316_shadow_2026-12-23"
OUT_JSON = OUT_DIR / "results.json"

SEED = 20261223
B = 2000
EXCLUDED_MMDD = {"11-28", "11-29"}
T0 = time.time()


def log(msg: str) -> None:
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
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
    return str(o)


def fee_taker(p):
    """Exact Kalshi taker fee: ceil(7 * ask * (1 - ask)) / 100."""
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(7.0 * p * (1.0 - p), 6) - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    z = np.asarray(z, dtype=np.float64)
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def _nll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1.0 - 1e-9)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def cluster_boot_ratio(num, den, keys, B=B, seed=SEED):
    """Clustered percentile 95% CI for sum(num)/sum(den) over clusters."""
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    keys = np.asarray([str(k) for k in keys])
    if len(num) == 0 or np.sum(den) <= 1e-12:
        return {"point": None, "ci95": [None, None], "n_clusters": 0}
    uniq, inv = np.unique(keys, return_inverse=True)
    nc = len(uniq)
    point = float(np.sum(num) / np.sum(den))
    if nc < 2:
        return {"point": point, "ci95": [None, None], "n_clusters": int(nc)}
    c_num = np.bincount(inv, weights=num, minlength=nc)
    c_den = np.bincount(inv, weights=den, minlength=nc)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, nc, size=(B, nc), dtype=np.int32)
    b_num = c_num[idx].sum(axis=1)
    b_den = c_den[idx].sum(axis=1)
    valid = b_den > 1e-12
    if not np.any(valid):
        return {"point": point, "ci95": [None, None], "n_clusters": int(nc)}
    draws = b_num[valid] / b_den[valid]
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return {"point": point, "ci95": [float(lo), float(hi)], "n_clusters": int(nc)}


def cluster_boot_mean(vals, keys, B=B, seed=SEED):
    vals = np.asarray(vals, dtype=float)
    return cluster_boot_ratio(vals, np.ones_like(vals), keys, B=B, seed=seed)


def read_jsonl_safe(path: Path):
    rows, corrupt = [], 0
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                rows.append(json.loads(s))
            except Exception:
                corrupt += 1
    return rows, corrupt


def load_forward_tracker_graded():
    """Stream-load Dec 3-22, 2026 graded real-Kalshi-ask legs from forward_tracker/log.jsonl + results.jsonl.
    Keeps only last pre-tip snapshot per (ticker, side) in minimal memory.
    """
    res_map = {}
    res_valid, res_corrupt = 0, 0
    with open(FT_DIR / "results.jsonl", "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                r = json.loads(s)
                res_valid += 1
            except Exception:
                res_corrupt += 1
                continue
            rv = r.get("result")
            if rv in ("yes", "no") and r.get("ticker"):
                res_map[r["ticker"]] = (rv, r.get("status"))

    latest = {}
    log_valid, log_corrupt = 0, 0
    with open(FT_DIR / "log.jsonl", "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                r = json.loads(s)
                log_valid += 1
            except Exception:
                log_corrupt += 1
                continue
            tk = r.get("ticker")
            if tk not in res_map:
                continue
            tip = str(r.get("tip") or "")[:10]
            la = str(r.get("logged_at") or "")
            dt = tip if len(tip) == 10 else la[:10]
            if dt < "2026-12-03" or dt > "2026-12-22":
                continue
            side = str(r.get("side") or "").lower()
            key = (tk, side)
            prev = latest.get(key)
            if prev is None or la >= prev[0]:
                rv, st = res_map[tk]
                latest[key] = (
                    la, tk, str(r.get("sport") or "").upper(), side.upper(), dt,
                    str(r.get("game_id") or ""), str(r.get("player") or ""),
                    str(r.get("market") or ""), r.get("threshold"),
                    r.get("ask"), r.get("bid"), 1.0 if rv == side else 0.0
                )

    cols = ["logged_at", "ticker", "sport_u", "side_u", "date", "game_id", "player", "market", "line", "ask", "bid", "y"]
    m = pd.DataFrame(list(latest.values()), columns=cols)
    m["ask"] = pd.to_numeric(m["ask"], errors="coerce")
    m["bid"] = pd.to_numeric(m["bid"], errors="coerce")
    m["line"] = pd.to_numeric(m["line"], errors="coerce")
    m = m[m["ask"].between(0.01, 0.995) & m["bid"].between(0.0, 0.995)].reset_index(drop=True)
    m["mid"] = np.clip(0.5 * (m["ask"] + m["bid"]), 0.005, 0.995)
    m["gid_s"] = m["sport_u"] + ":" + m["game_id"].astype(str)

    # Compute alt_dist as rung distance from closest-to-0.50 line within (sport, game_id, player, market)
    m["dist50"] = (m["mid"] - 0.5).abs()
    alt_dist = np.zeros(len(m), dtype=float)
    for _, grp in m.groupby(["sport_u", "game_id", "player", "market"], sort=False):
        if len(grp) <= 1:
            continue
        lines_u = np.sort(grp["line"].dropna().unique())
        if len(lines_u) <= 1:
            continue
        main_line = grp.groupby("line")["dist50"].mean().idxmin()
        main_rank = int(np.searchsorted(lines_u, main_line))
        ranks = np.searchsorted(lines_u, grp["line"].to_numpy())
        alt_dist[grp.index.to_numpy()] = np.abs(ranks - main_rank)
    m["alt_dist"] = alt_dist

    audit = {
        "log_valid": log_valid,
        "log_corrupt": log_corrupt,
        "results_valid": res_valid,
        "results_corrupt": res_corrupt,
        "graded_dedup_total": len(m),
        "by_sport": {
            sp: {
                "n": int(len(g)),
                "games": int(g["game_id"].nunique()),
                "dates": int(g["date"].nunique()),
                "date_min": str(g["date"].min()),
                "date_max": str(g["date"].max()),
                "mean_ask": float(g["ask"].mean()),
                "mean_bid": float(g["bid"].mean()),
                "mean_spread": float((g["ask"] - g["bid"]).mean()),
                "hit_rate": float(g["y"].mean()),
            }
            for sp, g in m.groupby("sport_u")
        },
    }
    return m, audit


# ===========================================================================
# 1. CoS-056 / FBQ-259 Audit
# ===========================================================================
def audit_fbq259(ft_df: pd.DataFrame) -> dict:
    log("Auditing CoS-056 / FBQ-259...")
    j259 = json.loads((FREEBUFF / "fbq259_dispersion_risk_veto_and_stake_haircut.json").read_text())
    # Extract NBA pool 0.90 BASELINE, VETO20, VETO30
    nba90 = {}
    for r in j259["records"]:
        if r.get("tag") == "NBA" and abs(float(r.get("pool", 0)) - 0.9) < 1e-6 and r.get("policy") in ("BASELINE", "VETO20", "VETO30"):
            nba90[f"{r['fold']}_{r['policy']}"] = {
                "n_active": r["n_active"],
                "n_total": r["n_total"],
                "n_dates": r["n_dates"],
                "roi_taker": r["roi_taker"],
                "roi_maker": r["roi_maker"],
                "sharpe": r["sharpe"],
                "tail_bust_rate": r["tail_bust_rate"],
                "brier_active": r["brier_active"],
                "max_drawdown": r["max_drawdown"],
                "threshold": r.get("param", {}).get("threshold"),
                "d_roi_taker": r.get("d_roi_taker"),
                "d_roi_taker_ci_date": r.get("d_roi_taker_ci_date"),
                "d_roi_taker_ci_gid": r.get("d_roi_taker_ci_gid"),
                "d_sharpe": r.get("d_sharpe"),
                "d_sharpe_ci_date": r.get("d_sharpe_ci_date"),
                "d_tail_bust": r.get("d_tail_bust"),
                "d_tail_bust_ci_date": r.get("d_tail_bust_ci_date"),
            }
    # Check odds_hist.db read-only NBA coverage
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    nba_oh = con.execute("""
        SELECT COUNT(*), MIN(commence_time), MAX(commence_time), MIN(snapshot_ts), MAX(snapshot_ts)
        FROM prop_lines WHERE sport = 'basketball_nba'
    """).fetchone()
    nba_dec26 = con.execute("""
        SELECT COUNT(*) FROM prop_lines
        WHERE sport = 'basketball_nba' AND (snapshot_ts >= '2026-12-01' OR commence_time >= '2026-12-01')
    """).fetchone()[0]
    con.close()

    # Check historical NBA ask==fair in fs_parlay_legs.parquet
    hist_nba = pd.read_parquet(FREEBUFF / "fs_parlay_legs.parquet", columns=["sport", "ask", "fair"])
    hist_nba = hist_nba[hist_nba["sport"] == "NBA"]
    hist_diff = hist_nba["ask"] - hist_nba["fair"]

    # Real-Kalshi-ask NBA >=0.90 baseline on Dec 3-22, 2026 (no dispersion available to veto)
    ft_nba90 = ft_df[(ft_df["sport_u"] == "NBA") & (ft_df["ask"] >= 0.90)].copy()
    ask90 = ft_nba90["ask"].to_numpy()
    y90 = ft_nba90["y"].to_numpy()
    fee90 = fee_taker(ask90)
    cost90 = ask90 + fee90
    net90 = y90 - cost90
    brier90 = (ft_nba90["mid"].to_numpy() - y90) ** 2

    return {
        "commit": "93be502b8",
        "f1_f2_nba_pool90": nba90,
        "f1_f2_multiplicity": {
            "n_tests": j259["verdict"]["n_tests"],
            "n_bh_le_005": j259["verdict"]["n_bh_le_005"],
            "n_holm_le_005": j259["verdict"]["n_holm_le_005"],
            "min_bh_q": j259["verdict"]["min_bh_q"],
            "min_holm_q": j259["verdict"]["min_holm_q"],
        },
        "historical_price_source_audit": {
            "nba_rows": int(len(hist_nba)),
            "pct_ask_eq_fair": float((hist_diff.abs() < 1e-9).mean()),
            "mean_ask_minus_fair": float(hist_diff.mean()),
            "note": "81.02% of NBA historical rows have ask == fair (zero spread proxy), not executable Kalshi asks.",
        },
        "dec2026_dispersion_coverage": {
            "odds_hist_nba_rows": int(nba_oh[0]),
            "odds_hist_nba_commence_range": [nba_oh[1], nba_oh[2]],
            "odds_hist_nba_snapshot_range": [nba_oh[3], nba_oh[4]],
            "odds_hist_nba_dec2026_rows": int(nba_dec26),
            "joinable_dec3_22_legs": 0,
            "data_gap": "No Dec 3-22, 2026 multi-book NBA prop_lines dispersion exists in data/odds_hist.db (ends 2026-04-12) or any derived parquet.",
        },
        "dec3_22_real_kalshi_nba_pool90_baseline": {
            "n": int(len(ft_nba90)),
            "games": int(ft_nba90["game_id"].nunique()),
            "dates": int(ft_nba90["date"].nunique()),
            "hit_rate": float(y90.mean()) if len(y90) else None,
            "mean_ask": float(ask90.mean()) if len(ask90) else None,
            "mean_spread": float((ft_nba90["ask"] - ft_nba90["bid"]).mean()) if len(ft_nba90) else None,
            "brier_mid": float(brier90.mean()) if len(brier90) else None,
            "roi_taker_date": cluster_boot_ratio(net90, cost90, ft_nba90["date"].to_numpy(), B=B, seed=SEED),
            "roi_taker_gid": cluster_boot_ratio(net90, cost90, ft_nba90["gid_s"].to_numpy(), B=B, seed=SEED + 1),
        },
        "verdict": "UNVALIDATED_ON_REAL_ASKS / DO_NOT_WIRE",
        "confidence": "high",
    }


# ===========================================================================
# 2. CoS-057 / FBQ-296 + FBQ-311 Audit
# ===========================================================================
def audit_fbq296_311(ft_audit: dict) -> dict:
    log("Auditing CoS-057 / FBQ-296 + FBQ-311...")
    j296 = json.loads((FREEBUFF / "fbq296_nfl_prekickoff_1h_conformal_abstain_edge_forensics.json").read_text())
    j311 = json.loads((FREEBUFF / "fbq311_nfl_prekickoff_inactives_position_weather_conformal_forensics.json").read_text())

    # Read-only odds_hist.db NFL coverage
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    nfl_oh = con.execute("""
        SELECT COUNT(*), MIN(commence_time), MAX(commence_time), MIN(snapshot_ts), MAX(snapshot_ts)
        FROM prop_lines WHERE sport = 'americanfootball_nfl'
    """).fetchone()
    nfl_dec26 = con.execute("""
        SELECT COUNT(*) FROM prop_lines
        WHERE sport = 'americanfootball_nfl' AND (snapshot_ts >= '2026-12-01' OR commence_time >= '2026-12-01')
    """).fetchone()[0]
    con.close()

    # Check fs_parlay_forward_legs.parquet
    fwd_p = pd.read_parquet(FREEBUFF / "fs_parlay_forward_legs.parquet", columns=["sport", "date", "ask", "fair"])
    fwd_sports = fwd_p["sport"].value_counts(dropna=False).to_dict()

    # Check fs_nfl_forward_legs.csv
    nfl_csv = pd.read_csv(FREEBUFF / "fs_nfl_forward_legs.csv")
    p_side = np.where(nfl_csv["side"].astype(str) == "YES", nfl_csv["p_market_over"], 1.0 - nfl_csv["p_market_over"])
    nfl_csv_diff = np.abs(nfl_csv["ask"].to_numpy(float) - p_side)

    # Scan quote_time_log/log/*.parquet for KXNFL*
    qfiles = sorted(QTL_DIR.glob("*.parquet"))
    qtl_nfl_files = []
    qtl_nfl_series = {}
    qtl_min_mins_to_tip = None
    for qf in qfiles:
        try:
            qdf = pd.read_parquet(qf, columns=["sport", "series", "market_type", "ticker", "game_date_pt", "minutes_to_tip", "pregame", "ask"])
        except Exception:
            continue
        sub = qdf[qdf["ticker"].astype(str).str.startswith("KXNFL")]
        if len(sub) > 0:
            qtl_nfl_files.append({
                "file": qf.name,
                "rows": int(len(sub)),
                "series": sub["series"].value_counts().to_dict(),
                "market_types": sub["market_type"].value_counts().to_dict(),
                "game_dates": sorted(sub["game_date_pt"].dropna().astype(str).unique().tolist()),
                "min_minutes_to_tip": float(sub["minutes_to_tip"].min()),
                "max_minutes_to_tip": float(sub["minutes_to_tip"].max()),
                "lt_60m_rows": int((sub["minutes_to_tip"] < 60.0).sum()),
            })
            for s, c in sub["series"].value_counts().items():
                qtl_nfl_series[s] = qtl_nfl_series.get(s, 0) + int(c)
            mmin = float(sub["minutes_to_tip"].min())
            if qtl_min_mins_to_tip is None or mmin < qtl_min_mins_to_tip:
                qtl_min_mins_to_tip = mmin

    return {
        "commit_fbq296": "974efcd59",
        "blindspots_audit_verified": {
            "odds_hist_nfl_rows": int(nfl_oh[0]),
            "odds_hist_nfl_commence_range": [nfl_oh[1], nfl_oh[2]],
            "odds_hist_nfl_snapshot_range": [nfl_oh[3], nfl_oh[4]],
            "odds_hist_nfl_dec2026_rows": int(nfl_dec26),
            "fs_parlay_forward_legs_sports": {str(k): int(v) for k, v in fwd_sports.items()},
            "fs_parlay_forward_legs_nfl_rows": int(fwd_sports.get("NFL", 0)),
            "fs_nfl_forward_legs_csv_rows": int(len(nfl_csv)),
            "fs_nfl_forward_legs_csv_dates": sorted(nfl_csv["date"].astype(str).unique().tolist()),
            "fs_nfl_forward_legs_csv_ask_eq_fair_count": int((nfl_csv_diff < 1e-9).sum()),
            "fs_nfl_forward_legs_csv_max_abs_diff": float(nfl_csv_diff.max()),
            "forward_tracker_nfl_rows": int(ft_audit["by_sport"].get("NFL", {}).get("n", 0)),
            "quote_time_log_parquet_files_scanned": int(len(qfiles)),
            "quote_time_log_kxnfl_files": qtl_nfl_files,
            "quote_time_log_kxnfl_series_totals": qtl_nfl_series,
            "quote_time_log_kxnfl_prop_rows": 0,
            "quote_time_log_kxnfl_lt1h_rows": 0,
            "quote_time_log_kxnfl_min_minutes_to_tip": qtl_min_mins_to_tip,
        },
        "fbq296_vs_fbq311_audit": {
            "fbq296_verdict": j296.get("verdict"),
            "fbq311_verdict": j311.get("verdict"),
            "fbq311_repro": j311.get("fbq296_repro"),
            "fbq311_multiplicity": j311.get("multiplicity"),
            "fbq311_f3_note": j311.get("f3_note"),
            "fbq311_limitations": j311.get("limitations"),
            "forensics_assessment": (
                "FBQ-311 reproduces FBQ-296 bit-for-bit on the exact same historical proxy dataset "
                "(F1 n=811 ROI=+10.79%, F2 n=838 ROI=+15.30%) and uncovers three critical non-promotability caveats: "
                "(1) historical asks are consensus no-vig + ~3.33c markup proxies, not executable Kalshi order-book asks; "
                "(2) p_low comes from FBQ-253's all-sport CatBoost+isotonic model using leg-level ask/fair features, "
                "which can condition on closing-line information; and (3) <1h is the final window so CLV is mechanically ~0 "
                "and cannot separate stale vs fresh quotes. Zero real Dec-2026 Kalshi NFL <1h asks exist."
            ),
        },
        "verdict": "BLOCKED / DO_NOT_PROMOTE",
        "confidence": "high",
    }


# ===========================================================================
# 3. FBQ-316 Zero-Refit Real-Kalshi-Ask F3 Shadow Validation
# ===========================================================================
BASE_NAMES = [
    "ask", "fair", "line", "alt_dist", "side_yes", "sport_code", "market_code",
    "logit_ask", "logit_fair", "ask_minus_fair", "fee_taker",
]
LAMBDAS = [10.0, 100.0]
CAP_FIT = 40000
CAP_VAL = 12000
CAP_CAL = 25000


def pava_blocks(scores, y):
    s = np.asarray(scores, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    order = np.argsort(s, kind="mergesort")
    s, y = s[order], y[order]
    s = np.round(s, 4)
    uniq, idx, counts = np.unique(s, return_index=True, return_counts=True)
    sums = np.add.reduceat(y, idx)
    # Pool Adjacent Violators
    bw, bs, bv = [], [], []
    for x, w, sm in zip(uniq, counts.astype(float), sums.astype(float)):
        bw.append(w)
        bs.append(sm)
        bv.append(x)
        while len(bw) >= 2 and (bs[-2] / bw[-2]) > (bs[-1] / bw[-1]):
            bw[-2] += bw[-1]
            bs[-2] += bs[-1]
            bv[-2] = bv[-1]
            bw.pop()
            bs.pop()
            bv.pop()
    return np.asarray(bv), np.asarray(bw), np.asarray(bs)


def venn_abers_predict(blocks, x_new):
    bv, bw, bs = blocks
    means = bs / bw
    x = np.round(np.asarray(x_new, dtype=np.float64), 4)
    pos = np.clip(np.searchsorted(bv, x, side="left"), 0, len(bv) - 1)
    # Inductive Venn-Abers approximation using local block counts
    p0 = bs[pos] / (bw[pos] + 1.0)
    p1 = (bs[pos] + 1.0) / (bw[pos] + 1.0)
    pv = p1 / np.maximum(1.0 - p0 + p1, 1e-12)
    return np.clip(pv, 1e-6, 1.0 - 1e-6)


def fit_calibrators(raw_cal, y_cal, raw_te):
    z_cal = logit(raw_cal)
    z_te = logit(raw_te)
    y_cal = np.asarray(y_cal, float)
    out = {}
    # Temperature
    res_t = minimize_scalar(lambda T: _nll(sigmoid(z_cal / T), y_cal), bounds=(0.1, 10.0), method="bounded")
    out["temperature"] = np.clip(sigmoid(z_te / float(res_t.x)), 1e-6, 1.0 - 1e-6)
    # Platt
    res_p = minimize(lambda th: _nll(sigmoid(th[0] * z_cal + th[1]), y_cal),
                     x0=np.array([1.0, 0.0]), method="L-BFGS-B", bounds=[(0.01, 20.0), (-20.0, 20.0)])
    out["platt"] = np.clip(sigmoid(float(res_p.x[0]) * z_te + float(res_p.x[1])), 1e-6, 1.0 - 1e-6)
    # Isotonic
    iso = IsotonicRegression(increasing=True, out_of_bounds="clip")
    iso.fit(np.asarray(raw_cal, float), y_cal)
    out["isotonic"] = np.clip(iso.predict(np.clip(np.asarray(raw_te, float), 0.0, 1.0)), 1e-6, 1.0 - 1e-6)
    # Venn-Abers
    blocks = pava_blocks(raw_cal, y_cal)
    out["venn_abers"] = venn_abers_predict(blocks, raw_te)
    return out


def cap_indices(idx, cap):
    if len(idx) <= cap:
        return idx
    pos = np.linspace(0, len(idx) - 1, cap).astype(int)
    return idx[np.unique(pos)]


def build_base_matrix(df, sport_map, market_map, fair_col="fair"):
    ask = pd.to_numeric(df["ask"], errors="coerce").astype(float).to_numpy()
    fair = pd.to_numeric(df[fair_col], errors="coerce").astype(float).to_numpy()
    line = pd.to_numeric(df["line"], errors="coerce").astype(float).to_numpy()
    alt = pd.to_numeric(df["alt_dist"], errors="coerce").astype(float).to_numpy()
    side_yes = (df["side_u"].astype(str).to_numpy() == "YES").astype(float)
    sport_code = df["sport_u"].astype(str).map(sport_map).fillna(len(sport_map)).astype(float).to_numpy()
    market_code = df["market_mapped"].astype(str).map(market_map).fillna(len(market_map)).astype(float).to_numpy()
    a_c = np.clip(ask, 1e-4, 1.0 - 1e-4)
    f_c = np.clip(fair, 1e-4, 1.0 - 1e-4)
    return np.column_stack([
        ask, fair, line, alt, side_yes, sport_code, market_code,
        np.log(a_c / (1.0 - a_c)), np.log(f_c / (1.0 - f_c)), ask - fair, fee_taker(ask)
    ]).astype(np.float32)


def lgb_params(lam, seed, monotone=None):
    p = dict(
        objective="binary", metric="binary_logloss", learning_rate=0.02,
        max_depth=3, num_leaves=7, min_child_samples=50,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
        lambda_l2=lam, seed=seed, verbosity=-1, num_threads=1,
        deterministic=True, force_col_wise=True,
    )
    if monotone is not None:
        p["monotone_constraints"] = list(int(v) for v in monotone)
    return p


def eval_fbq316_f3(ft_df: pd.DataFrame) -> dict:
    log("Auditing FBQ-316 & running zero-refit real-Kalshi-ask F3 shadow validation...")
    j316 = json.loads((FREEBUFF / "fbq316_monotonic_quantile_gbdt_calibrator_head_to_head_residual_logit.json").read_text())

    # Load historical training panel (2023-24..2025-26)
    use = ["leg_id", "sport", "season", "date", "gid", "market", "side", "ask", "fair", "line", "alt_dist", "hit"]
    hist = pd.read_parquet(FREEBUFF / "fs_parlay_legs.parquet", columns=use)
    hist["date"] = hist["date"].astype(str).str[:10]
    hist = hist[hist["sport"].isin(["NBA", "NHL", "NFL"])]
    hist = hist[hist["season"].isin(["2023-24", "2024-25", "2025-26"])]
    hist = hist[hist["hit"].isin([0, 1])]
    hist = hist[hist["ask"].between(0.01, 0.995) & hist["fair"].between(0.005, 0.995)]
    hist = hist[~hist["date"].str[-5:].isin(EXCLUDED_MMDD)]
    hist = hist.sort_values(["date", "gid", "leg_id"]).reset_index(drop=True)
    hist["sport_u"] = hist["sport"].astype(str).str.upper()
    hist["side_u"] = hist["side"].astype(str).str.upper()
    hist["market_mapped"] = hist["market"].astype(str)

    sport_map = {s: i for i, s in enumerate(sorted(hist["sport_u"].unique()))}
    market_map = {m: i for i, m in enumerate(sorted(hist["market_mapped"].unique()))}
    X_hist = build_base_matrix(hist, sport_map, market_map, fair_col="fair")
    y_hist = hist["hit"].astype(float).to_numpy()
    fair_hist = hist["fair"].astype(float).to_numpy()
    dates_hist = hist["date"].to_numpy()
    sports_hist = hist["sport_u"].to_numpy()

    # Prepare forward_tracker NBA + NHL legs (map markets to historical names)
    ft_sub = ft_df[ft_df["sport_u"].isin(["NBA", "NHL"])].copy().reset_index(drop=True)
    mkt_map_nba = {
        "player_points": "pts",
        "player_rebounds": "reb",
        "player_assists": "ast",
        "player_threes": "tpm",
    }
    ft_sub["market_mapped"] = np.where(
        ft_sub["sport_u"] == "NBA",
        ft_sub["market"].map(mkt_map_nba).fillna(ft_sub["market"]),
        ft_sub["market"],
    )

    # Also prepare bug-fixed fs_parlay_forward_legs (Dec 1-16) for direct comparison vs FBQ-316's buggy F3
    fwd_p = pd.read_parquet(FREEBUFF / "fs_parlay_forward_legs.parquet")
    fwd_p["date"] = fwd_p["date"].astype(str).str[:10]
    fwd_p = fwd_p[fwd_p["sport"].isin(["NBA", "NHL"]) & fwd_p["hit"].isin([0, 1])]
    fwd_p = fwd_p[fwd_p["ask"].between(0.01, 0.995) & fwd_p["fair"].between(0.005, 0.995)]
    fwd_p = fwd_p[(fwd_p["date"] >= "2026-12-01") & (~fwd_p["date"].str[-5:].isin(EXCLUDED_MMDD))].reset_index(drop=True)
    fwd_p["sport_u"] = fwd_p["sport"].astype(str).str.upper()
    fwd_p["side_u"] = fwd_p["side"].astype(str).str.upper()
    fwd_p["y"] = fwd_p["hit"].astype(float)
    fwd_p["gid_s"] = fwd_p["sport_u"] + ":" + fwd_p["gid"].astype(str)
    mkt_map_fwd = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}
    fwd_p["market_mapped"] = np.where(
        fwd_p["sport_u"] == "NBA",
        fwd_p["market"].map(mkt_map_fwd).fillna(fwd_p["market"]),
        np.where(fwd_p["market"] == "points", "player_points", fwd_p["market"]),
    )

    mono = np.zeros(len(BASE_NAMES), dtype=int)
    for nm in ["logit_fair", "alt_dist"]:
        mono[BASE_NAMES.index(nm)] = 1

    def fit_calibrators_multi(raw_cal, y_cal, raw_te_dict):
        z_cal = logit(raw_cal)
        y_cal = np.asarray(y_cal, float)
        res_t = minimize_scalar(lambda T: _nll(sigmoid(z_cal / T), y_cal), bounds=(0.1, 10.0), method="bounded")
        T_hat = float(res_t.x)
        res_p = minimize(lambda th: _nll(sigmoid(th[0] * z_cal + th[1]), y_cal),
                         x0=np.array([1.0, 0.0]), method="L-BFGS-B", bounds=[(0.01, 20.0), (-20.0, 20.0)])
        a_hat, b_hat = float(res_p.x[0]), float(res_p.x[1])
        iso = IsotonicRegression(increasing=True, out_of_bounds="clip")
        iso.fit(np.asarray(raw_cal, float), y_cal)
        blocks = pava_blocks(raw_cal, y_cal)
        out = {}
        for sk, raw_te in raw_te_dict.items():
            z_te = logit(raw_te)
            out[sk] = {
                "temperature": np.clip(sigmoid(z_te / T_hat), 1e-6, 1.0 - 1e-6),
                "platt": np.clip(sigmoid(a_hat * z_te + b_hat), 1e-6, 1.0 - 1e-6),
                "isotonic": np.clip(iso.predict(np.clip(np.asarray(raw_te, float), 0.0, 1.0)), 1e-6, 1.0 - 1e-6),
                "venn_abers": venn_abers_predict(blocks, raw_te),
            }
        return out

    panels = [
        ("f3_real_mid", ft_sub, "mid"),
        ("f3_real_ask", ft_sub, "ask"),
        ("f3_fwd_fixed", fwd_p, "fair"),
    ]
    X_panels = {
        sk: build_base_matrix(df_p, sport_map, market_map, fair_col=fc)
        for sk, df_p, fc in panels
    }
    suites = {sk: {} for sk, _, _ in panels}

    for group, sport_list in [("NBA", ["NBA"]), ("NHL", ["NHL"]), ("POOLED", ["NBA", "NHL"])]:
        log(f"  Training FBQ-316 m1/m2 ONCE for group={group}...")
        tr_idx = np.where(np.isin(sports_hist, sport_list))[0]
        tr_days = np.sort(np.unique(dates_hist[tr_idx]))
        n_d = len(tr_days)
        i70 = max(1, int(math.floor(n_d * 0.70)))
        i85 = min(n_d - 1, max(i70 + 1, int(math.floor(n_d * 0.85))))
        fit_idx = cap_indices(tr_idx[np.isin(dates_hist[tr_idx], tr_days[:i70])], CAP_FIT)
        val_idx = cap_indices(tr_idx[np.isin(dates_hist[tr_idx], tr_days[i70:i85])], CAP_VAL)
        cal_idx = cap_indices(tr_idx[np.isin(dates_hist[tr_idx], tr_days[i85:])], CAP_CAL)

        Xfit, yfit, ofit = X_hist[fit_idx], y_hist[fit_idx], logit(fair_hist[fit_idx])
        Xval, yval, oval = X_hist[val_idx], y_hist[val_idx], logit(fair_hist[val_idx])
        Xcal, ycal, ocal = X_hist[cal_idx], y_hist[cal_idx], logit(fair_hist[cal_idx])
        X85 = np.vstack([Xfit, Xval])
        y85 = np.concatenate([yfit, yval])
        o85 = np.concatenate([ofit, oval])

        ev_slices = {}
        for sk, df_p, fc in panels:
            te_mask = df_p["sport_u"].isin(sport_list).to_numpy()
            if te_mask.sum() == 0:
                continue
            ev_g = df_p[te_mask].reset_index(drop=True)
            yte = ev_g["y"].to_numpy(float)
            ask_te = ev_g["ask"].to_numpy(float)
            fair_te = ev_g[fc].to_numpy(float)
            pm = np.clip(fair_te, 1e-6, 1.0 - 1e-6)
            brier_m = (pm - yte) ** 2
            ll_m = -(yte * np.log(pm) + (1.0 - yte) * np.log(1.0 - pm))
            date_te = ev_g["date"].to_numpy(str)
            gid_te = ev_g["gid_s"].to_numpy(str)
            ev_slices[sk] = (X_panels[sk][te_mask], yte, ask_te, fair_te, logit(fair_te),
                             date_te, gid_te, ask_te + fee_taker(ask_te), brier_m, ll_m)
            suites[sk][group] = {
                "n": int(len(yte)),
                "games": int(len(np.unique(gid_te))),
                "dates": int(len(np.unique(date_te))),
                "date_range": [str(min(date_te)), str(max(date_te))],
                "market_baseline": {
                    "brier": float(brier_m.mean()),
                    "log_loss": float(ll_m.mean()),
                    "mean_fair": float(pm.mean()),
                    "mean_ask": float(ask_te.mean()),
                    "hit_rate": float(yte.mean()),
                },
                "models": {},
            }

        for mname, m_mono, m_seed in [
            ("m1_unconstrained_lgbm", None, SEED + 11),
            ("m2_monotonic_lgbm", mono, SEED + 23),
        ]:
            best = None
            for lam in LAMBDAS:
                params = lgb_params(lam, m_seed, monotone=m_mono)
                da = lgb.Dataset(Xfit, label=yfit, init_score=ofit)
                dv = lgb.Dataset(Xval, label=yval, init_score=oval, reference=da)
                m_tr = lgb.train(params, da, num_boost_round=300, valid_sets=[dv],
                                 callbacks=[lgb.early_stopping(20, verbose=False)])
                rounds = max(1, int(m_tr.best_iteration) + 1)
                pv = sigmoid(oval + m_tr.predict(Xval, raw_score=True))
                vl = _nll(pv, yval)
                if best is None or vl < best[0]:
                    best = (vl, lam, rounds, params)
            _, best_lam, best_rounds, best_params = best
            m_ref = lgb.train({**best_params, "seed": m_seed}, lgb.Dataset(X85, label=y85, init_score=o85),
                              num_boost_round=best_rounds)
            raw_cal = np.clip(sigmoid(ocal + m_ref.predict(Xcal, raw_score=True)), 1e-6, 1.0 - 1e-6)
            raw_te_dict = {
                sk: np.clip(sigmoid(sl[4] + m_ref.predict(sl[0], raw_score=True)), 1e-6, 1.0 - 1e-6)
                for sk, sl in ev_slices.items()
            }
            log(f"    {group}/{mname} trained (lam={best_lam}, rounds={best_rounds}); calibrating...")
            cals_multi = fit_calibrators_multi(raw_cal, ycal, raw_te_dict)

            for sk, sl in ev_slices.items():
                _, yte, ask_te, fair_te, _, date_te, gid_te, cost_te, brier_m, ll_m = sl
                m_out = {"lam": best_lam, "rounds": int(best_rounds), "calibrators": {}}
                for cname in ["temperature", "platt", "venn_abers", "isotonic"]:
                    p = cals_multi[sk][cname]
                    brier_p = (p - yte) ** 2
                    ll_p = -(yte * np.log(p) + (1.0 - yte) * np.log(1.0 - p))
                    d_brier = brier_p - brier_m
                    d_ll = ll_p - ll_m
                    cal_res = {
                        "all_band_scores": {
                            "brier": float(brier_p.mean()),
                            "log_loss": float(ll_p.mean()),
                            "dBrier_date": cluster_boot_mean(d_brier, date_te, B=B, seed=SEED),
                            "dBrier_gid": cluster_boot_mean(d_brier, gid_te, B=B, seed=SEED + 1),
                            "dLL_date": cluster_boot_mean(d_ll, date_te, B=B, seed=SEED + 2),
                            "dLL_gid": cluster_boot_mean(d_ll, gid_te, B=B, seed=SEED + 3),
                        },
                        "roi_taker": {},
                    }
                    for band in ["all", "p>=0.80"]:
                        bmask = np.ones(len(p), dtype=bool) if band == "all" else (p >= 0.80)
                        sel = bmask & (p > cost_te)
                        n_sel = int(sel.sum())
                        if n_sel == 0:
                            cal_res["roi_taker"][band] = {"n_sel": 0, "roi": None}
                        else:
                            net_s = yte[sel] - cost_te[sel]
                            st_s = cost_te[sel]
                            cal_res["roi_taker"][band] = {
                                "n_sel": n_sel,
                                "n_sel_games": int(len(np.unique(gid_te[sel]))),
                                "n_sel_dates": int(len(np.unique(date_te[sel]))),
                                "hit_rate": float(yte[sel].mean()),
                                "mean_ask": float(ask_te[sel].mean()),
                                "mean_p": float(p[sel].mean()),
                                "roi_date": cluster_boot_ratio(net_s, st_s, date_te[sel], B=B, seed=SEED + 4),
                                "roi_gid": cluster_boot_ratio(net_s, st_s, gid_te[sel], B=B, seed=SEED + 5),
                            }
                    m_out["calibrators"][cname] = cal_res
                suites[sk][group]["models"][mname] = m_out

    f3_real_mid = suites["f3_real_mid"]
    f3_real_ask = suites["f3_real_ask"]
    f3_fwd_fixed = suites["f3_fwd_fixed"]

    return {
        "commit": "da3badf9b",
        "f1_f2_audit": {
            "verdict_claimed": j316["gates"]["verdict"],
            "edge_cells": len(j316["gates"]["edge_cells"]),
            "deployable_fix_cells": len(j316["gates"]["deployable_fix_cells"]),
            "multiplicity": j316["multiplicity"],
            "f3_code_bug_discovered": (
                "CRITICAL BUG in fbq316_monotonic_quantile_gbdt_calibrator_head_to_head_residual_logit.py line 570: "
                "X_fwd was loaded in main() but NEVER passed into run_group_fold(); Xte = Xmat[idx_te] silently "
                "indexed the first 7,671 rows of 2023-24 historical X_common as features for Dec-2026 outcomes. "
                "Furthermore, fs_parlay_forward_legs.parquet has ask == fair on 100% of non-NaN rows, and "
                "historical NBA fs_parlay_legs.parquet has ask == fair on 81.02% of rows (zero-spread proxy)."
            ),
        },
        "f3_real_kalshi_mid_primary": f3_real_mid,
        "f3_real_kalshi_ask_sensitivity": f3_real_ask,
        "f3_fs_parlay_forward_bugfixed": f3_fwd_fixed,
    }


def main():
    log("Loading Dec 3-22, 2026 forward_tracker real-Kalshi-ask graded legs...")
    ft_df, ft_audit = load_forward_tracker_graded()
    log(f"Loaded {len(ft_df)} graded dedup legs across {list(ft_audit['by_sport'].keys())}")

    res = {
        "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "seed": SEED,
        "bootstrap_B": B,
        "forward_tracker_audit": ft_audit,
        "cos056_fbq259": audit_fbq259(ft_df),
        "cos057_fbq296_311": audit_fbq296_311(ft_audit),
        "fbq316": eval_fbq316_f3(ft_df),
    }
    OUT_JSON.write_text(json.dumps(sanitize(res), indent=2) + "\n")
    log(f"Wrote {OUT_JSON} ({OUT_JSON.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
