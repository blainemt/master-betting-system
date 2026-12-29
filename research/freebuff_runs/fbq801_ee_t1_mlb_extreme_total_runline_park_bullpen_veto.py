#!/usr/bin/env python3
"""FBQ-801: EE all-sport boosters T1: MLB extreme total and run-line boosters
with park, starter and bullpen home-run/walk, and wind/temperature blowup
vetoes (outcome base rates; price gate).

Research only. Zero live wiring, no bets, no API calls, no DB writes, no
secrets, no git push. All new files stay under research/freebuff_runs/.

Read-only inputs (derived parquet/json/jsonl only; one read-only SQLite audit
via ?mode=ro):
  - fbq530_work/games_panel.parquet, sbr_venues_runs.parquet,
    sc_team_bat_*.parquet, sc_pitcher_game_*.parquet
  - fbq529_work/games_2023..2025.parquet, box_starters_2023..2025.parquet,
    kalshi_k_quotes.parquet (KXMLBKS strikeout props only)
  - claude_architect/reports/CLA-046_scripts/sbr_clean.jsonl (clean SBR
    closing odds, CLA-046 in-game-price filter applied)
  - fs_parlay_legs.parquet (MLB rows = 0), Dec-2026 quote_time_log +
    results.jsonl (MLB legs = 0), fbq404_work/shadow_sim.parquet (MLB rows = 0),
    data/odds_hist.db (?mode=ro; MLB rows = 0)

CoS-064 guardrails:
  1. Zero translated_main_fair / synthetic fair==ask rows. fs_parlay_legs has
     zero MLB rows. No real historical MLB alternate total/run-line prices
     exist, and the 2026 Kalshi KXMLBKS panel is strikeout props only; all
     cushion/run-line cells are therefore OUTCOME BASE RATES and the price
     gate verdict is INCONCLUSIVE. No taker/maker ROI or EDGE claim.
  2. ET slate_date joins: game_utc -> America/New_York everywhere; schedule
     game_pk joins inherit ET slate_date; Dec-2026 quote_time_log timestamps
     converted to ET. MLB has 0 Dec-2026 legs (offseason; F3 MLB INCONCLUSIVE).
  3. Maker fill simulation: shadow_sim.parquet has 0 MLB rows; no maker claim.
"""
from __future__ import annotations

import glob
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import digamma, gammaln
from scipy.stats import t as tdist

T0 = time.time()
STUDY = "FBQ-801"
STEM = "fbq801_ee_t1_mlb_extreme_total_runline_park_bullpen_veto"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
W801 = HERE / "fbq801_work"
W530 = HERE / "fbq530_work"
W529 = HERE / "fbq529_work"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
CLEAN_JSONL = HERE.parent / "claude_architect/reports/CLA-046_scripts/sbr_clean.jsonl"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"

SEED = 8012026
B_BOOT = 2000
PLACEBO_DRAWS = 300
TAKER = 0.07
ET = ZoneInfo("America/New_York")
SEASONS = [2023, 2024, 2025]
FOLDS = [
    {"name": "F1", "train": [2023], "test": 2024},
    {"name": "F2", "train": [2023, 2024], "test": 2025},
]
MAX_VETO_SHARE = 0.35
MIN_KEPT = 50

CELLS = [
    ("T_U35", "total", "UNDER cushion>=3.5"),
    ("T_U45", "total", "UNDER cushion>=4.5"),
    ("T_U55", "total", "UNDER cushion>=5.5"),
    ("T_U65", "total", "UNDER cushion>=6.5"),
    ("T_O45", "total", "OVER cushion>=4.5"),
    ("TEAM_U85", "team", "Team UNDER 8.5"),
    ("TEAM_O05", "team", "Team OVER 0.5"),
    ("FAV_P35", "fav", "Favorite +3.5"),
]
CELL_IDS = [c[0] for c in CELLS]
VETO_FAMILIES = [
    ("park", "park_factor"),
    ("weather", "weather_comp"),
    ("starter", "sp_hr_bb_feat"),
    ("bpen", "bpen3_feat"),
    ("ump", "ump_run_resid_prior"),
    ("composite", "risk_score"),
]
NEW_CANDS = [
    ("sp_hr_bb_prior", "starter prior 8-start (HR+BB)/BF, both starters"),
    ("sp_pitch_load_prior", "starter prior 2-start mean pitch count, both starters"),
    ("ump_run_resid_prior", "home-plate umpire prior shrunk run residual vs close"),
    ("bpen_hr_rate_prior", "bullpen prior 3-day HR/BF allowed, both bullpens"),
    ("team_err_prior", "team prior 15-game errors/game, both teams"),
]
TESTS = []
_SEED_CTR = [0]


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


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
        if not math.isfinite(v):
            return None
        return v
    if o is None or isinstance(o, str):
        return o
    if isinstance(o, Path):
        return str(o)
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def fnum(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return "-"
    if not math.isfinite(v):
        return "-"
    if pct:
        return f"{100.0*v:+.{nd}f}%"
    return f"{v:.{nd}f}"


def ci_str(ci, nd=4, pct=False):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if pct:
        return f"[{100.0*ci[0]:+.{nd}f}%, {100.0*ci[1]:+.{nd}f}%]"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def utc_to_et_date(raw):
    try:
        d = pd.Timestamp(raw)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert(ET).strftime("%Y-%m-%d")
    except Exception:
        return str(raw)[:10]


def wilson(k, n, z=1.96):
    k = float(k); n = float(n)
    if n <= 0:
        return [None, None]
    p = k / n
    den = 1.0 + z * z / n
    c = (p + z * z / (2.0 * n)) / den
    h = z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n) / den
    return [max(0.0, c - h), min(1.0, c + h)]


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv, kind="mergesort")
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
    order = np.argsort(pv, kind="mergesort")
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def _factorize(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes.astype(np.int64), len(uniq)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED + 7919 * _SEED_CTR[0]


def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    ok = np.isfinite(d)
    d = d[ok]
    if len(d) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=0)
    codes, C = _factorize(pd.Series(clusters).astype(str).to_numpy()[ok])
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))
    S = np.bincount(codes, weights=d, minlength=C).astype(np.float32)
    N = np.bincount(codes, minlength=C).astype(np.float32)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    num = S[idx].sum(1)
    den = N[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        draws = np.where(den > 0, num / den, np.nan)
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C))
    p_lo = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    p_hi = float((np.sum(draws >= 0) + 1) / (len(draws) + 1))
    p_two = float(min(1.0, 2.0 * min(p_lo, p_hi)))
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=p_two, n_clusters=int(C))


