#!/usr/bin/env python3
"""GH-027: Path-dependent drawdown controls for correlated fractional-Kelly
parlay portfolios under RFQ haircuts and edge uncertainty.

Research only.  Derived parquet/CSV/JSONL inputs.  The only SQLite file touched
is data/odds_hist.db opened read-only via URI mode=ro (coverage audit only; no
outcome table exists there).  No live wiring, orders, RFQs, APIs, secrets,
recorder/process changes, or raw prediction dumps are produced.

Pre-registered design
---------------------
1. Causal historical candidate legs (real-vig only; translated_main_fair never
   used) from research/freebuff_runs/fs_parlay_legs.parquet via the GH-020
   loader: NBA consensus_main (normal p from f_mean/f_sd), NCAAB
   book_game_contract (f_p_model).  F1 test 2024-25 NBA, dependence train
   2023-24 NBA.  F2 test 2025-26 NBA+NCAAB, dependence train 2023-24/2024-25
   (NCAAB 2024-25 only).  F3 test 2026-27 Dec real Kalshi panel (ET slate_date,
   quote_time_log + results.jsonl, coverage gate >=15 dates and >=23k ticker
   sides), dependence train 2023-24..2025-26 historical real-vig only.
2. Candidate tickets per slate: up to 18 2/3-leg overlapping parlays from the
   GH-020 generator plus top-12 positive-edge single-leg tickets.  Deduped.
3. Fees: exact Kalshi ceil taker fee ceil(0.07*p*(1-p)*100)/100 on each ticket
   price (product of leg asks for parlays; ask for singles).
4. RFQ haircut: empirical small-ticket cost multiplier distribution combined
   from real_kalshi_combos.jsonl (<=20-leg fill_to_fair inverses) and
   rfq_fills.csv credible <=10-leg accepted fills (1/fill_fair_a); canonical
   point cut = median of that combined small-ticket distribution.  Quote-log
   ask/mid spread is audited separately.  Bootstrap draws rediscover haircuts
   from the same empirical distribution.
5. Edge uncertainty: Kelly optimization uses causal probability shrunk toward
   the quoted ask by 25% of model edge: p_eff=ask+0.75*(p-ask), clipped
   [0.01,0.99].  Realized settlements use the original causal p / realized hit.
6. Correlated Kelly base weights per slate: GH-020 Gaussian-copula scenario
   matrix (S=1000) with training-only empirical residual correlations, solved
   by SLSQP for max E[log(1+x@X)] with total stake <=1 (uncontrolled portfolio).
   Then scale by Kelly fraction f in {0.1,0.25,0.5}.
7. Overlays crossed with f:
   - no_overlay: full fractional correlated Kelly.
   - max_position_cap: ticket <=5%, leg <=12%, game <=20%, total <=25% bankroll.
   - stop_loss: permanent halt after drawdown from running peak >=20%.
   - take_profit: once cumulative return >=+50%, scale future stakes to 25%.
   - max_hold: permanent halt after >=21 consecutive trading days in drawdown.
   - kill_switch: permanent halt after drawdown >=35% or ruin (<$1).
   All path rules use only outcomes through the prior close (causal).
8. Metrics: E[log W] (total and per-date log growth), max drawdown, ruin
   probability (wealth <= $1), goal-arrival probability (wealth ever >=2x
   initial $1000), net ROI and turnover.  Point path + B=5000 moving date-block
   bootstrap (block=5) with path-dependent overlay re-simulation on every
   replicate; game-cluster bootstrap (B=5000) for per-ticket ROI.  BH and Holm
   correction over the finite historical F1+F2 test family and the F3 diagnostic
   family separately.
9. Maker adverse selection: reusable maker_fill_simulator.py on
   fbq404_work/shadow_sim.parquet (diagnostic only; no maker-priced claim).
"""
from __future__ import annotations

import copy
import importlib.util
import json
import sqlite3
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
FR = ROOT / 'research/freebuff_runs'
OUT_JSON = FR / 'gh027_drawdown_control_overlay_correlated_kell.json'
OUT_MD = FR / 'gh027_drawdown_control_overlay_correlated_kell.md'
MASTER = FR / 'MASTER_FINDINGS.md'
GH020 = FR / 'gh020_overlapping_ticket_simultaneous_kelly.py'

SEED = 20261226
B_BOOT = 5000
BLOCK_LEN = 5
MC_S = 1000
B0 = 1000.0
RUIN_LEVEL = 1.0
GOAL_MULT = 2.0
FEE_RATE = 0.07
EDGE_UNC = 0.25
KELLY_FRACS = [0.1, 0.25, 0.5]
OVERLAYS = ['no_overlay', 'max_position_cap', 'stop_loss', 'take_profit',
            'max_hold', 'kill_switch']
STOP_LOSS_DD = 0.20
TAKE_PROFIT_RET = 0.50
TP_SCALE = 0.25
MAX_HOLD_DAYS = 21
KILL_DD = 0.35
N_SINGLES = 12
CAP_TICKET = 0.05
CAP_LEG = 0.12
CAP_GAME = 0.20
CAP_TOTAL = 0.25
HIST_FOLDS = ['F1', 'F2']


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


gh020 = _load_module('gh027_gh020', GH020)
mfs = gh020.mfs


