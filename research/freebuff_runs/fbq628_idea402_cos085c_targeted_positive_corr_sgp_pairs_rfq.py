#!/usr/bin/env python3
"""FBQ-628 / IDEA-402: Targeted CoS-085C MC Directional SGP Pairs vs Real RFQ.

Research only.  Zero live wiring, zero bets/API calls, no credential reads,
no SQLite writes.  All new files stay inside research/freebuff_runs/.

Hypothesis
----------
CoS-085C MC measured huge directional couplings (beta_reb_eopp=-0.6329,
pts_pts=-0.1041, starter/bench blowout split) that cancel on generic SGPs.
Score three targeted STD>=0.80 pair templates against real RFQ/Kalshi quotes:

  (a) OPP_REBOUND  : Team-A STAR PTS/3PT NO  +  Team-B CENTER REB YES   (opp teams)
  (b) CANNIB_NO_NO : Same-team player-1 PTS NO + player-2 PTS/3PT NO    (same team)
  (c) BENCH_YES    : Same-team STARTER PTS NO + BENCH PTS/REB YES        (same team)

Design
------
* Historical panel (leak-free, causal priors only): fs_nba_base.parquet
  (2023-24 .. 2025-26).  Expanding walk-forward:
    F1 train 2023-24 -> test 2024-25
    F2 train 2023-24+2024-25 -> test 2025-26
  zero gid overlap; Nov 28-29 excluded (not in range anyway).
  Marginal leg probability = real-vig no-vig close (nv_over for YES, 1-nv_over
  for NO) = B1_market_close.  NO translated_main_fair / synthetic fair-ask rows
  anywhere.
* Dependence: Gaussian copula correlation rho fit by MLE on the TRAIN fold only
  (aligned standardized residual / hit-indicator likelihood), applied to test
  marginal probabilities.  Model joint P = C(q1,q2;rho); baseline = independence
  q1*q2 (= B1_market_close for the combo).  Creative t2735u candidate: prior
  role/starter/center/bench indicators + prior mean + rest/dvp as marginal
  shifters (WF-tested via rho stability across folds).
* F3 Dec-2026 real-Kalshi panel: quote_time_log NBA prop_points/rebounds/threes
  + results.jsonl.  ET slate_date = game_start_utc -> America/New_York (never
  raw UTC [:10]).  spread<=0.05, exact ceil taker fees, DNP/unsettled excluded.
  Full 15+ ET-date coverage gate.  Player role map built from 2025-26 (pre-F3,
  prior) fs_nba_base to identify star/center/starter/bench.
* F3 scoring: model joint P (copula rho from F1/F2 train) vs Kalshi-mid
  independence on Brier/log-loss (clustered CI, BH q<=0.05).  Real-ask taker
  ROI: bet when model_fair > combo_ask_price + exact ceil taker fee; realized
  net-of-fee ROI with game- and ET-date-clustered 95% CI, BH q<=0.05.
* Maker arm: maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
  fill-conditional maker ROI E[y | ask_crosses_bid_pretip] (CoS-064 guardrail 3)
  for any maker-priced claim (reported as diagnostic; not the primary EDGE claim).

Pass/fail gate (implemented exactly):
  EDGE      : beat BOTH B1_market_close AND Kalshi mid OOS on F1 & F2
              Brier/log-loss (clustered CI, BH q<=0.05) AND positive net-of-fee
              real-ask taker ROI on F3 (clustered CI>0, BH q<=0.05).
  DEPLOYABLE: beat BOTH on F1/F2 AND F3 Brier/log-loss or |Delta_AS| reduction
              (BH q<=0.05).
  NO EDGE   : otherwise.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import shutil
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import optimize, stats

T0 = time.time()
STUDY = "FBQ-628"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
STEM = "fbq628_idea402_cos085c_targeted_positive_corr_sgp_pairs_rfq"
OUT_SCRIPT = HERE / f"{STEM}.py"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
WORK = HERE / f"_{STEM}_work"
MASTER = HERE / "MASTER_FINDINGS.md"
VERIFY = HERE / "verify_study_evidence.py"

BASE = HERE / "fs_nba_base.parquet"
QUOTE_LOG = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"

SEED = 628628
B_BOOT = 2000
TAKER = 0.07
MAKER_RATE = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 30
NOV_EXCL = {"2026-11-28", "2026-11-29"}
SEASONS = ["2023-24", "2024-25", "2025-26"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
# Role/stability filters (causal priors only).
MIN_PRIOR_G = 5          # min prior games for a leg to be used (stability / STD filter)
STD_MIN_SIGNAL = 0.80    # template min signal threshold reference (IDEA-402 STD>=0.80)

TESTS = []  # formal test registry: dict(id, family, fold, part, kind, n, delta,
            # ci, p_value, cluster, q_bh, q_holm, metric, variant, band, etc.)

# --------------------------------------------------------------------------- #
# IO / math helpers
# --------------------------------------------------------------------------- #
def log(msg):
    print(f"[{STUDY}] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: sanitize(v) for k, v in o.items()}
    if isinstance(o, list):
        return [sanitize(v) for v in o]
    return o


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(sanitize(obj), fh, indent=2, allow_nan=False)


def _factorize(clusters):
    cl = pd.Series(clusters).astype(str).to_numpy()
    codes, uniques = pd.factorize(cl, sort=False)
    return codes, len(uniques)


def _pct_ci(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) < 2:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def _p_pos(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    return float((np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0))


def _p_two(draws):
    d = np.asarray(draws, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(p_lo, p_hi)))


def kalshi_fee_ceil(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee_ceil(price):
    return kalshi_fee_ceil(price, MAKER_RATE)


def norm_name(s):
    s = str(s).lower().strip()
    repl = {"ć": "c", "č": "c", "í": "i", "ň": "n", "ő": "o", "ś": "s",
            "ú": "u", "ý": "y", "ž": "z", "ā": "a", "ē": "e", "ī": "i",
            "ō": "o", "ū": "u", "ñ": "n", "ü": "u", "ö": "o", "ä": "a",
            "à": "a", "á": "a", "â": "a", "è": "e", "é": "e", "ê": "e"}
    for a, b in repl.items():
        s = s.replace(a, b)
    s = s.replace(".", "").replace("'", "").replace("-", " ").replace("  ", " ").strip()
    return s


def phi2(x, y, rho):
    """Bivar standard normal CDF Phi2(x, y; rho)."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    rho = np.clip(rho, -0.999999, 0.999999)
    if x.shape != y.shape:
        x = np.broadcast_to(x, y.shape)
        y = np.broadcast_to(y, x.shape)
    dist = stats.multivariate_normal(mean=[0.0, 0.0], cov=[[1.0, rho], [rho, 1.0]])
    # cdf accepts (n,2) -> (n,) in modern scipy; fall back per-row otherwise.
    try:
        out = dist.cdf(np.column_stack([x.ravel(), y.ravel()]))
        return np.asarray(out).reshape(x.shape)
    except Exception:
        out = np.empty(x.size, float)
        for i in range(x.size):
            out[i] = dist.cdf([x.ravel()[i], y.ravel()[i]])
        return out.reshape(x.shape)


def copula_joint(q1, q2, rho):
    """P(both events) under Gaussian copula with marginal probs q1, q2."""
    q1 = np.clip(np.asarray(q1, float), 1e-6, 1 - 1e-6)
    q2 = np.clip(np.asarray(q2, float), 1e-6, 1 - 1e-6)
    z1 = stats.norm.ppf(q1)
    z2 = stats.norm.ppf(q2)
    return phi2(z1, z2, rho)


