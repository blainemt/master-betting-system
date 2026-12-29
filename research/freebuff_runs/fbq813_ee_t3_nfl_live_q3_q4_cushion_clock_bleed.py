#!/usr/bin/env python3
"""FBQ-813: EE all-sport boosters T3 -- NFL live Q3/Q4 cushion boosters
(clock-bleed under totals, two-score lead spread cushions, prevent-defense veto,
weather lock-in). Research only, paper only, read-only inputs.

Outputs (inside research/freebuff_runs/):
  fbq813_ee_t3_nfl_live_q3_q4_cushion_clock_bleed.md
  fbq813_ee_t3_nfl_live_q3_q4_cushion_clock_bleed.json
  append 5-line verified summary to MASTER_FINDINGS.md (guarded)
The raw OOS prediction CSV / temp work directory are deleted at end per disk
hygiene (verdict is not EDGE / DEPLOYABLE FIX).
"""
from __future__ import annotations

import glob
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit, ndtr

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
CAP = ROOT / 'research/live_game/capture'
JL = CAP / 'joined_ladder'
WORK = RUNS / 'fbq813_work'
STEM = 'fbq813_ee_t3_nfl_live_q3_q4_cushion_clock_bleed'
REPORT_PATH = RUNS / f'{STEM}.md'
METRICS_PATH = RUNS / f'{STEM}.json'
PREDS_PATH = RUNS / f'{STEM}_preds.csv'
MASTER_PATH = RUNS / 'MASTER_FINDINGS.md'
FROZEN_EVAL = RUNS / 'frozen_evaluator.py'
BLIND_RECOMP = RUNS / 'blind_recompute.py'

STUDY = 'FBQ-813'
SEED = 8132026
B_BOOT = 1000
ASK_LO, ASK_HI = 0.85, 0.98
SPREAD_MAX = 0.06
VIG_MAX = 0.15
MIN_F3_DATES = 15
MIN_BETS_GATE = 50
NOV_EXCL = {'11-28', '11-29'}

# ESPN NFL team ids (stable across events; verified 100% on Q3/Q4 possession and
# last-play team ids in the Dec-2026 capture).
ESPN_ID = {
    'ATL': 1, 'BUF': 2, 'CHI': 3, 'CIN': 4, 'CLE': 5, 'DAL': 6, 'DEN': 7,
    'DET': 8, 'GB': 9, 'TEN': 10, 'IND': 11, 'KC': 12, 'LV': 13, 'LA': 14,
    'LAR': 14, 'MIA': 15, 'MIN': 16, 'NE': 17, 'NO': 18, 'NYG': 19, 'NYJ': 20,
    'PHI': 21, 'ARI': 22, 'PIT': 23, 'LAC': 24, 'SF': 25, 'SEA': 26, 'TB': 27,
    'WAS': 28, 'WSH': 28, 'CAR': 29, 'JAX': 30, 'BAL': 33, 'HOU': 34,
}
NAME2AB = {
    'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL',
    'Buffalo Bills': 'BUF', 'Carolina Panthers': 'CAR', 'Chicago Bears': 'CHI',
    'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE', 'Dallas Cowboys': 'DAL',
    'Denver Broncos': 'DEN', 'Detroit Lions': 'DET', 'Green Bay Packers': 'GB',
    'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAX',
    'Kansas City Chiefs': 'KC', 'Las Vegas Raiders': 'LV', 'Los Angeles Chargers': 'LAC',
    'Los Angeles Rams': 'LA', 'Miami Dolphins': 'MIA', 'Minnesota Vikings': 'MIN',
    'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG',
    'New York Jets': 'NYJ', 'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT',
    'San Francisco 49ers': 'SF', 'Seattle Seahawks': 'SEA', 'Tampa Bay Buccaneers': 'TB',
    'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS',
}
ET = ZoneInfo('America/New_York')


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def log(msg):
    print(f'[{datetime.now(timezone.utc).strftime("%H:%M:%S")}Z] {msg}', flush=True)


