#!/usr/bin/env python3
"""FBQ-FS-20261228-0809-0003 — Large spread favorite alt-spread cushions (NCAAB).

Research only. Read-only derived parquet inputs and results.jsonl. No SQLite/db opened,
no bets/APIs/secrets, no live model edits, no git push. All outputs stay inside
research/freebuff_runs/. Uses data dated <= 2026-12-26 only.

Hypothesis: extreme/large-spread NCAAB favorites' alternate spread cushions priced
85-95c on Kalshi (KXNCAAMBSPREAD, "team wins by over X.5") show a calibration gap
against closing lines / realized outcomes. Also checks near-miss lines and the
inverse side.

Guardrails (CoS-064):
  G1: real Kalshi asks only for F3 ROI/EDGE claims (no synthetic translated_main_fair;
      fs_parlay_legs.parquet not present in this workspace; no SQLite opened).
  G2: full multi-date Dec-2026 quote_time_log + results.jsonl coverage (15+ ET dates,
      23k+ legs); ET slate_date = game_start_utc -> America/New_York (never UTC [:10]);
      Nov 28-29 excluded; outcomes validated against cbb final scores.
  G3: every maker-priced claim uses maker_fill_simulator.py fill-conditional adverse
      selection on fbq404_work/shadow_sim.parquet (KXNCAAMBSPREAD subset) plus the full
      real-Kalshi quote panel with strict min ask <= L pre-tip crossing.

Artifacts:
  research/freebuff_runs/fbq_fs_20261228_0809_0003_large_spread_favorite_alt_spread_cushions_study.py
  research/freebuff_runs/fbq_fs_20261228_0809_0003_work/results.json
  research/freebuff_runs/fbq_fs_20261228_0809_0003_work/multiple_testing_ledger.csv
  research/freebuff_runs/fbq_fs_20261228_0809_0003_work/maker_check.json
  research/freebuff_runs/fbq_fs_20261228_0809_0003_work/evals/eval_F3_primary_fav_alt_85_95.json
  research/freebuff_runs/fbq_fs_20261228_0809_0003_work/evals/blind_claims.json
  research/freebuff_runs/fbq_fs_20261228_0809_0003_work/evals/blind_result.json
  research/freebuff_runs/FBQ-FS-20261228-0809-0003.md
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import time
from difflib import SequenceMatcher
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy import stats, optimize

T0 = time.time()
STUDY = "FBQ-FS-20261228-0809-0003"
STEM = "fbq_fs_20261228_0809_0003_large_spread_favorite_alt_spread_cushions"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
WORK = HERE / "fbq_fs_20261228_0809_0003_work"
EVALS = WORK / "evals"
EVALS.mkdir(parents=True, exist_ok=True)
OUT_JSON = WORK / "results.json"
OUT_LEDGER = WORK / "multiple_testing_ledger.csv"
OUT_MAKER = WORK / "maker_check.json"
OUT_MD = HERE / "FBQ-FS-20261228-0809-0003.md"

QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CBB_DIR = ROOT / "data/cbb"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
MAKER_SIM_CANDIDATES = [
    HERE / "maker_fill_simulator.py",
    HERE / "fbq_ac1228_4_work/inputs/maker_fill_simulator.py",
    HERE / "fbq667_work/maker_fill_simulator.py",
]

SEED = 20261228
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
PRICE_LO, PRICE_HI = 0.85, 0.95
MIN_CELL_N = 20
NOV_EXCL = {"2026-11-28", "2026-11-29"}
HOLDOUT_MAX = "2026-12-26"
ET = ZoneInfo("America/New_York")

FOLDS = [
    {"name": "F1", "train": [2024], "test": 2025, "train_labels": "2023-24", "test_label": "2024-25"},
    {"name": "F2", "train": [2024, 2025], "test": 2026, "train_labels": "2023-24..2024-25", "test_label": "2025-26"},
]
HIST_SEASONS = [2024, 2025, 2026]
F3_SEASON = 2027

TESTS = []
LEDGER_DESCRIPTIVE = []


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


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
        return v if math.isfinite(v) else None
    if isinstance(o, Path):
        return str(o)
    if o is pd.NaT:
        return None
    return o


def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def wilson(k, n, z=1.959963984540054):
    if n <= 0:
        return (None, None)
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (float(c - h), float(c + h))


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _cluster_codes(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    return codes, len(uniq)


def boot_mean(diff, clusters, B=B_BOOT, seed=SEED):
    diff = np.asarray(diff, float)
    clusters = np.asarray(clusters, dtype=object)
    ok = np.isfinite(diff)
    diff = diff[ok]
    clusters = clusters[ok]
    if len(diff) < 2:
        return {"ci": [None, None], "p_two": None, "p_le0": None, "n_clusters": 0, "mean": None}
    codes, C = _cluster_codes(clusters)
    S = np.bincount(codes, weights=diff, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    if C < 2:
        return {"ci": [None, None], "p_two": None, "p_le0": None, "n_clusters": int(C), "mean": float(diff.mean())}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    draws = S[idx].sum(1) / N[idx].sum(1)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 2:
        return {"ci": [None, None], "p_two": None, "p_le0": None, "n_clusters": int(C), "mean": float(diff.mean())}
    p_le0 = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    p_ge0 = float((np.sum(draws >= 0) + 1) / (len(draws) + 1))
    return {"ci": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p_two": float(min(1.0, 2 * min(p_le0, p_ge0))), "p_le0": p_le0,
            "n_clusters": int(C), "mean": float(diff.mean())}


def boot_ratio(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = _cluster_codes(clusters)
    if C < 2:
        return {"ci": [None, None], "p_two": None, "p_le0": None, "n_clusters": int(C), "roi": None}
    P = np.bincount(codes, weights=profit, minlength=C)
    K = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    pb = P[idx].sum(1)
    kb = K[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(kb > 0, pb / kb, np.nan)
    rb = rb[np.isfinite(rb)]
    if len(rb) < 2:
        return {"ci": [None, None], "p_two": None, "p_le0": None, "n_clusters": int(C),
                "roi": float(profit.sum() / cost.sum()) if cost.sum() > 0 else None}
    p_le0 = float((np.sum(rb <= 0) + 1) / (len(rb) + 1))
    p_ge0 = float((np.sum(rb >= 0) + 1) / (len(rb) + 1))
    return {"ci": [float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
            "p_two": float(min(1.0, 2 * min(p_le0, p_ge0))), "p_le0": p_le0, "n_clusters": int(C),
            "roi": float(profit.sum() / cost.sum()) if cost.sum() > 0 else None}


def add_test(**rec):
    TESTS.append(rec)


def make_seed():
    return SEED + len(TESTS) * 7919


# ---------------------------------------------------------------------------
# Historical NCAAB dataset + closing-line-centered B1 Student-t model
# ---------------------------------------------------------------------------
def fit_student_t(y):
    y = np.asarray(y, float)
    y = y[np.isfinite(y)]
    if len(y) < 50:
        return {"sigma": float(np.std(y)) if len(y) else 12.0, "df": 6.0, "n_train": int(len(y))}

    def nll(th):
        sig = math.exp(np.clip(th[0], -5, 5))
        dfv = 2.0 + math.exp(np.clip(th[1], -3, 5))
        z = y / sig
        return float(np.sum(th[0] + 0.5 * (dfv + 1.0) * np.log1p(z * z / dfv)))

    best = None
    for x0 in ([math.log(11.0), math.log(4.0)], [math.log(8.0), math.log(0.5)], [math.log(12.0), math.log(8.0)]):
        r = optimize.minimize(nll, x0, method="Nelder-Mead", options={"maxiter": 2500})
        if best is None or r.fun < best.fun:
            best = r
    return {"sigma": float(math.exp(best.x[0])), "df": float(2.0 + math.exp(best.x[1])), "n_train": int(len(y))}


def fit_student_t_fixed_df(y, dfv):
    y = np.asarray(y, float)
    y = y[np.isfinite(y)]

    def nll(th):
        sig = math.exp(np.clip(float(th), -5, 5))
        z = y / sig
        return float(np.sum(math.log(sig) + 0.5 * (dfv + 1.0) * np.log1p(z * z / dfv)))

    r = optimize.minimize_scalar(nll, bounds=(0.5, 4.0), method="bounded")
    return {"sigma": float(math.exp(r.x)), "df": float(dfv), "n_train": int(len(y))}


def fit_b1_models():
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit='1200MB'")
    h = con.execute(f"""
        SELECT g.season AS season, g.game_id AS game_id, g.game_day AS game_day,
               g.home_abbr AS home_abbr, g.away_abbr AS away_abbr,
               g.home_score AS home_score, g.away_score AS away_score,
               c.home_spread AS home_spread, c.home_ml AS home_ml, c.away_ml AS away_ml
        FROM read_parquet('{CBB_DIR / 'games.parquet'}') g
        JOIN read_parquet('{CBB_DIR / 'closing_lines.parquet'}') c ON g.game_id=c.game_id
        WHERE g.season BETWEEN 2024 AND 2026 AND g.final
          AND g.home_score IS NOT NULL AND g.away_score IS NOT NULL
          AND c.home_spread IS NOT NULL
    """).df()
    con.close()
    h["mar"] = h["home_score"] - h["away_score"]
    h["resid"] = h["mar"] + h["home_spread"]
    h["game_day"] = h["game_day"].astype(str).str[:10]
    fits = {}
    for fold in FOLDS:
        tr = h.loc[h["season"].isin(fold["train"]), "resid"].to_numpy(float)
        fits[fold["name"]] = {
            "t_free": fit_student_t(tr),
            "t_df6": fit_student_t_fixed_df(tr, 6.0),
            "normal": {"sigma": float(np.std(tr, ddof=1)), "df": None, "n_train": int(len(tr))},
            "n_train": int(len(tr)),
        }
        log(f"{fold['name']} B1 fit sigma={fits[fold['name']]['t_free']['sigma']:.3f} "
            f"df={fits[fold['name']]['t_free']['df']:.2f} n_train={len(tr)}")
    tr_all = h["resid"].to_numpy(float)
    b1_all = fit_student_t(tr_all)
    b1_all_normal = {"sigma": float(np.std(tr_all, ddof=1)), "df": None, "n_train": int(len(tr_all))}
    coverage = {
        "n_games_by_season": {int(k): int(v) for k, v in h["season"].value_counts().sort_index().items()},
        "date_min": str(h["game_day"].min()), "date_max": str(h["game_day"].max()),
        "resid_mean": float(h["resid"].mean()), "resid_sd": float(h["resid"].std(ddof=1)),
        "b1_all_t_free": b1_all, "b1_all_normal": b1_all_normal,
    }
    return h, fits, b1_all, coverage


def t_prob_fav_wins_over(line, home_spread, team_side, model):
    """P(team wins by over line) under closing-line-centered symmetric B1 model.

    resid r = (home_margin) + home_spread, E[r]=0, symmetric.
    home team: P(home_margin > L) = P(r > L + home_spread)
    away team: P(away_margin > L) = P(r < home_spread - L)
    """
    sig = model["sigma"]
    dfv = model["df"]
    line = np.asarray(line, float)
    hs = np.asarray(home_spread, float)
    side = np.asarray(team_side)
    if dfv is None:
        p_home = stats.norm.sf((line + hs) / sig)
        p_away = stats.norm.cdf((hs - line) / sig)
    else:
        p_home = stats.t.sf((line + hs) / sig, dfv)
        p_away = stats.t.cdf((hs - line) / sig, dfv)
    return np.where(side == "home", p_home, p_away)


def consensus_main_audit():
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit='1200MB'")
    d = con.execute(f"""
        SELECT game_id, season, book, phase, home_spread, home_spread_odds, away_spread_odds
        FROM read_parquet('{CBB_DIR / 'closing_all_books.parquet'}')
        WHERE season BETWEEN 2024 AND 2027
          AND home_spread IS NOT NULL AND home_spread_odds IS NOT NULL AND away_spread_odds IS NOT NULL
          AND lower(coalesce(phase,'')) = 'explicit_close'
          AND lower(coalesce(book,'')) NOT LIKE '%live%'
    """).df()
    g = con.execute(f"""
        SELECT g.game_id AS game_id, g.season AS season, g.home_score AS home_score,
               g.away_score AS away_score, c.home_spread AS closing_spread
        FROM read_parquet('{CBB_DIR / 'games.parquet'}') g
        LEFT JOIN read_parquet('{CBB_DIR / 'closing_lines.parquet'}') c ON g.game_id=c.game_id
        WHERE g.season BETWEEN 2024 AND 2027 AND g.final
          AND g.home_score IS NOT NULL AND g.away_score IS NOT NULL
    """).df()
    con.close()

    def am_imp(price):
        p = np.asarray(price, float)
        return np.where(p > 0, 100.0 / (p + 100.0), np.where(p < 0, -p / (-p + 100.0), np.nan))

    ih = am_imp(d["home_spread_odds"].to_numpy(float))
    ia = am_imp(d["away_spread_odds"].to_numpy(float))
    ok = np.isfinite(ih) & np.isfinite(ia) & (ih > 0) & (ia > 0)
    d = d.loc[ok].copy()
    d["p_home_cover_book"] = ih[ok] / (ih[ok] + ia[ok])
    d = d.drop(columns=["season"]).merge(
        g[["game_id", "season", "home_score", "away_score", "closing_spread"]], on="game_id", how="inner")
    d = d[np.isclose(d["home_spread"].astype(float), d["closing_spread"].astype(float), atol=1e-6)].copy()
    d["home_margin"] = d["home_score"] - d["away_score"]
    d["home_cover"] = ((d["home_margin"] + d["home_spread"].astype(float)) > 0).astype(float)
    cons = d.groupby(["game_id", "season"], as_index=False).agg(
        p_home_consensus=("p_home_cover_book", "mean"),
        consensus_n_books=("p_home_cover_book", "size"),
        consensus_std=("p_home_cover_book", "std"),
        home_spread=("home_spread", "first"),
        home_cover=("home_cover", "first"),
    )
    cons["consensus_n_books"] = cons["consensus_n_books"].astype(int)
    stats_rows = []
    for s, grp in cons.groupby("season"):
        p = grp["p_home_consensus"].to_numpy(float)
        y = grp["home_cover"].to_numpy(float)
        stats_rows.append(dict(
            season=int(s), n_games=int(len(grp)), mean_n_books=float(grp["consensus_n_books"].mean()),
            mean_p_home_cover=float(p.mean()), std_p_home_cover=float(p.std(ddof=0)),
            realized_home_cover=float(y.mean()),
            brier_consensus=float(np.mean((p - y) ** 2)),
            brier_fair50=float(np.mean((0.5 - y) ** 2)),
            gap_consensus_minus_fair50=float(p.mean() - 0.5),
        ))
    log(f"consensus main audit games={len(cons):,} by_season={ {int(r['season']): r['n_games'] for r in stats_rows} }")
    return cons, stats_rows


def evaluate_hist_fold(h, fold, fits, b1_all):
    name = fold["name"]
    tr = h[h["season"].isin(fold["train"])]
    te = h[h["season"] == fold["test"]].copy()
    assert len(set(tr["game_id"]) & set(te["game_id"])) == 0, f"gid overlap {name}"
    b1_free = fits[name]["t_free"]
    b1_norm = fits[name]["normal"]
    b1_df6 = fits[name]["t_df6"]
    rows = []
    for r in te.itertuples(index=False):
        M = abs(r.home_spread)
        home_fav = r.home_spread < 0
        fav_side = "home" if home_fav else "away"
        fav_margin = r.mar if home_fav else -r.mar
        # 0.5 lattice across Kalshi line range
        for L in np.arange(1.5, min(M + 20.0, 60.0) + 0.1, 1.0):
            p = float(t_prob_fav_wins_over(L, r.home_spread, fav_side, b1_free))
            p_norm = float(t_prob_fav_wins_over(L, r.home_spread, fav_side, b1_norm))
            p_df6 = float(t_prob_fav_wins_over(L, r.home_spread, fav_side, b1_df6))
            hit = 1.0 if fav_margin > L else 0.0
            rows.append((r.game_id, r.game_day, M, fav_side, L, p, p_norm, p_df6, hit))
    d = pd.DataFrame(rows, columns=["gid", "date", "M", "fav_side", "L", "p", "p_norm", "p_df6", "hit"])
    # dog wins-by-over lattice (NO side = favorite cushion)
    rows2 = []
    for r in te.itertuples(index=False):
        M = abs(r.home_spread)
        home_fav = r.home_spread < 0
        dog_side = "away" if home_fav else "home"
        dog_margin = -r.mar if home_fav else r.mar
        for L in np.arange(1.5, 20.5, 1.0):
            p_dog = float(t_prob_fav_wins_over(L, r.home_spread, dog_side, b1_free))
            rows2.append((r.game_id, r.game_day, M, L, 1.0 - p_dog, 1.0 if dog_margin > L else 0.0))
    dd = pd.DataFrame(rows2, columns=["gid", "date", "M", "L", "p_no", "hit_no"])
    # favorite NO big-line (fade fav covering L > main)
    rows3 = []
    for r in te.itertuples(index=False):
        M = abs(r.home_spread)
        home_fav = r.home_spread < 0
        fav_side = "home" if home_fav else "away"
        fav_margin = r.mar if home_fav else -r.mar
        for L in np.arange(max(1.5, M + 1.5), min(M + 25.0, 70.0) + 0.1, 1.0):
            p_fav = float(t_prob_fav_wins_over(L, r.home_spread, fav_side, b1_free))
            rows3.append((r.game_id, r.game_day, M, L, 1.0 - p_fav, 1.0 if fav_margin > L else 0.0))
    db = pd.DataFrame(rows3, columns=["gid", "date", "M", "L", "p_no", "hit_no"])
    log(f"{name} lattice fav={len(d):,} dog_no={len(dd):,} fav_no_big={len(db):,} test_games={len(te):,}")

    cells = []

    def add_cell(arm, sub, ycol, pcol, family, metric_note=""):
        if len(sub) < MIN_CELL_N:
            return None
        y = sub[ycol].to_numpy(float)
        p = sub[pcol].to_numpy(float)
        gid = sub["gid"].astype(str).to_numpy()
        date = sub["date"].astype(str).to_numpy()
        diff = y - p
        b_g = boot_mean(diff, gid, B=B_BOOT, seed=make_seed())
        b_d = boot_mean(diff, date, B=B_BOOT, seed=make_seed())
        brier = float(np.mean((p - y) ** 2))
        ll = float(-np.mean(y * np.log(np.clip(p, 1e-9, 1 - 1e-9)) + (1 - y) * np.log(np.clip(1 - p, 1e-9, 1 - 1e-9))))
        rec = dict(
            part="hist", family=family, fold=name, arm=arm, metric=metric_note or "calibration_gap_vs_B1",
            n=int(len(sub)), n_games=int(sub["gid"].nunique()), n_dates=int(sub["date"].nunique()),
            hit=float(y.mean()), mean_model_p=float(p.mean()), gap=float(diff.mean()),
            ci_gid=b_g["ci"], p_gid=b_g["p_two"], ci_date=b_d["ci"], p_date=b_d["p_two"],
            brier=float(brier), logloss=float(ll),
        )
        cells.append(rec)
        for cl, b in (("gid", b_g), ("date", b_d)):
            add_test(id=f"HIST|{name}|{arm}|gap_B1|{cl}", part="hist", kind="calibration", family=f"hist_calibration_{family}",
                     fold=name, arm=arm, metric="hit_minus_B1", cluster=cl, n=int(len(sub)),
                     n_games=int(sub["gid"].nunique()), n_dates=int(sub["date"].nunique()),
                     value=float(diff.mean()), ci=b["ci"], p_value=b["p_two"])
        return rec

    band = d[(d["p"] >= 0.85) & (d["p"] < 0.95)]
    add_cell("fav_yes_85_95_B1t", band, "hit", "p", "primary")
    add_cell("fav_yes_80_85_near", d[(d["p"] >= 0.80) & (d["p"] < 0.85)], "hit", "p", "near_band")
    add_cell("fav_yes_95_975_near", d[(d["p"] >= 0.95) & (d["p"] < 0.975)], "hit", "p", "near_band")
    add_cell("fav_yes_85_95_B1normal", d[(d["p_norm"] >= 0.85) & (d["p_norm"] < 0.95)], "hit", "p_norm", "b1_sensitivity")
    add_cell("fav_yes_85_95_B1tdf6", d[(d["p_df6"] >= 0.85) & (d["p_df6"] < 0.95)], "hit", "p_df6", "b1_sensitivity")
    add_cell("near_main_fav_yes", d[(d["L"] - d["M"]).abs() <= 1.5], "hit", "p", "near_main")
    # inverse side of favorite 85-95 YES (take NO: p_inv=1-p, hit_inv=1-hit)
    inv = band.copy()
    inv["hit_inv"] = 1.0 - inv["hit"]
    inv["p_inv"] = 1.0 - inv["p"]
    add_cell("inverse_no_fav_85_95", inv, "hit_inv", "p_inv", "inverse")
    add_cell("fav_plus_cushion_no_dog_85_95", dd[(dd["p_no"] >= 0.85) & (dd["p_no"] < 0.95)], "hit_no", "p_no", "fav_plus_cushion")
    add_cell("fav_no_bigline_85_95", db[(db["p_no"] >= 0.85) & (db["p_no"] < 0.95)], "hit_no", "p_no", "fav_no_bigline")
    # price/probability calibration buckets
    for label, lo, hi in [("50_65", 0.50, 0.65), ("65_80", 0.65, 0.80), ("80_85", 0.80, 0.85),
                          ("85_90", 0.85, 0.90), ("90_95", 0.90, 0.95), ("95_100", 0.95, 1.0001)]:
        add_cell(f"fav_yes_bucket_{label}", d[(d["p"] >= lo) & (d["p"] < hi)], "hit", "p", "calib_bucket")
    # large-spread tiers on primary band (all band rows should be large spread)
    for thr in [15.5, 20.5, 25.5]:
        add_cell(f"fav_yes_85_95_M_ge_{thr}", band[band["M"] >= thr], "hit", "p", "large_spread_tier")
    # near-miss outcome dilations for primary band (descriptive ledger rows)
    band_margin_diff_hist = None
    if len(band):
        srow = dict(part="hist", family="near_miss_outcome", fold=name, arm="fav_yes_85_95",
                    metric="band_n", n=int(len(band)), n_games=int(band["gid"].nunique()),
                    n_dates=int(band["date"].nunique()), hit=float(band["hit"].mean()),
                    mean_model_p=float(band["p"].mean()), gap=float(band["hit"].mean() - band["p"].mean()))
        LEDGER_DESCRIPTIVE.append(srow)
        # excess distribution requires margin; we only have binary hit in lattice; compute near-miss separately below
    return d, cells, band


def hist_near_miss_outcomes(h, fold, b1_free):
    te = h[h["season"] == fold["test"]]
    rows = []
    for r in te.itertuples(index=False):
        M = abs(r.home_spread); home_fav = r.home_spread < 0
        fav_side = "home" if home_fav else "away"
        fav_margin = r.mar if home_fav else -r.mar
        for L in np.arange(1.5, min(M + 20.0, 60.0) + 0.1, 1.0):
            p = float(t_prob_fav_wins_over(L, r.home_spread, fav_side, b1_free))
            if 0.85 <= p < 0.95:
                rows.append(fav_margin - L)
    ex = np.asarray(rows, float)
    if len(ex) == 0:
        return {}
    return dict(
        fold=fold["name"], n=int(len(ex)),
        bare_cover_share=float(((ex > 0) & (ex <= 1.5)).mean()),
        bare_miss_share=float(((ex >= -1.5) & (ex < 0)).mean()),
        exact_half_miss_share=float((ex == -0.5).mean()),
        mean_excess_points=float(ex.mean()),
    )


# ---------------------------------------------------------------------------
# F3 real Kalshi panel (Dec-2026 quote_time_log + results.jsonl)
# ---------------------------------------------------------------------------
def load_results_map():
    res_map = {}
    n_res = 0
    res_dates = set()
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            tkr = str(o.get("ticker"))
            st = o.get("status")
            rs = o.get("result")
            if st == "finalized" and rs in ("yes", "no"):
                res_map[tkr] = rs
            ts = o.get("settled") or o.get("fetched_at")
            if ts:
                try:
                    t = pd.Timestamp(str(ts))
                    if t.tzinfo is None:
                        t = t.tz_localize("UTC")
                    res_dates.add(t.tz_convert(ET).strftime("%Y-%m-%d"))
                except Exception:
                    pass
    return res_map, n_res, sorted(res_dates)


def f3_coverage_audit():
    qglob = str(QUOTE_LOG / "*.parquet")
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit='1200MB'")
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{qglob}', union_by_name=True)
    """).df().iloc[0].to_dict()
    by_sport = con.execute(f"""
        SELECT sport, count(distinct ticker) legs,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates
        FROM read_parquet('{qglob}', union_by_name=True) GROUP BY 1 ORDER BY legs DESC
    """).df().to_dict("records")
    con.close()
    res_map, n_res, res_dates = load_results_map()
    full_gate = bool(int(cov_all["et_dates"]) >= 15 and int(cov_all["legs"]) >= 23000
                     and n_res >= 23000 and len(res_dates) >= 15)
    coverage = dict(
        quote_time_log=dict(n_files=len(glob.glob(qglob)), rows=int(cov_all["rows"]),
                            unique_legs=int(cov_all["legs"]), unique_gids=int(cov_all["gids"]),
                            et_dates=int(cov_all["et_dates"]),
                            date_min=str(cov_all["d0"]), date_max=str(cov_all["d1"])),
        results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                           date_min=res_dates[0] if res_dates else None,
                           date_max=res_dates[-1] if res_dates else None),
        by_sport=by_sport, full_f3_coverage_gate=full_gate,
        note="Full multi-sport Dec-2026 quote_time_log + results.jsonl coverage; ET slate_date = game_start_utc -> America/New_York; Nov 28-29 excluded.",
    )
    log(f"quote coverage legs={int(cov_all['legs']):,} dates={int(cov_all['et_dates'])} results={n_res:,}/{len(res_dates)} gate={full_gate}")
    return coverage, res_map


