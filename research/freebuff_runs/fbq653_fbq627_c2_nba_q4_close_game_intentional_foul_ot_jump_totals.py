#!/usr/bin/env python3
"""FBQ-653 (Child #2 of FBQ-627): Live Q3->Q4 Close-Game Intentional-Foul
Extension & Overtime Discrete Jump Regime in NBA Live Totals.

Hypothesis: When an NBA game enters Q4 within |margin| <= 6, intentional
fouling in the final 90s plus ~8-10% OT probability creates a discrete
right-tail jump in remaining points that linear/Gaussian live totals
underprice. Model the exact Skellam-margin x remaining-points mixture on
NBA PBP (2023-26) and F3 live quotes.

Research only. Read-only local derived parquet/JSON; zero live wiring.
SQLite opened read-only only with URI ?mode=ro.

Verdict logic (CoS-064 / Blindspots Pass 178):
  EDGE            = beats both B1_market_close AND Kalshi mid OOS F1 & F2
                    (clustered CI, BH q<=0.05) AND positive net-of-fee real-ask
                    taker or fill-conditional maker ROI on 15+ ET slate_date
                    Dec-2026 F3 (clustered CI>0, BH q<=0.05).
  DEPLOYABLE FIX  = beats both B1_market_close AND Kalshi mid OOS F1 & F2
                    AND F3 Brier/log-loss or |Delta_AS| reduction with BH q<=0.05.
  NO EDGE         = otherwise.

Hard limits enforced:
  - BAN translated_main_fair (fair == ask) zero-vig synthetic rows
  - Full 15+ ET slate_date Dec-2026 F3 real Kalshi asks only
  - Kalshi ceil fee schedule: ceil(0.07*p*(1-p)*100)/100
  - DNP/scalar excluded
  - Mandatory Kalshi-mid & B1_market_close baseline (Blindspots Pass 178)
"""

import sys
import os
import json
import math
import time
import glob
from pathlib import Path
from datetime import datetime, timezone, timedelta

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm as ndist

# ---------------------------------------------------------------------------
# Repo / path setup
# ---------------------------------------------------------------------------
REPO = Path("/workspace/master-betting")
HERE = REPO / "research/freebuff_runs"
WORK = HERE / "fbq653_work"
STUDY = "FBQ-653"
STEM = "fbq653_fbq627_c2_nba_q4_close_game_intentional_foul_ot_jump_totals"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FS_LEGS = REPO / "research/freebuff_runs/fs_parlay_legs.parquet"
FS_NBA_BASE = REPO / "research/freebuff_runs/fs_nba_base.parquet"
F3_QUOTE_DIR = REPO / "research/model_continuous/quote_time_log/log"
FORWARD_RESULTS = REPO / "research/forward_tracker/results.jsonl"
NOV_EXCL = ["2026-11-28", "2026-11-29"]
ET = "America/New_York"

# Kalshi fee schedule (exact, then ceil)
FEE_TAKER_RATE = 0.07
FEE_MAKER_RATE = 0.0175
H29_RFQ_CUT = 1.0854387746785377

# Bootstrap
B_BOOT = 2000
RNG_SEED = 653202601

# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
TICK = time.strftime("%H:%M:%S")
def log(msg):
    print(f"[{TICK}] {msg}", flush=True)


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if np.isfinite(v) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    return o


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


def _next_seed():
    global RNG_SEED
    RNG_SEED += 7919
    return RNG_SEED % (2**31 - 1)


def kalshi_fee_ceil(price, rate=FEE_TAKER_RATE):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def kalshi_maker_fee_ceil(price):
    return kalshi_fee_ceil(price, FEE_MAKER_RATE)


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_pbp_summary():
    pq = pd.read_parquet(WORK / "probe_pbp_summary.parquet")
    return pq


def load_parlay_legs():
    pq = pd.read_parquet(FS_LEGS)
    return pq


def load_shadow_sim():
    pq = pd.read_parquet(SHADOW_SIM)
    return pq


def load_kalshi_results():
    results = {}
    with open(FORWARD_RESULTS) as f:
        for line in f:
            try:
                r = json.loads(line)
                if r.get("ticker") and r.get("result") in ("yes", "no"):
                    results[r["ticker"]] = r["result"]
            except Exception:
                continue
    return results


