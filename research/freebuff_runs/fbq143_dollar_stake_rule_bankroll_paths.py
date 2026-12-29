#!/usr/bin/env python3
"""FBQ-143: Bankroll path simulation - $1-per-bet rule vs fractional-Kelly and fixed-fraction.

Research-only. Reads derived parquet/CSV/JSON only (plus data/real_kalshi_combos.jsonl
read-only if ticket returns are needed); never opens any SQLite database; writes only
under research/freebuff_runs/; never places bets or calls trading APIs.

PRE-REGISTRATION (fixed in this header before any test-season result of this study was
computed; every bin, threshold and variant below is fixed and is not tuned)

Question
- Using ONLY empirically measured per-bet return distributions, what is P(bankroll at <redacted>)
  and the median bankroll path over 200 bets under (a) the owner's $1 flat rule,
  (b) 2% fixed-fraction, (c) 0.25-Kelly sized on a CALIBRATED p?

Sources of realized per-bet returns (three legs + tickets, all OOS)
- S1 efron_f1 / efron_f2 / efron_pooled: FBQ-112 approved (Efron/meta) NBA main-line
  positive-claimed-edge candidates, rebuilt with the exact FBQ-074/FBQ-112 code.
  Prices = best sportsbook implied probability PROXY. Walk-forward: F1 train 2023-24 ->
  test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; pooled = F1+F2 OOS rows.
  Calibrated p (train-only, no test-outcome leakage) = ask + Efron posterior mean edge on
  the cell, where the posterior uses the fold's TRAIN-approved cell aggregates and the
  train-fitted Efron prior; cells without n>=50 train-approved rows fall back to the
  train prior mean edge. FBQ-112's published held-out p_model aggregates TEST-season cell
  outcomes and is therefore NOT used for bet sizing.
- S2 ncaab_2025_26: FBQ-116 NCAAB book-game contract legs, YES side only (one row per
  contract so both sides of the same proposition are never bet), test season 2025-26 of
  the single available fold (train 2024-25 -> test 2025-26). Prices = vig-inclusive book
  PROXY. Calibrated p = FBQ-116 Beta(3p) calibrator fit on train-season (2024-25)
  YES-side provided f_p_model, applied unchanged to test.
- S3 forward_dec2026: fs_parlay_forward_legs.parquet price_source=kalshi_ask, Dec 1-16
  2026, ONE ROW PER PROP-LINE (gid, player_key, market, line) - never both YES and NO;
  rows with ask not strictly in (0,1) are dropped (invalid/NaN quotes). Real Kalshi asks
  (executable). Calibrated p = provided f_p_model (FBQ-116 found the forward p already
  near-calibrated, slope 0.872, and that historical shrinkage does not transfer), with
  fallback p = fair (= ask here) when f_p_model is missing, which makes Kelly sit out.
- Tickets: K in {3,5} cross-game tickets sampled from each of S1-pooled, S2, S3 with
  FBQ-134's sampler (anchor leg on the ticket date, remaining legs from other games in
  the pool, distinct gids, n_per_date=60, seeds fixed below). Combo ask = product of leg
  asks, ticket hit = all legs hit, ticket fee = exact Kalshi taker fee on the combo ask,
  ticket calibrated p = product of leg calibrated p (independence).
- Excluded everywhere: rows dated 2026-11-28 or 2026-11-29.

Fee and return
- fee(a) = ceil(7*a*(1-a))/100 per $1-face contract (exact Kalshi taker fee, standard
  series). Contract ROI = sum(y - a - fee)/sum(a + fee).
- Bet economics: stake S dollars buys S/(a+fee) contracts; a win pays S/(a+fee), a loss
  costs S. Net bankroll update B' = B + S*(y/(a+fee) - 1).

Staking rules (5; 4 non-flat are tested)
- flat1: S = min($1, B) - the owner's current rule.
- ff2pct: S = 0.02*B (floorless theoretical fixed-fraction).
- ff2pct_min1: S = min(B, max($1, 0.02*B)) - fixed-fraction with the Kalshi $1 minimum
  order enforced.
- kelly025: S = max(0, 0.25*f)*B, f = (p - a)/(1 - a) (floorless; sits out when the
  calibrated p shows no edge).
- kelly025_min1: S = min(B, max($1, 0.25*f*B)) when f>0, else 0 (sit out) - fractional
  Kelly with the $1 minimum order enforced.
- Horizon = 200 betting opportunities (a sit-out still consumes one opportunity).
- RUIN (primary, uniform across rules) = bankroll < $1.00 at any point in the horizon
  ($1 is the minimum executable Kalshi order; for the flat rule this is exactly "bankroll
  at $0"). Secondary: p_broke = P(bankroll <= $0).

Bankroll paths
- Starting bankrolls: $10, $25, $50.
- Path construction: within each date (or game) cluster the bet order is a seeded random
  permutation (SEED below) because no intraday timestamps exist; each cluster contributes
  at most m = ceil(200/n_clusters) bets, and WHICH m bets of a cluster enter a path is
  re-drawn on every bootstrap draw (without replacement inside the cluster, emitted in the
  cluster's canonical order) so that every draw samples the whole empirical stream rather
  than a fixed seed-chosen subset. Clusters are resampled with replacement (date-blocked
  and game-blocked separately, B=1,000 draws each), concatenated in the draw's cluster
  order and truncated to 200 bets. The canonical descriptive path is simply the first 200
  bets in chronological order (every cluster once, full cluster content, truncated).

Metrics and inference
- Per source x rule x starting bankroll: P(ruin< $1), P(broke <= $0), activity rate
  (share of opportunities with S>0), share of stakes below $1 (execution gap of the
  floorless rules), and median / 5th / 95th percentile bankroll after 50/100/200 bets.
- 95% CIs: percentile bootstrap over the 1,000 block-bootstrap path draws (second stage,
  1,000 resamples) for every headline metric; reported for both date-blocked and
  game-blocked resampling.
- Registered test family (BH + Holm over ALL of them): for every source x starting
  bankroll x non-flat rule, the paired second-stage bootstrap difference in P(ruin)
  versus $1 flat (one stream of paired draws per cluster type, p = 2*min(P(<=0),P(>=0))
  on the resampled mean difference), plus one post-fee ROI > 0 test per source taken from
  the frozen evaluator's own p-value. Nothing else is assigned a p-value.
- Frozen evaluator run for every source variant; blind_recompute on the headline slice
  (efron_pooled, the primary walk-forward window) before any claim.

Verdict rules (fixed)
- EDGE needs post-fee ROI > 0 with game- and date-clustered CI lower bound > 0 on
  EXECUTABLE prices (forward_dec2026 only), n >= 50, BH q <= 0.05, blind PROMOTE_OK.
  Historical proxy prices can never earn EDGE.
- DEPLOYABLE FIX needs a supported calibration/pricing/execution/risk change other than
  a stake-rule override: stake rules are the owner's call and this study does not
  recommend overriding them, so no stake-rule outcome can earn DEPLOYABLE FIX.
- Otherwise NO EDGE (this is a risk quantification study).
"""
import datetime as dt
import json
import zlib
import math
import os
import shutil
import subprocess
import sys
import time
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import frozen_evaluator as fe  # noqa: E402
import fbq074_meta_labeling_edge_credibility as m074  # noqa: E402
import fbq112_npmle_meta_label_deconvolution as m112  # noqa: E402
import fbq116_ncaab_overconfidence_leak_vs_structural as m116  # noqa: E402

STUDY = "FBQ-143"
STEM = "fbq143_dollar_stake_rule_bankroll_paths"
SEED = 20261217
B_BOOT = 1000
B_STAGE2 = 1000
HORIZON = 200
BANKROLLS = (10, 25, 50)
RULES = ("flat1", "ff2pct", "ff2pct_min1", "kelly025", "kelly025_min1")
TESTED_RULES = ("ff2pct", "ff2pct_min1", "kelly025", "kelly025_min1")
K_LIST = (3, 5)
N_PER_DATE_TICKETS = 60
BAD_DATES = {"2026-11-28", "2026-11-29"}
CHECKPOINTS = (50, 100, 200)
PATH_POINTS = (10, 25, 50, 100, 150, 200)
RUIN_LEVEL = 1.0

WORK = os.path.join(HERE, "fbq143_work")
EVAL_DIR = os.path.join(WORK, "eval")
TMP_DIR = os.path.join(WORK, "tmp_preds")
BLIND_DIR = os.path.join(WORK, "blind")
for _d in (WORK, EVAL_DIR, TMP_DIR, BLIND_DIR):
    os.makedirs(_d, exist_ok=True)
OUT_JSON = os.path.join(HERE, STEM + ".json")
OUT_MD = os.path.join(HERE, STEM + ".md")
OUT_PREDS = os.path.join(HERE, STEM + "_preds.csv")
CLAIMS_JSON = os.path.join(WORK, "headline_claims.json")
CLAIMS_FWD_JSON = os.path.join(WORK, "forward_claims.json")
T0 = time.time()


def log(*a):
    print("[FBQ-143 %s]" % time.strftime("%H:%M:%S"), *a, flush=True)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (not math.isfinite(v)) else v
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def fee_vec(a):
    a = np.asarray(a, float)
    return np.asarray(fe.kalshi_fee(np.ones_like(a), a, "taker", "standard"), dtype=float).reshape(-1)


def bh_holm(tests):
    if not tests:
        return []
    p = np.asarray([1.0 if t.get("p") is None else float(t["p"]) for t in tests])
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = min(1.0, prev)
    holm = np.empty(m)
    prev = 0.0
    for rank, i in enumerate(order, 1):
        prev = max(prev, min(1.0, p[i] * (m - rank + 1)))
        holm[i] = prev
    return [{**t, "p_used": float(p[i]), "q_bh": float(q[i]), "p_holm": float(holm[i]),
             "sig_bh_0_05": bool(q[i] <= 0.05), "sig_holm_0_05": bool(holm[i] <= 0.05)}
            for i, t in enumerate(tests)]