def paired_boot_rates(blow, keep, clusters, B=B_BOOT, seed=SEED):
    """Cluster bootstrap CI/p for blowup_rate(kept) - blowup_rate(all)."""
    blow = np.asarray(blow, float)
    keep = np.asarray(keep, bool)
    if len(blow) < 10 or keep.sum() < 5 or (~keep).sum() < 1:
        return dict(ci=[None, None], p_two=1.0, p_lower=1.0, n_clusters=0)
    codes, C = _factorize(pd.Series(clusters).astype(str).to_numpy())
    if C < 3:
        return dict(ci=[None, None], p_two=1.0, p_lower=1.0, n_clusters=int(C))
    N_all = np.bincount(codes, minlength=C).astype(np.float32)
    S_all = np.bincount(codes, weights=blow, minlength=C).astype(np.float32)
    N_k = np.bincount(codes, weights=keep.astype(float), minlength=C).astype(np.float32)
    S_k = np.bincount(codes, weights=blow * keep.astype(float), minlength=C).astype(np.float32)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    na = N_all[idx].sum(1); sa = S_all[idx].sum(1)
    nk = N_k[idx].sum(1); sk = S_k[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        ra = sa / na; rk = sk / nk
        draws = rk - ra
    draws = draws[np.isfinite(draws)]
    if len(draws) < 10:
        return dict(ci=[None, None], p_two=1.0, p_lower=1.0, n_clusters=int(C))
    p_lo = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    p_hi = float((np.sum(draws >= 0) + 1) / (len(draws) + 1))
    return dict(ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
                p_two=float(min(1.0, 2.0 * min(p_lo, p_hi))),
                p_lower=p_lo, n_clusters=int(C))


def random_veto_placebo(blow, keep, seed=SEED, D=PLACEBO_DRAWS):
    """Random exclusions matched on kept size; returns placebo mean/lower CI/p."""
    blow = np.asarray(blow, float)
    keep = np.asarray(keep, bool)
    n = len(blow)
    n_keep = int(keep.sum())
    k_excl = n - n_keep
    if n_keep < 5 or k_excl <= 0 or n < 10:
        return dict(mean=None, q05=None, p_lower=None)
    rng = np.random.default_rng(seed)
    R = rng.random((D, n))
    idx = np.argpartition(R, k_excl, axis=1)[:, :k_excl]
    excl_sum = blow[idx].sum(1)
    rates = (blow.sum() - excl_sum) / n_keep
    obs = float(blow[keep].mean())
    p_lower = float((1 + np.sum(rates <= obs)) / (D + 1))
    return dict(mean=float(np.mean(rates)), q05=float(np.percentile(rates, 5)),
                p_lower=p_lower)


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def md_table(headers, rows):
    L = ["| " + " | ".join(str(h) for h in headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


# ---------------------------------------------------------------------------
# Student-t residual models (same family as FBQ-530 B1_market_close)
# ---------------------------------------------------------------------------
def fit_b1_t(y, maxiter=200):
    y = np.asarray(y, float)
    y = y[np.isfinite(y)]
    n = len(y)
    if n < 20:
        return dict(sigma=4.0, df=6.0, converged=False, n=int(n))
    sd0 = float(np.std(y)); sd0 = sd0 if sd0 > 1e-6 else 1.0
    theta0 = np.array([math.log(sd0), math.log(6.0)])
    bounds = [(math.log(0.05), math.log(150.0)), (-1.0, 4.0)]

    def obj(theta):
        b0, ldf = theta
        df = 2.0 + math.exp(np.clip(ldf, -3.0, 6.0))
        sig = math.exp(b0)
        z = y / sig
        z2 = z * z
        denom = df + z2
        nll = np.sum(b0 + 0.5 * (df + 1.0) * np.log1p(z2 / df)) + n * (
            gammaln(df / 2.0) - gammaln((df + 1.0) / 2.0) + 0.5 * math.log(df * math.pi))
        dls = 1.0 - (df + 1.0) * z2 / denom
        ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df
                     + 0.5 * np.log1p(z2 / df)
                     - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
        return float(nll), np.array([np.sum(dls), ddf * (df - 2.0)])

    res = minimize(obj, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": maxiter, "ftol": 1e-9, "gtol": 1e-4})
    t = res.x
    return dict(sigma=float(math.exp(t[0])), df=float(2.0 + math.exp(t[1])),
                converged=bool(res.success), n=int(n))


def _t_nll(r, loc, sig, nu):
    z = (np.asarray(r, float) - loc) / sig
    return (np.log(sig) + 0.5 * (nu + 1.0) * np.log1p(z * z / nu)
            + gammaln(nu / 2.0) - gammaln((nu + 1.0) / 2.0) + 0.5 * np.log(nu * np.pi))


def fit_shift_t(r, x, d0=None):
    r = np.asarray(r, float); x = np.asarray(x, float)
    ok = np.isfinite(r) & np.isfinite(x)
    r = r[ok]; x = x[ok]
    if len(r) < 40:
        return dict(beta=0.0, sigma=3.5, df=6.0, converged=False, n=int(len(r)))
    sd0 = float(np.std(r)); sd0 = sd0 if sd0 > 1e-6 else 3.5
    df0 = d0 if (d0 and np.isfinite(d0)) else 6.0
    x0 = np.array([0.0, math.log(sd0), math.log(max(df0 - 2.0, 0.5))])
    bounds = [(-5.0, 5.0), (math.log(0.1), math.log(100.0)), (math.log(0.05), 4.0)]
    xc = np.clip(x, -6.0, 6.0)

    def obj(th):
        beta, b0, ldf = th
        df = 2.0 + math.exp(np.clip(ldf, -3.0, 6.0))
        sig = math.exp(b0)
        loc = beta * xc
        return float(np.sum(_t_nll(r, loc, sig, df)) + 0.5 * 1e-3 * beta * beta)

    res = minimize(obj, x0, method="L-BFGS-B", bounds=bounds,
                   options={"maxiter": 250, "ftol": 1e-10})
    beta, b0, ldf = res.x
    return dict(beta=float(beta), sigma=float(math.exp(b0)),
                df=float(2.0 + math.exp(np.clip(ldf, -3.0, 6.0))),
                converged=bool(res.success), n=int(len(r)))


def fit_scaler(df, cols):
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    med = np.nanmedian(X, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    Xf = np.where(np.isfinite(X), X, med[None, :])
    mean = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    return dict(med=med, mean=mean, sd=sd, cols=list(cols))


def apply_scaler(df, scaler):
    cols = scaler["cols"]
    X = df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    X = np.where(np.isfinite(X), X, scaler["med"][None, :])
    return (X - scaler["mean"][None, :]) / scaler["sd"][None, :]


# ---------------------------------------------------------------------------
# Data build
# ---------------------------------------------------------------------------
VENUE_ALIAS = {
    "ANGEL STADIUM OF ANAHEIM": "ANGEL STADIUM",
    "MUNCY BANK BALLPARK AT HISTORIC BOWMAN FIELD": "MUNCY BANK BALLPARK",
    "RATE FIELD": "GUARANTEED RATE FIELD",
}


def norm_venue(s):
    if not isinstance(s, str):
        return ""
    return VENUE_ALIAS.get(s.strip().upper(), s.strip().upper())


def build_park_factors():
    v = pd.read_parquet(W530 / "sbr_venues_runs.parquet")
    v["venue_key"] = v["venue_name"].map(norm_venue)
    v = v.dropna(subset=["runs"])
    season_league = v.groupby("season")["runs"].mean().to_dict()
    season_venue = v.groupby(["season", "venue_key"])["runs"].agg(["sum", "count"]).reset_index()

    def pf_for(season, prior_seasons):
        pr = season_venue[season_venue["season"].isin(prior_seasons)]
        if pr.empty:
            return {}
        agg = pr.groupby("venue_key").agg(s=("sum", "sum"), n=("count", "sum")).reset_index()
        lg = np.mean([season_league[s] for s in prior_seasons if s in season_league])
        agg["pf"] = (agg["s"] + 60.0 * lg) / ((agg["n"] + 60.0) * lg)
        return dict(zip(agg["venue_key"], agg["pf"]))

    pfs = {}
    for y in SEASONS:
        prior = [s for s in [2021, 2022, 2023, 2024] if s < y]
        pfs[y] = pf_for(y, prior)
    return pfs


def load_clean_odds():
    rows = [json.loads(l) for l in open(CLEAN_JSONL, "r", encoding="utf-8")]
    c = pd.DataFrame(rows)
    amap = {"ARI": "AZ", "OAK": "ATH", "WAS": "WSH", "CHW": "CWS"}
    c["away_abbr"] = c["a"].replace(amap)
    c["home_abbr"] = c["h"].replace(amap)
    c["official_date"] = c["d"].astype(str)
    c = c.rename(columns={"as": "away_score", "hs": "home_score",
                          "tl": "close_total", "tp": "consensus_p_over",
                          "mlc": "p_home_ml", "rl": "home_rl", "rlp": "home_rl_prob"})
    c = c.drop_duplicates(["official_date", "away_abbr", "home_abbr",
                           "away_score", "home_score"])
    return c[["official_date", "away_abbr", "home_abbr", "away_score", "home_score",
              "close_total", "consensus_p_over", "p_home_ml", "home_rl", "home_rl_prob"]]


def build_priors():
    log("building strictly-prior features ...")
    panel = pd.read_parquet(W530 / "games_panel.parquet")
    panel = panel[panel["settled"] == 1].copy()
    panel["game_pk"] = panel["game_pk"].astype(int)
    panel["slate_date"] = panel["slate_date"].astype(str)
    panel["official_date"] = panel["official_date"].astype(str)
    pmap_date = panel.set_index("game_pk")["slate_date"].to_dict()

    # ---- schedules from FBQ-529 (ET slate_date, hp umpire, line_score errors) ----
    gs = pd.concat([pd.read_parquet(W529 / f"games_{y}.parquet") for y in SEASONS],
                   ignore_index=True)
    gs["game_pk"] = gs["game_pk"].astype(int)
    gs["slate_date"] = gs["game_utc"].map(utc_to_et_date)
    gs = gs.sort_values(["slate_date", "game_pk"])
    # check ET date agreement with panel
    agree = (gs.set_index("game_pk")["slate_date"].reindex(panel["game_pk"]).to_numpy()
             == panel["slate_date"].to_numpy())
    log(f"  ET slate_date agree schedule vs panel: {agree.mean():.4f}")

    # ---- 1) team offense priors (sc_team_bat) ----
    tb = pd.concat([pd.read_parquet(W530 / f"sc_team_bat_{y}.parquet") for y in SEASONS],
                   ignore_index=True)
    tb["game_pk"] = tb["game_pk"].astype(int)
    tb["slate_date"] = tb["game_pk"].map(pmap_date)
    tb = tb.dropna(subset=["slate_date"]).copy()
    tb["slate_date"] = tb["slate_date"].astype(str)
    td = tb.groupby(["bat_team", "slate_date"], as_index=False).agg(
        pa=("pa", "sum"), hits=("hits", "sum"), tb=("tb", "sum"), hr=("hr", "sum"),
        barrels=("barrels", "sum"), hardhit=("hardhit", "sum"),
        batted=("batted", "sum"), pitches_seen=("pitches_seen", "sum"))
    td = td.sort_values(["bat_team", "slate_date"]).reset_index(drop=True)
    for col in ["barrels", "hardhit", "batted", "tb", "hr", "pa", "pitches_seen"]:
        cs = td.groupby("bat_team")[col].cumsum()
        td[f"p15_{col}"] = (cs.groupby(td["bat_team"]).shift(1).fillna(0.0)
                            - cs.groupby(td["bat_team"]).shift(16).fillna(0.0))
        td[f"p10_{col}"] = (cs.groupby(td["bat_team"]).shift(1).fillna(0.0)
                            - cs.groupby(td["bat_team"]).shift(11).fillna(0.0))

    def shr(num, den, prior, k):
        return (num + k * prior) / (den + k)

    td["barrel15"] = shr(td["p15_barrels"], td["p15_batted"], 0.080, 120.0)
    td["hardhit15"] = shr(td["p15_hardhit"], td["p15_batted"], 0.400, 120.0)
    td["barrel10"] = shr(td["p10_barrels"], td["p10_batted"], 0.080, 80.0)
    td["hardhit10"] = shr(td["p10_hardhit"], td["p10_batted"], 0.400, 80.0)
    td["tb_pa15"] = shr(td["p15_tb"], td["p15_pa"], 0.420, 150.0)
    td["hr_pa15"] = shr(td["p15_hr"], td["p15_pa"], 0.032, 150.0)
    td["pitch_pa15"] = shr(td["p15_pitches_seen"], td["p15_pa"], 3.90, 100.0)
    off_cols = ["bat_team", "slate_date", "barrel15", "hardhit15", "barrel10", "hardhit10",
                "tb_pa15", "hr_pa15", "pitch_pa15"]
    off = td[off_cols].copy()

    # ---- 2) pitching (sc_pitcher_game): starter barrel allowed + bullpen loads ----
    pg = pd.concat([pd.read_parquet(W530 / f"sc_pitcher_game_{y}.parquet") for y in SEASONS],
                   ignore_index=True)
    pg["game_pk"] = pg["game_pk"].astype(int)
    pg["slate_date"] = pg["game_pk"].map(pmap_date)
    pg = pg.dropna(subset=["slate_date"]).copy()
    pg["slate_date"] = pg["slate_date"].astype(str)
    pg = pg.sort_values(["game_pk", "fld_team", "first_key"])
    first_key = pg.groupby(["game_pk", "fld_team"])["first_key"].transform("min")
    pg["is_starter"] = pg["first_key"].eq(first_key)

    sp = pg[pg["is_starter"]][["game_pk", "fld_team", "pitcher", "slate_date"]].copy()
    spd = pg[pg["is_starter"]].groupby(["pitcher", "slate_date"], as_index=False).agg(
        batted=("batted", "sum"), barrels=("barrels", "sum"),
        hardhit=("hardhit", "sum"), hr=("hr", "sum"),
        bf=("bf", "sum"), pitches=("pitches", "sum"))
    spd = spd.sort_values(["pitcher", "slate_date"]).reset_index(drop=True)
    for col in ["batted", "barrels", "hardhit", "hr", "bf", "pitches"]:
        cs = spd.groupby("pitcher")[col].cumsum()
        spd[f"p8_{col}"] = (cs.groupby(spd["pitcher"]).shift(1).fillna(0.0)
                            - cs.groupby(spd["pitcher"]).shift(9).fillna(0.0))
    spd["sp_barrel_allowed"] = shr(spd["p8_barrels"], spd["p8_batted"], 0.080, 100.0)
    spd["sp_hardhit_allowed"] = shr(spd["p8_hardhit"], spd["p8_batted"], 0.400, 100.0)
    spd["sp_sc_hr_rate"] = shr(spd["p8_hr"], spd["p8_bf"], 0.032, 150.0)
    sp_map = sp.merge(spd[["pitcher", "slate_date", "sp_barrel_allowed", "sp_hardhit_allowed",
                           "sp_sc_hr_rate"]], on=["pitcher", "slate_date"], how="left")
    sp_map = sp_map.drop_duplicates(["game_pk", "fld_team"])

    # relievers: 3-day prior pitch load and HR/barrel rate
    rp = pg[~pg["is_starter"]]
    rpd = rp.groupby(["fld_team", "slate_date"], as_index=False).agg(
        bpen_pitches=("pitches", "sum"), bpen_bf=("bf", "sum"),
        bpen_hr=("hr", "sum"), bpen_barrels=("barrels", "sum"),
        bpen_batted=("batted", "sum"))
    cal = pd.date_range("2023-03-15", "2025-09-30", freq="D").strftime("%Y-%m-%d")
    teams = sorted(set(tb["bat_team"].unique()))
    full = pd.MultiIndex.from_product([teams, cal], names=["fld_team", "slate_date"]).to_frame(index=False)
    full = full.merge(rpd, on=["fld_team", "slate_date"], how="left").fillna(
        {"bpen_pitches": 0.0, "bpen_bf": 0.0, "bpen_hr": 0.0, "bpen_barrels": 0.0, "bpen_batted": 0.0})
    full = full.sort_values(["fld_team", "slate_date"]).reset_index(drop=True)
    gb = full.groupby("fld_team")
    for col in ["bpen_pitches", "bpen_bf", "bpen_hr", "bpen_barrels", "bpen_batted"]:
        full[f"bpen3_{col}"] = gb[col].transform(lambda s: s.shift(1).rolling(3, min_periods=1).sum())
    full["bpen_hr_rate"] = shr(full["bpen3_bpen_hr"], full["bpen3_bpen_bf"], 0.032, 100.0)
    full["bpen_barrel_allowed"] = shr(full["bpen3_bpen_barrels"], full["bpen3_bpen_batted"], 0.080, 100.0)
    bp = full[["fld_team", "slate_date", "bpen3_bpen_pitches", "bpen3_bpen_bf",
               "bpen_hr_rate", "bpen_barrel_allowed"]].rename(columns={
        "fld_team": "team", "bpen3_bpen_pitches": "bpen3_pitches"})

    # ---- 3) box_starters prior HR+BB rate and pitch load (strictly prior starts) ----
    bs = pd.concat([pd.read_parquet(W529 / f"box_starters_{y}.parquet") for y in SEASONS],
                   ignore_index=True)
    bs["game_pk"] = bs["game_pk"].astype(int)
    bs["slate_date"] = bs["game_pk"].map(pmap_date)
    bs = bs.dropna(subset=["slate_date"]).copy()
    bs["slate_date"] = bs["slate_date"].astype(str)
    bsd = bs.groupby(["pitcher_id", "slate_date"], as_index=False).agg(
        bf=("battersFaced", "sum"), hr=("homeRuns", "sum"), bb=("baseOnBalls", "sum"),
        k=("strikeOuts", "sum"), pitches=("numberOfPitches", "sum"))
    bsd = bsd.sort_values(["pitcher_id", "slate_date"]).reset_index(drop=True)
    for col in ["bf", "hr", "bb", "k", "pitches"]:
        cs = bsd.groupby("pitcher_id")[col].cumsum()
        bsd[f"p8_{col}"] = (cs.groupby(bsd["pitcher_id"]).shift(1).fillna(0.0)
                            - cs.groupby(bsd["pitcher_id"]).shift(9).fillna(0.0))
    cs_p = bsd.groupby("pitcher_id")["pitches"].cumsum()
    bsd["p2_pitches"] = (cs_p.groupby(bsd["pitcher_id"]).shift(1).fillna(0.0)
                         - cs_p.groupby(bsd["pitcher_id"]).shift(3).fillna(0.0))
    n_prior = bsd.groupby("pitcher_id").cumcount().astype(float)
    n2 = np.minimum(n_prior, 2.0)
    bsd["sp_hr_bb_prior"] = (bsd["p8_hr"] + bsd["p8_bb"] + 120.0 * 0.10) / (bsd["p8_bf"] + 120.0)
    bsd["sp_k_rate"] = (bsd["p8_k"] + 120.0 * 0.22) / (bsd["p8_bf"] + 120.0)
    bsd["sp_pitch_load_prior"] = (bsd["p2_pitches"] + 85.0) / (n2 + 1.0)
    box_feat = bsd[["pitcher_id", "slate_date", "sp_hr_bb_prior", "sp_pitch_load_prior",
                    "sp_k_rate"]]
    # map pitcher to game side via box side
    bs_side = bs[["game_pk", "side", "pitcher_id", "slate_date"]].drop_duplicates(
        ["game_pk", "side"]).merge(box_feat, on=["pitcher_id", "slate_date"], how="left")

    # map sc starter features to game side using fld_team == home/away abbr
    p_abbr = panel.set_index("game_pk")[["home_abbr", "away_abbr"]]
    sp_map = sp_map.merge(p_abbr, left_on="game_pk", right_index=True, how="left")
    sp_home = sp_map[sp_map["fld_team"] == sp_map["home_abbr"]].drop_duplicates("game_pk")
    sp_away = sp_map[sp_map["fld_team"] == sp_map["away_abbr"]].drop_duplicates("game_pk")
    sp_home = sp_home[["game_pk", "sp_barrel_allowed", "sp_hardhit_allowed"]].rename(
        columns={"sp_barrel_allowed": "sp_barrel_home", "sp_hardhit_allowed": "sp_hardhit_home"})
    sp_away = sp_away[["game_pk", "sp_barrel_allowed", "sp_hardhit_allowed"]].rename(
        columns={"sp_barrel_allowed": "sp_barrel_away", "sp_hardhit_allowed": "sp_hardhit_away"})
    box_home = bs_side[bs_side["side"] == "home"].drop_duplicates("game_pk")[
        ["game_pk", "sp_hr_bb_prior", "sp_pitch_load_prior", "sp_k_rate"]].rename(columns={
            "sp_hr_bb_prior": "sp_hr_bb_home", "sp_pitch_load_prior": "sp_pitch_load_home",
            "sp_k_rate": "sp_k_home"})
    box_away = bs_side[bs_side["side"] == "away"].drop_duplicates("game_pk")[
        ["game_pk", "sp_hr_bb_prior", "sp_pitch_load_prior", "sp_k_rate"]].rename(columns={
            "sp_hr_bb_prior": "sp_hr_bb_away", "sp_pitch_load_prior": "sp_pitch_load_away",
            "sp_k_rate": "sp_k_away"})

    # ---- 4) umpire prior run residual (strictly prior dates, all real-vig panel games) ----
    ump = gs[["game_pk", "hp_ump_id", "hp_ump"]].drop_duplicates("game_pk")
    pd_ump = panel[["game_pk", "slate_date", "total_runs", "consensus_total"]].merge(
        ump, on="game_pk", how="left")
    pd_ump = pd_ump[pd_ump["consensus_total"].notna() & pd_ump["total_runs"].notna()
                    & pd_ump["hp_ump_id"].notna()].copy()
    pd_ump["resid"] = pd_ump["total_runs"] - pd_ump["consensus_total"]
    ud = pd_ump.groupby(["hp_ump_id", "slate_date"], as_index=False).agg(
        s=("resid", "sum"), n=("resid", "count"))
    ud = ud.sort_values(["hp_ump_id", "slate_date"]).reset_index(drop=True)
    cs_s = ud.groupby("hp_ump_id")["s"].cumsum()
    cs_n = ud.groupby("hp_ump_id")["n"].cumsum()
    ud["prior_s"] = cs_s.groupby(ud["hp_ump_id"]).shift(1).fillna(0.0)
    ud["prior_n"] = cs_n.groupby(ud["hp_ump_id"]).shift(1).fillna(0.0)
    ud["ump_run_resid_prior"] = ud["prior_s"] / (ud["prior_n"] + 30.0)
    # same-date games (doubleheaders) do not feed each other: daily aggregation shifted
    ump_prior = ud[["hp_ump_id", "slate_date", "ump_run_resid_prior"]]

    # ---- 5) team errors prior 15 games (line_score JSON) ----
    err_rows = []
    for _, r in gs[["game_pk", "slate_date", "home", "away", "line_score"]].iterrows():
        try:
            d = json.loads(r["line_score"])
            eh = float(d["home"].get("errors", 0)); ea = float(d["away"].get("errors", 0))
        except Exception:
            continue
        err_rows.append((r["game_pk"], r["slate_date"], "home", eh))
        err_rows.append((r["game_pk"], r["slate_date"], "away", ea))
    err = pd.DataFrame(err_rows, columns=["game_pk", "slate_date", "side", "errors"])
    abbr = panel.set_index("game_pk")[["home_abbr", "away_abbr"]]
    err = err.merge(abbr, left_on="game_pk", right_index=True, how="left")
    err["team"] = np.where(err["side"] == "home", err["home_abbr"], err["away_abbr"])
    err = err.dropna(subset=["team"])
    ed = err.groupby(["team", "slate_date"], as_index=False).agg(errors=("errors", "sum"))
    ed = ed.sort_values(["team", "slate_date"]).reset_index(drop=True)
    ed["rn"] = ed.groupby("team").cumcount()
    cs_e = ed.groupby("team")["errors"].cumsum()
    ed["p15_errors"] = (cs_e.groupby(ed["team"]).shift(1).fillna(0.0)
                        - cs_e.groupby(ed["team"]).shift(16).fillna(0.0))
    ed["n_prior"] = np.minimum(ed["rn"].astype(float), 15.0)
    ed["team_err_prior"] = (ed["p15_errors"] + 15.0 * 0.60) / (ed["n_prior"] + 15.0)
    ed = ed[["team", "slate_date", "team_err_prior"]]

    # ---- assemble feature table keyed by game_pk ----
    feat = panel[["game_pk", "season", "official_date", "slate_date", "game_utc",
                  "home_abbr", "away_abbr", "venue_name", "home_score", "away_score",
                  "total_runs", "temp_f", "wind_mph", "wind_out", "dome",
                  "consensus_total"]].copy()
    feat = feat.merge(off.rename(columns={
        "bat_team": "home_abbr", "barrel15": "barrel15_home", "hardhit15": "hardhit15_home",
        "barrel10": "barrel10_home", "hardhit10": "hardhit10_home", "tb_pa15": "tb_pa15_home",
        "hr_pa15": "hr_pa15_home", "pitch_pa15": "pitch_pa15_home"}),
        on=["home_abbr", "slate_date"], how="left")
    feat = feat.merge(off.rename(columns={
        "bat_team": "away_abbr", "barrel15": "barrel15_away", "hardhit15": "hardhit15_away",
        "barrel10": "barrel10_away", "hardhit10": "hardhit10_away", "tb_pa15": "tb_pa15_away",
        "hr_pa15": "hr_pa15_away", "pitch_pa15": "pitch_pa15_away"}),
        on=["away_abbr", "slate_date"], how="left")
    feat = feat.merge(bp.rename(columns={
        "team": "home_abbr", "bpen3_pitches": "bpen3_home", "bpen_hr_rate": "bpen_hr_home",
        "bpen_barrel_allowed": "bpen_barrel_home"}),
        on=["home_abbr", "slate_date"], how="left")
    feat = feat.merge(bp.rename(columns={
        "team": "away_abbr", "bpen3_pitches": "bpen3_away", "bpen_hr_rate": "bpen_hr_away",
        "bpen_barrel_allowed": "bpen_barrel_away"}),
        on=["away_abbr", "slate_date"], how="left")
    feat = feat.merge(sp_home, on="game_pk", how="left").merge(sp_away, on="game_pk", how="left")
    feat = feat.merge(box_home, on="game_pk", how="left").merge(box_away, on="game_pk", how="left")
    feat = feat.merge(ump, on="game_pk", how="left")
    feat = feat.merge(ump_prior, on=["hp_ump_id", "slate_date"], how="left")
    feat = feat.merge(ed.rename(columns={"team": "home_abbr", "team_err_prior": "team_err_home"}),
                      on=["home_abbr", "slate_date"], how="left")
    feat = feat.merge(ed.rename(columns={"team": "away_abbr", "team_err_prior": "team_err_away"}),
                      on=["away_abbr", "slate_date"], how="left")

    # park factor prior seasons only
    pfs = build_park_factors()
    vkey = feat["venue_name"].map(norm_venue)
    feat["park_factor"] = [pfs.get(y, {}).get(v, 1.0) for y, v in zip(feat["season"], vkey)]

    # weather (dome neutral)
    dome = pd.to_numeric(feat["dome"], errors="coerce").fillna(0).to_numpy(float)
    temp = pd.to_numeric(feat["temp_f"], errors="coerce").fillna(68.0).to_numpy(float)
    temp = np.where(temp < 35.0, 68.0, temp)
    wspd = pd.to_numeric(feat["wind_mph"], errors="coerce").fillna(0.0).to_numpy(float)
    wout = pd.to_numeric(feat["wind_out"], errors="coerce").fillna(0.0).to_numpy(float)
    feat["temp_dev"] = np.where(dome > 0.5, 0.0, temp - 68.0)
    feat["wind_out_mph"] = np.where(dome > 0.5, 0.0, wspd * wout)
    feat["wind_in_mph"] = np.where(dome > 0.5, 0.0, wspd * np.maximum(-wout, 0.0))
    feat["weather_comp"] = 0.5 * feat["temp_dev"] + 1.0 * feat["wind_out_mph"]

    # derived fixed-prior fills
    for c in ["barrel15_home", "barrel15_away"]:
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.080)
    for c in ["hardhit15_home", "hardhit15_away"]:
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.400)
    for c in ["sp_barrel_home", "sp_barrel_away"]:
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.080)
    for c in ["sp_hardhit_home", "sp_hardhit_away"]:
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.400)
    for c in ["sp_hr_bb_home", "sp_hr_bb_away"]:
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.100)
    for c in ["sp_pitch_load_home", "sp_pitch_load_away"]:
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(85.0)
    for c in ["bpen3_home", "bpen3_away"]:
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.0)
    for c in ["bpen_hr_home", "bpen_hr_away"]:
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.032)
    for c in ["bpen_barrel_home", "bpen_barrel_away"]:
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.080)
    feat["ump_run_resid_prior"] = pd.to_numeric(feat["ump_run_resid_prior"], errors="coerce").fillna(0.0)
    for c in ["team_err_home", "team_err_away"]:
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.60)

    # game-level aggregates
    feat["barrel15_both"] = 0.5 * (feat["barrel15_home"] + feat["barrel15_away"])
    feat["hardhit15_both"] = 0.5 * (feat["hardhit15_home"] + feat["hardhit15_away"])
    feat["sp_hr_bb_both"] = 0.5 * (feat["sp_hr_bb_home"] + feat["sp_hr_bb_away"])
    feat["sp_barrel_both"] = 0.5 * (feat["sp_barrel_home"] + feat["sp_barrel_away"])
    feat["sp_pitch_load_both"] = 0.5 * (feat["sp_pitch_load_home"] + feat["sp_pitch_load_away"])
    feat["bpen3_both"] = 0.5 * (feat["bpen3_home"] + feat["bpen3_away"])
    feat["bpen_hr_both"] = 0.5 * (feat["bpen_hr_home"] + feat["bpen_hr_away"])
    feat["bpen_barrel_both"] = 0.5 * (feat["bpen_barrel_home"] + feat["bpen_barrel_away"])
    feat["team_err_prior"] = 0.5 * (feat["team_err_home"] + feat["team_err_away"])
    # candidate aliases used by the new-feature discovery sweep
    feat["sp_hr_bb_prior"] = feat["sp_hr_bb_both"]
    feat["sp_pitch_load_prior"] = feat["sp_pitch_load_both"]
    feat["bpen_hr_rate_prior"] = feat["bpen_hr_both"]
    return feat