def norm_team(s):
    s = str(s).lower().replace("&", " and ")
    s = re.sub(r"[^a-z ]", " ", s)
    s = re.sub(r"\bst\b", "state", s)
    return " ".join(s.split())


def team_sim(a, b):
    na, nb = norm_team(a), norm_team(b)
    if na == nb:
        return 1.0
    if na.startswith(nb) or nb.startswith(na):
        return 0.95
    ta, tb = set(na.split()), set(nb.split())
    j = len(ta & tb) / max(1, len(ta | tb))
    return max(SequenceMatcher(None, na, nb).ratio(), j + 0.15 * len(ta & tb))


def build_f3_panel(res_map, b1_all, b1_all_normal):
    qglob = str(QUOTE_LOG / "*.parquet")
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit='1200MB'")
    qmeta = f"""
        WITH base AS (
            SELECT ticker, series, game_key AS gid, CAST(game_id AS VARCHAR) game_id, line,
                   yes_sub_title AS sub, snapshot_ts_utc, game_start_utc, minutes_to_tip,
                   yes_bid, yes_ask, no_bid, no_ask,
                   (yes_ask - yes_bid) AS sp_y, (no_ask - no_bid) AS sp_n,
                   model_p, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker ORDER BY abs(minutes_to_tip - 30), minutes_to_tip) rn
            FROM read_parquet('{qglob}', union_by_name=True)
            WHERE series='KXNCAAMBSPREAD' AND side='yes' AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, line, sub, gid, game_id, sd, minutes_to_tip AS mtt,
               yes_bid AS yb, yes_ask AS ya, no_bid AS nb, no_ask AS na, sp_y, sp_n
        FROM base WHERE rn=1
    """
    df = con.execute(qmeta).df()
    cbbg = con.execute(f"""
        SELECT CAST(g.game_id AS VARCHAR) game_id, g.game_day AS game_day,
               g.home_abbr AS home_abbr, g.away_abbr AS away_abbr,
               g.home_name AS home_name, g.away_name AS away_name,
               g.home_score AS home_score, g.away_score AS away_score,
               c.home_spread AS home_spread, c.home_ml AS home_ml, c.away_ml AS away_ml
        FROM read_parquet('{CBB_DIR / 'games.parquet'}') g
        LEFT JOIN read_parquet('{CBB_DIR / 'closing_lines.parquet'}') c ON g.game_id=c.game_id
        WHERE g.season = 2027
    """).df()
    con.close()
    df = df[(df["sp_y"] >= -1e-9) & (df["sp_y"] <= SPREAD_MAX + 1e-9)
            & (df["sp_n"] >= -1e-9) & (df["sp_n"] <= SPREAD_MAX + 1e-9)
            & (df["ya"] > 0) & (df["ya"] < 1) & (df["na"] > 0) & (df["na"] < 1)].copy()
    df["result"] = df["ticker"].map(res_map)
    df["sd"] = df["sd"].astype(str)
    df = df[df["result"].notna() & (df["sd"] <= HOLDOUT_MAX) & ~df["sd"].isin(list(NOV_EXCL))].copy()
    log(f"F3 T-30 settled panel rows={len(df):,} tickers={df['ticker'].nunique():,} dates={df['sd'].nunique()}")

    cbbg["day"] = cbbg["game_day"].astype(str).str[:10]
    bydate = {d: v for d, v in cbbg.groupby("day")}
    df["team_name"] = df["sub"].str.replace(r" wins by over [\d.]+ points$", "", regex=True)
    gk = df.groupby("gid").agg(teams=("team_name", lambda s: sorted(set(s))),
                               gid_col=("game_id", "first")).reset_index()

    def gk_date(gkstr):
        tok = gkstr.split("|")[1][:7]
        return pd.to_datetime("20" + tok[:2] + tok[2:5] + tok[5:7], format="%Y%b%d").strftime("%Y-%m-%d")

    gk["dtok"] = gk["gid"].map(gk_date)
    rows = []
    for r in gk.itertuples(index=False):
        best = (0.0, None, None)
        if pd.notna(r.gid_col):
            mm = cbbg[cbbg["game_id"] == str(r.gid_col)]
            if len(mm):
                best = (9.0, str(r.gid_col), "game_id_col")
        if best[1] is None:
            cands = []
            for off in [0, -1, 1]:
                d = (pd.Timestamp(r.dtok) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
                if d in bydate:
                    cands.append(bydate[d])
            if cands:
                cdf = pd.concat(cands, ignore_index=True)
                for gr in cdf.itertuples(index=False):
                    sc = sum(max(team_sim(t, gr.home_name), team_sim(t, gr.away_name)) for t in r.teams) / max(1, len(r.teams))
                    if sc > best[0]:
                        best = (sc, gr.game_id, "fuzzy")
        rows.append((r.gid, best[1], best[0], best[2]))
    mp = pd.DataFrame(rows, columns=["gid", "game_id_map", "match_score", "mapped_source"])
    df = df.drop(columns=["game_id"]).merge(mp, on="gid", how="left")
    df = df.merge(cbbg, left_on="game_id_map", right_on="game_id", how="left")

    def side_match(row):
        if pd.isna(row["home_name"]):
            return None
        sh = team_sim(row["team_name"], row["home_name"])
        sa = team_sim(row["team_name"], row["away_name"])
        if max(sh, sa) < 0.65:
            return None
        return "home" if sh >= sa else "away"

    df["team_side"] = df.apply(side_match, axis=1)
    df["team_margin"] = np.where(df["team_side"] == "home",
                                 df["home_score"] - df["away_score"],
                                 np.where(df["team_side"] == "away",
                                          df["away_score"] - df["home_score"], np.nan))
    df["actual_yes"] = (df["team_margin"] > df["line"]).astype(float)
    df["kalshi_yes"] = (df["result"] == "yes").astype(float)
    valid = df["team_margin"].notna() & df["team_side"].notna()
    agree_rate = float((df.loc[valid, "actual_yes"] == df.loc[valid, "kalshi_yes"]).mean()) if valid.sum() else None
    df["agree"] = df["actual_yes"] == df["kalshi_yes"]
    n_valid = int(valid.sum())
    n_agree = int((valid & df["agree"]).sum())
    df = df[valid & df["agree"]].copy()
    df["has_close"] = df["home_spread"].notna()
    df["is_fav"] = ((df["team_side"] == "home") & (df["home_spread"] < 0)) | ((df["team_side"] == "away") & (df["home_spread"] > 0))
    df["main_spread"] = df["home_spread"].abs()
    # B1 closing-line probabilities (F3 not used to fit)
    p_b1 = t_prob_fav_wins_over(df["line"], df["home_spread"], df["team_side"], b1_all)
    p_norm = t_prob_fav_wins_over(df["line"], df["home_spread"], df["team_side"], b1_all_normal)
    df["p_b1_yes"] = np.where(df["has_close"], p_b1, np.nan)
    df["p_b1_norm_yes"] = np.where(df["has_close"], p_norm, np.nan)
    df["won_yes"] = (df["result"] == "yes").astype(float)
    df["won_no"] = (df["result"] == "no").astype(float)
    df["game_id"] = df["game_id_map"].astype(str)

    by_date = df.groupby("sd").size().to_dict()
    mapping = dict(
        n_gids=int(len(gk)),
        mapped_game_id_col=int((mp["mapped_source"] == "game_id_col").sum()),
        mapped_fuzzy=int((mp["mapped_source"] == "fuzzy").sum()),
        unmapped=int(mp["game_id_map"].isna().sum()),
        match_score_min_kept=float(mp["match_score"].dropna().min()) if mp["match_score"].notna().any() else None,
        panel_rows_before_outcome_validation=int(n_valid),
        outcome_validation_rows=int(n_valid),
        outcome_validation_agree=int(n_agree),
        outcome_agreement=agree_rate,
        n_legs_kept=int(len(df)), n_games=int(df["game_id"].nunique()), n_dates=int(df["sd"].nunique()),
        date_min=str(df["sd"].min()), date_max=str(df["sd"].max()),
        by_date={str(k): int(v) for k, v in sorted(by_date.items())},
        with_closing=int(df["has_close"].sum()),
        games_with_closing=int(df.loc[df["has_close"], "game_id"].nunique()),
        note="game_id column used where present; fuzzy team-name + ET date (+/-1d) mapping for missing; outcome validated vs cbb final scores (team margin > line == Kalshi result).",
    )
    log(f"F3 mapping kept={len(df):,} games={df['game_id'].nunique()} dates={df['sd'].nunique()} agree={agree_rate} with_close={int(df['has_close'].sum())}")
    return df, mapping


# ---------------------------------------------------------------------------
# F3 arm evaluation
# ---------------------------------------------------------------------------
def arm_stats(df, mask, arm, side, price_col, won_col, p_col, family, part="f3", fold="F3", require_close=True):
    sub = df.loc[mask].copy()
    if require_close:
        sub = sub[sub["has_close"]]
    if len(sub) < MIN_CELL_N:
        return dict(arm=arm, side=side, family=family, n=int(len(sub)), status="skipped_n<20")
    price = sub[price_col].to_numpy(float)
    y = sub[won_col].to_numpy(float)
    p = sub[p_col].to_numpy(float)
    gid = sub["game_id"].astype(str).to_numpy()
    date = sub["sd"].astype(str).to_numpy()
    fee = kalshi_fee(price, TAKER)
    profit = np.where(y > 0, 1.0 - price, -price) - fee
    cost = price + fee
    gap_p = y - price
    b_g = boot_mean(gap_p, gid, B=B_BOOT, seed=make_seed())
    b_d = boot_mean(gap_p, date, B=B_BOOT, seed=make_seed())
    roi_g = boot_ratio(profit, cost, gid, B=B_BOOT, seed=make_seed())
    roi_d = boot_ratio(profit, cost, date, B=B_BOOT, seed=make_seed())
    likely = y - p
    pb_g = boot_mean(likely, gid, B=B_BOOT, seed=make_seed())
    pb_d = boot_mean(likely, date, B=B_BOOT, seed=make_seed())
    brier_mkt = float(np.mean((price - y) ** 2))
    brier_mod = float(np.mean((p - y) ** 2))
    ll_mkt = float(-np.mean(y * np.log(np.clip(price, 1e-9, 1 - 1e-9)) + (1 - y) * np.log(np.clip(1 - price, 1e-9, 1 - 1e-9))))
    ll_mod = float(-np.mean(y * np.log(np.clip(p, 1e-9, 1 - 1e-9)) + (1 - y) * np.log(np.clip(1 - p, 1e-9, 1 - 1e-9))))
    bdiff = (p - y) ** 2 - (price - y) ** 2
    bd_g = boot_mean(bdiff, gid, B=B_BOOT, seed=make_seed())
    bd_d = boot_mean(bdiff, date, B=B_BOOT, seed=make_seed())
    k = int(y.sum())
    lo, hi = wilson(k, len(y))
    rec = dict(
        arm=arm, side=side, family=family, part=part, fold=fold, status="ok",
        n=int(len(sub)), n_games=int(sub["game_id"].nunique()), n_dates=int(sub["sd"].nunique()),
        avg_price=float(price.mean()), hit_rate=float(y.mean()), wilson95=[lo, hi],
        hit_minus_price=float(gap_p.mean()), hit_minus_price_ci_gid=b_g["ci"], p_hit_minus_price_gid=b_g["p_two"],
        hit_minus_price_ci_date=b_d["ci"], p_hit_minus_price_date=b_d["p_two"],
        mean_b1_p=float(p.mean()), hit_minus_b1=float(likely.mean()),
        hit_minus_b1_ci_gid=pb_g["ci"], p_hit_minus_b1_gid=pb_g["p_two"],
        hit_minus_b1_ci_date=pb_d["ci"], p_hit_minus_b1_date=pb_d["p_two"],
        b1_minus_price=float(p.mean() - price.mean()),
        brier_market=brier_mkt, brier_model=brier_mod,
        brier_skill_vs_market=float(1.0 - brier_mod / brier_mkt) if brier_mkt > 0 else None,
        brier_diff_model_minus_market=float(bdiff.mean()),
        brier_diff_ci_gid=bd_g["ci"], brier_diff_ci_date=bd_d["ci"],
        logloss_market=ll_mkt, logloss_model=ll_mod,
        roi_pre_fee=float((np.where(y > 0, 1.0 - price, -price)).sum() / price.sum()),
        roi_taker_post_fee=float(profit.sum() / cost.sum()),
        roi_taker_ci_gid=roi_g["ci"], p_roi_gid=roi_g["p_two"],
        roi_taker_ci_date=roi_d["ci"], p_roi_date=roi_d["p_two"],
        avg_fee=float(fee.mean()),
    )
    # register tests
    for cl, ci_, p_ in (("gid", b_g["ci"], b_g["p_two"]), ("date", b_d["ci"], b_d["p_two"])):
        add_test(id=f"F3|{fold}|{arm}|hit_minus_price|{cl}", part=part, kind="calibration", family=f"f3_calibration_{family}",
                 fold=fold, arm=arm, metric="hit_minus_price", cluster=cl, n=int(len(sub)),
                 n_games=int(sub["game_id"].nunique()), n_dates=int(sub["sd"].nunique()),
                 value=float(gap_p.mean()), ci=ci_, p_value=p_)
    for cl, ci_, p_ in (("gid", pb_g["ci"], pb_g["p_two"]), ("date", pb_d["ci"], pb_d["p_two"])):
        add_test(id=f"F3|{fold}|{arm}|hit_minus_B1|{cl}", part=part, kind="calibration", family=f"f3_calibration_B1_{family}",
                 fold=fold, arm=arm, metric="hit_minus_B1", cluster=cl, n=int(len(sub)),
                 n_games=int(sub["game_id"].nunique()), n_dates=int(sub["sd"].nunique()),
                 value=float(likely.mean()), ci=ci_, p_value=p_)
    for cl, ci_, p_ in (("gid", roi_g["ci"], roi_g["p_two"]), ("date", roi_d["ci"], roi_d["p_two"])):
        add_test(id=f"F3|{fold}|{arm}|roi_taker_post_fee|{cl}", part=part, kind="roi", family="f3_taker_roi",
                 fold=fold, arm=arm, metric="roi_taker_post_fee", cluster=cl, n=int(len(sub)),
                 n_games=int(sub["game_id"].nunique()), n_dates=int(sub["sd"].nunique()),
                 value=float(profit.sum() / cost.sum()), ci=ci_, p_value=p_)
    for cl, ci_ in (("gid", bd_g["ci"]), ("date", bd_d["ci"])):
        add_test(id=f"F3|{fold}|{arm}|brier_diff_model_minus_market|{cl}", part=part, kind="score", family="f3_brier_skill",
                 fold=fold, arm=arm, metric="brier_diff_model_minus_market", cluster=cl, n=int(len(sub)),
                 n_games=int(sub["game_id"].nunique()), n_dates=int(sub["sd"].nunique()),
                 value=float(bdiff.mean()), ci=ci_, p_value=None)
    return rec


def f3_arm_table(df):
    results = []
    arms = []
    # primary
    m_prim = df["is_fav"] & (df["line"] < df["main_spread"]) & (df["ya"] >= PRICE_LO) & (df["ya"] <= PRICE_HI)
    arms.append(("primary_fav_yes_85_95", m_prim, "yes", "ya", "won_yes", "p_b1_yes", "primary", True))
    # boundary near-miss price bands
    arms.append(("nearband_fav_yes_80_85", df["is_fav"] & (df["line"] < df["main_spread"]) & (df["ya"] >= 0.80) & (df["ya"] < 0.85),
                 "yes", "ya", "won_yes", "p_b1_yes", "near_band", True))
    arms.append(("nearband_fav_yes_95_100", df["is_fav"] & (df["line"] < df["main_spread"]) & (df["ya"] > 0.95) & (df["ya"] < 1.0),
                 "yes", "ya", "won_yes", "p_b1_yes", "near_band", True))
    # near-main lines
    m_nm = df["is_fav"] & ((df["line"] - df["main_spread"]).abs() <= 1.5)
    arms.append(("nearmain_fav_yes", m_nm, "yes", "ya", "won_yes", "p_b1_yes", "near_main", True))
    arms.append(("nearmain_fav_no", m_nm, "no", "na", "won_no", "p_b1_yes_inv", "near_main", True))
    # fav plus cushion via NO on dog
    p_inv = df["p_b1_yes"].rsub(1.0)
    df["p_b1_yes_inv"] = 1.0 - df["p_b1_yes"]
    arms.append(("dog_no_85_95_fav_cushion", (~df["is_fav"]) & (df["na"] >= PRICE_LO) & (df["na"] <= PRICE_HI),
                 "no", "na", "won_no", "p_b1_yes_inv", "fav_plus_cushion", True))
    arms.append(("fav_no_bigline_85_95", df["is_fav"] & (df["line"] > df["main_spread"]) & (df["na"] >= PRICE_LO) & (df["na"] <= PRICE_HI),
                 "no", "na", "won_no", "p_b1_yes_inv", "fav_no_bigline", True))
    # inverse side of primary (NO at 5-15c on same contracts)
    arms.append(("inverse_primary_no_cheap", m_prim, "no", "na", "won_no", "p_b1_yes_inv", "inverse", True))
    # large spread tiers on primary
    for thr in [15.5, 20.5, 25.5]:
        arms.append((f"primary_M_ge_{thr}", m_prim & (df["main_spread"] >= thr),
                     "yes", "ya", "won_yes", "p_b1_yes", "large_spread_tier", True))
    # home/away favorite split
    arms.append(("primary_home_fav", m_prim & (df["team_side"] == "home"), "yes", "ya", "won_yes", "p_b1_yes", "side_split", True))
    arms.append(("primary_away_fav", m_prim & (df["team_side"] == "away"), "yes", "ya", "won_yes", "p_b1_yes", "side_split", True))
    # price calibration buckets among favorite alt lines (all favorite alt, line<main)
    fav_alt = df["is_fav"] & (df["line"] < df["main_spread"])
    for label, lo, hi, incl_hi in [("50_65", 0.50, 0.65, False), ("65_80", 0.65, 0.80, False),
                                    ("80_85", 0.80, 0.85, False), ("85_90", 0.85, 0.90, True),
                                    ("90_95", 0.90, 0.95, True), ("95_100", 0.95, 1.0001, False)]:
        if label == "85_90":
            m = fav_alt & (df["ya"] >= 0.85) & (df["ya"] <= 0.90)
        elif label == "90_95":
            m = fav_alt & (df["ya"] > 0.90) & (df["ya"] <= 0.95)
        else:
            m = fav_alt & (df["ya"] >= lo) & (df["ya"] < hi)
        arms.append((f"fav_alt_bucket_{label}", m, "yes", "ya", "won_yes", "p_b1_yes", "calib_bucket", True))
    # B1 normal sensitivity on primary
    df["p_b1_norm_yes_inv"] = 1.0 - df["p_b1_norm_yes"]
    arms.append(("primary_pB1normal_same_rows", m_prim, "yes", "ya", "won_yes", "p_b1_norm_yes", "b1_sensitivity", True))

    for arm, mask, side, price_col, won_col, p_col, fam, req_close in arms:
        rec = arm_stats(df, mask, arm, side, price_col, won_col, p_col, fam, require_close=req_close)
        results.append(rec)
        if rec.get("status") == "skipped_n<20":
            LEDGER_DESCRIPTIVE.append(dict(part="f3", family=fam, fold="F3", arm=arm, metric="skipped_n<20",
                                           n=int(rec.get("n", 0)), note="n<20"))

    # near-miss outcome diagnostics on primary rows (descriptive)
    prim = df.loc[m_prim & df["has_close"]].copy()
    if len(prim):
        exc = (prim["team_margin"] - prim["line"]).to_numpy(float)
        LEDGER_DESCRIPTIVE.append(dict(part="f3", family="near_miss_outcome", fold="F3", arm="primary_fav_yes_85_95",
                                       metric="bare_cover_share", n=int(len(prim)), value=float(((exc > 0) & (exc <= 1.5)).mean())))
        LEDGER_DESCRIPTIVE.append(dict(part="f3", family="near_miss_outcome", fold="F3", arm="primary_fav_yes_85_95",
                                       metric="bare_miss_share", n=int(len(prim)), value=float(((exc >= -1.5) & (exc < 0)).mean())))
        LEDGER_DESCRIPTIVE.append(dict(part="f3", family="near_miss_outcome", fold="F3", arm="primary_fav_yes_85_95",
                                       metric="exact_half_miss_share", n=int(len(prim)), value=float((exc == -0.5).mean())))
        LEDGER_DESCRIPTIVE.append(dict(part="f3", family="near_miss_outcome", fold="F3", arm="primary_fav_yes_85_95",
                                       metric="mean_excess_points", n=int(len(prim)), value=float(exc.mean())))
    return results


# ---------------------------------------------------------------------------
# Maker adverse-selection simulation (CoS-064 guardrail 3)
# ---------------------------------------------------------------------------
def find_maker_sim():
    for p in MAKER_SIM_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("maker_fill_simulator.py not found in candidates")


def load_maker_module():
    path = find_maker_sim()
    spec = importlib.util.spec_from_file_location("maker_sim", str(path))
    ms = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ms)
    return ms, path