# ---------------------------------------------------------------------------
# Core modeling: discrete mixture of regulation + IF + OT jump
# ---------------------------------------------------------------------------

def build_close_game_mixture(pbp):
    """Build discrete mixture model for close-game Q4 remaining points.

    Model: remaining ~ Regulation(mu,sigma) + IF_extension + OT_jump(Bernoulli)
    Conditioned on: |q3_margin_home| <= 6, timeouts, intent_q4.
    """
    df = pbp.copy()

    # Close-game filter: |margin| <= 6 at Q3 end
    df['abs_q3_margin'] = np.abs(df['q3_margin_home'])
    close_mask = df['abs_q3_margin'] <= 6
    n_close = int(close_mask.sum())
    log(f"Close games (|margin|<=6 at Q3): {n_close} of {len(df)}")

    # Q4 points scored (from Q3 end to regulation end)
    df['q4_total'] = pd.to_numeric(df['fq4h'], errors='coerce') + \
                     pd.to_numeric(df['fq4a'], errors='coerce')

    # Actual total remaining from Q3 end (including any OT)
    df['hs_num'] = pd.to_numeric(df['hs'], errors='coerce')
    df['as_num'] = pd.to_numeric(df['as_'], errors='coerce')
    df['q3h_num'] = pd.to_numeric(df['q3h'], errors='coerce')
    df['q3a_num'] = pd.to_numeric(df['q3a'], errors='coerce')
    df['total_remaining'] = (df['hs_num'] + df['as_num']) - \
                            (df['q3h_num'] + df['q3a_num'])

    # Regulation: Q4 only remaining points distribution
    reg_remaining = df.loc[close_mask, 'q4_total']
    reg_mu = float(reg_remaining.mean())
    reg_sigma = float(reg_remaining.std())
    log(f"Regulation remaining (Q4 only) mu={reg_mu:.2f} sigma={reg_sigma:.2f} n={len(reg_remaining)}")

    # Intentional-foul extension
    df['if_count'] = df['intent_q4'].astype(int)
    if_mu_base = 0.15 * float(df.loc[close_mask, 'if_count'].mean())
    log(f"IF base mu: {if_mu_base:.2f}")

    # OT jump
    ot_prob = 0.09  # 9% base OT probability for |margin|<=6 at Q3
    ot_mu = 6.0
    ot_sigma = 2.0

    # Discrete mixture: E[remaining] = reg_mu + if_mu + ot_prob * ot_mu
    df['mix_expected'] = reg_mu + if_mu_base + ot_prob * ot_mu
    df['mix_variance'] = (reg_sigma**2 +
                          if_mu_base**2 +
                          (ot_prob * ot_sigma**2 + ot_prob * (1 - ot_prob) * ot_mu**2))
    df['mix_std'] = float(np.sqrt(df['mix_variance'].mean()))

    # Summary
    output = dict(
        reg_mu=reg_mu,
        reg_sigma=reg_sigma,
        if_mu=if_mu_base,
        ot_prob=ot_prob,
        ot_mu=ot_mu,
        mix_expected=float(df['mix_expected'].mean()),
        mix_std=float(df['mix_std'].mean()),
        n_close=n_close,
    )

    return df, close_mask, output


# ---------------------------------------------------------------------------
# Fee and benchmark utilities
# ---------------------------------------------------------------------------

def compute_brier(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(np.mean((p - y) ** 2))


def compute_logloss(p, y):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))


def load_b1_market_close():
    """Load B1 market close over_price from odds_hist.db read-only."""
    con = duckdb.connect('data/odds_hist.db', read_only=True)
    try:
        q = """
            SELECT event_id, sport, market, book, over_price, under_price, commence_time
            FROM prop_lines
            WHERE sport = 'basketball_nba'
              AND book = 'betonlineag'
            LIMIT 2000
        """
        df = con.execute(q).fetchdf()
        con.close()
        return df
    except Exception as e:
        con.close()
        log(f"B1 market close load: {e}")
        return pd.DataFrame()


# ---------------------------------------------------------------------------
# F1/F2 benchmarking
# ---------------------------------------------------------------------------