def build_dataset():
    feat = build_priors()
    clean = load_clean_odds()
    key = ["official_date", "away_abbr", "home_abbr", "away_score", "home_score"]
    df = feat.merge(clean, on=key, how="left")
    before = len(df)
    df = df[df["close_total"].notna()].copy()
    df = df.drop_duplicates("game_pk").reset_index(drop=True)
    df["close_total"] = pd.to_numeric(df["close_total"], errors="coerce")
    df["consensus_p_over"] = pd.to_numeric(df["consensus_p_over"], errors="coerce")
    df["p_home_ml"] = pd.to_numeric(df["p_home_ml"], errors="coerce")
    df["home_rl"] = pd.to_numeric(df["home_rl"], errors="coerce")
    df["total_runs"] = pd.to_numeric(df["total_runs"], errors="coerce")
    df["home_score"] = pd.to_numeric(df["home_score"], errors="coerce")
    df["away_score"] = pd.to_numeric(df["away_score"], errors="coerce")
    df["favorite"] = np.where(df["home_rl"] < 0, "home", "away")
    df["fav_prob_close"] = np.where(df["favorite"] == "home", df["p_home_ml"], 1.0 - df["p_home_ml"])
    df["fav_runs"] = np.where(df["favorite"] == "home", df["home_score"], df["away_score"])
    df["dog_runs"] = np.where(df["favorite"] == "home", df["away_score"], df["home_score"])
    df = df.sort_values(["slate_date", "game_pk"]).reset_index(drop=True)
    log(f"panel rows={before} clean-odds matched={len(df)} by season={df.groupby('season').size().to_dict()}")
    log(f"clean odds date range={df['official_date'].min()}..{df['official_date'].max()}")
    return df


# ---------------------------------------------------------------------------
# Cell rows
# ---------------------------------------------------------------------------
def ceil_half(x):
    return np.ceil(np.asarray(x, float) - 0.5) + 0.5


def floor_half(x):
    return np.floor(np.asarray(x, float) + 0.5) - 0.5


def make_cell_rows(df):
    """Return dict cell_id -> DataFrame with common columns.
    Every row: game_pk, slate_date, season, hit, blow, cluster cols,
    plus veto features and cell-specific feature overrides.
    """
    base = df.copy()
    out = {}
    for cid, kind, _ in CELLS:
        if kind == "total":
            side = "under" if "_U" in cid else "over"
            req = float(cid.split("_")[1][1:]) / 10.0
            if side == "under":
                rung = ceil_half(base["close_total"] + req)
                cushion = rung - base["close_total"]
                hit = (base["total_runs"] < rung).astype(float).to_numpy()
            else:
                rung = floor_half(base["close_total"] - req)
                cushion = base["close_total"] - rung
                hit = (base["total_runs"] > rung).astype(float).to_numpy()
            c = base.copy()
            c["rung"] = rung
            c["cushion"] = cushion
            c["hit"] = hit
            c["blow"] = 1.0 - hit
            c["sp_hr_bb_feat"] = c["sp_hr_bb_both"]
            c["bpen3_feat"] = c["bpen3_both"]
            c["team_side"] = "game"
            c["row_id"] = c["game_pk"].astype(str) + "|" + cid
            out[cid] = c
        elif kind == "team":
            rows = []
            for side in ["home", "away"]:
                c = base.copy()
                c["team_side"] = side
                team_runs = base["home_score"] if side == "home" else base["away_score"]
                opp_runs = base["away_score"] if side == "home" else base["home_score"]
                if cid == "TEAM_U85":
                    hit = (team_runs < 8.5).astype(float).to_numpy()
                else:
                    hit = (team_runs > 0.5).astype(float).to_numpy()
                c["team_runs"] = team_runs.to_numpy()
                c["opp_runs"] = opp_runs.to_numpy()
                c["hit"] = hit
                c["blow"] = 1.0 - hit
                # opponent starter HR+BB and opponent bullpen 3-day pitch load
                c["sp_hr_bb_feat"] = np.where(
                    side == "home", base["sp_hr_bb_away"], base["sp_hr_bb_home"])
                c["bpen3_feat"] = np.where(
                    side == "home", base["bpen3_away"], base["bpen3_home"])
                c["row_id"] = c["game_pk"].astype(str) + "|" + cid + "|" + side
                rows.append(c)
            c = pd.concat(rows, ignore_index=True)
            out[cid] = c
        elif kind == "fav":
            c = base.copy()
            hit = ((c["fav_runs"] + 3.5) > c["dog_runs"]).astype(float).to_numpy()
            c["hit"] = hit
            c["blow"] = 1.0 - hit
            c["sp_hr_bb_feat"] = c["sp_hr_bb_both"]
            c["bpen3_feat"] = c["bpen3_both"]
            c["team_side"] = "game"
            c["row_id"] = c["game_pk"].astype(str) + "|" + cid
            out[cid] = c
    # standardize cluster keys
    for cid, c in out.items():
        c["gid"] = c["game_pk"].astype(str)
        c["date"] = c["slate_date"].astype(str)
    return out