def run_maker(df, meta_cols):
    log("=== maker fill-conditional adverse-selection simulation ===")
    ms, ms_path = load_maker_module()
    res_map, _, _ = load_results_map()
    qglob = str(QUOTE_LOG / "*.parquet")
    tks = set(df["ticker"])
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit='1200MB'")
    qp = con.execute(f"""
        SELECT ticker, side, series, game_key AS gid, snapshot_ts_utc, game_start_utc, minutes_to_tip,
               pregame, bid, ask, yes_bid, yes_ask, no_bid, no_ask, (ask - bid) AS spread,
               model_p, ask_valid,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date
        FROM read_parquet('{qglob}', union_by_name=True)
        WHERE series='KXNCAAMBSPREAD' AND side IN ('yes','no') AND pregame AND ask_valid
          AND bid > 0 AND ask > 0 AND ask < 1 AND (ask - bid) >= 0 AND (ask - bid) <= {SPREAD_MAX}
          AND minutes_to_tip > 0 AND minutes_to_tip <= 270 AND game_start_utc IS NOT NULL
    """).df()
    con.close()
    qp = qp[qp["ticker"].isin(tks)].copy()
    qp["result"] = qp["ticker"].map(res_map)
    qp = qp[qp["result"].notna()].copy()
    qp["snapshot_ts_utc"] = pd.to_datetime(qp["snapshot_ts_utc"], utc=True)
    qp["game_start_utc"] = pd.to_datetime(qp["game_start_utc"], utc=True)
    qp["ts"] = qp["snapshot_ts_utc"]
    qp["gt"] = qp["game_start_utc"]
    qp["slate_date"] = qp["gt"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    qp = qp[~qp["slate_date"].str[5:].isin(["11-28", "11-29"])].copy()
    qp["hit"] = (qp["result"] == qp["side"]).astype(int)
    for c in ["bid", "ask", "minutes_to_tip", "model_p", "spread"]:
        qp[c] = pd.to_numeric(qp[c], errors="coerce")
    qp = qp.sort_values(["ticker", "side", "ts"]).reset_index(drop=True)
    qp = ms.add_future_min_ask(qp)
    meta = df[meta_cols].drop_duplicates("ticker").copy()

    maker_rows = []
    full_cells = 0
    # Arm definition: favorite alt cushion YES, entry ask 85-95c
    for lo, hi, label in ms.TARGET_BINS:
        x = qp[(qp["minutes_to_tip"] > lo) & (qp["minutes_to_tip"] <= hi)].copy()
        if len(x) == 0:
            continue
        x["dist_to_target"] = (x["minutes_to_tip"] - label).abs()
        x = x.sort_values(["ticker", "side", "dist_to_target", "ts"]).drop_duplicates(["ticker", "side"], keep="first")
        x = x[x["future_min_ask"].notna()].copy()
        x["ask_crosses_bid_pretip"] = (x["future_min_ask"] <= x["bid"] + 1e-9).astype(int)
        for variant, col, fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c"), ("mid", "L_mid", "fill_mid")]:
            x[col] = ms.passive_limit(x["bid"], x["ask"], variant)
            x[fcol] = (x["future_min_ask"].to_numpy(float) <= x[col].to_numpy(float) + 1e-9).astype(int)
        x = x.merge(meta, on="ticker", how="left")
        sub = x[(x["side"] == "yes") & (x["is_fav"] == True) & (x["line"] < x["main_spread"])
                & (x["ask"] >= PRICE_LO) & (x["ask"] <= PRICE_HI) & x["has_close"]].copy()
        sub["gid"] = sub["game_id"].astype(str)
        if len(sub) < 10:
            maker_rows.append(dict(horizon=label, arm="primary_fav_yes_85_95", policy="all",
                                   n=int(len(sub)), status="skipped_n<10"))
            continue
        for variant, col, fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c"), ("mid", "L_mid", "fill_mid")]:
            st = ms.cell_stats(sub, col, fcol, B=500, seed=make_seed(), include_date=True)
            if st is None:
                continue
            pt = st["point"]; cg = st["ci_gid"]; cd = st["ci_date"]
            rec = dict(horizon=label, arm="primary_fav_yes_85_95", policy=variant, status="ok",
                       n=int(pt["n"]), n_fill=int(pt["n_fill"]), n_games=int(pt.get("n_games") or 0),
                       n_dates=int(pt.get("n_dates") or 0), fill_rate=pt["fill_rate"],
                       y_all=pt["y_all"], y_fill=pt["y_fill"], y_unfilled=pt["y_unfilled"],
                       adverse_vs_all=pt["adverse_vs_all"], mean_ask=pt["mean_ask"],
                       close_price=pt.get("close_price"), roi_fill=pt["roi_fill_ceil"],
                       roi_uncond=pt["roi_uncond_ceil"], roi_fill_fee0=pt["roi_fill_fee0"],
                       ci_gid_roi=cg.get("roi_fill_ceil"), ci_date_roi=cd.get("roi_fill_ceil"),
                       p_roi_fill_pos_gid=cg.get("p_roi_fill_pos"), p_roi_fill_pos_date=cd.get("p_roi_fill_pos"),
                       ci_gid_adv=cg.get("adverse_vs_all"), ci_date_adv=cd.get("adverse_vs_all"),
                       p_adv_two_gid=cg.get("p_rma_two"), p_adv_two_date=cd.get("p_rma_two"))
            maker_rows.append(rec)
            full_cells += 1
            fam = "maker_full"
            for cl, ci_, p_ in (("gid", cg.get("roi_fill_ceil"), cg.get("p_roi_fill_pos")),
                                ("date", cd.get("roi_fill_ceil"), cd.get("p_roi_fill_pos"))):
                p_two = float(min(1.0, 2 * p_)) if p_ is not None else None
                add_test(id=f"F3|F3|MAKER|{label}|{variant}|roi_fill|{cl}", part="f3", kind="maker", family=fam,
                         fold="F3", arm=f"primary_fav_yes_85_95|{label}|{variant}", metric="roi_fill", cluster=cl,
                         n=int(pt["n"]), n_fill=int(pt["n_fill"]), n_games=int(pt.get("n_games") or 0),
                         n_dates=int(pt.get("n_dates") or 0), value=pt["roi_fill_ceil"], ci=ci_, p_value=p_two)
            for cl, ci_, p_ in (("gid", cg.get("adverse_vs_all"), cg.get("p_rma_two")),
                                ("date", cd.get("adverse_vs_all"), cd.get("p_rma_two"))):
                add_test(id=f"F3|F3|MAKER|{label}|{variant}|adverse_vs_all|{cl}", part="f3", kind="maker_as",
                         family="maker_adverse", fold="F3", arm=f"primary_fav_yes_85_95|{label}|{variant}",
                         metric="adverse_vs_all", cluster=cl, n=int(pt["n"]), n_fill=int(pt["n_fill"]),
                         n_games=int(pt.get("n_games") or 0), n_dates=int(pt.get("n_dates") or 0),
                         value=pt["adverse_vs_all"], ci=ci_, p_value=p_)

    # shadow_sim.parquet KXNCAAMBSPREAD subset
    shadow_summary = dict(file=str(SHADOW_SIM), series="KXNCAAMBSPREAD", rows=0, mapped_rows=0,
                          shadow_dates=None, note="fbq404_work/shadow_sim.parquet (raw shadow_quotes.db not touched)")
    shadow_rows = []
    try:
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        shs = sh[sh["series"] == "KXNCAAMBSPREAD"].copy()
        shadow_summary["rows"] = int(len(shs))
        shadow_summary["shadow_dates"] = sorted(shs["slate_date"].astype(str).unique().tolist())
        shs = shs.merge(meta, on="ticker", how="left")
        shadow_summary["mapped_rows"] = int(shs["is_fav"].notna().sum())
        sub = shs[(shs["side"] == "yes") & (shs["is_fav"] == True) & (shs["line"] < shs["main_spread"])
                  & (shs["ask"] >= PRICE_LO) & (shs["ask"] <= PRICE_HI) & (shs["has_close"] == True)
                  & shs["hit"].notna()].copy()
        sub["gid"] = sub["gid"].astype(str)
        if len(sub) >= 5:
            for variant, col, fcol in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
                st = ms.cell_stats(sub, col, fcol, B=500, seed=make_seed(), include_date=True)
                if st is None:
                    continue
                pt = st["point"]; cg = st["ci_gid"]; cd = st["ci_date"]
                rec = dict(horizon="shadow_entry", arm="primary_fav_yes_85_95", policy=variant, status="ok",
                           n=int(pt["n"]), n_fill=int(pt["n_fill"]), n_games=int(pt.get("n_games") or 0),
                           n_dates=int(pt.get("n_dates") or 0), fill_rate=pt["fill_rate"],
                           y_all=pt["y_all"], y_fill=pt["y_fill"], y_unfilled=pt["y_unfilled"],
                           adverse_vs_all=pt["adverse_vs_all"], mean_ask=pt["mean_ask"],
                           close_price=pt.get("close_price"), roi_fill=pt["roi_fill_ceil"],
                           roi_uncond=pt["roi_uncond_ceil"], roi_fill_fee0=pt["roi_fill_fee0"],
                           ci_gid_roi=cg.get("roi_fill_ceil"), ci_date_roi=cd.get("roi_fill_ceil"),
                           p_roi_fill_pos_gid=cg.get("p_roi_fill_pos"), p_roi_fill_pos_date=cd.get("p_roi_fill_pos"),
                           ci_gid_adv=cg.get("adverse_vs_all"), ci_date_adv=cd.get("adverse_vs_all"),
                           p_adv_two_gid=cg.get("p_rma_two"), p_adv_two_date=cd.get("p_rma_two"))
                shadow_rows.append(rec)
                for cl, ci_, p_ in (("gid", cg.get("roi_fill_ceil"), cg.get("p_roi_fill_pos")),
                                    ("date", cd.get("roi_fill_ceil"), cd.get("p_roi_fill_pos"))):
                    p_two = float(min(1.0, 2 * p_)) if p_ is not None else None
                    add_test(id=f"F3|F3|SHADOW|{variant}|roi_fill|{cl}", part="f3_shadow", kind="maker", family="maker_shadow",
                             fold="F3", arm=f"primary_fav_yes_85_95|shadow|{variant}", metric="roi_fill", cluster=cl,
                             n=int(pt["n"]), n_fill=int(pt["n_fill"]), n_games=int(pt.get("n_games") or 0),
                             n_dates=int(pt.get("n_dates") or 0), value=pt["roi_fill_ceil"], ci=ci_, p_value=p_two)
                for cl, ci_, p_ in (("gid", cg.get("adverse_vs_all"), cg.get("p_rma_two")),
                                    ("date", cd.get("adverse_vs_all"), cd.get("p_rma_two"))):
                    add_test(id=f"F3|F3|SHADOW|{variant}|adverse_vs_all|{cl}", part="f3_shadow", kind="maker_as",
                             family="maker_adverse", fold="F3", arm=f"primary_fav_yes_85_95|shadow|{variant}",
                             metric="adverse_vs_all", cluster=cl, n=int(pt["n"]), n_fill=int(pt["n_fill"]),
                             n_games=int(pt.get("n_games") or 0), n_dates=int(pt.get("n_dates") or 0),
                             value=pt["adverse_vs_all"], ci=ci_, p_value=p_)
        shadow_summary["arm_rows"] = int(len(sub))
    except Exception as e:
        shadow_summary["error"] = str(e)
    log(f"maker full cells={full_cells} shadow rows={len(shadow_rows)} shadow mapped={shadow_summary.get('mapped_rows')}")
    return dict(maker_sim_path=str(ms_path), full_panel_horizons=[b[2] for b in ms.TARGET_BINS],
                full=maker_rows, shadow=shadow_rows, shadow_summary=shadow_summary)


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute on primary F3 diagnostic
# ---------------------------------------------------------------------------
def run_frozen_eval(df):
    log("=== frozen_evaluator + blind_recompute on primary F3 diagnostic ===")
    fsum = dict(preds_rows=0, variant="F3_PRIMARY_FAV_ALT_85_95",
                guidance="F3 mapped NCAAB KXNCAAMBSPREAD favorite alt-spread cushion YES 85-95c; p_market=real YES ask; p_model=B1 closing-line Student-t; taker fee")
    blind_summary = None
    try:
        m = df["is_fav"] & (df["line"] < df["main_spread"]) & (df["ya"] >= PRICE_LO) & (df["ya"] <= PRICE_HI) & df["has_close"]
        sub = df.loc[m].copy()
        if len(sub) < 50:
            fsum["error"] = f"n={len(sub)} < 50"
            return fsum, blind_summary
        pdf = pd.DataFrame({
            "outcome": sub["won_yes"].astype(int).to_numpy(),
            "p_market": sub["ya"].to_numpy(float),
            "p_model": sub["p_b1_yes"].to_numpy(float),
            "date": sub["sd"].astype(str).to_numpy(),
            "gid": sub["game_id"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": sub["ticker"].astype(str).to_numpy(),
            "series": "KXNCAAMBSPREAD",
        })
        fsum["preds_rows"] = int(len(pdf))
        tmp_csv = WORK / "tmp_preds_F3_primary.csv"
        outj = EVALS / "eval_F3_primary_fav_alt_85_95.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F3_PRIMARY_FAV_ALT_85_95",
               "--family", "fbq_fs_ncaab_fav_alt_cushion", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                         "log_loss", "log_loss_model", "log_loss_market", "ece_10bin",
                         "roi_pre_fee", "roi_post_fee", "hit_rate", "hit_rate_wilson95",
                         "p_value_roi_post_fee_le0"]
            fsum["eval_file"] = str(outj)
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists() and fsum.get("metrics"):
            claimed = {k: fsum["metrics"].get(k) for k in ["n", "hit_rate", "brier", "log_loss", "roi_pre_fee", "roi_post_fee"]
                       if fsum["metrics"].get(k) is not None}
            cpath = EVALS / "blind_claims.json"
            json.dump(claimed, open(cpath, "w"), indent=1)
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                      "code": br.returncode}
            # strip paths and long comparison details; keep compact evidence
            if isinstance(bj, dict):
                compact = {"result": bj.get("result"), "n_recomputed": bj.get("n_recomputed"),
                           "label_sanity": bj.get("label_sanity"),
                           "split": bj.get("split"),
                           "comparisons": bj.get("comparisons")}
                blind_summary = sanitize(compact)
                json.dump(blind_summary, open(EVALS / "blind_result.json", "w"), indent=1)
            else:
                blind_summary = {"result": "UNPARSED"}
        for pth in (tmp_csv,):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log(f"  frozen eval rows={fsum.get('preds_rows')} metrics={list((fsum.get('metrics') or {}).keys())} blind={None if blind_summary is None else blind_summary.get('result')}")
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    # 1) coverage audit (full multi-date Dec-2026 F3)
    coverage_f3, res_map = f3_coverage_audit()
    coverage, cons_stats = consensus_main_audit()

    # 2) historical dataset + B1 fits
    h, fits, b1_all, hist_cov = fit_b1_models()
    coverage["hist_ncaab"] = hist_cov

    hist_cells = []
    hist_band_desc = []
    hist_near_miss = []
    for fold in FOLDS:
        d, cells, band = evaluate_hist_fold(h, fold, fits, b1_all)
        hist_cells.extend(cells)
        hist_near_miss.append(hist_near_miss_outcomes(h, fold, fits[fold["name"]]["t_free"]))
    log(f"historical cells={len(hist_cells)} tests={len(TESTS)}")

    # 3) F3 panel
    b1_all_normal = {"sigma": hist_cov["b1_all_normal"]["sigma"], "df": None}
    df, mapping = build_f3_panel(res_map, b1_all, b1_all_normal)
    log(f"F3 panel rows={len(df):,} games={df['game_id'].nunique()} dates={df['sd'].nunique()}")

    # 4) F3 arms
    f3_results = f3_arm_table(df)
    log(f"F3 arms evaluated={len(f3_results)} tests={len(TESTS)}")

    # 5) maker adverse-selection sim
    meta_cols = ["ticker", "line", "main_spread", "is_fav", "has_close", "game_id", "team_side", "sd"]
    maker_res = run_maker(df, meta_cols)

    # 6) frozen evaluator + blind recompute on primary F3 diagnostic
    frozen, blind = run_frozen_eval(df)

    # 7) multiplicity across all formal tests
    pvals = np.array([t.get("p_value") if t.get("p_value") is not None else np.nan for t in TESTS], dtype=float)
    q_bh = bh_adjust(pvals)
    q_holm = holm_adjust(pvals)
    for t, qb, qh in zip(TESTS, q_bh, q_holm):
        t["q_bh"] = float(qb) if np.isfinite(qb) else None
        t["q_holm"] = float(qh) if np.isfinite(qh) else None
    families = {}
    for t in TESTS:
        fam = str(t.get("family"))
        families[fam] = families.get(fam, 0) + 1
    n_p = int(np.isfinite(pvals).sum())
    n_bh = int((q_bh <= 0.05).sum()) if n_p else 0
    n_holm = int((q_holm <= 0.05).sum()) if n_p else 0

    # ledger (all formal tests + descriptive variants)
    ledger_rows = []
    for t in TESTS:
        ledger_rows.append(dict(
            variant_id=t.get("id"), family=t.get("family"), part=t.get("part"), fold=t.get("fold"),
            arm=t.get("arm"), metric=t.get("metric"), cluster=t.get("cluster"), n=t.get("n"),
            n_fill=t.get("n_fill"), n_games=t.get("n_games"), n_dates=t.get("n_dates"),
            value=t.get("value"), ci_lo=(t.get("ci") or [None, None])[0],
            ci_hi=(t.get("ci") or [None, None])[1], p_value=t.get("p_value"),
            q_bh=t.get("q_bh"), q_holm=t.get("q_holm"),
        ))
    for drow in LEDGER_DESCRIPTIVE:
        ledger_rows.append(dict(
            variant_id=f"DESC|{drow.get('part')}|{drow.get('fold')}|{drow.get('arm')}|{drow.get('metric')}",
            family=drow.get("family"), part=drow.get("part"), fold=drow.get("fold"), arm=drow.get("arm"),
            metric=drow.get("metric"), cluster=None, n=drow.get("n"), n_fill=None,
            n_games=drow.get("n_games"), n_dates=drow.get("n_dates"),
            value=drow.get("value", drow.get("gap")), ci_lo=None, ci_hi=None,
            p_value=None, q_bh=None, q_holm=None,
        ))
    ledger_df = pd.DataFrame(ledger_rows)
    ledger_df.to_csv(OUT_LEDGER, index=False)
    n_variants = int(len(ledger_df))
    log(f"ledger variants={n_variants} formal_p_tests={n_p} BH<=0.05={n_bh} Holm<=0.05={n_holm}")

    # 8) gates / verdict
    def get_cell(cells, fold, arm):
        for c in cells:
            if c.get("fold") == fold and c.get("arm") == arm:
                return c
        return None

    f1_prim = get_cell(hist_cells, "F1", "fav_yes_85_95_B1t")
    f2_prim = get_cell(hist_cells, "F2", "fav_yes_85_95_B1t")
    hist_gap_both_pos = bool(
        f1_prim and f2_prim and f1_prim["ci_gid"][0] is not None and f2_prim["ci_gid"][0] is not None
        and f1_prim["gap"] > 0 and f2_prim["gap"] > 0
        and f1_prim["ci_gid"][0] > 0 and f2_prim["ci_gid"][0] > 0
    )
    f3_prim = next((r for r in f3_results if r.get("arm") == "primary_fav_yes_85_95"), None)
    f3_roi_both_pos = bool(
        f3_prim and f3_prim.get("status") == "ok"
        and f3_prim.get("roi_taker_ci_gid") and f3_prim["roi_taker_ci_gid"][0] is not None
        and f3_prim.get("roi_taker_ci_date") and f3_prim["roi_taker_ci_date"][0] is not None
        and f3_prim["roi_taker_ci_gid"][0] > 0 and f3_prim["roi_taker_ci_date"][0] > 0
    )
    # q values for primary F3 ROI tests
    q_roi = [t.get("q_holm") for t in TESTS if t.get("arm") == "primary_fav_yes_85_95" and t.get("metric") == "roi_taker_post_fee"]
    q_cal = [t.get("q_holm") for t in TESTS if t.get("arm") == "primary_fav_yes_85_95" and t.get("metric") == "hit_minus_price"]
    q_gap_b1 = [t.get("q_holm") for t in TESTS if t.get("arm") == "primary_fav_yes_85_95" and t.get("metric") == "hit_minus_B1"]
    f3_bh_holm_pass = bool(f3_prim and f3_prim.get("status") == "ok"
                           and all(q is not None and q <= 0.05 for q in q_roi)
                           and all(q is not None and q <= 0.05 for q in q_cal))
    hist_matched_both = False  # no F1/F2 real alt-spread asks exist locally; B1 calibration gaps not consistently positive
    gates = dict(
        hist_f1_gap=f1_prim["gap"] if f1_prim else None,
        hist_f2_gap=f2_prim["gap"] if f2_prim else None,
        hist_f1_ci_gid=f1_prim["ci_gid"] if f1_prim else None,
        hist_f2_ci_gid=f2_prim["ci_gid"] if f2_prim else None,
        hist_gap_positive_both=hist_gap_both_pos,
        hist_real_ask_f1_f2_available=False,
        f3_primary_n=int(f3_prim["n"]) if f3_prim else 0,
        f3_primary_hit=f3_prim.get("hit_rate") if f3_prim else None,
        f3_primary_avg_ask=f3_prim.get("avg_price") if f3_prim else None,
        f3_primary_gap=f3_prim.get("hit_minus_price") if f3_prim else None,
        f3_primary_hit_minus_b1=f3_prim.get("hit_minus_b1") if f3_prim else None,
        f3_primary_roi_taker=f3_prim.get("roi_taker_post_fee") if f3_prim else None,
        f3_primary_roi_ci_gid=f3_prim.get("roi_taker_ci_gid") if f3_prim else None,
        f3_primary_roi_ci_date=f3_prim.get("roi_taker_ci_date") if f3_prim else None,
        f3_primary_roi_positive_both=bool(f3_roi_both_pos),
        f3_primary_q_holm_roi=q_roi,
        f3_primary_q_holm_hit_minus_price=q_cal,
        f3_primary_q_holm_hit_minus_b1=q_gap_b1,
        f3_primary_bh_holm_pass=bool(f3_bh_holm_pass),
        f3_coverage_gate=bool(coverage_f3["full_f3_coverage_gate"]),
        deployable_fix=bool(hist_matched_both and f3_bh_holm_pass),
        edge=False,
    )
    verdict = "NO EDGE" if not gates["edge"] else "EDGE"
    gates["verdict"] = verdict
    gates["edge_reason"] = ("EDGE=False: no historical F1/F2 real alt-spread asks exist locally (historical F1/F2 use closing-line B1 calibration only), "
                            "historical B1 calibration gap in the 85-95c band is not consistently positive across folds (F1 +2.2pp vs F2 ~0pp), "
                            "and the F3 Dec-2026 real-ask positive gap is not replicated out-of-sample or across the full arm family; "
                            "maker fill-conditional sim shows adverse selection and wide CIs; no synthetic-ask ROI used.")
    gates["deployable_fix_reason"] = ("DEPLOYABLE_FIX=False: calibration fix requires hit-ask gap > 0 in F1 and F2 on real asks; "
                                      "no F1/F2 real alt-spread asks exist locally; F3-only nominal gap does not meet replication gates.")

    # primary F3 decomposition / robustness summary
    prim_df = df.loc[df["is_fav"] & (df["line"] < df["main_spread"]) & (df["ya"] >= PRICE_LO)
                     & (df["ya"] <= PRICE_HI) & df["has_close"]].copy()
    prim_df["excess"] = prim_df["team_margin"] - prim_df["line"]
    prim_summary = dict(
        n=int(len(prim_df)), n_games=int(prim_df["game_id"].nunique()), n_dates=int(prim_df["sd"].nunique()),
        avg_ask=float(prim_df["ya"].mean()), hit_rate=float(prim_df["won_yes"].mean()),
        hit_minus_ask=float((prim_df["won_yes"] - prim_df["ya"]).mean()),
        mean_b1_p=float(prim_df["p_b1_yes"].mean()),
        hit_minus_b1=float((prim_df["won_yes"] - prim_df["p_b1_yes"]).mean()),
        b1_minus_ask=float((prim_df["p_b1_yes"] - prim_df["ya"]).mean()),
        main_spread_min=float(prim_df["main_spread"].min()), main_spread_median=float(prim_df["main_spread"].median()),
        line_min=float(prim_df["line"].min()), line_median=float(prim_df["line"].median()),
        line_max=float(prim_df["line"].max()),
        ask_min=float(prim_df["ya"].min()), ask_max=float(prim_df["ya"].max()),
        line_below_main_mean=float((prim_df["line"] - prim_df["main_spread"]).mean()),
        misses=int((prim_df["won_yes"] == 0).sum()),
        bare_cover_share=float(((prim_df["excess"] > 0) & (prim_df["excess"] <= 1.5)).mean()),
        bare_miss_share=float(((prim_df["excess"] >= -1.5) & (prim_df["excess"] < 0)).mean()),
        exact_half_miss_share=float((prim_df["excess"] == -0.5).mean()),
        mean_excess_points=float(prim_df["excess"].mean()),
        by_ask_bucket=[
            dict(bucket=name, n=int(len(g)), games=int(g["game_id"].nunique()), hit=float(g["won_yes"].mean()),
                 ask=float(g["ya"].mean()), gap=float((g["won_yes"] - g["ya"]).mean()))
            for name, g in [
                ("85-88", prim_df[(prim_df["ya"] >= 0.85) & (prim_df["ya"] <= 0.88)]),
                ("88-90", prim_df[(prim_df["ya"] > 0.88) & (prim_df["ya"] <= 0.90)]),
                ("90-92", prim_df[(prim_df["ya"] > 0.90) & (prim_df["ya"] <= 0.92)]),
                ("92-95", prim_df[(prim_df["ya"] > 0.92) & (prim_df["ya"] <= 0.95)]),
            ] if len(g) > 0
        ],
        by_main_spread_bucket=[
            dict(bucket=name, n=int(len(g)), games=int(g["game_id"].nunique()), hit=float(g["won_yes"].mean()),
                 ask=float(g["ya"].mean()), gap=float((g["won_yes"] - g["ya"]).mean()))
            for name, g in [
                ("11.5-15.5", prim_df[prim_df["main_spread"] <= 15.5]),
                ("15.5-20.5", prim_df[(prim_df["main_spread"] > 15.5) & (prim_df["main_spread"] <= 20.5)]),
                ("20.5-25.5", prim_df[(prim_df["main_spread"] > 20.5) & (prim_df["main_spread"] <= 25.5)]),
                ("25.5-35.5", prim_df[(prim_df["main_spread"] > 25.5) & (prim_df["main_spread"] <= 35.5)]),
                ("35.5+", prim_df[prim_df["main_spread"] > 35.5]),
            ] if len(g) > 0
        ],
    )

    results = dict(
        study=STUDY, title="Large spread favorite alt-spread cushions (NCAAB) — 85-95c calibration gaps vs closing lines",
        limits="Research only; read-only derived parquet/results.jsonl; no SQLite/db opened; no bets/APIs/secrets; no live model edits; no git push; data <= 2026-12-26. All outputs in research/freebuff_runs/.",
        seed=SEED, b_bootstrap=B_BOOT, price_band=[PRICE_LO, PRICE_HI], spread_max=SPREAD_MAX,
        taker_fee_rate=TAKER, maker_fee_rate=MAKER,
        folds={f["name"]: {"train_seasons": f["train"], "test_season": f["test"],
                           "train_labels": f["train_labels"], "test_label": f["test_label"]} for f in FOLDS},
        coverage=coverage,
        coverage_f3=coverage_f3,
        consensus_main_by_season=cons_stats,
        b1_models={fold["name"]: fits[fold["name"]] for fold in FOLDS},
        b1_all=b1_all,
        historical_cells=hist_cells,
        historical_near_miss=hist_near_miss,
        f3_mapping=mapping,
        f3_arms=f3_results,
        f3_primary_summary=prim_summary,
        maker_check=maker_res,
        frozen_evaluator=frozen,
        blind_recompute=blind,
        multiplicity=dict(n_variants_tested=n_variants, n_formal_tests=len(TESTS), n_p_tests=n_p,
                          n_bh_0_05=n_bh, n_holm_0_05=n_holm, families=families,
                          method="BH and Holm across all formal calibration/ROI/Brier/maker tests; descriptive variant rows also counted in ledger"),
        gates=gates,
        verdict=verdict,
        leakage_checks=dict(
            max_date_used=HOLDOUT_MAX,
            f3_date_min=str(df["sd"].min()) if len(df) else None,
            f3_date_max=str(df["sd"].max()) if len(df) else None,
            historical_fit_seasons=[2024, 2025, 2026],
            oos_split="F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 Dec-2026 real Kalshi (2026-27 season) never used to fit B1",
            zero_gid_overlap_hist_asserted=True,
            f3_hist_gid_overlap=int(len(set(df["game_id"]) & set(h["game_id"].astype(str)))) if len(df) else 0,
            et_slate_date="game_start_utc -> America/New_York; no raw UTC [:10] slicing; Nov 28-29 excluded",
            quote_pregame_only="pregame=True, ask_valid=True, minutes_to_tip 5-240; results joined only for grading after quote selection",
            outcome_validation="team margin > line == Kalshi finished result (100% agree kept)" if mapping.get("outcome_agreement") == 1.0 else f"agree={mapping.get('outcome_agreement')}",
            no_sqlite_opened=True,
            no_translated_main_fair_used=True,
            fs_parlay_legs_status="fs_parlay_legs file absent in research/freebuff_runs (not present); no synthetic-ask data used",
            no_live_model_code_edited=True,
            no_bets_or_trading_api=True,
            no_git_commit_push=True,
        ),
        artifacts=dict(
            script="research/freebuff_runs/fbq_fs_20261228_0809_0003_large_spread_favorite_alt_spread_cushions_study.py",
            json="research/freebuff_runs/fbq_fs_20261228_0809_0003_work/results.json",
            ledger="research/freebuff_runs/fbq_fs_20261228_0809_0003_work/multiple_testing_ledger.csv",
            maker_check="research/freebuff_runs/fbq_fs_20261228_0809_0003_work/maker_check.json",
            eval_json="research/freebuff_runs/fbq_fs_20261228_0809_0003_work/evals/eval_F3_primary_fav_alt_85_95.json",
            blind_result="research/freebuff_runs/fbq_fs_20261228_0809_0003_work/evals/blind_result.json",
            report="research/freebuff_runs/FBQ-FS-20261228-0809-0003.md",
        ),
    )
    json.dump(sanitize(results), open(OUT_JSON, "w"), indent=1)
    json.dump(sanitize(maker_res), open(OUT_MAKER, "w"), indent=1)
    log(f"wrote {OUT_JSON}, {OUT_LEDGER}, {OUT_MAKER}, evals")

    # 9) report markdown
    write_report(results)
    log("wrote report MD")
    log(f"DONE verdict={verdict} elapsed={time.time() - T0:.1f}s")