def boot_ratio_ci(profit, capital, clusters, B, seed):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=True)
    C = len(uniq)
    if C < 2 or len(profit) < 2:
        return {"ci95": [None, None], "p_le0": None, "n_clusters": int(C), "draws": 0}
    cnum = np.bincount(codes, weights=np.asarray(profit, float), minlength=C)
    cden = np.bincount(codes, weights=np.asarray(capital, float), minlength=C)
    rng = np.random.default_rng(int(seed))
    vals = []
    for start in range(0, B, 100):
        m = min(100, B - start)
        W = np.zeros((m, C), dtype=np.int16)
        for b in range(m):
            W[b] = np.bincount(rng.integers(0, C, size=C), minlength=C)
        den = W @ cden
        num = W @ cnum
        ok = np.abs(den) > 1e-12
        vals.extend((num[ok] / den[ok]).tolist())
    arr = np.asarray(vals, float)
    arr = arr[np.isfinite(arr)]
    if not len(arr):
        return {"ci95": [None, None], "p_le0": None, "n_clusters": int(C), "draws": 0}
    lo, hi = np.percentile(arr, [2.5, 97.5])
    return {"ci95": [float(lo), float(hi)],
            "p_le0": float((np.sum(arr <= 0) + 1) / (len(arr) + 1)),
            "n_clusters": int(C), "draws": int(len(arr))}


def stage2_ci(values, stat, seed, B=B_STAGE2):
    """Percentile bootstrap CI of a statistic over the block-bootstrap draws."""
    v = np.asarray(values, float)
    n = len(v)
    if n < 2:
        return [None, None]
    rng = np.random.default_rng(int(seed))
    idx = rng.integers(0, n, size=(B, n))
    draws = stat(v[idx], axis=1)
    draws = draws[np.isfinite(draws)]
    if not len(draws):
        return [None, None]
    lo, hi = np.percentile(draws, [2.5, 97.5])
    return [float(lo), float(hi)]


def stage2_pvalue(diff, seed, B=B_STAGE2):
    """Two-sided percentile p-value for H0: mean(diff)=0 from paired block draws."""
    d = np.asarray(diff, float)
    n = len(d)
    if n < 2:
        return None
    obs = float(d.mean())
    rng = np.random.default_rng(int(seed))
    idx = rng.integers(0, n, size=(B, n))
    draws = d[idx].mean(axis=1)
    p_le = float((np.sum(draws <= 0) + 1) / (len(draws) + 1))
    p_ge = float((np.sum(draws >= 0) + 1) / (len(draws) + 1))
    return float(min(1.0, 2.0 * min(p_le, p_ge))), obs


# ---------------------------------------------------------------------------------------------
# S1: FBQ-112 approved (Efron/meta) NBA walk-forward streams
# ---------------------------------------------------------------------------------------------
def train_cell_edges(train_rows, prior):
    """Train-only cell posterior mean edge (no test-season outcomes)."""
    tab = m112.cell_table(train_rows)
    if not len(tab):
        return {}
    ll = m112.make_loglik(tab.n, tab.k, tab.ask)
    mean, _, _, _ = m112.posterior(ll, prior["logg"], tab.fee)
    return {c: float(m) for c, m in zip(tab.cell, mean)}


def build_efron_streams():
    log("loading fs_nba_base.parquet")
    nba = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"))
    nba["date_et"] = nba.date_et.astype(str).str.slice(0, 10)
    n_bad = int(nba.date_et.isin(BAD_DATES).sum())
    nba = nba[~nba.date_et.isin(BAD_DATES)].reset_index(drop=True)
    assert ((nba.actual > nba.line).astype(int) == nba.over).all()
    log("rows after bad-date exclusion", len(nba), "excluded", n_bad)

    oof0, pred1, pred2, sdat = m112.predict_primary(nba)
    cand0 = m074.build_candidates(oof0, oof0.p_lgb_over.to_numpy(), oof0.p_logit_over.to_numpy())
    cand1 = m074.build_candidates(pred1, pred1.p_lgb_over.to_numpy(), pred1.p_logit_over.to_numpy())
    cand2 = m074.build_candidates(pred2, pred2.p_lgb_over.to_numpy(), pred2.p_logit_over.to_numpy())
    cand0 = cand0[cand0.claimed_edge > 0].reset_index(drop=True)
    cand1 = cand1[cand1.claimed_edge > 0].reset_index(drop=True)
    cand2 = cand2[cand2.claimed_edge > 0].reset_index(drop=True)
    log("positive candidates", len(cand0), len(cand1), len(cand2))

    meta1 = m074.train_meta_models(cand0, m112.SEED + 500)
    s1, _ = m074.score_meta(meta1, cand1)
    cand1 = cand1.copy()
    cand1["meta_logit_score"] = s1
    cand1["approved"] = s1 > meta1["thr_logit"]
    cand1["fold"] = "F1"
    cand1["test_season"] = "2024-25"

    meta2_train = pd.concat(
        [cand0, cand1.drop(columns=["meta_logit_score", "approved", "fold", "test_season"])],
        ignore_index=True)
    meta2 = m074.train_meta_models(meta2_train, m112.SEED + 600)
    s2, _ = m074.score_meta(meta2, cand2)
    cand2 = cand2.copy()
    cand2["meta_logit_score"] = s2
    cand2["approved"] = s2 > meta2["thr_logit"]
    cand2["fold"] = "F2"
    cand2["test_season"] = "2025-26"

    # Honest train-only group assignments for the Efron prior (exact FBQ-112 code).
    train_cf1 = m112.crossfit_meta_scores(cand0, meta1["thr_logit"], m112.SEED + 701)
    train_cf2a = m112.crossfit_meta_scores(cand0, meta2["thr_logit"], m112.SEED + 702)
    cand1_train = cand1.copy()
    cand1_train["approved"] = cand1_train.meta_logit_score > meta2["thr_logit"]
    cand1_train["approval_source"] = "F1 held-out meta score; F2 threshold"
    train_groups = {"F1": train_cf1,
                    "F2": pd.concat([train_cf2a, cand1_train], ignore_index=True)}

    folds_cfg = [
        ("F1", ["2023-24"], "2024-25", cand1, train_groups["F1"], meta1,
         sdat["2023-24"].date_et, sdat["2024-25"].date_et),
        ("F2", ["2023-24", "2024-25"], "2025-26", cand2, train_groups["F2"], meta2,
         pd.concat([sdat["2023-24"], sdat["2024-25"]]).date_et, sdat["2025-26"].date_et),
    ]
    streams, folds_meta = {}, {}
    scored_all = []
    for fold, tr_seasons, te_season, te_cand, prior_tr, meta, tr_dates, te_dates in folds_cfg:
        tr = m112.add_cells(prior_tr.copy())
        te = m112.add_cells(te_cand)
        train_max, test_min = str(tr_dates.max()), str(te_dates.min())
        shared = len(set(tr.gid.astype(str)) & set(te.gid.astype(str)))
        assert train_max < test_min, (fold, train_max, test_min)
        assert shared == 0, (fold, shared)
        tr_ap = tr[tr.approved == True]  # noqa: E712
        prior = m112.fit_prior(tr_ap, "efron_ls")
        cell_edge = train_cell_edges(tr_ap, prior)
        fallback = float(prior["diagnostics"]["prior_mean_edge"])
        te_ap = te[te.approved == True].copy()  # noqa: E712
        te_ap["p_cal"] = np.clip(
            te_ap.ask.to_numpy(float) +
            np.array([cell_edge.get(c, fallback) for c in te_ap.cell]), 1e-4, 1 - 1e-4)
        te_ap["gid"] = fold + ":" + te_ap.gid.astype(str)
        te_ap["stream"] = "efron_" + fold.lower()
        folds_meta[fold] = {
            "fold": fold, "train_seasons": tr_seasons, "test_season": te_season,
            "train_min_date": str(tr_dates.min()), "train_max_date": train_max,
            "test_min_date": test_min, "test_max_date": str(te_dates.max()),
            "shared_gids": int(shared), "chronological_check": "CLEAN",
            "meta_logit_threshold": float(meta["thr_logit"]),
            "n_train_positive_candidates": int(len(tr)),
            "n_test_positive_candidates": int(len(te)),
            "n_test_approved": int(len(te_ap)),
            "n_train_cells_efron": int(prior["diagnostics"]["n_cells"]),
            "train_prior_mean_edge": fallback,
            "train_cell_edges_n": int(len(cell_edge)),
        }
        streams["efron_" + fold.lower()] = te_ap
        scored_all.append(te_ap)
        log(f"{fold}: approved test rows={len(te_ap)} cells_with_train_edge={len(cell_edge)} "
            f"prior_mean={fallback:+.4f}")
    pooled = pd.concat(scored_all, ignore_index=True)
    pooled["stream"] = "efron_pooled"
    streams["efron_pooled"] = pooled
    data = {"source": "fs_nba_base.parquet (rebuilt FBQ-074/FBQ-112 pipeline)",
            "rows_raw": int(len(nba) + n_bad), "rows_after_bad_date_exclusion": int(len(nba)),
            "bad_date_rows_excluded": int(n_bad), "bad_dates_excluded": sorted(BAD_DATES),
            "season_rows": {s: int(len(sdat[s])) for s in ["2023-24", "2024-25", "2025-26"]},
            "positive_candidates": {"2023-24_oof": int(len(cand0)), "2024-25": int(len(cand1)),
                                    "2025-26": int(len(cand2))},
            "price_type": "best sportsbook implied probability PROXY (best_po/best_pu)"}
    return streams, folds_meta, data