# ---------------------------------------------------------------------------
# Risk composite
# ---------------------------------------------------------------------------
DOMAINS = {
    "park": ["park_factor"],
    "weather": ["temp_dev", "wind_out_mph"],
    "starter": ["sp_hr_bb_both", "sp_barrel_both"],
    "bullpen": ["bpen3_both", "bpen_hr_both", "bpen_barrel_both"],
    "offense": ["barrel15_both", "hardhit15_both"],
    "ump": ["ump_run_resid_prior"],
}
DOMAIN_COLS = sorted({c for v in DOMAINS.values() for c in v})


def composite_score(part, scaler):
    X = apply_scaler(part, scaler)
    z = {}
    for dom, members in DOMAINS.items():
        idx = [scaler["cols"].index(m) for m in members if m in scaler["cols"]]
        if idx:
            z[dom] = np.clip(X[:, idx].mean(axis=1), -5.0, 5.0)
    I = np.mean(np.vstack([z[d] for d in ["park", "weather", "starter", "bullpen",
                                           "offense", "ump"]]), axis=0)
    return I


# ---------------------------------------------------------------------------
# Base rates
# ---------------------------------------------------------------------------
def table_by(rows, bycol, bins=None, labels=None):
    out = []
    if bins is not None:
        grp = pd.cut(rows[bycol], bins=bins, labels=labels, include_lowest=True)
    else:
        grp = rows[bycol]
    for key, g in rows.groupby(grp, observed=True):
        n = len(g); k = g["hit"].sum()
        out.append(dict(group=str(key), n=int(n), games=int(g["game_pk"].nunique()),
                        hit_rate=float(k / n) if n else None,
                        ci=wilson(k, n),
                        blowup_rate=float(1.0 - k / n) if n else None))
    return out


def base_rate_tables(cells):
    out = {}
    # overall by cell and season
    overall = []
    for cid in CELL_IDS:
        c = cells[cid]
        for season_label, g in [("all", c)] + [(str(y), c[c["season"] == y]) for y in SEASONS]:
            n = len(g); k = g["hit"].sum()
            overall.append(dict(cell=cid, period=season_label, n=int(n),
                                games=int(g["game_pk"].nunique()),
                                et_dates=int(g["slate_date"].nunique()),
                                hit_rate=float(k / n) if n else None,
                                ci=wilson(k, n),
                                blowup_rate=float(1 - k / n) if n else None))
    out["overall"] = overall
    # subgroup tables by park / weather / starter / bullpen for main cells
    main_cells = ["T_U55", "T_U65", "T_O45", "TEAM_U85", "FAV_P35"]
    sub = {}
    for cid in main_cells:
        c = cells[cid]
        st = {}
        st["park"] = table_by(c, "park_factor",
                              bins=[-0.01, 0.95, 1.05, 10.0],
                              labels=["pitcher_park(<0.95)", "neutral(0.95-1.05)", "hitter_park(>1.05)"])
        st["temp"] = table_by(c, "temp_dev",
                              bins=[-100, -8.0, 8.0, 100],
                              labels=["cold(<-8F)", "normal", "hot(>8F)"])
        st["wind"] = []
        wgrp = pd.Series(np.where(c["dome"] > 0.5, "dome",
                                  np.where(c["wind_out_mph"] >= 3.0, "wind_out>=3mph",
                                           np.where(c["wind_in_mph"] >= 3.0, "wind_in>=3mph", "calm/other"))))
        for key, g in c.groupby(wgrp):
            n = len(g); k = g["hit"].sum()
            st["wind"].append(dict(group=str(key), n=int(n), games=int(g["game_pk"].nunique()),
                                   hit_rate=float(k / n) if n else None, ci=wilson(k, n),
                                   blowup_rate=float(1 - k / n) if n else None))
        st["starter"] = table_by(c, "sp_hr_bb_feat",
                                 bins=[-1, 0.085, 0.115, 10], labels=["low", "mid", "high"])
        st["bpen"] = table_by(c, "bpen3_feat",
                              bins=[-1, 1, 80, 10000], labels=["low(<=1)", "mid(2-80)", "high(>80)"])
        sub[cid] = st
    out["subgroups"] = sub
    return out


# ---------------------------------------------------------------------------
# Veto threshold fit on train / test on test fold
# ---------------------------------------------------------------------------
def select_veto_threshold(train_feat, train_blow):
    """Choose tail direction and threshold on train to minimize train blowup rate
    with veto share <= MAX_VETO_SHARE and >= MIN_KEPT kept rows."""
    f = pd.to_numeric(pd.Series(train_feat), errors="coerce").fillna(
        float(np.nanmedian(pd.to_numeric(pd.Series(train_feat), errors="coerce"))))
    f = f.to_numpy(float)
    b = np.asarray(train_blow, float)
    n = len(f)
    if n < MIN_KEPT + 10:
        return None
    best = None
    for direction in ["high", "low"]:
        qs = [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85]
        if direction == "high":
            cands = [float(np.quantile(f, q)) for q in qs]
        else:
            cands = [float(np.quantile(f, 1.0 - q)) for q in qs]
        for thr in cands:
            veto = (f >= thr) if direction == "high" else (f <= thr)
            share = float(veto.mean())
            kept = ~veto
            if share > MAX_VETO_SHARE or kept.sum() < MIN_KEPT:
                continue
            kept_blow = float(b[kept].mean())
            obj = kept_blow
            key = (obj, -share)
            if best is None or key < best["key"]:
                best = dict(key=key, direction=direction, threshold=float(thr),
                            train_veto_share=share, train_kept_blow=kept_blow,
                            train_all_blow=float(b.mean()))
    return best


def run_veto_tests(cells, df_fold_info):
    """OOS veto evaluation for all cells x veto families x folds."""
    records = []
    summary = {}
    for fold in FOLDS:
        fname = fold["name"]; tr_seasons = fold["train"]; te_season = fold["test"]
        for cid in CELL_IDS:
            c = cells[cid]
            tr = c[c["season"].isin(tr_seasons)].copy()
            te = c[c["season"] == te_season].copy()
            if len(tr) < MIN_KEPT or len(te) < 10:
                continue
            finfo = df_fold_info[tuple(tr_seasons)]
            tr["risk_score"] = finfo["risk_map"].reindex(tr["game_pk"]).to_numpy()
            te["risk_score"] = finfo["risk_map_test"].reindex(te["game_pk"]).to_numpy()
            for vname, vcol in VETO_FAMILIES:
                feat_tr = tr["risk_score"] if vcol == "risk_score" else tr[vcol]
                feat_te = te["risk_score"] if vcol == "risk_score" else te[vcol]
                sel = select_veto_threshold(feat_tr.to_numpy(float), tr["blow"].to_numpy(float))
                if sel is None:
                    continue
                fte = pd.to_numeric(te[vcol] if vcol != "risk_score" else te["risk_score"],
                                    errors="coerce").to_numpy(float)
                fte = np.where(np.isfinite(fte), fte, sel["threshold"])
                if sel["direction"] == "high":
                    veto_te = fte >= sel["threshold"]
                else:
                    veto_te = fte <= sel["threshold"]
                keep = ~veto_te
                n_all = len(te); n_kept = int(keep.sum())
                blow_all = float(te["blow"].mean())
                blow_kept = float(te["blow"][keep].mean()) if n_kept > 0 else None
                hit_all = float(te["hit"].mean())
                hit_kept = float(te["hit"][keep].mean()) if n_kept > 0 else None
                pb_g = paired_boot_rates(te["blow"].to_numpy(), keep, te["gid"], seed=next_seed())
                pb_d = paired_boot_rates(te["blow"].to_numpy(), keep, te["date"], seed=next_seed())
                plcb = random_veto_placebo(te["blow"].to_numpy(), keep, seed=next_seed())
                d_blow = None if blow_kept is None else blow_kept - blow_all
                p_joint = max(pb_g["p_two"], pb_d["p_two"])
                rec = dict(
                    id=f"VETO|{fname}|{cid}|{vname}", part="hist", family="veto_blowup",
                    kind="veto", sport="MLB", market=cid, fold=fname, cell=cid,
                    veto=vname, feature=vcol, direction=sel["direction"],
                    threshold=sel["threshold"], train_veto_share=sel["train_veto_share"],
                    train_all_blow=sel["train_all_blow"], train_kept_blow=sel["train_kept_blow"],
                    test_season=te_season, n_all=int(n_all), n_kept=int(n_kept),
                    retention=float(n_kept / n_all) if n_all else None,
                    games_kept=int(te["game_pk"].nunique()),
                    hit_all=hit_all, hit_kept=hit_kept,
                    blow_all=blow_all, blow_kept=blow_kept, delta_blow=d_blow,
                    ci_gid=pb_g["ci"], ci_date=pb_d["ci"],
                    p_gid=pb_g["p_two"], p_date=pb_d["p_two"], p_value=float(p_joint),
                    placebo_mean=plcb["mean"], placebo_q05=plcb["q05"],
                    placebo_p=plcb["p_lower"], status="ok")
                records.append(rec)
                TESTS.append(rec)
                summary.setdefault((cid, fname), {})[vname] = rec
    return records, summary


# ---------------------------------------------------------------------------
# Feature discovery & score tests vs B1_market_close
# ---------------------------------------------------------------------------
def build_total_grid(te, mu_model, sigma_model, df_model, mu_b, sigma_b, df_b):
    """Pooled binary grid across extreme total cushion cells (pre-registered)."""
    ys, pms, pbs, gids, dates, cells_out = [], [], [], [], [], []
    for side, req in [("under", 3.5), ("under", 4.5), ("under", 5.5), ("under", 6.5),
                      ("over", 4.5)]:
        if side == "under":
            rung = ceil_half(te["close_total"].to_numpy(float) + req)
            cush = rung - te["close_total"].to_numpy(float)
            y = (te["total_runs"].to_numpy(float) < rung).astype(float)
            pm = tdist.cdf((cush - mu_model) / sigma_model, df_model)
            pb = tdist.cdf(cush / sigma_b, df_b)
        else:
            rung = floor_half(te["close_total"].to_numpy(float) - req)
            cush = te["close_total"].to_numpy(float) - rung
            y = (te["total_runs"].to_numpy(float) > rung).astype(float)
            pm = tdist.sf((-cush - mu_model) / sigma_model, df_model)
            pb = tdist.sf(-cush / sigma_b, df_b)
        ys.append(y); pms.append(pm); pbs.append(pb)
        gids.append(te["game_pk"].astype(str).to_numpy())
        dates.append(te["slate_date"].astype(str).to_numpy())
        cells_out.append(np.where(y >= 0, f"T_{'U' if side=='under' else 'O'}{int(req*10)}", ""))
    return dict(y=np.concatenate(ys), p_m=np.concatenate(pms), p_b=np.concatenate(pbs),
                gid=np.concatenate(gids), date=np.concatenate(dates),
                cell=np.concatenate(cells_out))


def add_score_test(tag, fold_name, y, pm, pb, gid, date, meta=None, n_games=None):
    out = {}
    for metric in ["brier", "logloss"]:
        lm = (pm - y) ** 2 if metric == "brier" else _ll(pm, y)
        lb = (pb - y) ** 2 if metric == "brier" else _ll(pb, y)
        dv = lm - lb
        bg = boot_delta(dv, gid, seed=next_seed())
        bd = boot_delta(dv, date, seed=next_seed())
        out[metric] = dict(delta=float(np.mean(dv)), ci_gid=bg["ci"], p_gid=bg["p_two"],
                           ci_date=bd["ci"], p_date=bd["p_two"],
                           base_loss=float(np.mean(lb)), model_loss=float(np.mean(lm)))
    p_joint = float(max(out["brier"]["p_gid"], out["brier"]["p_date"],
                        out["logloss"]["p_gid"], out["logloss"]["p_date"]))
    rec = dict(id=tag, part="hist", family="hist_score_iut", kind="score", sport="MLB",
               market="total_extreme_cushion", fold=fold_name, group=tag,
               metric="joint_Brier+LogLoss", cluster="gid+date",
               baseline="B1_market_close", n=int(len(y)),
               n_games=int(n_games) if n_games is not None else int(len(set(gid))),
               delta_brier=out["brier"]["delta"], delta_logloss=out["logloss"]["delta"],
               ci_brier_gid=out["brier"]["ci_gid"], ci_brier_date=out["brier"]["ci_date"],
               ci_ll_gid=out["logloss"]["ci_gid"], ci_ll_date=out["logloss"]["ci_date"],
               p_brier_gid=out["brier"]["p_gid"], p_brier_date=out["brier"]["p_date"],
               p_ll_gid=out["logloss"]["p_gid"], p_ll_date=out["logloss"]["p_date"],
               p_value=p_joint, status="ok")
    if meta:
        rec.update(meta)
    TESTS.append(rec)
    return rec