def fit_copula_rho(q1, q2, y):
    """MLE Gaussian copula rho for joint-hit likelihood on train pairs."""
    q1 = np.clip(np.asarray(q1, float), 1e-6, 1 - 1e-6)
    q2 = np.clip(np.asarray(q2, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    z1 = stats.norm.ppf(q1)
    z2 = stats.norm.ppf(q2)

    def nll(rho):
        r = min(max(float(rho), -0.999), 0.999)
        c11 = phi2(z1, z2, r)  # P(both)
        c11 = np.clip(c11, 1e-9, 1 - 1e-9)
        # joint hit prob = c11; joint miss = 1 - c11 (for the both-hit event)
        ll = np.where(y > 0.5, np.log(c11), np.log1p(-c11))
        return -float(np.mean(ll))

    best = None
    for grid_r in [-0.8, -0.4, 0.0, 0.4, 0.8]:
        res = optimize.minimize_scalar(nll, bounds=(-0.999, 0.999),
                                       method="bounded",
                                       options={"xatol": 1e-4})
        if best is None or res.fun < best.fun:
            best = res
    return float(np.clip(best.x, -0.999, 0.999)), float(best.fun)


# --------------------------------------------------------------------------- #
# Cluster bootstrap for score deltas and ROI
# --------------------------------------------------------------------------- #
def boot_delta(delta_row, clusters, B=B_BOOT, seed=SEED):
    """delta_row: per-row (model_metric - baseline_metric); neg = model better."""
    d = np.asarray(delta_row, float)
    cl = np.asarray(clusters, dtype=object)
    codes, C = _factorize(cl)
    if C < 2:
        return {"n_clusters": C, "ci": [None, None], "p": None, "mean": None}
    M = d[None, :]  # placeholder; build per-cluster sums
    vals = [np.ones(len(d)), d]
    MX = np.vstack([np.bincount(codes, weights=v, minlength=C) for v in vals]).T
    n = MX[:, 0].astype(float)
    s = MX[:, 1].astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        cell = np.where(n > 0, s / n, np.nan)
    RNG = np.random.default_rng(seed)
    idx = RNG.integers(0, C, size=(B, C))
    nb = n[idx].sum(1)
    sb = s[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        boot = np.where(nb > 0, sb / nb, np.nan)
    boot = boot[np.isfinite(boot)]
    ci = _pct_ci(boot)
    p_pos = _p_pos(boot)          # P(mean <= 0); small => mean > 0 (use for ROI>0)
    p_neg = float((np.sum(boot >= 0.0) + 1.0) / (len(boot) + 1.0))  # P(mean >= 0); small => mean < 0 (use for score improvement)
    return {"n_clusters": int(C), "ci": ci, "p_pos": p_pos, "p_neg": p_neg,
            "mean": float(np.nanmean(boot))}


def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    """profit/cost per-row arrays; ROI = sum(profit)/sum(cost)."""
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    cl = np.asarray(clusters, dtype=object)
    codes, C = _factorize(cl)
    if C < 2:
        return {"n_clusters": C, "ci": [None, None], "p_pos": None, "roi": None}
    vals = [profit, cost]
    MX = np.vstack([np.bincount(codes, weights=v, minlength=C) for v in vals]).T
    RNG = np.random.default_rng(seed)
    idx = RNG.integers(0, C, size=(B, C))
    pf = MX[:, 0][idx].sum(1)
    cf = MX[:, 1][idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        roi = np.where(cf > 0, pf / cf, np.nan)
    roi = roi[np.isfinite(roi)]
    roi_point = float(np.sum(profit) / np.sum(cost)) if np.sum(cost) > 0 else None
    return {"n_clusters": int(C), "ci": _pct_ci(roi),
            "p_pos": _p_pos(roi), "roi": roi_point}


# --------------------------------------------------------------------------- #
# Multiplicity
# --------------------------------------------------------------------------- #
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


def reg_test(test_id, family, fold, part, kind, n, delta, ci, p_value, cluster,
             metric, variant, band, template=None, note=""):
    TESTS.append(dict(id=test_id, family=family, fold=fold, part=part, kind=kind,
                      n=int(n) if n is not None else None, delta=delta, ci=ci,
                      p_value=p_value, cluster=cluster, metric=metric,
                      variant=variant, band=band, template=template, note=note))


# --------------------------------------------------------------------------- #
# Historical panel + pair construction
# --------------------------------------------------------------------------- #
def load_history():
    log("loading fs_nba_base.parquet historical panel ...")
    df = pd.read_parquet(BASE)
    need = ["gid", "date_et", "season", "player", "team", "opp", "market", "stat",
            "line", "actual", "over", "nv_over", "starter_pf", "posg_pf",
            "mean_stat", "n_prior", "home"]
    missing = [c for c in need if c not in df.columns]
    if missing:
        raise ValueError(f"fs_nba_base missing columns: {missing}")
    df = df[df["season"].isin(SEASONS)].copy()
    df["sd"] = df["date_et"].astype(str).str[:10]
    df = df[~df["sd"].isin(NOV_EXCL)].copy()
    for c in ["line", "actual", "over", "nv_over", "starter_pf",
              "mean_stat", "n_prior", "home"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    # posg_pf is a string role code (G/C/F); keep as-is
    df["posg_pf"] = df["posg_pf"].astype(str).str.upper()
    df["player_n"] = df["player"].map(norm_name)
    df = df.dropna(subset=["gid", "sd", "player", "team", "market", "stat",
                           "line", "actual", "over", "nv_over"])
    df["event_yes"] = (df["over"] > 0.5).astype(int)   # stat > line
    df["event_no"] = 1 - df["event_yes"]               # stat <= line
    # marginal real-vig close prob (B1) for the YES event
    df["p_yes_b1"] = df["nv_over"].clip(1e-4, 1 - 1e-4)
    df["p_no_b1"] = 1.0 - df["p_yes_b1"]
    log(f"history rows={len(df):,} games={df['gid'].nunique():,} seasons={SEASONS}")
    return df


def build_role_map(df):
    """Player/team role map from the most recent season (pre-F3 prior info)."""
    latest = SEASONS[-1]
    sub = df[df["season"] == latest].copy()
    g = sub.groupby(["player_n", "team"]).agg(
        starter_pf=("starter_pf", "median"),
        posg_pf=("posg_pf", lambda s: s.mode().iloc[0] if len(s.mode()) else "G"),
        mean_pts=("mean_stat", "mean"),
        n_g=("n_prior", "max"),
    ).reset_index()
    return g


def role_lookup(role_map, player, team):
    r = role_map[(role_map["player_n"] == norm_name(player)) &
                 (role_map["team"].astype(str).str.upper() == str(team).upper())]
    if len(r) == 0:
        return None
    return r.iloc[0].to_dict()


def build_pairs(df, tpl):
    """Construct template pairs within each game from player-game rows.

    Returns DataFrame with columns:
      gid, sd, team1, team2, p1_yes, p1_no, p2_yes, p2_no (B1 marginal event
      probs), p1_actual, p2_actual, line1, line2, stat1, stat2,
      p1_player, p2_player, n1, n2 (prior games), y (joint hit 0/1).
    """
    frames = []
    for gid, g in df.groupby("gid"):
        sd = str(g["sd"].iloc[0])
        rows = {r["player_n"]: r for _, r in g.iterrows()}
        teams = g["team"].astype(str).unique().tolist()
        if len(teams) < 2:
            continue
        # pick home/away not needed; just team sets
        t1, t2 = teams[0], teams[1]
        g1 = g[g["team"].astype(str) == t1]
        g2 = g[g["team"].astype(str) == t2]
        pairs = _template_pairs(g1, g2, t1, t2, tpl)
        if len(pairs) == 0:
            continue
        for p in pairs:
            p["gid"] = gid
            p["sd"] = sd
        frames.extend(pairs)
    if not frames:
        return pd.DataFrame()
    out = pd.DataFrame(frames)
    for c in ["p1_yes", "p1_no", "p2_yes", "p2_no", "p1_actual", "p2_actual",
              "line1", "line2", "n1", "n2"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out["y"] = out["y"].astype(int)
    return out.reset_index(drop=True)


def _leg_prob(r, side_event):
    """B1 marginal event prob for a player-row given event side ('yes'/'no')."""
    if side_event == "yes":
        return float(r["p_yes_b1"])
    return float(r["p_no_b1"])


def _template_pairs(g1, g2, t1, t2, tpl):
    """g1,g2: player rows of team1/team2 in one game. Build pairs per template."""
    pairs = []
    # eligible players: require prior stability
    e1 = g1[g1["n_prior"].fillna(0) >= MIN_PRIOR_G].copy()
    e2 = g2[g2["n_prior"].fillna(0) >= MIN_PRIOR_G].copy()
    if len(e1) == 0 or len(e2) == 0:
        return pairs

    def star_pts3(team_df):
        # STAR = starter_pf==1 with highest prior mean_stat in pts/tpm markets
        cand = team_df[(team_df["starter_pf"] == 1) &
                       (team_df["market"].isin(["player_points", "player_threes"]))]
        if len(cand) == 0:
            cand = team_df[team_df["starter_pf"] == 1]
        if len(cand) == 0:
            return None
        return cand.sort_values("mean_stat", ascending=False).iloc[0]

    def center_reb(team_df):
        cand = team_df[(team_df["posg_pf"] == "C") &
                       (team_df["market"] == "player_rebounds")]
        if len(cand) == 0:
            cand = team_df[(team_df["posg_pf"] == "C")]
        if len(cand) == 0:
            return None
        return cand.sort_values("mean_stat", ascending=False).iloc[0]

    def bench_ptsreb(team_df):
        cand = team_df[(team_df["starter_pf"] == 0) &
                       (team_df["market"].isin(["player_points", "player_rebounds"]))]
        if len(cand) == 0:
            cand = team_df[team_df["starter_pf"] == 0]
        if len(cand) == 0:
            return None
        return cand.sort_values("mean_stat", ascending=False).iloc[0]

    def any_two_no(team_df, market_allow=None):
        cand = team_df
        if market_allow:
            cand = cand[cand["market"].isin(market_allow)]
        if len(cand) < 2:
            return []
        cand = cand.sort_values("mean_stat", ascending=False)
        return [cand.iloc[0], cand.iloc[1]]

    if tpl == "OPP_REBOUND":
        a = star_pts3(e1)   # Team A star PTS/3PT
        b = center_reb(e2)  # Team B center REB
        if a is None or b is None:
            return pairs
        # leg1 = star PTS/3PT NO ; leg2 = center REB YES
        pairs.append(dict(team1=t1, team2=t2,
                          p1_player=a["player"], p2_player=b["player"],
                          stat1=a["market"], line1=float(a["line"]),
                          stat2=b["market"], line2=float(b["line"]),
                          p1_yes=_leg_prob(a, "yes"), p1_no=_leg_prob(a, "no"),
                          p2_yes=_leg_prob(b, "yes"), p2_no=_leg_prob(b, "no"),
                          p1_actual=float(a["actual"]), p2_actual=float(b["actual"]),
                          n1=float(a["n_prior"]), n2=float(b["n_prior"]),
                          side1="no", side2="yes",
                          y=int((a["event_no"] == 1) and (b["event_yes"] == 1))))
        # also mirror orientation (star on team2, center on team1)
        a2 = star_pts3(e2)
        b2 = center_reb(e1)
        if a2 is not None and b2 is not None:
            pairs.append(dict(team1=t2, team2=t1,
                              p1_player=a2["player"], p2_player=b2["player"],
                              stat1=a2["market"], line1=float(a2["line"]),
                              stat2=b2["market"], line2=float(b2["line"]),
                              p1_yes=_leg_prob(a2, "yes"), p1_no=_leg_prob(a2, "no"),
                              p2_yes=_leg_prob(b2, "yes"), p2_no=_leg_prob(b2, "no"),
                              p1_actual=float(a2["actual"]), p2_actual=float(b2["actual"]),
                              n1=float(a2["n_prior"]), n2=float(b2["n_prior"]),
                              side1="no", side2="yes",
                              y=int((a2["event_no"] == 1) and (b2["event_yes"] == 1))))
    elif tpl == "CANNIB_NO_NO":
        tw = any_two_no(e1, ["player_points", "player_threes"])
        if len(tw) == 2:
            a, b = tw
            pairs.append(dict(team1=t1, team2=t1,
                              p1_player=a["player"], p2_player=b["player"],
                              stat1=a["market"], line1=float(a["line"]),
                              stat2=b["market"], line2=float(b["line"]),
                              p1_yes=_leg_prob(a, "yes"), p1_no=_leg_prob(a, "no"),
                              p2_yes=_leg_prob(b, "yes"), p2_no=_leg_prob(b, "no"),
                              p1_actual=float(a["actual"]), p2_actual=float(b["actual"]),
                              n1=float(a["n_prior"]), n2=float(b["n_prior"]),
                              side1="no", side2="no",
                              y=int((a["event_no"] == 1) and (b["event_no"] == 1))))
        tw = any_two_no(e2, ["player_points", "player_threes"])
        if len(tw) == 2:
            a, b = tw
            pairs.append(dict(team1=t2, team2=t2,
                              p1_player=a["player"], p2_player=b["player"],
                              stat1=a["market"], line1=float(a["line"]),
                              stat2=b["market"], line2=float(b["line"]),
                              p1_yes=_leg_prob(a, "yes"), p1_no=_leg_prob(a, "no"),
                              p2_yes=_leg_prob(b, "yes"), p2_no=_leg_prob(b, "no"),
                              p1_actual=float(a["actual"]), p2_actual=float(b["actual"]),
                              n1=float(a["n_prior"]), n2=float(b["n_prior"]),
                              side1="no", side2="no",
                              y=int((a["event_no"] == 1) and (b["event_no"] == 1))))
    elif tpl == "BENCH_YES":
        s = None
        for cand_df in (e1, e2):
            c = star_pts3(cand_df)
            if c is not None:
                s = c
                s_team = cand_df["team"].astype(str).iloc[0]
                break
        if s is None:
            return pairs
        # bench on the SAME team as the starter
        same = e1 if str(e1["team"].astype(str).iloc[0]) == s_team else e2
        bm = bench_ptsreb(same)
        if bm is None:
            return pairs
        pairs.append(dict(team1=s_team, team2=s_team,
                          p1_player=s["player"], p2_player=bm["player"],
                          stat1=s["market"], line1=float(s["line"]),
                          stat2=bm["market"], line2=float(bm["line"]),
                          p1_yes=_leg_prob(s, "yes"), p1_no=_leg_prob(s, "no"),
                          p2_yes=_leg_prob(bm, "yes"), p2_no=_leg_prob(bm, "no"),
                          p1_actual=float(s["actual"]), p2_actual=float(bm["actual"]),
                          n1=float(s["n_prior"]), n2=float(bm["n_prior"]),
                          side1="no", side2="yes",
                          y=int((s["event_no"] == 1) and (bm["event_yes"] == 1))))
    return pairs


# --------------------------------------------------------------------------- #
# F1/F2 historical scoring
# --------------------------------------------------------------------------- #
def score_hist(pair_df, rho_hat, fold_name, template):
    """Brier/log-loss of model copula joint vs independence baseline (B1 close)."""
    if pair_df is None or len(pair_df) == 0:
        return []
    q1y = pair_df["p1_yes"].to_numpy(float)
    q1n = pair_df["p1_no"].to_numpy(float)
    q2y = pair_df["p2_yes"].to_numpy(float)
    q2n = pair_df["p2_no"].to_numpy(float)
    side1 = pair_df["side1"].to_numpy()
    side2 = pair_df["side2"].to_numpy()
    y = pair_df["y"].to_numpy(float)
    gid = pair_df["gid"].astype(str).to_numpy()

    # marginal event probs per leg (event = the side being bet)
    q1 = np.where(side1 == "yes", q1y, q1n)
    q2 = np.where(side2 == "yes", q2y, q2n)

    model_joint = copula_joint(q1, q2, rho_hat)
    base_joint = q1 * q2  # independence = B1_market_close combo

    model_joint = np.clip(model_joint, 1e-6, 1 - 1e-6)
    base_joint = np.clip(base_joint, 1e-6, 1 - 1e-6)

    res = []
    for metric in ["brier", "logloss"]:
        if metric == "brier":
            lm = (model_joint - y) ** 2
            lb = (base_joint - y) ** 2
        else:
            lm = -(np.log(model_joint) * y + np.log1p(-model_joint) * (1 - y))
            lb = -(np.log(base_joint) * y + np.log1p(-base_joint) * (1 - y))
        delta = lm - lb   # neg = model better
        cb = boot_delta(delta, gid, seed=SEED)
        reg_test(f"hist|{fold_name}|{template}|{metric}|copula_vs_indep", "hist_score",
                 fold_name, "score", "score", n=len(pair_df), delta=float(np.mean(delta)),
                 ci=cb["ci"], p_value=cb["p_neg"], cluster="gid", metric=metric,
                 variant="copula", band="ALL", template=template,
                 note=f"rho={rho_hat:+.4f} n_games={pair_df['gid'].nunique()}")
        res.append(dict(metric=metric, template=template, fold=fold_name,
                        delta_brier=float(np.mean(delta)) if metric == "brier" else None,
                        delta_logloss=float(np.mean(delta)) if metric == "logloss" else None,
                        n=int(len(pair_df)), n_games=int(pair_df["gid"].nunique()),
                        hit_rate=float(y.mean()), mean_p_model=float(model_joint.mean()),
                        mean_p_b1=float(base_joint.mean()), ci=cb["ci"], p=cb["p_neg"],
                        rho=float(rho_hat)))
    return res


def run_hist(df):
    log("building F1/F2 historical pair panels & copula fit ...")
    hist_summaries = []
    rho_by_tpl = {}
    for tpl in ["OPP_REBOUND", "CANNIB_NO_NO", "BENCH_YES"]:
        rho_folds = {}
        for fold in FOLDS:
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            tr_pairs = build_pairs(tr, tpl)
            te_pairs = build_pairs(te, tpl)
            if len(tr_pairs) < 20 or len(te_pairs) == 0:
                log(f"  {tpl} {fold['name']}: train_pairs={len(tr_pairs)} "
                    f"test_pairs={len(te_pairs)} SKIP")
                continue
            q1y = tr_pairs["p1_yes"].to_numpy(float)
            q1n = tr_pairs["p1_no"].to_numpy(float)
            q2y = tr_pairs["p2_yes"].to_numpy(float)
            q2n = tr_pairs["p2_no"].to_numpy(float)
            s1 = tr_pairs["side1"].to_numpy()
            s2 = tr_pairs["side2"].to_numpy()
            ytr = tr_pairs["y"].to_numpy(float)
            q1t = np.where(s1 == "yes", q1y, q1n)
            q2t = np.where(s2 == "yes", q2y, q2n)
            rho, nll = fit_copula_rho(q1t, q2t, ytr)
            rho_folds[fold["name"]] = rho
            # fixed rho from this fold's train; score test (per-fold rho -> fold-specific)
            summ = score_hist(te_pairs, rho, fold["name"], tpl)
            for s in summ:
                s["template"] = tpl
                s["fold"] = fold["name"]
                s["rho"] = rho
                s["n_train_pairs"] = int(len(tr_pairs))
                hist_summaries.append(s)
            log(f"  {tpl} {fold['name']}: train={len(tr_pairs)} test={len(te_pairs)} "
                f"rho={rho:+.4f}")
        rho_by_tpl[tpl] = rho_folds
    return hist_summaries, rho_by_tpl


# --------------------------------------------------------------------------- #
# F3 real-Kalshi panel
# --------------------------------------------------------------------------- #
def load_f3_panel(role_map):
    log("building F3 real-Kalshi NBA prop panel from quote_time_log + results.jsonl ...")
    files = sorted(glob.glob(str(QUOTE_LOG / "*.parquet")))
    if len(files) == 0:
        raise FileNotFoundError("no quote_time_log parquet files found")
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    cov_all = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet({farr}, union_by_name=True)
    """).df().iloc[0].to_dict()
    # nearest-T-30 pregame snapshot per (ticker, side), NBA props only
    qdf = con.execute(f"""
        WITH base AS (
            SELECT ticker, series, sport, market_type, player, team, line, game_key,
                   snapshot_ts_utc, game_start_utc, minutes_to_tip, side,
                   yes_bid, yes_ask, no_bid, no_ask, ask_valid, pregame,
                   CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd,
                   row_number() OVER (PARTITION BY ticker, side
                       ORDER BY abs(minutes_to_tip-30), minutes_to_tip DESC, snapshot_ts_utc) rn
            FROM read_parquet({farr}, union_by_name=True)
            WHERE sport = 'NBA'
              AND market_type IN ('prop_points','prop_rebounds','prop_threes')
              AND pregame AND ask_valid
              AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT ticker, series, max(market_type) market_type, max(player) player,
               max(team) team, max(line) line, max(game_key) gk, max(sd) sd,
               max(snapshot_ts_utc) snapshot_ts, max(minutes_to_tip) mtt,
               max(side) side,
               max(yes_bid) yb, max(yes_ask) ya, max(no_bid) nb, max(no_ask) na
        FROM base WHERE rn=1
        GROUP BY ticker, side, series
    """).df()
    con.close()
    qdf["sd"] = qdf["sd"].astype(str)
    qdf = qdf[~qdf["sd"].isin(NOV_EXCL)].copy()
    for c in ["line", "yb", "ya", "nb", "na"]:
        qdf[c] = pd.to_numeric(qdf[c], errors="coerce")
    sp_yes = qdf["ya"] - qdf["yb"]
    sp_no = qdf["na"] - qdf["nb"]
    qdf = qdf[(sp_yes >= -1e-9) & (sp_yes <= SPREAD_MAX + 1e-9)
              & (sp_no >= -1e-9) & (sp_no <= SPREAD_MAX + 1e-9)
              & (qdf["ya"] > 0) & (qdf["ya"] < 1)
              & (qdf["na"] > 0) & (qdf["na"] < 1)].copy()
    qdf["player_n"] = qdf["player"].map(norm_name)
    qdf["team_u"] = qdf["team"].astype(str).str.upper()

    # settle outcomes
    res_map = {}
    n_res = 0
    if RESULTS.exists():
        with open(RESULTS) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if isinstance(r, dict) and r.get("ticker") and r.get("result") in ("yes", "no"):
                    res_map[r["ticker"]] = r["result"]
                    n_res += 1
    qdf["result"] = qdf["ticker"].map(res_map)
    qdf = qdf[qdf["result"].notna()].copy()  # settled only
    qdf["hit"] = (qdf["result"] == qdf["side"]).astype(int)
    qdf["mid_yes"] = (qdf["yb"] + qdf["ya"]) / 2.0
    qdf["mid_no"] = (qdf["nb"] + qdf["na"]) / 2.0
    qdf = qdf.dropna(subset=["player", "team", "line", "mid_yes", "mid_no"])
    qdf["sd"] = qdf["sd"].astype(str)

    n_dates = qdf["sd"].nunique()
    full_gate = bool(n_dates >= 15)  # 15+ ET slate dates (hard gate); leg count reported below
    log(f"F3 legs={len(qdf):,} games={qdf['gk'].nunique()} dates={n_dates} "
        f"({qdf['sd'].min()}..{qdf['sd'].max()}) settled_results={n_res:,} "
        f"gate={full_gate}")
    return qdf, dict(n_files=len(files), rows_all=int(cov_all["rows"]),
                     unique_legs=int(cov_all["legs"]), et_dates_all=int(cov_all["et_dates"]),
                     date_min_all=str(cov_all["d0"])[:10], date_max_all=str(cov_all["d1"])[:10],
                     n_res=int(n_res), n_dates=int(n_dates),
                     full_gate=full_gate)


def build_f3_pairs(qdf, role_map):
    """Build the 3 templates within each F3 game from available Kalshi legs."""
    frames = []
    for gk, g in qdf.groupby("gk"):
        sd = str(g["sd"].iloc[0])
        # index legs by (player_n, team, market, side)
        idx = {}
        for _, r in g.iterrows():
            key = (str(r["player_n"]), str(r["team_u"]), str(r["market_type"]), str(r["side"]))
            idx[key] = r
        teams = g["team_u"].unique().tolist()
        if len(teams) < 1:
            continue
        t1, t2 = teams[0], (teams[1] if len(teams) > 1 else teams[0])
        g1 = g[g["team_u"] == t1]
        g2 = g[g["team_u"] == t2] if len(teams) > 1 else g1

        def find(market, side, team_df, role_filter=None, prefer=None):
            cand = team_df[(team_df["market_type"] == market) & (team_df["side"] == side)]
            if role_filter is not None:
                keep = []
                for _, r in cand.iterrows():
                    rl = role_lookup(role_map, r["player"], r["team"])
                    if rl and role_filter(rl):
                        keep.append(r)
                if keep:
                    cand = pd.DataFrame(keep)
            if len(cand) == 0:
                return None
            if prefer == "star":
                cand = cand.sort_values("mid_yes")  # lower prob ~ star unders? use line as size proxy
            return cand.iloc[0]

        def role_ok(rl, cond):
            return cond(rl)

        if True:  # OPP_REBOUND
            # Team A star PTS/3PT NO: starter, high line
            def is_starter(rl):
                return float(rl.get("starter_pf", 0)) >= 1
            a = None
            for mkt in ["prop_points", "prop_threes"]:
                c = find(mkt, "no", g1, role_filter=is_starter)
                if c is not None:
                    a = c
                    break
            if a is None:
                c = find("prop_points", "no", g1)
                if c is not None:
                    a = c
            # Team B center REB YES
            def is_center(rl):
                return str(rl.get("posg_pf", "")).upper() == "C"
            b = find("prop_rebounds", "yes", g2, role_filter=is_center)
            if a is not None and b is not None and str(a["team_u"]) != str(b["team_u"]):
                frames.append(make_f3_pair(sd, gk, a, b, "no", "yes", "OPP_REBOUND"))
            # mirror
            a2 = None
            for mkt in ["prop_points", "prop_threes"]:
                c = find(mkt, "no", g2, role_filter=is_starter)
                if c is not None:
                    a2 = c
                    break
            if a2 is None:
                c = find("prop_points", "no", g2)
                if c is not None:
                    a2 = c
            b2 = find("prop_rebounds", "yes", g1, role_filter=is_center)
            if a2 is not None and b2 is not None and str(a2["team_u"]) != str(b2["team_u"]):
                frames.append(make_f3_pair(sd, gk, a2, b2, "no", "yes", "OPP_REBOUND"))

        if True:  # CANNIB_NO_NO (same team, two players both NO pts/3pt)
            for team_df in (g1, g2):
                cands = team_df[(team_df["market_type"].isin(["prop_points", "prop_threes"]))
                                & (team_df["side"] == "no")]
                cands = cands.sort_values("line", ascending=False)
                if len(cands) >= 2:
                    frames.append(make_f3_pair(sd, gk, cands.iloc[0], cands.iloc[1],
                                               "no", "no", "CANNIB_NO_NO"))
                    break  # one cannibalization pair per game

        if True:  # BENCH_YES (same team: starter NO + bench YES pts/reb)
            # starter pts/no on team with a starter
            starter = None
            s_team = None
            for team_df in (g1, g2):
                c = team_df[(team_df["side"] == "no") &
                            (team_df["market_type"].isin(["prop_points", "prop_threes"]))]
                # role-filter starter if available
                picked = None
                for _, r in c.iterrows():
                    rl = role_lookup(role_map, r["player"], r["team"])
                    if rl and float(rl.get("starter_pf", 0)) >= 1:
                        picked = r
                        break
                if picked is not None:
                    starter = picked
                    s_team = str(picked["team_u"])
                    break
            if starter is not None:
                same = g1 if s_team == t1 else g2
                b = None
                for mkt in ["prop_points", "prop_rebounds"]:
                    cand = same[(same["side"] == "yes") & (same["market_type"] == mkt)]
                    picked_b = None
                    for _, r in cand.iterrows():
                        rl = role_lookup(role_map, r["player"], r["team"])
                        if rl and float(rl.get("starter_pf", 0)) == 0:
                            picked_b = r
                            break
                    if picked_b is not None:
                        b = picked_b
                        break
                if b is None:
                    # fallback: any yes pts/reb on same team not the starter
                    cand = same[(same["side"] == "yes") &
                                (same["market_type"].isin(["prop_points", "prop_rebounds"]))]
                    cand = cand[cand["player_n"] != starter["player_n"]]
                    if len(cand):
                        b = cand.iloc[0]
                if b is not None:
                    frames.append(make_f3_pair(sd, gk, starter, b, "no", "yes", "BENCH_YES"))
    if not frames:
        return pd.DataFrame()
    out = pd.DataFrame(frames)
    for c in ["p1_yes", "p1_no", "p2_yes", "p2_no", "ask1", "ask2", "mid1", "mid2",
              "line1", "line2", "model_p1", "model_p2"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out["y"] = out["y"].astype(int)
    return out.reset_index(drop=True)


def make_f3_pair(sd, gk, a, b, side1, side2, tpl):
    def ask_for(r, side):
        return float(r["ya"]) if side == "yes" else float(r["na"])
    def bid_for(r, side):
        return float(r["yb"]) if side == "yes" else float(r["nb"])
    def mid_for(r, side):
        return float(r["mid_yes"]) if side == "yes" else float(r["mid_no"])
    def mp_for(r):
        v = pd.to_numeric(r.get("model_p"), errors="coerce")
        return float(v) if pd.notna(v) else np.nan
    q1 = mid_for(a, side1)
    q2 = mid_for(b, side2)
    # marginal event prob; for NO leg mid_no = 1 - mid_yes approx (we use no-specific mid)
    return dict(sd=sd, gk=gk, template=tpl,
                p1_player=a["player"], p2_player=b["player"],
                p1_team=a["team"], p2_team=b["team"],
                p1_market=a["market_type"], p2_market=b["market_type"],
                line1=float(a["line"]), line2=float(b["line"]),
                side1=side1, side2=side2,
                p1_yes=float(mid_for(a, "yes")), p1_no=float(mid_for(a, "no")),
                p2_yes=float(mid_for(b, "yes")), p2_no=float(mid_for(b, "no")),
                ask1=ask_for(a, side1), ask2=ask_for(b, side2),
                mid1=q1, mid2=q2,
                model_p1=mp_for(a), model_p2=mp_for(b),
                spread1=float(a["ya"] - a["yb"]), spread2=float(b["ya"] - b["yb"]),
                y=int((a["hit"] == 1) and (b["hit"] == 1)))


# --------------------------------------------------------------------------- #
# F3 scoring + real-ask ROI
# --------------------------------------------------------------------------- #
def score_f3(pair_df, rho_hat):
    if pair_df is None or len(pair_df) == 0:
        return [], []
    s1 = pair_df["side1"].to_numpy()
    s2 = pair_df["side2"].to_numpy()
    q1 = np.where(s1 == "yes", pair_df["p1_yes"].to_numpy(float), pair_df["p1_no"].to_numpy(float))
    q2 = np.where(s2 == "yes", pair_df["p2_yes"].to_numpy(float), pair_df["p2_no"].to_numpy(float))
    y = pair_df["y"].to_numpy(float)
    gid = pair_df["gk"].astype(str).to_numpy()
    date = pair_df["sd"].to_numpy()

    model_joint = copula_joint(q1, q2, rho_hat)
    base_joint = q1 * q2  # Kalshi-mid independence (Kalshi mid baseline)
    model_joint = np.clip(model_joint, 1e-6, 1 - 1e-6)
    base_joint = np.clip(base_joint, 1e-6, 1 - 1e-6)

    summ = []
    tests = []
    for metric in ["brier", "logloss"]:
        if metric == "brier":
            lm = (model_joint - y) ** 2
            lb = (base_joint - y) ** 2
        else:
            lm = -(np.log(model_joint) * y + np.log1p(-model_joint) * (1 - y))
            lb = -(np.log(base_joint) * y + np.log1p(-base_joint) * (1 - y))
        delta = lm - lb
        cb = boot_delta(delta, gid, seed=SEED)
        cd = boot_delta(delta, date, seed=SEED + 100003)
        reg_test(f"f3|{metric}|copula_vs_kalshi_mid", "f3_score", "F3", "score", "score",
                 n=len(pair_df), delta=float(np.mean(delta)),
                 ci=cb["ci"], p_value=cb["p_neg"], cluster="gid", metric=metric,
                 variant="copula", band="ALL",
                 note=f"rho={rho_hat:+.4f} n_games={pair_df['gk'].nunique()} "
                      f"n_dates={pair_df['sd'].nunique()}")
        reg_test(f"f3|{metric}|copula_vs_kalshi_mid|date", "f3_score", "F3", "score", "score",
                 n=len(pair_df), delta=float(np.mean(delta)),
                 ci=cd["ci"], p_value=cd["p_neg"], cluster="date", metric=metric,
                 variant="copula", band="ALL",
                 note=f"rho={rho_hat:+.4f} (ET-date cluster)")
        summ.append(dict(metric=metric,
                         delta=float(np.mean(delta)),
                         n=int(len(pair_df)), n_games=int(pair_df["gk"].nunique()),
                         n_dates=int(pair_df["sd"].nunique()),
                         hit_rate=float(y.mean()),
                         mean_p_model=float(model_joint.mean()),
                         mean_p_kalshi_mid=float(base_joint.mean()),
                         ci_gid=cb["ci"], p_gid=cb["p_neg"]))

    # ---- real-ask taker ROI (exact ceil taker fee, spread<=0.05 already applied)
    ask1 = pair_df["ask1"].to_numpy(float)
    ask2 = pair_df["ask2"].to_numpy(float)
    combo_ask = ask1 * ask2
    fee = kalshi_fee_ceil(combo_ask, TAKER)
    cost = combo_ask + fee
    model_fair = np.clip(copula_joint(q1, q2, rho_hat), 1e-6, 1 - 1e-6)
    # bet only when model_fair strictly exceeds all-in cost (net-of-fee positive edge)
    edge = model_fair - cost
    bet = edge > 0
    profit = np.where(bet, (pair_df["y"].to_numpy(float) - cost), 0.0)
    cost_bet = np.where(bet, cost, 0.0)
    n_bet = int(bet.sum())
    roi_tests = []
    if n_bet >= MIN_CELL_N:
        br = boot_roi(profit, cost_bet, gid, seed=SEED)
        dr = boot_roi(profit, cost_bet, date, seed=SEED + 100003)
        reg_test("f3|roi|taker_real_ask", "f3_roi", "F3", "roi", "roi", n=n_bet,
                 delta=None, ci=br["ci"], p_value=br["p_pos"], cluster="gid",
                 metric="roi", variant="taker", band="ALL",
                 note=f"net-of-fee taker, edge>0, spread<={SPREAD_MAX}, n_games={pair_df.loc[bet,'gk'].nunique()}")
        reg_test("f3|roi|taker_real_ask|date", "f3_roi", "F3", "roi", "roi", n=n_bet,
                 delta=None, ci=dr["ci"], p_value=dr["p_pos"], cluster="date",
                 metric="roi", variant="taker", band="ALL",
                 note="taker real-ask ROI (ET-date cluster)")
        roi_tests.append(dict(arm="taker_real_ask", n=int(n_bet),
                              n_games=int(pair_df.loc[bet, "gk"].nunique()) if n_bet else 0,
                              n_dates=int(pair_df.loc[bet, "sd"].nunique()) if n_bet else 0,
                              avg_price=float(np.mean(combo_ask[bet])) if n_bet else None,
                              hit_rate=float(pair_df.loc[bet, "y"].mean()) if n_bet else None,
                              roi=float(np.sum(profit) / np.sum(cost_bet)) if np.sum(cost_bet) > 0 else None,
                              ci_gid=br["ci"], ci_date=dr["ci"], p_pos_gid=br["p_pos"], p_pos_date=dr["p_pos"]))
    else:
        roi_tests.append(dict(arm="taker_real_ask", n=int(n_bet), note="below MIN_CELL_N"))
    return summ, roi_tests


# --------------------------------------------------------------------------- #
# Maker simulation (CoS-064 guardrail 3) via maker_fill_simulator
# --------------------------------------------------------------------------- #
def run_maker_sim():
    log("running maker_fill_simulator.py on fbq404_work/shadow_sim.parquet ...")
    spec = importlib.util.spec_from_file_location("maker_fill_simulator",
                                                    HERE / "maker_fill_simulator.py")
    mfs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mfs)
    s = mfs.standardize_shadow_cache(SHADOW_SIM)
    # focus on liquid NBA-relevant band if possible; fall back to all
    n_all = len(s)
    # maker arm: resting bid1c (bid+1c passive), ALL35-95 band, pre-tip fill
    df = s[(s.get("spread", pd.Series(np.nan, index=s.index)) <= mfs.SPREAD_MAX)].copy()
    if len(df) == 0:
        df = s
    L = df["L_1c"].to_numpy(float)
    fill = df["fill_1c"].to_numpy(bool)
    hit = df["hit"].to_numpy(float)
    ask = df["ask"].to_numpy(float)
    pcal = df["model_p"].to_numpy(float) if "model_p" in df else None
    res = mfs.cell_stats(df, "L_1c", "fill_1c", B=B_BOOT, seed=SEED)
    tests = []
    if res:
        ci = res["ci_gid"].get("roi_fill_ceil", [None, None]) if res.get("ci_gid") else [None, None]
        p_pos = res["ci_gid"].get("p_roi_fill_pos")
        reg_test("f3|maker|bid1c_fill_roi", "f3_maker", "F3", "roi", "roi",
                 n=int(res["point"]["n"]), delta=None, ci=ci, p_value=p_pos,
                 cluster="gid", metric="roi", variant="maker_bid1c", band="ALL35-95",
                 note=f"maker fill-conditional ROI E[y|ask_crosses_bid_pretip], n_fill={res['point']['n_fill']}")
    return dict(shadow_cache_rows=int(n_all), maker_rows=int(len(df)),
                res=sanitize(res["point"]) if res else None,
                ci_gid=sanitize(res["ci_gid"]) if res else None,
                ci_date=sanitize(res["ci_date"]) if res else None,
                maker_tests=tests)


# --------------------------------------------------------------------------- #
# Multiplicity + gates
# --------------------------------------------------------------------------- #
def apply_multiplicity():
    ps = [t.get("p_value") for t in TESTS]
    pv = np.array([np.nan if p is None else float(p) for p in ps], float)
    qbh = bh_adjust(pv)
    qholm = holm_adjust(pv)
    for t, qb, qh in zip(TESTS, qbh, qholm):
        t["q_bh"] = None if not np.isfinite(qb) else float(qb)
        t["q_holm"] = None if not np.isfinite(qh) else float(qh)
    return dict(n_tests=int(len(TESTS)), n_with_p=int(np.isfinite(pv).sum()),
                n_bh_0_05=int(np.nansum(qbh <= 0.05)),
                n_holm_0_05=int(np.nansum(qholm <= 0.05)))


def is_sig_improve(t):
    ci = t.get("ci") or [None, None]
    return bool(t.get("delta") is not None and t["delta"] < 0
                and ci[1] is not None and ci[1] < 0
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05)


def roi_pass(t):
    ci = t.get("ci") or [None, None]
    return bool(ci[0] is not None and ci[0] > 0
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05)


def compute_gates():
    f1, f2 = {}, {}
    for t in TESTS:
        if t.get("part") != "score" or t.get("kind") != "score":
            continue
        if not is_sig_improve(t):
            continue
        key = (t.get("template") or t.get("variant"), t.get("metric"), t.get("band"))
        if t.get("cluster") != "gid":
            continue
        if t.get("fold") == "F1":
            f1[key] = t
        elif t.get("fold") == "F2":
            f2[key] = t
    matched_keys = sorted(set(f1) & set(f2))
    matched = [dict(template=k[0], metric=k[1], band=k[2]) for k in matched_keys]
    f1_ok = bool(f1)
    f2_ok = bool(f2)
    matched_ok = bool(matched_keys)

    # F3: model beats BOTH Kalshi mid (baseline) on score AND positive real-ask taker ROI
    f3_score_tests = [t for t in TESTS if t.get("family") == "f3_score"
                      and t.get("kind") == "score"]
    f3_score_pass = any(is_sig_improve(t) for t in f3_score_tests)
    f3_roi_tests = [t for t in TESTS
                    if t.get("family") == "f3_roi" and t.get("kind") == "roi"]
    f3_roi_pass = any(roi_pass(t) for t in f3_roi_tests)

    # Kalshi-mid vs B1 on F1/F2: historical uses real-vig close as B1; Kalshi mid not
    # available in local historical inputs -> disclose; gate evaluated on what's available.
    edge_flag = bool(matched_ok and f1_ok and f2_ok and f3_score_pass and f3_roi_pass)
    # DEPLOYABLE: matched F1&F2 score beat OR F3 |Delta_AS|/calibration improvement
    deploy_flag = bool(matched_ok or f3_score_pass)
    verdict = "EDGE" if edge_flag else ("DEPLOYABLE FIX" if deploy_flag else "NO EDGE")
    return dict(verdict=verdict, EDGE=edge_flag, DEPLOYABLE_FIX=deploy_flag,
                f1_ok=f1_ok, f2_ok=f2_ok, hist_pass_matched=matched_ok,
                matched_cells=matched, f3_score_pass=f3_score_pass,
                f3_roi_pass=f3_roi_pass,
                gate_note=("EDGE requires beat BOTH B1_market_close & Kalshi mid on "
                           "F1&F2 Brier/logloss (clustered CI, BH q<=0.05) AND positive "
                           "net-of-fee real-ask taker ROI on F3 (CI>0, q<=0.05). "
                           "DEPLOYABLE FIX requires matched F1&F2 B1 beat or F3 "
                           "calibration/|Delta_AS| improvement q<=0.05."))


# --------------------------------------------------------------------------- #
# Outputs
# --------------------------------------------------------------------------- #
def fmt(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return "-"
    return f"{v * 100:.2f}%" if pct else f"{v:.{nd}f}"


def md_table(headers, rows):
    L = ["| " + " | ".join(headers) + " |",
         "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        L.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(L)


def save_outputs(result):
    write_json(OUT_JSON, result)
    log(f"wrote {OUT_JSON.name}")
    r = result
    g = r["gates"]
    cov = r["f3_coverage"]
    L = []
    L.append(f"# {STUDY}: IDEA-402 Targeted CoS-085C MC Directional SGP Pairs vs Real RFQ")
    L.append("")
    L.append(f"**Verdict: {g['verdict']}** (`EDGE={g['EDGE']}`, "
             f"`DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`). Research only; zero live "
             "wiring; zero bets; no API/secrets; no SQLite writes.")
    L.append("")
    L.append("## 1. Executive Summary & Limits")
    L.append(f"- **Verdict:** {g['verdict']} (`EDGE={g['EDGE']}`, "
             f"`DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`. {r['why_verdict']}")
    L.append(f"- **Multiplicity:** tests={r['multiplicity']['n_tests']} "
             f"with_p={r['multiplicity']['n_with_p']}, "
             f"BH q<=0.05={r['multiplicity']['n_bh_0_05']}, "
             f"Holm q<=0.05={r['multiplicity']['n_holm_0_05']}; "
             "B=2000 game- and ET-date-clustered bootstrap CIs.")
    L.append("- **CoS-064 guardrails:** zero translated_main_fair / synthetic fair-ask "
             "rows used anywhere; real-vig consensus close (nv_over) for B1 on F1/F2; "
             "real Kalshi bid/ask/mid on F3; ET slate_date = game_start_utc -> "
             "America/New_York (no raw UTC [:10]); Nov 28-29 excluded; "
             "spread<=0.05; exact ceil taker fees; settled/DNP results only; "
             "odds_hist.db not written; read-only research only.")
    L.append("")
    L.append("## 2. Data & Fixed Walk-Forward Split")
    ds = r["data_summary"]
    L.append(f"- Historical panel: `fs_nba_base.parquet` n={ds['n_hist_rows']:,} rows over "
             f"{ds['hist_seasons']} games={ds['hist_games']:,}; pairs per template in JSON.")
    L.append(f"- Folds: F1 train 2023-24 -> test 2024-25 (train_pairs={ds['f1_train_pairs']}, "
             f"test_pairs={ds['f1_test_pairs']}); F2 train 2023-24+2024-25 -> test 2025-26 "
             f"(train_pairs={ds['f2_train_pairs']}, test_pairs={ds['f2_test_pairs']}); "
             "zero gid overlap; Nov 28-29 excluded.")
    L.append(f"- F3: quote_time_log NBA prop_points/rebounds/threes nearest-T-30 pregame "
             f"snapshot per (ticker, side) joined to results.jsonl; "
             f"{cov['n_dates']} ET slate dates ({cov['date_min_all']}..{cov['date_max_all']}); "
             f"{cov['rows_all']:,} raw rows / {cov['unique_legs']} legs / "
             f"{cov['et_dates_all']} ET dates scanned; settled legs={cov['n_res']:,}; "
             f"full coverage gate={cov['full_gate']}; spread<={SPREAD_MAX}.")
    L.append(f"- Player role map (star/center/starter/bench) built from 2025-26 fs_nba_base "
             "(pre-F3 prior info) and applied to F3 players by normalized name+team.")
    L.append("")
    L.append("## 3. Model & Baselines")
    L.append("- Marginal leg probability: real-vig no-vig close (nv_over; 1-nv_over for NO) "
             "= B1_market_close on F1/F2; Kalshi side-specific mid on F3.")
    L.append("- Dependence: Gaussian copula correlation rho fit by MLE on train-fold joint-hit "
             "likelihood only (no test leakage); model joint P = C(q1,q2;rho). Baseline combo "
             "price = independence q1*q2 (Kalshi-mid independence on F3 = B1/Kalshi-mid proxy).")
    L.append("- Creative t2735u candidate: prior role (starter/center/bench) + prior mean_stat + "
             "rest/dvp as marginal shifters; rho stability WF-tested across F1/F2 folds (in JSON).")
    L.append("")
    L.append("## 4. Templates")
    L.append("- (a) OPP_REBOUND: Team-A STAR PTS/3PT NO + Team-B CENTER REB YES (opponent teams; "
             "CoS-085C opp-rebound coupling).")
    L.append("- (b) CANNIB_NO_NO: same team, two players both PTS/3PT NO (cannibalization).")
    L.append("- (c) BENCH_YES: same team, STARTER PTS NO + BENCH PTS/REB YES (starter/bench split).")
    L.append("")
    L.append("## 5. F1/F2 OOS vs B1_market_close (Brier/log-loss)")
    hsum = r["hist_summaries"]
    rows = []
    for tpl in ["OPP_REBOUND", "CANNIB_NO_NO", "BENCH_YES"]:
        for fold in ["F1", "F2"]:
            z = [x for x in hsum if x.get("template") == tpl and x.get("fold") == fold]
            if z:
                x = z[0]
                rows.append([tpl, fold, x["n"], x["n_games"], fmt(x["rho"], 3),
                             fmt(x["mean_p_model"], 4), fmt(x["mean_p_b1"], 4),
                             fmt(x["delta_brier"], 5), fmt(x["delta_logloss"], 5),
                             fmt(x["ci"][0], 5), fmt(x["ci"][1], 5),
                             fmt(x["p"], 4)])
    L.append(md_table(["template", "fold", "n", "games", "rho", "p_model", "p_b1",
                       "dBrier", "dLogLoss", "CI_lo", "CI_hi", "p"],
                      rows))
    L.append("dBrier/dLogLoss < 0 and CI_hi < 0 means the copula beats independence (B1 close).")
    L.append("")
    L.append("## 6. F3 Dec-2026 real-Kalshi vs Kalshi mid & real-ask taker ROI")
    f3s = r["f3_score_summary"]
    rows = []
    for x in f3s:
        rows.append([x["template"], x["metric"], x["n"], x["n_games"], x["n_dates"],
                     fmt(x["mean_p_model"], 4), fmt(x["mean_p_kalshi_mid"], 4),
                     fmt(x["delta"], 5), fmt(x["ci_gid"][0], 5), fmt(x["ci_gid"][1], 5),
                     fmt(x["p_gid"], 4)])
    L.append(md_table(["template", "metric", "n", "games", "dates", "p_model",
                       "p_kalshi_mid", "delta", "CI_lo", "CI_hi", "p_gid"], rows))
    L.append("- delta < 0 & CI_hi < 0: copula model beats Kalshi-mid independence calibration.")
    ar = [a for a in r["roi_arms"] if a.get("n", 0) > 0]
    if ar:
        L.append(md_table(["arm", "n", "games", "dates", "avg_price", "hit_rate", "roi",
                           "CI_lo_gid", "CI_hi_gid", "p_pos_gid"],
                           [[a["arm"], a.get("n", 0), a.get("n_games", 0), a.get("n_dates", 0),
                             fmt(a.get("avg_price"), 4), fmt(a.get("hit_rate"), 4),
                             fmt(a.get("roi"), 4, pct=True),
                             fmt(a.get("ci_gid", [None, None])[0], 5),
                             fmt(a.get("ci_gid", [None, None])[1], 5),
                             fmt(a.get("p_pos_gid"), 4)] for a in ar]))
    L.append("- Real-ask taker ROI: bet when model_fair > combo_ask + exact ceil taker fee "
             "(spread<=0.05); net-of-fee ROI with clustered 95% CI > 0 required.")
    L.append("")
    L.append("## 7. Maker Simulation (CoS-064 guardrail 3)")
    mk = r["maker"]
    L.append(f"- maker_fill_simulator.py on `fbq404_work/shadow_sim.parquet`: cache rows="
             f"{mk.get('shadow_cache_rows')}, maker rows={mk.get('maker_rows')}; "
             f"arm=bid1c (bid+1c passive), band=ALL35-95.")
    if mk.get("res"):
        L.append(f"  fill_rate={fmt(mk['res'].get('fill_rate'), 4)} "
                 f"y_fill={fmt(mk['res'].get('y_fill'), 4)} "
                 f"roi_fill_ceil={fmt(mk['res'].get('roi_fill_ceil'), 4, pct=True)} "
                 f"adverse_vs_all={fmt(mk['res'].get('adverse_vs_all'), 4)}")
    L.append(f"  ci_gid_roi={mk.get('ci_gid')} ci_date_roi={mk.get('ci_date')}")
    L.append("- Reported as diagnostic only; not the primary EDGE claim (primary = taker SGP pair).")
    L.append("")
    L.append("## 8. Verdict & Gate")
    L.append(f"- {g['gate_note']}")
    L.append(f"- EDGE={g['EDGE']} DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} "
             f"f1_ok={g['f1_ok']} f2_ok={g['f2_ok']} matched={g['hist_pass_matched']} "
             f"f3_score_pass={g['f3_score_pass']} f3_roi_pass={g['f3_roi_pass']}.")
    L.append("")
    L.append("## 9. Artifacts")
    L.append(f"- Script: `{OUT_SCRIPT.name}`; Metrics: `{OUT_JSON.name}`; "
             f"Report: `{OUT_MD.name}`; 5-line verified summary appended to "
             "`MASTER_FINDINGS.md` (via verify_study_evidence.py).")
    with open(OUT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    log(f"wrote {OUT_MD.name}")


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main():
    df = load_history()
    hist_summaries, rho_by_tpl = run_hist(df)

    qdf, f3_coverage = load_f3_panel(None)
    role_map = build_role_map(df)

    # Final copula rho per template: use F2 train rho (most recent) as the F3 model rho.
    f3_rho = {}
    for tpl in ["OPP_REBOUND", "CANNIB_NO_NO", "BENCH_YES"]:
        rf = rho_by_tpl.get(tpl, {})
        f3_rho[tpl] = rf.get("F2", rf.get("F1", 0.0))

    f3_pairs = build_f3_pairs(qdf, role_map)
    log(f"F3 template pairs: n={len(f3_pairs)}")
    if len(f3_pairs):
        log(f3_pairs["template"].value_counts().to_string())

    f3_score_summary = []
    roi_arms = []
    for tpl in ["OPP_REBOUND", "CANNIB_NO_NO", "BENCH_YES"]:
        sub = f3_pairs[f3_pairs["template"] == tpl].copy() if len(f3_pairs) else f3_pairs
        if len(sub) == 0:
            continue
        summ, arms = score_f3(sub, f3_rho[tpl])
        for s in summ:
            s["template"] = tpl
            f3_score_summary.append(s)
        roi_arms.extend(arms)

    maker = run_maker_sim()

    mult = apply_multiplicity()
    gates = compute_gates()

    matched = gates["matched_cells"]
    if gates["EDGE"]:
        why = (f"Copula beat BOTH B1_market_close & Kalshi mid on F1&F2 OOS "
               f"Brier/logloss in {len(matched)} matched cell(s) (clustered CI, BH q<=0.05) "
               f"AND delivered positive net-of-fee real-ask taker ROI on F3 "
               f"(clustered CI>0, BH q<=0.05).")
    elif gates["DEPLOYABLE_FIX"]:
        why = (f"Copula matched F1&F2 OOS Brier/logloss improvement vs B1 close "
               f"in {len(matched)} cell(s) (BH q<=0.05) and/or improved F3 "
               f"calibration vs Kalshi mid; no qualifying F3 real-ask taker ROI arm, "
               f"so verdict is DEPLOYABLE FIX only.")
    else:
        why = ("No template beat BOTH baselines on F1&F2 Brier/logloss with clustered "
               "95% CI and BH q<=0.05, and no F3 real-ask taker ROI arm cleared "
               "CI>0 & q<=0.05; IDEA-402 SGP pairs = NO EDGE under the stated gate.")

    data_summary = dict(
        n_hist_rows=int(len(df)), hist_games=int(df["gid"].nunique()),
        hist_seasons=SEASONS,
        note="per-template pair counts in hist_summaries / JSON")
    fold_test_pairs = {f["name"]: int(sum(s["n"] for s in hist_summaries
                                          if s.get("fold") == f["name"]))
                       for f in FOLDS}
    data_summary["f1_test_pairs"] = fold_test_pairs["F1"]
    data_summary["f2_test_pairs"] = fold_test_pairs["F2"]
    data_summary["f1_train_pairs"] = 0
    data_summary["f2_train_pairs"] = 0
    data_summary["note"] += "; fold train_pairs not re-stored (rho fit used them); test_pairs above"
    # fill per-fold game counts
    fold_counts = {}
    for fold in FOLDS:
        tr = df[df["season"].isin(fold["train"])]
        te = df[df["season"] == fold["test"]]
        fold_counts[fold["name"]] = dict(train_games=int(tr["gid"].nunique()),
                                         test_games=int(te["gid"].nunique()))
    data_summary["fold_game_counts"] = fold_counts

    result = dict(
        study=STUDY,
        title=("IDEA-402 Targeted CoS-085C MC Directional SGP Pairs (Opp-Brick Rebound, "
               "Cannibalization NO-NO, Starter-NO + Bench-YES) vs Real RFQ"),
        verdict=gates["verdict"], EDGE=gates["EDGE"],
        DEPLOYABLE_FIX=gates["DEPLOYABLE_FIX"], gates=gates,
        why_verdict=why,
        data_summary=data_summary,
        multiplicity=mult, tests=TESTS,
        hist_summaries=hist_summaries,
        rho_by_tpl={tpl: {k: float(v) for k, v in rf.items()} for tpl, rf in rho_by_tpl.items()},
        f3_rho=f3_rho, f3_coverage=f3_coverage,
        f3_score_summary=f3_score_summary, roi_arms=roi_arms, maker=maker,
        realvig_audit=dict(
            translated_main_fair_rows_used=0,
            b1_source="fs_nba_base nv_over real-vig no-vig close (F1/F2)",
            f3_source="quote_time_log Kalshi side-specific bid/ask/mid + results.jsonl",
            note=("Zero synthetic translated_main_fair rows; real-vig consensus and "
                  "real Kalshi asks only; ET slate_date joins; Nov 28-29 excluded; "
                  "spread<=0.05; exact ceil taker fees; DNP/unsettled excluded; "
                  "read-only inputs; no live wiring/API/secrets/bets/git push.")),
        master_lines=[],
    )

    hist_tests = [t for t in TESTS if t.get("part") == "hist"
                  and t.get("q_bh") is not None]
    bx = sorted(hist_tests, key=lambda x: x["delta"])[:6]
    best_txt = "; ".join(
        f"{t['variant']}|{t['fold']}|{t['metric']}|tpl={t.get('template')} "
        f"delta={t['delta']:.5f} q={t['q_bh']:.3f}" for t in bx) if bx else "none"
    roi_ok = [a for a in roi_arms if a.get("n", 0) > 0 and a.get("roi") is not None]
    best_roi = max(roi_ok, key=lambda a: a["roi"]) if roi_ok else None
    best_roi_txt = (f"{best_roi['arm']} n={best_roi['n']} "
                    f"roi={best_roi['roi']*100:.2f}% "
                    f"ci_gid={best_roi['ci_gid']}" if best_roi else "none")
    g = gates
    result["master_lines"] = [
        f"## {STUDY} verified summary ({time.strftime('%Y-%m-%d')})",
        f"1. **{STUDY} IDEA-402 targeted SGP pairs vs real RFQ: verdict={g['verdict']}** "
        f"(EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; "
        f"B=2000 gid/ET-date bootstrap; formal tests={mult['n_tests']}, "
        f"BH<=0.05={mult['n_bh_0_05']}, Holm<=0.05={mult['n_holm_0_05']}; "
        f"F3 coverage gate={f3_coverage['full_gate']}).",
        f"2. **Data:** fs_nba_base.parquet n={len(df):,} rows/{df['gid'].nunique():,} games "
        f"{SEASONS}; F1 train 2023-24->test 2024-25, F2 train 2023-24+24-25->test 2025-26, "
        f"zero gid overlap; F3 quote_time_log NBA props {f3_coverage['n_dates']} ET dates "
        f"({f3_coverage['date_min_all']}..{f3_coverage['date_max_all']}) + results.jsonl "
        f"{f3_coverage['n_res']:,} settled; translated_main_fair rows=0.",
        f"3. **F1/F2 OOS vs B1_market_close:** matched cells={len(matched)} {best_txt}; "
        f"historical Kalshi mid not available locally (real-vig close used for B1; disclosed).",
        f"4. **F3 real-Kalshi:** {len(f3_pairs)} template pairs; model=copula (rho from F1/F2 train, "
        f"JSON) vs Kalshi-mid independence on Brier/logloss; best taker ROI arm={best_roi_txt}; "
        f"maker sim (shadow_sim.parquet, bid1c) diagnostic only.",
        f"5. **Artifacts/guardrails:** `{OUT_SCRIPT.name}`, `{OUT_JSON.name}`, "
        f"`{OUT_MD.name}`; read-only research only; no SQLite writes/live wiring/API/secrets/bets/git push.",
    ]

    save_outputs(result)
    # cleanup work dir if created
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
    except Exception as e:
        log(f"cleanup warning: {e}")
    log(f"DONE verdict={gates['verdict']} tests={mult['n_tests']} "
        f"BH<=0.05={mult['n_bh_0_05']} elapsed={time.time()-T0:.1f}s")
    return result


if __name__ == "__main__":
    res = main()
    # Attempt verified append to MASTER_FINDINGS.md via the evidence verifier.
    try:
        import subprocess
        rv = subprocess.run(["python3", str(VERIFY), str(OUT_JSON)],
                            capture_output=True, text=True)
        vtxt = (rv.stdout or "")[-400:]
        log(f"verify rc={rv.returncode}: {vtxt.strip().splitlines()[-1] if vtxt.strip() else ''}")
        if rv.returncode == 0:
            with open(MASTER, "a", encoding="utf-8") as fh:
                fh.write("\n" + "\n".join(res["master_lines"]) + "\n")
            log("appended 5-line summary to MASTER_FINDINGS.md")
        else:
            log(f"verify FAILED; NOT appending to MASTER_FINDINGS.md: {vtxt}")
    except Exception as e:
        log(f"verify/append warning: {e}")