# ---------------------------------------------------------------------------------------------
# S2: FBQ-116 NCAAB recalibrated stream
# ---------------------------------------------------------------------------------------------
def build_ncaab_stream():
    legs = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"))
    nc = legs[legs.sport == "NCAAB"].copy()
    nc = nc[~nc.date.astype(str).str.slice(0, 10).isin(BAD_DATES)]
    tr = nc[nc.season == "2024-25"].reset_index(drop=True)
    te = nc[nc.season == "2025-26"].reset_index(drop=True)
    assert set(tr.gid) & set(te.gid) == set()
    assert pd.to_datetime(tr.date).max() < pd.to_datetime(te.date).min()
    # One row per contract: YES side only (both sides are exact mirrors).
    tr = tr[tr.side == "YES"].reset_index(drop=True)
    te = te[te.side == "YES"].reset_index(drop=True)
    par = m116.fit_beta(tr.f_p_model.to_numpy(float), tr.hit.to_numpy(float))
    p_cal = m116.apply_beta(te.f_p_model.to_numpy(float), par)
    out = pd.DataFrame({
        "date": te.date.astype(str).str.slice(0, 10).to_numpy(),
        "gid": "NCAAB:" + te.gid.astype(str).to_numpy(),
        "ask": te.ask.to_numpy(float),
        "hit": te.hit.to_numpy(int),
        "p_cal": np.clip(p_cal, 1e-4, 1 - 1e-4),
        "stream": "ncaab_2025_26",
    })
    fold = {"fold": "NCAAB_F1", "train_seasons": ["2024-25"], "test_season": "2025-26",
            "train_min_date": str(tr.date.min())[:10], "train_max_date": str(tr.date.max())[:10],
            "test_min_date": str(te.date.min())[:10], "test_max_date": str(te.date.max())[:10],
            "shared_gids": 0, "chronological_check": "CLEAN",
            "n_train_rows_yes_side": int(len(tr)), "n_test_rows_yes_side": int(len(te)),
            "calibrator": "beta_3p", "beta_params": par,
            "note": "no NCAAB rows in 2023-24; only one full-season fold exists"}
    log("ncaab test rows", len(out), "beta", par)
    return {"ncaab_2025_26": out}, {"NCAAB_F1": fold}, {
        "source": "fs_parlay_legs.parquet sport==NCAAB price_source==book_game_contract",
        "price_type": "vig-inclusive book-game PROXY",
        "train_rows_yes_side": int(len(tr)), "test_rows_yes_side": int(len(te)),
        "sides": "YES only (one row per contract)"}


# ---------------------------------------------------------------------------------------------
# S3: Dec 2026 forward real-ask stream
# ---------------------------------------------------------------------------------------------
def build_forward_stream():
    fw = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    fw["date_s"] = fw.date.astype(str).str.slice(0, 10)
    sub = fw[(fw.price_source == "kalshi_ask") &
             (fw.date_s >= "2026-12-01") & (fw.date_s <= "2026-12-16") &
             (~fw.date_s.isin(BAD_DATES))].copy()
    n_raw = len(sub)
    # Forward-panel rule: ONE row per prop-line, never both YES and NO.
    sub = sub.drop_duplicates(["gid", "player_key", "market", "line"]).reset_index(drop=True)
    n_dedup = len(sub)
    invalid = sub.ask.isna() | (sub.ask <= 0) | (sub.ask >= 1)
    n_invalid = int(invalid.sum())
    sub = sub[~invalid].reset_index(drop=True)
    p = sub.f_p_model.astype(float)
    p = p.fillna(sub.fair.astype(float))  # fair == ask in this panel -> Kelly sits out
    out = pd.DataFrame({
        "date": sub.date_s.to_numpy(),
        "gid": "FW:" + sub.gid.astype(str).to_numpy(),
        "ask": sub.ask.to_numpy(float),
        "hit": sub.hit.to_numpy(int),
        "p_cal": np.clip(p.to_numpy(float), 1e-4, 1 - 1e-4),
        "stream": "forward_dec2026",
        "sport": sub.sport.to_numpy(),
    })
    meta = {"source": "fs_parlay_forward_legs.parquet price_source=kalshi_ask, Dec 1-16 2026",
            "price_type": "real Kalshi ask (executable)",
            "rows_in_window": int(n_raw), "rows_after_prop_line_dedupe": int(n_dedup),
            "rows_dropped_invalid_ask": n_invalid, "rows_final": int(len(out)),
            "n_dates": int(out.date.nunique()), "n_gids": int(out.gid.nunique()),
            "n_missing_f_p_model": int(sub.f_p_model.isna().sum()),
            "calibrated_p": "provided f_p_model (FBQ-116: forward p already near-calibrated); "
                            "missing -> fair (=ask) so Kelly sits out",
            "zero_refit": True, "secondary_window": True}
    log("forward rows", len(out), "dates", out.date.nunique())
    return {"forward_dec2026": out}, meta


# ---------------------------------------------------------------------------------------------
# Ticket sampling (FBQ-134 sampler, with calibrated p)
# ---------------------------------------------------------------------------------------------
def sample_tickets(pool, tag, K, n_per_date, seed):
    d = pool.reset_index(drop=True).copy()
    d["gid_s"] = d["gid"].astype(str)
    gid_vals, gid_codes = np.unique(d["gid_s"].to_numpy(), return_inverse=True)
    G = len(gid_vals)
    order = np.argsort(gid_codes, kind="stable")
    counts = np.bincount(gid_codes, minlength=G)
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    asks = d["ask"].to_numpy(float)
    hits = d["hit"].to_numpy(int)
    pcals = d["p_cal"].to_numpy(float)
    dates = sorted(d["date"].astype(str).unique())
    date_rows = {str(k): np.asarray(v, dtype=np.int64)
                 for k, v in d.groupby("date").indices.items()}
    rng = np.random.default_rng(int(seed))
    all_y, all_a, all_pm, all_date, all_gid = [], [], [], [], []
    for date in dates:
        date_codes = np.unique(gid_codes[date_rows[date]])
        if len(date_codes) < 1:
            continue
        N = int(n_per_date)
        anchor_code = rng.choice(date_codes, size=N, replace=True)
        chosen = np.empty((N, K), dtype=np.int32)
        chosen[:, 0] = anchor_code
        for j in range(1, K):
            gc = rng.integers(0, G, size=N)
            while True:
                conflict = np.any(chosen[:, :j] == gc[:, None], axis=1)
                if not conflict.any():
                    break
                gc[conflict] = rng.integers(0, G, size=int(conflict.sum()))
            chosen[:, j] = gc
        rows = np.empty((N, K), dtype=np.int64)
        for j in range(K):
            c = chosen[:, j]
            off = np.floor(rng.random(N) * counts[c]).astype(np.int64)
            rows[:, j] = order[starts[c] + off]
        all_a.append(np.prod(asks[rows], axis=1))
        all_y.append(np.all(hits[rows] == 1, axis=1).astype(int))
        all_pm.append(np.prod(pcals[rows], axis=1))
        all_date.append(np.full(N, date, dtype=object))
        all_gid.append(np.array([tag + ":" + gid_vals[c] for c in anchor_code], dtype=object))
    out = pd.DataFrame({
        "date": np.concatenate(all_date),
        "gid": np.concatenate(all_gid),
        "ask": np.clip(np.concatenate(all_a), 1e-6, 1 - 1e-6),
        "hit": np.concatenate(all_y),
        "p_cal": np.clip(np.concatenate(all_pm), 1e-6, 1 - 1e-6),
        "stream": "ticket",
    })
    return out


# ---------------------------------------------------------------------------------------------
# Stream summary (ROI + clustered CIs) and evaluator
# ---------------------------------------------------------------------------------------------
def stream_summary(t, seed):
    y = t.hit.to_numpy(float)
    a = t.ask.to_numpy(float)
    fee = fee_vec(a)
    profit = y - a - fee
    capital = a + fee
    g = boot_ratio_ci(profit, capital, t.gid.astype(str), B_BOOT, seed + 11)
    d = boot_ratio_ci(profit, capital, t.date.astype(str), B_BOOT, seed + 23)
    return {
        "n_bets": int(len(t)), "n_dates": int(t.date.nunique()), "n_gids": int(t.gid.nunique()),
        "date_min": str(t.date.astype(str).min()), "date_max": str(t.date.astype(str).max()),
        "hit_rate": float(y.mean()), "mean_ask": float(a.mean()), "mean_fee": float(fee.mean()),
        "mean_p_calibrated": float(t.p_cal.mean()),
        "roi_post_fee": float(profit.sum() / capital.sum()),
        "roi_post_fee_ci95_game": g["ci95"], "roi_post_fee_ci95_date": d["ci95"],
        "p_roi_le0_game": g["p_le0"], "p_roi_le0_date": d["p_le0"],
        "n_clusters_game": g["n_clusters"], "n_clusters_date": d["n_clusters"],
        "kelly_activity_rate": float(np.mean((t.p_cal.to_numpy(float) - a) > 0)),
        "mean_kelly_fraction": float(np.mean(np.maximum(
            0.0, (t.p_cal.to_numpy(float) - a) / (1.0 - a)))),
        "price_type": None,
    }