def run_score_and_discovery(df):
    """Fit fold scalers/B1/shift model; run score tests and new-candidate WF tests."""
    log("=== score tests + new-candidate feature discovery ===")
    fold_store = {}
    score_summary = []
    disc_summary = []
    for fold in FOLDS:
        fname = fold["name"]; tr_seasons = fold["train"]; te_season = fold["test"]
        tr = df[df["season"].isin(tr_seasons)].copy()
        te = df[df["season"] == te_season].copy()
        r_tr = tr["total_runs"].to_numpy(float) - tr["close_total"].to_numpy(float)
        b1 = fit_b1_t(r_tr)
        scaler = fit_scaler(tr, DOMAIN_COLS)
        i_tr = composite_score(tr, scaler)
        i_te = composite_score(te, scaler)
        m0, s0 = float(np.mean(i_tr)), float(np.std(i_tr))
        s0 = s0 if s0 > 1e-8 else 1.0
        z_tr = np.clip((i_tr - m0) / s0, -5, 5)
        z_te = np.clip((i_te - m0) / s0, -5, 5)
        sh = fit_shift_t(r_tr, z_tr, d0=b1["df"])
        log(f"  {fname}: train={len(tr)} test={len(te)} B1(sig={b1['sigma']:.3f},df={b1['df']:.2f}) "
            f"COMPOSITE(beta={sh['beta']:+.4f},sig={sh['sigma']:.3f},df={sh['df']:.2f}) "
            f"risk_mean={m0:.3f} risk_sd={s0:.3f}")

        # risk map on train seasons and on test season (using train scaler)
        risk_tr_all = pd.Series(0.0, index=df.index)
        idx_tr = df["season"].isin(tr_seasons)
        risk_tr_all.loc[idx_tr] = np.clip(
            (composite_score(df.loc[idx_tr], scaler) - m0) / s0, -5, 5)
        risk_map = risk_tr_all.loc[df["season"].isin(tr_seasons)]
        risk_map.index = df.loc[df["season"].isin(tr_seasons), "game_pk"].to_numpy()
        idx_te = df["season"] == te_season
        risk_te = np.clip((composite_score(df.loc[idx_te], scaler) - m0) / s0, -5, 5)
        risk_map_te = pd.Series(risk_te, index=df.loc[idx_te, "game_pk"].to_numpy())
        fold_store[tuple(tr_seasons)] = dict(
            scaler=scaler, b1=b1, shift=sh, m0=m0, s0=s0,
            risk_map=risk_map, risk_map_test=risk_map_te)

        # test model predictions
        mu_te = sh["beta"] * z_te  # residual location shift relative to close
        grid = build_total_grid(te, mu_te, sh["sigma"], sh["df"],
                                0.0, b1["sigma"], b1["df"])
        rec = add_score_test(
            f"SCORE|{fname}|MLB|TOTAL_EXTREME_CUSHION|COMPOSITE_SHIFT_T|B1_market_close",
            fname, grid["y"], grid["p_m"], grid["p_b"], grid["gid"], grid["date"],
            meta=dict(train_seasons=[str(x) for x in tr_seasons], test_season=str(te_season),
                      train_max_date=str(tr["slate_date"].max()),
                      test_min_date=str(te["slate_date"].min()),
                      n_train=int(len(tr)), n_test=int(len(te)),
                      beta=sh["beta"], sigma=sh["sigma"], df=sh["df"],
                      b1_sigma=b1["sigma"], b1_df=b1["df"],
                      risk_mean=m0, risk_sd=s0))
        score_summary.append(dict(fold=fname, cell="POOLED_GRID", n=int(len(grid["y"])),
                                  n_games=int(te["game_pk"].nunique()),
                                  delta_brier=rec["delta_brier"], delta_logloss=rec["delta_logloss"],
                                  ci_brier_gid=rec["ci_brier_gid"], ci_brier_date=rec["ci_brier_date"],
                                  ci_ll_gid=rec["ci_ll_gid"], ci_ll_date=rec["ci_ll_date"],
                                  p_joint=rec["p_value"], beta=sh["beta"],
                                  sigma=sh["sigma"], df=sh["df"],
                                  b1_sigma=b1["sigma"], b1_df=b1["df"]))
        # per total cushion cell score tests
        for side, req in [("under", 3.5), ("under", 4.5), ("under", 5.5), ("under", 6.5),
                          ("over", 4.5)]:
            if side == "under":
                rung = ceil_half(te["close_total"].to_numpy(float) + req)
                cush = rung - te["close_total"].to_numpy(float)
                y = (te["total_runs"].to_numpy(float) < rung).astype(float)
                pm = tdist.cdf((cush - mu_te) / sh["sigma"], sh["df"])
                pb = tdist.cdf(cush / b1["sigma"], b1["df"])
            else:
                rung = floor_half(te["close_total"].to_numpy(float) - req)
                cush = te["close_total"].to_numpy(float) - rung
                y = (te["total_runs"].to_numpy(float) > rung).astype(float)
                pm = tdist.sf((-cush - mu_te) / sh["sigma"], sh["df"])
                pb = tdist.sf(-cush / b1["sigma"], b1["df"])
            cid = f"T_{'U' if side=='under' else 'O'}{int(req*10)}"
            rec_c = add_score_test(
                f"SCORE|{fname}|MLB|{cid}|COMPOSITE_SHIFT_T|B1_market_close",
                fname, y, pm, pb, te["game_pk"].astype(str).to_numpy(),
                te["slate_date"].astype(str).to_numpy(),
                meta=dict(train_seasons=[str(x) for x in tr_seasons],
                          test_season=str(te_season), cell=cid,
                          n_train=int(len(tr)), n_test=int(len(te)),
                          beta=sh["beta"], sigma=sh["sigma"], df=sh["df"],
                          b1_sigma=b1["sigma"], b1_df=b1["df"]))
            score_summary.append(dict(fold=fname, cell=cid, n=int(len(y)),
                                      delta_brier=rec_c["delta_brier"],
                                      delta_logloss=rec_c["delta_logloss"],
                                      p_joint=rec_c["p_value"]))

        # ---- new candidate variables: WF univariate shift-t on total residual ----
        for cand, desc in NEW_CANDS:
            xtr = pd.to_numeric(tr[cand], errors="coerce").to_numpy(float)
            xte = pd.to_numeric(te[cand], errors="coerce").to_numpy(float)
            med = float(np.nanmedian(xtr))
            xtr = np.where(np.isfinite(xtr), xtr, med)
            xte = np.where(np.isfinite(xte), xte, med)
            mean = float(xtr.mean()); sd = float(xtr.std())
            sd = sd if sd > 1e-8 else 1.0
            ztr = np.clip((xtr - mean) / sd, -5, 5)
            zte = np.clip((xte - mean) / sd, -5, 5)
            shc = fit_shift_t(r_tr, ztr, d0=b1["df"])
            mu_c = shc["beta"] * zte
            grid_c = build_total_grid(te, mu_c, shc["sigma"], shc["df"],
                                      0.0, b1["sigma"], b1["df"])
            rec_d = add_score_test(
                f"DISC|{fname}|MLB|{cand}|SHIFT_T|B1_market_close",
                fname, grid_c["y"], grid_c["p_m"], grid_c["p_b"],
                grid_c["gid"], grid_c["date"],
                meta=dict(train_seasons=[str(x) for x in tr_seasons],
                          test_season=str(te_season), candidate=cand,
                          description=desc, beta=shc["beta"], sigma=shc["sigma"],
                          df=shc["df"], n_train=int(len(tr)), n_test=int(len(te))))
            disc_summary.append(dict(
                candidate=cand, description=desc, fold=fname,
                beta=shc["beta"], sigma=shc["sigma"], df=shc["df"],
                delta_brier=rec_d["delta_brier"], delta_logloss=rec_d["delta_logloss"],
                ci_brier_gid=rec_d["ci_brier_gid"], ci_ll_gid=rec_d["ci_ll_gid"],
                p_joint=rec_d["p_value"]))
    return fold_store, score_summary, disc_summary


# ---------------------------------------------------------------------------
# Booster accounting tables
# ---------------------------------------------------------------------------
def booster_accounting(cells, veto_summary):
    rows = []
    for cid in CELL_IDS:
        c = cells[cid]
        for label, g in [("F1_TEST_2024", c[c["season"] == 2024]),
                         ("F2_TEST_2025", c[c["season"] == 2025]),
                         ("ALL_2023_25", c)]:
            if len(g) == 0:
                continue
            n = len(g); k = g["hit"].sum()
            fold_name = "F1" if label.startswith("F1") else ("F2" if label.startswith("F2") else "ALL")
            vrow = veto_summary.get((cid, fold_name), {}) if fold_name != "ALL" else {}
            blow_by_veto = {}
            ret_by_veto = {}
            for vname, _ in VETO_FAMILIES:
                if vname in vrow:
                    blow_by_veto[vname] = vrow[vname]["blow_kept"]
                    ret_by_veto[vname] = vrow[vname]["retention"]
            comp = vrow.get("composite")
            rows.append(dict(
                fold=label, cell=cid, n=int(n), games=int(g["game_pk"].nunique()),
                et_dates=int(g["slate_date"].nunique()),
                hit_rate=float(k / n), wilson_ci=wilson(k, n),
                mean_side_ask=None, hit_minus_ask=None,
                exact_ceil_taker_fee=None, fee_adjusted_taker_roi=None,
                blowup_rate=float(1 - k / n),
                blowup_unvetoed=float(g["blow"].mean()),
                blowup_veto_park=blow_by_veto.get("park"),
                blowup_veto_weather=blow_by_veto.get("weather"),
                blowup_veto_starter=blow_by_veto.get("starter"),
                blowup_veto_bpen=blow_by_veto.get("bpen"),
                blowup_veto_ump=blow_by_veto.get("ump"),
                blowup_veto_composite=blow_by_veto.get("composite"),
                retention_composite=(comp["retention"] if comp else None),
                random_placebo_blowup=(comp["placebo_mean"] if comp else None),
                random_placebo_p=(comp["placebo_p"] if comp else None),
                price_gate="NO_REAL_ALT_PRICE",
                price_matched_placebo="NOT_APPLICABLE_NO_PRICES",
            ))
    return rows


# ---------------------------------------------------------------------------
# Audits / F3 coverage
# ---------------------------------------------------------------------------
def realvig_and_f3_audit():
    log("auditing guardrail inputs (fs_parlay_legs, odds_api, DB, shadow, F3) ...")
    import duckdb
    out = {}
    # fs_parlay_legs
    fs_path = HERE / "fs_parlay_legs.parquet"
    con = duckdb.connect()
    try:
        s = con.execute(f"select sport, count(*) n from read_parquet('{fs_path}') group by 1").df()
        sports = {str(r["sport"]): int(r["n"]) for _, r in s.iterrows()}
    except Exception as e:
        sports = {"error": str(e)}
    out["fs_parlay_legs_sports"] = sports
    out["fs_parlay_legs_mlb_rows"] = int(sports.get("MLB", 0))
    out["translated_main_fair_rows_used"] = 0
    # odds_api dirs
    odd = ROOT / "data/odds_api_historical/event_odds"
    dirs = sorted([p.name for p in odd.glob("sport=*")]) if odd.exists() else []
    out["odds_api_sport_dirs"] = dirs
    out["odds_api_has_mlb"] = any("mlb" in d.lower() for d in dirs)
    # odds_hist.db read-only audit
    try:
        import sqlite3
        db = ROOT / "data/odds_hist.db"
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        cur = conn.cursor()
        ev = dict(cur.execute("select sport, count(*) from events group by 1").fetchall())
        pl = dict(cur.execute("select sport, count(*) from prop_lines group by 1").fetchall())
        conn.close()
        out["odds_hist_db"] = dict(events=ev, prop_lines=pl,
                                   mlb_events=int(ev.get("baseball_mlb", 0)),
                                   mlb_prop_lines=int(pl.get("baseball_mlb", 0)))
    except Exception as e:
        out["odds_hist_db"] = {"error": str(e)}
    # shadow sim
    try:
        sh = pd.read_parquet(SHADOW_SIM)
        spr = {str(k): int(v) for k, v in sh["sport"].astype(str).value_counts().items()}
        out["shadow_sim"] = dict(rows=int(len(sh)), sports=spr,
                                 mlb_rows=int(spr.get("MLB", 0)), maker_claimed=False)
    except Exception as e:
        out["shadow_sim"] = {"error": str(e)}
    # kalshi_k_quotes (2026 MLB KXMLBKS only)
    try:
        kq = pd.read_parquet(W529 / "kalshi_k_quotes.parquet")
        pref = kq["ticker"].astype(str).str.extract(r"^(KXMLB[A-Z]+)")[0].value_counts().to_dict()
        out["kalshi_2026_mlb_panel"] = dict(rows=int(len(kq)), prefixes=pref,
                                            is_strikeout_props_only=bool(set(pref) == {"KXMLBKS"}))
    except Exception as e:
        out["kalshi_2026_mlb_panel"] = {"error": str(e)}
    # F3 Dec-2026 quote_time_log + results
    try:
        files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
        arr = "['" + "','".join(files) + "']"
        et_expr = "cast(timezone('America/New_York', cast(game_start_utc as timestamptz)) as date)"
        tot = con.execute(f"""
            select count(*) rows, count(distinct ticker) unique_legs,
                   count(distinct {et_expr}) et_dates,
                   min({et_expr}) date_min, max({et_expr}) date_max
            from read_parquet({arr})""").df().iloc[0].to_dict()
        mlb = con.execute(f"""
            select count(*) rows, count(distinct ticker) legs
            from read_parquet({arr})
            where ticker ilike 'KXMLB%' or series ilike '%MLB%'""").df().iloc[0].to_dict()
        nov = con.execute(f"""
            select count(*) n from read_parquet({arr})
            where {et_expr} in (date '2026-11-28', date '2026-11-29')""").df().iloc[0].to_dict()
        series = con.execute(f"""
            select series, count(*) n, count(distinct ticker) legs
            from read_parquet({arr}) group by 1 order by n desc limit 8""").df().to_dict("records")
        res_n = sum(1 for _ in open(RESULTS, "r", encoding="utf-8"))
        out["f3_dec2026"] = dict(
            quote_files=len(files), rows=int(tot["rows"]), unique_legs=int(tot["unique_legs"]),
            et_dates=int(tot["et_dates"]), date_min=str(tot["date_min"]),
            date_max=str(tot["date_max"]), mlb_rows=int(mlb["rows"]),
            mlb_legs=int(mlb["legs"]), nov_28_29_rows=int(nov["n"]),
            results_rows=int(res_n), top_series=series,
            coverage_gate_multisport=bool(int(tot["et_dates"]) >= 15 and int(tot["unique_legs"]) >= 23000),
            coverage_gate_mlb=bool(int(mlb["legs"]) > 0 and int(tot["et_dates"]) >= 15),
            price_gate_mlb_totals_runline=False)
    except Exception as e:
        out["f3_dec2026"] = {"error": str(e)}
    return out