def fmt(x, nd=4, pct=False):
    if x is None:
        return "n/a"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "n/a"
    if pct:
        return f"{100.0 * v:+.{nd}f}%"
    return f"{v:.{nd}f}"


def write_report(r):
    cov = r["coverage"]
    cov3 = r["coverage_f3"]
    g = r["gates"]
    prim = r["f3_primary_summary"]
    fp = r["frozen_evaluator"]
    blind = r["blind_recompute"]
    mc = r["maker_check"]
    L = []
    L.append("# FBQ-FS-20261228-0809-0003 — Large spread favorite alt-spread cushions (NCAAB), 85-95c calibration gaps vs closing lines\n")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE=False | DEPLOYABLE_FIX={g['deployable_fix']} | F3 coverage gate={g['f3_coverage_gate']}")
    L.append(f"- **Gates detail:** hist F1 gap={fmt(g['hist_f1_gap'],4)} CI={g['hist_f1_ci_gid']}; F2 gap={fmt(g['hist_f2_gap'],4)} CI={g['hist_f2_ci_gid']}; hist positive both={g['hist_gap_positive_both']}; F3 primary n={g['f3_primary_n']} hit={fmt(g['f3_primary_hit'],4)} ask={fmt(g['f3_primary_avg_ask'],4)} gap={fmt(g['f3_primary_gap'],4)} ROI={fmt(g['f3_primary_roi_taker'],4,pct=True)} ROI CI gid={g['f3_primary_roi_ci_gid']} date={g['f3_primary_roi_ci_date']}; F3 ROI both-cluster pass={g['f3_primary_roi_positive_both']}; F3 BH/Holm pass={g['f3_primary_bh_holm_pass']}")
    L.append(f"- **Multiplicity:** variants={r['multiplicity']['n_variants_tested']} formal_tests={r['multiplicity']['n_formal_tests']} p_tests={r['multiplicity']['n_p_tests']}; BH<=0.05={r['multiplicity']['n_bh_0_05']}; Holm<=0.05={r['multiplicity']['n_holm_0_05']}; families={json.dumps(r['multiplicity']['families'])}")
    L.append(f"- **F3 coverage:** quote_time_log unique legs={cov3['quote_time_log']['unique_legs']:,}, ET dates={cov3['quote_time_log']['et_dates']} ({cov3['quote_time_log']['date_min']}..{cov3['quote_time_log']['date_max']}); results rows={cov3['results_jsonl']['n_rows']:,}, settled dates={cov3['results_jsonl']['unique_settled_dates']}; mapped NCAAB spread legs kept={r['f3_mapping']['n_legs_kept']:,}, games={r['f3_mapping']['n_games']}, dates={r['f3_mapping']['n_dates']} ({r['f3_mapping']['date_min']}..{r['f3_mapping']['date_max']}); outcome agreement={fmt(r['f3_mapping']['outcome_agreement'],6)}; ET slate dates from game_start_utc; Nov 28-29 excluded; real Kalshi asks only; spread<=0.05; exact ceil taker fee.")
    L.append(f"- **Guardrails:** fs_parlay_legs synthetic-ask rows used=0 (file absent; no SQLite opened); translated_main_fair rows=0; real-vig closing/consensus_main used for historical calibration only; maker sim via maker_fill_simulator.py at `{mc.get('maker_sim_path')}` on fbq404_work/shadow_sim.parquet (KXNCAAMBSPREAD rows={mc['shadow_summary'].get('rows')}, mapped rows={mc['shadow_summary'].get('mapped_rows')}, dates={len(mc['shadow_summary'].get('shadow_dates') or [])}) plus full 17-ET-date real-Kalshi quote panel; read-only inputs only; no live wiring/API/secrets/bets/git push.\n")

    L.append("## 1. Data & Fixed Split\n")
    L.append(f"- Read-only inputs: `data/cbb/games.parquet`, `closing_lines.parquet`, `closing_all_books.parquet`, Dec-2026 `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py` (copy in fbq_ac1228_4_work/inputs). No SQLite database was opened.")
    L.append(f"- Historical NCAAB finals with real-vig closing spread: {json.dumps(cov['hist_ncaab']['n_games_by_season'])}; date range {cov['hist_ncaab']['date_min']}..{cov['hist_ncaab']['date_max']}. Fixed split F1/F2 with zero gid overlap asserted; F3 = Dec-2026 KXNCAAMBSPREAD settled ET slate dates (2026-12-03..2026-12-23), never used to fit B1.")
    L.append(f"- Real-vig consensus_main audit (closing_all_books explicit_close non-live, de-vig home spread odds): {json.dumps(r['consensus_main_by_season'])}")
    L.append(f"- F3 ticker->cbb mapping: {json.dumps({k: r['f3_mapping'][k] for k in ['n_gids','mapped_game_id_col','mapped_fuzzy','unmapped','outcome_validation_agree','outcome_validation_rows','outcome_agreement','n_legs_kept','n_games','n_dates','with_closing'] if k in r['f3_mapping']})}")
    L.append(f"- B1 closing-line model (constant Student-t on margin residuals y = home_margin + home_spread, mu=0): F1 {json.dumps(r['b1_models']['F1']['t_free'])}, F2 {json.dumps(r['b1_models']['F2']['t_free'])}, all-history {json.dumps(r['b1_all'])}; normal sensitivity sigma_all={fmt(r['coverage']['hist_ncaab']['b1_all_normal']['sigma'],3)}.\n")

    L.append("## 2. Historical OOS F1/F2 Calibration vs Closing Lines (B1)\n")
    L.append("No historical alt-spread real asks exist locally; historical cells measure realized hit minus closing-line B1 implied probability (calibration gap). F1 and F2 are out-of-sample closing-line calibration tests (not ROI claims).\n")
    L.append("| fold | arm | n | games | hit | B1 mean p | gap hit-B1 | CI gid | CI date |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---|")
    for c in r["historical_cells"]:
        if c["arm"] in ("fav_yes_85_95_B1t", "fav_yes_80_85_near", "fav_yes_95_975_near",
                        "fav_yes_85_95_B1normal", "fav_yes_85_95_B1tdf6", "near_main_fav_yes",
                        "inverse_no_fav_85_95", "fav_plus_cushion_no_dog_85_95", "fav_no_bigline_85_95"):
            L.append(f"| {c['fold']} | {c['arm']} | {c['n']} | {c['n_games']} | {fmt(c['hit'])} | {fmt(c['mean_model_p'])} | {fmt(c['gap'])} | {c['ci_gid']} | {c['ci_date']} |")
    L.append("\n**Interpretation:** in the 85-95c closing-line band, F1 shows a +2.2pp gap vs B1 (CI > 0) but F2 shows ~0.0pp (CI spans 0). The sign is not stable across folds, and under a normal B1 the gap flips (F1 +0.8pp, F2 -1.6pp). Near-miss bands are mixed (80-85c slightly negative, 95-97.5c positive). Historical calibration does not establish a persistent large-spread favorite cushion mispricing.")
    L.append(f"- Historical near-miss outcome dilations (85-95c band): {json.dumps(r['historical_near_miss'])}\n")

    L.append("## 3. F3 Dec-2026 Real Kalshi KXNCAAMBSPREAD — 85-95c Favorite Alt-Spread Cushions\n")
    L.append(f"Primary arm: favorite team (by closing spread sign), contract YES \"wins by over X.5\" with alt line below main spread and real YES ask in [0.85, 0.95], closest pregame snapshot to T-30, both-side spread<=0.05, settled and outcome-validated. n={prim['n']} legs, {prim['n_games']} games, {prim['n_dates']} ET dates; main spread range {fmt(prim['main_spread_min'],1)}..{fmt(prim['main_spread_median'],1)} (median), line range {fmt(prim['line_min'],1)}..{fmt(prim['line_max'],1)} (median {fmt(prim['line_median'],1)}), mean line-main={fmt(prim['line_below_main_mean'],2)}.\n")
    L.append(f"- Realized hit={fmt(prim['hit_rate'],4)} vs mean ask={fmt(prim['avg_ask'],4)}: **hit-ask gap={fmt(prim['hit_minus_ask'],4)} ({fmt(prim['hit_minus_ask'],2,pct=True)})**; closing-line B1 mean p={fmt(prim['mean_b1_p'],4)}, hit-B1={fmt(prim['hit_minus_b1'],4)}, B1-ask={fmt(prim['b1_minus_ask'],4)}.")
    L.append(f"- Misses={prim['misses']} of {prim['n']}; bare cover (0<excess<=1.5)={fmt(prim['bare_cover_share'],4)}; bare miss (-1.5<=excess<0)={fmt(prim['bare_miss_share'],4)}; exact 0.5 miss share={fmt(prim['exact_half_miss_share'],4)}; mean excess margin over line={fmt(prim['mean_excess_points'],2)} pts.")
    L.append("- Note: all primary rows have main spread >= 11.5, so the 85-95c favorite win-by-over band is intrinsically a large-spread favorite cushion (line ~10-20 points easier than the main spread).\n")
    L.append("### F3 Arm Table\n")
    L.append("| arm | side | family | n | games | dates | avg price | hit | hit-price | CI gid | CI date | B1 p | hit-B1 | ROI taker post-fee | ROI CI gid | ROI CI date |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|")
    for a in r["f3_arms"]:
        if a.get("status") != "ok":
            L.append(f"| {a['arm']} | {a.get('side')} | {a.get('family')} | {a.get('n')} | - | - | - | - | - | - | - | - | - | - | - | - |")
            continue
        L.append(f"| {a['arm']} | {a['side']} | {a['family']} | {a['n']} | {a['n_games']} | {a['n_dates']} | {fmt(a['avg_price'])} | {fmt(a['hit_rate'])} | {fmt(a['hit_minus_price'])} | {a['hit_minus_price_ci_gid']} | {a['hit_minus_price_ci_date']} | {fmt(a['mean_b1_p'])} | {fmt(a['hit_minus_b1'])} | {fmt(a['roi_taker_post_fee'],4,pct=True)} | {a['roi_taker_ci_gid']} | {a['roi_taker_ci_date']} |")
    L.append("\n**Key contrast:** the primary favorite cushion YES arm is the only large positive calibration/ROI arm: hit {hit} vs ask {ask}, taker ROI {roi}. Adjacent near-miss bands are negative (80-85c) or near zero (95-100c); the inverse side (NO at 5-15c on the same contracts) is strongly negative ({inv}); favorite +cushion via NO on the dog and fade-favorite big-line NO arms are negative. This concentration within one price band is a red flag for multiple testing / sample luck.\n".format(
        hit=fmt(prim["hit_rate"]), ask=fmt(prim["avg_ask"]), roi=fmt(g["f3_primary_roi_taker"],4,pct=True),
        inv=next((fmt(x["roi_taker_post_fee"],4,pct=True) for x in r["f3_arms"] if x.get("arm") == "inverse_primary_no_cheap" and x.get("status") == "ok"), "n/a")))
    L.append("### Primary Arm Robustness (ask buckets / main-spread buckets)\n")
    L.append("| bucket | n | games | hit | avg ask | hit-ask |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for b in prim["by_ask_bucket"] + prim["by_main_spread_bucket"]:
        L.append(f"| {b['bucket']} | {b['n']} | {b['games']} | {fmt(b['hit'])} | {fmt(b['ask'])} | {fmt(b['gap'])} |")
    L.append("\nThe positive F3 gap is concentrated in high main spreads (>=15.5, strongest 25.5-35.5) and higher lines (>=8.5); moderate spreads 11.5-15.5 and lines <=3.5 are negative. Historical F1/F2 did not show a consistent positive gap in the high-main-spread bins (M 25.5-35.5: F1 +2.6pp, F2 -1.1pp).\n")

    L.append("## 4. Near-Miss Lines and Inverse Side (Summary)\n")
    L.append("- Near-miss price bands (favorite alt YES): 80-85c and 95-100c are in the F3 arm table; 80-85c is negative, 95-100c near zero, so the 85-95c band is a local discontinuity rather than a smooth calibration slope.")
    L.append("- Near-main lines (|line-main|<=1.5): favorite YES hit ~0.495 at avg ask ~0.498 (ROI near -4.4%), favorite NO hit ~0.505 at avg ask ~0.513 (ROI near -5.3%); no edge, standard vig loss.")
    L.append("- Inverse side: NO on the primary 85-95c contracts (price 5-15c) has near-zero hit rate (~4%) and very negative taker ROI; NO-on-dog and NO-on-favorite-bigline 85-95c arms are also negative (-2% to -3% ROI).")
    L.append("- Outcome near-misses in primary: 12 misses / 233 legs; 33% of misses are exact 0.5-point misses; bare covers (0-1.5 pts) are 3.8%.\n")

    L.append("## 5. Mandatory Maker Adverse-Selection Sim (CoS-064 Guardrail 3)\n")
    L.append(f"`maker_fill_simulator.py` used at `{mc.get('maker_sim_path')}` (root copy absent; copy in fbq_ac1228_4_work/inputs). Strict fill rule: min ask <= passive limit at a strictly later pre-tip snapshot; exact ceil maker fee 0.0175. Full real-Kalshi quote panel (17 ET dates) and shadow_sim.parquet KXNCAAMBSPREAD subset (10 ET dates, rows={mc['shadow_summary'].get('rows')}, mapped={mc['shadow_summary'].get('mapped_rows')}); raw shadow_quotes.db not touched.\n")
    L.append("| source | horizon | policy | n | fills | fill rate | y all | y fill | adverse vs all (pp) | ROI fill | ROI CI gid | ROI CI date |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|")
    for row in mc["full"] + mc["shadow"]:
        if row.get("status") != "ok":
            continue
        L.append(f"| full/shadow | {row['horizon']} | {row['policy']} | {row['n']} | {row['n_fill']} | {fmt(row['fill_rate'],3)} | {fmt(row['y_all'])} | {fmt(row['y_fill'])} | {fmt((row['adverse_vs_all'] or 0)*100,2)} | {fmt(row['roi_fill'],4,pct=True)} | {row.get('ci_gid_roi')} | {row.get('ci_date_roi')} |")
    L.append("\nFill-conditional adverse selection is material: filled orders hit below posted base rates in most cells (e.g., bid fills lose ~4-7pp hit rate in full-panel horizons; shadow bid/1c lose ~2-4pp). Maker fill ROI CIs are wide and mostly span zero; no maker-priced EDGE claim. Taker ROI at ask is the cleaner positive F3 number but fails historical replication and multiplicity gates.\n")

    L.append("## 6. Frozen Evaluator / Blind Recompute & Multiplicity\n")
    if fp.get("metrics"):
        L.append(f"- Primary F3 diagnostic rows={fp.get('preds_rows')} (`{fp.get('variant')}`); compact frozen_evaluator metrics file `{fp.get('eval_file')}`: n={fp['metrics'].get('n')}, hit_rate={fmt(fp['metrics'].get('hit_rate'))}, brier_model={fmt(fp['metrics'].get('brier_model'))} vs brier_market={fmt(fp['metrics'].get('brier_market'))}, brier_skill_vs_market={fmt(fp['metrics'].get('brier_skill_vs_market'))}, roi_pre_fee={fmt(fp['metrics'].get('roi_pre_fee'))}, roi_post_fee={fmt(fp['metrics'].get('roi_post_fee'))}.")
    else:
        L.append(f"- Primary F3 diagnostic rows={fp.get('preds_rows')}; frozen_evaluator note: {fp.get('error')}")
    L.append(f"- blind_recompute result: {json.dumps(blind)}; temp prediction CSV deleted after run.")
    L.append(f"- Multiplicity ledger (`{r['artifacts']['ledger']}`): {r['multiplicity']['n_variants_tested']} variants logged; {r['multiplicity']['n_formal_tests']} formal tests with {r['multiplicity']['n_p_tests']} p-values; BH<=0.05={r['multiplicity']['n_bh_0_05']}, Holm<=0.05={r['multiplicity']['n_holm_0_05']}; families={json.dumps(r['multiplicity']['families'])}.\n")

    L.append("## 7. Verdict, Leakage Checks & Limitations\n")
    L.append(f"- **Verdict: {r['verdict']}** (EDGE=False, DEPLOYABLE_FIX={g['deployable_fix']}).")
    L.append(f"- **EDGE reason:** {g['edge_reason']}")
    L.append(f"- **DEPLOYABLE_FIX reason:** {g['deployable_fix_reason']}")
    L.append(f"- **Leakage checks:** {json.dumps(r['leakage_checks'])}")
    L.append("- **Limitations:** (1) no historical F1/F2 alt-spread real asks exist locally, so F1/F2 are closing-line B1 calibration only; (2) B1 Student-t MLE hits the heavy-tail df~2 boundary on spread residuals, so 85-95c B1 probabilities are sensitive to model choice (reported normal/df6 sensitivity); (3) F3 covers 17 settled ET dates and only 174 primary games/233 legs, so cluster CIs are wide and the primary result is sensitive to multiple testing; (4) the positive F3 gap is concentrated in extreme buy-game spreads (M>=25.5) and higher alt lines, not replicated in historical high-spread bins; (5) Kalshi ask is a quote, not realized fill size; maker fills show adverse selection.")
    L.append("- **Next branch:** pre-register the 85-95c favorite alt-spread cushion arm forward on new Dec-2026/Jan-2027 KXNCAAMBSPREAD ET dates with fixed T-30 snapshot, extend real-vig multi-book alt-spread consensus where available, and require F1/F2-like replication before any deployment claim.\n")

    L.append("## 8. Artifacts\n")
    for k, v in r["artifacts"].items():
        L.append(f"- {k}: `{v}`")
    open(OUT_MD, "w", encoding="utf-8").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