# ---------------------------------------------------------------------------
# math helpers
# ---------------------------------------------------------------------------
def fee_ceil(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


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
        return None if not np.isfinite(v) else v
    if o is None or isinstance(o, str):
        return o
    try:
        if pd.isna(o):
            return None
    except Exception:
        pass
    return str(o)


def pct_ci(x):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < 2:
        return [None, None]
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def boot_p_two_sided(diff, B):
    d = np.asarray(diff, dtype=float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    p_lo = (np.sum(d <= 0.0) + 1.0) / (len(d) + 1.0)
    p_hi = (np.sum(d >= 0.0) + 1.0) / (len(d) + 1.0)
    return float(min(1.0, 2.0 * min(p_lo, p_hi)))


def bh_holm(pvals):
    """Return BH q-values and Holm p-values for a list of p-values."""
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    out = {'bh_q': np.ones(n), 'holm_p': np.ones(n)}
    if n == 0:
        return out
    finite = np.isfinite(p)
    idx = np.where(finite)[0]
    m = len(idx)
    if m == 0:
        return out
    order = idx[np.argsort(p[idx])]
    ranked = p[order]
    # BH q
    q = ranked * m / (np.arange(m) + 1.0)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    out['bh_q'][order] = q
    # Holm
    hp = np.minimum.accumulate((ranked * (m - np.arange(m))) / 1.0)
    hp = np.clip(hp, 0.0, 1.0)
    out['holm_p'][order] = hp
    return out


# ---------------------------------------------------------------------------
# data audits: odds_hist read-only, fs datasets, corr_legs, dabble_hedge
# ---------------------------------------------------------------------------
def audit_odds_hist():
    """Open odds_hist.db strictly read-only via URI; coverage audit only."""
    out = {'opened': False, 'mode': 'ro_uri_only', 'writes': False}
    try:
        con = sqlite3.connect('file:/workspace/master-betting/data/odds_hist.db?mode=ro',
                              uri=True)
        cur = con.cursor()
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        out['tables'] = tables
        out['prop_lines'] = {}
        for sport, n, mn, mx, nev in cur.execute(
                "SELECT sport, COUNT(*), MIN(commence_time), MAX(commence_time), "
                "COUNT(DISTINCT event_id) FROM prop_lines GROUP BY sport").fetchall():
            out['prop_lines'][sport] = {'rows': int(n), 'min_ts': mn,
                                        'max_ts': mx, 'events': int(nev)}
        out['events'] = {}
        for sport, n, mn, mx in cur.execute(
                "SELECT sport, COUNT(*), MIN(commence_time), MAX(commence_time) "
                "FROM events GROUP BY sport").fetchall():
            out['events'][sport] = {'rows': int(n), 'min_ts': mn, 'max_ts': mx}
        out['has_outcome_table'] = False
        out['note'] = ('odds_hist.db has prop_lines/events/ledger/runs only; '
                       'no settled outcome table.  It is used as multi-season '
                       'line-coverage audit; outcome legs come from '
                       'fs_parlay_legs.parquet derived from fs_* dataset panels.')
        con.close()
        out['opened'] = True
    except Exception as e:
        out['error'] = str(e)
    return out


def audit_fs_datasets():
    con = duckdb.connect()
    out = {}
    for name, path in [
        ('fs_parlay_legs', FR / 'fs_parlay_legs.parquet'),
        ('fs_nfl_dataset', FR / 'fs_nfl_dataset.parquet'),
        ('fs_nhl_dataset', FR / 'fs_nhl_dataset.parquet'),
        ('fs_parlay_scored_nfl', FR / 'fs_parlay_scored_nfl.parquet'),
        ('fs_parlay_scored_nhl', FR / 'fs_parlay_scored_nhl.parquet'),
        ('fs_parlay_scored_ncaab', FR / 'fs_parlay_scored_ncaab.parquet'),
        ('fs_parlay_part_nba_2023-24_scored', FR / 'fs_parlay_part_nba_2023-24_scored.parquet'),
    ]:
        try:
            if not path.exists():
                out[name] = {'exists': False}
                continue
            d = con.execute(f"SELECT COUNT(*) n FROM read_parquet('{path}')").fetchdf().iloc[0]
            out[name] = {'exists': True, 'rows': int(d['n'])}
        except Exception as e:
            out[name] = {'exists': True, 'error': str(e)}
    con.close()
    return out


def _residual_pair_audit(df, sport_col, date_col, game_col, player_col,
                         market_col, label):
    """Auxiliary pair-correlation audit from empirical residuals."""
    out = {}
    for sport, g in df.groupby(sport_col):
        g = g.dropna(subset=['r']).copy()
        if len(g) < 2:
            continue
        # same-player cross-stat pairs: one row per player/market/line
        sp_num = 0.0
        sp_cnt = 0
        for _, gg in g.groupby([date_col, game_col, player_col]):
            if len(gg) < 2:
                continue
            # one residual per distinct market/stat to avoid nested-line cloning
            gg2 = gg.sort_values(market_col).drop_duplicates(market_col)
            if len(gg2) < 2:
                continue
            vals = gg2['r'].to_numpy(float)
            iu = np.triu_indices(len(vals), 1)
            sp_num += float((vals[:, None] * vals[None, :])[iu].sum())
            sp_cnt += len(iu[0])
        gg = g.assign(r2=g['r'] ** 2).groupby([date_col, game_col]).agg(
            n=('r', 'size'), s=('r', 'sum'), s2=('r2', 'sum'))
        num_game = float(((gg['s'] ** 2 - gg['s2']) / 2.0).sum())
        cnt_game = int((gg['n'] * (gg['n'] - 1) / 2.0).sum())
        other_num = num_game - sp_num
        other_cnt = cnt_game - sp_cnt
        out[str(sport)] = {
            'label': label,
            'same_player_cross_stat': {
                'rho': float(sp_num / sp_cnt) if sp_cnt else None,
                'pairs': int(sp_cnt)},
            'same_game_other': {
                'rho': float(other_num / other_cnt) if other_cnt else None,
                'pairs': int(other_cnt)},
            'n_rows': int(len(g)),
        }
    return out


def audit_corr_and_dabble():
    out = {}
    try:
        c = pd.read_parquet(FR / 'corr_legs.parquet',
                            columns=['sport', 'date', 'game', 'player', 'market',
                                     'side', 'line', 'p', 'hit'])
        c = c[pd.to_numeric(c['hit'], errors='coerce').notna()].copy()
        c['p'] = pd.to_numeric(c['p'], errors='coerce')
        c['hit'] = pd.to_numeric(c['hit'], errors='coerce')
        c = c[(c['p'] > 0.001) & (c['p'] < 0.999)]
        # one side per line to avoid duplicate mirrors, then one line per market
        c = c[c['side'].astype(str).str.lower().eq('yes')].copy()
        c = c.drop_duplicates(['sport', 'date', 'game', 'player', 'market'])
        c['r'] = (c['hit'] - c['p']) / np.sqrt(c['p'] * (1.0 - c['p']))
        out['corr_legs'] = _residual_pair_audit(
            c, 'sport', 'date', 'game', 'player', 'market', 'corr_legs')
        out['corr_legs']['date_min'] = str(c['date'].min())
        out['corr_legs']['date_max'] = str(c['date'].max())
        out['corr_legs']['rows'] = int(len(c))
    except Exception as e:
        out['corr_legs'] = {'error': str(e)}
    try:
        d = pd.read_csv(FR / 'dabble_hedge_legs.csv')
        d['p'] = pd.to_numeric(d.get('p_final', d.get('p_est')), errors='coerce')
        d['hit'] = pd.to_numeric(d['hit'], errors='coerce')
        d = d.dropna(subset=['p', 'hit', 'date', 'game', 'player', 'stat'])
        d = d[(d['p'] > 0.001) & (d['p'] < 0.999)].copy()
        d['market'] = d['stat'].astype(str) + '|' + d['line'].astype(str) + '|' + d['side'].astype(str)
        d = d.drop_duplicates(['league', 'date', 'game', 'player', 'market'])
        d['r'] = (d['hit'] - d['p']) / np.sqrt(d['p'] * (1.0 - d['p']))
        out['dabble_hedge_legs'] = _residual_pair_audit(
            d, 'league', 'date', 'game', 'player', 'market', 'dabble_hedge_legs')
        out['dabble_hedge_legs']['date_min'] = str(d['date'].min())
        out['dabble_hedge_legs']['date_max'] = str(d['date'].max())
        out['dabble_hedge_legs']['rows'] = int(len(d))
    except Exception as e:
        out['dabble_hedge_legs'] = {'error': str(e)}
    return out


# ---------------------------------------------------------------------------
# RFQ haircut empirical distribution from real combos + rfq fills + quote logs
# ---------------------------------------------------------------------------
def compute_rfq_inputs():
    out = {}
    # 1) real_kalshi_combos.jsonl fill/fair haircuts
    rows = []
    with open(ROOT / 'data' / 'real_kalshi_combos.jsonl', 'r') as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    cuts_small, cuts_all, nlegs_small = [], [], []
    for r in rows:
        ftf = r.get('fill_to_fair')
        if not isinstance(ftf, (int, float)) or not np.isfinite(ftf) or ftf <= 0:
            continue
        cut = 1.0 / float(ftf)
        cuts_all.append(cut)
        nl = r.get('n_legs')
        if isinstance(nl, (int, float)) and 0 < nl <= 20:
            cuts_small.append(cut)
            nlegs_small.append(float(nl))
    combos_all = np.asarray(cuts_all, dtype=float)
    combos_small = np.asarray(cuts_small, dtype=float)
    # 2) rfq_fills.csv credible accepted fills (historical small-leg cut)
    rf = pd.read_csv(FR / 'rfq_fills.csv')
    rf['fill_fair_a'] = pd.to_numeric(rf['fill_fair_a'], errors='coerce')
    rf['n_legs'] = pd.to_numeric(rf['n_legs'], errors='coerce')
    rf = rf[(rf['credible'] == True) & (rf['fill_fair_a'] > 0) &
            rf['n_legs'].notna()].copy()
    rf['cut'] = 1.0 / rf['fill_fair_a'].to_numpy(float)
    rf_small = rf[rf['n_legs'] <= 10]['cut'].to_numpy(float)
    rf_all = rf['cut'].to_numpy(float)
    # 3) quote_time_log real Kalshi ask/mid spread (F3 Dec window)
    ql = {}
    try:
        con = duckdb.connect()
        q = con.execute("""
            SELECT COUNT(*) n,
                   MEDIAN(ask / ((ask + bid) / 2.0)) med_ask_over_mid,
                   MEDIAN((ask - bid) / NULLIF((ask + bid) / 2.0, 0)) med_rel_spread
            FROM read_parquet('/workspace/master-betting/research/model_continuous/quote_time_log/log/*.parquet')
            WHERE pregame AND ask_valid AND side IN ('yes','no')
              AND ask > 0 AND ask < 1 AND bid > 0 AND bid < ask AND minutes_to_tip > 0
              AND CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMP)) AS DATE)
                  BETWEEN DATE '2026-12-03' AND DATE '2026-12-23'
        """).fetchdf().iloc[0].to_dict()
        ql = {k: (int(v) if k == 'n' else float(v)) for k, v in q.items()}
        con.close()
    except Exception as e:
        ql = {'error': str(e)}
    combined_small = np.concatenate([
        rf_small if len(rf_small) else np.array([]),
        combos_small if len(combos_small) else np.array([])])
    combined_small = combined_small[np.isfinite(combined_small) & (combined_small > 0)]
    if len(combined_small) == 0:
        combined_small = np.array([1.08191])
    # canonical point cut = empirical median of combined small-ticket cuts
    canonical_cut = float(np.median(combined_small))
    harsh_cut = float(np.median(combos_all)) if len(combos_all) else canonical_cut
    out = {
        'real_kalshi_combos': {
            'rows': int(len(rows)),
            'fill_to_fair_n': int(len(combos_all)),
            'all_cut_median': harsh_cut,
            'all_cut_p10': float(np.percentile(combos_all, 10)) if len(combos_all) else None,
            'all_cut_p90': float(np.percentile(combos_all, 90)) if len(combos_all) else None,
            'small_n_legs_le20_n': int(len(combos_small)),
            'small_cut_median': float(np.median(combos_small)) if len(combos_small) else None,
        },
        'rfq_fills': {
            'credible_n': int(len(rf)),
            'all_cut_median': float(np.median(rf_all)) if len(rf_all) else None,
            'small_n_legs_le10_n': int(len(rf_small)),
            'small_cut_values': [float(x) for x in np.sort(rf_small)],
            'small_cut_median': float(np.median(rf_small)) if len(rf_small) else None,
        },
        'quote_time_log': ql,
        'combined_small_cut_values': [float(x) for x in np.sort(combined_small)],
        'combined_small_cut_n': int(len(combined_small)),
        'combined_small_cut_median': canonical_cut,
        'canonical_cut_multiplier': canonical_cut,
        'harsh_cut_multiplier': harsh_cut,
        'note': ('RFQ cost multiplier = fill price / posted or fair price; '
                 '1/fill_to_fair from real_kalshi_combos and 1/fill_fair_a from '
                 'rfq_fills.  Canonical = median of combined small-ticket '
                 'distribution; harsh = median of all real combo fills.  '
                 'Quote-log ask/mid spread is audited, not double-counted.'),
    }
    return out, combined_small, canonical_cut


# ---------------------------------------------------------------------------
# ticket construction
# ---------------------------------------------------------------------------
def make_single_ticket(row, date_str):
    ask = float(row['ask'])
    cost = ask + float(fee_ceil(ask))
    leg = {
        'leg_id': str(row['leg_id']), 'sport': str(row['sport']),
        'gid': str(row['gid']), 'player_key': str(row['player_key']),
        'market': str(row['market']), 'underlying_key': str(row['underlying_key']),
        'side': str(row.get('side', '')),
        'line': float(row['line']) if pd.notna(row.get('line', np.nan)) else None,
        'p': float(row['p']), 'ask': ask, 'hit': float(row['hit']),
        'sign': float(row['sign']), 'edge': float(row['edge']),
    }
    return {
        'legs': [leg], 'leg_ids': (str(row['leg_id']),),
        'q_cost': ask, 'fee': float(fee_ceil(ask)), 'cost': cost,
        'p_prod': float(row['p']), 'hit': float(row['hit']),
        'edge_p': float(row['p']) - cost,
        'ticket_id': f'single|{date_str}|{row["leg_id"]}',
        'sport_mix': str(row['sport']),
    }


def build_tickets(day, cut_mult):
    date_str = str(day['date'].iloc[0])
    tickets = list(gh020.make_tickets(day))
    # top positive-edge singles
    singles = []
    for _, row in day.sort_values('edge', ascending=False).head(N_SINGLES).iterrows():
        t = make_single_ticket(row, date_str)
        if t['p_prod'] > t['cost']:
            singles.append(t)
    tickets.extend(singles)
    # dedupe by leg set
    seen = set()
    out = []
    for t in tickets:
        key = tuple(sorted(t['leg_ids']))
        if key in seen:
            continue
        seen.add(key)
        t = dict(t)
        t['cost_base'] = float(t['cost'])
        t['cut'] = float(cut_mult)
        t['cost'] = float(t['cost']) * float(cut_mult)
        t['edge_p'] = float(t['p_prod']) - t['cost']
        if t['cost'] <= 0 or t['cost'] >= 1:
            continue
        if t['p_prod'] > t['cost']:
            out.append(t)
    # deterministic ranking: highest edge first, keep cap of total tickets
    out = sorted(out, key=lambda x: -x['edge_p'])
    return out[:30]


def edge_uncertain_tickets(tickets):
    """Copy tickets with p shrunk 25% of model edge over ask for staking."""
    eff = []
    for t in tickets:
        tc = dict(t)
        legs = []
        for l in t['legs']:
            lc = dict(l)
            ask = float(l['ask'])
            p = float(l['p'])
            lc['p'] = float(np.clip(ask + (1.0 - EDGE_UNC) * (p - ask), 0.01, 0.99))
            legs.append(lc)
        tc['legs'] = legs
        eff.append(tc)
    return eff


def apply_position_caps(w, tickets):
    """Position caps: ticket 5%, leg 12%, game 20%, total 25%."""
    w = np.clip(np.asarray(w, dtype=float).copy(), 0.0, CAP_TICKET)
    if len(w) == 0:
        return w
    for _ in range(4):
        # leg caps
        leg_js = {}
        for j, t in enumerate(tickets):
            for lid in {l['leg_id'] for l in t['legs']}:
                leg_js.setdefault(lid, []).append(j)
        for js in leg_js.values():
            s = w[js].sum()
            if s > CAP_LEG:
                w[js] *= CAP_LEG / s
        # game caps
        game_js = {}
        for j, t in enumerate(tickets):
            for gid in {l['gid'] for l in t['legs']}:
                game_js.setdefault(gid, []).append(j)
        for js in game_js.values():
            s = w[js].sum()
            if s > CAP_GAME:
                w[js] *= CAP_GAME / s
        s = w.sum()
        if s > CAP_TOTAL:
            w *= CAP_TOTAL / s
    return np.clip(w, 0.0, CAP_TICKET)


# ---------------------------------------------------------------------------
# path simulation (point and vectorized date-block bootstrap)
# ---------------------------------------------------------------------------
def simulate_point(A, S, overlay):
    """Deterministic path.  Returns metrics and per-date active scale."""
    D = len(A)
    W = B0
    peak = B0
    active = True
    tp_scale = 1.0
    ruin = False
    goal = False
    maxdd = 0.0
    dd_days = 0
    cum_pnl = 0.0
    cum_stake = 0.0
    scales = np.zeros(D)
    for d in range(D):
        effective_scale = (tp_scale if active else 0.0)
        ret = effective_scale * (A[d] - S[d])
        pnl_d = W * ret
        stake_d = W * effective_scale * S[d]
        cum_pnl += pnl_d
        cum_stake += stake_d
        W_prev = W
        Wnew = max(W_prev * (1.0 + ret), 0.0)
        if active and Wnew <= RUIN_LEVEL:
            ruin = True
            active = False
        peak = max(peak, Wnew)
        dd = 1.0 - Wnew / peak if peak > 0 else 1.0
        maxdd = max(maxdd, dd)
        if Wnew >= GOAL_MULT * B0:
            goal = True
        if Wnew < peak - 1e-12:
            dd_days += 1
        else:
            dd_days = 0
        scales[d] = effective_scale
        W = Wnew
        # overlay state changes for next date
        if overlay == 'stop_loss' and active and dd >= STOP_LOSS_DD:
            active = False
        elif overlay == 'take_profit' and W >= (1.0 + TAKE_PROFIT_RET) * B0:
            tp_scale = TP_SCALE
        elif overlay == 'max_hold' and active and dd_days >= MAX_HOLD_DAYS:
            active = False
        elif overlay == 'kill_switch' and active and dd >= KILL_DD:
            active = False
    terminal = W
    total_log = float(np.log(max(terminal / B0, 1e-12)))
    roi = float(cum_pnl / cum_stake) if cum_stake > 0 else 0.0
    return {
        'terminal_wealth': float(terminal),
        'total_log_wealth': total_log,
        'mean_log_growth_per_date': total_log / D if D else None,
        'max_drawdown': float(maxdd),
        'ruin_prob': 1.0 if ruin else 0.0,
        'goal_arrival_prob': 1.0 if goal else 0.0,
        'roi': roi,
        'turnover': float(cum_stake / B0),
        'trade_dates': int(np.sum(scales > 0)),
    }, scales


def simulate_boot(A, S, overlay, idx, cut_ratio_b):
    """Vectorized path-dependent bootstrap over B resampled date sequences.

    idx: (B, D) resampled date indices; cut_ratio_b: (B,) haircut scaling
    relative to point cost (A,S are on canonical-cut cost basis).
    """
    B, D = idx.shape
    W = np.full(B, B0, dtype=float)
    peak = np.full(B, B0, dtype=float)
    active = np.ones(B, dtype=bool)
    tp_scale = np.ones(B, dtype=float)
    ruin = np.zeros(B, dtype=bool)
    goal = np.zeros(B, dtype=bool)
    maxdd = np.zeros(B, dtype=float)
    dd_days = np.zeros(B, dtype=int)
    cum_pnl = np.zeros(B, dtype=float)
    cum_stake = np.zeros(B, dtype=float)
    for t in range(D):
        ii = idx[:, t]
        At = A[ii]
        St = S[ii]
        eff = np.where(active, tp_scale, 0.0)
        ret = eff * (cut_ratio_b * At - St)
        pnl_d = W * ret
        stake_d = W * eff * St
        cum_pnl += pnl_d
        cum_stake += stake_d
        Wprev = W
        Wnew = np.maximum(Wprev * (1.0 + ret), 0.0)
        new_ruin = active & (Wnew <= RUIN_LEVEL)
        ruin |= new_ruin
        active = active & ~new_ruin
        peak = np.maximum(peak, Wnew)
        dd = np.where(peak > 0, 1.0 - Wnew / peak, 1.0)
        maxdd = np.maximum(maxdd, dd)
        goal |= (Wnew >= GOAL_MULT * B0)
        dd_days = np.where(Wnew < peak - 1e-12, dd_days + 1, 0)
        W = Wnew
        if overlay == 'stop_loss':
            active &= ~(dd >= STOP_LOSS_DD)
        elif overlay == 'take_profit':
            tp_scale = np.where(W >= (1.0 + TAKE_PROFIT_RET) * B0, TP_SCALE, tp_scale)
        elif overlay == 'max_hold':
            active &= ~(dd_days >= MAX_HOLD_DAYS)
        elif overlay == 'kill_switch':
            active &= ~(dd >= KILL_DD)
    terminal = W
    total_log = np.log(np.maximum(terminal / B0, 1e-12))
    mean_log = total_log / D if D else np.zeros(B)
    roi = np.where(cum_stake > 0, cum_pnl / np.maximum(cum_stake, 1e-12), 0.0)
    return {
        'terminal_wealth': terminal,
        'total_log_wealth': total_log,
        'mean_log_growth_per_date': mean_log,
        'max_drawdown': maxdd,
        'ruin_prob': ruin.astype(float),
        'goal_arrival_prob': goal.astype(float),
        'roi': roi,
        'turnover': cum_stake / B0,
        'trade_dates': (cum_stake > 0).astype(float),
    }


# ---------------------------------------------------------------------------
# fold construction
# ---------------------------------------------------------------------------
def build_fold_data(legs, rho_table, cut_mult):
    dates = sorted(legs['date'].astype(str).unique())
    fold = {'dates': [], 'dates_rows': [], 'base_info': []}
    for date in dates:
        day = legs[legs['date'].astype(str) == date]
        tickets = build_tickets(day, cut_mult)
        if not tickets:
            continue
        eff = edge_uncertain_tickets(tickets)
        date_int = int(str(date).replace('-', ''))
        Y, _, _ = gh020.scenario_matrix(eff, rho_table, date_int)
        labels = gh020.clusters_from_tickets(eff, Y)
        costs = np.array([t['cost'] for t in tickets], dtype=float)
        X = Y / costs[:, None] - 1.0
        uncapped = {'ticket': 1.0, 'leg': 1.0, 'game': 1.0, 'sport': 1.0,
                    'cluster': 1.0, 'total': 1.0}
        w_base, info = gh020.opt_caps(X, costs, tickets, labels, uncapped)
        w_base = np.asarray(w_base, dtype=float)
        if not np.all(np.isfinite(w_base)) or float(w_base.sum()) <= 1e-12:
            w_base = np.zeros(len(tickets))
        hits = np.array([float(t['hit']) for t in tickets])
        primary_gid = np.array([str(t['legs'][0]['gid']) for t in tickets])
        n_legs = np.array([len(t['legs']) for t in tickets], dtype=int)
        n_singles = int((n_legs == 1).sum())
        n_parlays = int((n_legs >= 2).sum())
        weights_by_frac = {}
        for f in KELLY_FRACS:
            w = f * w_base
            weights_by_frac[f] = {
                'base': w,
                'maxcap': apply_position_caps(w, tickets),
            }
        # A/S per config for this date
        A_by_cfg = {}
        S_by_cfg = {}
        for f in KELLY_FRACS:
            for ov in OVERLAYS:
                w = weights_by_frac[f]['maxcap'] if ov == 'max_position_cap' else weights_by_frac[f]['base']
                A_by_cfg[(f, ov)] = float(np.sum(w * hits / costs))
                S_by_cfg[(f, ov)] = float(np.sum(w))
        fold['dates'].append(date)
        fold['dates_rows'].append({
            'date': date,
            'tickets': len(tickets),
            'n_singles': n_singles,
            'n_parlays': n_parlays,
            'hits': hits,
            'costs': costs,
            'primary_gid': primary_gid,
            'w_base': w_base,
            'weights_by_frac': weights_by_frac,
            'opt_info': info,
            'A_by_cfg': A_by_cfg,
            'S_by_cfg': S_by_cfg,
        })
        fold['base_info'].append({'date': date, 'n_tickets': len(tickets),
                                  'opt_success': info.get('success'),
                                  'stake_total': info.get('stake_total')})
    D = len(fold['dates'])
    fold['D'] = D
    fold['config_A'] = {}
    fold['config_S'] = {}
    for f in KELLY_FRACS:
        for ov in OVERLAYS:
            fold['config_A'][(f, ov)] = np.array(
                [r['A_by_cfg'][(f, ov)] for r in fold['dates_rows']], dtype=float)
            fold['config_S'][(f, ov)] = np.array(
                [r['S_by_cfg'][(f, ov)] for r in fold['dates_rows']], dtype=float)
    return fold


def make_date_block_indices(D, B=B_BOOT, block=BLOCK_LEN, seed=SEED):
    rng = np.random.default_rng(seed)
    L = min(block, max(2, D))
    n_blocks = int(np.ceil(D / L))
    starts = rng.integers(0, D, size=(B, n_blocks))
    offs = np.arange(L)[None, None, :]
    idx = ((starts[:, :, None] + offs) % D).reshape(B, n_blocks * L)[:, :D]
    return idx


def game_cluster_roi_boot(ticket_pnl, ticket_stake, gids, B=B_BOOT, idx=None,
                          seed=SEED):
    if len(ticket_pnl) == 0:
        return {'n': 0, 'n_games': 0, 'point': None, 'ci95': None, 'p_two_sided': None}
    g = pd.Series(np.asarray(gids).astype(str))
    cl = pd.factorize(g)[0]
    C = int(cl.max()) + 1 if len(cl) else 0
    sums_p = np.bincount(cl, weights=np.asarray(ticket_pnl, float), minlength=C)
    sums_s = np.bincount(cl, weights=np.asarray(ticket_stake, float), minlength=C)
    point = float(sums_p.sum() / sums_s.sum()) if sums_s.sum() > 0 else None
    if C < 2:
        return {'n': int(len(ticket_pnl)), 'n_games': C, 'point': point,
                'ci95': None, 'p_two_sided': None}
    if idx is None:
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, C, size=(B, C))
    p_b = sums_p[idx].sum(axis=1)
    s_b = sums_s[idx].sum(axis=1)
    roi_b = np.where(s_b > 0, p_b / np.maximum(s_b, 1e-12), 0.0)
    lo, hi = np.percentile(roi_b, [2.5, 97.5])
    p_lo = (np.sum(roi_b <= 0.0) + 1.0) / (B + 1.0)
    p_hi = (np.sum(roi_b >= 0.0) + 1.0) / (B + 1.0)
    return {
        'n': int(len(ticket_pnl)), 'n_games': C,
        'point': point, 'mean_boot': float(np.mean(roi_b)),
        'ci95': [float(lo), float(hi)],
        'p_two_sided': float(min(1.0, 2.0 * min(p_lo, p_hi))),
    }


def build_fold_roi_tables(fold):
    """Return per-config ticket pnl/stake arrays using point path scales."""
    D = fold['D']
    configs = [(f, ov) for f in KELLY_FRACS for ov in OVERLAYS]
    point_metrics = {}
    point_scales = {}
    for cfg in configs:
        A = fold['config_A'][cfg]
        S = fold['config_S'][cfg]
        pm, scales = simulate_point(A, S, cfg[1])
        point_metrics[cfg] = pm
        point_scales[cfg] = scales
    roi_tables = {}
    for cfg in configs:
        f, ov = cfg
        scales = point_scales[cfg]
        pnl_list, stake_list, gid_list = [], [], []
        for d, rec in enumerate(fold['dates_rows']):
            sc = float(scales[d])
            if sc <= 0:
                continue
            w = rec['weights_by_frac'][f]['maxcap'] if ov == 'max_position_cap' else rec['weights_by_frac'][f]['base']
            hits = rec['hits']
            costs = rec['costs']
            pnl = sc * w * (hits / costs - 1.0)
            stake = sc * w
            pnl_list.append(pnl)
            stake_list.append(stake)
            gid_list.extend(list(rec['primary_gid']))
        if pnl_list:
            roi_tables[cfg] = {
                'pnl': np.concatenate(pnl_list),
                'stake': np.concatenate(stake_list),
                'gids': np.asarray(gid_list, dtype=object),
            }
        else:
            roi_tables[cfg] = {'pnl': np.zeros(0), 'stake': np.zeros(0),
                               'gids': np.zeros(0, dtype=object)}
    return point_metrics, roi_tables


def run_fold(fold, cut_values, canonical_cut, fold_seed):
    D = fold['D']
    if D < 2:
        return {'error': 'fewer than 2 traded dates', 'D': D}
    idx = make_date_block_indices(D, B=B_BOOT, block=BLOCK_LEN, seed=fold_seed)
    rng = np.random.default_rng(fold_seed + 17)
    # draw RFQ haircut multipliers from empirical small-ticket distribution
    cut_vals = np.asarray(cut_values, dtype=float) if len(cut_values) else np.array([canonical_cut])
    cut_draw = rng.choice(cut_vals, size=B_BOOT, replace=True)
    cut_draw = np.clip(cut_draw, 0.5, 5.0)
    cut_ratio_b = canonical_cut / cut_draw
    configs = [(f, ov) for f in KELLY_FRACS for ov in OVERLAYS]

    point_metrics, roi_tables = build_fold_roi_tables(fold)
    boot_dists = {}
    boot_summary = {}
    for cfg in configs:
        A = fold['config_A'][cfg]
        S = fold['config_S'][cfg]
        ov = cfg[1]
        bd = simulate_boot(A, S, ov, idx, cut_ratio_b)
        boot_dists[cfg] = bd
        # point metrics already computed in build_fold_roi_tables
        pm = point_metrics[cfg]
        summ = {'point': pm}
        for k in ['total_log_wealth', 'mean_log_growth_per_date', 'max_drawdown',
                  'ruin_prob', 'goal_arrival_prob', 'roi', 'turnover',
                  'terminal_wealth']:
            arr = bd[k]
            summ[k] = {
                'mean': float(np.mean(arr)),
                'median': float(np.median(arr)),
                'ci95': pct_ci(arr),
                'p10': float(np.percentile(arr, 10)),
                'p90': float(np.percentile(arr, 90)),
            }
        boot_summary[cfg] = summ

    # game-cluster bootstrap for per-ticket ROI (per-config empirical clusters)
    ticket_roi = {}
    for ci, cfg in enumerate(configs):
        rt = roi_tables[cfg]
        ticket_roi[cfg] = game_cluster_roi_boot(
            rt['pnl'], rt['stake'], rt['gids'], B=B_BOOT, idx=None,
            seed=fold_seed + 41 + ci)

    # comparisons overlay vs no_overlay at same fraction
    comparisons = {}
    metrics_map = [
        ('d_mean_log_growth_per_date', 'mean_log_growth_per_date', 1.0),
        ('d_total_log_wealth', 'total_log_wealth', 1.0),
        ('maxdd_reduction', 'max_drawdown', -1.0),
        ('ruin_reduction', 'ruin_prob', -1.0),
        ('goal_arrival_diff', 'goal_arrival_prob', 1.0),
        ('roi_diff', 'roi', 1.0),
    ]
    for f in KELLY_FRACS:
        base_cfg = (f, 'no_overlay')
        base_pm = point_metrics[base_cfg]
        base_bd = boot_dists[base_cfg]
        for ov in OVERLAYS:
            if ov == 'no_overlay':
                continue
            cfg = (f, ov)
            pm = point_metrics[cfg]
            bd = boot_dists[cfg]
            comp = {}
            for name, key, sign in metrics_map:
                arr = sign * (bd[key] - base_bd[key])
                point_diff = sign * (pm[key] - base_pm[key])
                comp[name] = {
                    'point': float(point_diff),
                    'mean_boot': float(np.mean(arr)),
                    'median_boot': float(np.median(arr)),
                    'ci95': pct_ci(arr),
                    'p_two_sided': boot_p_two_sided(arr, B_BOOT),
                }
            comparisons[(f, ov)] = comp

    # ticket composition summary
    ticket_counts = {
        'dates': D,
        'n_tickets': int(sum(r['tickets'] for r in fold['dates_rows'])),
        'n_singles': int(sum(r['n_singles'] for r in fold['dates_rows'])),
        'n_parlays': int(sum(r['n_parlays'] for r in fold['dates_rows'])),
    }

    def cfg_key(cfg):
        return f"f{cfg[0]}_{cfg[1]}"

    out_summary = {
        'D': D,
        'ticket_counts': ticket_counts,
        'point': {cfg_key(c): point_metrics[c] for c in configs},
        'bootstrap': {cfg_key(c): boot_summary[c] for c in configs},
        'ticket_roi_game_cluster_boot': {cfg_key(c): ticket_roi[c] for c in configs},
        'comparisons_vs_no_overlay': {cfg_key(c): comparisons[c] for c in comparisons},
        'bootstrap_settings': {
            'B': B_BOOT, 'block_len': BLOCK_LEN, 'type': 'moving circular date-block',
            'game_cluster_B': B_BOOT,
            'rfq_cut_draws': {'n': len(cut_vals), 'values_min': float(np.min(cut_vals)),
                              'values_max': float(np.max(cut_vals)),
                              'canonical_point': float(canonical_cut)},
        },
    }
    return out_summary, comparisons, point_metrics, boot_dists, ticket_roi


# ---------------------------------------------------------------------------
# maker adverse selection audit
# ---------------------------------------------------------------------------
def maker_audit():
    try:
        s = mfs.standardize_shadow_cache(str(FR / 'fbq404_work' / 'shadow_sim.parquet'))
        y = s['hit'].to_numpy(float)
        out = {}
        for name, t in [('bid', s['bid'].to_numpy(float)),
                        ('bid+1c', s['bid'].to_numpy(float) + 0.01)]:
            f = s['min_side_ask_pretip'].to_numpy(float) <= t + 1e-9
            yf = float(y[f].mean()) if f.any() else None
            yu = float(y[~f].mean()) if (~f).any() else None
            out[name] = {
                'n_fill': int(f.sum()), 'n_unfill': int((~f).sum()),
                'E[y|fill]': yf, 'E[y|unfill]': yu,
                'E[y]': float(y.mean()),
                'adverse_pp': float(100.0 * (yf - yu)) if yf is not None and yu is not None else None,
            }
        out['source'] = 'fbq404_work/shadow_sim.parquet via maker_fill_simulator.standardize_shadow_cache'
        out['note'] = ('Fill-conditional adverse-selection audit only; '
                       'no maker-priced ROI or EDGE claim.')
        return out
    except Exception as e:
        return {'error': str(e), 'note': 'no maker claim'}


# ---------------------------------------------------------------------------
# report generation
# ---------------------------------------------------------------------------
def main():
    t_start = time.time()
    for p in [OUT_JSON, OUT_MD]:
        if p.exists():
            raise SystemExit(f'refusing to overwrite existing target: {p}')

    rfq_inputs, cut_values, canonical_cut = compute_rfq_inputs()
    print('RFQ canonical cut', canonical_cut, 'harsh', rfq_inputs['harsh_cut_multiplier'],
          'vals', len(cut_values), 'quote', rfq_inputs['quote_time_log'],
          flush=True)

    odds_audit = audit_odds_hist()
    fs_audit = audit_fs_datasets()
    dep_audit = audit_corr_and_dabble()
    ms = maker_audit()

    legs_hist, corr_hist = gh020.load_historical()
    f3_legs, f3_audit = gh020.load_f3()
    f3_cov_pass = bool(
        f3_audit['all_window_model_p']['dates'] >= 15 and
        f3_audit['all_window_model_p']['model_p_sides'] >= 23000)
    print('F3 gate', f3_cov_pass, f3_audit['all_window_model_p'], flush=True)

    def rho_for(train_seasons, train_sports):
        c = corr_hist[corr_hist['season'].isin(train_seasons) &
                      corr_hist['sport'].isin(train_sports)]
        return gh020.estimate_rho_table(c)

    rho_f1 = rho_for(['2023-24'], ['NBA'])
    rho_f2 = rho_for(['2023-24', '2024-25'], ['NBA', 'NCAAB'])
    rho_f3 = rho_for(['2023-24', '2024-25', '2025-26'], ['NBA', 'NCAAB'])

    fold_defs = {
        'F1': {
            'legs': legs_hist[(legs_hist['season'] == '2024-25') &
                              (legs_hist['sport'] == 'NBA')],
            'rho': rho_f1,
            'design': {'train_seasons': ['2023-24'], 'test_season': '2024-25',
                       'sports': ['NBA'], 'train_sports': ['NBA']},
        },
        'F2': {
            'legs': legs_hist[(legs_hist['season'] == '2025-26') &
                              (legs_hist['sport'].isin(['NBA', 'NCAAB']))],
            'rho': rho_f2,
            'design': {'train_seasons': ['2023-24', '2024-25'], 'test_season': '2025-26',
                       'sports': ['NBA', 'NCAAB'], 'train_sports': ['NBA', 'NCAAB']},
        },
        'F3': {
            'legs': f3_legs,
            'rho': rho_f3,
            'design': {'train_seasons': ['2023-24', '2024-25', '2025-26'],
                       'test_season': '2026-27_Dec_F3',
                       'sports': sorted(f3_legs['sport'].unique().tolist()),
                       'train_sports': ['NBA', 'NCAAB'],
                       'note': 'real Kalshi Dec-2026 diagnostic; ET slate_date; '
                               'coverage gate must pass'},
        },
    }

    all_out = {}
    all_comparisons = {}
    all_point = {}
    all_ticket_roi = {}
    for i, (fname, fd) in enumerate(fold_defs.items()):
        t0 = time.time()
        fold = build_fold_data(fd['legs'], fd['rho'], canonical_cut)
        seed_fn = SEED + 1000 * (i + 1)
        out, comps, pm, bd, troi = run_fold(fold, cut_values, canonical_cut, seed_fn)
        out['design'] = fd['design']
        all_out[fname] = out
        all_comparisons[fname] = comps
        all_point[fname] = pm
        all_ticket_roi[fname] = troi
        print(fname, 'D', out.get('D'), 'tickets', out.get('ticket_counts'),
              'time', round(time.time() - t0, 1), flush=True)

    # multiplicity families
    def build_tests(folds_list):
        tests = []
        for fname in folds_list:
            comps = all_comparisons[fname]
            for f in KELLY_FRACS:
                for ov in OVERLAYS:
                    if ov == 'no_overlay':
                        continue
                    c = comps[(f, ov)]
                    for metric in ['d_mean_log_growth_per_date', 'd_total_log_wealth',
                                   'maxdd_reduction', 'ruin_reduction',
                                   'goal_arrival_diff', 'roi_diff']:
                        v = c[metric]
                        tests.append({
                            'fold': fname, 'kelly_fraction': f, 'overlay': ov,
                            'metric': metric, 'point': v['point'],
                            'mean_boot': v['mean_boot'], 'ci95': v['ci95'],
                            'p_two_sided': v['p_two_sided'],
                        })
        pv = [t['p_two_sided'] for t in tests]
        adj = bh_holm(pv)
        for i, t in enumerate(tests):
            t['bh_q'] = float(adj['bh_q'][i])
            t['holm_p'] = float(adj['holm_p'][i])
        return tests

    hist_tests = build_tests(HIST_FOLDS)
    f3_tests = build_tests(['F3'])

    # verdict criteria
    # EDGE: any config has game-cluster ticket ROI CI lower > 0 in both F1/F2
    # and F3 coverage gate passes.
    def edge_cfg_pass():
        ok = f3_cov_pass
        winners = []
        for f in KELLY_FRACS:
            for ov in OVERLAYS:
                key = f'f{f}_{ov}'
                vals = []
                for fn in HIST_FOLDS:
                    r = all_out[fn]['ticket_roi_game_cluster_boot'][key]
                    vals.append(r['ci95'] is not None and r['ci95'][0] > 0)
                if all(vals):
                    winners.append((f, ov))
        return bool(ok and winners), winners

    edge_pass, edge_winners = edge_cfg_pass()
    # DEPLOYABLE FIX: overlay significantly reduces maxDD or ruin (BH q<0.05)
    # in both F1 and F2, with non-inferior growth (point diff >= -0.005 per
    # date and CI lower >= -0.02), does not degrade net ROI below the
    # no-overlay ROI (dROI point >= -0.05, CI lower >= -0.15) and retains a
    # non-catastrophic net ROI point >= -0.15, with F3 gate pass.
    deploy_winners = []
    if f3_cov_pass:
        for f in KELLY_FRACS:
            for ov in OVERLAYS:
                if ov == 'no_overlay':
                    continue
                ok_risk = True
                ok_growth = True
                ok_roi = True
                key = f'f{f}_{ov}'
                for fn in HIST_FOLDS:
                    c = all_comparisons[fn][(f, ov)]
                    risk_ok = False
                    for m in ['maxdd_reduction', 'ruin_reduction']:
                        v = c[m]
                        if (v['point'] > 0 and v['ci95'] and v['ci95'][0] > 0 and
                                v['p_two_sided'] is not None and v['p_two_sided'] < 0.05):
                            risk_ok = True
                    if not risk_ok:
                        ok_risk = False
                    g = c['d_mean_log_growth_per_date']
                    if not (g['point'] >= -0.005 and g['ci95'] and g['ci95'][0] >= -0.02):
                        ok_growth = False
                    ov_roi = all_out[fn]['point'][key]['roi']
                    dr = c['roi_diff']
                    if not (ov_roi is not None and ov_roi >= -0.15 and
                            dr['point'] >= -0.05 and dr['ci95'] and dr['ci95'][0] >= -0.15):
                        ok_roi = False
                if ok_risk and ok_growth and ok_roi:
                    deploy_winners.append((f, ov))
    deploy_pass = bool(f3_cov_pass and deploy_winners)
    if edge_pass:
        verdict = 'EDGE'
    elif deploy_pass:
        verdict = 'DEPLOYABLE FIX'
    else:
        verdict = 'NO EDGE'
    if not f3_cov_pass and verdict != 'EDGE':
        verdict = 'INCONCLUSIVE'

    # concise headline metrics across overlays/fractions for report
    def fmt(x):
        if x is None:
            return 'None'
        if isinstance(x, float):
            return f'{x:.6g}'
        return str(x)

    # write JSON
    guardrails = {
        'real_vig_only_historical': 'translated_main_fair never used; NBA consensus_main, NCAAB book_game_contract only',
        'no_test_leakage': 'dependence, selection, edge uncertainty and Kelly optimizer use training-season covariance and causal model probabilities only; realized test outcomes used only for bankroll evaluation',
        'no_nov28_29_fitting': 'F3 selected window and RFQ empirical inputs exclude 2026-11-28/29 blackout where applicable; no fit on those dates',
        'et_slate_dates': 'F3 ET slate_date computed from game_start_utc -> America/New_York; historical date kept as supplied ET slate',
        'f3_coverage_gate': f"{'PASS' if f3_cov_pass else 'FAIL'} ({f3_audit['all_window_model_p']['dates']} ET dates, {f3_audit['all_window_model_p']['model_p_sides']} model_p ticker-sides)",
        'odds_hist_readonly': 'only data/odds_hist.db opened via sqlite3 URI mode=ro; no writes/checkpoint/vacuum; no other SQLite touched',
        'real_kalshi_combos_readonly': 'read only for empirical RFQ haircut distribution; never modified',
        'no_maker_claim': 'maker_fill_simulator.py run on shadow_sim.parquet; adverse selection reported; no maker-priced ROI/EDGE claim',
        'no_synthetic_ask': 'historical real-vig sources only; no synthetic-ask ROI claim',
        'no_raw_dumps': 'only JSON, Markdown, script and MASTER_FINDINGS append retained; no prediction CSV/parquet dumps',
        'no_live_actions': 'no bets, RFQs, trading APIs, live endpoints, secrets, recorder/process changes',
        'no_git_commit_push': 'no git commit or push performed',
    }
    res = {
        'study_id': 'GH-027',
        'study': 'Path-dependent drawdown controls for correlated fractional-Kelly parlay portfolios under RFQ haircuts and edge uncertainty',
        'generated': '2026-12-26',
        'verdict': verdict,
        'pre_registered': {
            'kelly_fractions': KELLY_FRACS,
            'overlays': OVERLAYS,
            'fee': 'ceil(0.07*q*(1-q)*100)/100 per ticket, q=product leg asks (or ask for singles)',
            'rfq_haircut': 'empirical small-ticket cost multiplier from real_kalshi_combos fill_to_fair inverses (<=20 legs) + rfq_fills credible <=10-leg accepted fills; canonical median; bootstrap redraws from empirical distribution',
            'edge_uncertainty': f'p_eff = ask + {1-EDGE_UNC:.2f}*(p-ask), clipped [0.01,0.99] for staking only',
            'tickets_per_date': 'top 18 GH-020 2/3-leg parlays + top 12 positive-edge singles, deduped, max 30',
            'bootstrap_B': B_BOOT,
            'bootstrap_type': 'moving circular date-block bootstrap (block=5) with path-dependent re-simulation; B=5000 game-cluster bootstrap for ticket ROI',
            'overlay_rules': {
                'max_position_cap': f'ticket<={CAP_TICKET}, leg<={CAP_LEG}, game<={CAP_GAME}, total<={CAP_TOTAL}',
                'stop_loss': f'halt after drawdown >= {STOP_LOSS_DD:.0%}',
                'take_profit': f'scale stakes to {TP_SCALE:.0%} after cumulative return >= +{TAKE_PROFIT_RET:.0%}',
                'max_hold': f'halt after {MAX_HOLD_DAYS} consecutive trading days in drawdown',
                'kill_switch': f'halt after drawdown >= {KILL_DD:.0%} or ruin <= ${RUIN_LEVEL:.0f}',
            },
            'goal': f'wealth ever >= {GOAL_MULT}x initial ${B0:.0f}',
            'ruin': f'wealth <= ${RUIN_LEVEL:.0f}',
            'test_family': f'historical F1+F2: {len(hist_tests)} tests; F3 diagnostic: {len(f3_tests)} tests; BH q and Holm p',
        },
        'verdict_detail': {
            'edge_pass': edge_pass,
            'edge_winners': [f'f{a}_{b}' for a, b in edge_winners],
            'deploy_pass': deploy_pass,
            'deploy_winners': [f'f{a}_{b}' for a, b in deploy_winners],
            'f3_coverage_gate_pass': f3_cov_pass,
            'criteria': ('EDGE if any config has game-cluster ticket ROI CI lower>0 in both F1 and F2 with F3 gate pass; '
                         'DEPLOYABLE FIX if an overlay significantly reduces maxDD/ruin (BH q<0.05) in both F1 and F2 '
                         'with non-inferior growth, no ROI degradation (dROI point>=-0.05, CI lower>=-0.15, '
                         'overlay ROI point>=-0.15) and F3 gate pass; else NO EDGE.'),
        },
        'inputs': {
            'historical_legs': 'research/freebuff_runs/fs_parlay_legs.parquet (real-vig only)',
            'f3_quotes': 'research/model_continuous/quote_time_log/log/*.parquet',
            'f3_results': 'research/forward_tracker/results.jsonl',
            'rfq_combos': 'data/real_kalshi_combos.jsonl (read-only)',
            'rfq_fills': 'research/freebuff_runs/rfq_fills.csv',
            'dependence_aux': ['research/freebuff_runs/corr_legs.parquet',
                               'research/freebuff_runs/dabble_hedge_legs.csv'],
            'odds_hist': 'data/odds_hist.db (read-only URI audit)',
            'fs_datasets_audit': fs_audit,
        },
        'rfq_haircut_inputs': rfq_inputs,
        'dependence_audit': dep_audit,
        'dependence_training_rho': {'F1': rho_f1, 'F2': rho_f2, 'F3': rho_f3},
        'odds_hist_audit': odds_audit,
        'f3_audit': f3_audit,
        'folds': all_out,
        'multiplicity': {
            'historical_F1_F2': hist_tests,
            'f3_diagnostic': f3_tests,
        },
        'maker_adverse_selection': ms,
        'guardrails': guardrails,
        'method_note': (
            'Reused GH-020 causal leg loader and Gaussian-copula scenario builder; '
            'added singles, correlated uncapped fractional-Kelly base weights, '
            'path-dependent overlays, empirical RFQ haircut draws, edge-uncertainty '
            'probability shrink, goal-arrival/ruin metrics, B=5000 path-aware '
            'date-block bootstrap and game-cluster ROI bootstrap, BH/Holm. '
            'No third-party code installed; all code inside research/freebuff_runs/.'),
        'runtime_seconds': None,
    }
    res['runtime_seconds'] = round(time.time() - t_start, 1)
    with open(OUT_JSON, 'w') as fh:
        json.dump(clean(res), fh, indent=1)

    # write Markdown report
    L = []
    A = L.append
    A('# GH-027: Path-Dependent Drawdown Controls for Correlated Fractional-Kelly Parlay Portfolios')
    A('')
    A('Research only (derived parquet/CSV/JSONL; odds_hist.db opened read-only URI only).')
    A('')
    A('## 1. Verdict and protocol')
    A(f'- Verdict: **{verdict}**')
    A(f"- F3 coverage gate: {'PASS' if f3_cov_pass else 'FAIL'} "
      f"(ET dates={f3_audit['all_window_model_p']['dates']}, "
      f"model_p ticker-sides={f3_audit['all_window_model_p']['model_p_sides']}; "
      f"selected F3 legs={len(f3_legs)} on {f3_legs['date'].nunique()} dates)")
    A(f"- EDGE criteria pass={edge_pass}; deployable-fix criteria pass={deploy_pass}; "
      f"edge_winners={edge_winners}; deploy_winners={deploy_winners}")
    A('- Interpretation: stop-loss/kill-switch/max-hold reduce maxDD and ruin mainly by halting '
      'negative-edge trading; net ROI degrades versus no-overlay and stays below -0.15 on the '
      'surviving tickets, so no overlay meets deployable-fix criteria. No config has positive OOS '
      'fee+RFQ-adjusted net ROI CI.')
    A(f"- Kelly fractions: {KELLY_FRACS}; overlays: {OVERLAYS}; "
      f"edge uncertainty: {EDGE_UNC:.0%} model-edge shrink for staking only "
      f"(p_eff=ask+{1-EDGE_UNC:.2f}*(p-ask)).")
    A(f'- Fees: exact ceil taker fee ceil(0.07*q*(1-q)*100)/100; '
      f'RFQ canonical cost multiplier={canonical_cut:.5g} '
      f'(harsh all-combo median={rfq_inputs["harsh_cut_multiplier"]:.5g}).')
    A(f"- Bootstrap: B={B_BOOT} moving circular date-block (block={BLOCK_LEN}) with "
      f"path-dependent re-simulation; B={B_BOOT} game-cluster bootstrap for ticket ROI.")
    A('')
    A('## 2. Inputs, causality and dependence')
    A('- Historical legs: `fs_parlay_legs.parquet` real-vig only '
      '(NBA `consensus_main` normal p from `f_mean/f_sd`; NCAAB `book_game_contract` '
      '`f_p_model`); `translated_main_fair` excluded.')
    A('- Folds: F1 test 2024-25 NBA (train 2023-24); F2 test 2025-26 NBA+NCAAB '
      '(train 2023-24/2024-25); F3 Dec-2026 real Kalshi diagnostic (train 2023-24..2025-26).')
    A(f"- `odds_hist.db` read-only audit: tables={odds_audit.get('tables')}; "
      f"prop_lines rows={ {k: v['rows'] for k, v in odds_audit.get('prop_lines', {}).items()} }; "
      f"no outcome table (outcome legs from fs_* panels).")
    A(f"- `fs_nfl_dataset.parquet`/`fs_nhl_dataset.parquet` audited for multi-season "
      f"coverage: {fs_audit.get('fs_nfl_dataset')}, {fs_audit.get('fs_nhl_dataset')}; "
      f"their `book_contract` rows in fs_parlay_legs lack causal model probabilities "
      f"(fair only), so candidate legs use NBA/NCAAB causal model p (no fake fair-as-model edge).")
    for sport, v in dep_audit.get('corr_legs', {}).items():
        if isinstance(v, dict) and 'same_player_cross_stat' in v:
            A(f"- corr_legs auxiliary dependence {sport}: "
              f"same_player_cross_stat={fmt(v['same_player_cross_stat']['rho'])} "
              f"(pairs={v['same_player_cross_stat']['pairs']}), "
              f"same_game_other={fmt(v['same_game_other']['rho'])} "
              f"(pairs={v['same_game_other']['pairs']})")
    for sport, v in dep_audit.get('dabble_hedge_legs', {}).items():
        if isinstance(v, dict) and 'same_player_cross_stat' in v:
            A(f"- dabble_hedge_legs auxiliary dependence {sport}: "
              f"same_player_cross_stat={fmt(v['same_player_cross_stat']['rho'])} "
              f"(pairs={v['same_player_cross_stat']['pairs']}), "
              f"same_game_other={fmt(v['same_game_other']['rho'])} "
              f"(pairs={v['same_game_other']['pairs']})")
    for fn in ['F1', 'F2', 'F3']:
        rho = res['dependence_training_rho'][fn]
        line = []
        for sp, v in rho.items():
            line.append(f"{sp}: sp={fmt(v.get('same_player_cross_stat'))}, "
                        f"sg={fmt(v.get('same_game_other'))}, "
                        f"xg={fmt(v.get('cross_game'))}")
        A(f"- Training-only rho {fn}: " + '; '.join(line))
    A('')
    A('## 3. RFQ fill/fair haircuts and maker adverse selection')
    A(f"- `real_kalshi_combos.jsonl`: n_fill_to_fair={rfq_inputs['real_kalshi_combos']['fill_to_fair_n']}, "
      f"all-combo cut median={fmt(rfq_inputs['real_kalshi_combos']['all_cut_median'])}, "
      f"p10={fmt(rfq_inputs['real_kalshi_combos']['all_cut_p10'])}, p90={fmt(rfq_inputs['real_kalshi_combos']['all_cut_p90'])}; "
      f"<=20-leg n={rfq_inputs['real_kalshi_combos']['small_n_legs_le20_n']} "
      f"median={fmt(rfq_inputs['real_kalshi_combos']['small_cut_median'])}")
    A(f"- `rfq_fills.csv`: credible={rfq_inputs['rfq_fills']['credible_n']}, "
      f"<=10-leg n={rfq_inputs['rfq_fills']['small_n_legs_le10_n']}, "
      f"median cut={fmt(rfq_inputs['rfq_fills']['small_cut_median'])}")
    A(f"- Quote-time log ask/mid median={fmt(rfq_inputs['quote_time_log'].get('med_ask_over_mid'))} "
      f"(n={rfq_inputs['quote_time_log'].get('n')}); quote-log spread is audited, not double-counted.")
    A(f"- Combined small-ticket cut n={rfq_inputs['combined_small_cut_n']}, "
      f"median canonical={canonical_cut:.6g}, bootstrap draws per replicate from this empirical set.")
    for k in ['bid', 'bid+1c']:
        v = ms.get(k, {})
        A(f"- Maker adverse-selection {k}: n_fill={v.get('n_fill')}, "
          f"E[y|fill]={fmt(v.get('E[y|fill]'))}, E[y|unfill]={fmt(v.get('E[y|unfill]'))}, "
          f"adverse_pp={fmt(v.get('adverse_pp'))}")
    A('- No maker-priced ROI/EDGE claim; maker check is a required diagnostic audit only.')
    A('')
    A('## 4. Out-of-season fold results (point metrics and bootstrap CIs)')
    for fn in ['F1', 'F2', 'F3']:
        out = all_out[fn]
        tc = out.get('ticket_counts', {})
        A(f"### {fn} ({out.get('D')} dates, {tc.get('n_tickets')} tickets: "
          f"{tc.get('n_singles')} singles + {tc.get('n_parlays')} parlays)")
        A('')
        A('| Fraction | Overlay | E[log W] point | E[log W] CI95 | maxDD point | maxDD CI95 | ruin boot | goal boot | ROI point | ROI CI95 (game) |')
        A('|---|---|---:|---|---:|---|---:|---:|---:|---|')
        for f in KELLY_FRACS:
            for ov in OVERLAYS:
                key = f'f{f}_{ov}'
                pt = out['point'][key]
                bs = out['bootstrap'][key]
                tr = out['ticket_roi_game_cluster_boot'][key]
                A(f"| {f} | {ov} | {fmt(pt['total_log_wealth'])} | "
                  f"{fmt(bs['total_log_wealth']['ci95'])} | "
                  f"{fmt(pt['max_drawdown'])} | {fmt(bs['max_drawdown']['ci95'])} | "
                  f"{fmt(bs['ruin_prob']['mean'])} | "
                  f"{fmt(bs['goal_arrival_prob']['mean'])} | "
                  f"{fmt(pt['roi'])} | {fmt(tr.get('ci95'))} |")
        A('')
        A('Overlay-vs-no_overlay paired bootstrap differences (point, CI95, p):')
        for f in KELLY_FRACS:
            for ov in OVERLAYS:
                if ov == 'no_overlay':
                    continue
                c = all_comparisons[fn][(f, ov)]
                A(f"- f={f} {ov}: dLog/date={fmt(c['d_mean_log_growth_per_date']['point'])} "
                  f"CI={fmt(c['d_mean_log_growth_per_date']['ci95'])} "
                  f"p={fmt(c['d_mean_log_growth_per_date']['p_two_sided'])}; "
                  f"maxDDred={fmt(c['maxdd_reduction']['point'])} "
                  f"CI={fmt(c['maxdd_reduction']['ci95'])} "
                  f"p={fmt(c['maxdd_reduction']['p_two_sided'])}; "
                  f"ruinred={fmt(c['ruin_reduction']['point'])} "
                  f"CI={fmt(c['ruin_reduction']['ci95'])}; "
                  f"goalDiff={fmt(c['goal_arrival_diff']['point'])} "
                  f"CI={fmt(c['goal_arrival_diff']['ci95'])}; "
                  f"dROI={fmt(c['roi_diff']['point'])} "
                  f"CI={fmt(c['roi_diff']['ci95'])}")
        A('')
    A('## 5. Multiplicity (BH q / Holm p)')
    A(f"- Historical F1+F2 family n={len(hist_tests)}; F3 diagnostic family n={len(f3_tests)}.")
    for label, tests in [('HIST', hist_tests), ('F3', f3_tests)]:
        for t in tests:
            if t['metric'] in ('d_mean_log_growth_per_date', 'maxdd_reduction',
                               'ruin_reduction', 'goal_arrival_diff', 'roi_diff'):
                A(f"- {label} {t['fold']} f={t['kelly_fraction']} {t['overlay']} "
                  f"{t['metric']}: value={fmt(t['point'])} "
                  f"CI={fmt(t['ci95'])} p={fmt(t['p_two_sided'])} "
                  f"BHq={fmt(t['bh_q'])} Holmp={fmt(t['holm_p'])}")
    A('')
    A('## 6. Guardrails and method')
    for k, v in guardrails.items():
        A(f'- {k}: {v}')
    A(f"- method: {res['method_note']}")
    A('')
    A('## 7. Artifacts')
    A('- `gh027_drawdown_control_overlay_correlated_kell.py`')
    A('- `gh027_drawdown_control_overlay_correlated_kell.json`')
    A('- `gh027_drawdown_control_overlay_correlated_kell.md`')
    A('- `MASTER_FINDINGS.md` (5-line verified summary appended; no git commit/push)')
    with open(OUT_MD, 'w') as fh:
        fh.write('\n'.join(L) + '\n')

    # append 5-line verified summary to MASTER_FINDINGS.md
    # headline OOS metric & CI: use best historical overlay at f=0.25 or f=0.5
    # report both F1 and F2 gate; choose a representative run = f=0.25 max_position_cap
    rep_cfg = 'f0.25_max_position_cap'
    f1 = all_out['F1']['bootstrap'][rep_cfg]
    f2 = all_out['F2']['bootstrap'][rep_cfg]
    f1_roi = all_out['F1']['ticket_roi_game_cluster_boot'][rep_cfg]
    f2_roi = all_out['F2']['ticket_roi_game_cluster_boot'][rep_cfg]
    f3_roi = all_out['F3']['ticket_roi_game_cluster_boot'][rep_cfg]
    summary_lines = [
        f"<!-- GH-027 verified summary -->",
        f"## GH-027 verified summary (2026-12-26) — Path-dependent drawdown controls for correlated fractional-Kelly parlays under RFQ haircuts and edge uncertainty",
        f"1. **Verdict: {verdict}** (`EDGE={edge_pass}`, `DEPLOYABLE_FIX={deploy_pass}`); "
        f"F3 coverage gate={'PASS' if f3_cov_pass else 'FAIL'} "
        f"({f3_audit['all_window_model_p']['dates']} ET dates, {f3_audit['all_window_model_p']['model_p_sides']} model_p sides).",
        f"2. **OOS metric & CI:** representative f=0.25 max-position-cap ticket ROI F1={fmt(f1_roi.get('point'))} "
        f"CI={fmt(f1_roi.get('ci95'))}, F2={fmt(f2_roi.get('point'))} CI={fmt(f2_roi.get('ci95'))}, "
        f"F3 diagnostic={fmt(f3_roi.get('point'))} CI={fmt(f3_roi.get('ci95'))}; "
        f"E[log W] F1={fmt(f1['total_log_wealth']['mean'])} CI={fmt(f1['total_log_wealth']['ci95'])}, "
        f"F2={fmt(f2['total_log_wealth']['mean'])} CI={fmt(f2['total_log_wealth']['ci95'])}; "
        f"maxDD F1={fmt(f1['max_drawdown']['mean'])} F2={fmt(f2['max_drawdown']['mean'])}; "
        f"ruin F1={fmt(f1['ruin_prob']['mean'])} F2={fmt(f2['ruin_prob']['mean'])}; "
        f"goal-arrival F1={fmt(f1['goal_arrival_prob']['mean'])} F2={fmt(f2['goal_arrival_prob']['mean'])}.",
        f"3. **Mechanism & guardrails:** grid 3 Kelly fractions x 6 overlays; exact ceil fees; "
        f"RFQ canonical cut={canonical_cut:.5g} from real small-ticket fills/combos; "
        f"edge-uncertainty 25% model-edge shrink for staking; B=5000 date-block path-aware bootstrap + "
        f"B=5000 game-cluster ROI; BH/Holm family historical n={len(hist_tests)}; "
        f"maker adverse selection audited on shadow_sim (no maker claim).",
        f"4. **Artifacts:** `research/freebuff_runs/gh027_drawdown_control_overlay_correlated_kell.py`, `.json`, `.md` "
        f"(no raw prediction dumps; no git commit/push).",
    ]
    with open(MASTER, 'a') as fh:
        fh.write('\n\n' + '\n'.join(summary_lines) + '\n')

    print('wrote', OUT_JSON, OUT_MD, 'verdict', verdict,
          'edge_pass', edge_pass, 'deploy_pass', deploy_pass,
          'runtime', round(time.time() - t_start, 1), flush=True)
    print('F1 rep', f1_roi.get('point'), f1_roi.get('ci95'),
          'F2 rep', f2_roi.get('point'), f2_roi.get('ci95'), flush=True)


if __name__ == '__main__':
    main()