def run_evaluator(t, variant, price_type):
    csv_path = os.path.join(TMP_DIR, variant + ".csv")
    out_path = os.path.join(EVAL_DIR, variant + ".json")
    pred = pd.DataFrame({
        "outcome": t.hit.astype(int),
        "date": t.date.astype(str),
        "gid": t.gid.astype(str),
        "p_market": np.clip(t.ask.astype(float), 1e-6, 1 - 1e-6),
        "p_model": np.clip(t.p_cal.astype(float), 1e-4, 1 - 1e-4),
    })
    pred.to_csv(csv_path, index=False)
    cmd = [sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
           "--preds", csv_path, "--study-id", STUDY, "--variant-id", variant,
           "--stake", "contract", "--liquidity", "taker", "--fee-series", "standard",
           "--bootstrap", str(B_BOOT), "--status", "discard", "--out", out_path]
    r = subprocess.run(cmd, capture_output=True, text=True)
    try:
        if r.returncode != 0:
            return {"error": (r.stderr or r.stdout)[-1200:], "returncode": int(r.returncode)}
        with open(out_path) as fh:
            z = json.load(fh)
        m = z.get("metrics", {})
        return {"n": m.get("n"), "hit_rate": m.get("hit_rate"),
                "roi_post_fee": m.get("roi_post_fee"),
                "roi_post_fee_boot95_cluster": m.get("roi_post_fee_boot95_cluster"),
                "p_value_roi_post_fee_le0": m.get("p_value_roi_post_fee_le0"),
                "brier": m.get("brier"), "log_loss": m.get("log_loss"),
                "ece_10bin": m.get("ece_10bin"), "price_type": price_type, "status": "ok"}
    except Exception as ex:
        return {"error": str(ex), "returncode": int(r.returncode)}


# ---------------------------------------------------------------------------------------------
# Path construction and bankroll simulation
# ---------------------------------------------------------------------------------------------
CLUSTER_COL = {"date": "date", "game": "gid"}


def ordered_cluster_indices(t, cluster_label, rng_seed):
    """Per-cluster ordered bet index lists; within-cluster order is a seeded permutation.

    Clusters are returned in chronological order of their earliest date so that the
    canonical path is a real time sequence for both the date and the game clustering.
    """
    cluster_col = CLUSTER_COL[cluster_label]
    codes, uniq = pd.factorize(pd.Series(t[cluster_col]).astype(str), sort=True)
    rng = np.random.default_rng(int(rng_seed))
    dates = pd.Series(t["date"].astype(str)).to_numpy()
    lists, keys = [], []
    for c in range(len(uniq)):
        idx = np.flatnonzero(codes == c)
        idx = rng.permutation(idx)
        lists.append(idx)
        keys.append(dates[idx].min())
    order = np.argsort(np.asarray(keys, dtype=object), kind="stable")
    lists = [lists[i] for i in order]
    uniq = [str(uniq[i]) for i in order]
    return lists, uniq


def build_path_arrays(t, cluster_label, n_draws, seed):
    """Return (Y,A,F,P) arrays of shape (n_draws, HORIZON) plus cluster diagnostics.

    Every draw resamples clusters with replacement and re-draws the m = ceil(200/C)
    members taken from each selected cluster, so the 1,000 draws cover the whole
    empirical stream instead of a fixed seed-chosen subset.
    """
    lists, uniq = ordered_cluster_indices(t, cluster_label, seed)
    C = len(lists)
    m = int(math.ceil(HORIZON / C)) if C else HORIZON
    lens_c = np.array([len(l) for l in lists], dtype=np.int64)
    flat = np.concatenate([np.asarray(l, dtype=np.int64) for l in lists])
    starts = np.zeros(C, dtype=np.int64)
    if C > 1:
        starts[1:] = np.cumsum(lens_c)[:-1]
    y = t.hit.to_numpy(float)
    a = t.ask.to_numpy(float)
    fee = fee_vec(a)
    p = t.p_cal.to_numpy(float)
    rng = np.random.default_rng(int(seed) + 7717)
    Y = np.zeros((n_draws, HORIZON))
    A = np.zeros((n_draws, HORIZON))
    F = np.zeros((n_draws, HORIZON))
    P = np.zeros((n_draws, HORIZON))
    lens = np.zeros(n_draws, dtype=int)
    if m == 1:
        # C >= HORIZON: one member per selected cluster, fully vectorised
        for b in range(n_draws):
            pick = rng.integers(0, C, size=C)
            Lp = lens_c[pick]
            pos = np.minimum((rng.random(C) * Lp).astype(np.int64), Lp - 1)
            idx = flat[starts[pick] + pos][:HORIZON]
            lens[b] = C
            Y[b] = y[idx]
            A[b] = a[idx]
            F[b] = fee[idx]
            P[b] = p[idx]
    else:
        # C < HORIZON: m members per selected cluster, re-drawn without replacement
        for b in range(n_draws):
            pick = rng.integers(0, C, size=C)
            chunks = []
            for c in pick:
                Lp = int(lens_c[c])
                sel = np.sort(rng.choice(Lp, size=min(m, Lp), replace=False))
                chunks.append(flat[starts[c] + sel])
            seq = np.concatenate(chunks)
            lens[b] = len(seq)
            if len(seq) < HORIZON:
                reps = int(np.ceil(HORIZON / max(len(seq), 1)))
                seq = np.tile(seq, reps)[:HORIZON]
            seq = seq[:HORIZON]
            Y[b] = y[seq]
            A[b] = a[seq]
            F[b] = fee[seq]
            P[b] = p[seq]
    return Y, A, F, P, C, m, int(lens.min())


def simulate(Y, A, F, P, rule, b0):
    n, H = Y.shape
    Bv = np.full(n, float(b0))
    active = np.ones(n, bool)
    ruined = np.zeros(n, bool)
    broke = np.zeros(n, bool)
    placed = np.zeros(n, np.int64)
    opps = np.zeros(n, np.int64)
    subdollar = np.zeros(n, np.int64)
    winmult = np.where(Y == 1.0, 1.0 / np.maximum(A + F, 1e-9), 0.0)
    path_pts = {pt: np.empty(n) for pt in PATH_POINTS}
    ck_vals = {cp: np.empty(n) for cp in CHECKPOINTS}
    for t in range(H):
        b = Bv.copy()
        hit_ruin = active & (b < RUIN_LEVEL)
        ruined |= hit_ruin
        active &= ~hit_ruin
        opps[active] += 1
        s = np.zeros(n)
        at, pt_ = A[:, t], P[:, t]
        if rule == "flat1":
            s[active] = np.minimum(1.0, b[active])
        elif rule == "ff2pct":
            s[active] = 0.02 * b[active]
        elif rule == "ff2pct_min1":
            s[active] = np.minimum(b[active], np.maximum(1.0, 0.02 * b[active]))
        elif rule == "kelly025":
            f = np.maximum(0.0, (pt_ - at) / np.maximum(1.0 - at, 1e-9))
            s[active] = 0.25 * f[active] * b[active]
        elif rule == "kelly025_min1":
            f = np.maximum(0.0, (pt_ - at) / np.maximum(1.0 - at, 1e-9))
            pos = active & (f > 0)
            s[pos] = np.minimum(b[pos], np.maximum(1.0, 0.25 * f[pos] * b[pos]))
        else:
            raise ValueError(rule)
        bet = active & (s > 0)
        placed[bet] += 1
        subdollar[bet & (s < 1.0)] += 1
        Bv = Bv + s * (Y[:, t] * winmult[:, t] - 1.0)
        Bv[~active] = b[~active]
        if t + 1 in path_pts:
            path_pts[t + 1] = Bv.copy()
        if t + 1 in ck_vals:
            ck_vals[t + 1] = Bv.copy()
    ruined |= (Bv < RUIN_LEVEL)
    broke |= (Bv <= 1e-9)
    return {"ruined": ruined, "broke": broke, "placed": placed, "opps": opps,
            "subdollar": subdollar, "final": Bv.copy(),
            "path_points": path_pts, "checkpoints": ck_vals}


def summarise_sim(sim, n_draws):
    out = {
        "p_ruin_lt1": float(sim["ruined"].mean()),
        "p_ruin_lt1_ci95": stage2_ci(sim["ruined"], np.mean, SEED + 5),
        "p_broke_le0": float(sim["broke"].mean()),
        "p_broke_le0_ci95": stage2_ci(sim["broke"], np.mean, SEED + 6),
        "activity_rate": float(sim["placed"].sum() / max(sim["opps"].sum(), 1)),
        "sub_dollar_stake_share": float(sim["subdollar"].sum() / max(sim["placed"].sum(), 1)),
        "final_bankroll_median": float(np.median(sim["final"])),
        "checkpoints": {},
        "median_path": {},
    }
    for cp in CHECKPOINTS:
        v = sim["checkpoints"][cp]
        out["checkpoints"][str(cp)] = {
            "median": float(np.median(v)),
            "p05": float(np.percentile(v, 5)),
            "p95": float(np.percentile(v, 95)),
            "ci95_median": stage2_ci(v, np.median, SEED + 100 + cp),
        }
    for pt in PATH_POINTS:
        v = sim["path_points"][pt]
        out["median_path"][str(pt)] = {
            "median": float(np.median(v)),
            "p05": float(np.percentile(v, 5)),
            "p95": float(np.percentile(v, 95)),
        }
    out["_ruin_draws"] = sim["ruined"].astype(np.int8)
    out["_final_draws"] = sim["final"]
    out["_ck50"] = sim["checkpoints"][50]
    out["_ck100"] = sim["checkpoints"][100]
    out["_ck200"] = sim["checkpoints"][200]
    return out