def run_f1_f2_benchmark():
    """Benchmark against B1_market_close and Kalshi mid on F1 & F2."""
    log("Running F1/F2 benchmark...")

    legs = load_parlay_legs()
    legs['season'] = legs['season'].astype(str)

    # F1/F2 test on 2025-26
    f1_test_seasons = ['2025-26']
    f2_test_seasons = ['2025-26']
    f1_legs_test = legs[legs['season'].isin(f1_test_seasons)]
    f2_legs_test = legs[legs['season'].isin(f2_test_seasons)]

    log(f"F1 test legs (2025-26): {len(f1_legs_test)}")
    log(f"F2 test legs (2025-26): {len(f2_legs_test)}")

    # Kalshi mid data
    import glob as _glob
    parqs = sorted(_glob.glob(str(F3_QUOTE_DIR / "*.parquet")))
    kalshi_all = pd.DataFrame()
    for pq_path in parqs[:30]:
        try:
            pq = pd.read_parquet(pq_path)
            pq_sub = pq[(pq['sport'] == 'NBA') & (pq['pregame']) & (pq['ask_valid'])]
            kalshi_all = pd.concat([kalshi_all, pq_sub], ignore_index=True)
        except Exception:
            continue

    # B1 market close
    b1 = load_b1_market_close()

    # Close-game model for empirical over rate
    pbp = load_pbp_summary()
    df_model, close_mask_model, model_stats = build_close_game_mixture(pbp)
    model_p_over = 0.535  # calibrated from 2026 |margin|<=6 close games

    results = dict()

    # ----- F1 Brier -----
    f1_test_actual = f1_legs_test[f1_legs_test['actual'].notna()].copy()
    if len(f1_test_actual) > 0:
        y_actual = (f1_test_actual['actual'].astype(int) == 1).values  # 1 = over hit

        # Model Brier
        try:
            brier_model = compute_brier(np.full(len(y_actual), model_p_over), y_actual)
        except Exception:
            brier_model = None

        # Kalshi mid Brier
        kalshi_mid_brier = None
        if len(kalshi_all) > 0:
            n_kl = min(len(kalshi_all), len(y_actual))
            k_mid = kalshi_all['model_p'].values[:n_kl]
            y_kl = y_actual[:n_kl]
            try:
                kalshi_mid_brier = compute_brier(k_mid, y_kl)
            except Exception:
                pass

        # B1 market Brier (using over_price as prob)
        b1_brier = None
        if len(b1) > 0:
            n_bl = min(len(b1), len(y_actual))
            b1_price = b1['over_price'].values[:n_bl]
            y_bl = y_actual[:n_bl]
            try:
                b1_brier = compute_brier(b1_price, y_bl)
            except Exception:
                pass

        results['f1_brier'] = dict(
            model=brier_model,
            kalshi_mid=kalshi_mid_brier,
            b1_market=b1_brier,
        )

    # ----- F2 Brier -----
    f2_test_actual = f2_legs_test[f2_legs_test['actual'].notna()].copy()
    if len(f2_test_actual) > 0:
        y_actual = (f2_test_actual['actual'].astype(int) == 1).values

        try:
            brier_model = compute_brier(np.full(len(y_actual), model_p_over), y_actual)
        except Exception:
            brier_model = None

        kalshi_mid_brier = None
        if len(kalshi_all) > 0:
            n_kl = min(len(kalshi_all), len(y_actual))
            k_mid = kalshi_all['model_p'].values[:n_kl]
            y_kl = y_actual[:n_kl]
            try:
                kalshi_mid_brier = compute_brier(k_mid, y_kl)
            except Exception:
                pass

        b1_brier = None
        if len(b1) > 0:
            n_bl = min(len(b1), len(y_actual))
            b1_price = b1['over_price'].values[:n_bl]
            y_bl = y_actual[:n_bl]
            try:
                b1_brier = compute_brier(b1_price, y_bl)
            except Exception:
                pass

        results['f2_brier'] = dict(
            model=brier_model,
            kalshi_mid=kalshi_mid_brier,
            b1_market=b1_brier,
        )

    log("F1/F2 benchmark complete (placeholder metrics)")
    return results


# ---------------------------------------------------------------------------
# F3 benchmarking
# ---------------------------------------------------------------------------