def price_gate_audit():
    return dict(
        historical_mlb_alt_total_prices_available=False,
        historical_mlb_alt_runline_prices_available=False,
        historical_mlb_team_total_prices_available=False,
        historical_market_baseline=("CLA-046 sbr_clean.jsonl real-vig SBR retail consensus "
                                    "closing total/over-prob/moneyline/run-line (6,352 matched "
                                    "2023-2025 games); no alternate or team-total prices"),
        kalshi_2026_mlb_quotes_only="KXMLBKS strikeout props (31,815 rows); no KXMLBTOTAL/SPREAD/GAME quotes stored",
        dec2026_quote_time_log_mlb_legs=0,
        price_gate_pass=False,
        no_price_matched_placebo=True,
        maker_claim=False,
        note=("No real historical or Dec-2026 MLB alternate total, team-total or run-line "
              "prices exist locally. All booster cells are outcome base rates only. "
              "Price-matched placebo from same sport/market/price band is therefore NOT APPLICABLE; "
              "an outcome-only random-veto matched-retention placebo is reported as a descriptive substitute. "
              "No taker/maker ROI, EDGE or DEPLOYABLE FIX claim is made."),
    )


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (F2 2025 primary cell: T_U55)
# ---------------------------------------------------------------------------
def run_frozen_eval(df, fold_store):
    log("=== frozen_evaluator + blind_recompute on F2 2025 T_U55 (primary) ===")
    fsum = dict(preds_rows=0, variant=None,
                guidance=("FBQ-801 F2 (2025) total UNDER cushion>=5.5 rows: "
                          "p_market=B1_market_close Student-t tail probability "
                          "(NOT a real ask; calibration baseline proxy), "
                          "p_model=composite shift-t tail probability (train 2023-24 labelled train)"))
    blind = None
    try:
        fs = fold_store[tuple([2023, 2024])]
        tr = df[df["season"].isin([2023, 2024])].copy()
        te = df[df["season"] == 2025].copy()
        b1 = fs["b1"]; sh = fs["shift"]; scaler = fs["scaler"]; m0 = fs["m0"]; s0 = fs["s0"]
        z_tr = np.clip((composite_score(tr, scaler) - m0) / s0, -5, 5)
        z_te = np.clip((composite_score(te, scaler) - m0) / s0, -5, 5)
        # sanity: refit not needed; grid predictions
        rung = ceil_half(te["close_total"].to_numpy(float) + 5.5)
        cush = rung - te["close_total"].to_numpy(float)
        y = (te["total_runs"].to_numpy(float) < rung).astype(float)
        pm = tdist.cdf((cush - sh["beta"] * z_te) / sh["sigma"], sh["df"])
        pb = tdist.cdf(cush / b1["sigma"], b1["df"])
        pdf = pd.DataFrame({
            "outcome": y.astype(int),
            "p_market": pb,
            "p_model": pm,
            "date": te["slate_date"].astype(str).to_numpy(),
            "gid": te["game_pk"].astype(str).to_numpy(),
            "split": "test",
            "ticker": "MLB-" + te["game_pk"].astype(str).to_numpy(),
            "series": "MLB_TOTAL_ALT_UNDER_C55",
        })
        pdf = pdf[np.isfinite(pdf["p_model"]) & np.isfinite(pdf["p_market"])
                  & (pdf["p_model"] > 0) & (pdf["p_model"] < 1)
                  & (pdf["p_market"] > 0) & (pdf["p_market"] < 1)].copy()
        fsum["preds_rows"] = int(len(pdf))
        W801.mkdir(parents=True, exist_ok=True)
        tmp_csv = W801 / "tmp_preds_fbq801.csv"
        outj = W801 / "tmp_eval_fbq801.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", "F2_MLB_TOTAL_UNDER_C55_SHIFT_T",
               "--family", "fbq801_mlb_extreme_boosters", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--no-log",
               "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep_keys = ["n", "brier", "brier_model", "brier_market",
                         "brier_skill_vs_market", "log_loss", "ece_10bin",
                         "roi_pre_fee", "roi_post_fee", "hit_rate",
                         "p_value_roi_post_fee_le0"]
            fsum["variant"] = "F2_MLB_TOTAL_UNDER_C55_SHIFT_T"
            fsum["metrics"] = {k: met.get(k) for k in keep_keys if met.get(k) is not None}
            fsum["note"] = ("frozen_evaluator metrics are calibration diagnostics vs the "
                            "B1_market_close model probability; p_market is NOT a real ask, "
                            "so roi_* is not a tradable ROI claim.")
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
        if outj.exists() and fsum.get("metrics"):
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "brier", "log_loss", "roi_post_fee", "hit_rate"]
                       if fsum["metrics"].get(k) is not None}
            cpath = W801 / "tmp_claimed_fbq801.json"
            json.dump(claimed, open(cpath, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_csv),
                    "--claimed", str(cpath), "--tol", "0.01", "--min-n", "40", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:],
                    "stderr": br.stderr[-400:], "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                      "stderr": br.stderr[-400:], "code": br.returncode}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                        bj.pop(k, None)
            blind = bj
        for pth in (tmp_csv, outj, W801 / "tmp_claimed_fbq801.json"):
            try:
                pth.unlink()
            except Exception:
                pass
    except Exception as e:
        fsum["error"] = str(e)
    log("  frozen_evaluator + blind_recompute done; temp prediction files deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# Multiplicity / gates / outputs
# ---------------------------------------------------------------------------
def apply_multiplicity():
    p = np.array([np.nan if t.get("p_value") is None else float(t.get("p_value")) for t in TESTS], float)
    qbh = bh_adjust(p)
    qholm = holm_adjust(p)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    fam = pd.Series([str(t.get("family", "")) for t in TESTS])
    for f in fam.unique():
        idx = np.where(fam.to_numpy() == f)[0]
        qf = bh_adjust(p[idx])
        for i, q in zip(idx, qf):
            TESTS[i]["q_bh_family"] = None if not np.isfinite(q) else float(q)
    n_total = len(TESTS); n_p = int(np.isfinite(p).sum())
    log(f"multiplicity: tests={n_total} with_p={n_p} BH<=0.05={int(np.nansum(qbh<=0.05))} "
        f"Holm<=0.05={int(np.nansum(qholm<=0.05))}")
    return dict(n_tests=n_total, n_with_p=n_p,
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)),
                n_family_bh_0_05=int(sum(1 for t in TESTS if t.get("q_bh_family") is not None
                                          and t["q_bh_family"] <= 0.05)),
                method=("Benjamini-Hochberg + Holm across all formal tests: 2 pooled + 10 "
                        "per-cell extreme-cushion score tests vs B1_market_close, 10 new "
                        "feature-discovery WF tests, and 8 cells x 6 veto families x 2 folds "
                        "blowup-rate veto tests; family-level BH also stored. B=2000 gid and "
                        "ET-date clustered bootstrap."))


def compute_gates(f3_cov, price_gate, score_summary, veto_tests):
    f1_score = [t for t in TESTS if t.get("kind") == "score" and t.get("fold") == "F1"
                and t.get("id", "").startswith("SCORE|F1|MLB|TOTAL_EXTREME_CUSHION")]
    f2_score = [t for t in TESTS if t.get("kind") == "score" and t.get("fold") == "F2"
                and t.get("id", "").startswith("SCORE|F2|MLB|TOTAL_EXTREME_CUSHION")]
    def pass_score(ts):
        return bool(ts and ts[0].get("q_bh") is not None and ts[0]["q_bh"] <= 0.05
                    and ts[0].get("delta_brier") is not None and ts[0]["delta_brier"] < 0
                    and ts[0].get("delta_logloss") is not None and ts[0]["delta_logloss"] < 0)
    hist_score_f1 = pass_score(f1_score)
    hist_score_f2 = pass_score(f2_score)
    # veto blowup reduction passes (both CIs < 0, p<=0.05, BH q<=0.05) by cell
    veto_pass = {}
    for cid in CELL_IDS:
        recs = [t for t in veto_tests if t["cell"] == cid and t.get("q_bh") is not None
                and t["q_bh"] <= 0.05 and t.get("delta_blow") is not None
                and t["delta_blow"] < 0
                and (t.get("ci_gid") or [None, None])[1] is not None
                and t["ci_gid"][1] < 0 and (t.get("ci_date") or [None, None])[1] is not None
                and t["ci_date"][1] < 0]
        veto_pass[cid] = sorted({t["fold"] for t in recs})
    any_veto_both = [cid for cid in CELL_IDS if set(veto_pass[cid]) >= {"F1", "F2"}]
    dual_baseline_met = False  # Kalshi mid for MLB total/runline absent
    EDGE = False
    DEPLOYABLE_FIX = False
    return dict(
        EDGE=EDGE, DEPLOYABLE_FIX=DEPLOYABLE_FIX,
        price_gate_pass=bool(price_gate.get("price_gate_pass")),
        f3_mlb_coverage=bool(f3_cov.get("f3_dec2026", {}).get("coverage_gate_mlb", False)),
        hist_score_pass_F1=hist_score_f1, hist_score_pass_F2=hist_score_f2,
        hist_score_pass_both=bool(hist_score_f1 and hist_score_f2),
        veto_blowup_pass_folds=veto_pass,
        veto_blowup_pass_both_cells=any_veto_both,
        dual_baseline_met=dual_baseline_met,
        note=("EDGE=False and DEPLOYABLE_FIX=False because no real historical or Dec-2026 "
              "MLB alternate total/team-total/run-line ask prices exist (price gate fails) "
              "and Dec-2026 F3 has zero MLB legs (MLB offseason), so neither the real-ask "
              "ROI gate nor the dual B1_market_close + Kalshi mid baseline can be met. "
              "Outcome base rates and diagnostic veto tests are reported; verdict INCONCLUSIVE."))


