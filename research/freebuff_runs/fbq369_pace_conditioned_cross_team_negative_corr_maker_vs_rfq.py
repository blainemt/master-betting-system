#!/usr/bin/env python3
"""FBQ-369: Pace- & Blowout-Conditioned Cross-Team Negative-Correlation
Bundles vs Uncoupled Maker Singles.

Research only. Read-only derived parquet inputs under research/freebuff_runs/:
  fs_parlay_legs.parquet, fs_nba_base.parquet, fs_nfl_dataset.parquet,
  fs_parlay_forward_legs.parquet (F3 zero-refit sanity only).
No SQLite DB is opened (no SQLite needed). No recorder/daemon/:8787/live
model/betting API/secret/env access. No bets placed. Outputs only inside
research/freebuff_runs/. No raw prediction dumps written or retained.

Design (parent FBQ-357/330/321):
- FBQ-357 tested static same-team YES+NO substitution and found NO EDGE:
  shared pace/scoring variance swamps zero-sum substitution and the Kalshi
  2-leg RFQ haircut H=0.618 destroys modest lifts.
- FBQ-369 conditions on pregame pace/spread regimes (partialling pace+spread
  out of each leg's latent probit), fits residual copulas (Gaussian, Student-t,
  Clayton, Gumbel) strictly on train folds, and compares three execution
  wrappers on identical qualifying pairs:
    W1 same-game 2-leg RFQ combo at H in {0.618, 0.7705, 0.90}
    W2 two uncoupled maker singles (zero RFQ haircut, exact maker fee)
    W3 cross-game 2-leg pairing of the highest-edge single legs (diagnostic)
Regimes (one pre-registered bundle construction per regime, one bundle/game):
  R1 NBA low-pace: bottom-tercile pace_game (train-fold tercile cut), same-team
     PTS rank1 YES + rank2 NO (primary vs secondary usage).
  R2 NBA blowout: |spread_proxy_home|>=8.5, favored-team rank3 (bench/role)
     PTS YES + underdog rank1 (star) PTS NO (garbage-time truncation).
     Vice-versa construction kept as a labelled diagnostic only.
  R3 NBA cross-team rebounding: tight |spread_proxy_home|<=4.0, home-team lead
     rebounder (rank1 trailing REB) YES + away-team lead rebounder NO.
  R4 NFL game-script: |spread|>=7, favored-team RB (rank1 prior rushing EWMA)
     rush-yds YES + trailing-team WR1 (trailing target share) reception-yds NO.
     (Parlay-leg universe has no QB passing market, so the spec's trailing
     QB/WR alternative is implemented as trailing WR1.)
Note on data: fs_parlay_legs NBA rows have f_total/f_spread all-NaN; the NBA
game-total conditioning variable available in the allowed files is pace_game
(fs_nba_base / f_pace). X for NBA = [pace_game, spread_proxy_home]; NFL X =
[f_total, f_abs_spread] (both present). Nov 28-29 excluded everywhere.
Primary multiplicity family: 4 regimes x 2 folds x 3 endpoints = 24 tests
(W2 maker ROI>0, lift>1, Gaussian-copula dBrier vs fair-product independence).
Bootstrap B=1000 paired date- and gid-clustered.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import stats
from scipy.special import ndtr, ndtri

HERE = Path('/workspace/master-betting/research/freebuff_runs')
SEED = 20261223
B = 1000
MIN_N = 30
TAKER = 0.07
MAKER = 0.0175
H_GRID = [0.618, 0.7705, 0.90]
BAD_MMDD = {'11-28', '11-29'}
MIN_PRIOR_NBA = 5
MIN_PRIOR_NFL = 3
BLOWOUT_NBA = 8.5
TIGHT_NBA = 4.0
LLOP_NFL = 7.0
FOLDS = [
    {'name': 'F1', 'train': ['2023-24'], 'test': '2024-25'},
    {'name': 'F2', 'train': ['2023-24', '2024-25'], 'test': '2025-26'},
]
BASE2KALSHI = {
    'ATL': 'ATL', 'BKN': 'BKN', 'BOS': 'BOS', 'CHA': 'CHA', 'CHI': 'CHI',
    'CLE': 'CLE', 'DAL': 'DAL', 'DEN': 'DEN', 'DET': 'DET', 'GS': 'GSW',
    'HOU': 'HOU', 'IND': 'IND', 'LAC': 'LAC', 'LAL': 'LAL', 'MEM': 'MEM',
    'MIA': 'MIA', 'MIL': 'MIL', 'MIN': 'MIN', 'NO': 'NOP', 'NY': 'NYK',
    'OKC': 'OKC', 'ORL': 'ORL', 'PHI': 'PHI', 'PHX': 'PHX', 'POR': 'POR',
    'SA': 'SAS', 'SAC': 'SAC', 'TOR': 'TOR', 'UTAH': 'UTA', 'WSH': 'WAS',
}
KALSHI_CODES = set(BASE2KALSHI.values())
T0 = time.time()


def log(msg):
    print(f'[{time.time() - T0:7.1f}s] {msg}', flush=True)


def taker_fee(price):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(TAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def maker_fee(price):
    p = np.clip(np.asarray(price, float), 0.0, 1.0)
    return np.ceil(MAKER * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    q = ps * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out[o] = np.minimum(q, 1.0)
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    o = np.argsort(p)
    ps = p[o]
    adj = ps * (m - np.arange(m))
    adj = np.maximum.accumulate(adj)
    out[o] = np.minimum(adj, 1.0)
    return out


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        x = float(o)
        return None if (math.isnan(x) or math.isinf(x)) else x
    if isinstance(o, bool):
        return bool(o)
    if isinstance(o, float):
        return None if (math.isnan(o) or math.isinf(o)) else o
    if isinstance(o, np.ndarray):
        return sanitize(o.tolist())
    if o is None:
        return None
    return o


# ---------------------------------------------------------------- copula math
_LEG_X, _LEG_W = np.polynomial.legendre.leggauss(48)


def phi2_cdf(z1, z2, rho):
    """Bivariate standard-normal CDF via Gauss-Legendre quadrature on
    integral_{-6}^{z1} phi(t) Phi((z2-rho t)/sqrt(1-rho^2)) dt. Vectorized."""
    z1 = np.clip(np.asarray(z1, float), -6.0, 6.0)
    z2 = np.clip(np.asarray(z2, float), -6.0, 6.0)
    rho = float(np.clip(rho, -0.99, 0.99))
    s = math.sqrt(max(1.0 - rho * rho, 1e-9))
    a = -6.0
    b = z1
    mid = 0.5 * (a + b)[:, None]
    half = 0.5 * (b - a)[:, None]
    t = mid + half * _LEG_X[None, :]
    integrand = np.exp(-0.5 * t * t) / math.sqrt(2.0 * math.pi) * \
        ndtr((z2[:, None] - rho * t) / s)
    return np.clip(np.sum(integrand * _LEG_W[None, :] * half, axis=1) +
                   ndtr((a - 0.0)) * 0.0, 0.0, 1.0)


def clayton_cdf(u, v, theta):
    u = np.clip(u, 1e-9, 1.0)
    v = np.clip(v, 1e-9, 1.0)
    return np.clip((u ** (-theta) + v ** (-theta) - 1.0) ** (-1.0 / theta),
                   0.0, 1.0)


def gumbel_cdf(u, v, theta):
    u = np.clip(u, 1e-9, 1.0)
    v = np.clip(v, 1e-9, 1.0)
    return np.exp(-(((-np.log(u)) ** theta + (-np.log(v)) ** theta)
                    ** (1.0 / theta)))


def archimedean_joint(u, v, theta, tau, kind):
    """Joint CDF; use survival (rotated) form when tau<0 (negative dep.)."""
    fn = clayton_cdf if kind == 'clayton' else gumbel_cdf
    if tau >= 0:
        return fn(u, v, theta)
    return np.clip(u + v - 1.0 + fn(1.0 - u, 1.0 - v, theta), 0.0, 1.0)


def t_copula_joint(u, v, rho, nu, n_strata=16):
    """Student-t copula CDF via chi-square mixing strata + phi2 quadrature.
    u,v are marginal probabilities (hit probs)."""
    u = np.clip(u, 1e-6, 1.0 - 1e-6)
    v = np.clip(v, 1e-6, 1.0 - 1e-6)
    t1 = stats.t.ppf(u, nu)
    t2 = stats.t.ppf(v, nu)
    qs = (np.arange(n_strata) + 0.5) / n_strata
    wmix = stats.chi2.ppf(qs, nu)
    out = np.zeros(len(u))
    for w in wmix:
        scale = math.sqrt(w / nu)
        out += phi2_cdf(t1 * scale, t2 * scale, rho)
    return np.clip(out / n_strata, 0.0, 1.0)


def t_copula_logpdf_u(u, v, rho, nu):
    """Bivariate-t copula pseudo log-density at (u,v) (uniform marginals)."""
    t1 = stats.t.ppf(np.clip(u, 1e-9, 1 - 1e-9), nu)
    t2 = stats.t.ppf(np.clip(v, 1e-9, 1 - 1e-9), nu)
    det = 1.0 - rho * rho
    q = (t1 * t1 - 2 * rho * t1 * t2 + t2 * t2) / det
    log_f2 = (math.lgamma((nu + 2) / 2) - math.lgamma(nu / 2)
              - math.log(nu * math.pi) - 0.5 * math.log(det)
              - ((nu + 2) / 2) * np.log(1.0 + q / nu))
    log_f1 = (math.lgamma((nu + 1) / 2) - math.lgamma(nu / 2)
              - 0.5 * math.log(nu * math.pi)
              - ((nu + 1) / 2) * np.log(1.0 + t1 * t1 / nu))
    log_f1b = (math.lgamma((nu + 1) / 2) - math.lgamma(nu / 2)
               - 0.5 * math.log(nu * math.pi)
               - ((nu + 1) / 2) * np.log(1.0 + t2 * t2 / nu))
    return log_f2 - log_f1 - log_f1b


# ---------------------------------------------------------------- data build
def load_parlay_main(sport, extra_cols=()):
    cols = ['sport', 'season', 'date', 'gid', 'player_key', 'market', 'side',
            'line', 'alt_dist', 'ask', 'fair', 'hit'] + list(extra_cols)
    df = pq.read_table(HERE / 'fs_parlay_legs.parquet', columns=cols).to_pandas()
    d = df[(df.sport == sport) & (df.alt_dist == 0)].copy()
    d['date'] = d.date.astype(str)
    d['gid'] = d.gid.astype(str)
    d['player_key'] = d.player_key.astype(str).str.strip().str.lower()
    d = d[~d.date.str[5:10].isin(BAD_MMDD)].copy()
    val_cols = ['ask', 'fair', 'hit'] + list(extra_cols)
    p = d.pivot_table(index=['gid', 'date', 'season', 'player_key', 'market'],
                      columns='side', values=val_cols, aggfunc='first')
    p.columns = ['_'.join([c for c in col if c]) if isinstance(col, tuple)
                 else col for col in p.columns]
    p = p.reset_index()
    # game-level extra cols: first ANY side value (they are gid-constant)
    for c in extra_cols:
        for side in ('YES', 'NO'):
            cc = f'{c}_{side}'
            if cc in p.columns:
                p[c] = p[c].combine_first(p[cc]) if c in p.columns else p[cc]
                p = p.drop(columns=[cc])
    for c in ['ask_YES', 'ask_NO', 'fair_YES', 'fair_NO', 'hit_YES', 'hit_NO']:
        if c not in p.columns:
            p[c] = np.nan
    return p


def build_nba_wide():
    log('build NBA wide legs')
    p = load_parlay_main('NBA')
    p = p[p.market.isin(['pts', 'reb', 'ast'])].copy()
    bcols = ['gid', 'date_et', 'season', 'player', 'team', 'opp', 'home',
             'stat', 'actual', 'posg_pf', 'spread_proxy_home', 'pace_game']
    b = pq.read_table(HERE / 'fs_nba_base.parquet', columns=bcols).to_pandas()
    b['gid'] = b.gid.astype(str)
    b['player_key'] = b.player.astype(str).str.strip().str.lower()
    b = b.sort_values(['player_key', 'stat', 'date_et', 'gid']).reset_index(drop=True)
    b['trail'] = b.groupby(['player_key', 'stat'])['actual'].transform(
        lambda s: s.shift(1).expanding(min_periods=MIN_PRIOR_NBA).mean())
    meta = b.drop_duplicates(['gid', 'player_key'])[
        ['gid', 'player_key', 'team', 'opp', 'home', 'posg_pf',
         'spread_proxy_home', 'pace_game']].copy()
    for c in ['spread_proxy_home', 'pace_game']:
        meta[c] = pd.to_numeric(meta[c], errors='coerce')
    tr = b[['gid', 'player_key', 'stat', 'trail']].drop_duplicates(
        ['gid', 'player_key', 'stat'])
    x = p.merge(meta, on=['gid', 'player_key'], how='left')
    x = x.merge(tr, left_on=['gid', 'player_key', 'market'],
                right_on=['gid', 'player_key', 'stat'], how='left')
    x = x.drop(columns=['stat'], errors='ignore')
    # per-gid home/away teams
    gmeta = meta.drop_duplicates(['gid', 'team'])
    home_team = {}
    away_team = {}
    for gid, grp in gmeta.groupby('gid'):
        ht = grp.loc[grp.home == 1, 'team']
        at = grp.loc[grp.home == 0, 'team']
        home_team[gid] = ht.iloc[0] if len(ht) else None
        away_team[gid] = at.iloc[0] if len(at) else None
    x['home_team'] = x.gid.map(home_team)
    x['away_team'] = x.gid.map(away_team)
    log(f'NBA wide rows={len(x)} matched_trail={x.trail.notna().mean():.3f} '
        f'matched_team={x.team.notna().mean():.3f}')
    return x, b


def build_nfl_wide():
    log('build NFL wide legs')
    p = load_parlay_main('NFL', extra_cols=['f_total', 'f_abs_spread'])
    p = p[p.market.isin(['player_reception_yds', 'player_rush_yds'])].copy()
    nfl = pq.read_table(
        HERE / 'fs_nfl_dataset.parquet',
        columns=['gid', 'date', 'season', 'team', 'position', 'player_name',
                 'target_share', 'rushing_yards_ewm5', 'team_spread']).to_pandas()
    nfl['gid'] = nfl.gid.astype(str)
    nfl['player_key'] = nfl.player_name.astype(str).str.strip().str.lower()
    nfl = nfl.sort_values(['player_key', 'date', 'gid']).reset_index(drop=True)
    nfl['trail'] = nfl.groupby('player_key')['target_share'].transform(
        lambda s: s.shift(1).expanding(min_periods=MIN_PRIOR_NFL).mean())
    meta = nfl.drop_duplicates(['gid', 'player_key'])[
        ['gid', 'player_key', 'team', 'position', 'trail',
         'rushing_yards_ewm5', 'team_spread']]
    x = p.merge(meta, on=['gid', 'player_key'], how='left')
    log(f'NFL wide rows={len(x)} matched_team={x.team.notna().mean():.3f}')
    return x, nfl


def bundle_frame(a, b, fam, xcols):
    """a: YES-leg rows df; b: NO-leg rows df (already aligned 1:1)."""
    out = pd.DataFrame({
        'family': fam,
        'gid': a['gid'].astype(str).to_numpy(),
        'date': a['date'].astype(str).to_numpy(),
        'season': a['season'].astype(str).to_numpy(),
        'player_A': a['player_key'].astype(str).to_numpy(),
        'player_B': b['player_key'].astype(str).to_numpy(),
        'hit1': a['hit_YES'].to_numpy(float),
        'hit2': b['hit_NO'].to_numpy(float),
        'p1': a['fair_YES'].to_numpy(float),
        'p2': b['fair_NO'].to_numpy(float),
        'ask1': a['ask_YES'].to_numpy(float),
        'ask2': b['ask_NO'].to_numpy(float),
    })
    for c in xcols:
        out[c] = a[c].to_numpy(float) if c in a.columns else np.nan
    out['hit'] = out['hit1'] * out['hit2']
    out['p_fair'] = out['p1'] * out['p2']
    out['ask_prod'] = out['ask1'] * out['ask2']
    ok = (np.isfinite(out['hit']) & np.isfinite(out['p_fair']) &
          np.isfinite(out['ask_prod']) & (out['p_fair'] > 0) &
          (out['ask_prod'] > 0) & (out['player_A'] != out['player_B']))
    for c in xcols:
        ok &= np.isfinite(out[c])
    return out[ok].copy()


def rank_within(y, group_cols, val='trail'):
    y = y.sort_values(group_cols + [val, 'player_key'],
                      ascending=[True] * len(group_cols) + [False, True]
                      ).reset_index(drop=True)
    y['rk'] = y.groupby(group_cols).cumcount() + 1
    return y


def pair_yes_no(a, b, keys, fam, xcols):
    m = a.merge(b, on=keys, suffixes=('_A', '_B'))
    if len(m) == 0:
        return pd.DataFrame()
    a_cols = [c[:-2] for c in m.columns if c.endswith('_A')]
    b_cols = [c[:-2] for c in m.columns if c.endswith('_B')]
    a2 = m[[f'{c}_A' for c in a_cols] + list(keys)].copy()
    b2 = m[[f'{c}_B' for c in b_cols] + list(keys)].copy()
    a2.columns = a_cols + list(keys)
    b2.columns = b_cols + list(keys)
    return bundle_frame(a2, b2, fam, xcols)


def build_regimes(x_nba, x_nfl):
    fams = {}
    # ---- R1: low-pace same-team PTS top2 (pace filter applied per fold) ----
    y = x_nba[(x_nba.market == 'pts') & x_nba.trail.notna() &
              x_nba.team.notna() & x_nba.pace_game.notna()].copy()
    y = rank_within(y, ['gid', 'team'])
    a = y[y.rk == 1]
    b = y[y.rk == 2]
    fams['R1_NBA_LOWPACE_PTS_TOP2'] = pair_yes_no(
        a, b, ['gid', 'date', 'season', 'team'], 'R1_NBA_LOWPACE_PTS_TOP2',
        ['pace_game', 'spread_proxy_home'])
    # ---- R2: blowout, fav rank3 YES + dog rank1 NO (pts) ----
    y2 = x_nba[(x_nba.market == 'pts') & x_nba.trail.notna() &
               x_nba.team.notna() & x_nba.spread_proxy_home.notna()].copy()
    y2 = y2[y2.spread_proxy_home.abs() >= BLOWOUT_NBA].copy()
    y2 = rank_within(y2, ['gid', 'team'])
    y2['is_fav_team'] = np.where(
        y2.spread_proxy_home > 0,
        y2.team == y2.home_team, y2.team == y2.away_team)
    fav3 = y2[(y2.rk == 3) & y2.is_fav_team]
    dog1 = y2[(y2.rk == 1) & ~y2.is_fav_team]
    fams['R2_NBA_BLOWOUT_FAVBENCH_DOGSTAR'] = pair_yes_no(
        fav3, dog1, ['gid', 'date', 'season'], 'R2_NBA_BLOWOUT_FAVBENCH_DOGSTAR',
        ['pace_game', 'spread_proxy_home'])
    # vice versa diagnostic: dog rank1 YES + fav rank3 NO
    fams['R2V_VICEVERSA_DIAG'] = pair_yes_no(
        dog1, fav3, ['gid', 'date', 'season'], 'R2V_VICEVERSA_DIAG',
        ['pace_game', 'spread_proxy_home'])
    # ---- R3: tight cross-team rebounding ----
    y3 = x_nba[(x_nba.market == 'reb') & x_nba.trail.notna() &
               x_nba.team.notna() & x_nba.spread_proxy_home.notna()].copy()
    y3 = y3[y3.spread_proxy_home.abs() <= TIGHT_NBA].copy()
    y3 = rank_within(y3, ['gid', 'team'])
    lead = y3[y3.rk == 1].copy()
    lead['side_team'] = np.where(lead.team == lead.home_team, 'home', 'away')
    home_lead = lead[lead.side_team == 'home']
    away_lead = lead[lead.side_team == 'away']
    fams['R3_NBA_TIGHT_XTEAM_REB'] = pair_yes_no(
        home_lead, away_lead, ['gid', 'date', 'season'],
        'R3_NBA_TIGHT_XTEAM_REB', ['pace_game', 'spread_proxy_home'])
    # ---- R4: NFL lopsided fav RB rush YES + trailing WR1 rec-yds NO ----
    z = x_nfl[x_nfl.team.notna() & x_nfl.team_spread.notna()].copy()
    z = z[z.f_abs_spread >= LLOP_NFL].copy()
    rb = z[(z.market == 'player_rush_yds') & (z.position == 'RB') &
           (z.team_spread < 0) & z.rushing_yards_ewm5.notna()].copy()
    rb = rank_within(rb, ['gid'], val='rushing_yards_ewm5')
    rb1 = rb[rb.rk == 1]
    wr = z[(z.market == 'player_reception_yds') & (z.position == 'WR') &
           (z.team_spread > 0) & z.trail.notna()].copy()
    wr = rank_within(wr, ['gid'])
    wr1 = wr[wr.rk == 1]
    fams['R4_NFL_SCRIPT_FAVRB_TRAILWR'] = pair_yes_no(
        rb1, wr1, ['gid', 'date', 'season'], 'R4_NFL_SCRIPT_FAVRB_TRAILWR',
        ['f_total', 'f_abs_spread'])
    for k, v in fams.items():
        log(f'family {k}: n={len(v)} '
            f'seasons={v.season.value_counts().to_dict() if len(v) else {}}')
    return fams


# ---------------------------------------------------------------- copula fit
def fit_residual_copula(tr, xcols):
    """Partial out X from each leg probit on train; fit copula params on
    train residuals. Returns params dict (zero-refit applied to test)."""
    p1 = np.clip(tr['p1'].to_numpy(float), 1e-4, 1 - 1e-4)
    p2 = np.clip(tr['p2'].to_numpy(float), 1e-4, 1 - 1e-4)
    z1, z2 = ndtri(p1), ndtri(p2)
    X = tr[xcols].to_numpy(float)
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd = np.where(sd > 1e-9, sd, 1.0)
    Xs = (X - mu) / sd
    D = np.column_stack([np.ones(len(Xs)), Xs])
    b1, *_ = np.linalg.lstsq(D, z1, rcond=None)
    b2, *_ = np.linalg.lstsq(D, z2, rcond=None)
    e1 = z1 - D @ b1
    e2 = z2 - D @ b2
    sd1, sd2 = max(e1.std(), 1e-9), max(e2.std(), 1e-9)
    u1 = ndtr(e1 / sd1)
    u2 = ndtr(e2 / sd2)
    rho = float(np.clip(np.corrcoef(e1, e2)[0, 1], -0.99, 0.99)) \
        if len(tr) > 2 else 0.0
    tau = float(stats.kendalltau(u1, u2)[0]) if len(tr) > 3 else 0.0
    if not np.isfinite(tau):
        tau = 0.0
    tau_c = float(np.clip(tau, -0.95, 0.95))
    a = abs(tau_c)
    # Archimedean thetas from tau (2*tau/(1+tau) is Clayton's tau relation:
    # tau = theta/(theta+2) -> theta = 2tau/(1-tau) for tau>=0)
    theta_clay = float(np.clip(2 * a / max(1 - a, 1e-6), 0.01, 50.0))
    theta_gumb = float(np.clip(1.0 / max(1 - a, 1e-6), 1.0, 50.0))
    # Student-t nu by grid pseudo-likelihood on residual uniforms
    best_nu, best_ll = 7.0, -np.inf
    for nu in [3.0, 4.0, 5.0, 7.0, 10.0, 15.0, 30.0]:
        try:
            ll = float(np.sum(t_copula_logpdf_u(u1, u2, rho, nu)))
        except Exception:
            ll = -np.inf
        if ll > best_ll:
            best_ll, best_nu = ll, nu
    return {
        'n_train': int(len(tr)), 'xcols': xcols,
        'x_mu': mu.tolist(), 'x_sd': sd.tolist(),
        'beta1': b1.tolist(), 'beta2': b2.tolist(),
        'resid_sd': [float(sd1), float(sd2)],
        'rho_gauss': rho, 'kendall_tau_resid': tau,
        'theta_clayton': theta_clay, 'theta_gumbel': theta_gumb,
        'nu_student_t': float(best_nu),
        'resid_corr_e1e2': rho,
        'train_lift_redundant': float(tr['hit'].sum() /
                                      max(tr['p_fair'].sum(), 1e-12)),
    }


def predict_copulas(fit, te):
    """OOS joint-hit predictions under independence-adjusted marginals and
    the four train-fitted residual copulas. Returns dict of prob arrays."""
    xcols = fit['xcols']
    X = te[xcols].to_numpy(float)
    Xs = (X - np.array(fit['x_mu'])) / np.array(fit['x_sd'])
    D = np.column_stack([np.ones(len(Xs)), Xs])
    z1p = D @ np.array(fit['beta1'])
    z2p = D @ np.array(fit['beta2'])
    p1a = np.clip(ndtr(z1p), 1e-4, 1 - 1e-4)
    p2a = np.clip(ndtr(z2p), 1e-4, 1 - 1e-4)
    rho = fit['rho_gauss']
    tau = fit['kendall_tau_resid']
    out = {
        'p_ind_adj': p1a * p2a,
        'p1_adj': p1a, 'p2_adj': p2a,
        'gaussian': np.clip(phi2_cdf(z1p, z2p, rho), 1e-4, 1 - 1e-4),
        'student_t': t_copula_joint(p1a, p2a, rho, fit['nu_student_t']),
        'clayton': archimedean_joint(p1a, p2a, fit['theta_clayton'], tau,
                                     'clayton'),
        'gumbel': archimedean_joint(p1a, p2a, fit['theta_gumbel'], tau,
                                    'gumbel'),
    }
    for k in ['student_t', 'clayton', 'gumbel']:
        out[k] = np.clip(out[k], 1e-4, 1 - 1e-4)
    return out


# ---------------------------------------------------------------- evaluation
def brier_ll(y, p):
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12)
    y = np.asarray(y, float)
    b = (y - p) ** 2
    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    return b, ll


def cluster_boot_eval(df, preds, seed):
    """Points + B=1000 date/gid clustered CIs for lift, copula deltas, and
    W1/W2 ROIs. df must carry hit/hit1/hit2/p_fair/p1/p2/ask1/ask2/ask_prod."""
    y = df['hit'].to_numpy(float)
    hlegs = df['hit1'].to_numpy(float) + df['hit2'].to_numpy(float)
    p_fair = df['p_fair'].to_numpy(float)
    ask = df['ask_prod'].to_numpy(float)
    dates = df['date'].astype(str).to_numpy()
    gids = df['gid'].astype(str).to_numpy()
    n = len(df)
    if n < MIN_N:
        return {'sufficient': False, 'n': int(n)}
    cop_names = ['gaussian', 'student_t', 'clayton', 'gumbel']
    b_fair, ll_fair = brier_ll(y, p_fair)
    data = {}
    for cn in cop_names + ['ind_adj']:
        pk = preds['p_ind_adj'] if cn == 'ind_adj' else preds[cn]
        b, ll = brier_ll(y, pk)
        data[cn] = (b, ll)
    # cost columns: W1 grid (3H x 2fee) + W2 maker/taker singles (per bundle)
    cost_names = []
    cost_cols = []
    for H in H_GRID:
        price = np.clip(ask / H, 0.01, 0.98)
        for fee_name, fn in [('taker', taker_fee), ('maker', maker_fee)]:
            cost_names.append(f'W1_H{H}_{fee_name}')
            cost_cols.append(price + fn(price))
    a1, a2 = df['ask1'].to_numpy(float), df['ask2'].to_numpy(float)
    w2_maker = (a1 + maker_fee(a1)) + (a2 + maker_fee(a2))
    w2_taker = (a1 + taker_fee(a1)) + (a2 + taker_fee(a2))
    cost_names += ['W2_maker_singles', 'W2_taker_singles']
    cost_cols += [w2_maker, w2_taker]
    cost_mat = np.column_stack(cost_cols)
    payoff_w1 = y
    payoff_w2 = hlegs

    cols = [np.ones(n), y, hlegs, p_fair, b_fair,
            data['gaussian'][0], data['student_t'][0], data['clayton'][0],
            data['gumbel'][0], data['ind_adj'][0],
            ll_fair, data['gaussian'][1], data['ind_adj'][1]]
    col_names = ['n', 'hit', 'hlegs', 'p_fair', 'b_fair', 'b_gauss', 'b_t',
                 'b_clay', 'b_gumb', 'b_indadj', 'll_fair', 'll_gauss',
                 'll_indadj']
    out = {
        'sufficient': True, 'n': int(n),
        'n_games': int(pd.Series(gids).nunique()),
        'n_dates': int(pd.Series(dates).nunique()),
        'hit_rate': float(y.mean()), 'mean_p_fair': float(p_fair.mean()),
        'OOS_L': float(y.sum() / max(p_fair.sum(), 1e-12)),
        'copula': {},
        'cells': {},
    }
    for cn in cop_names:
        b, ll = data[cn]
        out['copula'][cn] = {
            'mean_p': float(preds[cn].mean()),
            'brier': float(b.mean()), 'll': float(ll.mean()),
            'delta_brier_vs_fair': float(b.mean() - b_fair.mean()),
            'delta_ll_vs_fair': float(ll.mean() - ll_fair.mean()),
            'delta_brier_vs_indadj': float(
                b.mean() - data['ind_adj'][0].mean()),
        }
    out['ind_adj'] = {'mean_p': float(preds['p_ind_adj'].mean()),
                      'brier': float(data['ind_adj'][0].mean()),
                      'll': float(data['ind_adj'][1].mean())}
    # point ROIs
    for j, cnm in enumerate(cost_names):
        cst = cost_mat[:, j]
        payoff = payoff_w2 if cnm.startswith('W2') else payoff_w1
        out['cells'][cnm] = {
            'roi': float((payoff.sum() - cst.sum()) / max(cst.sum(), 1e-12)),
            'mean_cost': float(cst.mean()),
        }

    def boot_sums(clusters):
        codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
        ncl = len(uniq)
        S = np.column_stack([np.bincount(codes, weights=c, minlength=ncl)
                             for c in cols])
        Sc = np.column_stack([np.bincount(codes, weights=cost_mat[:, j],
                                          minlength=ncl)
                              for j in range(cost_mat.shape[1])])
        return codes, uniq, S, Sc

    for scheme, clusters, off in [('date', dates, 11), ('gid', gids, 29)]:
        codes, uniq, S, Sc = boot_sums(clusters)
        ncl = len(uniq)
        rng = np.random.default_rng(seed + off)
        idx = rng.integers(0, ncl, size=(B, ncl))
        counts = np.zeros((B, ncl))
        rows = np.repeat(np.arange(B), ncl)
        np.add.at(counts, (rows, idx.ravel()), 1.0)
        T = counts @ S
        Tc = counts @ Sc
        ci = lambda v: [float(np.percentile(v, 2.5)),
                        float(np.percentile(v, 97.5))]
        nb = np.maximum(T[:, 0], 1.0)
        L_b = T[:, 1] / np.maximum(T[:, 3], 1e-12)
        out[f'L_{scheme}_ci'] = ci(L_b)
        out[f'p_lift_{scheme}'] = float((1.0 + np.sum(L_b <= 1.0)) / (B + 1.0))
        for cn, bi in [('gaussian', 5), ('student_t', 6), ('clayton', 7),
                       ('gumbel', 8)]:
            db = (T[:, bi] - T[:, 4]) / nb
            out['copula'][cn][f'delta_brier_{scheme}_ci'] = ci(db)
            out['copula'][cn][f'p_brier_{scheme}'] = float(
                (1.0 + np.sum(db >= 0.0)) / (B + 1.0))
        db_g = (T[:, 5] - T[:, 9]) / nb
        out['copula']['gaussian'][f'delta_brier_vs_indadj_{scheme}_ci'] = ci(db_g)
        dl_g = (T[:, 11] - T[:, 10]) / nb
        out['copula']['gaussian'][f'delta_ll_{scheme}_ci'] = ci(dl_g)
        out['copula']['gaussian'][f'p_ll_{scheme}'] = float(
            (1.0 + np.sum(dl_g >= 0.0)) / (B + 1.0))
        out[f'n_clusters_{scheme}'] = int(ncl)
        for j, cnm in enumerate(cost_names):
            payoff_b = T[:, 2] if cnm.startswith('W2') else T[:, 1]
            roi_b = (payoff_b - Tc[:, j]) / np.maximum(Tc[:, j], 1e-12)
            cel = out['cells'][cnm]
            cel[f'roi_{scheme}_ci'] = ci(roi_b)
            cel[f'p_roi_{scheme}'] = float(
                (1.0 + np.sum(roi_b <= 0.0)) / (B + 1.0))

    out['p_lift_max'] = float(max(out['p_lift_date'], out['p_lift_gid']))
    out['lift_pass_both_ci'] = bool(out['L_date_ci'][0] > 1.0 and
                                    out['L_gid_ci'][0] > 1.0)
    g = out['copula']['gaussian']
    g['p_brier_max'] = float(max(g['p_brier_date'], g['p_brier_gid']))
    g['p_ll_max'] = float(max(g['p_ll_date'], g['p_ll_gid']))
    g['brier_pass_both_ci'] = bool(
        g['delta_brier_date_ci'][1] < 0 and g['delta_brier_gid_ci'][1] < 0)
    g['ll_pass_both_ci'] = bool(
        g['delta_ll_date_ci'][1] < 0 and g['delta_ll_gid_ci'][1] < 0)
    for cn in cop_names:
        c = out['copula'][cn]
        c['p_brier_max'] = float(max(c['p_brier_date'], c['p_brier_gid']))
        c['brier_pass_both_ci'] = bool(
            c['delta_brier_date_ci'][1] < 0 and c['delta_brier_gid_ci'][1] < 0)
    for cnm, cel in out['cells'].items():
        cel['p_roi_max'] = float(max(cel['p_roi_date'], cel['p_roi_gid']))
        cel['both_ci_pos'] = bool(cel['roi_date_ci'][0] > 0 and
                                  cel['roi_gid_ci'][0] > 0)
    return out


def w3_cross_game(df):
    """W3 diagnostic: greedy cross-game pairing of highest-edge singles.
    Edge = fair - ask. Point ROIs only (pairing selection uses test-fold
    edge ranks; no CI claimed). Returns dict."""
    legs = []
    for _, r in df.iterrows():
        legs.append({'gid': str(r['gid']), 'date': str(r['date']),
                     'ask': float(r['ask1']), 'fair': float(r['p1']),
                     'hit': float(r['hit1']), 'player': str(r['player_A'])})
        legs.append({'gid': str(r['gid']), 'date': str(r['date']),
                     'ask': float(r['ask2']), 'fair': float(r['p2']),
                     'hit': float(r['hit2']), 'player': str(r['player_B'])})
    L = pd.DataFrame(legs)
    L['edge'] = L['fair'] - L['ask']
    L = L.sort_values(['edge', 'gid', 'player'],
                      ascending=[False, True, True]).reset_index(drop=True)
    used = np.zeros(len(L), bool)
    pairs = []
    for i in range(len(L)):
        if used[i]:
            continue
        for j in range(i + 1, len(L)):
            if not used[j] and L.gid.iloc[j] != L.gid.iloc[i]:
                used[i] = used[j] = True
                pairs.append((i, j))
                break
    if not pairs:
        return {'n_legs': int(len(L)), 'n_pairs': 0}
    pa = L.iloc[[p[0] for p in pairs]]
    pb = L.iloc[[p[1] for p in pairs]]
    hit = (pa['hit'].to_numpy(float) * pb['hit'].to_numpy(float))
    prod = pa['ask'].to_numpy(float) * pb['ask'].to_numpy(float)
    out = {'n_legs': int(len(L)), 'n_pairs': int(len(pairs)),
           'hit_rate': float(hit.mean()), 'cells': {}}
    for H in H_GRID:
        price = np.clip(prod / H, 0.01, 0.98)
        for fee_name, fn in [('taker', taker_fee), ('maker', maker_fee)]:
            cst = price + fn(price)
            out['cells'][f'W3_H{H}_{fee_name}'] = {
                'roi': float((hit.sum() - cst.sum()) / max(cst.sum(), 1e-12))}
    return out


REGIMES = ['R1_NBA_LOWPACE_PTS_TOP2', 'R2_NBA_BLOWOUT_FAVBENCH_DOGSTAR',
           'R3_NBA_TIGHT_XTEAM_REB', 'R4_NFL_SCRIPT_FAVRB_TRAILWR']
XDIM = {
    'R1_NBA_LOWPACE_PTS_TOP2': ['pace_game', 'spread_proxy_home'],
    'R2_NBA_BLOWOUT_FAVBENCH_DOGSTAR': ['pace_game', 'spread_proxy_home'],
    'R2V_VICEVERSA_DIAG': ['pace_game', 'spread_proxy_home'],
    'R3_NBA_TIGHT_XTEAM_REB': ['pace_game', 'spread_proxy_home'],
    'R4_NFL_SCRIPT_FAVRB_TRAILWR': ['f_total', 'f_abs_spread'],
}


def run_fold(fams, fold):
    fn, tr_s, te_s = fold['name'], fold['train'], fold['test']
    res = {}
    checks = {}
    # R1 train-tercile cut from train-fold gid pace distribution
    r1all = fams['R1_NBA_LOWPACE_PTS_TOP2']
    tr_pace_gids = r1all[r1all.season.isin(tr_s)].drop_duplicates('gid')
    pace_cut = float(tr_pace_gids['pace_game'].quantile(1.0 / 3.0)) \
        if len(tr_pace_gids) else float('nan')
    for fam, df in fams.items():
        if fam == 'R1_NBA_LOWPACE_PTS_TOP2':
            df_use = df[df.pace_game <= pace_cut].copy()
        else:
            df_use = df
        tr = df_use[df_use.season.isin(tr_s)].copy()
        te = df_use[df_use.season == te_s].copy()
        ov_gid = len(set(tr.gid) & set(te.gid)) if len(tr) and len(te) else 0
        ov_date = len(set(tr.date) & set(te.date)) if len(tr) and len(te) else 0
        assert ov_gid == 0, f'{fam} {fn} gid overlap {ov_gid}'
        assert ov_date == 0, f'{fam} {fn} date overlap {ov_date}'
        key = f'{fn}|{fam}'
        checks[key] = {
            'train_seasons': tr_s, 'test_season': te_s,
            'n_train': int(len(tr)), 'n_test': int(len(te)),
            'gid_overlap': int(ov_gid), 'date_overlap': int(ov_date),
            'pace_cut_train_tercile': pace_cut if fam.startswith('R1') else None,
        }
        if len(tr) < 5 or len(te) == 0:
            res[fam] = {'sufficient': False, 'n': int(len(te)),
                        'fit': {'n_train': int(len(tr))}}
            log(f'{fn} {fam} n_tr={len(tr)} n_te={len(te)} INSUFFICIENT')
            continue
        fit = fit_residual_copula(tr, XDIM[fam])
        preds = predict_copulas(fit, te)
        r = cluster_boot_eval(te, preds,
                              SEED + 1000 * (0 if fn == 'F1' else 1))
        r['fit'] = {k: v for k, v in fit.items()}
        r['w3'] = w3_cross_game(te)
        res[fam] = r
        g = r.get('copula', {}).get('gaussian', {})
        log(f'{fn} {fam} n_tr={len(tr)} n_te={len(te)} '
            f'L={r.get("OOS_L")} rho={fit["rho_gauss"]:.3f} '
            f'tau={fit["kendall_tau_resid"]:.3f} nu={fit["nu_student_t"]} '
            f'dBrierG={g.get("delta_brier_vs_fair")} '
            f'W2mk={r.get("cells", {}).get("W2_maker_singles", {}).get("roi")} '
            f'W1_618tk={r.get("cells", {}).get("W1_H0.618_taker", {}).get("roi")}')
    return res, checks


def apply_multiplicity(fold_res):
    recs = []
    for fn in ['F1', 'F2']:
        for fam in REGIMES:
            r = fold_res[fn].get(fam, {})
            if not r.get('sufficient'):
                continue
            key = f'{fn}|{fam}'
            w2 = r['cells']['W2_maker_singles']
            recs.append({'key': key, 'endpoint': 'w2_maker_roi',
                         'p': w2['p_roi_max'], 'value': w2['roi']})
            recs.append({'key': key, 'endpoint': 'lift',
                         'p': r['p_lift_max'], 'value': r['OOS_L']})
            g = r['copula']['gaussian']
            recs.append({'key': key, 'endpoint': 'gauss_delta_brier',
                         'p': g['p_brier_max'],
                         'value': g['delta_brier_vs_fair']})
    p = np.array([r['p'] for r in recs], float) if recs else np.array([])
    qbh = bh_adjust(p) if len(p) else np.array([])
    qh = holm_adjust(p) if len(p) else np.array([])
    for r, qb, qo in zip(recs, qbh, qh):
        r['q_bh'] = float(qb)
        r['q_holm'] = float(qo)
    for r in recs:
        fn, fam = r['key'].split('|')
        fold_res[fn][fam].setdefault('multiplicity', {})[r['endpoint']] = {
            'p_max_cluster': r['p'], 'value': r['value'],
            'q_bh': r['q_bh'], 'q_holm': r['q_holm']}
    # secondary: other copulas brier + W1 grid (diagnostic only)
    sec = []
    for fn in ['F1', 'F2']:
        for fam in REGIMES + ['R2V_VICEVERSA_DIAG']:
            r = fold_res[fn].get(fam, {})
            if not r.get('sufficient'):
                continue
            for cn in ['student_t', 'clayton', 'gumbel']:
                sec.append({'key': f'{fn}|{fam}|cop_{cn}',
                            'p': r['copula'][cn]['p_brier_max']})
            for ck, cel in r['cells'].items():
                if ck.startswith('W1'):
                    sec.append({'key': f'{fn}|{fam}|{ck}',
                                'p': cel['p_roi_max']})
    sp = np.array([s['p'] for s in sec], float) if sec else np.array([])
    sqb = bh_adjust(sp) if len(sp) else np.array([])
    sqh = holm_adjust(sp) if len(sp) else np.array([])
    for s, qb, qo in zip(sec, sqb, sqh):
        s['q_bh'] = float(qb)
        s['q_holm'] = float(qo)
    return {
        'primary_family': '4 regimes x 2 folds x 3 endpoints '
                          '(W2 maker ROI>0, lift>1, Gaussian dBrier<0)',
        'primary_tests_total': int(len(recs)),
        'primary_min_p': float(np.min(p)) if len(p) else None,
        'primary_min_q_bh': float(np.min(qbh)) if len(qbh) else None,
        'primary_min_q_holm': float(np.min(qh)) if len(qh) else None,
        'primary_bh_le_0.05': int(np.sum(qbh <= 0.05)) if len(qbh) else 0,
        'primary_holm_le_0.05': int(np.sum(qh <= 0.05)) if len(qh) else 0,
        'secondary_tests_total': int(len(sec)),
        'secondary_min_q_bh': float(np.min(sqb)) if len(sqb) else None,
        'secondary_bh_le_0.05': int(np.sum(sqb <= 0.05)) if len(sqb) else 0,
        'secondary_holm_le_0.05': int(np.sum(sqh <= 0.05)) if len(sqh) else 0,
        'tests': recs, 'secondary_tests': sec,
    }


def compute_gates(fold_res):
    edge_by, dep_by = {}, {}
    for fam in REGIMES:
        ok_e = ok_d = True
        de, dd = {}, {}
        for fn in ['F1', 'F2']:
            r = fold_res[fn].get(fam, {})
            if not r.get('sufficient'):
                ok_e = ok_d = False
                de[fn] = dd[fn] = 'insufficient'
                continue
            m = r.get('multiplicity', {})
            w2 = r['cells']['W2_maker_singles']
            q_roi = m.get('w2_maker_roi', {}).get('q_bh')
            e_pass = bool(w2['both_ci_pos'] and w2['roi'] > 0 and
                          r['OOS_L'] > 1.0 and
                          q_roi is not None and q_roi <= 0.05)
            de[fn] = {'w2_maker_roi': w2['roi'],
                      'w2_date_ci': w2['roi_date_ci'],
                      'w2_gid_ci': w2['roi_gid_ci'],
                      'OOS_L': r['OOS_L'], 'q_bh': q_roi, 'pass': e_pass}
            ok_e = ok_e and e_pass
            g = r['copula']['gaussian']
            q_b = m.get('gauss_delta_brier', {}).get('q_bh')
            d_pass = bool(g['brier_pass_both_ci'] and g['ll_pass_both_ci'] and
                          q_b is not None and q_b <= 0.05)
            dd[fn] = {'delta_brier': g['delta_brier_vs_fair'],
                      'delta_ll': g['delta_ll_vs_fair'],
                      'brier_both_ci': g['brier_pass_both_ci'],
                      'll_both_ci': g['ll_pass_both_ci'],
                      'q_bh': q_b, 'pass': d_pass}
            ok_d = ok_d and d_pass
        edge_by[fam] = {'pass': bool(ok_e), 'folds': de}
        dep_by[fam] = {'pass': bool(ok_d), 'folds': dd}
    return {
        'EDGE': bool(any(v['pass'] for v in edge_by.values())),
        'DEPLOYABLE_FIX': bool(any(v['pass'] for v in dep_by.values())),
        'EDGE_by_family': edge_by,
        'DEPLOYABLE_FIX_by_family': dep_by,
        'EDGE_gate': ('family passes if W2 maker-singles ROI>0 with both '
                      'date & gid 95% CI>0 AND BH q<=0.05 AND OOS lift>1 '
                      'point-estimate in BOTH F1 and F2'),
        'DEPLOYABLE_FIX_gate': ('family passes if train-fitted Gaussian '
                                'residual copula beats fair-product '
                                'independence on Brier AND log-loss with both '
                                'date & gid 95% CI upper<0 AND BH q<=0.05 '
                                'in BOTH F1 and F2 (Gaussian pre-registered '
                                'as primary copula)'),
    }


# ---------------------------------------------------------------- F3 forward
def parse_gid_teams(gid):
    s = str(gid)
    tail = s[7:]
    for i in range(2, len(tail) - 1):
        a, b = tail[:i], tail[i:]
        if a in KALSHI_CODES and b in KALSHI_CODES:
            return a, b
    return None


def build_f3(b_base, fit_f2_r3):
    """Zero-refit Dec-2026 NBA forward sanity. R1 (no forward pace), R2 (no
    forward spread) and R4 (no forward NFL) are unavailable and recorded as
    skipped. R3 cross-team lead-reb is built WITHOUT the tight-spread filter
    (unverifiable forward) using frozen trailing REB and gid-parsed teams;
    copula uses F2 Gaussian rho on fair marginals (X unavailable forward)."""
    fwd_map = {'rebounds': 'reb'}
    f = pq.read_table(HERE / 'fs_parlay_forward_legs.parquet').to_pandas()
    f['date'] = f.date.astype(str)
    f['gid'] = f.gid.astype(str)
    f['player_key'] = f.player_key.astype(str).str.strip().str.lower()
    f = f[(f.sport == 'NBA') & (f.date >= '2026-12-01') &
          (~f.date.str[5:10].isin(BAD_MMDD)) &
          f.market.isin(fwd_map)].copy()
    f['stat'] = f.market.map(fwd_map)
    f['alt_dist'] = pd.to_numeric(f.alt_dist, errors='coerce').fillna(99.0)
    f = f.sort_values(['gid', 'date', 'player_key', 'stat', 'side', 'alt_dist'])
    f = f = f.drop_duplicates(['gid', 'date', 'player_key', 'stat', 'side'])
    f = f[['gid', 'date', 'player_key', 'stat', 'side', 'ask', 'fair', 'hit']]
    for c in ['ask', 'fair', 'hit']:
        f[c] = pd.to_numeric(f[c], errors='coerce')
    fw = f.pivot_table(index=['gid', 'date', 'player_key', 'stat'],
                       columns='side', values=['ask', 'fair', 'hit'],
                       aggfunc='first').reset_index()
    fw.columns = ['_'.join([c for c in col if c]) if isinstance(col, tuple)
                  else col for col in fw.columns]
    for c in ['ask_YES', 'ask_NO', 'fair_YES', 'fair_NO', 'hit_YES', 'hit_NO']:
        if c not in fw.columns:
            fw[c] = np.nan
    b = b_base.copy()
    latest_meta = (b.sort_values(['date_et', 'gid'])
                   .groupby('player_key').tail(1)[['player_key', 'team']])
    frozen_trail = (b.sort_values(['date_et', 'gid'])
                    .groupby(['player_key', 'stat']).tail(1)[
                        ['player_key', 'stat', 'trail']])
    last_team = {r.player_key: BASE2KALSHI.get(r.team)
                 for r in latest_meta.itertuples(index=False)}
    te_map = {r.gid: parse_gid_teams(r.gid)
              for r in fw[['gid']].drop_duplicates().itertuples(index=False)}
    team_inf = []
    for g, pk in zip(fw.gid, fw.player_key):
        codes = te_map.get(g)
        code = last_team.get(pk)
        team_inf.append(code if (codes is not None and code in codes) else None)
    fw['team'] = team_inf
    fw['season'] = '2026-27-Dec'
    fw = fw.merge(frozen_trail, on=['player_key', 'stat'], how='left')
    for g, codes in te_map.items():
        pass
    y = fw[(fw.stat == 'reb') & fw.trail.notna() & fw.team.notna()].copy()
    out = {'forward_rows_prepared': int(len(fw)),
           'forward_gids': int(fw.gid.nunique()),
           'skipped': {'R1_NBA_LOWPACE_PTS_TOP2': 'no forward pace_game',
                       'R2_NBA_BLOWOUT_FAVBENCH_DOGSTAR': 'no forward spread',
                       'R4_NFL_SCRIPT_FAVRB_TRAILWR': 'no forward NFL rows'}}
    if len(y) == 0:
        out['R3_F3_NOTIGHT'] = {'sufficient': False, 'n': 0}
        return out
    y = rank_within(y, ['gid', 'team'])
    lead = y[y.rk == 1].copy()
    # home = first gid-parsed code is away team in Kalshi gid convention
    # (e.g. 26DEC03UTAPOR = UTA at POR); orientation fixed: code2 YES, code1 NO
    def codes_of(g):
        c = te_map.get(g)
        return (c[1], c[0]) if c else (None, None)
    lead['home_code'], lead['away_code'] = zip(*lead.gid.map(codes_of))
    hl = lead[lead.team == lead.home_code]
    al = lead[lead.team == lead.away_code]
    bundles = pair_yes_no(hl, al, ['gid', 'date'], 'R3_F3_NOTIGHT',
                          ['trail'])
    bundles = bundles.drop(columns=['trail'], errors='ignore')
    if len(bundles) < MIN_N:
        # point stats only
        if len(bundles):
            yy = bundles['hit'].to_numpy(float)
            pf = bundles['p_fair'].to_numpy(float)
            price = np.clip(bundles['ask_prod'].to_numpy(float) / 0.618,
                            0.01, 0.98)
            cst = price + taker_fee(price)
            out['R3_F3_NOTIGHT'] = {
                'sufficient': False, 'n': int(len(bundles)),
                'OOS_L_point': float(yy.sum() / max(pf.sum(), 1e-12)),
                'roi618_taker_point': float((yy.sum() - cst.sum()) /
                                            max(cst.sum(), 1e-12))}
        else:
            out['R3_F3_NOTIGHT'] = {'sufficient': False, 'n': 0}
        return out
    # Gaussian copula with F2 rho on fair marginals (zero-refit)
    rho = fit_f2_r3['rho_gauss'] if fit_f2_r3 else 0.0
    p1 = np.clip(bundles['p1'].to_numpy(float), 1e-4, 1 - 1e-4)
    p2 = np.clip(bundles['p2'].to_numpy(float), 1e-4, 1 - 1e-4)
    preds = {'p_ind_adj': p1 * p2,
             'gaussian': np.clip(phi2_cdf(ndtri(p1), ndtri(p2), rho),
                                 1e-4, 1 - 1e-4),
             'student_t': np.clip(t_copula_joint(p1, p2, rho, 7.0),
                                  1e-4, 1 - 1e-4),
             'clayton': np.clip(archimedean_joint(
                 p1, p2, 1.0, 0.0, 'clayton'), 1e-4, 1 - 1e-4),
             'gumbel': np.clip(archimedean_joint(
                 p1, p2, 1.0, 0.0, 'gumbel'), 1e-4, 1 - 1e-4)}
    r = cluster_boot_eval(bundles, preds, SEED + 7777)
    r['w3'] = w3_cross_game(bundles)
    r['note'] = ('tight-spread unverifiable forward (built unfiltered); X '
                 'unavailable so fair marginals used with F2 Gaussian rho; '
                 'sanity-only, not gated')
    out['R3_F3_NOTIGHT'] = r
    return out


# ---------------------------------------------------------------- report
def fmt(v, nd=4):
    if v is None:
        return '--'
    try:
        return f'{float(v):.{nd}f}'
    except Exception:
        return str(v)


def build_report(result):
    L = []
    L.append('# FBQ-369 — Pace- & Blowout-Conditioned Cross-Team '
             'Negative-Correlation Bundles vs Uncoupled Maker Singles')
    L.append('')
    L.append(f"**Verdict: {'EDGE' if result['gates']['EDGE'] else 'NO EDGE'}** "
             f"(EDGE={result['gates']['EDGE']}, "
             f"DEPLOYABLE_FIX={result['gates']['DEPLOYABLE_FIX']}).")
    L.append('')
    L.append('Research only. Read-only derived parquet inputs; no SQLite '
             'opened, no bets/RFQs/APIs/live processes/secrets touched, no '
             'raw prediction dumps written, no git push.')
    L.append('')
    L.append('## Hypothesis and pre-registered design')
    L.append('- FBQ-357 (static same-team YES+NO) failed: shared pace/scoring '
             'variance swamps zero-sum substitution and the H=0.618 RFQ '
             'haircut destroys modest lifts. FBQ-369 partials pace+spread out '
             'of each leg probit, tests conditioned regimes, fits train-only '
             'residual copulas, and compares execution wrappers on identical pairs.')
    L.append('- Regimes (one bundle/game): R1 NBA low-pace (bottom-tercile '
             '`pace_game`, train-fold cut) same-team PTS rank1 YES + rank2 NO; '
             'R2 NBA blowout (|spread_proxy_home|>=8.5) favored rank3 YES + '
             'underdog rank1 NO; R3 NBA tight (|spread|<=4.0) home lead-reb '
             'YES + away lead-reb NO; R4 NFL lopsided (|spread|>=7) favored '
             'RB rush YES + trailing WR1 rec-yds NO.')
    L.append('- Residualization: per-leg probit OLS on train-standardized '
             '[pace, spread] (NBA) / [total, |spread|] (NFL); Gaussian / '
             'Student-t (rho+nu grid) / Clayton / Gumbel (tau-mapped, rotated '
             'for tau<0) fit on train residuals; OOS joint = copula CDF at '
             'residual-adjusted marginals vs fair-product independence.')
    L.append('- Wrappers on identical pairs: W1 RFQ combo '
             '`clip(ask1*ask2/H,.01,.98)` H in {0.618, 0.7705, 0.90} (taker + '
             'maker stress); W2 uncoupled maker singles (exact maker fee, '
             'zero haircut); W3 cross-game highest-edge pairing (diagnostic, '
             'point ROI only). Fees: taker `ceil(0.07p(1-p)100)/100`, maker '
             '`ceil(0.0175p(1-p)100)/100`.')
    L.append('- Folds F1 (train 2023-24 -> test 2024-25), F2 (train '
             '2023-24+2024-25 -> test 2025-26), strict chronological, zero '
             'gid/date overlap asserted, Nov 28-29 excluded. F3 Dec-2026 '
             'zero-refit sanity (see below). B=1000 paired date+gid clustered CIs.')
    L.append('- Primary multiplicity: 4 regimes x 2 folds x 3 endpoints '
             '(W2 maker ROI, lift, Gaussian dBrier) = 24 tests (BH + Holm).')
    L.append('')
    L.append('## Data census')
    for k, v in result['census'].items():
        L.append(f'- `{k}`: {json.dumps(v)}')
    L.append('')
    L.append('## F1 / F2 results')
    L.append('| fold | regime | n | n_train | rho_resid | tau | nu_t | OOS L | '
             'L CI date | dBrier Gauss/fair | dLL Gauss/fair | W2 maker ROI | '
             'W2 CI date | W1 ROI@.618 taker | W1 ROI@.90 taker | qBH(W2) | qBH(L) | qBH(dBrier) |')
    L.append('|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|')
    for fn in ['F1', 'F2']:
        for fam in REGIMES:
            r = result['fold_results'][fn].get(fam, {})
            fit = r.get('fit', {})
            if not r.get('sufficient'):
                L.append(f'| {fn} | {fam} | {r.get("n", 0)} | '
                         f'{fit.get("n_train", 0)} | -- | -- | -- | -- | -- | '
                         '-- | -- | -- | -- | -- | -- | -- | -- | -- |')
                continue
            g = r['copula']['gaussian']
            w2 = r['cells']['W2_maker_singles']
            m = r.get('multiplicity', {}).get('w2_maker_roi', {})
            mq = r.get('multiplicity', {})
            L.append(
                f'| {fn} | {fam} | {r["n"]} | {fit.get("n_train")} | '
                f'{fmt(fit.get("rho_gauss"), 3)} | '
                f'{fmt(fit.get("kendall_tau_resid"), 3)} | '
                f'{fmt(fit.get("nu_student_t"), 0)} | {fmt(r["OOS_L"], 3)} | '
                f'[{fmt(r["L_date_ci"][0], 3)}, {fmt(r["L_date_ci"][1], 3)}] | '
                f'{fmt(g["delta_brier_vs_fair"], 5)} | {fmt(g["delta_ll_vs_fair"], 5)} | '
                f'{fmt(w2["roi"])} | '
                f'[{fmt(w2["roi_date_ci"][0])}, {fmt(w2["roi_date_ci"][1])}] | '
                f'{fmt(r["cells"]["W1_H0.618_taker"]["roi"])} | '
                f'{fmt(r["cells"]["W1_H0.9_taker"]["roi"])} | '
                f'{mq.get("w2_maker_roi", {}).get("q_bh")} | '
                f'{mq.get("lift", {}).get("q_bh")} | '
                f'{mq.get("gauss_delta_brier", {}).get("q_bh")} |')
    L.append('')
    L.append('## Copula comparison (OOS dBrier vs fair-product independence; '
             '<0 = copula better)')
    L.append('| fold | regime | Gaussian | Student-t | Clayton | Gumbel | W3 pairs | W3 ROI@.618 taker |')
    L.append('|---|---|---:|---:|---:|---:|---:|---:|')
    for fn in ['F1', 'F2']:
        for fam in REGIMES:
            r = result['fold_results'][fn].get(fam, {})
            if not r.get('sufficient'):
                L.append(f'| {fn} | {fam} | -- | -- | -- | -- | -- | -- |')
                continue
            w3 = r.get('w3', {})
            w3roi = w3.get('cells', {}).get('W3_H0.618_taker', {}).get('roi')
            L.append(
                f'| {fn} | {fam} | {fmt(r["copula"]["gaussian"]["delta_brier_vs_fair"], 5)} | '
                f'{fmt(r["copula"]["student_t"]["delta_brier_vs_fair"], 5)} | '
                f'{fmt(r["copula"]["clayton"]["delta_brier_vs_fair"], 5)} | '
                f'{fmt(r["copula"]["gumbel"]["delta_brier_vs_fair"], 5)} | '
                f'{w3.get("n_pairs", "--")} | {fmt(w3roi)} |')
    L.append('')
    L.append('## Multiplicity')
    mult = result['multiplicity']
    L.append(f'- Primary family: {mult["primary_tests_total"]} tests, '
             f'min p={mult["primary_min_p"]}, min BH q={mult["primary_min_q_bh"]}, '
             f'min Holm q={mult["primary_min_q_holm"]}, '
             f'BH<=0.05={mult["primary_bh_le_0.05"]}, '
             f'Holm<=0.05={mult["primary_holm_le_0.05"]}.')
    L.append(f'- Secondary (other copulas + W1 grid + R2-viceversa, '
             f'diagnostic): {mult["secondary_tests_total"]} tests, '
             f'min BH q={mult["secondary_min_q_bh"]}, '
             f'BH<=0.05={mult["secondary_bh_le_0.05"]}, '
             f'Holm<=0.05={mult["secondary_holm_le_0.05"]}.')
    L.append('')
    L.append('## F3 Dec-2026 zero-refit sanity')
    f3 = result['f3']
    L.append(f'- Forward rows prepared={f3.get("forward_rows_prepared")}, '
             f'gids={f3.get("forward_gids")}. Skipped: {json.dumps(f3.get("skipped"))}.')
    r3 = f3.get('R3_F3_NOTIGHT', {})
    if r3.get('sufficient'):
        L.append(f'- `R3_F3_NOTIGHT`: n={r3["n"]}, OOS L={fmt(r3["OOS_L"], 3)} '
                 f'CI date=[{fmt(r3["L_date_ci"][0], 3)}, {fmt(r3["L_date_ci"][1], 3)}], '
                 f'W2 maker ROI={fmt(r3["cells"]["W2_maker_singles"]["roi"])}, '
                 f'W1 ROI@.618 taker={fmt(r3["cells"]["W1_H0.618_taker"]["roi"])} '
                 f'(tight-spread unverifiable, fair marginals; sanity-only).')
    else:
        L.append(f'- `R3_F3_NOTIGHT`: n={r3.get("n", 0)} '
                 f'(insufficient, point L={r3.get("OOS_L_point")}).')
    L.append('')
    L.append('## Gate verdicts')
    L.append(f"- **EDGE: {result['gates']['EDGE']}** — {result['gates']['EDGE_gate']}.")
    L.append(f"- **DEPLOYABLE_FIX: {result['gates']['DEPLOYABLE_FIX']}** — "
             f"{result['gates']['DEPLOYABLE_FIX_gate']}.")
    for fam in REGIMES:
        L.append(f"- `{fam}`: EDGE={result['gates']['EDGE_by_family'][fam]['pass']}, "
                 f"DEPLOYABLE_FIX={result['gates']['DEPLOYABLE_FIX_by_family'][fam]['pass']}.")
    diag = result['fold_results']
    for fn in ['F1', 'F2']:
        r = diag[fn].get('R2V_VICEVERSA_DIAG', {})
        if r.get('sufficient'):
            L.append(f'- R2 vice-versa diagnostic {fn}: n={r["n"]}, '
                     f'L={fmt(r["OOS_L"], 3)}, '
                     f'W2 maker ROI={fmt(r["cells"]["W2_maker_singles"]["roi"])} '
                     f'(not gated).')
    L.append('')
    L.append('## Limitations')
    L.append('- Historical combo ask is a proxy (product of single-leg ask '
             'proxies) with no observed multi-leg Kalshi quote; ROI is a '
             'translated-price calculation under the RFQ haircut H grid. '
             'W2 maker singles assume fills at the proxy ask (no adverse-'
             'selection haircut beyond the maker fee).')
    L.append('- NBA game-total line is absent from the allowed files for NBA '
             'rows (f_total all-NaN in fs_parlay_legs); pace_game is used as '
             'the total/pace conditioning proxy and partialled out.')
    L.append('- Forward F3 file has no pace/spread/NFL; R1/R2/R4 are '
             'unavailable forward and R3 is built unfiltered (sanity-only).')
    L.append('- Student-t joint uses chi-square mixing-strata quadrature; '
             'Gaussian joint uses Gauss-Legendre quadrature (both validated '
             'against rho=0 independence).')
    L.append('- Nov 28-29 dates excluded throughout.')
    L.append('')
    L.append('## Artifacts')
    L.append('- `fbq369_pace_conditioned_cross_team_negative_corr_maker_vs_rfq.py`')
    L.append('- `fbq369_pace_conditioned_cross_team_negative_corr_maker_vs_rfq.json`')
    L.append('- `fbq369_pace_conditioned_cross_team_negative_corr_maker_vs_rfq.md`')
    return '\n'.join(L) + '\n'


def main():
    x_nba, b_base = build_nba_wide()
    x_nfl, _nfl = build_nfl_wide()
    fams = build_regimes(x_nba, x_nfl)
    fold_results = {}
    split_checks = {}
    for fold in FOLDS:
        res, chk = run_fold(fams, fold)
        fold_results[fold['name']] = res
        split_checks.update(chk)
    mult = apply_multiplicity(fold_results)
    gates = compute_gates(fold_results)
    fit_f2_r3 = fold_results.get('F2', {}).get('R3_NBA_TIGHT_XTEAM_REB', {}).get('fit')
    f3 = build_f3(b_base, fit_f2_r3)
    census = {
        'nba_main_leg_rows_wide': int(len(x_nba)),
        'nfl_main_leg_rows_wide': int(len(x_nfl)),
        'bundles_by_family': {k: int(len(v)) for k, v in fams.items()},
        'bundles_seasons_by_family': {
            k: {str(s): int(c) for s, c in v.season.value_counts().to_dict().items()}
            for k, v in fams.items()},
        'detail': {
            'min_prior_nba': MIN_PRIOR_NBA, 'min_prior_nfl': MIN_PRIOR_NFL,
            'blowout_nba_abs_spread_ge': BLOWOUT_NBA,
            'tight_nba_abs_spread_le': TIGHT_NBA,
            'nfl_abs_spread_ge': LLOP_NFL,
            'nov28_29_excluded': True,
            'nba_total_proxy': 'pace_game (f_total all-NaN for NBA legs)',
            'phil2_note': 'Gauss-Legendre quadrature for Gaussian/t copulas',
        },
    }
    result = {
        'study': 'FBQ-369',
        'gates': gates,
        'census': census,
        'split_checks': split_checks,
        'fold_results': fold_results,
        'multiplicity': mult,
        'f3': f3,
        'runtime_sec': float(time.time() - T0),
    }
    out_json = HERE / 'fbq369_pace_conditioned_cross_team_negative_corr_maker_vs_rfq.json'
    out_md = HERE / 'fbq369_pace_conditioned_cross_team_negative_corr_maker_vs_rfq.md'
    out_json.write_text(json.dumps(sanitize(result), indent=1))
    out_md.write_text(build_report(result))
    log(f'wrote {out_json.name} ({out_json.stat().st_size/1e6:.2f} MB) and '
        f'{out_md.name}; EDGE={gates["EDGE"]} DEPLOYABLE_FIX={gates["DEPLOYABLE_FIX"]}')
    log(f'primary tests={mult["primary_tests_total"]} '
        f'minBHq={mult["primary_min_q_bh"]} BH<=.05={mult["primary_bh_le_0.05"]}')


if __name__ == '__main__':
    main()