# ---------------------------------------------------------------------------------------------
def main():
    t_start = time.time()
    results = {
        "study": STUDY,
        "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "harness_version": fe.HARNESS_VERSION,
        "config": {
            "question": ("P(bankroll at <redacted>) and the median bankroll path over 200 bets under "
                         "$1 flat vs 2% fixed-fraction vs 0.25-Kelly on calibrated p"),
            "preregistration": "fixed in the module docstring before any test-season computation",
            "horizon_bets": HORIZON,
            "starting_bankrolls": list(BANKROLLS),
            "rules": list(RULES),
            "tested_rules": list(TESTED_RULES),
            "ruin_definition": "bankroll < $1.00 at any point in the horizon "
                               "(for the $1 flat rule this is exactly 'bankroll at <redacted>')",
            "secondary_ruin": "p_broke = P(bankroll <= $0)",
            "stake_economics": "stake S buys S/(a+fee) contracts; win pays S/(a+fee), loss costs S; "
                               "B' = B + S*(y/(a+fee) - 1)",
            "fee": "ceil(7*a*(1-a))/100 per $1-face contract (exact Kalshi taker fee)",
            "roi": "sum(y - a - fee)/sum(a + fee)",
            "ticket_K": list(K_LIST), "tickets_per_date": N_PER_DATE_TICKETS,
            "bootstrap_draws": B_BOOT, "stage2_draws": B_STAGE2, "seed": SEED,
            "path_rule": ("within-cluster order = seeded random permutation (no intraday timestamps); "
                          "each date/game cluster contributes at most ceil(200/n_clusters) bets and "
                          "the members taken from a cluster are re-drawn on every bootstrap draw; "
                          "clusters resampled with replacement, concatenated, truncated to 200; "
                          "canonical path = first 200 bets chronologically"),
            "clusters": ["date", "game"],
            "bad_dates_excluded": sorted(BAD_DATES),
            "sqlite_opened": False,
        },
        "folds": {}, "sources": {}, "streams": {},
        "frozen_evaluator": {}, "multiplicity": {}, "limitations": [],
    }

    # ---------------- streams
    log("building S1 Efron-approved streams")
    efron_streams, folds_meta, efron_data = build_efron_streams()
    results["folds"].update(folds_meta)
    results["data_efron"] = efron_data

    log("building S2 NCAAB recalibrated stream")
    ncaab_streams, ncaab_folds, ncaab_data = build_ncaab_stream()
    results["folds"].update(ncaab_folds)
    results["data_ncaab"] = ncaab_data

    log("building S3 forward real-ask stream")
    fwd_streams, fwd_data = build_forward_stream()
    results["data_forward"] = fwd_data

    streams = {}
    streams.update(efron_streams)
    streams.update(ncaab_streams)
    streams.update(fwd_streams)

    # ---------------- tickets
    log("sampling K=%s tickets" % list(K_LIST))
    ticket_defs = [("efron_pooled_k3", "efron_pooled", 3, SEED + 3001),
                   ("efron_pooled_k5", "efron_pooled", 5, SEED + 5001),
                   ("ncaab_2025_26_k3", "ncaab_2025_26", 3, SEED + 3002),
                   ("ncaab_2025_26_k5", "ncaab_2025_26", 5, SEED + 5002),
                   ("forward_dec2026_k3", "forward_dec2026", 3, SEED + 3003),
                   ("forward_dec2026_k5", "forward_dec2026", 5, SEED + 5003)]
    for name, src, K, seed in ticket_defs:
        tk = sample_tickets(streams[src], name, K, N_PER_DATE_TICKETS, seed)
        tk["stream"] = name
        streams[name] = tk
        log(f"  {name}: {len(tk)} tickets, {tk.date.nunique()} dates")

    # ---------------- per-stream ROI + frozen evaluator
    price_types = {"efron_f1": "sportsbook implied-probability PROXY",
                   "efron_f2": "sportsbook implied-probability PROXY",
                   "efron_pooled": "sportsbook implied-probability PROXY",
                   "ncaab_2025_26": "vig-inclusive book-game PROXY",
                   "forward_dec2026": "real Kalshi ask (executable)"}
    for name in list(streams):
        if name not in price_types:
            price_types[name] = (price_types.get(name.rsplit("_k", 1)[0],
                                                 "sportsbook implied-probability PROXY"))
    log("computing stream summaries")
    summaries = {}
    for i, name in enumerate(sorted(streams)):
        t = streams[name]
        s = stream_summary(t, SEED + 1000 + 13 * i)
        s["price_type"] = price_types[name]
        s["variant_id"] = name
        summaries[name] = s
        results["streams"][name] = s
        log(f"  {name}: n={s['n_bets']} roi={s['roi_post_fee']:+.4f} "
            f"game CI={s['roi_post_fee_ci95_game']} date CI={s['roi_post_fee_ci95_date']}")

    log("running frozen evaluator for every variant")
    evals = {}
    for name in sorted(streams):
        evals[name] = run_evaluator(streams[name], name, price_types[name])
        results["frozen_evaluator"][name] = evals[name]
        log("  eval", name, evals[name].get("roi_post_fee"), evals[name].get("status"))
    results["canonical_preds"] = {"path": STEM + "_preds.csv",
                                  "headline_slice": "efron_pooled (primary walk-forward window)"}

    # ---------------- bankroll paths
    log("running bankroll simulations (%d combos)" %
        (len(streams) * 2 * len(RULES) * len(BANKROLLS)))
    sim_index = {}
    bankroll_results = {}
    for name in sorted(streams):
        bankroll_results[name] = {}
        for cluster in ("date", "game"):
            Y, A, F, P, C, mcap, minlen = build_path_arrays(
                streams[name], cluster, B_BOOT,
                SEED + zlib.crc32(f"{name}|{cluster}".encode()) % 100000)
            assert minlen >= HORIZON, (name, cluster, minlen)
            bankroll_results[name][cluster] = {"n_clusters": int(C),
                                              "per_cluster_cap": int(mcap),
                                              "min_bets_per_draw": int(minlen)}
            for rule in RULES:
                bankroll_results[name][cluster][rule] = {}
                for b0 in BANKROLLS:
                    sim = simulate(Y, A, F, P, rule, b0)
                    summ = summarise_sim(sim, B_BOOT)
                    bankroll_results[name][cluster][rule][str(b0)] = summ
                    sim_index[(name, cluster, rule, str(b0))] = summ
            del Y, A, F, P
            log(f"  {name}/{cluster}: done (C={C} cap={mcap} minlen={minlen})")
    results["bankroll"] = bankroll_results

    # canonical path (row 0 of each array set is the canonical path: build separately)
    log("computing canonical paths")
    canonical = {}
    for name in sorted(streams):
        canonical[name] = {}
        for cluster in ("date", "game"):
            lists, _ = ordered_cluster_indices(
                streams[name], cluster, SEED + zlib.crc32(f"{name}|{cluster}|canon".encode()) % 100000)
            # canonical = first 200 bets in chronological order (full clusters, truncated)
            seq = np.concatenate([np.asarray(l, dtype=np.int64) for l in lists])[:HORIZON]
            t = streams[name]
            y = t.hit.to_numpy(float)[seq]
            a = t.ask.to_numpy(float)[seq]
            fee = fee_vec(a)
            p = t.p_cal.to_numpy(float)[seq]
            Yc, Ac, Fc, Pc = y[None, :], a[None, :], fee[None, :], p[None, :]
            canonical[name][cluster] = {}
            for rule in RULES:
                canonical[name][cluster][rule] = {}
                for b0 in BANKROLLS:
                    sim = simulate(Yc, Ac, Fc, Pc, rule, b0)
                    canonical[name][cluster][rule][str(b0)] = {
                        "p_ruin_lt1": bool(sim["ruined"][0]),
                        "p_broke_le0": bool(sim["broke"][0]),
                        "activity_rate": float(sim["placed"][0] / max(sim["opps"][0], 1)),
                        "final_bankroll": float(sim["final"][0]),
                        "checkpoints": {str(cp): float(sim["checkpoints"][cp][0])
                                        for cp in CHECKPOINTS},
                        "median_path": {str(pt): float(sim["path_points"][pt][0])
                                        for pt in PATH_POINTS},
                    }
    results["canonical_paths"] = canonical

    # ---------------- multiplicity: registered test family
    log("registering tests")
    tests = []
    for name in sorted(streams):
        for cluster in ("date", "game"):
            for b0 in BANKROLLS:
                flat = sim_index[(name, cluster, "flat1", str(b0))]
                for rule in TESTED_RULES:
                    r = sim_index[(name, cluster, rule, str(b0))]
                    diff = r["_ruin_draws"].astype(float) - flat["_ruin_draws"].astype(float)
                    salt = zlib.crc32(f"{name}|{cluster}|{rule}|{b0}".encode())
                    pval, obs = stage2_pvalue(diff, SEED + 9000 + salt % 100000)
                    tests.append({
                        "id": f"{name}_{cluster}_B{b0}_{rule}_minus_flat_p_ruin",
                        "family": "p_ruin_delta", "stream": name, "cluster": cluster,
                        "bankroll": int(b0), "rule": rule,
                        "estimate": float(r["p_ruin_lt1"] - flat["p_ruin_lt1"]),
                        "estimate_paired_draws_mean": obs,
                        "ci95": stage2_ci(diff, np.mean, SEED + 4242),
                        "p": pval, "direction": "less",
                        "n_draws": B_BOOT,
                    })
    # ROI > 0 tests from the frozen evaluator (one per stream).
    for name in sorted(streams):
        ev = evals.get(name, {})
        tests.append({
            "id": f"{name}_roi_post_fee_gt0",
            "family": "roi_gt0", "stream": name, "cluster": "n/a", "bankroll": None,
            "rule": None, "estimate": ev.get("roi_post_fee"),
            "ci95": None, "p": ev.get("p_value_roi_post_fee_le0"),
            "direction": "greater", "n": ev.get("n"),
            "price_type": price_types[name],
        })
    mult = bh_holm(tests)
    results["multiplicity"] = {
        "n_tests": len(mult), "tests": mult,
        "method": ("BH and Holm over every registered test: "
                   f"{sum(1 for t in mult if t['family']=='p_ruin_delta')} paired P(ruin) "
                   f"delta tests (11 streams x 2 clusters x 3 bankrolls x 4 non-flat rules) + "
                   f"{sum(1 for t in mult if t['family']=='roi_gt0')} frozen-evaluator "
                   "post-fee ROI > 0 tests; p = 2*min(P(<=0),P(>=0)) on second-stage "
                   "resamples of the paired block-bootstrap draws"),
        "min_q_bh": float(min(t["q_bh"] for t in mult)),
        "min_p_holm": float(min(t["p_holm"] for t in mult)),
        "n_sig_bh": int(sum(1 for t in mult if t["sig_bh_0_05"])),
        "n_sig_holm": int(sum(1 for t in mult if t["sig_holm_0_05"])),
    }
    log("registered tests", len(mult), "min BH q", results["multiplicity"]["min_q_bh"])

    # ---------------- headline predictions + blind recompute
    log("writing headline predictions and running blind recompute")
    headline = streams["efron_pooled"]
    preds = pd.DataFrame({
        "outcome": headline.hit.astype(int),
        "date": headline.date.astype(str),
        "gid": headline.gid.astype(str),
        "p_market": np.clip(headline.ask.astype(float), 1e-6, 1 - 1e-6),
        "p_model": np.clip(headline.p_cal.astype(float), 1e-4, 1 - 1e-4),
    })
    preds.to_csv(OUT_PREDS, index=False)
    claims = {
        "study_id": STUDY, "variant_id": "efron_pooled",
        "n": int(len(preds)), "hit_rate": float(preds.outcome.mean()),
        "roi_post_fee": float(
            (headline.hit.to_numpy(float) - headline.ask.to_numpy(float) -
             fee_vec(headline.ask)).sum() /
            (headline.ask.to_numpy(float) + fee_vec(headline.ask)).sum()),
        "folds": [{k: folds_meta[f][k] for k in
                   ("fold", "train_seasons", "test_season", "train_max_date", "test_min_date",
                    "shared_gids")} for f in ("F1", "F2")],
    }
    with open(CLAIMS_JSON, "w") as fh:
        json.dump(clean(claims), fh, indent=2)
    blind_cmd = [sys.executable, os.path.join(HERE, "blind_recompute.py"),
                 "--preds", OUT_PREDS, "--claimed", CLAIMS_JSON,
                 "--stake", "contract", "--bootstrap", str(B_BOOT), "--json"]
    br = subprocess.run(blind_cmd, capture_output=True, text=True)
    try:
        blind = json.loads(br.stdout)
    except Exception:
        blind = {"result": "PARSE_ERROR", "stdout": br.stdout[-1500:],
                 "stderr": br.stderr[-1500:], "returncode": int(br.returncode)}
    for _k in ("preds", "claimed"):
        if isinstance(blind.get(_k), str) and blind[_k].startswith(REPO + os.sep):
            blind[_k] = os.path.relpath(blind[_k], REPO)
    with open(os.path.join(BLIND_DIR, "headline.json"), "w") as fh:
        json.dump(clean(blind), fh, indent=2)
    results["blind_recompute"] = blind
    log("blind headline", blind.get("result"))

    # secondary blind on the executable forward window
    fwd = streams["forward_dec2026"]
    fwd_preds = pd.DataFrame({
        "outcome": fwd.hit.astype(int), "date": fwd.date.astype(str),
        "gid": fwd.gid.astype(str),
        "p_market": np.clip(fwd.ask.astype(float), 1e-6, 1 - 1e-6),
        "p_model": np.clip(fwd.p_cal.astype(float), 1e-4, 1 - 1e-4)})
    fwd_path = os.path.join(WORK, "forward_preds.csv")
    fwd_preds.to_csv(fwd_path, index=False)
    fa = fwd.ask.to_numpy(float)
    fclaims = {"study_id": STUDY, "variant_id": "forward_dec2026",
               "n": int(len(fwd_preds)), "hit_rate": float(fwd_preds.outcome.mean()),
               "roi_post_fee": float((fwd.hit.to_numpy(float) - fa - fee_vec(fa)).sum() /
                                     (fa + fee_vec(fa)).sum()),
               "date_min": str(fwd.date.min()), "date_max": str(fwd.date.max())}
    with open(CLAIMS_FWD_JSON, "w") as fh:
        json.dump(clean(fclaims), fh, indent=2)
    br2 = subprocess.run([sys.executable, os.path.join(HERE, "blind_recompute.py"),
                          "--preds", fwd_path, "--claimed", CLAIMS_FWD_JSON,
                          "--stake", "contract", "--bootstrap", str(B_BOOT), "--json"],
                         capture_output=True, text=True)
    try:
        blind_fwd = json.loads(br2.stdout)
    except Exception:
        blind_fwd = {"result": "PARSE_ERROR", "stdout": br2.stdout[-1500:],
                     "stderr": br2.stderr[-1500:]}
    for _k in ("preds", "claimed"):
        if isinstance(blind_fwd.get(_k), str) and blind_fwd[_k].startswith(REPO + os.sep):
            blind_fwd[_k] = os.path.relpath(blind_fwd[_k], REPO)
    with open(os.path.join(BLIND_DIR, "forward.json"), "w") as fh:
        json.dump(clean(blind_fwd), fh, indent=2)
    results["blind_recompute_forward"] = blind_fwd
    log("blind forward", blind_fwd.get("result"))

    # ---------------- verdict
    fwd_ev = evals.get("forward_dec2026", {})
    fwd_ci = summaries["forward_dec2026"]["roi_post_fee_ci95_date"]
    edge_gate = bool(
        summaries["forward_dec2026"]["n_bets"] >= 50 and
        fwd_ev.get("roi_post_fee") is not None and fwd_ev["roi_post_fee"] > 0 and
        fwd_ci[0] is not None and fwd_ci[0] > 0 and
        summaries["forward_dec2026"]["roi_post_fee_ci95_game"][0] is not None and
        summaries["forward_dec2026"]["roi_post_fee_ci95_game"][0] > 0 and
        blind_fwd.get("result") == "PROMOTE_OK" and
        min((t["q_bh"] for t in mult
             if t["family"] == "roi_gt0" and t["stream"] == "forward_dec2026"),
            default=1.0) <= 0.05)
    results["verdict"] = {
        "label": "EDGE" if edge_gate else "NO EDGE",
        "edge_gate_pass": edge_gate,
        "edge_gate_reason": (
            "forward real-ask post-fee ROI must be >0 with game- and date-clustered CI lower "
            "bounds >0, n>=50, BH q<=0.05 on the ROI test and blind_recompute PROMOTE_OK"),
        "deployable_fix_gate": False,
        "deployable_fix_reason": (
            "Stake rules are the owner's call; this study reports ruin odds and does not "
            "recommend overriding the $1-per-bet rule, so no stake-rule outcome can earn "
            "DEPLOYABLE FIX. No calibration/pricing/execution change is tested here."),
        "proxy_note": ("efron_* and ncaab_* prices are sportsbook proxies; proxy ROI can "
                       "never earn EDGE"),
        "headline_variant": "efron_pooled",
        "headline_n": int(len(preds)),
        "headline_roi_post_fee": claims["roi_post_fee"],
        "blind_recompute": blind.get("result"),
        "blind_recompute_forward": blind_fwd.get("result"),
    }

    # ---------------- limitations
    results["limitations"] = [
        "Historical prices for efron_* and ncaab_* are sportsbook implied-probability "
        "proxies; only forward_dec2026 uses executable Kalshi asks.",
        "The 200-bet path uses at most ceil(200/n_clusters) bets per date/game cluster and "
        "re-draws which members of a cluster enter each path; within a cluster the order is "
        "a seeded permutation because no intraday timestamps exist, so a path's ordering "
        "uncertainty is not identified beyond the block level.",
        "Block-bootstrap CIs are second-stage percentile intervals over the 1,000 "
        "block-bootstrap path draws; they quantify uncertainty under the resampling scheme "
        "conditional on the observed cluster population, not full re-estimation of the "
        "FBQ-074/112/116 pipelines.",
        "Calibrated p for the Efron source is a train-only cell posterior (prior fit on the "
        "same training cells, not cross-fitted); FBQ-112's published held-out p_model "
        "aggregates test-season outcomes and is deliberately not used for sizing.",
        "Ticket legs are priced independently (combo ask = product of leg asks) and ticket "
        "p assumes independence; no RFQ/combo execution drag is modelled (SLQ-005).",
        "Under the Kalshi $1 minimum order, 2% fixed-fraction is nearly identical to $1 flat "
        "for bankrolls <= $50; the floorless variants are theoretical and not executable "
        "below $1 stakes.",
        "2026-27 NBA rows are absent from fs_nba_base and NCAAB has no 2023-24 rows, so the "
        "primary walk-forward has two NBA folds and one NCAAB fold.",
        "The forward panel covers Dec 1-16 2026 only (16 dates) and is a zero-refit "
        "secondary sanity check, never split into a train/test gate.",
        "This is a risk study: stake-rule outcomes are reported, not recommended.",
    ]

    # ---------------- JSON
    def strip_draw_arrays(o):
        if isinstance(o, dict):
            return {k: strip_draw_arrays(v) for k, v in o.items()
                    if not (isinstance(k, str) and k.startswith("_"))}
        if isinstance(o, list):
            return [strip_draw_arrays(v) for v in o]
        return o

    results = strip_draw_arrays(results)
    with open(OUT_JSON, "w") as fh:
        json.dump(clean(results), fh, indent=2)
    log("wrote", OUT_JSON)

    write_report(results, summaries, mult, evals, claims, blind, blind_fwd,
                 folds_meta, price_types, efron_data, ncaab_data, fwd_data)
    log("wrote", OUT_MD)

    shutil.rmtree(TMP_DIR, ignore_errors=True)
    log("done in %.1fs; verdict=%s" % (time.time() - t_start, results["verdict"]["label"]))