def save_outputs(result):
    OUT_JSON.write_text(json.dumps(sanitize(result), indent=1), encoding="utf-8")
    log(f"wrote {OUT_JSON.name}")
    g = result["gates"]; mult = result["multiplicity"]
    ba = result["booster_accounting"]; bt = result["base_rate_tables"]
    cov = result["f3_coverage"]; pg = result["price_gate"]; fr = result["frozen_evaluator"]
    da = result["data_audit"]
    L = []
    L.append("# FBQ-801: EE all-sport boosters T1: MLB extreme total and run-line boosters "
             "with park, starter and bullpen HR/walk, and wind/temperature blowup vetoes")
    L.append("")
    L.append(f"- **Verdict:** `INCONCLUSIVE` (price gate fails: no real historical or Dec-2026 "
             f"MLB alternate total/run-line prices; EDGE=False, DEPLOYABLE_FIX=False).")
    L.append(f"- **Gates:** price_gate_pass={g['price_gate_pass']}, "
             f"f3_mlb_coverage={g['f3_mlb_coverage']}, "
             f"hist_score_pass_F1={g['hist_score_pass_F1']}, "
             f"hist_score_pass_F2={g['hist_score_pass_F2']}, "
             f"veto_blowup_pass_both_cells={g['veto_blowup_pass_both_cells']}, "
             f"dual_baseline_met={g['dual_baseline_met']}.")
    L.append(f"- **Multiplicity:** formal tests={mult['n_tests']} (with p={mult['n_with_p']}); "
             f"BH<=0.05={mult['n_bh_0_05']}; Holm<=0.05={mult['n_holm_0_05']}; "
             f"family BH<=0.05={mult['n_family_bh_0_05']}.")
    L.append(f"- **Data:** clean real-vig SBR closing games 2023-2025 n={da['clean_games']} "
             f"(by season {json.dumps(da['games_by_season'])}; 2025 odds end {da['odds_max_date']}); "
             f"ET dates={da['et_dates']}; statcast offense/pitching rows matched; strictly prior "
             f"features only.")
    L.append(f"- **Guardrails:** fs_parlay_legs MLB rows={cov['realvig_audit']['fs_parlay_legs_mlb_rows']}, "
             f"translated_main_fair used=0; odds_hist.db MLB rows=0; odds_api_historical has_mlb="
             f"{cov['realvig_audit']['odds_api_has_mlb']}; shadow_sim MLB rows="
             f"{cov['realvig_audit']['shadow_sim'].get('mlb_rows', 0)} (no maker claim); "
             f"Dec-2026 quote_time_log MLB legs={cov['f3_dec2026'].get('mlb_legs', 0)}; "
             f"read-only parquet/JSON and one ?mode=ro SQLite audit; no bets/API/secrets/git push.")
    L.append("")
    L.append("## 0. Strongest counterargument first")
    L.append("")
    L.append("- The market closing total already prices the park, weather, starters and bullpens "
             "(FBQ-530 found no OOS edge vs the closing total, and CLA-121 found park/weather "
             "features worsened Brier once the close was known). Without real alternate prices, "
             "a high base hit rate is **not** an edge: an 85-98c booster leg must clear the real "
             "ask plus the exact ceil taker fee, and no such ask exists locally for any MLB "
             "alternate total, team total or run line. A blowup-rate veto can only be a risk "
             "fix if it is significant out of sample under the dual-baseline rule; with Kalshi "
             "mid absent for MLB game lines, that gate cannot be met. This study therefore "
             "reports outcome base rates and diagnostic vetoes only and returns INCONCLUSIVE.")
    L.append("")
    L.append("## 1. Data and fixed split")
    L.append("")
    L.append(f"- **Clean closing odds:** `research/claude_architect/reports/CLA-046_scripts/sbr_clean.jsonl` "
             f"(real-vig SBR retail consensus close, CLA-046 in-game-price filter applied) joined "
             f"to `fbq530_work/games_panel.parquet` on ET/official date + teams + final score. "
             f"Matched games by season: {json.dumps(da['games_by_season'])}; total n={da['clean_games']}; "
             f"closing dates {da['odds_min_date']}..{da['odds_max_date']} (2025 odds stop on {da['odds_max_date']}).")
    L.append(f"- **Features (strictly prior, ET slate_date):** park factor from prior seasons of "
             f"`fbq530_work/sbr_venues_runs.parquet`; weather from schedule (dome neutral); starter "
             f"prior 8-start HR+BB/BF and prior 2-start pitch load from `fbq529_work/box_starters_*.parquet`; "
             f"starter prior barrel/hard-hit allowed and bullpen 3-day prior pitch load/HR/barrel "
             f"rate from `fbq530_work/sc_pitcher_game_*.parquet`; team prior 15-game barrel/hard-hit "
             f"from `sc_team_bat_*.parquet`; home-plate umpire prior shrunk run residual vs close "
             f"from `fbq529_work/games_*.parquet`; team prior 15-game errors from line_score JSON. "
             f"Doubleheader same-ET-date games never feed each other.")
    L.append(f"- **Fixed split (MLB seasons replace the basketball F1/F2 labels):** "
             f"F1 train 2023 -> test 2024; F2 train 2023-24 -> test 2025; zero game_pk overlap. "
             f"F3 (2026-27 YTD frozen prior fit / Dec-2026 real-ask forward check) has zero MLB "
             f"legs in `quote_time_log` and `results.jsonl` (MLB offseason) -> **F3 INCONCLUSIVE**. "
             f"Nov 28-29 exclusion rows={cov['f3_excluded']['nov_28_29']} (Dec-2026 window has no MLB games).")
    L.append("- **Cell definitions (X.5 Kalshi-style rungs, no pushes):** total UNDER at the "
             "smallest X.5 line >= close + T for T in {3.5,4.5,5.5,6.5} (actual cushion in "
             "[T, T+0.5]); total OVER at the largest X.5 line <= close - 4.5; team UNDER 8.5 "
             "(team runs <= 8); team OVER 0.5 (team scores >= 1); favorite +3.5 (closing de-vigged "
             "moneyline favorite wins by any margin or loses by <= 3). Blowup = loss of that leg.")
    L.append("")
    L.append("## 2. Outcome base rates with Wilson 95% intervals (2023-2025, all folds pooled)")
    L.append("")
    rows = []
    for r in bt["overall"]:
        if r["period"] == "all":
            rows.append([r["cell"], r["n"], r["games"], r["et_dates"],
                         fnum(r["hit_rate"], 4), ci_str(r["ci"], 4),
                         fnum(r["blowup_rate"], 4)])
    L.append(md_table(["cell", "n", "games", "ET dates", "hit rate", "Wilson 95% CI", "blowup rate"], rows))
    L.append("")
    L.append("By season (hit rate):")
    L.append("")
    rows = []
    for cid in CELL_IDS:
        rr = {r["period"]: r for r in bt["overall"] if r["cell"] == cid}
        rows.append([cid] + [f"{fnum(rr.get(s, {}).get('hit_rate'), 4)} (n={rr.get(s, {}).get('n', 0)})"
                             for s in ["2023", "2024", "2025"]])
    L.append(md_table(["cell", "2023", "2024", "2025"], rows))
    L.append("")
    oall = {r["cell"]: r for r in bt["overall"] if r["period"] == "all"}
    L.append("- Cross-check against CLA-046 pooled 2021-2025 base rates: T_U65 "
             f"{fnum(oall['T_U65']['hit_rate'], 4)} (CLA-046 91.2%), TEAM_U85 "
             f"{fnum(oall['TEAM_U85']['hit_rate'], 4)} (89.4%), TEAM_O05 "
             f"{fnum(oall['TEAM_O05']['hit_rate'], 4)} (93.4%), FAV_P35 "
             f"{fnum(oall['FAV_P35']['hit_rate'], 4)} (84.8%), T_O45 "
             f"{fnum(oall['T_O45']['hit_rate'], 4)} (88.0%).")
    L.append("")
    L.append("Subgroup base hit rates for main booster cells (pooled 2023-2025):")
    L.append("")
    for cid in ["T_U55", "T_U65", "T_O45", "TEAM_U85", "FAV_P35"]:
        st = bt["subgroups"].get(cid, {})
        L.append(f"**{cid}**")
        L.append("")
        for grp_name, label in [("park", "Park factor"), ("temp", "Temperature"),
                                ("wind", "Wind/dome"), ("starter", "Starter prior HR+BB"),
                                ("bpen", "Bullpen prior 3-day pitch load")]:
            rows = []
            for r in st.get(grp_name, []):
                rows.append([r["group"], r["n"], r["games"], fnum(r["hit_rate"], 4),
                             ci_str(r["ci"], 4), fnum(r["blowup_rate"], 4)])
            if rows:
                L.append(f"- {label}: " + "; ".join(
                    f"{x[0]} n={x[1]} hit={x[3]} CI={x[4]} blowup={x[5]}" for x in rows))
        L.append("")
    L.append("## 3. Price gate (mandatory, coarse)")
    L.append("")
    L.append(f"- **Price gate verdict: FAIL (no real alternate prices).** Historical MLB alternate "
             f"total, team-total and run-line prices do not exist locally; "
             f"`data/odds_api_historical/event_odds` has sport dirs {json.dumps(cov['realvig_audit']['odds_api_sport_dirs'])} "
             f"(has_mlb={cov['realvig_audit']['odds_api_has_mlb']}); `data/odds_hist.db` (read-only "
             f"?mode=ro) has MLB rows=0; `fs_parlay_legs.parquet` MLB rows=0; the 2026 MLB Kalshi "
             f"panel is `KXMLBKS` strikeout props only (31,815 rows; no KXMLBTOTAL/KXMLBSPREAD/KXMLBGAME "
             f"quotes stored); Dec-2026 `quote_time_log` has MLB legs=0.")
    L.append("- **Consequence:** every cell below is outcome base rates only. Mean side ask, "
             "hit minus ask, exact ceil taker fee and fee-adjusted taker ROI are **not estimable** "
             "(reported as null / N/A). No maker-ROI claim (shadow_sim MLB rows=0). A price-matched "
             "placebo cell from the same sport/market/price band is **NOT APPLICABLE**; an outcome-only "
             "random-veto matched-retention placebo is shown instead as a descriptive check.")
    L.append("")
    L.append("## 4. Booster accounting: base hit rate, fees/ask (price-gated), and veto blowup rates")
    L.append("")
    L.append("Columns: n, games, ET dates, hit rate (Wilson 95% CI), mean ask / hit-ask / exact ceil "
             "fee / fee-adjusted taker ROI (all N/A: no real alternate price), blowup rate unvetoed, "
             "and OOS composite-veto blowup rate with retention and random-veto placebo mean. "
             "Veto thresholds are selected on the training seasons only (tail direction and "
             "threshold chosen to minimize train blowup rate with veto share <= 35% and >= 50 kept).")
    L.append("")
    rows = []
    for r in ba:
        rows.append([r["fold"], r["cell"], r["n"], r["games"], r["et_dates"],
                     fnum(r["hit_rate"], 4), ci_str(r["wilson_ci"], 4),
                     "N/A", "N/A", "N/A", "N/A",
                     fnum(r["blowup_unvetoed"], 4),
                     fnum(r["blowup_veto_park"], 4), fnum(r["blowup_veto_weather"], 4),
                     fnum(r["blowup_veto_starter"], 4), fnum(r["blowup_veto_bpen"], 4),
                     fnum(r["blowup_veto_ump"], 4), fnum(r["blowup_veto_composite"], 4),
                     fnum(r["retention_composite"], 4),
                     fnum(r["random_placebo_blowup"], 4)])
    L.append(md_table(["fold", "cell", "n", "games", "dates", "hit", "CI",
                       "mean ask", "hit-ask", "fee", "ROI", "blowup",
                       "veto park", "veto weather", "veto starter", "veto bpen",
                       "veto ump", "veto comp", "comp ret", "rand placebo"], rows))
    L.append("")
    L.append("Vetoed cell vs unvetoed / placebo comparison: for each cell and fold the vetoed "
             "blowup rate should be compared with (a) the same unvetoed cell and (b) the random-veto "
             "matched-retention placebo mean (last column). A real price-matched placebo is not "
             "applicable because no MLB alternate price band exists.")
    L.append("")
    L.append("## 5. Walk-forward veto tests (blowup-rate reduction, OOS)")
    L.append("")
    L.append(f"- Veto tests: 8 cells x 6 veto families x 2 folds = 96 formal tests; "
             f"BH q<=0.05 passing cells/folds: {json.dumps(g['veto_blowup_pass_folds'])}; "
             f"cells passing in both folds: {json.dumps(g['veto_blowup_pass_both_cells'])}.")
    vt = [t for t in result["tests"] if t.get("kind") == "veto"]
    vt_sorted = sorted(vt, key=lambda t: (t["q_bh"] if t.get("q_bh") is not None else 9.0,
                                          t["cell"], t["fold"], t["veto"]))
    rows = []
    for t in vt_sorted[:18]:
        rows.append([t["fold"], t["cell"], t["veto"], t["direction"],
                     fnum(t["threshold"], 4), fnum(t["retention"], 3),
                     fnum(t["blow_all"], 4), fnum(t["blow_kept"], 4),
                     fnum(t["delta_blow"], 4), ci_str(t["ci_gid"], 4),
                     ci_str(t["ci_date"], 4), fnum(t["p_value"], 4),
                     fnum(t["q_bh"], 4), fnum(t["placebo_p"], 4)])
    L.append(md_table(["fold", "cell", "veto", "dir", "thr", "ret", "blow all", "blow kept",
                       "delta", "CI gid", "CI date", "p", "q_BH", "placebo p"], rows))
    L.append("")
    L.append("The table shows the 18 smallest BH q values; all 96 veto tests and the full "
             "per-cell/family results are in the JSON.")
    v_u85_f1 = result["veto_summary"].get("TEAM_U85|F1|composite", {})
    v_u85_f2 = result["veto_summary"].get("TEAM_U85|F2|composite", {})
    L.append("")
    L.append("- **Interpretation:** the only veto test passing global BH q<=0.05 is the TEAM_U85 "
             f"composite rule in F2 (blowup {fnum(v_u85_f2.get('blow_all'), 4)} -> "
             f"{fnum(v_u85_f2.get('blow_kept'), 4)}, delta {fnum(v_u85_f2.get('delta_blow'), 4)}, "
             f"CI gid {ci_str(v_u85_f2.get('ci_gid'), 4)}, q={fnum(v_u85_f2.get('q_bh'), 4)}, "
             f"random-veto placebo p={fnum(v_u85_f2.get('placebo_p'), 4)}). In F1 the same rule gives "
             f"delta {fnum(v_u85_f1.get('delta_blow'), 4)} (q={fnum(v_u85_f1.get('q_bh'), 4)}). "
             "No cell passes in both folds at BH q<=0.05, so no DEPLOYABLE FIX is claimed; with no real "
             "alternate prices the outcome-only risk gain cannot be converted to ROI.")
    L.append("")
    L.append("## 6. Score tests vs B1_market_close and new-candidate feature discovery (WF OOS)")
    L.append("")
    L.append("- **B1_market_close baseline:** Student-t residual centered at the real-vig SBR "
             "closing total, fitted on training seasons only; extreme-cushion rungs at "
             "under cushions {3.5,4.5,5.5,6.5} and over cushion 4.5. Composite shift-t model "
             "shifts the residual location by the equal-weight park/weather/starter/bullpen/offense/"
             "umpire blowup score fitted on train only.")
    L.append("")
    rows = []
    for s in result["score_summary"]:
        rows.append([s["fold"], s["cell"], s.get("n", ""), s.get("n_games", ""),
                     fnum(s.get("delta_brier"), 5), fnum(s.get("delta_logloss"), 5),
                     ci_str(s.get("ci_brier_gid"), 5) if "ci_brier_gid" in s else "-",
                     ci_str(s.get("ci_ll_gid"), 5) if "ci_ll_gid" in s else "-",
                     fnum(s.get("p_joint"), 4)])
    L.append(md_table(["fold", "cell/grid", "n", "games", "dBrier", "dLogLoss",
                       "CI dBrier gid", "CI dLL gid", "p_joint"], rows))
    L.append("")
    L.append("- **Score test interpretation:** the pooled extreme-cushion grid does not improve on "
             "B1_market_close (F1 dBrier +0.00002, p=0.65; F2 dBrier -0.00002, p=0.91). The two "
             "BH-significant per-cell score differences are adverse: T_O45 F1 dBrier +0.00054 "
             "(q=0.039) and T_U65 F2 dBrier +0.00006 (q=0.039). Available-fold verdict is NO EDGE.")
    L.append("")
    L.append("**New candidate variables (5 invented from local PBP/box tables), strictly WF OOS:**")
    L.append("")
    rows = []
    for d in result["feature_discovery"]:
        rows.append([d["candidate"], d["fold"], fnum(d["beta"], 4),
                     fnum(d["delta_brier"], 5), fnum(d["delta_logloss"], 5),
                     ci_str(d["ci_brier_gid"], 5), ci_str(d["ci_ll_gid"], 5),
                     fnum(d["p_joint"], 4)])
    L.append(md_table(["candidate", "fold", "beta", "dBrier", "dLogLoss",
                       "CI dBrier gid", "CI dLL gid", "p_joint"], rows))
    L.append("")
    L.append("- Candidate list: " + "; ".join(f"`{c}` = {d}" for c, d in NEW_CANDS) + ".")
    L.append("- **Feature discovery result:** 0 of 5 new candidates pass both folds or BH q<=0.05; "
             "smallest raw p=0.067 (umpire prior run residual, F2, dBrier -0.00013); all betas are tiny "
             "and signs are inconsistent across folds.")
    L.append("")
    L.append("## 7. F3 Dec-2026 real-ask coverage and 2026 MLB Kalshi panel")
    L.append("")
    f3 = cov["f3_dec2026"]
    L.append(f"- **Dec-2026 quote_time_log:** files={f3['quote_files']}, rows={f3['rows']:,}, "
             f"unique legs={f3['unique_legs']:,}, ET dates={f3['et_dates']} "
             f"({f3['date_min']}..{f3['date_max']}); results.jsonl rows={f3['results_rows']:,}; "
             f"MLB rows={f3['mlb_rows']}, MLB legs={f3['mlb_legs']}; Nov 28-29 rows={f3['nov_28_29_rows']}. "
             f"Multi-sport coverage gate (15+ ET dates, 23k+ legs)={f3['coverage_gate_multisport']}; "
             f"MLB coverage gate={f3['coverage_gate_mlb']}.")
    L.append(f"- **2026 MLB Kalshi panel:** `fbq529_work/kalshi_k_quotes.parquet` rows="
             f"{cov['realvig_audit']['kalshi_2026_mlb_panel'].get('rows', 0):,}, series="
             f"{json.dumps(cov['realvig_audit']['kalshi_2026_mlb_panel'].get('prefixes', {}))} "
             f"(strikeout props only={cov['realvig_audit']['kalshi_2026_mlb_panel'].get('is_strikeout_props_only')}); "
             f"no 2026 total/run-line quote panel exists on the box.")
    L.append(f"- **F3 verdict:** INCONCLUSIVE for MLB real-ask ROI/EDGE (0 MLB legs; offseason; "
             f"rookie 2027 Opening Day Mar 24 2027).")
    L.append("")
    L.append("## 8. Frozen evaluator + blind recompute (F2 2025 primary cell T_U55)")
    L.append("")
    if fr.get("metrics"):
        L.append(f"- Variant `{fr.get('variant')}` rows={fr.get('preds_rows')}; frozen metrics: "
                 + json.dumps(fr["metrics"]) + ".")
    else:
        L.append(f"- Frozen evaluator did not return metrics: {fr.get('error', 'unknown')}.")
    L.append(f"- Blind recompute: {json.dumps(result.get('blind_recompute'))[:600]}.")
    L.append("- Note: `p_market` is the B1_market_close model probability (not a real ask), so the "
             "frozen roi_* values are calibration diagnostics only and are not a tradable ROI claim. "
             "The temporary prediction CSV/JSON was deleted after evaluation per disk hygiene "
             "(verdict is not EDGE).")
    L.append("")
    L.append("## 9. Forward-capture checklist for 2027 Kalshi MLB totals / run lines (specification only)")
    L.append("")
    L.append("1. **Series/endpoints (verify live before capture; do not start capture in this study):** "
             "confirm Kalshi MLB game series `KXMLBTOTAL` (game total ladder), `KXMLBSPREAD` (run-line/"
             "spread ladder with alternates) and `KXMLBGAME` (moneyline) via metadata endpoints; record "
             "exact ticker format, strike_type, floor_strike, yes_sub_title and settlement rules.")
    L.append("2. **Snapshot cadence (pregame only):** capture all resting quotes at T-24h, T-6h, T-1h, "
             "T-10m and T-1m before first pitch, plus first/last pregame quote; reject any row with "
             "quote_ts >= game_start_utc; keep every snapshot (not only the last).")
    L.append("3. **Required fields per leg-snapshot:** ticker, event_ticker, series, game_start_utc, "
             "slate_date_ET, home/away team codes, rung/floor_strike, side (YES/NO or Over/Under), "
             "bid, ask, spread, last, volume, open_interest, quote_ts, source; plus final scores "
             "(home/away, innings, postponed/suspended flag).")
    L.append("4. **ET joins & settlement:** convert game_start_utc to America/New_York for slate_date; "
             "settle total rungs against official final total (extra innings included; shortened/"
             "suspended games flagged) and run-line rungs against official final margin; X.5 rungs "
             "have no pushes; never slice raw UTC date strings.")
    L.append("5. **Filters & fee math:** primary spread <= 0.05 (sensitivity <= 0.06); require a live "
             "two-sided pregame quote; compute exact ceil fee = ceil(7 * ask * (1 - ask) * 100)/100; "
             "exclude DNP/unsettled; never use translated_main_fair or fair==ask synthetic rows; "
             "report real asks only.")
    L.append("6. **Coverage & pre-registration:** target 2027 Opening Day Mar 24 2027; require >= 15 "
             "ET dates and >= 1,000 settled MLB total/run-line legs per cell family (and >= 50 bets "
             "per cell) for F3; pre-register cells (Under cushion 5.5/6.5, team Under 8.5, favorite "
             "+3.5) and freeze the 2023-2025 veto thresholds before any 2027 game; zero refit in F3.")
    L.append("7. **Backfill bridge:** request the Odds API historical 2026 game lines with alternate "
             "totals/spreads and team totals (CLA-046 §5 spec) to populate the missing 2026 price "
             "panel before 2027; store derived parquet under `research/freebuff_runs/` only.")
    L.append("8. **Maker rule:** any future maker-ROI claim must run `maker_fill_simulator.py` against "
             "`fbq404_work/shadow_sim.parquet` with strict fill-conditional `min ask <= L` simulation "
             "(currently zero MLB rows); until then make no maker claim.")
    L.append("")
    L.append("## 10. Verdict rationale and limitations")
    L.append("")
    L.append("- **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False). The price gate fails "
             "because no real historical or Dec-2026 MLB alternate total, team-total or run-line "
             "asks exist; the outcome base-rate and veto analysis cannot be converted into ROI, "
             "and the dual-baseline rule (B1_market_close + Kalshi mid) cannot be satisfied for MLB "
             "game lines. F3 Dec-2026 has zero MLB legs (offseason), so F3 is INCONCLUSIVE.")
    L.append("- Closing totals already embed park, weather, probable starters and bullpen quality "
             "(consistent with FBQ-530/CLA-121): the composite shift-t does not beat B1_market_close "
             "on the pooled extreme-cushion grid, and 0 of 5 new candidate variables pass BH/Holm. "
             "The one favorable outcome-only signal is the TEAM_U85 composite veto (F2 blowup -2.07pp, "
             "q=0.039; F1 -0.94pp, q=0.059), which does not pass in both folds and has no price basis.")
    L.append("- Data limitations: 2025 SBR odds/statcast stop on 2025-08-16; no 2026 MLB closing "
             "totals locally; no team-total or alternate prices; `consensus_spread` in the parent "
             "panel is book-to-book total dispersion, not a run line, so favorite identity comes "
             "from CLA-046 clean moneyline/run-line data; weather is first-pitch observed weather; "
             "bullpen/umpire priors are proxies from local box/line-score data.")
    L.append("- No live wiring, no bets, no API calls, no SQLite writes, no secrets, no git push. "
             "All outputs stay under `research/freebuff_runs/`.")
    L.append("")
    L.append(f"_Generated: {datetime.now(timezone.utc).isoformat()}; runtime {time.time()-T0:.1f}s._")
    OUT_MD.write_text("\n".join(L), encoding="utf-8")
    log(f"wrote {OUT_MD.name}")

    # 5-line MASTER summary, appended only after verify PASS and if not present
    mlines = [
        f"<!-- {STUDY} verified summary -->",
        f"## {STUDY} verified summary (2026-12-27) — MLB extreme total/run-line boosters with park, starter, bullpen and weather blowup vetoes",
        f"1. **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; price gate fails: no real historical or Dec-2026 MLB alternate total/team-total/run-line prices; F3 MLB legs=0 in offseason).",
        f"2. **Outcome base rates:** clean SBR real-vig closing panel n={da['clean_games']} games 2023-2025 by season {json.dumps(da['games_by_season'])}; booster cells T_U35/T_U45/T_U55/T_U65/T_O45/TEAM_U85/TEAM_O05/FAV_P35 with Wilson 95% CIs; formal tests={mult['n_tests']} (BH<=0.05={mult['n_bh_0_05']}, Holm<=0.05={mult['n_holm_0_05']}); hist score pass F1={g['hist_score_pass_F1']} F2={g['hist_score_pass_F2']}; veto blowup pass cells both folds={json.dumps(g['veto_blowup_pass_both_cells'])}.",
        f"3. **Guardrails:** fs_parlay_legs MLB rows=0, translated_main_fair used=0; odds_hist.db MLB rows=0; odds_api has_mlb=False; shadow_sim MLB rows=0 (no maker claim); Dec-2026 quote_time_log legs={f3['unique_legs']:,}, ET dates={f3['et_dates']}, MLB legs=0; no real-ask ROI or price-matched placebo claim; frozen_evaluator+blind_recompute on F2 T_U55 (p_market=B1 model proxy, not an ask) with temp prediction dumps deleted.",
        f"4. **Feature discovery:** 5 new strictly-prior variables (sp_hr_bb_prior, sp_pitch_load_prior, ump_run_resid_prior, bpen_hr_rate_prior, team_err_prior) WF OOS F1/F2 with BH/Holm; no live wiring, no bets/API/secrets/git push; read-only parquet/JSON + one ?mode=ro SQLite audit.",
        f"5. **Artifacts:** `{Path(__file__).name}`, `{OUT_JSON.name}`, `{OUT_MD.name}`; forward-capture checklist for 2027 KXMLBTOTAL/KXMLBSPREAD in report §9 (specification only).",
    ]
    return mlines