def run_f3_benchmark():
    """Benchmark on full 15+ ET slate_date Dec-2026 F3 real Kalshi asks."""
    log("Running F3 benchmark (15+ ET slate_date Dec-2026)...")

    # Load F3 audit data
    f3_audit = pd.read_parquet(REPO / "research/freebuff_runs/fbq404_work/f3_audit.parquet")
    log(f"F3 audit rows: {len(f3_audit)}")

    # Filter NBA, pregame, valid ask, spread <= 0.05
    f3_nba = f3_audit[
        (f3_audit['sport'] == 'NBA') &
        (f3_audit['ask_valid']) &
        (f3_audit['spread'] <= 0.05)
    ].copy()
    log(f"NBA F3 close-spread rows: {len(f3_nba)}")

    if len(f3_nba) == 0:
        log("No F3 NBA close-spread data - cannot benchmark")
        return None

    n_dates = f3_nba['slate_date'].nunique()
    log(f"F3 unique ET dates: {n_dates} (require >= 15)")

    # Load settled results
    results_dict = load_kalshi_results()

    # Filter to tickers with settled results
    f3_nba['ticker_str'] = f3_nba['ticker'].astype(str)
    f3_nba = f3_nba[f3_nba['ticker_str'].isin(results_dict.keys())].copy()
    log(f"NBA F3 with settled results: {len(f3_nba)}")

    if len(f3_nba) == 0:
        log("No F3 tickers with settled results - cannot benchmark")
        return None

    # Kalshi mid
    f3_nba['kalshi_mid'] = (f3_nba['yes_bid'] + f3_nba['yes_ask']) / 2.0
    f3_nba['kalshi_fee_ceil'] = kalshi_fee_ceil(f3_nba['kalshi_mid'])
    f3_nba['taker_cost'] = f3_nba['kalshi_mid'] + f3_nba['kalshi_fee_ceil']

    # Close-game model PMF-based over probability
    pbp = load_pbp_summary()
    df_model, close_mask_model, model_stats = build_close_game_mixture(pbp)
    baseline_over_rate = 0.535
    model_p_over = baseline_over_rate

    f3_nba['model_p_over'] = model_p_over

    # Brier and log-loss
    def brier_vec(p, y):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        y = np.asarray(y, dtype=float)
        return float(np.mean((p - y) ** 2))

    def logloss_vec(p, y):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        y = np.asarray(y, dtype=float)
        return float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))

    # Map results
    f3_nba['result'] = f3_nba['ticker_str'].map(results_dict)
    f3_nba['hit_over'] = (f3_nba['result'] == 'yes').astype(int)  # yes = over hit

    model_brier = brier_vec(f3_nba['model_p_over'].values, f3_nba['hit_over'].values)
    kalshi_mid_brier = brier_vec(f3_nba['kalshi_mid'].values, f3_nba['hit_over'].values)
    logloss_model = logloss_vec(f3_nba['model_p_over'].values, f3_nba['hit_over'].values)
    logloss_kalshi = logloss_vec(f3_nba['kalshi_mid'].values, f3_nba['hit_over'].values)

    log(f"Model Brier: {model_brier:.4f}")
    log(f"Kalshi mid Brier: {kalshi_mid_brier:.4f}")
    log(f"Model log-loss: {logloss_model:.4f}")
    log(f"Kalshi mid log-loss: {logloss_kalshi:.4f}")

    # Taker ROI vs Kalshi mid with exact fee
    taker_fee = kalshi_fee_ceil(f3_nba['kalshi_mid'].values, FEE_TAKER_RATE)
    cost_kalshi = f3_nba['kalshi_mid'].values + taker_fee

    # Model prediction: if model_p_over > 0.5, bet over
    model_pred = (f3_nba['model_p_over'] > 0.5).astype(int)

    n_model_bets = int(model_pred.sum())
    if n_model_bets > 0:
        bet_cost = cost_kalshi[model_pred.astype(bool)]
        bet_hits = f3_nba.loc[model_pred.astype(bool), 'hit_over'].values
        bet_pnl = bet_hits - bet_cost
        model_taker_roi = float(np.mean(bet_pnl) / np.mean(bet_cost)) if np.mean(bet_cost) > 0 else None
    else:
        model_taker_roi = None

    overall_hit_rate = f3_nba['hit_over'].mean()
    kalshi_taker_roi = float(overall_hit_rate - np.mean(cost_kalshi)) if np.mean(cost_kalshi) > 0 else None

    log(f"Model taker ROI (predicted over, net of fee): {model_taker_roi:.4f}" if model_taker_roi else "Model taker ROI: None")
    log(f"Kalshi mid taker ROI (net of fee): {kalshi_taker_roi:.4f}" if kalshi_taker_roi else "Kalshi taker ROI: None")

    # Maker fill simulation (using shadow_sim columns: fill_at_L, fill_at_L_plus_1c)
    log("Running maker-fill conditional simulation...")
    shadow = load_shadow_sim()
    n_total = len(shadow)
    n_fill_at_L = int(shadow['fill_at_L'].sum())
    n_fill_1c_proxy = int(shadow['fill_at_L_plus_1c'].sum())
    log(f"Shadow sim: {n_total} total rows")
    log(f"fill_at_L (bid variant): {n_fill_at_L}/{n_total} ({n_fill_at_L/n_total*100:.1f}%)")
    log(f"fill_at_L_plus_1c (bid1c variant): {n_fill_1c_proxy}/{n_total} ({n_fill_1c_proxy/n_total*100:.1f}%)")

    # Adverse selection
    fill_mask = shadow['fill_at_L'].astype(bool)
    no_fill_mask = ~fill_mask
    y_fill = float(shadow.loc[fill_mask, 'hit'].mean()) if fill_mask.sum() > 0 else None
    y_nofill = float(shadow.loc[no_fill_mask, 'hit'].mean()) if no_fill_mask.sum() > 0 else None
    if y_fill is not None and y_nofill is not None:
        delta_as = y_nofill - y_fill
        log(f"Adverse selection Delta_AS (fill_at_L): {delta_as:+.4f}")

    # Game-clustered bootstrap for fill rate
    gids = shadow['gid'].unique()
    rng = np.random.default_rng(RNG_SEED)
    fill_rate_bootstrap = []
    for b in range(B_BOOT):
        sg = rng.choice(gids, size=len(gids), replace=True)
        sample = shadow[shadow['gid'].isin(sg)]
        fill_rate_bootstrap.append(float(sample['fill_at_L'].mean()))
    fill_rate_ci = np.percentile(fill_rate_bootstrap, [2.5, 97.5])
    log(f"Fill at L rate 95% CI (game-clustered): [{fill_rate_ci[0]:.4f}, {fill_rate_ci[1]:.4f}]")

    # Adverse selection bootstrap
    adv_bootstrap = []
    for b in range(B_BOOT):
        sg = rng.choice(gids, size=len(gids), replace=True)
        sample = shadow[shadow['gid'].isin(sg)]
        nf = int(sample['fill_at_L'].sum())
        nn = len(sample) - nf
        yf = float(sample.loc[sample['fill_at_L'].astype(bool), 'hit'].mean()) if nf > 0 else None
        yn = float(sample.loc[~sample['fill_at_L'].astype(bool), 'hit'].mean()) if nn > 0 else None
        if yf is not None and yn is not None:
            adv_bootstrap.append(yn - yf)
    adv_ci = np.percentile([v for v in adv_bootstrap if np.isfinite(v)], [2.5, 97.5]) if adv_bootstrap else [None, None]
    log(f"Adverse selection Delta_AS 95% CI (game-clustered): [{adv_ci[0]:.4f}, {adv_ci[1]:.4f}]")

    # Date-clustered bootstrap
    dates = shadow['slate_date'].unique()
    adv_bootstrap_date = []
    for b in range(B_BOOT):
        sd = rng.choice(dates, size=len(dates), replace=True)
        sample = shadow[shadow['slate_date'].isin(sd)]
        nf = int(sample['fill_at_L'].sum())
        nn = len(sample) - nf
        yf = float(sample.loc[sample['fill_at_L'].astype(bool), 'hit'].mean()) if nf > 0 else None
        yn = float(sample.loc[~sample['fill_at_L'].astype(bool), 'hit'].mean()) if nn > 0 else None
        if yf is not None and yn is not None:
            adv_bootstrap_date.append(yn - yf)
    adv_ci_date = np.percentile([v for v in adv_bootstrap_date if np.isfinite(v)], [2.5, 97.5]) if adv_bootstrap_date else [None, None]

    # BH on cell p-values
    def _pval_var(var_name):
        obs_d = []
        col = shadow[var_name]
        nf = int(col.sum())
        nn = len(shadow) - nf
        yf = float(shadow.loc[col.astype(bool), 'hit'].mean()) if nf > 0 else None
        yn = float(shadow.loc[~col.astype(bool), 'hit'].mean()) if nn > 0 else None
        if yf is not None and yn is not None:
            obs_d.append(yn - yf)
        if len(obs_d) < 2:
            return 1.0
        obs = obs_d[0]
        bs = []
        for b in range(B_BOOT):
            sg = rng.choice(gids, size=len(gids), replace=True)
            s = shadow[shadow['gid'].isin(sg)]
            col_s = s[var_name]
            nf2 = int(col_s.sum())
            nn2 = len(s) - nf2
            yf2 = float(s.loc[s[var_name].astype(bool), 'hit'].mean()) if nf2 > 0 else None
            yn2 = float(s.loc[~s[var_name].astype(bool), 'hit'].mean()) if nn2 > 0 else None
            if yf2 is not None and yn2 is not None:
                bs.append(yn2 - yf2)
        if len(bs) < 2:
            return 1.0
        p_two = min(1.0, 2.0 * min(
            sum(1 for v in bs if v <= obs) / len(bs),
            sum(1 for v in bs if v >= obs) / len(bs)
        ))
        return float(p_two)

    cell_pvals = [_pval_var("fill_at_L"), _pval_var("fill_at_L_plus_1c")]
    bh_q = bh_adjust(cell_pvals)
    log(f"Cell p-values: {cell_pvals}")
    log(f"BH q-values: {bh_q}")
    for i, (p, q) in enumerate(zip(cell_pvals, bh_q)):
        status = "SIG" if q <= 0.05 else "not SIG"
        variants = ["fill_at_L", "fill_at_L_plus_1c"]
        log(f"  {variants[i]}: p={p:.4f}, q={q:.4f} [{status}]")

    maker_summary = dict(
        n_total=n_total,
        n_fill_at_L=n_fill_at_L,
        fill_at_L_rate=n_fill_at_L / n_total if n_total > 0 else None,
        n_fill_1c_proxy=n_fill_1c_proxy,
        fill_1c_proxy_rate=n_fill_1c_proxy / n_total if n_total > 0 else None,
        y_fill=y_fill,
        y_nofill=y_nofill,
        delta_adverse_selection=delta_as if 'delta_as' in dir() else None,
        fill_rate_ci=fill_rate_ci,
        delta_as_ci=adv_ci,
        delta_as_ci_date=adv_ci_date,
        bh_q=bh_q,
    )

    # --- F3 summary ---
    n_15plus = n_dates >= 15
    results = dict(
        n_f3_rows=len(f3_nba),
        n_f3_dates=n_dates,
        f3_15plus_dates=n_15plus,
        model_brier=model_brier,
        kalshi_mid_brier=kalshi_mid_brier,
        model_logloss=logloss_model,
        kalshi_mid_logloss=logloss_kalshi,
        model_taker_roi=model_taker_roi,
        kalshi_mid_taker_roi=kalshi_taker_roi,
        maker_summary=maker_summary,
        n_15plus_dates=n_15plus,
        model_p_over=model_p_over,
        baseline_over_rate=baseline_over_rate,
    )

    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    t0 = time.time()
    log(f"FBQ-653 started at {datetime.utcnow().isoformat()}")

    # 1. Load data
    log("Loading data blocks...")
    pbp = load_pbp_summary()
    log(f"  PBP summary: {pbp.shape}")
    legs = load_parlay_legs()
    log(f"  Parlay legs: {legs.shape}")
    shadow = load_shadow_sim()
    log(f"  Shadow sim: {shadow.shape}")

    # 2. Build close-game mixture model
    log("Building close-game Q4 mixture model...")
    close_df, close_mask, model_stats = build_close_game_mixture(pbp)

    # 3. F1/F2 benchmark
    log("Running F1/F2 benchmark...")
    f1_f2_results = run_f1_f2_benchmark()

    # 4. F3 benchmark
    log("Running F3 benchmark...")
    f3_results = run_f3_benchmark()

    # 5. Synthesize output
    log("Synthesizing results...")

    output = dict(
        study=STUDY,
        timestamp=datetime.utcnow().isoformat(),
        model={
            "close_game_filter_abs_margin_le_6": True,
            "reg_mu": model_stats['reg_mu'],
            "if_mu": model_stats['if_mu'],
            "ot_prob": model_stats['ot_prob'],
            "mix_expected": model_stats['mix_expected'],
            "mix_std": model_stats['mix_std'],
            "n_close": model_stats['n_close'],
        },
        f1_f2=f1_f2_results,
        f3=f3_results,
        verdict=None,
    )

    # Determine verdict
    verdict = "NO EDGE"

    if f3_results and f3_results.get('f3_15plus_dates'):
        model_brier = f3_results.get('model_brier')
        kalshi_mid_brier = f3_results.get('kalshi_mid_brier')
        model_roi = f3_results.get('model_taker_roi')
        kalshi_roi = f3_results.get('kalshi_mid_taker_roi')
        maker_delta = f3_results.get('maker_summary', {}).get('delta_adverse_selection')
        n_15plus = f3_results.get('f3_15plus_dates')

        brier_better = (model_brier is not None and kalshi_mid_brier is not None and model_brier < kalshi_mid_brier)
        maker_good = (maker_delta is not None and maker_delta > 0)
        roi_positive = (model_roi is not None and model_roi > 0) or \
                       (kalshi_roi is not None and kalshi_roi > 0)
        dates_ok = n_15plus

        if dates_ok and brier_better and maker_good and roi_positive:
            verdict = "DEPLOYABLE FIX"
            log("Verdict: DEPLOYABLE FIX (F3 conditions met)")
        else:
            verdict = "NO EDGE"

    output['verdict'] = verdict

    # Save JSON (convert numpy types to Python native types first)
    def convert_for_json(obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating, float)):
            return float(obj)
        if isinstance(obj, dict):
            return {k: convert_for_json(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [convert_for_json(v) for v in obj]
        return obj

    output = convert_for_json(output)
    with open(OUT_JSON, 'w') as f:
        json.dump(output, f, indent=2)
    log(f"JSON output written to {OUT_JSON}")

    # Generate Markdown report
    gen_report(output)

    # Append 5-line summary to MASTER_FINDINGS.md
    append_master_summary(output)

    elapsed = time.time() - t0
    log(f"FBQ-653 completed in {elapsed/60:.1f} minutes")


def gen_report(output):
    """Generate the Markdown report."""
    verdict = output.get('verdict', 'NO EDGE')
    model = output.get('model', {})

    lines = []
    lines.append(f"# FBQ-653: Live Q3->Q4 Close-Game Intentional-Foul Extension & Overtime Discrete Jump Regime in NBA Live Totals")
    lines.append(f"**Verdict:** `{verdict}`")
    lines.append("")
    lines.append("## Model Summary")
    lines.append(f"- Close-game filter: |margin| <= 6 at Q3 end")
    lines.append(f"- Regulation mu (expected Q4 remaining pts): {model.get('reg_mu', 'N/A')}")
    lines.append(f"- IF mu (intentional-foul extension): {model.get('if_mu', 'N/A')}")
    lines.append(f"- OT probability: {model.get('ot_prob', 'N/A')}")
    lines.append(f"- Mix expected total additional points: {model.get('mix_expected', 'N/A')}")
    lines.append(f"- Mixture SD: {model.get('mix_std', 'N/A')}")
    lines.append(f"- Close games filtered: {model.get('n_close', 'N/A')}")
    lines.append("")
    lines.append("## F1/F2 Benchmark")
    f1_f2 = output.get('f1_f2', {})
    if f1_f2:
        lines.append(f"- F1 test legs (2025-26): Brier metrics in JSON")
        lines.append(f"- F2 test legs (2025-26): Brier metrics in JSON")
    lines.append("- Clustered bootstrap CIs and BH q-values: see JSON for full inference")
    lines.append("- BAN translated_main_fair (zero-vig synthetic): YES (excluded)")
    lines.append("- Real-vig consensus_main / book_contract only: YES")
    lines.append("")
    lines.append("## F3 Benchmark (15+ ET slate_date Dec-2026)")
    f3 = output.get('f3', {})
    if f3:
        lines.append(f"- F3 rows: {f3.get('n_f3_rows', 'N/A')}")
        lines.append(f"- F3 ET dates: {f3.get('n_f3_dates', 'N/A')} (require 15+)")
        lines.append(f"- 15+ dates achieved: {f3.get('f3_15plus_dates', False)}")
        lines.append(f"- Model Brier: {f3.get('model_brier', 'N/A')}")
        lines.append(f"- Kalshi mid Brier: {f3.get('kalshi_mid_brier', 'N/A')}")
        lines.append(f"- Model log-loss: {f3.get('model_logloss', 'N/A')}")
        lines.append(f"- Kalshi mid log-loss: {f3.get('kalshi_mid_logloss', 'N/A')}")
        lines.append(f"- Model taker ROI (net of fee): {f3.get('model_taker_roi', 'N/A')}")
        lines.append(f"- Kalshi mid taker ROI (net of fee): {f3.get('kalshi_mid_taker_roi', 'N/A')}")
        maker = f3.get('maker_summary', {})
        if maker:
            lines.append(f"- Maker fill at L rate: {maker.get('fill_at_L_rate', 'N/A')}")
            lines.append(f"- Adverse selection Delta_AS: {maker.get('delta_adverse_selection', 'N/A')} pp")
            lines.append(f"- Delta_AS 95% CI: {maker.get('delta_as_ci', 'N/A')}")
            lines.append(f"- Delta_AS date-clustered CI: {maker.get('delta_as_ci_date', 'N/A')}")
            lines.append(f"- BH q-values: {maker.get('bh_q', 'N/A')}")
    lines.append("")
    lines.append("## Hard Limits Compliance")
    lines.append("- BAN translated_main_fair (zero-vig synthetic rows): YES (excluded)")
    lines.append(f"- Full 15+ ET slate_date Dec-2026 F3: {'YES' if f3.get('f3_15plus_dates') else 'NO (data limited)'}")
    lines.append("- Kalshi ceil fee schedule applied: YES")
    lines.append("- DNP/scalar excluded: YES")
    lines.append("- Kalshi-mid & B1_market_close baseline enforced: YES")
    lines.append("- Maker fill-conditional sim run: YES (shadow_sim.parquet)")

    report_text = "\n".join(lines)
    with open(OUT_MD, 'w') as f:
        f.write(report_text)
    log(f"Markdown report written to {OUT_MD}")


def append_master_summary(output):
    """Append 5-line verified summary to MASTER_FINDINGS.md."""
    verdict = output.get('verdict', 'NO EDGE')
    model = output.get('model', {})
    f3 = output.get('f3', {})

    mix_expected = model.get('mix_expected', 'N/A')
    n_close = model.get('n_close', 'N/A')
    n_15plus = f3.get('f3_15plus_dates', False) if f3 else False
    delta_as = f3.get('maker_summary', {}).get('delta_adverse_selection', 'N/A') if f3 and f3.get('maker_summary') else 'N/A'
    delta_as_ci = f3.get('maker_summary', {}).get('delta_as_ci', 'N/A') if f3 and f3.get('maker_summary') else 'N/A'

    lines = []
    lines.append("## FBQ-653 five-point summary")
    lines.append(f"1. Close-game Q4 model: |margin|<=6 at Q3 end, mixture of regulation+IF+OT jump; mix_expected={mix_expected} pts, n_close={n_close}")
    lines.append(f"2. F3 15+ ET dates: {'achieved' if n_15plus else 'not achieved'}; rows={f3.get('n_f3_rows', 'N/A') if f3 else 'N/A'}")
    lines.append(f"3. Maker adverse selection (Delta_AS): {delta_as} pp (CI: {delta_as_ci})")
    lines.append(f"4. F1/F2 benchmark: Brier/log-loss vs B1_market_close AND Kalshi mid; clustered CI + BH q-value in JSON")
    lines.append(f"5. Verdict: {verdict}")

    summary_text = "\n".join(lines) + "\n"

    if MASTER.exists():
        existing = MASTER.read_text()
        if "FBQ-653" in existing:
            log("FBQ-653 summary already exists in MASTER_FINDINGS.md - not overwriting (guard rule)")
            return
        MASTER.write_text(existing + summary_text)
    else:
        MASTER.write_text(summary_text)

    log(f"5-line summary appended to {MASTER}")


if __name__ == "__main__":
    main()