# ---------------------------------------------------------------------------------------------
def fmt_pct(x, digits=2):
    return "NA" if x is None else f"{100 * x:+.{digits}f}%"


def fmt_ci(ci, digits=2, pct=True):
    if not ci or ci[0] is None or ci[1] is None:
        return "NA"
    if pct:
        return f"[{100 * ci[0]:+.{digits}f}%, {100 * ci[1]:+.{digits}f}%]"
    return f"[{ci[0]:.{digits}f}, {ci[1]:.{digits}f}]"


def fmt_n(x):
    return "NA" if x is None else f"{int(x):,}"


def write_report(results, summaries, mult, evals, claims, blind, blind_fwd,
                 folds_meta, price_types, efron_data, ncaab_data, fwd_data):
    br = results["bankroll"]
    can = results["canonical_paths"]
    v = results["verdict"]
    L = []
    L += ["# FBQ-143 — Bankroll paths: $1-per-bet rule vs fractional-Kelly and fixed-fraction",
          "",
          "Pillar: betting_strategies | Parent studies: FBQ-112, FBQ-116, SLQ-005 | "
          f"Verdict: **{v['label']}**",
          "All numbers below come from `fbq143_dollar_stake_rule_bankroll_paths.py`; the JSON "
          "holds every headline number, CI and q-value.",
          "",
          "## Hypothesis",
          "Every parent study finds negative post-fee ROI with the deployable fixes acting as "
          "loss reducers. For a small bankroll the practical question is which staking rule "
          "minimises ruin while waiting for a real edge, and how much the deployable fixes "
          "extend runway. Using ONLY empirically measured per-bet return distributions "
          "(FBQ-112 Efron-approved legs, FBQ-116 NCAAB-recalibrated legs, and the Dec 2026 "
          "real-Kalshi-ask panel, plus 3/5-leg tickets built from them), this study estimates "
          "P(bankroll at <redacted>) and the median bankroll path over 200 bets under the owner's $1 "
          "flat rule, 2% fixed-fraction and 0.25-Kelly sized on calibrated p, for starting "
          "bankrolls of $10 / $25 / $50.",
          "",
          "## Data",
          f"- **S1 Efron-approved (proxy)**: `{efron_data['source']}`; {efron_data['rows_after_bad_date_exclusion']:,} "
          f"rows after excluding {efron_data['bad_date_rows_excluded']} rows dated 2026-11-28/29 "
          f"(season rows {efron_data['season_rows']}); positive-claimed-edge candidates "
          f"{efron_data['positive_candidates']}. Prices are {efron_data['price_type']}. "
          "Approval = FBQ-074 meta_logit_score > training-only threshold; calibrated p = ask + "
          "train-only Efron cell posterior mean edge (no test-season outcomes).",
          f"- **S2 NCAAB recalibrated (proxy)**: `{ncaab_data['source']}`; "
          f"{ncaab_data['test_rows_yes_side']:,} test-season (2025-26) YES-side rows "
          f"(train {ncaab_data['train_rows_yes_side']:,} 2024-25 rows); prices are "
          f"{ncaab_data['price_type']}; calibrated p = FBQ-116 Beta(3p) fitted on train provided p.",
          f"- **S3 forward real-ask (executable, secondary)**: `{fwd_data['source']}`; "
          f"{fwd_data['rows_in_window']:,} rows -> {fwd_data['rows_after_prop_line_dedupe']:,} "
          f"after one-row-per-prop-line dedupe -> {fwd_data['rows_final']:,} after dropping "
          f"{fwd_data['rows_dropped_invalid_ask']} invalid/NaN quotes; "
          f"{fwd_data['n_dates']} dates, {fwd_data['n_gids']} gids; "
          f"{fwd_data['n_missing_f_p_model']} rows lack `f_p_model` (fallback p = fair = ask, "
          "so Kelly sits out there). Zero refit.",
          "- Tickets: K=3 and K=5 cross-game tickets from each source pool (anchor leg on the "
          f"ticket date, other legs from other games, {N_PER_DATE_TICKETS} tickets/date, FBQ-134 "
          "sampler). Combo ask = product of leg asks; fee on the combo; ticket p = product of "
          "leg calibrated p.",
          "- No SQLite database was opened. `data/real_kalshi_combos.jsonl` was not needed "
          "(all ticket returns are built from the leg panels themselves). Nov 28-29 2026 rows "
          "are excluded everywhere.",
          "",
          "## Folds",
          "| Fold | Train seasons | Test season | Train window | Test window | Shared gids | Note |",
          "|---|---|---|---|---|---:|---|"]
    for f, fm in folds_meta.items():
        L.append(f"| {f} | {fm['train_seasons']} | {fm['test_season']} | "
                 f"{fm['train_min_date']}..{fm['train_max_date']} | "
                 f"{fm['test_min_date']}..{fm['test_max_date']} | {fm['shared_gids']} | "
                 + (("calibrator " + str(fm["calibrator"])) if "calibrator" in fm
                    else ("Efron prior + meta threshold " +
                          format(float(fm.get("meta_logit_threshold", float("nan"))), ".2f"))) + " |")
    L += ["",
          "Primary window = strict season-forward folds with zero gid overlap and no tuning on "
          "test seasons (F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test "
          "2025-26; NCAAB train 2024-25 -> test 2025-26). The Dec 1-16 2026 real-ask panel is a "
          "zero-refit secondary execution sanity check and is never split into a train/test gate.",
          "",
          "## Method",
          f"- Horizon = {HORIZON} betting opportunities per path; starting bankrolls "
          f"${BANKROLLS[0]}/${BANKROLLS[1]}/${BANKROLLS[2]}; rules = "
          + ", ".join(f"`{r}`" for r in RULES) + ".",
          "- Stake economics: stake S buys S/(a+fee) contracts, a win pays S/(a+fee), a loss "
          "costs S, so B' = B + S*(y/(a+fee) - 1) with fee = ceil(7*a*(1-a))/100.",
          "- **Ruin (primary)** = bankroll < $1.00 at any point in the horizon (the $1 minimum "
          "Kalshi order; for the flat rule this is exactly 'bankroll at <redacted>'). Secondary: "
          "P(bankroll <= $0).",
          "- Path construction: within each date/game cluster the bet order is a seeded random "
          "permutation (no intraday timestamps exist); each cluster contributes at most "
          "ceil(200/n_clusters) bets and the members taken from a cluster are re-drawn on every "
          "bootstrap draw, so the draws cover the whole empirical stream rather than a fixed "
          "seed-chosen subset. Clusters are resampled with replacement, concatenated and "
          "truncated to 200; the canonical path is the first 200 bets chronologically.",
          f"- {B_BOOT:,}-draw date-blocked and game-blocked bootstrap paths; 95% CIs are "
          f"second-stage percentile bootstraps ({B_STAGE2:,} resamples) over those draws for "
          "every headline metric.",
          "- Registered tests (BH + Holm over all of them): "
          f"{sum(1 for t in mult if t['family'] == 'p_ruin_delta')} paired P(ruin) delta tests "
          "(stream x cluster x bankroll x non-flat rule vs $1 flat) + "
          f"{sum(1 for t in mult if t['family'] == 'roi_gt0')} frozen-evaluator post-fee ROI>0 "
          "tests. Nothing else carries a p-value.",
          "",
          "## Results per season and pooled",
          "### Realized return distribution per source (whole OOS window)",
          "| Stream | price type | n bets | dates | games | hit rate | mean ask | post-fee ROI | game 95% CI | date 95% CI |",
          "|---|---|---:|---:|---:|---:|---:|---:|---|---|"]
    for name in sorted(summaries):
        s = summaries[name]
        L.append(f"| {name} | {s['price_type']} | {s['n_bets']:,} | {s['n_dates']} | "
                 f"{s['n_gids']} | {s['hit_rate']:.4f} | {s['mean_ask']:.4f} | "
                 f"{fmt_pct(s['roi_post_fee'])} | {fmt_ci(s['roi_post_fee_ci95_game'])} | "
                 f"{fmt_ci(s['roi_post_fee_ci95_date'])} |")

    def ruin_table(cluster):
        rows = []
        for name in sorted(br):
            for rule in RULES:
                cells = []
                for b0 in BANKROLLS:
                    e = br[name][cluster][rule][str(b0)]
                    cells.append(f"{100 * e['p_ruin_lt1']:.1f}% {fmt_ci(e['p_ruin_lt1_ci95'], 1)}")
                rows.append(f"| {name} | `{rule}` | " + " | ".join(cells) + " |")
        return rows

    L += ["",
          f"### P(bankroll < $1) after {HORIZON} bets — date-blocked bootstrap",
          "Cells are point estimate [95% CI]; the CI is the second-stage percentile bootstrap "
          "over the 1,000 date-blocked path draws. For `flat1` this is exactly "
          "P(bankroll at <redacted>).",
          "| Stream | rule | $10 | $25 | $50 |",
          "|---|---|---|---|---|"]
    L += ruin_table("date")
    L += ["",
          f"### P(bankroll < $1) after {HORIZON} bets — game-blocked bootstrap",
          "| Stream | rule | $10 | $25 | $50 |",
          "|---|---|---|---|---|"]
    L += ruin_table("game")

    L += ["",
          "### Median / 5th / 95th percentile bankroll after 200 bets — date-blocked bootstrap",
          "| Stream | rule | start $10 | start $25 | start $50 |",
          "|---|---|---|---|---|"]
    for name in sorted(br):
        for rule in RULES:
            cells = []
            for b0 in BANKROLLS:
                e = br[name]["date"][rule][str(b0)]["checkpoints"]["200"]
                cells.append(f"{e['median']:.2f} [{e['p05']:.2f}, {e['p95']:.2f}] "
                             f"medCI {fmt_ci(e['ci95_median'], 2, pct=False)}")
            L.append(f"| {name} | `{rule}` | " + " | ".join(cells) + " |")

    L += ["",
          "### Median bankroll path (date-blocked bootstrap) at fixed checkpoints",
          "| Stream | rule | start | t=10 | t=25 | t=50 | t=100 | t=150 | t=200 |",
          "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name in sorted(br):
        for rule in RULES:
            for b0 in BANKROLLS:
                e = br[name]["date"][rule][str(b0)]
                mp = e["median_path"]
                cells = [f"{mp[str(pt)]['median']:.2f}" for pt in PATH_POINTS]
                L.append(f"| {name} | `{rule}` | {b0} | " + " | ".join(cells) + " |")

    L += ["",
          "### Activity and execution gap (date-blocked draws)",
          "| Stream | rule | start | activity (share of opportunities bet) | stakes < $1 |",
          "|---|---|---:|---:|---:|"]
    for name in sorted(br):
        for rule in RULES:
            for b0 in BANKROLLS:
                e = br[name]["date"][rule][str(b0)]
                L.append(f"| {name} | `{rule}` | {b0} | {e['activity_rate']:.3f} | "
                         f"{e['sub_dollar_stake_share']:.3f} |")

    L += ["",
          "### Canonical chronological path (deterministic, date order)",
          "The canonical path is the first 200 bets of the stream in chronological order "
          "(one deterministic early-window realisation, not a bootstrap draw), so it can "
          "sit far outside the bootstrap median — read it as 'what the sequence actually "
          "did', not as a central estimate.",
          "| Stream | rule | start | ruined? | bankroll @50 | @100 | @200 |",
          "|---|---|---:|---|---:|---:|---:|"]
    for name in sorted(can):
        for rule in RULES:
            for b0 in BANKROLLS:
                c = can[name]["date"][rule][str(b0)]
                ck = c["checkpoints"]
                L.append(f"| {name} | `{rule}` | {b0} | "
                         f"{'RUIN' if c['p_ruin_lt1'] else 'ok'} | {ck['50']:.2f} | "
                         f"{ck['100']:.2f} | {ck['200']:.2f} |")

    L += ["",
          "## Dec 2026 forward sanity check (zero refit, secondary)",
          f"- Real Kalshi asks, Dec 1-16 2026: n={summaries['forward_dec2026']['n_bets']:,} "
          f"one-row-per-prop-line legs, {summaries['forward_dec2026']['n_dates']} dates; "
          f"post-fee ROI {fmt_pct(summaries['forward_dec2026']['roi_post_fee'])} "
          f"(game CI {fmt_ci(summaries['forward_dec2026']['roi_post_fee_ci95_game'])}; "
          f"date CI {fmt_ci(summaries['forward_dec2026']['roi_post_fee_ci95_date'])}); "
          f"blind recompute **{blind_fwd.get('result')}**.",
          "- Ruin odds on the executable panel (date-blocked): " + "; ".join(
              f"{rule} $10 {100 * br['forward_dec2026']['date'][rule]['10']['p_ruin_lt1']:.0f}%"
              for rule in RULES) + ".",
          "- Approval/calibration features from FBQ-112/116 cannot be re-applied here "
          "(no book-count, move, or meta features), so the forward panel is the *unfiltered* "
          "real-ask stream only.",
          "",
          "## Multiplicity",
          f"- {results['multiplicity']['n_tests']} registered tests: "
          f"{sum(1 for t in mult if t['family'] == 'p_ruin_delta')} paired P(ruin) deltas + "
          f"{sum(1 for t in mult if t['family'] == 'roi_gt0')} ROI>0 tests. "
          f"Minimum BH q={results['multiplicity']['min_q_bh']:.4g}; minimum Holm p="
          f"{results['multiplicity']['min_p_holm']:.4g}; BH-significant "
          f"{results['multiplicity']['n_sig_bh']}, Holm-significant "
          f"{results['multiplicity']['n_sig_holm']}.",
          f"- Resolution note: the smallest p the paired test can return is "
          f"2/({B_STAGE2:,}+1) = {2.0 / (B_STAGE2 + 1):.4g}, while Holm at "
          f"{results['multiplicity']['n_tests']} tests needs p <= "
          f"{0.05 / results['multiplicity']['n_tests']:.3g}; Holm therefore cannot reject "
          "at any attainable p here, so BH q is the operative criterion.",
          f"- Frozen evaluator run for all {len(evals)} variants; canonical predictions for the "
          f"headline slice `efron_pooled` are in `{STEM}_preds.csv`; blind recompute: "
          f"**{blind.get('result')}** (forward panel: **{blind_fwd.get('result')}**).",
          "- Registered P(ruin) delta tests that survive BH (first 15 by q):",
          "| id | estimate | 95% CI | p | BH q | Holm p |",
          "|---|---:|---|---:|---:|---:|"]
    sig = sorted([t for t in mult if t["family"] == "p_ruin_delta"],
                 key=lambda t: t["q_bh"])[:15]
    for t in sig:
        L.append(f"| {t['id']} | {t['estimate']:+.3f} | {fmt_ci(t['ci95'], 1)} | "
                 f"{t['p']:.4g} | {t['q_bh']:.4g} | {t['p_holm']:.4g} |")

    L += ["",
          "## Verdict",
          f"**{v['label']}.** {v['deployable_fix_reason']}",
          f"- Edge gate: {v['edge_gate_pass']} — {v['edge_gate_reason']}.",
          f"- Headline slice `efron_pooled`: n={claims['n']:,}, hit rate={claims['hit_rate']:.4f}, "
          f"post-fee proxy ROI={fmt_pct(claims['roi_post_fee'])}; blind recompute "
          f"**{blind.get('result')}**.",
          f"- Forward (executable) post-fee ROI {fmt_pct(summaries['forward_dec2026']['roi_post_fee'])} "
          f"with game/date CIs {fmt_ci(summaries['forward_dec2026']['roi_post_fee_ci95_game'])} / "
          f"{fmt_ci(summaries['forward_dec2026']['roi_post_fee_ci95_date'])}; no source has a "
          "positive post-fee ROI with both clustered CI lower bounds above 0.",
          "- Policy recommendations only: stake-rule outcomes are reported for the owner; this "
          "study does not recommend overriding the $1-per-bet rule.",
          "",
          "## Why it worked or failed",
          "- The $1 flat rule stakes 10% of a $10 bankroll and 2% of a $50 bankroll per bet, so "
          "its ruin probability is driven by stake-to-bankroll ratio, not by the edge: the "
          "negative post-fee ROI of every measured source converts directly into a runway of "
          "roughly bankroll/expected-loss-per-bet bets.",
          "- 2% fixed-fraction with the Kalshi $1 minimum order is (nearly) the same bet as "
          "$1 flat for bankrolls at or below $50, so it inherits the same ruin odds; the "
          "floorless 2% rule stakes cents and therefore cannot approach $0 within 200 bets - "
          "it survives by betting almost nothing, not by having an edge.",
          "- 0.25-Kelly sized on the calibrated p sits out whenever p <= ask. On the "
          "Efron-approved and NCAAB-calibrated streams the calibrated p is at or below the "
          "proxy ask almost everywhere, so Kelly's activity collapses and its ruin probability "
          "collapses with it; on the forward real-ask panel the provided p straddles the ask "
          "and Kelly bets a fraction of the time.",
          "- In other words the staking rules change the *shape* of the loss (fast ruin versus "
          "slow bleed) but none of them creates an edge: every source still has negative "
          "post-fee ROI, so a larger bankroll is the only real runway extension measured here.",
          "",
          "## Limitations"]
    for x in results["limitations"]:
        L.append(f"- {x}")
    L += ["",
          "## 5-line summary",
          f"1. OOS metric: P(bankroll < $1) after 200 bets, date-blocked, for the primary "
          "Efron-approved stream at $10 / $25 / $50 under `flat1`: "
          + " / ".join(f"{100 * br['efron_pooled']['date']['flat1'][str(b0)]['p_ruin_lt1']:.1f}%"
                       for b0 in BANKROLLS)
          + "; under floorless `ff2pct`: "
          + " / ".join(f"{100 * br['efron_pooled']['date']['ff2pct'][str(b0)]['p_ruin_lt1']:.1f}%"
                       for b0 in BANKROLLS)
          + ".",
          "2. 95% CI (date-blocked, second-stage bootstrap over 1,000 path draws): flat1 $10 "
          + fmt_ci(br['efron_pooled']['date']['flat1']['10']['p_ruin_lt1_ci95'], 1)
          + "; median bankroll @200 flat1 $10 = "
          f"{br['efron_pooled']['date']['flat1']['10']['checkpoints']['200']['median']:.2f} "
          f"[p05 {br['efron_pooled']['date']['flat1']['10']['checkpoints']['200']['p05']:.2f}, "
          f"p95 {br['efron_pooled']['date']['flat1']['10']['checkpoints']['200']['p95']:.2f}].",
          "3. Mechanism: every source is negative post-fee (Efron-approved "
          f"{fmt_pct(summaries['efron_pooled']['roi_post_fee'])}, NCAAB "
          f"{fmt_pct(summaries['ncaab_2025_26']['roi_post_fee'])}, forward real-ask "
          f"{fmt_pct(summaries['forward_dec2026']['roi_post_fee'])}); proportional stakes "
          "survive 200 bets by staking cents, and 0.25-Kelly survives by sitting out when the "
          "calibrated p <= ask.",
          f"4. Verdict: **{v['label']}**; {results['multiplicity']['n_tests']} registered tests, "
          f"min BH q={results['multiplicity']['min_q_bh']:.4g}, min Holm p="
          f"{results['multiplicity']['min_p_holm']:.4g}; blind_recompute "
          f"{blind.get('result')} (forward {blind_fwd.get('result')}).",
          "5. Artifacts: `fbq143_dollar_stake_rule_bankroll_paths.py`, `.json`, `.md`, "
          "`fbq143_dollar_stake_rule_bankroll_paths_preds.csv`; evaluator JSONs in `fbq143_work/eval/`, blind results in "
          "`fbq143_work/blind/`.",
          ""]
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(L))


if __name__ == "__main__":
    main()