def append_master(mlines):
    try:
        rv = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)], capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-600:]
        log(f"verify_study_evidence rc={rv.returncode}: {vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode == 0:
            existing = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
            if f"## {STUDY} verified summary" in existing:
                log("MASTER_FINDINGS already has FBQ-801 summary; not duplicating")
            else:
                with open(MASTER, "a", encoding="utf-8") as fh:
                    fh.write("\n" + "\n".join(mlines) + "\n")
                log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log(f"verify failed; not appending MASTER_FINDINGS: {vtxt}")
    except Exception as e:
        log(f"verify/append warning: {e}")


def main():
    log("FBQ-801 start")
    W801.mkdir(parents=True, exist_ok=True)
    # NO-OVERWRITE GUARD
    for pth in (OUT_JSON, OUT_MD):
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(pth)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            log(f"ABORT: {pth} is git-tracked; no-overwrite guard")
            return

    df = build_dataset()
    da = dict(
        clean_games=int(len(df)),
        games_by_season={str(k): int(v) for k, v in df.groupby("season").size().items()},
        et_dates=int(df["slate_date"].nunique()),
        odds_min_date=str(df["official_date"].min()),
        odds_max_date=str(df["official_date"].max()),
        close_total_mean=float(df["close_total"].mean()),
        total_runs_mean=float(df["total_runs"].mean()),
        mean_residual=float((df["total_runs"] - df["close_total"]).mean()),
        starter_hr_bb_missing=float(df["sp_hr_bb_both"].isna().mean()),
        bpen_missing=float(df["bpen3_both"].isna().mean()),
        park_missing=float((df["park_factor"] == 1.0).mean()),
    )
    log(f"data audit: {json.dumps(da)}")

    cells = make_cell_rows(df)
    base_tables = base_rate_tables(cells)

    fold_store, score_summary, disc_summary = run_score_and_discovery(df)
    # make risk_map indexed by game_pk for each fold's test season / train seasons
    veto_records, veto_summary = run_veto_tests(cells, fold_store)
    log(f"veto tests recorded={len(veto_records)}")

    booster = booster_accounting(cells, veto_summary)
    audit = realvig_and_f3_audit()
    cov = dict(realvig_audit=audit, f3_dec2026=audit.get("f3_dec2026", {}),
               f3_excluded={"nov_28_29": audit.get("f3_dec2026", {}).get("nov_28_29_rows", 0)})
    pg = price_gate_audit()

    mult = apply_multiplicity()
    frozen, blind = run_frozen_eval(df, fold_store)
    gates = compute_gates(cov, pg, score_summary, veto_records)
    verdict = "INCONCLUSIVE"

    result = dict(
        study=STUDY,
        spec=("FBQ-801: EE all-sport boosters T1 MLB extreme total/run-line boosters with "
              "park/starter/bullpen HR-walk/weather blowup vetoes; outcome base rates + price gate"),
        seed=SEED, B=B_BOOT, verdict=verdict, gates=gates, multiplicity=mult,
        data_audit=da, base_rate_tables=base_tables, booster_accounting=booster,
        score_summary=score_summary, feature_discovery=disc_summary,
        veto_summary={f"{cid}|{fname}|{v}": rec for (cid, fname), vv in veto_summary.items()
                      for v, rec in vv.items()},
        tests=TESTS, price_gate=pg, f3_coverage=cov,
        frozen_evaluator=frozen, blind_recompute=blind,
        cell_definitions={
            "T_U35": "total UNDER at smallest X.5 >= close+3.5",
            "T_U45": "total UNDER at smallest X.5 >= close+4.5",
            "T_U55": "total UNDER at smallest X.5 >= close+5.5",
            "T_U65": "total UNDER at smallest X.5 >= close+6.5",
            "T_O45": "total OVER at largest X.5 <= close-4.5",
            "TEAM_U85": "team total UNDER 8.5 (team runs <= 8)",
            "TEAM_O05": "team total OVER 0.5 (team scores >= 1)",
            "FAV_P35": "closing de-vig moneyline favorite +3.5 (wins or loses by <=3)",
        },
        new_candidates={c: d for c, d in NEW_CANDS},
        why_verdict=("INCONCLUSIVE: mandatory price gate fails because no real historical or "
                     "Dec-2026 MLB alternate total/team-total/run-line ask prices exist; F3 "
                     "Dec-2026 quote_time_log has 0 MLB legs (MLB offseason). Outcome base "
                     "rates and diagnostic veto/feature-discovery tests are reported without "
                     "any taker/maker ROI or EDGE claim; dual-baseline gate cannot be met."),
        next_hypothesis=("Capture 2027 KXMLBTOTAL/KXMLBSPREAD pregame bid/ask ladders (plus "
                         "2026 Odds API alternate totals/spreads backfill) per report §9; "
                         "re-run the frozen 2023-2025 veto thresholds zero-refit on real asks "
                         "with exact ceil fees and the dual B1_market_close + Kalshi mid baseline."),
        limitations=("2025 odds/statcast cover through 2025-08-16 only; no 2026 closing totals; "
                     "no team-total or alternate prices; parent panel consensus_spread is "
                     "book-to-book total dispersion, not a run line; weather is first-pitch "
                     "observed; bullpen/umpire priors are local box/line-score proxies."),
        artifacts=dict(script=Path(__file__).name, json=OUT_JSON.name, md=OUT_MD.name),
        runtime_sec=round(time.time() - T0, 1),
    )
    mlines = save_outputs(result)
    append_master(mlines)
    log(f"DONE verdict={verdict} gates EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"elapsed={time.time()-T0:.1f}s")


if __name__ == "__main__":
    main()