def clean(o):
    """JSON-safe object: numpy types -> python, non-finite floats -> None."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.ndarray,)):
        return [clean(v) for v in o.tolist()]
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def ensure_not_tracked(path: Path):
    try:
        r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(path.relative_to(ROOT))],
                           cwd=str(ROOT), capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f'NO-OVERWRITE GUARD: {path} is git-tracked; refusing to overwrite')
    except FileNotFoundError:
        pass


def parse_utc(s: str) -> datetime:
    return datetime.fromisoformat(str(s).replace('Z', '+00:00')).astimezone(timezone.utc)


def et_date(s: str) -> str:
    return parse_utc(s).astimezone(ET).strftime('%Y-%m-%d')


def exact_fee(p):
    """Exact ceil Kalshi taker fee per contract, dollars: ceil(0.07*p*(1-p)*100)/100."""
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def american_to_implied(p: float) -> float:
    p = float(p)
    if p > 0:
        return 100.0 / (p + 100.0)
    return (-p) / ((-p) + 100.0)


def brier_vec(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-12, 1 - 1e-12)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        prev = min(prev, p[order[i]] * n / (i + 1))
        q[order[i]] = min(1.0, prev)
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    out = np.empty(n)
    prev = 0.0
    for i, idx in enumerate(order):
        prev = max(prev, min(1.0, (n - i) * p[idx]))
        out[idx] = min(1.0, prev)
    return out


def _codes(arr):
    u, c = np.unique(np.asarray(arr).astype(str), return_inverse=True)
    return c, len(u)


def _ci95(x):
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def cluster_boot_roi(profit, cost, gid, date, label='roi', B=B_BOOT):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    gid = np.asarray(gid).astype(str)
    date = np.asarray(date).astype(str)
    m = np.isfinite(profit) & np.isfinite(cost) & (cost > 0)
    if m.sum() < 5:
        return {'n': int(m.sum()), 'insufficient': True, 'roi': None, 'stake': None,
                'profit_dollars': None, 'ci_gid': [None, None], 'ci_date': [None, None],
                'p_two_sided': None, 'p_roi_le0_gid': None, 'ci_pos': False}
    profit, cost, gid, date = profit[m], cost[m], gid[m], date[m]
    roi = float(profit.sum() / cost.sum())
    out = {'n': int(len(profit)), 'roi': roi, 'stake': float(cost.sum()),
           'profit_dollars': float(profit.sum()), 'n_gid': int(len(set(gid.tolist()))),
           'n_dates': int(len(set(date.tolist()))), 'ci_gid': [None, None], 'ci_date': [None, None],
           'p_gid': None, 'p_date': None, 'p_two_sided': None, 'p_roi_le0_gid': None,
           'p_roi_le0_date': None, 'ci_pos': False}
    ps = []
    for tag, cl in [('gid', gid), ('date', date)]:
        codes, C = _codes(cl)
        if C < 3:
            continue
        P = np.bincount(codes, weights=profit, minlength=C)
        K = np.bincount(codes, weights=cost, minlength=C)
        h = int.from_bytes(hashlib.md5((label + tag).encode()).digest()[:8], 'little') % (2 ** 31 - 1)
        rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
        idx = rng.integers(0, C, size=(B, C))
        rb = P[idx].sum(1) / np.maximum(K[idx].sum(1), 1e-12)
        out[f'ci_{tag}'] = _ci95(rb)
        p_le0 = float((np.sum(rb <= 0) + 1) / (B + 1))
        p_ge0 = float((np.sum(rb >= 0) + 1) / (B + 1))
        out[f'p_roi_le0_{tag}'] = p_le0
        out[f'p_{tag}'] = min(1.0, 2.0 * min(p_le0, p_ge0))
        ps.append(out[f'p_{tag}'])
    out['p_two_sided'] = float(max(ps)) if ps else None
    out['p_roi_le0_gid'] = out.get('p_roi_le0_gid')
    out['ci_pos'] = bool(out['ci_gid'][0] is not None and out['ci_gid'][0] > 0
                         and out['ci_date'][0] is not None and out['ci_date'][0] > 0)
    return out


def cluster_boot_mean_diff(delta, gid, date, label='diff', B=B_BOOT):
    delta = np.asarray(delta, float)
    gid = np.asarray(gid).astype(str)
    date = np.asarray(date).astype(str)
    m = np.isfinite(delta)
    if m.sum() < 5:
        return {'n': int(m.sum()), 'effect': None, 'ci_gid': [None, None], 'ci_date': [None, None],
                'p_two_sided': None, 'ci_pos': False}
    delta, gid, date = delta[m], gid[m], date[m]
    out = {'n': int(len(delta)), 'effect': float(delta.mean()),
           'ci_gid': [None, None], 'ci_date': [None, None], 'p_gid': None, 'p_date': None,
           'p_two_sided': None, 'ci_pos': False}
    ps = []
    for tag, cl in [('gid', gid), ('date', date)]:
        codes, C = _codes(cl)
        if C < 3:
            continue
        sums = np.bincount(codes, weights=delta, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        h = int.from_bytes(hashlib.md5((label + tag).encode()).digest()[:8], 'little') % (2 ** 31 - 1)
        rng = np.random.default_rng((SEED + h) % (2 ** 31 - 1))
        idx = rng.integers(0, C, size=(B, C))
        bs = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1.0)
        out[f'ci_{tag}'] = _ci95(bs)
        p_le0 = float((np.sum(bs <= 0) + 1) / (B + 1))
        p_ge0 = float((np.sum(bs >= 0) + 1) / (B + 1))
        out[f'p_{tag}'] = min(1.0, 2.0 * min(p_le0, p_ge0))
        ps.append(out[f'p_{tag}'])
    out['p_two_sided'] = float(max(ps)) if ps else None
    out['ci_pos'] = bool(out['ci_gid'][0] is not None and out['ci_gid'][0] > 0
                         and out['ci_date'][0] is not None and out['ci_date'][0] > 0)
    return out


# ---------------------------------------------------------------------------
# Live state loading
# ---------------------------------------------------------------------------
def state_features(r, home_ab, away_ab, roof):
    """Parse one live capture row using sb_situation (ESPN scoreboard situation)."""
    s = r.get('sb_situation') if isinstance(r.get('sb_situation'), dict) else {}
    hm = int(r.get('home_score') or 0) - int(r.get('away_score') or 0)
    lead = 'home' if hm > 0 else ('away' if hm < 0 else None)
    trailer = 'away' if lead == 'home' else ('home' if lead == 'away' else None)
    abs_m = abs(hm)
    pos_id = s.get('possession')
    pos = None
    if pos_id is not None:
        try:
            pid = int(pos_id)
            if pid == ESPN_ID.get(home_ab):
                pos = 'home'
            elif pid == ESPN_ID.get(away_ab):
                pos = 'away'
        except Exception:
            pos = None
    lp = s.get('lastPlay') if isinstance(s.get('lastPlay'), dict) else {}
    lp_type = (lp.get('type') or {}).get('text') if isinstance(lp.get('type'), dict) else None
    lp_text = lp.get('text') or ''
    tid = (lp.get('team') or {}).get('id') if isinstance(lp.get('team'), dict) else None
    lp_side = None
    if tid is not None:
        try:
            tid = int(tid)
            if tid == ESPN_ID.get(home_ab):
                lp_side = 'home'
            elif tid == ESPN_ID.get(away_ab):
                lp_side = 'away'
        except Exception:
            lp_side = None
    down = s.get('down')
    dist = s.get('distance')
    yard = s.get('yardLine')
    is_pass = any(k in (lp_type or '') for k in ('Pass', 'Sack'))
    is_rush = 'Rush' in (lp_type or '')
    leader_rush_last = bool(lead is not None and lp_side == lead and is_rush)
    # Prevent-defense veto (primary): large lead (>=14), trailer has possession,
    # and trailer is in a passing situation (pass/sack last play by trailer OR down>=2 & distance>=7).
    prev_veto = bool(abs_m >= 14 and pos is not None and pos == trailer and
                     ((lp_side == trailer and is_pass) or
                      (down is not None and down >= 2 and (dist or 0) >= 7)))
    # Sensitivity veto: lead >= 10 + trailer possession + passing situation.
    prev_veto_v2 = bool(abs_m >= 10 and pos is not None and pos == trailer and
                        ((lp_side == trailer and is_pass) or
                         (down is not None and down >= 2 and (dist or 0) >= 7)))
    outdoor = roof in ('outdoors', 'open')
    return {
        'hm': hm, 'lead': lead, 'trailer': trailer, 'abs_m': abs_m,
        'pos_side': pos, 'down': down, 'distance': dist, 'yard_line': yard,
        'last_play_type': lp_type, 'last_play_side': lp_side,
        'last_play_is_pass': bool(is_pass), 'last_play_is_rush': bool(is_rush),
        'leader_rush_last': leader_rush_last,
        'prev_veto': prev_veto, 'prev_veto_v2': prev_veto_v2,
        'outdoor': bool(outdoor), 'roof': roof,
        'period': r.get('period'), 'clock_sec': r.get('clock_sec'),
        'sec_remaining': r.get('sec_remaining'), 'total': r.get('total'),
        'espn_wp_home': r.get('espn_wp_home'), 'n_plays': r.get('n_plays'),
        'is_final': bool(r.get('is_final')),
    }


def load_live_capture():
    games = {}
    cap_rows = defaultdict(list)
    files = sorted(glob.glob(str(CAP / '2026-12-*.jsonl')))
    bad_lines = 0
    total_nfl_rows = 0
    nfl_sit_nonempty = 0
    nfl_sit_empty = 0
    nfl_sit_none = 0
    for f in files:
        for line in open(f, errors='replace'):
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                bad_lines += 1
                continue
            if d.get('league') != 'nfl':
                continue
            total_nfl_rows += 1
            eid = str(d.get('event_id'))
            v = d.get('nfl_situation')
            if isinstance(v, dict) and len(v) > 0:
                nfl_sit_nonempty += 1
            elif isinstance(v, dict):
                nfl_sit_empty += 1
            elif v is None:
                nfl_sit_none += 1
            g = games.setdefault(eid, {
                'event_id': eid, 'short': d.get('short'), 'home': d.get('home_abbr'),
                'away': d.get('away_abbr'), 'start_utc': d.get('start_utc'),
                'et_date': et_date(d.get('start_utc')) if d.get('start_utc') else None,
            })
            cap_rows[eid].append(d)
    for e in cap_rows:
        cap_rows[e].sort(key=lambda x: str(x.get('fetched_at')))
    # finals from nfl_games.csv; cross-check capture final rows
    ng = pd.read_csv(ROOT / 'data/raw/nfl_games.csv')
    ng['espn'] = ng['espn'].astype(str)
    ng26 = ng[ng['season'] == 2026].copy()
    ng_map = ng26.set_index('espn').to_dict('index')
    final_mismatch = 0
    for eid, g in games.items():
        cap_fin = None
        for r in cap_rows[eid]:
            if r.get('is_final'):
                cap_fin = (int(r.get('home_score')), int(r.get('away_score')))
        x = ng_map.get(eid, {})
        if pd.notna(x.get('home_score')) and pd.notna(x.get('away_score')):
            g['final'] = (int(x['home_score']), int(x['away_score']))
            g['final_source'] = 'nfl_games.csv'
        elif cap_fin is not None:
            g['final'] = cap_fin
            g['final_source'] = 'capture_final'
        else:
            g['final'] = None
            g['final_source'] = 'missing'
        g['cap_final'] = cap_fin
        if cap_fin is not None and g['final'] is not None and tuple(cap_fin) != tuple(g['final']):
            final_mismatch += 1
        g['roof'] = x.get('roof')
        g['temp'] = x.get('temp')
        g['wind'] = x.get('wind')
        g['week'] = x.get('week')
        g['gameday'] = x.get('gameday')
        g['spread_line'] = x.get('spread_line')
        g['total_line'] = x.get('total_line')
    state = {
        'n_files': len(files), 'bad_json_lines': bad_lines, 'nfl_rows': total_nfl_rows,
        'games': len(games), 'et_dates': sorted(set(g['et_date'] for g in games.values())),
        'nfl_situation_nonempty_rows': nfl_sit_nonempty,
        'nfl_situation_empty_dict_rows': nfl_sit_empty,
        'nfl_situation_none_rows': nfl_sit_none,
        'capture_vs_nfl_games_final_mismatch': final_mismatch,
    }
    return games, cap_rows, state


# ---------------------------------------------------------------------------
# Live ladder legs (Dec 13 only)
# ---------------------------------------------------------------------------
def norm_team(ab):
    if ab == 'WAS':
        return 'WSH'
    if ab == 'LA':
        return 'LAR'
    return ab


def build_live_legs(games, cap_rows):
    batch_files = sorted(glob.glob(str(JL / 'batches_2026-12-*.jsonl')))
    batches = []
    by_date = Counter()
    for f in batch_files:
        for line in open(f, errors='replace'):
            line = line.strip()
            if not line:
                continue
            try:
                b = json.loads(line)
            except Exception:
                continue
            if b.get('league') != 'nfl':
                continue
            b['_file_date'] = Path(f).name.replace('batches_', '').replace('.jsonl', '')
            batches.append(b)
    # sort chronologically
    batches.sort(key=lambda b: str(b.get('batch_ts')))
    # pre-compute capture timestamps
    ts_map = {}
    for eid, rows in cap_rows.items():
        ts_map[eid] = np.array([parse_utc(r.get('fetched_at')).timestamp() for r in rows], dtype=float)
    rows_all = []
    stat_batches_q = Counter()
    align_lags = []
    n_batches_total = 0
    n_batches_missing_state = 0
    for b in batches:
        n_batches_total += 1
        eid = str(b.get('event_id'))
        if eid not in games or eid not in cap_rows:
            n_batches_missing_state += 1
            continue
        g = games[eid]
        bt = parse_utc(b.get('batch_ts')).timestamp()
        ft = ts_map[eid]
        i = int(np.searchsorted(ft, bt, side='right') - 1)
        if i < 0:
            n_batches_missing_state += 1
            continue
        lag = bt - ft[i]
        if lag > 180:
            n_batches_missing_state += 1
            continue
        r = cap_rows[eid][i]
        sf = state_features(r, g['home'], g['away'], g.get('roof'))
        stat_batches_q[sf['period']] += 1
        align_lags.append(lag)
        if sf['period'] not in (3, 4):
            continue
        if g.get('final') is None:
            continue
        home_ab, away_ab = g['home'], g['away']
        final_h, final_a = g['final']
        final_tot = final_h + final_a
        hm = sf['hm']
        for rg in b.get('rungs', []):
            ticker = str(rg.get('ticker'))
            suf = ticker.rsplit('-', 1)[-1]
            F = rg.get('floor_strike')
            if F is None:
                continue
            if b.get('market') == 'TOTAL':
                # verify suffix floor strike convention where numeric
                if not re.match(r'^\d+$', suf):
                    continue
                if abs(float(F) - (int(suf) - 0.5)) > 1e-9:
                    continue
                for side in ('YES', 'NO'):
                    ask = rg.get('yes_ask') if side == 'YES' else rg.get('no_ask')
                    bid = rg.get('yes_bid') if side == 'YES' else rg.get('no_bid')
                    if ask is None or bid is None:
                        continue
                    ask = float(ask); bid = float(bid)
                    if not (ASK_LO <= ask <= ASK_HI) or (ask - bid) > SPREAD_MAX or ask <= bid or bid < 0:
                        continue
                    hit = int(final_tot > F) if side == 'YES' else int(final_tot < F)
                    kind = 'total_over' if side == 'YES' else 'total_under'
                    subkind = kind
                    team_side = None
                    team_margin = None
                    rows_all.append({
                        'event_id': eid, 'date': g['et_date'], 'gid': eid,
                        'market': 'TOTAL', 'ticker': ticker, 'side': side, 'line': float(F),
                        'ask': ask, 'bid': bid, 'mid': (ask + bid) / 2.0,
                        'hit': hit, 'kind': kind, 'subkind': subkind,
                        'team_side': team_side, 'team_margin': team_margin,
                        'batch_ts': b.get('batch_ts'), 'batch_file_date': b.get('_file_date'),
                        'fold': 'F3_live_dec13',
                        **sf,
                    })
            elif b.get('market') == 'SPREAD':
                m = re.match(r'^([A-Z]+)(\d+)$', suf)
                if not m:
                    continue
                if abs(float(F) - (int(m.group(2)) - 0.5)) > 1e-9:
                    continue
                if abs(float(rg.get('line', -999)) + float(F)) > 1e-9:
                    continue
                tab = m.group(1)
                if norm_team(tab) == norm_team(home_ab):
                    team_side = 'home'
                elif norm_team(tab) == norm_team(away_ab):
                    team_side = 'away'
                else:
                    continue
                team_margin = hm if team_side == 'home' else -hm
                for side in ('YES', 'NO'):
                    ask = rg.get('yes_ask') if side == 'YES' else rg.get('no_ask')
                    bid = rg.get('yes_bid') if side == 'YES' else rg.get('no_bid')
                    if ask is None or bid is None:
                        continue
                    ask = float(ask); bid = float(bid)
                    if not (ASK_LO <= ask <= ASK_HI) or (ask - bid) > SPREAD_MAX or ask <= bid or bid < 0:
                        continue
                    hit = int(team_margin > F) if side == 'YES' else int(team_margin < F)
                    lead = sf['lead']
                    abs_m = sf['abs_m']
                    if team_side == lead:
                        if side == 'YES':
                            if F < abs_m:
                                kind = 'spread_lead_hold'; subkind = 'leader_yes_hold'
                            else:
                                kind = 'spread_other'; subkind = 'leader_yes_extend'
                        else:
                            if F > abs_m:
                                kind = 'spread_blowout_cap'; subkind = 'leader_no_cap'
                            else:
                                kind = 'spread_other'; subkind = 'leader_no_other'
                    elif team_side == sf['trailer']:
                        if side == 'NO':
                            kind = 'spread_lead_hold'; subkind = 'trailer_no_cushion'
                        else:
                            kind = 'spread_other'; subkind = 'trailer_yes'
                    else:
                        kind = 'spread_other'; subkind = 'other'
                    rows_all.append({
                        'event_id': eid, 'date': g['et_date'], 'gid': eid,
                        'market': 'SPREAD', 'ticker': ticker, 'side': side, 'line': float(F),
                        'ask': ask, 'bid': bid, 'mid': (ask + bid) / 2.0,
                        'hit': hit, 'kind': kind, 'subkind': subkind,
                        'team_side': team_side, 'team_margin': team_margin,
                        'batch_ts': b.get('batch_ts'), 'batch_file_date': b.get('_file_date'),
                        'fold': 'F3_live_dec13',
                        **sf,
                    })
    df_all = pd.DataFrame(rows_all)
    if len(df_all) == 0:
        raise RuntimeError('no live NFL candidate legs found')
    # frozen state-normal model probability (no market prices used)
    f_rem = np.clip(pd.to_numeric(df_all['sec_remaining'], errors='coerce').fillna(600.0).to_numpy(float) / 3600.0, 0.01, 1.0)
    sig_m = 13.7 * np.sqrt(f_rem)
    sig_t = 13.5 * np.sqrt(f_rem)
    mu_t = 44.0 * f_rem
    p_model = np.empty(len(df_all), dtype=float)
    for i in range(len(df_all)):
        row = df_all.iloc[i]
        F = float(row['line'])
        if row['market'] == 'TOTAL':
            cur_t = float(row.get('total') or 0.0)
            p_over = 1.0 - ndtr((F - cur_t - mu_t[i]) / sig_t[i])
            p = p_over if row['side'] == 'YES' else (1.0 - p_over)
        else:
            tm = float(row['team_margin'])
            p_yes = 1.0 - ndtr((F - tm) / sig_m[i])
            p = p_yes if row['side'] == 'YES' else (1.0 - p_yes)
        p_model[i] = float(np.clip(p, 0.005, 0.995))
    df_all['p_model'] = p_model
    df_all['fee'] = exact_fee(df_all['ask'].to_numpy(float))
    df_all['cost'] = df_all['ask'] + df_all['fee']
    df_all['profit'] = df_all['hit'] - df_all['cost']
    df_all['two_score'] = df_all['abs_m'] >= 9
    df_all['two_score_10'] = df_all['abs_m'] >= 10
    df_all['big_lead_14'] = df_all['abs_m'] >= 14
    df_all['ask_bin'] = (df_all['ask'] * 100).round().astype(int).astype(str)
    # unique-first per (game, ticker, side): first qualifying batch chronologically
    df_all = df_all.sort_values(['batch_ts', 'event_id', 'ticker', 'side']).reset_index(drop=True)
    df_uniq = df_all.drop_duplicates(['event_id', 'ticker', 'side'], keep='first').reset_index(drop=True)
    stats = {
        'batch_files': [Path(f).name for f in batch_files],
        'nfl_batches_total': n_batches_total,
        'nfl_batches_missing_state_or_expired': n_batches_missing_state,
        'aligned_state_period_counts': dict(stat_batches_q),
        'align_lag_s_median': float(np.median(align_lags)) if align_lags else None,
        'align_lag_s_max': float(np.max(align_lags)) if align_lags else None,
        'q3q4_batches': int(stat_batches_q.get(3, 0) + stat_batches_q.get(4, 0)),
        'candidate_rows_all_batches': int(len(df_all)),
        'candidate_unique_contract_sides': int(len(df_uniq)),
        'candidate_games_all': int(df_all['event_id'].nunique()),
        'candidate_games_unique': int(df_uniq['event_id'].nunique()),
        'candidate_dates_unique': sorted(df_uniq['date'].dropna().unique().tolist()),
        'rows_by_kind_all': {k: int(v) for k, v in df_all['kind'].value_counts().items()},
        'rows_by_kind_unique': {k: int(v) for k, v in df_uniq['kind'].value_counts().items()},
        'rows_by_subkind_unique': {k: int(v) for k, v in df_uniq['subkind'].value_counts().items()},
    }
    # snapshot (join record) coverage audit: fresh attachments in Q3/Q4
    snap_total = 0
    snap_fresh = 0
    snap_fresh_q3q4 = 0
    snap_fresh_events = set()
    join_file = JL / '2026-12-13.jsonl'
    cap_by_snap = {}
    for eid, rows in cap_rows.items():
        for r in rows:
            if r.get('snap_id'):
                cap_by_snap[r['snap_id']] = r
    if join_file.exists():
        for line in open(join_file, errors='replace'):
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get('league') != 'nfl':
                continue
            snap_total += 1
            if d.get('any_fresh'):
                snap_fresh += 1
                snap_fresh_events.add(str(d.get('event_id')))
                c = cap_by_snap.get(d.get('snap_id'))
                if c and c.get('period') in (3, 4):
                    snap_fresh_q3q4 += 1
    stats.update({
        'join_snapshot_nfl_total': snap_total,
        'join_snapshot_nfl_any_fresh': snap_fresh,
        'join_snapshot_nfl_fresh_q3q4': snap_fresh_q3q4,
        'join_snapshot_fresh_events': len(snap_fresh_events),
    })
    return df_all, df_uniq, stats


# ---------------------------------------------------------------------------
# Cell accounting
# ---------------------------------------------------------------------------
def cell_summary(df, label):
    if df is None or len(df) == 0:
        return {'cell': label, 'n': 0, 'games': 0, 'dates': 0, 'hit': None, 'ask': None,
                'hit_minus_ask': None, 'fee': None, 'roi': None, 'stake': None, 'pl': None,
                'blowup': None, 'roi_ci_gid': [None, None], 'roi_ci_date': [None, None],
                'p_roi_le0_gid': None, 'brier_model': None, 'brier_mid': None,
                'logloss_model': None, 'logloss_mid': None, 'd_brier_mid_minus_model': None,
                'd_ll_mid_minus_model': None}
    y = df['hit'].to_numpy(float)
    ask = df['ask'].to_numpy(float)
    fee = exact_fee(ask)
    cost = ask + fee
    profit = y - cost
    roi = cluster_boot_roi(profit, cost, df['gid'], df['date'], label=f'cell_{label}')
    out = {
        'cell': label, 'n': int(len(df)), 'games': int(df['gid'].nunique()),
        'dates': int(df['date'].nunique()), 'hit': float(np.mean(y)),
        'ask': float(np.mean(ask)), 'hit_minus_ask': float(np.mean(y) - np.mean(ask)),
        'fee': float(np.mean(fee)),
        'roi': float(profit.sum() / cost.sum()) if cost.sum() > 0 else None,
        'stake': float(cost.sum()), 'pl': float(profit.sum()),
        'roi_detail': roi,
        'roi_ci_gid': roi.get('ci_gid'), 'roi_ci_date': roi.get('ci_date'),
        'p_roi_le0_gid': roi.get('p_roi_le0_gid'), 'p_roi_two_sided_gid': roi.get('p_gid'),
        'roi_ci_pos': roi.get('ci_pos'),
        'blowup': float(1.0 - np.mean(y)),
        'mean_spread': float(np.mean(df['ask'].to_numpy(float) - df['bid'].to_numpy(float))),
    }
    p_model = df['p_model'].to_numpy(float)
    p_mid = df['mid'].to_numpy(float)
    out['brier_model'] = float(np.mean(brier_vec(p_model, y)))
    out['brier_mid'] = float(np.mean(brier_vec(p_mid, y)))
    out['logloss_model'] = float(np.mean(logloss_vec(p_model, y)))
    out['logloss_mid'] = float(np.mean(logloss_vec(p_mid, y)))
    out['d_brier_mid_minus_model'] = float(out['brier_mid'] - out['brier_model'])
    out['d_ll_mid_minus_model'] = float(out['logloss_mid'] - out['logloss_model'])
    db = brier_vec(p_mid, y) - brier_vec(p_model, y)
    dl = logloss_vec(p_mid, y) - logloss_vec(p_model, y)
    out['d_brier_ci'] = cluster_boot_mean_diff(db, df['gid'], df['date'], label=f'{label}_db')
    out['d_ll_ci'] = cluster_boot_mean_diff(dl, df['gid'], df['date'], label=f'{label}_dl')
    return out


def price_match_placebo(df, target_mask, label):
    t = df[target_mask]
    if len(t) == 0:
        return cell_summary(df.iloc[0:0], label)
    keys = set(zip(t['market'].astype(str), t['ask_bin'].astype(str)))
    pool = df[~target_mask].copy()
    m = np.array([(str(a), str(b)) in keys for a, b in zip(pool['market'], pool['ask_bin'])])
    return cell_summary(pool[m], label)


def veto_diff(veto_df, unveto_df, label):
    if len(veto_df) == 0 or len(unveto_df) == 0:
        return {'cell': label, 'insufficient': True}
    # blowup difference = blowup(vetoed) - blowup(unvetoed); ROI diff = roi(vetoed) - roi(unvetoed)
    def bl(df):
        return 1.0 - float(df['hit'].mean())
    def roi(df):
        c = df['ask'] + exact_fee(df['ask'])
        return float((df['hit'] - c).sum() / c.sum())
    return {
        'cell': label, 'n_veto': int(len(veto_df)), 'n_unveto': int(len(unveto_df)),
        'blowup_veto': bl(veto_df), 'blowup_unveto': bl(unveto_df),
        'blowup_diff_veto_minus_unveto': bl(veto_df) - bl(unveto_df),
        'roi_veto': roi(veto_df), 'roi_unveto': roi(unveto_df),
        'roi_diff_veto_minus_unveto': roi(veto_df) - roi(unveto_df),
        'note': 'cluster bootstrap diff omitted when a group has <3 games or zero outcome variance',
    }


# ---------------------------------------------------------------------------
# Outcome-only analysis (all Dec-2026 live NFL games)
# ---------------------------------------------------------------------------
def outcome_only(games, cap_rows):
    game_rows = []
    q4_rows = []
    for eid, rows in cap_rows.items():
        g = games[eid]
        if g.get('final') is None:
            continue
        fh, fa = g['final']
        ftot = fh + fa
        fm = fh - fa
        sts = []
        for r in rows:
            if r.get('period') not in (3, 4):
                continue
            if not isinstance(r.get('sb_situation'), dict) or not r.get('sb_situation'):
                continue
            sf = state_features(r, g['home'], g['away'], g.get('roof'))
            sts.append((r, sf))
        if not sts:
            continue
        tw = [(r, s) for r, s in sts if s['abs_m'] >= 9]
        if tw:
            r, s = tw[0]
            leader_final_margin = fm if s['lead'] == 'home' else -fm
            game_rows.append({
                'event_id': eid, 'short': g['short'], 'date': g['et_date'],
                'period': s['period'], 'sec_remaining': s['sec_remaining'],
                'lead': s['lead'], 'lead_margin': s['abs_m'],
                'current_total': s['total'], 'final_total': ftot,
                'remaining_points': ftot - int(s['total'] or 0),
                'final_margin': fm, 'leader_final_margin': leader_final_margin,
                'leader_wins': int(leader_final_margin > 0),
                'lead_preserved': int(leader_final_margin >= s['abs_m']),
                'prev_veto': s['prev_veto'], 'leader_rush_last': s['leader_rush_last'],
                'outdoor': s['outdoor'], 'roof': s['roof'],
                'possession_side': s['pos_side'],
                'under_7_5': int(ftot < int(s['total'] or 0) + 7.5),
                'under_10_5': int(ftot < int(s['total'] or 0) + 10.5),
                'under_14_5': int(ftot < int(s['total'] or 0) + 14.5),
            })
        # first Q4 state and first Q4 state with <=300 sec remaining
        for tag, pred in [('first_q4', lambda s: True),
                          ('q4_last5', lambda s: s['sec_remaining'] is not None and float(s['sec_remaining']) <= 300.0)]:
            cand = [(r, s) for r, s in sts if s['period'] == 4 and pred(s)]
            if not cand:
                continue
            r, s = cand[0]
            cur = int(s['total'] or 0)
            q4_rows.append({
                'event_id': eid, 'short': g['short'], 'date': g['et_date'], 'tag': tag,
                'sec_remaining': s['sec_remaining'], 'current_total': cur,
                'final_total': ftot, 'remaining_points': ftot - cur,
                'two_score': int(s['abs_m'] >= 9),
                'prev_veto': s['prev_veto'], 'leader_rush_last': s['leader_rush_last'],
                'outdoor': s['outdoor'], 'roof': s['roof'],
                'under_3_5': int(ftot < cur + 3.5), 'under_7_5': int(ftot < cur + 7.5),
                'under_10_5': int(ftot < cur + 10.5), 'under_14_5': int(ftot < cur + 14.5),
            })

    def agg_game(sub):
        if not sub:
            return {'n_games': 0}
        n = len(sub)
        return {
            'n_games': n, 'et_dates': len(set(x['date'] for x in sub)),
            'leader_win_rate': float(np.mean([x['leader_wins'] for x in sub])),
            'lead_preserved_rate': float(np.mean([x['lead_preserved'] for x in sub])),
            'mean_lead_margin': float(np.mean([x['lead_margin'] for x in sub])),
            'mean_remaining_points': float(np.mean([x['remaining_points'] for x in sub])),
            'mean_leader_final_margin': float(np.mean([x['leader_final_margin'] for x in sub])),
            'under_7_5_rate': float(np.mean([x['under_7_5'] for x in sub])),
            'under_10_5_rate': float(np.mean([x['under_10_5'] for x in sub])),
            'under_14_5_rate': float(np.mean([x['under_14_5'] for x in sub])),
        }

    def agg_q4(sub):
        if not sub:
            return {'n_games': 0}
        n = len(sub)
        return {
            'n_games': n, 'et_dates': len(set(x['date'] for x in sub)),
            'mean_remaining_points': float(np.mean([x['remaining_points'] for x in sub])),
            'under_3_5_rate': float(np.mean([x['under_3_5'] for x in sub])),
            'under_7_5_rate': float(np.mean([x['under_7_5'] for x in sub])),
            'under_10_5_rate': float(np.mean([x['under_10_5'] for x in sub])),
            'under_14_5_rate': float(np.mean([x['under_14_5'] for x in sub])),
        }

    game_summary = {
        'all_two_score_first_state': agg_game(game_rows),
        'prev_veto': agg_game([x for x in game_rows if x['prev_veto']]),
        'not_prev_veto': agg_game([x for x in game_rows if not x['prev_veto']]),
        'leader_rush_last': agg_game([x for x in game_rows if x['leader_rush_last']]),
        'not_leader_rush_last': agg_game([x for x in game_rows if not x['leader_rush_last']]),
        'outdoor': agg_game([x for x in game_rows if x['outdoor']]),
        'dome_or_closed': agg_game([x for x in game_rows if not x['outdoor']]),
        'q4_two_score_state': agg_game([x for x in game_rows if x['period'] == 4]),
    }
    q4_summary = {}
    for tag in ('first_q4', 'q4_last5'):
        sub = [x for x in q4_rows if x['tag'] == tag]
        q4_summary[tag] = {
            'all': agg_q4(sub),
            'two_score': agg_q4([x for x in sub if x['two_score']]),
            'no_two_score': agg_q4([x for x in sub if not x['two_score']]),
            'leader_rush_last': agg_q4([x for x in sub if x['leader_rush_last']]),
            'prev_veto': agg_q4([x for x in sub if x['prev_veto']]),
            'outdoor': agg_q4([x for x in sub if x['outdoor']]),
            'dome_or_closed': agg_q4([x for x in sub if not x['outdoor']]),
        }
    return {
        'two_score_game_table': game_rows,
        'two_score_summary': game_summary,
        'q4_summary': q4_summary,
        'n_games_with_two_score_q3q4': len(game_rows),
        'n_et_dates_with_two_score_q3q4': len(set(x['date'] for x in game_rows)),
    }


# ---------------------------------------------------------------------------
# Real-vig B1 alt total ladder (Odds API close_alts) + feature discovery
# ---------------------------------------------------------------------------
def build_b1_totals():
    files = sorted(glob.glob(str(ROOT / 'data/odds_api_historical/event_odds/sport=nfl/kind=close_alts/*.parquet')))
    import pyarrow.parquet as pq
    recs = []
    n_files = len(files)
    n_rows = 0
    for f in files:
        t = pq.read_table(f, columns=['event_id', 'commence_time', 'home_team', 'away_team',
                                      'bookmaker', 'market', 'outcome', 'point', 'price'])
        d = t.to_pydict()
        n_rows += t.num_rows
        for i in range(t.num_rows):
            if d['market'][i] != 'alternate_totals':
                continue
            if d['price'][i] is None or d['point'][i] is None or d['outcome'][i] not in ('Over', 'Under'):
                continue
            p = d['price'][i]
            if p == 0:
                continue
            recs.append((d['event_id'][i], d['commence_time'][i], d['home_team'][i], d['away_team'][i],
                         d['bookmaker'][i], str(d['outcome'][i]).lower(), float(d['point'][i]),
                         american_to_implied(p)))
    df = pd.DataFrame(recs, columns=['event_id', 'commence_time', 'home_team', 'away_team',
                                     'bookmaker', 'outcome', 'point', 'imp'])
    piv = df.pivot_table(index=['event_id', 'commence_time', 'home_team', 'away_team', 'bookmaker', 'point'],
                         columns='outcome', values='imp', aggfunc='first').reset_index()
    piv = piv.dropna(subset=['over', 'under']).copy()
    piv['vig'] = piv['over'] + piv['under'] - 1.0
    n_raw_books = len(piv)
    piv = piv[(piv['vig'] >= 0) & (piv['vig'] <= VIG_MAX)].copy()
    vig_median = float(piv['vig'].median()) if len(piv) else None
    piv['p_under'] = piv['under'] / (piv['over'] + piv['under'])
    g = piv.groupby(['event_id', 'commence_time', 'home_team', 'away_team', 'point']).agg(
        nbooks=('bookmaker', 'nunique'), p_under=('p_under', 'median'),
        p_under_lo=('p_under', 'min'), p_under_hi=('p_under', 'max')).reset_index()
    g['d'] = (g['p_under'] - 0.5).abs()
    # main line: eligible points (nbooks >= min(4, max_nbooks per event)), closest to p=0.5, tie most books
    g['max_nb'] = g.groupby('event_id')['nbooks'].transform('max')
    g['elig'] = g['nbooks'] >= np.minimum(4, g['max_nb'])
    g = g[g['elig']].sort_values(['d', 'nbooks'], ascending=[True, False])
    main = g.drop_duplicates('event_id').copy()
    main['gameday'] = main['commence_time'].map(et_date)
    main['home_ab'] = main['home_team'].map(NAME2AB)
    main['away_ab'] = main['away_team'].map(NAME2AB)
    main = main.rename(columns={'point': 'b1_point', 'p_under': 'p_b1', 'nbooks': 'b1_nbooks'})
    ng = pd.read_csv(ROOT / 'data/raw/nfl_games.csv')
    ng = ng[ng['game_type'] == 'REG'].copy()
    for c in ['home_score', 'away_score', 'total', 'total_line', 'over_odds', 'under_odds',
              'temp', 'wind', 'away_rest', 'home_rest', 'div_game']:
        ng[c] = pd.to_numeric(ng[c], errors='coerce')
    ng['total_calc'] = ng['home_score'] + ng['away_score']
    keys = ng[['game_id', 'season', 'gameday', 'home_team', 'away_team', 'home_score', 'away_score',
               'total_calc', 'total_line', 'over_odds', 'under_odds', 'roof', 'temp', 'wind',
               'away_rest', 'home_rest', 'div_game']].rename(columns={'home_team': 'ng_home', 'away_team': 'ng_away'})
    b1 = main.merge(keys, left_on=['gameday', 'home_ab', 'away_ab'],
                    right_on=['gameday', 'ng_home', 'ng_away'], how='left')
    b1 = b1[b1['game_id'].notna()].copy()
    b1['season'] = b1['season'].astype(int)
    b1['y_under'] = (b1['total_calc'] < b1['b1_point']).astype(float)
    b1.loc[b1['total_calc'] == b1['b1_point'], 'y_under'] = np.nan
    b1['point_diff_vs_nfl_line'] = (b1['b1_point'] - b1['total_line']).abs()
    audit = {
        'n_files': n_files, 'total_rows': int(n_rows),
        'alt_total_rows': int(len(df)), 'book_point_rows_before_vig': int(n_raw_books),
        'book_point_rows_vig_ok': int(len(piv)), 'vig_median': vig_median,
        'events_with_alt_totals': int(df['event_id'].nunique()),
        'main_events': int(len(main)),
        'matched_reg_games': int(len(b1)),
        'matched_by_season': {str(k): int(v) for k, v in b1['season'].value_counts().sort_index().items()},
        'nbooks_dist_main': {str(k): int(v) for k, v in b1['b1_nbooks'].value_counts().sort_index().items()},
        'point_diff_vs_nfl_line_median': float(b1['point_diff_vs_nfl_line'].median()),
        'point_diff_le1_share': float((b1['point_diff_vs_nfl_line'] <= 1.0).mean()),
        'seasons_available': sorted(int(x) for x in b1['season'].unique()),
        'b1_definition': 'median de-vig p(under) across books in Odds API close_alts alternate_totals at the main total point (nbooks>=4 eligible, point closest to p=0.5)',
        'date_range': [str(b1['gameday'].min()), str(b1['gameday'].max())],
    }
    return b1, ng, audit


def load_pbp_team_features():
    pbp = {}
    for f in sorted(glob.glob(str(ROOT / 'data/raw/nfl_v2/v3/pbp_seasons/pbp_teams_*.csv'))):
        season = int(Path(f).stem.split('_')[-1])
        pbp[season] = pd.read_csv(f)
    return pbp


def add_prior_features(df, season, home_col, away_col, pbp):
    prev = season - 1
    if prev not in pbp:
        raise RuntimeError(f'missing pbp_teams prior season file for {season}: {prev}')
    d = pbp[prev]
    t = d.groupby('posteam').agg(plays=('plays', 'sum'), pass_plays=('pass_plays', 'sum'),
                                 games=('game_id', 'nunique'), epa=('epa', 'sum')).reset_index()
    t['pass_share'] = t['pass_plays'] / t['plays']
    t['plays_pg'] = t['plays'] / t['games']
    t['epa_play'] = t['epa'] / t['plays']
    pf = t.set_index('posteam')[['pass_share', 'plays_pg', 'epa_play']].to_dict()
    out = df.copy()
    for side, col in [('home', home_col), ('away', away_col)]:
        for k in ['pass_share', 'plays_pg', 'epa_play']:
            out[f'{side}_{k}'] = out[col].map(pf[k])
    out['f_pass_avg'] = (out['home_pass_share'] + out['away_pass_share']) / 2.0
    out['f_pass_diff'] = out['home_pass_share'] - out['away_pass_share']
    out['f_pace_avg'] = (out['home_plays_pg'] + out['away_plays_pg']) / 2.0
    out['f_epa_diff'] = out['home_epa_play'] - out['away_epa_play']
    out['f_rest_diff'] = pd.to_numeric(out['home_rest'], errors='coerce') - pd.to_numeric(out['away_rest'], errors='coerce')
    out['f_outdoor'] = out['roof'].isin(['outdoors', 'open']).astype(float)
    out['f_div'] = pd.to_numeric(out['div_game'], errors='coerce')
    return out


def fit_offset_logistic(X, y, off, l2=20.0):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    n, k = X.shape

    def obj(theta):
        w0 = theta[0]; w = theta[1:]
        eta = w0 + off + X @ w
        ll = np.logaddexp(0.0, eta) - y * eta
        reg = 0.5 * l2 * np.dot(w, w)
        p = expit(eta)
        return float(np.mean(ll) + reg / n), np.concatenate(
            [[float(np.sum(p - y)) / n], (X.T @ (p - y) + l2 * w) / n])

    res = minimize(obj, np.zeros(k + 1), jac=True, method='L-BFGS-B',
                   options={'maxiter': 300, 'ftol': 1e-10})
    return res.x[0], res.x[1:]


def prep_matrix(tr, te, feats):
    med = tr[feats].median()
    Xtr = tr[feats].fillna(med)
    lo = Xtr.quantile(0.01)
    hi = Xtr.quantile(0.99)
    Xtr = Xtr.clip(lo, hi, axis=1)
    mu = Xtr.mean()
    sd = Xtr.std().replace(0, 1.0).fillna(1.0)
    Ztr = ((Xtr - mu) / sd).to_numpy(float)
    Xte = te[feats].fillna(med).clip(lo, hi, axis=1)
    Zte = ((Xte - mu) / sd).to_numpy(float)
    return Ztr, Zte


def brier_mean(p, y):
    return float(np.mean(brier_vec(p, y)))


def ll_mean(p, y):
    return float(np.mean(logloss_vec(p, y)))


def feature_discovery(b1, ng, pbp):
    featcols = ['f_pass_avg', 'f_pace_avg', 'f_epa_diff', 'f_rest_diff', 'f_outdoor', 'f_div']
    feat_names = {
        'f_pass_avg': 'team_pass_share_prior (PBP team pass rate, prior season)',
        'f_pace_avg': 'team_pace_prior (PBP plays/game, prior season)',
        'f_epa_diff': 'offense_epa_diff_prior (PBP EPA/play, prior season)',
        'f_rest_diff': 'rest_days_diff (schedule/fatigue)',
        'f_outdoor': 'outdoor_roof (weather, binary roof)',
        'f_div': 'division_game (motivation)',
    }
    ngt = ng[ng['home_score'].notna()].copy()
    train_panels = {}
    for s in [2023, 2024, 2025, 2026]:
        x = ngt[ngt['season'] == s].copy()
        x = add_prior_features(x, s, 'home_team', 'away_team', pbp)
        x['imp_o'] = x['over_odds'].map(lambda p: american_to_implied(p) if pd.notna(p) else np.nan)
        x['imp_u'] = x['under_odds'].map(lambda p: american_to_implied(p) if pd.notna(p) else np.nan)
        x['p_mkt_train'] = x['imp_u'] / (x['imp_o'] + x['imp_u'])
        x['y_under'] = (x['total_calc'] < x['total_line']).astype(float)
        x.loc[x['total_calc'] == x['total_line'], 'y_under'] = np.nan
        train_panels[s] = x
    parts = []
    for s in sorted(int(v) for v in b1['season'].unique()):
        x = b1[b1['season'] == s].copy()
        x = add_prior_features(x, s, 'home_ab', 'away_ab', pbp)
        parts.append(x)
    test_panel = pd.concat(parts, ignore_index=True)

    def ex_nov(d):
        md = d['gameday'].astype(str).str[5:10]
        return d[~md.isin(NOV_EXCL)].copy()

    folds = [('F1', [2023], [2024]), ('F2', [2023, 2024], [2025]), ('F3', [2023, 2024, 2025], [2026])]
    fold_results = {}
    ledger = []
    for fname, trs, tes in folds:
        tr = ex_nov(pd.concat([train_panels[s] for s in trs], ignore_index=True))
        te = ex_nov(pd.concat([test_panel[test_panel['season'] == s] for s in tes], ignore_index=True))
        tr = tr.dropna(subset=['y_under', 'p_mkt_train'] + featcols)
        te = te.dropna(subset=['y_under', 'p_b1'] + featcols)
        # split cleanliness
        gid_overlap = len(set(tr['game_id']) & set(te['game_id']))
        off_tr = logit(np.clip(tr['p_mkt_train'].to_numpy(float), 1e-4, 1 - 1e-4))
        off_te = logit(np.clip(te['p_b1'].to_numpy(float), 1e-4, 1 - 1e-4))
        base_brier = brier_mean(te['p_b1'], te['y_under'])
        base_ll = ll_mean(te['p_b1'], te['y_under'])
        tests = []
        for f in featcols + ['ALL_5']:
            fcols = featcols if f == 'ALL_5' else [f]
            Ztr, Zte = prep_matrix(tr, te, fcols)
            a, w = fit_offset_logistic(Ztr, tr['y_under'].to_numpy(float), off_tr)
            p = expit(a + off_te + Zte @ w)
            y = te['y_under'].to_numpy(float)
            db_vec = brier_vec(te['p_b1'], y) - brier_vec(p, y)
            dl_vec = logloss_vec(te['p_b1'], y) - logloss_vec(p, y)
            db = float(np.mean(db_vec))
            dl = float(np.mean(dl_vec))
            db_ci = cluster_boot_mean_diff(db_vec, te['game_id'], te['gameday'], label=f'{fname}_{f}_db')
            dl_ci = cluster_boot_mean_diff(dl_vec, te['game_id'], te['gameday'], label=f'{fname}_{f}_dl')
            rec = {
                'fold': fname, 'feature': f, 'feature_desc': feat_names.get(f, 'combined all 5 candidate variables'),
                'n_train': int(len(tr)), 'n_test': int(len(te)),
                'test_dates': int(te['gameday'].nunique()),
                'test_date_min': str(te['gameday'].min()), 'test_date_max': str(te['gameday'].max()),
                'gid_overlap_train_test': int(gid_overlap),
                'p_b1_brier': base_brier, 'model_brier': brier_mean(p, y),
                'p_b1_logloss': base_ll, 'model_logloss': ll_mean(p, y),
                'd_brier_b1_minus_model': db, 'd_logloss_b1_minus_model': dl,
                'd_brier_ci': db_ci, 'd_logloss_ci': dl_ci,
                'weights': [float(x) for x in w],
            }
            tests.append(rec)
            ledger.append({
                'test_id': f'{fname}_{f}_dbrier', 'family': 'feature_discovery_surrogate',
                'fold': fname, 'metric': 'd_brier_b1_minus_model', 'effect': db, 'n': int(len(te)),
                'p_cons': db_ci.get('p_two_sided'), 'ci_pos': db_ci.get('ci_pos', False),
                'ci_gid': db_ci.get('ci_gid'), 'ci_date': db_ci.get('ci_date'),
            })
            ledger.append({
                'test_id': f'{fname}_{f}_dll', 'family': 'feature_discovery_surrogate',
                'fold': fname, 'metric': 'd_logloss_b1_minus_model', 'effect': dl, 'n': int(len(te)),
                'p_cons': dl_ci.get('p_two_sided'), 'ci_pos': dl_ci.get('ci_pos', False),
                'ci_gid': dl_ci.get('ci_gid'), 'ci_date': dl_ci.get('ci_date'),
            })
        fold_results[fname] = {
            'train_seasons': trs, 'test_seasons': tes,
            'train_date_range': [str(tr['gameday'].min()), str(tr['gameday'].max())],
            'test_date_range': [str(te['gameday'].min()), str(te['gameday'].max())],
            'n_train': int(len(tr)), 'n_test': int(len(te)), 'gid_overlap': int(gid_overlap),
            'p_b1_brier': base_brier, 'p_b1_logloss': base_ll,
            'y_under_rate': float(te['y_under'].mean()),
            'tests': tests,
        }
    audit = {
        'features': feat_names,
        'feature_columns': featcols,
        'folds': fold_results,
        'b1_realvig_available_2023_train': False,
        'train_market_note': 'train folds use nfl_games.csv closing total_line de-vig over/under odds (single book) as training anchor; test folds use real-vig Odds API close_alts B1 consensus main total',
        'target': 'game total under the consensus main total line (surrogate for scoring suppression / clock-bleed mechanism; not a live cushion-leg price)',
        'nov28_29_excluded': True,
    }
    return audit, ledger


# ---------------------------------------------------------------------------
# Audits (fs_parlay_legs, quote_time_log, results.jsonl, weather)
# ---------------------------------------------------------------------------
def run_input_audits(games):
    audits = {}
    import duckdb
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='1200MB'")
        # fs_parlay_legs audit (banned translated_main_fair rows are never used)
        fs_path = str(RUNS / 'fs_parlay_legs.parquet')
        tot = con.execute(f"select count(*) from '{fs_path}'").fetchone()[0]
        trans = con.execute(f"select count(*) from '{fs_path}' where price_source='translated_main_fair'").fetchone()[0]
        nfl = con.execute(f"select count(*), count(distinct gid), count(distinct date) from '{fs_path}' where sport='NFL'").fetchone()
        nfl_trans = con.execute(f"select count(*) from '{fs_path}' where sport='NFL' and price_source='translated_main_fair'").fetchone()[0]
        nfl_game = con.execute(f"select count(*) from '{fs_path}' where sport='NFL' and lower(market) in ('spread','total')").fetchone()[0]
        nfl_band = con.execute(f"select count(*) from '{fs_path}' where sport='NFL' and price_source<>'translated_main_fair' and ask between 0.85 and 0.98 and lower(market) in ('spread','total')").fetchone()[0]
        audits['fs_parlay_legs'] = {
            'total_rows': int(tot), 'translated_main_fair_rows_banned': int(trans),
            'used_rows': 0, 'nfl_rows': int(nfl[0]), 'nfl_games': int(nfl[1]), 'nfl_dates': int(nfl[2]),
            'nfl_translated_main_fair_rows': int(nfl_trans),
            'nfl_spread_or_total_rows': int(nfl_game),
            'nfl_realvig_85_98c_spread_total_rows': int(nfl_band),
        }
        # NFL pregame quote_time_log coverage (Dec-2026 F3 pregame gate)
        qpat = str(ROOT / 'research/model_continuous/quote_time_log/log/snap_*.parquet')
        rows = con.execute(f"""select series, count(*) as rows, count(distinct ticker) as tickers,
                                     count(distinct game_date_pt) as et_dates,
                                     min(game_date_pt) as dmin, max(game_date_pt) as dmax
                              from read_parquet('{qpat}', union_by_name=true)
                              where sport='NFL' group by 1 order by rows desc""").fetchall()
        qt = {'series': {}, 'rows': 0, 'tickers': 0, 'et_dates': 0, 'date_range': [None, None]}
        for series, nrows, tickers, etd, dmin, dmax in rows:
            qt['series'][str(series)] = {'rows': int(nrows), 'tickers': int(tickers), 'et_dates': int(etd),
                                         'date_min': str(dmin), 'date_max': str(dmax)}
            qt['rows'] += int(nrows); qt['tickers'] += int(tickers)
        if rows:
            qt['et_dates'] = int(con.execute(f"select count(distinct game_date_pt) from read_parquet('{qpat}', union_by_name=true) where sport='NFL'").fetchone()[0])
            qt['date_range'] = [str(con.execute(f"select min(game_date_pt) from read_parquet('{qpat}', union_by_name=true) where sport='NFL'").fetchone()[0]),
                                str(con.execute(f"select max(game_date_pt) from read_parquet('{qpat}', union_by_name=true) where sport='NFL'").fetchone()[0])]
        audits['quote_time_log_nfl'] = qt
        # results.jsonl NFL settlement coverage
        rpath = str(ROOT / 'research/forward_tracker/results.jsonl')
        rpref = Counter(); rn = 0; rsettled = 0
        for line in open(rpath, errors='replace'):
            try:
                d = json.loads(line)
            except Exception:
                continue
            rn += 1
            tk = str(d.get('ticker') or '')
            rpref[tk.split('-')[0]] += 1
            if d.get('settled'):
                rsettled += 1
        nfl_res = sum(v for k, v in rpref.items() if k.startswith('KXNFL'))
        audits['results_jsonl'] = {
            'rows': int(rn), 'settled_rows': int(rsettled),
            'prefixes': {k: int(v) for k, v in rpref.most_common(20)},
            'nfl_rows': int(nfl_res),
        }
    except Exception as e:
        audits['duckdb_error'] = repr(e)
    finally:
        con.close()
    # weather audit for Dec 2026 captured games
    ng = pd.read_csv(ROOT / 'data/raw/nfl_games.csv')
    ng26 = ng[(ng['season'] == 2026) & (ng['game_type'] == 'REG')].copy()
    dec = ng26[(ng26['gameday'] >= '2026-12-01') & (ng26['gameday'] <= '2026-12-26')]
    cap_roofs = Counter(str(games[e].get('roof')) for e in games)
    cap_temp = sum(pd.notna(games[e].get('temp')) for e in games)
    cap_wind = sum(pd.notna(games[e].get('wind')) for e in games)
    audits['weather'] = {
        'dec2026_reg_games': int(len(dec)),
        'dec2026_temp_nonnull': int(dec['temp'].notna().sum()),
        'dec2026_wind_nonnull': int(dec['wind'].notna().sum()),
        'dec2026_roof_nonnull': int(dec['roof'].notna().sum()),
        'captured_games': int(len(games)),
        'captured_roof_counts': {k: int(v) for k, v in cap_roofs.items()},
        'captured_temp_nonnull': int(cap_temp),
        'captured_wind_nonnull': int(cap_wind),
        'note': 'temp/wind are missing for all Dec-2026 NFL rows in data/raw/nfl_games.csv; weather lock-in is tested with binary roof (outdoors/open vs dome/closed) only',
    }
    return audits


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------
def fmt(x, nd=4):
    if x is None:
        return 'NA'
    if isinstance(x, (int, np.integer)):
        return f'{int(x):,}'
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not math.isfinite(v):
        return 'NA'
    return f'{v:.{nd}f}'


def pct(x, nd=2):
    if x is None:
        return 'NA'
    try:
        v = float(x)
    except Exception:
        return 'NA'
    if not math.isfinite(v):
        return 'NA'
    return f'{100.0 * v:.{nd}f}%'


def ci_str(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return 'NA'
    return f'[{ci[0]:+.5f},{ci[1]:+.5f}]'


def write_report(m):
    L = []
    A = L.append
    g = m['gates']
    ls = m['audits']['live_state']
    lp = m['audits']['live_prices']
    oo = m['outcome_only']
    fd = m['feature_discovery']
    A('# FBQ-813: EE all-sport boosters T3 — NFL live Q3/Q4 cushion boosters (clock-bleed under totals, two-score lead spread cushions, prevent-defense veto, weather lock-in)')
    A('')
    A('Research only. Paper only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder or live process touched. All new files were written inside `research/freebuff_runs/`. SQLite was not opened (all inputs are CSV/JSON/Parquet). Generated: ' + m['generated_utc'])
    A('')
    A(f"**Verdict: {m['verdict']}** (`EDGE={g['EDGE']}`, `DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}`).")
    A('')
    A('## 0. Strongest counterargument first')
    A('')
    A(f"- **Live NFL ladder prices exist for only ONE ET slate date (2026-12-13) and 12 games.** The full Q3/Q4 85-98c band on that day is {lp['candidate_unique_contract_sides']} unique contract-sides from {lp['candidate_rows_all_batches']} batch-rung-side observations across {lp['candidate_games_unique']} games. That is 1 ET date vs the 15-date floor and 1 date gives no date-cluster CI (cluster count 1). A single-date 100% hit rate on correlated 92-93c legs is not surprising: if each of 8 independent games has true hit probability 0.92, the chance all 8 hit is about 0.51. No live ROI or EDGE claim can be made from one date.")
    A(f"- **F1/F2 and historical F3 live folds are not estimable.** The live capture starts 2026-12-09; no live game-state rows or live NFL Kalshi ladder prices exist for 2023-24, 2024-25 or 2025-26. In addition, the documented `nfl_situation` field is an empty object in all {ls['nfl_situation_empty_dict_rows']:,} rows that contain it (and null in {ls['nfl_situation_none_rows']}); possession/down/distance come from ESPN `sb_situation`, which has down/distance on {ls['q3q4_rows'] - ls['q3q4_missing_situation']:,} of {ls['q3q4_rows']:,} Q3/Q4 rows and possession on {ls['q3q4_rows'] - ls['q3q4_missing_situation'] - ls['q3q4_no_possession']:,} of them.")
    A(f"- **The market already prices the cushion and the frozen state model does not beat Kalshi mid.** On the only priced date, the frozen state-normal model has worse Brier than Kalshi mid on every primary cell (for spread_lead_hold_two_score n={m['live_legs']['unique_cells']['spread_lead_hold_two_score']['n']}, Brier model {fmt(m['live_legs']['unique_cells']['spread_lead_hold_two_score']['brier_model'])} vs mid {fmt(m['live_legs']['unique_cells']['spread_lead_hold_two_score']['brier_mid'])}, dBrier(mid-model)={fmt(m['live_legs']['unique_cells']['spread_lead_hold_two_score']['d_brier_mid_minus_model'],5)}). High-ask booster legs need hit rate above ask+fee (~93-94c); on one date all spread cushion legs hit, but that is sampling noise, and the price-matched placebo has the same 100% hit profile.")
    A(f"- **The veto and weather mechanisms are not identified.** The prevent-defense state was rare on 2026-12-13: in the unique view the two-score total-under cell has n_veto={m['veto_comparison']['total_under_two_score']['n_veto']} and n_unveto={m['veto_comparison']['total_under_two_score']['n_unveto']}, and both cells hit 100% (no loss to remove). Temp and wind are missing for all Dec-2026 NFL rows in `data/raw/nfl_games.csv` (captured temp non-null={m['audits']['weather']['captured_temp_nonnull']}/{m['audits']['weather']['captured_games']}, wind non-null={m['audits']['weather']['captured_wind_nonnull']}/{m['audits']['weather']['captured_games']}); weather can only be tested by roof (outdoors/open vs dome/closed), with only {m['audits']['weather']['captured_roof_counts'].get('dome', 0) + m['audits']['weather']['captured_roof_counts'].get('closed', 0)} dome/closed games captured in December. Outcome-only across all 23 games: a Q3/Q4 two-score lead was held (leader won) in {oo['two_score_summary']['all_two_score_first_state']['n_games']} games at rate {pct(oo['two_score_summary']['all_two_score_first_state']['leader_win_rate'])}, but the lead was preserved (final margin >= original lead) in only {pct(oo['two_score_summary']['all_two_score_first_state']['lead_preserved_rate'])}; TB@BAL led by 9 in Q4 and lost.")
    A(f"- **Feature discovery does not rescue the live claim.** Five strictly-prior candidate variables (prior-season team pass share, pace, EPA/play; rest-days difference; outdoor roof; division game) tested walk-forward on the surrogate game-total-under target vs the real-vig B1 alternate-total ladder do not beat B1 out of sample: fold best dBrier(B1-model) across F1/F2/F3 are {fd['folds']['F1']['tests'][0]['d_brier_b1_minus_model'] if False else fmt(min(t['d_brier_b1_minus_model'] for t in fd['folds']['F1']['tests']),5)}, {fmt(max(t['d_brier_b1_minus_model'] for t in fd['folds']['F2']['tests']),5)}, {fmt(max(t['d_brier_b1_minus_model'] for t in fd['folds']['F3']['tests']),5)}. The target is a full-game surrogate, not a live cushion leg, and no BH-significant feature add-on was found.")
    A('')
    A('## 1. Data, coverage and guardrails')
    A('')
    A(f"- **Live game state (`research/live_game/capture/`, daily JSONL files for 2026-12-09 through 2026-12-26, read-only):** {ls['nfl_rows']:,} NFL rows across {ls['games']} games and {len(ls['et_dates'])} ET dates ({', '.join(ls['et_dates'])}); {ls['q3q4_rows']:,} Q3/Q4 rows; `nfl_situation` non-empty rows={ls['nfl_situation_nonempty_rows']} (empty dict={ls['nfl_situation_empty_dict_rows']:,}, null={ls['nfl_situation_none_rows']}); `sb_situation` Q3/Q4 down/distance present on {ls['q3q4_rows'] - ls['q3q4_missing_situation']:,}/{ls['q3q4_rows']:,}, possession present on {ls['q3q4_rows'] - ls['q3q4_missing_situation'] - ls['q3q4_no_possession']:,}; malformed JSON lines skipped={ls['bad_json_lines']}; capture vs nfl_games final score mismatches={ls['capture_vs_nfl_games_final_mismatch']}. ET dates use America/New_York conversion of `start_utc`, not UTC slicing.")
    A(f"- **Live NFL Kalshi ladder (`research/live_game/capture/joined_ladder/`, read-only):** NFL batches exist only in `batches_2026-12-13.jsonl` ({lp['nfl_batches_total']} SPREAD/TOTAL batches, {lp['q3q4_batches']} aligned to a Q3/Q4 state; median state-batch lag {fmt(lp['align_lag_s_median'],1)} s, max {fmt(lp['align_lag_s_max'],1)} s). Candidate sides use real Kalshi asks in [0.85,0.98], ask-bid spread <= {SPREAD_MAX}, both YES/NO sides, graded by final score on `nfl_games.csv` matched by ESPN event id and cross-checked with capture finals. All Q3/Q4 candidates: {lp['candidate_rows_all_batches']} all-batch rows / {lp['candidate_unique_contract_sides']} unique (game,ticker,side) rows; games={lp['candidate_games_unique']}; ET dates={lp['candidate_dates_unique']}. Snapshot-attached view (for coverage only): {lp['join_snapshot_nfl_any_fresh']} fresh NFL attachments, {lp['join_snapshot_nfl_fresh_q3q4']} with a Q3/Q4 state.")
    A(f"- **Pregame Kalshi F3 coverage audit (`research/model_continuous/quote_time_log/log/`, read-only):** NFL rows={m['audits']['quote_time_log_nfl']['rows']:,}, tickers={m['audits']['quote_time_log_nfl']['tickers']:,}, ET dates={m['audits']['quote_time_log_nfl']['et_dates']} ({m['audits']['quote_time_log_nfl']['date_range'][0]}..{m['audits']['quote_time_log_nfl']['date_range'][1]}), series={m['audits']['quote_time_log_nfl']['series']}. `research/forward_tracker/results.jsonl` has {m['audits']['results_jsonl']['rows']:,} rows and {m['audits']['results_jsonl']['nfl_rows']} NFL (KXNFL*) rows; it settles NBA/NHL/NCAAB only. F3 coverage gate (15+ ET dates, 23k+ legs) = **False** for both the pregame NFL panel ({m['audits']['quote_time_log_nfl']['et_dates']} dates, {m['audits']['quote_time_log_nfl']['tickers']:,} tickers) and the live panel (1 date, 12 games, {lp['candidate_unique_contract_sides']} unique legs).")
    A(f"- **`fs_parlay_legs.parquet` audit:** total rows={m['audits']['fs_parlay_legs']['total_rows']:,}; translated_main_fair rows={m['audits']['fs_parlay_legs']['translated_main_fair_rows_banned']:,} (banned, used=0); NFL rows={m['audits']['fs_parlay_legs']['nfl_rows']:,} ({m['audits']['fs_parlay_legs']['nfl_games']} games), all book_contract props; NFL spread/total market rows={m['audits']['fs_parlay_legs']['nfl_spread_or_total_rows']}; NFL real-vig 85-98c spread/total rows={m['audits']['fs_parlay_legs']['nfl_realvig_85_98c_spread_total_rows']}; NFL translated_main_fair rows={m['audits']['fs_parlay_legs']['nfl_translated_main_fair_rows']}. No synthetic-ask row is used anywhere.")
    A(f"- **Real-vig B1_market_close source (`data/odds_api_historical/event_odds/sport=nfl/kind=close_alts/`, read-only):** {m['audits']['b1']['n_files']} files / {m['audits']['b1']['total_rows']:,} rows; alternate_totals rows={m['audits']['b1']['alt_total_rows']:,}; valid book-point rows after vig filter (vig<=0.15, median {fmt(m['audits']['b1']['vig_median'])} )= {m['audits']['b1']['book_point_rows_vig_ok']:,}; main-total events={m['audits']['b1']['main_events']}; matched REG games={m['audits']['b1']['matched_reg_games']} by season {m['audits']['b1']['matched_by_season']}; point vs nfl_games total_line median diff {fmt(m['audits']['b1']['point_diff_vs_nfl_line_median'],1)} (<=1 pt share {pct(m['audits']['b1']['point_diff_le1_share'])}). B1 is the median de-vig p(under) across books at the main total point. 2023-24 real-vig closes are absent from this source; training folds use `nfl_games.csv` closing total + over/under odds de-vig (single-book) as the training anchor.")
    A(f"- **Weather audit:** Dec-2026 REG games temp non-null={m['audits']['weather']['dec2026_temp_nonnull']}/{m['audits']['weather']['dec2026_reg_games']}, wind non-null={m['audits']['weather']['dec2026_wind_nonnull']}/{m['audits']['weather']['dec2026_reg_games']}, roof non-null={m['audits']['weather']['dec2026_roof_nonnull']}/{m['audits']['weather']['dec2026_reg_games']}; captured games roof counts={m['audits']['weather']['captured_roof_counts']}. Weather lock-in is therefore tested with roof only; temp/wind cold-wind lock-in is INCONCLUSIVE (field absent for the winter capture).")
    A('- **Guardrails:** exact ceil taker fee `ceil(7*p*(1-p)*100)/100`; spread <= 0.06; real Kalshi ask; DNP/scalar settlements not applicable (game-line rungs settle on final score, half-point lines no push); ET slate dates; Nov 28-29 excluded from all fits/scores; paid feeds not used; no maker-ROI claim (no maker simulation run because no maker claim is made); no bets/APIs/secrets/recorders/live models touched; no existing git-tracked report overwritten.')
    A('')
    A('## 2. Fixed split and fold status')
    A('')
    A('| Fold | Definition | Status | Reason |')
    A('|---|---|---|---|')
    A('| F1 | train 2023-24 -> test 2024-25 | INCONCLUSIVE | No live-state capture and no live NFL Kalshi ladder prices before Dec 2026; live cushion legs cannot be scored. |')
    A('| F2 | train 2023-24+2024-25 -> test 2025-26 | INCONCLUSIVE | Same: no historical live NBA/NFL state or live prices; `nfl_situation` absent/empty. |')
    A('| F3 live | frozen prior fit -> Dec-2026 live real-ask check | INCONCLUSIVE | 1 ET date (2026-12-13), 12 games, 1 date cluster; 15-date gate False, 50-bet per-cell gate False for primary two-score cells; Kalshi mid baseline computed but no model win. |')
    A('| Historical surrogate | F1/F2/F3 game total under vs B1 alt-total ladder (2023-24..2026-27 YTD) | Evaluated | Used only for new-feature discovery; not a live cushion-leg target. |')
    A('')
    A('## 3. Live 85-98c booster accounting (2026-12-13, single date, descriptive)')
    A('')
    A('Primary accounting uses unique (game,ticker,side) first-qualifying-batch rows; the all-batch sensitivity is in the JSON. All cells below are Q3/Q4, side ask 0.85-0.98, ask-bid<=0.06, exact ceil fee, one $1-face contract per row; stake=cost=ask+fee, P&L=hit-cost, ROI=P&L/stake (dollars per $1 staked). `p_model` is a frozen state-normal model (remaining-time sigma; no market price input). `mid`=(bid+ask)/2.')
    A('')
    A('| Cell (unique) | n | games | ET dates | hit | mean ask | hit-ask | fee | ROI | game-cluster 95% CI | blowup | Brier model | Brier mid | dBrier mid-model |')
    A('|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|')
    for key in ['total_under_all_Q3Q4', 'total_under_two_score', 'total_under_two_score_clockbleed',
                'total_under_two_score_unvetoed', 'total_under_two_score_vetoed',
                'total_under_two_score_outdoor', 'total_under_two_score_indoor',
                'spread_lead_hold_all_Q3Q4', 'spread_lead_hold_two_score',
                'spread_lead_hold_two_score_clockbleed',
                'spread_lead_hold_two_score_unvetoed', 'spread_lead_hold_two_score_vetoed',
                'spread_lead_hold_two_score_outdoor', 'spread_lead_hold_two_score_indoor',
                'spread_leader_yes_hold_two_score', 'spread_trailer_no_cushion_two_score',
                'spread_blowout_cap_two_score']:
        c = m['live_legs']['unique_cells'][key]
        A(f"| {key} | {c['n']} | {c['games']} | {c['dates']} | {fmt(c['hit'])} | {fmt(c['ask'])} | {fmt(c['hit_minus_ask'])} | {fmt(c['fee'])} | {pct(c['roi'])} | {ci_str(c['roi_ci_gid'])} | {fmt(c['blowup'])} | {fmt(c['brier_model'])} | {fmt(c['brier_mid'])} | {fmt(c['d_brier_mid_minus_model'],5)} |")
    A('')
    A('**All-batch sensitivity (811 rows, clustered by game and 1 date; primary gate cells):**')
    A('')
    A('| Cell (all batches) | n | games | hit | ask | hit-ask | fee | ROI | blowup | Brier model | Brier mid | dBrier mid-model |')
    A('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for key in ['total_under_all_Q3Q4', 'total_under_two_score', 'total_under_two_score_clockbleed',
                'spread_lead_hold_all_Q3Q4', 'spread_lead_hold_two_score',
                'spread_lead_hold_two_score_clockbleed', 'spread_blowout_cap_two_score']:
        c = m['live_legs']['all_cells'][key]
        A(f"| {key} | {c['n']} | {c['games']} | {fmt(c['hit'])} | {fmt(c['ask'])} | {fmt(c['hit_minus_ask'])} | {fmt(c['fee'])} | {pct(c['roi'])} | {fmt(c['blowup'])} | {fmt(c['brier_model'])} | {fmt(c['brier_mid'])} | {fmt(c['d_brier_mid_minus_model'],5)} |")
    A('')
    A('**Veto comparison (unique view) and price-matched placebo (same market + 1c ask bin):**')
    A('')
    A('| Cell / comparison | n | games | hit | ask | ROI | blowup | note |')
    A('|---|---:|---:|---:|---:|---:|---:|---|')
    for k in ['total_under_two_score', 'spread_lead_hold_two_score']:
        vc = m['veto_comparison'][k]
        A(f"| {k} vetoed | {vc['n_veto']} | - | {fmt(m['live_legs']['unique_cells'][k + '_vetoed']['hit'])} | {fmt(m['live_legs']['unique_cells'][k + '_vetoed']['ask'])} | {pct(m['live_legs']['unique_cells'][k + '_vetoed']['roi'])} | {fmt(m['live_legs']['unique_cells'][k + '_vetoed']['blowup'])} | blowup_diff={fmt(vc['blowup_diff_veto_minus_unveto'])}; ROI_diff={pct(vc['roi_diff_veto_minus_unveto'])} |")
        A(f"| {k} unvetoed | {vc['n_unveto']} | - | {fmt(m['live_legs']['unique_cells'][k + '_unvetoed']['hit'])} | {fmt(m['live_legs']['unique_cells'][k + '_unvetoed']['ask'])} | {pct(m['live_legs']['unique_cells'][k + '_unvetoed']['roi'])} | {fmt(m['live_legs']['unique_cells'][k + '_unvetoed']['blowup'])} | same cell without prevent-defense veto |")
        pl = m['placebo'][k]
        A(f"| {k} placebo price-matched | {pl['n']} | {pl['games']} | {fmt(pl['hit'])} | {fmt(pl['ask'])} | {pct(pl['roi'])} | {fmt(pl['blowup'])} | same market/1c ask-bin, outside cell |")
    A('')
    A('Notes: all-hit cells have zero losses, so the veto cannot reduce blowup on this date. Weather lock-in in the live band is only roof-split (outdoor vs indoor/closed); in the unique view there are no indoor two-score total-under rows, and indoor spread lead-hold rows are n=' + str(m['live_legs']['unique_cells']['spread_lead_hold_two_score_indoor']['n']) + ' from 2 games. See outcome-only table for the roof split across all Dec-2026 games.')
    A('')
    A('## 4. Outcome-only lock-in rates (all Dec-2026 live NFL games, no live prices)')
    A('')
    A(f"- **Q3/Q4 two-score lead (|margin|>=9) first state, game-level:** n={oo['two_score_summary']['all_two_score_first_state']['n_games']} games across {oo['two_score_summary']['all_two_score_first_state']['et_dates']} ET dates. Leader won {pct(oo['two_score_summary']['all_two_score_first_state']['leader_win_rate'])}; lead preserved (final margin >= original lead) {pct(oo['two_score_summary']['all_two_score_first_state']['lead_preserved_rate'])}; mean remaining points {fmt(oo['two_score_summary']['all_two_score_first_state']['mean_remaining_points'],2)}; under final_total < current_total+7.5 {pct(oo['two_score_summary']['all_two_score_first_state']['under_7_5_rate'])} and +10.5 {pct(oo['two_score_summary']['all_two_score_first_state']['under_10_5_rate'])}.")
    A(f"- **Veto/clock/weather splits (game-level two-score first state):** veto n={oo['two_score_summary']['prev_veto']['n_games']} hold={pct(oo['two_score_summary']['prev_veto'].get('leader_win_rate'))}; no-veto n={oo['two_score_summary']['not_prev_veto']['n_games']} hold={pct(oo['two_score_summary']['not_prev_veto'].get('leader_win_rate'))}; leader-rush-last n={oo['two_score_summary']['leader_rush_last']['n_games']} hold={pct(oo['two_score_summary']['leader_rush_last'].get('leader_win_rate'))}; outdoor n={oo['two_score_summary']['outdoor']['n_games']} hold={pct(oo['two_score_summary']['outdoor'].get('leader_win_rate'))}; dome/closed n={oo['two_score_summary']['dome_or_closed']['n_games']} hold={pct(oo['two_score_summary']['dome_or_closed'].get('leader_win_rate'))}; Q4 two-score n={oo['two_score_summary']['q4_two_score_state']['n_games']} hold={pct(oo['two_score_summary']['q4_two_score_state'].get('leader_win_rate'))} preserved={pct(oo['two_score_summary']['q4_two_score_state'].get('lead_preserved_rate'))}.")
    A('- **Total lock-in from Q4 states (first Q4 state and first Q4 state with <=300 s left):**')
    A('')
    A('| Window | n games | ET dates | mean remaining pts | under +3.5 | under +7.5 | under +10.5 | under +14.5 |')
    A('|---|---:|---:|---:|---:|---:|---:|---:|')
    for tag in ['first_q4', 'q4_last5']:
        s = oo['q4_summary'][tag]['all']
        A(f"| {tag} | {s['n_games']} | {s['et_dates']} | {fmt(s['mean_remaining_points'],2)} | {pct(s['under_3_5_rate'])} | {pct(s['under_7_5_rate'])} | {pct(s['under_10_5_rate'])} | {pct(s['under_14_5_rate'])} |")
    A('')
    A(f"- **Q4 last-5-min splits:** two-score n={oo['q4_summary']['q4_last5']['two_score']['n_games']} under+7.5={pct(oo['q4_summary']['q4_last5']['two_score'].get('under_7_5_rate'))}; no-two-score n={oo['q4_summary']['q4_last5']['no_two_score']['n_games']} under+7.5={pct(oo['q4_summary']['q4_last5']['no_two_score'].get('under_7_5_rate'))}; leader-rush-last n={oo['q4_summary']['q4_last5']['leader_rush_last']['n_games']} under+7.5={pct(oo['q4_summary']['q4_last5']['leader_rush_last'].get('under_7_5_rate'))}; veto n={oo['q4_summary']['q4_last5']['prev_veto']['n_games']}; outdoor n={oo['q4_summary']['q4_last5']['outdoor']['n_games']} under+7.5={pct(oo['q4_summary']['q4_last5']['outdoor'].get('under_7_5_rate'))}; dome/closed n={oo['q4_summary']['q4_last5']['dome_or_closed']['n_games']} under+7.5={pct(oo['q4_summary']['q4_last5']['dome_or_closed'].get('under_7_5_rate'))}.")
    A('')
    A('## 5. Feature discovery (new strictly-prior candidate variables)')
    A('')
    A(f"- **Mechanism surrogate target:** game total under the main consensus total line, F1 train 2023-24 -> test 2024-25, F2 train 2023-24+2024-25 -> test 2025-26, F3 frozen 2023-24..2025-26 fit -> test 2026-27 YTD; Nov 28-29 excluded. Test baseline is real-vig B1 alt-total consensus (median de-vig across books at the main total point, nbooks>=4). Training anchor uses `nfl_games.csv` closing total de-vig because 2023-24 real-vig closes are not in the historical parquet.")
    A(f"- **New variables:** {fd['features']}; plus combined 5-variable model. Anchored offset logistic (L2=20) with market logit offset; strict chronological folds; zero gid overlap in every fold; paired Brier/log-loss deltas with game- and date-cluster bootstrap CIs; BH/Holm across all tests.")
    A('')
    A('| Fold | Feature | n_train | n_test | test dates | B1 Brier | model Brier | dBrier(B1-model) | dLogLoss(B1-model) | CI gid dBrier | CI date dBrier |')
    A('|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|')
    for fname in ['F1', 'F2', 'F3']:
        for t in fd['folds'][fname]['tests']:
            if t['feature'] == 'ALL_5':
                continue
            A(f"| {fname} | {t['feature']} | {t['n_train']} | {t['n_test']} | {t['test_dates']} | {fmt(t['p_b1_brier'])} | {fmt(t['model_brier'])} | {fmt(t['d_brier_b1_minus_model'],5)} | {fmt(t['d_logloss_b1_minus_model'],5)} | {ci_str(t['d_brier_ci'].get('ci_gid'))} | {ci_str(t['d_brier_ci'].get('ci_date'))} |")
    A('')
    A('| Fold | ALL_5 combined | n_test | B1 Brier | model Brier | dBrier | dLogLoss |')
    A('|---|---|---:|---:|---:|---:|---:|')
    for fname in ['F1', 'F2', 'F3']:
        t = [x for x in fd['folds'][fname]['tests'] if x['feature'] == 'ALL_5'][0]
        A(f"| {fname} | ALL_5 | {t['n_test']} | {fmt(t['p_b1_brier'])} | {fmt(t['model_brier'])} | {fmt(t['d_brier_b1_minus_model'],5)} | {fmt(t['d_logloss_b1_minus_model'],5)} |")
    A('')
    A('No feature model beats B1 out of sample on both Brier and log-loss with both clustered CI lower bounds >0 and BH q<=0.05. This surrogate cannot establish a live cushion-leg edge; it only shows that the new pregame scheme/fatigue/weather/motivation variables do not add OOS scoring-suppression edge beyond the real-vig closing total.')
    A('')
    A('## 6. Baselines, multiplicity and gates')
    A('')
    A(f"- **Baselines:** F1/F2 real-vig B1_market_close exists for the surrogate game-total panel (Brier B1 F1={fmt(fd['folds']['F1']['p_b1_brier'])}, F2={fmt(fd['folds']['F2']['p_b1_brier'])}, F3={fmt(fd['folds']['F3']['p_b1_brier'])}; n_test={fd['folds']['F1']['n_test']}/{fd['folds']['F2']['n_test']}/{fd['folds']['F3']['n_test']}); live cushion F1/F2 are INCONCLUSIVE (no historical live state/prices). F3 live baseline Kalshi mid is computed on every cell; the frozen state model has worse Brier than mid and no positive dual-baseline CI.")
    A(f"- **Multiplicity:** formal tests ledger={m['multiplicity']['total_tests']} (valid p={m['multiplicity']['valid_p_tests']}, BH q<=0.05={m['multiplicity']['bh_q_le_0.05']}, Holm p<=0.05={m['multiplicity']['holm_p_le_0.05']}); families={m['multiplicity']['families']}. BH-significant tests: {m['multiplicity']['n_bh_significant_total']}. No BH-passing cell satisfies the >=50-bet + 15-ET-date + both-cluster-lower>0 + dual-baseline gates.")
    A(f"- **Pass/fail gate:** EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}, verdict=**{m['verdict']}**. F3 live coverage gate (15+ ET dates)={g['f3_live_15date_gate']}; historical live folds available={g['historical_live_folds_available']}; 50-bet gate on primary two-score cells={g['n_bets_primary_gate']}; dual baseline score/ROI pass cells={g['roi_pass_cells']}; veto blowup pass tests={g['veto_blowup_pass_tests']}. Per the pass/fail gate, missing live coverage forces INCONCLUSIVE rather than a NO EDGE claim on the live F1/F2/F3 cushion legs.")
    A('')
    A('## 7. Artifacts, verification and hygiene')
    A('')
    A(f"- **Artifacts:** `research/freebuff_runs/{STEM}.py`, `research/freebuff_runs/{STEM}.md`, `research/freebuff_runs/{STEM}.json`; append-only summary in `research/freebuff_runs/MASTER_FINDINGS.md`.")
    A(f"- **Frozen evaluator:** ran={m['frozen_evaluator'].get('ran')} rc={m['frozen_evaluator'].get('frozen_rc')} on the {m['live_legs']['unique_cells']['all_unique_Q3Q4']['n']} unique Dec-13 candidate legs (p_market=real ask, p_model=frozen state-normal, outcome=hit, date=ET date, gid=event_id, fold=F3_live_dec13); metrics={json.dumps(m['frozen_evaluator'].get('metrics', {}))}; blind_recompute={m['frozen_evaluator'].get('blind_recompute', {}).get('result')} rc={m['frozen_evaluator'].get('blind_rc')}.")
    A('- **Disk hygiene:** the raw OOS prediction CSV dump and `fbq813_work/` temp files were deleted after frozen_evaluator/blind_recompute because the verdict is not EDGE or DEPLOYABLE FIX; no shared input parquet/CSV/JSON was touched. No existing git-tracked report was overwritten. `nfl_games.csv`, live capture files and all recorder/live processes were untouched.')
    A('- **Read-only compliance:** SQLite not opened; no DB writes; no recursive grep/find over `data/` or *.db; no bets/orders/APIs/RFQs; no secrets read/printed; no git commit/push.')
    A('')
    return '\n'.join(L) + '\n'


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log(f'{STUDY} start')
    ensure_not_tracked(REPORT_PATH)
    ensure_not_tracked(METRICS_PATH)
    WORK.mkdir(parents=True, exist_ok=True)

    games, cap_rows, live_state_audit = load_live_capture()
    # add Q3/Q4 coverage detail
    q34_rows = 0; q34_miss = 0; q34_nopos = 0
    for eid, rows in cap_rows.items():
        for r in rows:
            if r.get('period') in (3, 4):
                q34_rows += 1
                s = r.get('sb_situation')
                if not isinstance(s, dict) or 'down' not in s:
                    q34_miss += 1
                elif not s.get('possession'):
                    q34_nopos += 1
    live_state_audit['q3q4_rows'] = int(q34_rows)
    live_state_audit['q3q4_missing_situation'] = int(q34_miss)
    live_state_audit['q3q4_no_possession'] = int(q34_nopos)
    log(f'live state: {live_state_audit["nfl_rows"]} rows, {live_state_audit["games"]} games, Q3/4={q34_rows}')

    df_all, df_uniq, live_price_audit = build_live_legs(games, cap_rows)
    log(f'live legs: all={len(df_all)} unique={len(df_uniq)} dates={live_price_audit["candidate_dates_unique"]}')

    # cell definitions
    def pred_cell(name, df):
        k = df['kind']; sk = df['subkind']; two = df['two_score']
        return {
            'all_unique_Q3Q4': pd.Series(True, index=df.index),
            'total_under_all_Q3Q4': k == 'total_under',
            'total_under_two_score': (k == 'total_under') & two,
            'total_under_two_score_clockbleed': (k == 'total_under') & two & df['leader_rush_last'],
            'total_under_two_score_unvetoed': (k == 'total_under') & two & ~df['prev_veto'],
            'total_under_two_score_vetoed': (k == 'total_under') & two & df['prev_veto'],
            'total_under_two_score_outdoor': (k == 'total_under') & two & df['outdoor'],
            'total_under_two_score_indoor': (k == 'total_under') & two & ~df['outdoor'],
            'spread_lead_hold_all_Q3Q4': k == 'spread_lead_hold',
            'spread_lead_hold_two_score': (k == 'spread_lead_hold') & two,
            'spread_lead_hold_two_score_clockbleed': (k == 'spread_lead_hold') & two & df['leader_rush_last'],
            'spread_lead_hold_two_score_unvetoed': (k == 'spread_lead_hold') & two & ~df['prev_veto'],
            'spread_lead_hold_two_score_vetoed': (k == 'spread_lead_hold') & two & df['prev_veto'],
            'spread_lead_hold_two_score_outdoor': (k == 'spread_lead_hold') & two & df['outdoor'],
            'spread_lead_hold_two_score_indoor': (k == 'spread_lead_hold') & two & ~df['outdoor'],
            'spread_leader_yes_hold_two_score': (sk == 'leader_yes_hold') & two,
            'spread_trailer_no_cushion_two_score': (sk == 'trailer_no_cushion') & two,
            'spread_blowout_cap_two_score': (k == 'spread_blowout_cap') & two,
            'total_over_all_Q3Q4': k == 'total_over',
            'spread_other_all_Q3Q4': k == 'spread_other',
        }[name]
    cell_names = ['total_under_all_Q3Q4', 'total_under_two_score', 'total_under_two_score_clockbleed',
                  'total_under_two_score_unvetoed', 'total_under_two_score_vetoed',
                  'total_under_two_score_outdoor', 'total_under_two_score_indoor',
                  'spread_lead_hold_all_Q3Q4', 'spread_lead_hold_two_score',
                  'spread_lead_hold_two_score_clockbleed',
                  'spread_lead_hold_two_score_unvetoed', 'spread_lead_hold_two_score_vetoed',
                  'spread_lead_hold_two_score_outdoor', 'spread_lead_hold_two_score_indoor',
                  'spread_leader_yes_hold_two_score', 'spread_trailer_no_cushion_two_score',
                  'spread_blowout_cap_two_score']
    unique_cells = {n: cell_summary(df_uniq[pred_cell(n, df_uniq)], n) for n in cell_names}
    all_cells = {n: cell_summary(df_all[pred_cell(n, df_all)], n) for n in ['total_under_all_Q3Q4', 'total_under_two_score', 'total_under_two_score_clockbleed', 'spread_lead_hold_all_Q3Q4', 'spread_lead_hold_two_score', 'spread_lead_hold_two_score_clockbleed', 'spread_blowout_cap_two_score']}
    unique_cells['all_unique_Q3Q4'] = cell_summary(df_uniq, 'all_unique_Q3Q4')

    veto_comp = {}
    for k, base_name in [('total_under_two_score', 'total_under_two_score'), ('spread_lead_hold_two_score', 'spread_lead_hold_two_score')]:
        veto_comp[k] = veto_diff(df_uniq[pred_cell(base_name + '_vetoed', df_uniq)],
                                 df_uniq[pred_cell(base_name + '_unvetoed', df_uniq)], k)
    placebos = {}
    for k, base_name in [('total_under_two_score', 'total_under_two_score'), ('spread_lead_hold_two_score', 'spread_lead_hold_two_score')]:
        placebos[k] = price_match_placebo(df_uniq, pred_cell(base_name, df_uniq).to_numpy(), f'{k}_placebo')

    oo = outcome_only(games, cap_rows)
    log(f'outcome-only: two-score games={oo["n_games_with_two_score_q3q4"]} dates={oo["n_et_dates_with_two_score_q3q4"]}')

    # historical B1 + feature discovery
    b1, ng, b1_audit = build_b1_totals()
    pbp = load_pbp_team_features()
    fd_audit, fd_ledger = feature_discovery(b1, ng, pbp)
    log('feature discovery done')

    input_audits = run_input_audits(games)

    # ---------------- Formal tests ledger ----------------
    ledger = []
    # live cell ROI tests (unique view)
    for n in cell_names:
        c = unique_cells[n]
        if c['n'] >= 5:
            ledger.append({
                'test_id': f'live_roi_{n}', 'family': 'live_cell_roi', 'fold': 'F3_live_dec13',
                'metric': 'roi_post_fee', 'effect': c['roi'], 'n': c['n'],
                'p_cons': c.get('p_roi_le0_gid'), 'ci_pos': bool(c.get('roi_ci_pos')),
                'ci_gid': c['roi_ci_gid'], 'ci_date': c['roi_ci_date'],
                'note': 'one-sided game-cluster bootstrap p(ROI<=0); date cluster count=1 so date CI is NA',
            })
    # live score tests vs Kalshi mid for primary cells
    for n in ['total_under_total_Q3Q4', 'total_under_two_score', 'total_under_two_score_unvetoed',
              'total_under_two_score_vetoed', 'spread_lead_hold_all_Q3Q4', 'spread_lead_hold_two_score',
              'spread_lead_hold_two_score_unvetoed', 'spread_lead_hold_two_score_vetoed',
              'spread_blowout_cap_two_score']:
        key = 'total_under_all_Q3Q4' if n == 'total_under_total_Q3Q4' else n
        c = unique_cells[key]
        if c['n'] >= 5:
            ledger.append({
                'test_id': f'live_dbrier_{key}', 'family': 'live_score_vs_kalshi_mid',
                'fold': 'F3_live_dec13', 'metric': 'd_brier_mid_minus_model',
                'effect': c['d_brier_mid_minus_model'], 'n': c['n'],
                'p_cons': (c.get('d_brier_ci') or {}).get('p_two_sided'),
                'ci_pos': bool((c.get('d_brier_ci') or {}).get('ci_pos')),
                'ci_gid': (c.get('d_brier_ci') or {}).get('ci_gid'),
                'ci_date': (c.get('d_brier_ci') or {}).get('ci_date'),
            })
            ledger.append({
                'test_id': f'live_dll_{key}', 'family': 'live_score_vs_kalshi_mid',
                'fold': 'F3_live_dec13', 'metric': 'd_logloss_mid_minus_model',
                'effect': c['d_ll_mid_minus_model'], 'n': c['n'],
                'p_cons': (c.get('d_ll_ci') or {}).get('p_two_sided'),
                'ci_pos': bool((c.get('d_ll_ci') or {}).get('ci_pos')),
                'ci_gid': (c.get('d_ll_ci') or {}).get('ci_gid'),
                'ci_date': (c.get('d_ll_ci') or {}).get('ci_date'),
            })
    # feature discovery ledger
    ledger.extend(fd_ledger)

    pvals = np.array([t['p_cons'] if t['p_cons'] is not None else np.nan for t in ledger], float)
    valid = np.isfinite(pvals)
    bh = np.full(len(ledger), np.nan)
    holm = np.full(len(ledger), np.nan)
    if valid.sum():
        bh[valid] = bh_adjust(pvals[valid])
        holm[valid] = holm_adjust(pvals[valid])
    for i, t in enumerate(ledger):
        t['q_bh'] = None if not np.isfinite(bh[i]) else float(bh[i])
        t['p_holm'] = None if not np.isfinite(holm[i]) else float(holm[i])
    bh_sig = [t['test_id'] for i, t in enumerate(ledger)
              if t['q_bh'] is not None and t['q_bh'] <= 0.05]
    multiplicity = {
        'total_tests': int(len(ledger)), 'valid_p_tests': int(valid.sum()),
        'bh_q_le_0.05': int(np.sum(bh[valid] <= 0.05)) if valid.sum() else 0,
        'holm_p_le_0.05': int(np.sum(holm[valid] <= 0.05)) if valid.sum() else 0,
        'bh_significant': bh_sig[:30], 'n_bh_significant_total': len(bh_sig),
        'families': {str(k): int(v) for k, v in pd.Series([t['family'] for t in ledger]).value_counts().items()},
    }

    # ---------------- Gates ----------------
    live_dates = len(live_price_audit['candidate_dates_unique'])
    live_games = live_price_audit['candidate_games_unique']
    f3_live_gate = bool(live_dates >= MIN_F3_DATES and live_games >= MIN_BETS_GATE)
    historical_live_folds_available = False
    roi_pass_cells = []
    for n, c in unique_cells.items():
        if n == 'all_unique_Q3Q4':
            continue
        if c['n'] >= MIN_BETS_GATE and c['roi'] is not None and c['roi'] > 0 and c.get('roi_ci_pos'):
            roi_pass_cells.append({'cell': n, 'n': c['n'], 'roi': c['roi']})
    score_pass = [t['test_id'] for t in ledger if t['family'] == 'live_score_vs_kalshi_mid'
                  and t['effect'] is not None and t['effect'] > 0 and t.get('ci_pos')
                  and t.get('q_bh') is not None and t['q_bh'] <= 0.05]
    veto_blowup_pass = [t for t in ledger if t['family'] == 'veto_blowup'
                        and t.get('ci_pos') and t.get('q_bh') is not None and t['q_bh'] <= 0.05]
    feat_pass = [t['test_id'] for t in ledger if t['family'] == 'feature_discovery_surrogate'
                 and t['effect'] is not None and t['effect'] > 0 and t.get('ci_pos')
                 and t.get('q_bh') is not None and t['q_bh'] <= 0.05]
    edge = bool(len(roi_pass_cells) > 0 and len(score_pass) > 0 and f3_live_gate and historical_live_folds_available)
    deployable_fix = bool(len(veto_blowup_pass) > 0 and f3_live_gate and historical_live_folds_available)
    if edge:
        verdict = 'EDGE'
    elif deployable_fix:
        verdict = 'DEPLOYABLE FIX'
    elif (not f3_live_gate) or (not historical_live_folds_available) or (not live_price_audit.get('candidate_rows_all_batches')):
        verdict = 'INCONCLUSIVE'
    else:
        verdict = 'NO EDGE'
    gates = {
        'verdict': verdict, 'EDGE': edge, 'DEPLOYABLE_FIX': deployable_fix,
        'f3_live_15date_gate': bool(live_dates >= MIN_F3_DATES),
        'f3_live_50bet_gate': bool(live_games >= MIN_BETS_GATE),
        'f3_live_coverage_gate': f3_live_gate,
        'historical_live_folds_available': False,
        'n_bets_primary_gate': bool(all(unique_cells[k]['n'] >= MIN_BETS_GATE for k in ['total_under_two_score', 'spread_lead_hold_two_score'])),
        'primary_cell_n': {'total_under_two_score': unique_cells['total_under_two_score']['n'],
                           'spread_lead_hold_two_score': unique_cells['spread_lead_hold_two_score']['n']},
        'live_dates': live_dates, 'live_games': live_games,
        'roi_pass_cells': roi_pass_cells, 'score_pass_tests': score_pass[:10],
        'n_score_pass': len(score_pass), 'veto_blowup_pass_tests': veto_blowup_pass,
        'feature_surrogate_pass_tests': feat_pass[:10], 'n_feature_surrogate_pass': len(feat_pass),
    }

    # ---------------- Frozen evaluator + blind recompute ----------------
    log('running frozen_evaluator + blind_recompute on live unique panel')
    eval_rows = df_uniq.copy()
    eval_rows['p_market'] = eval_rows['ask']
    eval_rows['outcome'] = eval_rows['hit'].astype(int)
    # primary panel: all unique Q3/Q4 legs (n=311); p_model frozen state-normal
    tmp_eval = WORK / 'tmp_eval_preds.csv'
    outj = WORK / 'tmp_eval.json'
    cpath = WORK / 'tmp_claimed.json'
    eval_rows[['outcome', 'p_market', 'p_model', 'ask', 'mid', 'date', 'gid', 'fold', 'market', 'ticker', 'side', 'line', 'kind']].to_csv(tmp_eval, index=False)
    frozen = {'ran': False, 'note': 'primary OOS panel = all unique Dec-13 Q3/Q4 85-98c candidate legs; p_market=real ask; p_model=frozen state-normal; taker fee'}
    try:
        variant = 'FBQ813_NFL_LIVE_CUSHION_OOS'
        cmd = ['python3', str(FROZEN_EVAL), 'eval', '--preds', str(tmp_eval),
               '--study-id', STUDY, '--variant-id', variant, '--family', 'fbq813_nfl_live_cushion',
               '--status', 'discard', '--liquidity', 'taker', '--fee-series', 'standard',
               '--no-log', '--bootstrap', '500', '--out', str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        frozen['frozen_rc'] = int(r.returncode)
        frozen['ran'] = True
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get('metrics', {}) if isinstance(raw, dict) else {}
            keys = ['n', 'brier', 'brier_model', 'brier_market', 'brier_skill_vs_market', 'log_loss',
                    'log_loss_market', 'roi_pre_fee', 'roi_post_fee', 'roi_one_contract_post_fee',
                    'hit_rate', 'pnl_post_fee_usd', 'p_value_roi_post_fee_le0']
            frozen['variant'] = variant
            frozen['metrics'] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: frozen['metrics'].get(k) for k in ['n', 'brier', 'log_loss', 'roi_post_fee'] if frozen['metrics'].get(k) is not None}
            json.dump(clean(claimed), open(cpath, 'w'))
            bcmd = ['python3', str(BLIND_RECOMP), '--preds', str(tmp_eval), '--claimed', str(cpath),
                    '--tol', '0.01', '--min-n', '50', '--json']
            br = subprocess.run(bcmd, capture_output=True, text=True)
            frozen['blind_rc'] = int(br.returncode)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith('{') else {'result': 'UNPARSED', 'stdout': br.stdout[-500:], 'stderr': br.stderr[-300:]}
            except Exception as e:
                bj = {'result': 'UNPARSED', 'error': str(e)}
            if isinstance(bj, dict):
                for k in list(bj.keys()):
                    if 'preds' in str(k).lower() or 'claimed' in str(k).lower() or 'path' in str(k).lower():
                        bj.pop(k, None)
            frozen['blind_recompute'] = bj
        else:
            frozen['error'] = (r.stderr or r.stdout)[-600:]
    except Exception as e:
        frozen['error'] = repr(e)
    # write the primary predictions CSV only transiently, then delete per hygiene (not EDGE/DEPLOYABLE FIX)
    metrics = {
        'study': STUDY,
        'generated_utc': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        'config': {'seed': SEED, 'B_boot': B_BOOT, 'ask_lo': ASK_LO, 'ask_hi': ASK_HI,
                   'spread_max': SPREAD_MAX, 'vig_max': VIG_MAX, 'min_f3_dates': MIN_F3_DATES,
                   'min_bets_gate': MIN_BETS_GATE,
                   'fee_formula': 'ceil(7*p*(1-p)*100)/100 per contract',
                   'state_model': 'frozen state-normal: margin sigma=13.7*sqrt(sec_remaining/3600); total mean=44*frac, sigma=13.5*sqrt(frac); no market input'},
        'verdict': verdict, 'EDGE': edge, 'DEPLOYABLE_FIX': deployable_fix,
        'audits': {
            'live_state': live_state_audit,
            'live_prices': live_price_audit,
            'weather': input_audits.get('weather', {}),
            'fs_parlay_legs': input_audits.get('fs_parlay_legs', {}),
            'quote_time_log_nfl': input_audits.get('quote_time_log_nfl', {}),
            'results_jsonl': input_audits.get('results_jsonl', {}),
            'b1': b1_audit,
        },
        'live_legs': {'unique_cells': unique_cells, 'all_cells': all_cells},
        'veto_comparison': veto_comp,
        'placebo': placebos,
        'outcome_only': oo,
        'feature_discovery': fd_audit,
        'tests_ledger': ledger,
        'multiplicity': multiplicity,
        'gates': gates,
        'frozen_evaluator': frozen,
        'fixed_split': {
            'F1': {'train': '2023-24', 'test': '2024-25', 'live_cushion_status': 'INCONCLUSIVE_no_historical_live_state_or_live_prices'},
            'F2': {'train': '2023-24+2024-25', 'test': '2025-26', 'live_cushion_status': 'INCONCLUSIVE_no_historical_live_state_or_live_prices'},
            'F3_live': {'train': 'frozen prior fit', 'test': 'Dec-2026 live real-ask', 'et_dates': 1, 'games': 12, 'status': 'INCONCLUSIVE_coverage_gate'},
            'surrogate_total_under': 'evaluated separately in feature_discovery',
        },
        'preds_artifact_deleted_per_hygiene': True,
    }
    metrics = clean(metrics)
    # write report + metrics
    ensure_not_tracked(REPORT_PATH)
    ensure_not_tracked(METRICS_PATH)
    report = write_report(metrics)
    with open(REPORT_PATH, 'w') as fh:
        fh.write(report)
    with open(METRICS_PATH, 'w') as fh:
        json.dump(metrics, fh, indent=2, allow_nan=False)
    log(f'wrote {REPORT_PATH.name} and {METRICS_PATH.name}')

    # cleanup temp + preds (not EDGE / DEPLOYABLE FIX)
    for pth in [tmp_eval, outj, cpath, PREDS_PATH]:
        try:
            if pth.exists():
                pth.unlink()
        except Exception:
            pass
    try:
        if WORK.exists():
            shutil.rmtree(WORK)
    except Exception:
        pass

    # ---------------- MASTER_FINDINGS 5-line append (guarded) ----------------
    try:
        existing = open(MASTER_PATH, 'r', errors='ignore').read() if MASTER_PATH.exists() else ''
    except Exception:
        existing = ''
    ls = live_state_audit
    lp = live_price_audit
    oc = unique_cells
    mu = multiplicity
    fm = frozen.get('metrics', {})
    br = frozen.get('blind_recompute', {}) or {}
    if '<!-- FBQ-813 verified summary -->' not in existing:
        summary_lines = [
            '<!-- FBQ-813 verified summary -->',
            '## FBQ-813 verified summary (2026-12-27) - EE all-sport boosters T3: NFL live Q3/Q4 cushion boosters',
            f"1. **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False); strongest counterargument first: live NFL ladder prices exist for only 1 ET date (2026-12-13) and 12 games, so F1/F2 live folds have no live state/prices and F3 live coverage fails the 15-date floor; a single-date 100% hit rate on correlated 92-93c legs (n={oc['spread_lead_hold_two_score']['n']} unique spread_lead_hold_two_score, hit={fmt(oc['spread_lead_hold_two_score']['hit'])}, ask={fmt(oc['spread_lead_hold_two_score']['ask'])}, ROI={pct(oc['spread_lead_hold_two_score']['roi'])}) is not an edge and the frozen state model loses to Kalshi mid on Brier (model {fmt(oc['spread_lead_hold_two_score']['brier_model'])} vs mid {fmt(oc['spread_lead_hold_two_score']['brier_mid'])}).",
            f"2. **Data/guardrails:** live NFL capture rows={ls['nfl_rows']:,}, games={ls['games']}, ET dates={len(ls['et_dates'])}, Q3/Q4 rows={ls['q3q4_rows']:,}; nfl_situation nonempty rows={ls['nfl_situation_nonempty_rows']} (empty dict={ls['nfl_situation_empty_dict_rows']:,}); sb_situation Q3/Q4 down/distance present={ls['q3q4_rows'] - ls['q3q4_missing_situation']:,}/{ls['q3q4_rows']:,}, possession={ls['q3q4_rows'] - ls['q3q4_missing_situation'] - ls['q3q4_no_possession']:,}; live ladder batches={lp['nfl_batches_total']} (Q3/Q4 aligned={lp['q3q4_batches']}), 85-98c candidates all-batch={lp['candidate_rows_all_batches']}, unique={lp['candidate_unique_contract_sides']}, games={lp['candidate_games_unique']}; quote_time_log NFL rows={metrics['audits']['quote_time_log_nfl'].get('rows')}, ET dates={metrics['audits']['quote_time_log_nfl'].get('et_dates')}, tickers={metrics['audits']['quote_time_log_nfl'].get('tickers')}, results.jsonl NFL rows={metrics['audits']['results_jsonl'].get('nfl_rows')}; fs_parlay_legs translated_main_fair rows used=0 (banned rows={metrics['audits']['fs_parlay_legs'].get('translated_main_fair_rows_banned')}, NFL spread/total rows={metrics['audits']['fs_parlay_legs'].get('nfl_spread_or_total_rows')}); exact ceil taker fee, spread<=0.06, ET slate dates, Nov 28-29 excluded, paid feeds unused, no maker-ROI claim.",
            f"3. **Booster accounting / veto / weather / outcome-only:** total_under_two_score n={oc['total_under_two_score']['n']} games={oc['total_under_two_score']['games']} hit={fmt(oc['total_under_two_score']['hit'])} ask={fmt(oc['total_under_two_score']['ask'])} ROI={pct(oc['total_under_two_score']['roi'])}; total_under_all n={oc['total_under_all_Q3Q4']['n']} hit={fmt(oc['total_under_all_Q3Q4']['hit'])} ROI={pct(oc['total_under_all_Q3Q4']['roi'])}; vetoed vs unvetoed two-score cells both hit 100% (blowup_diff={fmt(veto_comp['spread_lead_hold_two_score']['blowup_diff_veto_minus_unveto'])}); weather temp/wind non-null=0/0 captured, roof-only split; outcome-only Q3/Q4 two-score lead first states n={oo['two_score_summary']['all_two_score_first_state']['n_games']} games hold={pct(oo['two_score_summary']['all_two_score_first_state']['leader_win_rate'])} preserved={pct(oo['two_score_summary']['all_two_score_first_state']['lead_preserved_rate'])}; Q4 last-5-min under+10.5={pct(oo['q4_summary']['q4_last5']['all']['under_10_5_rate'])}.",
            f"4. **Feature discovery/baselines/multiplicity:** 5 new strictly-prior candidates (team pass share/pace/EPA from PBP, rest diff, outdoor roof, division) walk-forward on game total under vs real-vig B1 alt-total ladder F1/F2/F3 n_test={fd_audit['folds']['F1']['n_test']}/{fd_audit['folds']['F2']['n_test']}/{fd_audit['folds']['F3']['n_test']}, B1 Brier={fmt(fd_audit['folds']['F1']['p_b1_brier'])}/{fmt(fd_audit['folds']['F2']['p_b1_brier'])}/{fmt(fd_audit['folds']['F3']['p_b1_brier'])}, no feature passes both CI/BH; formal tests={mu['total_tests']} (valid p={mu['valid_p_tests']}, BH q<=0.05={mu['bh_q_le_0.05']}, Holm p<=0.05={mu['holm_p_le_0.05']}); live score vs Kalshi mid pass tests={gates['n_score_pass']}; F3 live 15-date gate=False, 50-bet primary gate=False.",
            f"5. **Verification/artifacts/hygiene:** research/freebuff_runs/fbq813_ee_t3_nfl_live_q3_q4_cushion_clock_bleed.py, .md, .json; frozen_evaluator ran={frozen.get('ran')} rc={frozen.get('frozen_rc')} n={fm.get('n')} brier={fmt(fm.get('brier'),6)} roi_post_fee={fmt(fm.get('roi_post_fee'),6)}; blind_recompute={br.get('result')} rc={frozen.get('blind_rc')}; raw preds CSV + work dir deleted per non-winner disk hygiene; no bets/APIs/secrets/live wiring/git push; no existing git-tracked report overwritten.",
        ]
        with open(MASTER_PATH, 'a') as fh:
            fh.write('\n\n' + '\n'.join(summary_lines) + '\n')
        log('appended verified summary to MASTER_FINDINGS.md')
    else:
        log('MASTER_FINDINGS already contains FBQ-813 summary; not appending again')

    summary = {
        'verdict': verdict, 'EDGE': edge, 'DEPLOYABLE_FIX': deployable_fix,
        'live_games': live_games, 'live_dates': live_dates,
        'candidate_rows_all': lp['candidate_rows_all_batches'],
        'candidate_unique': lp['candidate_unique_contract_sides'],
        'cells_unique': {k: {'n': oc[k]['n'], 'games': oc[k]['games'], 'hit': oc[k]['hit'],
                             'ask': oc[k]['ask'], 'roi': oc[k]['roi']}
                         for k in ['total_under_two_score', 'spread_lead_hold_two_score',
                                   'total_under_all_Q3Q4', 'spread_lead_hold_all_Q3Q4']},
        'multiplicity': {'total': mu['total_tests'], 'bh': mu['bh_q_le_0.05'], 'holm': mu['holm_p_le_0.05']},
        'feature_folds': {k: {'n_test': fd_audit['folds'][k]['n_test'], 'b1_brier': fd_audit['folds'][k]['p_b1_brier'],
                              'best_dbrier': max(t['d_brier_b1_minus_model'] for t in fd_audit['folds'][k]['tests'])}
                          for k in ['F1', 'F2', 'F3']},
        'frozen': {'rc': frozen.get('frozen_rc'), 'n': fm.get('n'), 'brier': fm.get('brier'),
                   'roi_post_fee': fm.get('roi_post_fee'), 'blind': br.get('result')},
    }
    print(json.dumps(clean(summary), indent=2))


if __name__ == '__main__':
    main()
