#!/usr/bin/env python3
"""GB200-029 refill pass 2: NFL E_live_state — NEW variants + multi-season PBP validation
+ red-team of prior claims.

Read-only on all inputs (derived live captures + historical nflfastR PBP parquet).
Writes only inside this work dir and the lane report dir (report written separately).

Discovery: NFL live states (ET dates <= 2026-12-27) from live_states_preholdout.jsonl.
Holdout:   NFL live states (ET dates >= 2026-12-28) from research/live_game/capture/2026-12-28..30.jsonl.
PBP validation (independent historical): nflfastR play-by-play 2025 season (REG+POST)
and 2026 season games with date <= 2026-12-09 (before the live discovery window starts).
Holdout rows are NOT used for variant generation, eligibility or freezing.
"""
import json, os, math, glob, collections
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy.stats import binom, beta, norm

ET = ZoneInfo('America/New_York')
ROOT = '/workspace/master-betting'
HERE = os.path.dirname(os.path.abspath(__file__))
PRIOR_DIR = f'{ROOT}/research/freebuff_runs/gb200_029_nfl_e_live_state_work'
PRIOR1_DIR = f'{ROOT}/research/freebuff_runs/gb200_029_refill1_nfl_e_live_state_work'
LIVE_IN = f'{ROOT}/research/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
CAP_DIR = f'{ROOT}/research/live_game/capture'
SHARED_LEDGER = f'{ROOT}/research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl'
HOLDOUT_START = '2026-12-28'
RES = f'{HERE}/results'
os.makedirs(RES, exist_ok=True)
PBP_2025 = f'{ROOT}/research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet'
PBP_2026 = f'{ROOT}/research/freebuff_runs/00_FBQ-UNIFIED_UPTIME_AND_EFFICI_work/nfl_pbp_2026.parquet'
PBP_DATE_CUTOFF = '2026-12-09'
PBP_SEASON_START = '2026-09-09'


def parse_ts(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def et_date(start_utc):
    return parse_ts(start_utc).astimezone(ET).strftime('%Y-%m-%d')


# --------------------------------------------------------------------------
# Live state panel (discovery + holdout)
# --------------------------------------------------------------------------
def load_live_panel():
    finals = {}
    states_raw = []
    mism = 0

    def scan(fp, tag):
        nonlocal mism
        n = 0
        with open(fp) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                d = json.loads(line)
                if d.get('league') != 'nfl':
                    continue
                n += 1
                e = str(d['event_id'])
                hs, aw = d.get('home_score'), d.get('away_score')
                if d.get('is_final'):
                    if hs is not None and aw is not None and hs != aw:
                        finals[e] = (int(hs), int(aw))
                    continue
                if d.get('status') != 'in' or d.get('period') is None:
                    continue
                if hs is None or aw is None or d.get('sec_remaining') is None:
                    continue
                dd = dict(d)
                dd['event_id'] = e
                dd['file_tag'] = tag
                states_raw.append(dd)
        return n

    n1 = scan(LIVE_IN, 'pre')
    nh = 0
    for fn in sorted(glob.glob(f'{CAP_DIR}/2026-12-2[89].jsonl') + glob.glob(f'{CAP_DIR}/2026-12-30.jsonl')):
        nh += scan(fn, 'cap')
    print(f'[live] rows preholdout={n1} holdout_files={nh} finals={len(finals)} raw_states={len(states_raw)}')

    seen = set()
    rows = []
    for r in sorted(states_raw, key=lambda x: (x['event_id'], x['fetched_at'])):
        ed = et_date(r['start_utc'])
        if r.get('date') and r['date'] != ed:
            mism += 1
        key = (r['event_id'], int(r['period']), float(r['sec_remaining']),
               int(r['home_score']), int(r['away_score']))
        if key in seen:
            continue
        seen.add(key)
        r = dict(r)
        r['et_date'] = ed
        e = r['event_id']
        per = int(r['period'])
        sec = float(r['sec_remaining'])
        hs, aw = int(r['home_score']), int(r['away_score'])
        mh = hs - aw
        if e not in finals:
            y, fh, fa, fin = -1, -1, -1, ''
        else:
            fh, fa = finals[e]
            winner = 'home' if fh > fa else 'away'
            lead = 'home' if mh > 0 else ('away' if mh < 0 else None)
            y = -1 if lead is None else (1 if winner == lead else 0)
            fin = winner
        if per <= 4:
            pclock = max(0.0, sec - 900.0 * (4 - per))
            reg_clock = sec
        else:
            pclock = max(0.0, sec)
            reg_clock = 0.0
        rem_half = max(0.0, sec - 1800.0) if per <= 2 else 0.0
        wp = r.get('espn_wp_home')
        wp = None if wp is None else float(wp)
        if mh > 0:
            leader_wp, leader_home = wp, 1
        elif mh < 0:
            leader_wp, leader_home = ((1.0 - wp) if wp is not None else None), 0
        else:
            leader_wp, leader_home = None, -1
        rows.append(dict(
            event_id=e, et_date=ed, fetched_at=r['fetched_at'], t=parse_ts(r['fetched_at']),
            period=per, sec_remaining=sec, period_clock=pclock, reg_clock=reg_clock,
            rem_half=rem_half, home_score=hs, away_score=aw, margin_home=mh,
            abs_margin=abs(mh), lead_side=('home' if mh > 0 else ('away' if mh < 0 else '')),
            y=y, final_winner=fin, final_home=fh, final_away=fa,
            is_holdout=1 if ed >= HOLDOUT_START else 0,
            leader_home=leader_home, total=hs + aw,
            leader_wp=(np.nan if leader_wp is None else leader_wp),
            home_abbr=r.get('home_abbr') or '', away_abbr=r.get('away_abbr') or '',
            start_utc=r['start_utc'],
        ))
    df = pd.DataFrame(rows).sort_values(['event_id', 't']).reset_index(drop=True)
    print(f'[live] dedup states={len(df)} events={df.event_id.nunique()} '
          f'dates={sorted(df.et_date.unique())} date_mismatches={mism}')
    for h, g in df.groupby('is_holdout'):
        print(f'[live] holdout={h} dates={sorted(g.et_date.unique())} '
              f'events={g.event_id.nunique()} states={len(g)} non_tied={int((g.abs_margin>0).sum())}')
    return df


# --------------------------------------------------------------------------
# Historical PBP validation panel
# --------------------------------------------------------------------------
def load_pbp_panel():
    cols = ['game_id', 'game_date', 'season', 'week', 'season_type', 'qtr',
            'game_seconds_remaining', 'quarter_seconds_remaining',
            'total_home_score', 'total_away_score', 'home_score', 'away_score',
            'result', 'home_wp', 'play_id', 'home_team', 'away_team', 'posteam',
            'play_type', 'home_timeouts_remaining', 'away_timeouts_remaining']
    a = pd.read_parquet(PBP_2025, columns=cols)
    b = pd.read_parquet(PBP_2026, columns=cols)
    b = b[b['game_date'].astype(str) <= PBP_DATE_CUTOFF].copy()
    df = pd.concat([a, b], ignore_index=True)
    print(f'[pbp] raw rows 2025={len(a)} 2026_pre={len(b)} total={len(df)} '
          f'games={df.game_id.nunique()}')
    df = df[df['qtr'].notna() & df['game_seconds_remaining'].notna() &
            df['total_home_score'].notna() & df['total_away_score'].notna()].copy()
    df['qtr'] = df['qtr'].astype(int)
    df = df[df['qtr'].between(1, 5)].copy()
    df = df.sort_values(['game_id', 'play_id']).reset_index(drop=True)

    # final scores and decisive check per game
    gfin = df.groupby('game_id').agg(fh=('home_score', 'last'), fa=('away_score', 'last'),
                                     gdate=('game_date', 'first'),
                                     season=('season', 'first'),
                                     stype=('season_type', 'first')).reset_index()
    ties = gfin[gfin.fh == gfin.fa].game_id.tolist()
    gfin = gfin[gfin.fh != gfin.fa].copy()
    df = df[df['game_id'].isin(set(gfin.game_id))].copy()
    final_map = {r.game_id: (int(r.fh), int(r.fa)) for r in gfin.itertuples()}
    meta_map = {r.game_id: (str(r.gdate), int(r.season), str(r.stype)) for r in gfin.itertuples()}
    print(f'[pbp] decisive games={len(gfin)} ties_excluded={len(ties)} '
          f'(2025={int((gfin.season==2025).sum())} 2026_pre={int((gfin.season==2026).sum())})')

    # dedupe states per game: (game, qtr, sec_remaining, home_score, away_score)
    df['home_score'] = df['total_home_score'].astype(int)
    df['away_score'] = df['total_away_score'].astype(int)
    df = df.drop_duplicates(subset=['game_id', 'qtr', 'game_seconds_remaining',
                                    'home_score', 'away_score'], keep='first').copy()
    df = df.sort_values(['game_id', 'qtr', 'game_seconds_remaining', 'play_id'],
                        ascending=[True, True, False, True]).reset_index(drop=True)
    # NOTE: within a quarter, game_seconds_remaining decreases with time, so descending
    # clock is chronological. Play_id tiebreak.
    print(f'[pbp] dedup states={len(df)} games={df.game_id.nunique()}')

    # build arrays
    game_ids = df['game_id'].values
    qtr = df['qtr'].values.astype(int)
    sec = df['game_seconds_remaining'].values.astype(float)
    qsec = df['quarter_seconds_remaining'].values.astype(float)
    hs = df['home_score'].values.astype(int)
    aw = df['away_score'].values.astype(int)
    mh = hs - aw
    abs_m = np.abs(mh)
    y = np.zeros(len(df), dtype=int)
    final_home = np.zeros(len(df), dtype=int)
    final_away = np.zeros(len(df), dtype=int)
    et_dates = np.empty(len(df), dtype=object)
    season = np.zeros(len(df), dtype=int)
    stype = np.empty(len(df), dtype=object)
    fold = np.zeros(len(df), dtype=int)
    for g, idx in pd.Series(np.arange(len(df))).groupby(game_ids):
        idx = idx.values
        fh, fa = final_map[g]
        gd, sn, st = meta_map[g]
        lead = np.sign(mh[idx])
        winner = 1 if fh > fa else -1
        y[idx] = np.where(lead == 0, -1, (lead == winner).astype(int))
        final_home[idx] = fh
        final_away[idx] = fa
        et_dates[idx] = gd
        season[idx] = sn
        stype[idx] = st
        if sn == 2025 and st == 'POST':
            fold[idx] = 3
        elif sn == 2025:
            fold[idx] = 1
        else:
            fold[idx] = 2
    pclock = np.where(qtr <= 4, np.maximum(0.0, sec - 900.0 * (4 - qtr)), np.maximum(0.0, sec))
    reg_clock = np.where(qtr <= 4, sec, 0.0)
    rem_half = np.where(qtr <= 2, np.maximum(0.0, sec - 1800.0), 0.0)
    wp_home = df['home_wp'].values.astype(float)
    leader_wp = np.where(mh > 0, wp_home, np.where(mh < 0, 1.0 - wp_home, np.nan))
    leader_home = np.where(mh > 0, 1, np.where(mh < 0, 0, -1))
    out = pd.DataFrame(dict(
        event_id=game_ids, game_id=game_ids, et_date=et_dates, period=qtr,
        sec_remaining=sec, quarter_sec=qsec, period_clock=pclock, reg_clock=reg_clock,
        rem_half=rem_half, home_score=hs, away_score=aw, margin_home=mh,
        abs_margin=abs_m, lead_side=np.where(mh > 0, 'home', np.where(mh < 0, 'away', '')),
        y=y, final_winner=np.where(final_home > final_away, 'home', 'away'),
        final_home=final_home, final_away=final_away, leader_home=leader_home,
        total=hs + aw, leader_wp=leader_wp, season=season, season_type=stype,
        fold_code=fold, play_id=df['play_id'].values,
        home_timeouts=df['home_timeouts_remaining'].values,
        away_timeouts=df['away_timeouts_remaining'].values,
        is_holdout=0, is_pbp=1,
    ))
    return out


# --------------------------------------------------------------------------
# Shared feature builder (works for live and PBP panels)
# --------------------------------------------------------------------------
def add_game_features(df, is_pbp=False):
    """Adds game-clock derived features + next-snapshot confirmation flags.
    Time axis: game-elapsed seconds.
      regulation: elapsed = 3600 - sec_remaining
      OT:         elapsed = 3600 + (ot_start_sec - sec_remaining)
    For live snapshots, sec_remaining in OT is the OT clock (<= 600 or 900).
    """
    n = len(df)
    df = df.sort_values(['event_id', 'period', 'sec_remaining'],
                        ascending=[True, True, False]).reset_index(drop=True)
    # stable chronological order: use existing order within same (period, sec)
    if 't' in df.columns:
        df['_ord'] = np.arange(n)
        df = df.sort_values(['event_id', 't']).reset_index(drop=True)
    else:
        df['_ord'] = np.arange(n)
        df = df.sort_values(['event_id', 'period', 'sec_remaining', '_ord'],
                            ascending=[True, True, False, True]).reset_index(drop=True)
    n = len(df)
    feats = {k: np.full(n, np.nan) for k in [
        'lead_fallen', 'lead_age_s', 'recent_delta_60', 'recent_delta_120',
        'recent_delta_180', 'recent_delta_300',
        'trail_drought', 'wire_to_wire', 'lead_changes',
        'conf_prev1', 'conf_prev2',
        'leader_score', 'trailing_score', 'elapsed_s']}
    for g, idx in df.groupby('event_id', sort=False).groups.items():
        idx = np.asarray(list(idx))
        sub = df.loc[idx]
        per = sub['period'].values.astype(int)
        sec = sub['sec_remaining'].values.astype(float)
        hs = sub['home_score'].values.astype(int)
        aw = sub['away_score'].values.astype(int)
        mh = hs - aw
        am = np.abs(mh)
        lead = np.sign(mh)
        fh = int(sub['final_home'].iloc[0])
        fa = int(sub['final_away'].iloc[0])
        final_lead = 1 if fh > fa else (-1 if fh < fa else 0)
        final_margin = abs(fh - fa)
        # elapsed game seconds
        elapsed = np.zeros(len(idx))
        reg_mask = per <= 4
        elapsed[reg_mask] = 3600.0 - np.clip(sec[reg_mask], 0, 3600)
        ot_mask = ~reg_mask
        if ot_mask.any():
            ot_start = max(600.0, float(np.max(sec[ot_mask])))
            elapsed[ot_mask] = 3600.0 + (ot_start - sec[ot_mask])
        # ensure monotonic non-decreasing by order position
        elapsed = np.maximum.accumulate(elapsed)
        feats['elapsed_s'][idx] = elapsed
        # peak / lead fallen
        run_peak = np.maximum.accumulate(am)
        feats['lead_fallen'][idx] = run_peak - am
        # lead age (since current leader side first led continuously)
        age = np.zeros(len(idx))
        cur_side = 0
        lead_start_el = 0.0
        for i in range(len(idx)):
            s = int(lead[i])
            if s != cur_side:
                cur_side = s
                lead_start_el = elapsed[i]
            age[i] = elapsed[i] - lead_start_el if s != 0 else 0.0
        feats['lead_age_s'][idx] = age
        # recent margin delta over 60/120/180/300 s horizon (signed from leader perspective)
        for hor, key in ((60, 'recent_delta_60'), (120, 'recent_delta_120'),
                         (180, 'recent_delta_180'), (300, 'recent_delta_300')):
            arr = np.zeros(len(idx))
            j = 0
            for i in range(len(idx)):
                while j + 1 < i and elapsed[j + 1] <= elapsed[i] - hor:
                    j += 1
                ref = mh[j]
                s = int(lead[i])
                arr[i] = s * (mh[i] - ref) if s != 0 else np.nan
            feats[key][idx] = arr
        # trailing-team scoring drought (game-elapsed seconds since trailing side last scored)
        last_score = {'home': None, 'away': None}
        drought = np.zeros(len(idx))
        for i in range(len(idx)):
            if i > 0:
                if hs[i] > hs[i - 1]:
                    last_score['home'] = elapsed[i]
                if aw[i] > aw[i - 1]:
                    last_score['away'] = elapsed[i]
            s = int(lead[i])
            if s == 0:
                drought[i] = np.nan
            else:
                trail = 'away' if s > 0 else 'home'
                ls = last_score[trail]
                drought[i] = elapsed[i] - (ls if ls is not None else 0.0)
        feats['trail_drought'][idx] = drought
        # wire-to-wire: other side has never led at any state so far
        led_home = False
        led_away = False
        wire = np.zeros(len(idx))
        n_changes = 0
        prev_s = 0
        changes = np.zeros(len(idx))
        for i in range(len(idx)):
            s = int(lead[i])
            if s > 0:
                led_home = True
            elif s < 0:
                led_away = True
            if s != 0:
                wire[i] = 1.0 if ((s > 0 and not led_away) or (s < 0 and not led_home)) else 0.0
            else:
                wire[i] = 0.0
            if s != 0 and prev_s != 0 and s != prev_s:
                n_changes += 1
            if s != 0:
                prev_s = s
            changes[i] = n_changes
        feats['wire_to_wire'][idx] = wire
        feats['lead_changes'][idx] = changes
        # leader / trailing score
        feats['leader_score'][idx] = np.where(mh > 0, hs, np.where(mh < 0, aw, hs))
        feats['trailing_score'][idx] = np.where(mh > 0, aw, np.where(mh < 0, hs, aw))
        # CAUSAL confirmation flags: only past states (no look-ahead).
        # prev1: latest state at least 30 s earlier had the same leader (margin>=1).
        # prev2: same at least 30 s and at least 60 s earlier.
        n_i = len(idx)
        prev1 = np.zeros(n_i, dtype=bool)
        prev2 = np.zeros(n_i, dtype=bool)
        for i in range(n_i):
            s = int(lead[i])
            if s == 0:
                continue
            p1 = int(np.searchsorted(elapsed, elapsed[i] - 30.0, side='right')) - 1
            p2 = int(np.searchsorted(elapsed, elapsed[i] - 60.0, side='right')) - 1
            ok1 = (p1 >= 0 and p1 < i and int(lead[p1]) == s and am[p1] >= 1)
            ok2 = (p2 >= 0 and p2 < i and int(lead[p2]) == s and am[p2] >= 1)
            prev1[i] = ok1
            prev2[i] = bool(ok1 and ok2)
        feats['conf_prev1'][idx] = prev1.astype(float)
        feats['conf_prev2'][idx] = prev2.astype(float)
    for k, v in feats.items():
        df[k] = v
    return df


def make_arrays(df):
    # preserve the chronological order of df (first-entry game hit relies on it)
    d = df[df['y'] >= 0].copy().reset_index(drop=True)
    ev_code, ev_uniques = pd.factorize(d['event_id'], sort=True)
    dates_sorted = sorted(d['et_date'].unique())
    date_map = {x: i for i, x in enumerate(dates_sorted)}
    date_code = d['et_date'].map(date_map).values.astype(int)
    fold_code = np.where(d['et_date'] <= '2026-12-14', 1,
                         np.where(d['et_date'] <= '2026-12-26', 2, 3))
    A = dict(
        n=len(d), event_code=ev_code, dates_sorted=dates_sorted, date_code=date_code,
        fold_code=fold_code.astype(int),
        period=d['period'].values.astype(int),
        sec_remaining=d['sec_remaining'].values.astype(float),
        period_clock=d['period_clock'].values.astype(float),
        reg_clock=d['reg_clock'].values.astype(float),
        rem_half=d['rem_half'].values.astype(float),
        abs_margin=d['abs_margin'].values.astype(float),
        lead_fallen=d['lead_fallen'].values.astype(float),
        lead_age_s=d['lead_age_s'].values.astype(float),
        recent_delta_60=d['recent_delta_60'].values.astype(float),
        recent_delta_120=d['recent_delta_120'].values.astype(float),
        recent_delta_180=d['recent_delta_180'].values.astype(float),
        recent_delta_300=d['recent_delta_300'].values.astype(float),
        trail_drought=d['trail_drought'].values.astype(float),
        wire_to_wire=d['wire_to_wire'].values.astype(float),
        lead_changes=d['lead_changes'].values.astype(float),
        conf_prev1=d['conf_prev1'].values.astype(float),
        conf_prev2=d['conf_prev2'].values.astype(float),
        leader_score=d['leader_score'].values.astype(float),
        trailing_score=d['trailing_score'].values.astype(float),
        leader_home=d['leader_home'].values.astype(int),
        total=d['total'].values.astype(float),
        leader_wp=d['leader_wp'].values.astype(float),
        y=d['y'].values.astype(int),
        et_date=d['et_date'].values,
        fetched_at=(d['fetched_at'].values if 'fetched_at' in d.columns else d['event_id'].values),
        event_id=d['event_id'].values,
        home_score=d['home_score'].values.astype(int),
        away_score=d['away_score'].values.astype(int),
        final_home=d['final_home'].values.astype(int),
        final_away=d['final_away'].values.astype(int),
        el=d['elapsed_s'].values.astype(float),
    )
    if 'is_pbp' in d.columns:
        A['is_pbp'] = 1
        A['season'] = d['season'].values.astype(int)
        A['season_type'] = d['season_type'].values.astype(object)
        A['pbp_fold'] = d['fold_code'].values.astype(int)
        # PBP folds: 1=2025_REG, 2=2026_PRE, 3=2025_POST
        A['pbp_fold_code'] = d['fold_code'].values.astype(int)
        A['period_clock'] = d['period_clock'].values.astype(float)
    return A


# --------------------------------------------------------------------------
# Mask + evaluation helpers
# --------------------------------------------------------------------------
def scope_mask(A, scope):
    if scope == 'ALL':
        return np.ones(A['n'], dtype=bool), None
    if scope == 'Q1':
        return A['period'] == 1, A['period_clock']
    if scope == 'Q2':
        return A['period'] == 2, A['period_clock']
    if scope == 'Q3':
        return A['period'] == 3, A['period_clock']
    if scope == 'Q4':
        return A['period'] == 4, A['period_clock']
    if scope == 'Q4_OT':
        return A['period'] >= 4, A['period_clock']
    if scope == 'H1':
        return A['period'] <= 2, A['rem_half']
    if scope == 'H2':
        return A['period'] >= 3, A['reg_clock']
    raise ValueError(scope)


def mask_for_prior(spec, A):
    base, clock = scope_mask(A, spec['scope'])
    base = base & (A['abs_margin'] >= 1)
    kind = spec.get('kind')
    if kind is None:
        # refill0 frozen/grid style: scope, margin_min, clock_col, sec_max
        M = int(spec['margin_min'])
        if spec['scope'] == 'GAME':
            return A['abs_margin'] >= M
        ccol = spec.get('clock_col', 'period_clock')
        sec_max = spec.get('sec_max')
        clock_arr = A['period_clock'] if ccol == 'period_clock' else (
            A['reg_clock'] if ccol == 'reg_clock' else A['rem_half'])
        clock_ok = np.ones(A['n'], bool) if sec_max is None else (clock_arr <= float(sec_max))
        return base & (A['abs_margin'] >= M) & clock_ok
    if kind == 'margin_band':
        return base & (A['abs_margin'] >= spec['lo']) & (A['abs_margin'] <= spec['hi']) & (clock <= spec['T'])
    if kind == 'early_clock':
        return base & (A['abs_margin'] >= spec['M']) & (clock >= spec['T'])
    if kind == 'lead_dynamics':
        m = base & (A['abs_margin'] >= spec['M']) & (clock <= spec['T'])
        x = A[spec['gate_col']]; ok = np.isfinite(x); op = spec['gate_op']; val = spec['gate_val']
        g = ok & ((x == val) if op == 'eq' else ((x <= val) if op == 'le' else (x >= val)))
        return m & g
    if kind == 'exact_margin':
        return base & (A['abs_margin'] == spec['M']) & (clock <= spec['T'])
    if kind == 'context':
        m = base & (A['abs_margin'] >= spec['M']) & (clock <= spec['T'])
        g = spec['gate']
        if g == 'leader_home':
            m = m & (A['leader_home'] == 1)
        elif g == 'leader_away':
            m = m & (A['leader_home'] == 0)
        elif g == 'total<=44':
            m = m & (A['total'] <= 44)
        elif g == 'total>=45':
            m = m & (A['total'] >= 45)
        elif g == 'total<=38':
            m = m & (A['total'] <= 38)
        elif g == 'total>=51':
            m = m & (A['total'] >= 51)
        return m
    if kind == 'espn_wp':
        return base & np.isfinite(A['leader_wp']) & (A['leader_wp'] >= spec['thr'])
    if kind == 'negctrl':
        return base & (A['abs_margin'] >= spec['M']) & (clock >= spec['T'])
    raise ValueError(kind)


def mask_for_r2(spec, A):
    base, clock = scope_mask(A, spec['scope'])
    base = base & (A['abs_margin'] >= 1)
    kind = spec['kind']
    if kind == 'confirm':
        m = base & (A['abs_margin'] >= spec['M']) & (clock <= spec['T'])
        g = spec['gate']
        if g == 'prev1':
            return m & (A['conf_prev1'] >= 1)
        if g == 'prev2':
            return m & (A['conf_prev2'] >= 1)
        if g == 'nono60':
            return m & np.isfinite(A['recent_delta_60']) & (A['recent_delta_60'] >= 0)
        if g == 'nono120':
            return m & np.isfinite(A['recent_delta_120']) & (A['recent_delta_120'] >= 0)
        if g == 'grew60':
            return m & np.isfinite(A['recent_delta_60']) & (A['recent_delta_60'] >= 1)
        raise ValueError(g)
    if kind == 'safety':
        rem_min = np.maximum(clock / 60.0, 0.0)
        score = A['abs_margin'] - spec['k'] * rem_min
        return base & (score >= spec['S'])
    if kind == 'rate':
        rem_min = np.maximum(clock / 60.0, 0.5)
        rate = A['abs_margin'] / rem_min
        return base & (rate >= spec['r'])
    if kind == 'drought':
        m = base & (A['abs_margin'] >= spec['M']) & (clock <= spec['T'])
        g = spec['gate']
        if g.startswith('drought_ge_'):
            x = spec['X']
            return m & np.isfinite(A['trail_drought']) & (A['trail_drought'] >= x)
        if g.startswith('grew_'):
            k = 'recent_delta_300' if g.endswith('300') else 'recent_delta_180'
            return m & np.isfinite(A[k]) & (A[k] >= spec['X'])
        raise ValueError(g)
    if kind == 'history':
        m = base & (A['abs_margin'] >= spec['M']) & (clock <= spec['T'])
        g = spec['gate']
        if g.startswith('held_ge_'):
            return m & (A['lead_age_s'] >= spec['X'])
        if g == 'wire':
            return m & (A['wire_to_wire'] >= 1)
        if g == 'no_changes':
            return m & (A['lead_changes'] <= 0)
        raise ValueError(g)
    if kind == 'wp_combo':
        return (base & np.isfinite(A['leader_wp']) & (A['leader_wp'] >= spec['w'])
                & (A['abs_margin'] >= spec['M']) & (clock <= spec['T']))
    if kind == 'score_context':
        m = base & (A['abs_margin'] >= spec['M']) & (clock <= spec['T'])
        g = spec['gate']
        if g == 'trail_score_le':
            return m & (A['trailing_score'] <= spec['X'])
        if g == 'lead_score_ge':
            return m & (A['leader_score'] >= spec['X'])
        raise ValueError(g)
    if kind == 'clock_window':
        return base & (A['abs_margin'] >= spec['M']) & (clock >= spec['Tlo']) & (clock <= spec['Thi'])
    if kind == 'negctrl':
        m = base & (A['abs_margin'] >= spec['M']) & (clock >= spec['T'])
        if spec.get('confirm'):
            m = m & (A['conf_prev1'] >= 1)
        return m
    raise ValueError(kind)


def p_binom(n, h, p0):
    if n <= 0 or h <= 0:
        return 1.0
    return float(binom.sf(h - 1, n, p0))


def eval_mask(mask, A, use_pbp_folds=False):
    idx = np.flatnonzero(mask)
    n = len(idx)
    if n == 0:
        return None
    y = A['y'][idx]
    hits = int(y.sum())
    hit = hits / n
    ev = A['event_code'][idx]
    _, first_pos = np.unique(ev, return_index=True)
    fi = idx[np.sort(first_pos)]
    gy = A['y'][fi]
    games = len(fi)
    ghits = int(gy.sum())
    ghit = ghits / games
    dts = A['date_code'][fi]
    udates = np.unique(dts)
    dates = len(udates)
    d_allwon = 0
    for dd in udates:
        if bool((gy[dts == dd] == 1).all()):
            d_allwon += 1
    date_rates = np.array([float(gy[dts == dd].mean()) for dd in udates])
    mean_date_rate = float(date_rates.mean()) if dates else 0.0

    def p_date(p0):
        if dates < 2 or mean_date_rate <= p0:
            return 1.0
        se = math.sqrt(p0 * (1.0 - p0) / dates)
        return float(1.0 - norm.cdf((mean_date_rate - p0) / se))

    folds = {}
    fcode = A['pbp_fold_code'] if use_pbp_folds else A['fold_code']
    flabels = (['2025_REG', '2026_PRE', '2025_POST'] if use_pbp_folds else ['F1', 'F2', 'F3'])
    for j, lbl in enumerate(flabels, start=1):
        fm = idx[fcode[idx] == j]
        fg = fi[fcode[fi] == j]
        folds[lbl] = dict(
            n=int(len(fm)), games=int(len(fg)),
            hit=(round(float(A['y'][fm].mean()), 6) if len(fm) else None),
            game_hit=(round(float(A['y'][fg].mean()), 6) if len(fg) else None),
        )
    p097 = max(p_binom(n, hits, 0.97), p_binom(games, ghits, 0.97), p_date(0.97))
    p080 = max(p_binom(n, hits, 0.80), p_binom(games, ghits, 0.80), p_date(0.80))
    return dict(n=int(n), hits=hits, hit=round(float(hit), 6),
                games=int(games), game_hits=ghits, game_hit=round(float(ghit), 6),
                dates=int(dates), date_allwon=int(d_allwon),
                p097=p097, p080=p080, folds=folds, idx=idx)


def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order] * m / np.arange(1, m + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.minimum(1.0, ranked)
    return q


# --------------------------------------------------------------------------
# New variant grid (refill pass 2; no duplicates with prior passes)
# --------------------------------------------------------------------------
def generate_new_variants():
    V = []

    def add(family, rule, spec):
        spec = dict(spec); spec['family'] = family; spec['rule'] = rule
        V.append(spec)

    # A. causal confirmation (past-only: prior ~30-60s snapshot, recent 60/120s margin trend)
    CL = {
        'Q3': [60, 180, 300],
        'Q4': [60, 120, 180, 300, 420, 600],
        'Q4_OT': [60, 120, 180, 300, 420, 600],
        'H2': [120, 300, 600, 900, 1200],
    }
    for scope, clocks in CL.items():
        ccol = 'reg_clock' if scope == 'H2' else 'period_clock'
        for M in [3, 5, 7, 8, 10, 11]:
            for T in clocks:
                for gate in ['prev1', 'prev2', 'nono60', 'nono120', 'grew60']:
                    add('confirm', f'{scope}|margin>={M}|{ccol}<={T}|conf_{gate}',
                        dict(kind='confirm', scope=scope, M=M, T=T, gate=gate))

    # B. safety margin / required scoring rate
    for scope in ['Q4', 'Q4_OT', 'H2']:
        ccol = 'reg_clock' if scope == 'H2' else 'period_clock'
        for k in [0.5, 0.75, 1.0, 1.5, 2.0]:
            for S in [0, 2, 4, 6, 8, 10]:
                add('safety', f'{scope}|margin-{k}*rem_min>={S}',
                    dict(kind='safety', scope=scope, k=k, S=S))
        for r in [1.0, 2.0, 3.0, 4.0, 5.0, 7.0, 10.0]:
            add('rate', f'{scope}|margin/rem_min>={r}',
                dict(kind='rate', scope=scope, r=r))

    # C. trailing-team scoring drought / recent lead growth
    for scope, Ts in [('Q4', [120, 180, 300, 600]), ('H2', [120, 300, 600, 900])]:
        ccol = 'reg_clock' if scope == 'H2' else 'period_clock'
        for M in [1, 3, 5, 7, 8, 10]:
            for T in Ts:
                for X in [120, 300, 600]:
                    add('drought', f'{scope}|margin>={M}|{ccol}<={T}|drought>={X}',
                        dict(kind='drought', scope=scope, M=M, T=T,
                             gate=f'drought_ge_{X}', X=X))
                for X in [3, 7]:
                    add('drought', f'{scope}|margin>={M}|{ccol}<={T}|grew300>={X}',
                        dict(kind='drought', scope=scope, M=M, T=T,
                             gate=f'grew_300_{X}', X=X))

    # D. lead history (extended age thresholds, wire-to-wire, no lead changes)
    for scope, Ts in [('Q4', [120, 300, 600, 900]), ('H2', [300, 600, 900, 1200])]:
        ccol = 'reg_clock' if scope == 'H2' else 'period_clock'
        for M in [3, 5, 7, 8, 10]:
            for T in Ts:
                for X in [600, 900, 1200]:
                    add('history', f'{scope}|margin>={M}|{ccol}<={T}|held>={X}',
                        dict(kind='history', scope=scope, M=M, T=T,
                             gate=f'held_ge_{X}', X=X))
                add('history', f'{scope}|margin>={M}|{ccol}<={T}|wire',
                    dict(kind='history', scope=scope, M=M, T=T, gate='wire'))
                add('history', f'{scope}|margin>={M}|{ccol}<={T}|no_changes',
                    dict(kind='history', scope=scope, M=M, T=T, gate='no_changes'))

    # E. ESPN WP x margin/clock composites
    for scope, Ts in [('Q4', [120, 300, 600]), ('H2', [300, 600, 900])]:
        ccol = 'reg_clock' if scope == 'H2' else 'period_clock'
        for w in [0.90, 0.95, 0.97, 0.98, 0.99]:
            for M in [3, 5, 7]:
                for T in Ts:
                    add('wp_combo', f'{scope}|leader_wp>={w}|margin>={M}|{ccol}<={T}',
                        dict(kind='wp_combo', scope=scope, w=w, M=M, T=T))

    # F. score context (trailing/leader score)
    for scope, Ts in [('Q4', [120, 300]), ('H2', [300, 600])]:
        ccol = 'reg_clock' if scope == 'H2' else 'period_clock'
        for M in [5, 7]:
            for T in Ts:
                for X in [7, 10, 14]:
                    add('score_context', f'{scope}|margin>={M}|{ccol}<={T}|trail_score<={X}',
                        dict(kind='score_context', scope=scope, M=M, T=T,
                             gate='trail_score_le', X=X))
                for X in [21, 28]:
                    add('score_context', f'{scope}|margin>={M}|{ccol}<={T}|lead_score>={X}',
                        dict(kind='score_context', scope=scope, M=M, T=T,
                             gate='lead_score_ge', X=X))

    # G. clock windows inside Q4/OT
    for M in [7, 8, 9, 10, 11]:
        for Tlo, Thi in [(0, 120), (120, 300), (300, 600), (600, 900), (0, 240), (240, 600)]:
            add('clock_window', f'Q4_OT|margin>={M}|period_clock[{Tlo},{Thi}]',
                dict(kind='clock_window', scope='Q4_OT', M=M, Tlo=Tlo, Thi=Thi))

    # H. new negative controls (early-quarter leads with confirmation / Q3 early)
    for scope in ['Q1', 'Q2']:
        for M in [8, 11]:
            for T in [300, 600]:
                add('negctrl', f'{scope}|margin>={M}|period_clock>={T}|conf_prev1',
                    dict(kind='negctrl', scope=scope, M=M, T=T, confirm=True))
    for M in [10, 14]:
        add('negctrl', f'Q3|margin>={M}|period_clock>=600',
            dict(kind='negctrl', scope='Q3', M=M, T=600, confirm=False))
    return V


def folds_ok(row, target):
    if target == 'near97':
        for f in ('F1', 'F2', 'F3'):
            fd = row['folds'][f]
            if fd['n'] >= 10 and fd['hit'] is not None and fd['hit'] < 0.95:
                return False
            if fd['games'] >= 5 and fd['game_hit'] is not None and fd['game_hit'] < 0.90:
                return False
        return True
    for f in ('F1', 'F2', 'F3'):
        fd = row['folds'][f]
        if fd['n'] >= 10 and fd['hit'] is not None and fd['hit'] < 0.80:
            return False
        if fd['games'] >= 5 and fd['game_hit'] is not None and fd['game_hit'] < 0.70:
            return False
    return True


def wilson_lb(k, n, z=1.645):
    if n == 0:
        return None
    p = k / n
    den = 1 + z * z / n
    center = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (center - margin) / den)


def cp_lb(k, n, alpha=0.05):
    if n == 0 or k == 0:
        return 0.0
    if k == n:
        return alpha ** (1.0 / n)
    return float(beta.ppf(alpha, k, n - k + 1))


def verdict_for(target, h):
    games = h['games']
    gh = h['game_hit']
    hit = h['hit']
    if target == 'negctrl':
        if games >= 1 and (gh is None or gh < 0.90):
            return 'NOT CONFIRMED'
        return 'INCONCLUSIVE'
    if games >= 5:
        if target == 'near97':
            return 'CONFIRMED' if (hit is not None and gh is not None and hit >= 0.97 and gh >= 0.97) else 'NOT CONFIRMED'
        return 'CONFIRMED' if (hit is not None and gh is not None and hit >= 0.80 and gh >= 0.80) else 'NOT CONFIRMED'
    if games >= 1:
        if target == 'near97' and (gh is None or gh < 0.90):
            return 'NOT CONFIRMED'
        if target == 'band80' and (gh is None or gh < 0.70):
            return 'NOT CONFIRMED'
        return 'INCONCLUSIVE'
    return 'INCONCLUSIVE'


def pbp_validate(mask, Ap, target):
    ev = eval_mask(mask, Ap, use_pbp_folds=True)
    if ev is None:
        return dict(n=0, hits=0, hit=None, games=0, game_hits=0, game_hit=None,
                    folds={}, losses=[])
    idx = ev.pop('idx')
    # loss games: game-entry states where y==0, plus any state losses
    ev_all = Ap['event_code'][idx]
    y_all = Ap['y'][idx]
    loss_games = []
    seen = set()
    for e_i, y_i, row_i in zip(ev_all, y_all, idx):
        if y_i == 0 and e_i not in seen:
            seen.add(e_i)
            loss_games.append(dict(
                event_id=str(Ap['event_id'][row_i]),
                date=str(Ap['et_date'][row_i]),
                period=int(Ap['period'][row_i]),
                sec_remaining=float(Ap['sec_remaining'][row_i]),
                period_clock=float(Ap['period_clock'][row_i]),
                margin=float(Ap['abs_margin'][row_i]),
                final=f"{int(Ap['final_home'][row_i])}-{int(Ap['final_away'][row_i])}",
                n_states_this_game=int((ev_all == e_i).sum()),
            ))
    ev['losses'] = loss_games[:10]
    ev['n_loss_games'] = len(loss_games)
    # lower bound on game-level hit
    ev['cp95_game_lb'] = cp_lb(ev['game_hits'], ev['games'])
    ev['cp95_state_lb'] = cp_lb(ev['hits'], ev['n'])
    bar = 0.97 if target == 'near97' else (0.80 if target == 'band80' else None)
    if bar is None:
        ev['pbp_rep'] = 'n/a'
    else:
        seg_ok = True
        for k, fd in ev['folds'].items():
            if fd['games'] >= 5 and fd['game_hit'] is not None and fd['game_hit'] < bar:
                seg_ok = False
        ok = (ev['games'] >= 20 and ev['hit'] is not None and ev['hit'] >= bar
              and ev['game_hit'] >= bar and seg_ok)
        ev['pbp_rep'] = bool(ok)
    return ev


def pbp_overlap_qa(A):
    """Pipeline QA only (NOT validation): PBP-derived states on 2026-12-10..27
    discovery dates vs live discovery panel for 3 simple margin/clock rules."""
    cols = ['game_id', 'game_date', 'season', 'qtr', 'game_seconds_remaining',
            'total_home_score', 'total_away_score', 'home_score', 'away_score', 'play_id']
    b = pd.read_parquet(PBP_2026, columns=cols)
    b = b[(b['game_date'].astype(str) >= '2026-12-10') & (b['game_date'].astype(str) <= '2026-12-27')]
    b = b[b['qtr'].notna() & b['game_seconds_remaining'].notna() &
          b['total_home_score'].notna() & b['total_away_score'].notna()].copy()
    b['qtr'] = b['qtr'].astype(int)
    b = b[b['qtr'].between(1, 5)]
    gin = b.groupby('game_id').agg(fh=('home_score', 'last'), fa=('away_score', 'last'),
                                   gdate=('game_date', 'first')).reset_index()
    ties = gin[gin.fh == gin.fa].game_id.tolist()
    gin = gin[gin.fh != gin.fa]
    b = b[b['game_id'].isin(set(gin.game_id))].copy()
    fmap = {r.game_id: (int(r.fh), int(r.fa)) for r in gin.itertuples()}
    b['home_score'] = b['total_home_score'].astype(int)
    b['away_score'] = b['total_away_score'].astype(int)
    b = b.drop_duplicates(subset=['game_id', 'qtr', 'game_seconds_remaining',
                                  'home_score', 'away_score'], keep='first')
    b = b.sort_values(['game_id', 'qtr', 'game_seconds_remaining', 'play_id'],
                      ascending=[True, True, False, True]).reset_index(drop=True)
    per = b['qtr'].values.astype(int)
    sec = b['game_seconds_remaining'].values.astype(float)
    hs = b['home_score'].values.astype(int)
    aw = b['away_score'].values.astype(int)
    mh = hs - aw
    pclock = np.where(per <= 4, np.maximum(0.0, sec - 900.0 * (4 - per)), np.maximum(0.0, sec))
    reg_clock = np.where(per <= 4, sec, 0.0)
    y = np.full(len(b), -1, dtype=int)
    for g, idx in pd.Series(np.arange(len(b))).groupby(b['game_id'].values):
        idx = idx.values
        fh, fa = fmap[g]
        w = 1 if fh > fa else -1
        s = np.sign(mh[idx])
        y[idx] = np.where(s == 0, -1, (s == w).astype(int))
    evc, _ = pd.factorize(b['game_id'].values, sort=True)
    Apr = dict(n=len(b), period=per, period_clock=pclock, reg_clock=reg_clock,
               rem_half=np.zeros(len(b)), abs_margin=np.abs(mh), y=y,
               event_code=evc, date_code=np.zeros(len(b), dtype=int),
               fold_code=np.ones(len(b), dtype=int), pbp_fold_code=np.ones(len(b), dtype=int),
               dates_sorted=sorted(set(b['game_date'].astype(str))))
    checks = []
    for nm, spec in [
        ('Q4_OT|margin>=10|period_clock<=300', dict(scope='Q4_OT', margin_min=10, sec_max=300, clock_col='period_clock')),
        ('Q4_OT|margin>=5|period_clock<=300', dict(scope='Q4_OT', margin_min=5, sec_max=300, clock_col='period_clock')),
        ('Q4_OT|margin>=7|period_clock<=600', dict(scope='Q4_OT', margin_min=7, sec_max=600, clock_col='period_clock')),
    ]:
        mp = mask_for_prior(spec, Apr)
        evp = eval_mask(mp, Apr)
        ml = mask_for_prior(spec, A)
        evl = eval_mask(ml, A)
        checks.append(dict(
            rule=nm,
            pbp_overlap=(dict(n=evp['n'], hit=evp['hit'], games=evp['games'], game_hit=evp['game_hit']) if evp else None),
            live_discovery=(dict(n=evl['n'], hit=evl['hit'], games=evl['games'], game_hit=evl['game_hit']) if evl else None),
        ))
    return dict(
        pbp_overlap_games=int(gin.game_id.nunique()), pbp_overlap_ties=len(ties),
        pbp_overlap_dates=sorted(set(b['game_date'].astype(str))),
        pbp_overlap_states=int(len(b)),
        live_discovery_games=int(len(np.unique(A['event_code']))),
        checks=checks,
    )


def main():
    # ---------------- panels ----------------
    live = load_live_panel()
    live = add_game_features(live, is_pbp=False)
    pbp = load_pbp_panel()
    pbp = add_game_features(pbp, is_pbp=True)
    print('[pbp] feature NaN check:', {k: int(pbp[k].isna().sum()) for k in
          ['lead_fallen', 'lead_age_s', 'trail_drought', 'wire_to_wire', 'conf_prev1', 'elapsed_s']})

    dis = live[live['is_holdout'] == 0]
    hold = live[live['is_holdout'] == 1]
    A = make_arrays(dis)
    Ah = make_arrays(hold)
    Ap = make_arrays(pbp)
    print(f'[panel] discovery states={A["n"]} events={len(np.unique(A["event_code"]))} dates={A["dates_sorted"]}')
    print(f'[panel] holdout states={Ah["n"]} events={len(np.unique(Ah["event_code"]))} dates={Ah["dates_sorted"]}')
    print(f'[panel] PBP states={Ap["n"]} events={len(np.unique(Ap["event_code"]))} dates={len(Ap["dates_sorted"])} '
          f'folds={ {k: v["games"] for k, v in eval_mask(np.ones(Ap["n"], bool), Ap, True)["folds"].items()} }')

    # ---------------- new variants scan on discovery ----------------
    specs = generate_new_variants()
    # de-dup against prior variant ledgers (rule strings)
    prior_rules = set()
    prior_scan = json.load(open(f'{PRIOR_DIR}/results/state_rule_scan_discovery.json'))
    for r in prior_scan:
        prior_rules.add(r['rule'])
    prior1_ledger = f'{PRIOR1_DIR}/results/refill1_variant_ledger.jsonl'
    for line in open(prior1_ledger):
        d = json.loads(line)
        prior_rules.add(d['spec'].get('rule', ''))
    rules_out = []
    collisions = 0
    empty = 0
    for sp in specs:
        if sp['rule'] in prior_rules:
            collisions += 1
            continue
        m = mask_for_r2(sp, A)
        ev = eval_mask(m, A)
        if ev is None:
            empty += 1
            continue
        ev.pop('idx')
        row = dict(sp)
        row.update(ev)
        rules_out.append(row)
    print(f'[scan] parameterizations={len(specs)} collisions_skipped={collisions} '
          f'non_empty={len(rules_out)} empty={empty}')

    p097 = np.array([r['p097'] for r in rules_out])
    p080 = np.array([r['p080'] for r in rules_out])
    q097 = bh(p097)
    q080 = bh(p080)
    mcount = len(rules_out)
    for i, r in enumerate(rules_out):
        r['q097'] = float(q097[i]); r['q080'] = float(q080[i])
        r['bh_pass97'] = bool(q097[i] <= 0.10)
        r['bonf_pass97'] = bool(p097[i] <= 0.10 / mcount)
        r['bh_pass80'] = bool(q080[i] <= 0.10)
        r['bonf_pass80'] = bool(p080[i] <= 0.10 / mcount)
        is_near = (r['family'] != 'negctrl' and r['hit'] >= 0.97 and
                   r['game_hit'] >= 0.97 and r['n'] >= 50 and r['games'] >= 8 and
                   r['dates'] >= 5 and folds_ok(r, 'near97'))
        is_band = (r['family'] != 'negctrl' and 0.80 <= r['hit'] < 0.95 and
                   r['n'] >= 50 and r['games'] >= 8 and r['dates'] >= 5 and
                   r['bh_pass80'] and folds_ok(r, 'band80'))
        r['elig97'] = bool(is_near)
        r['elig_band'] = bool(is_band)

    fam_counts = collections.Counter(r['family'] for r in rules_out)
    print('[scan] by family:', dict(fam_counts))
    print('[scan] BH q<=0.10 H97', int(sum(r['bh_pass97'] for r in rules_out)),
          'H80', int(sum(r['bh_pass80'] for r in rules_out)),
          '| Bonferroni H97', int(sum(r['bonf_pass97'] for r in rules_out)),
          'H80', int(sum(r['bonf_pass80'] for r in rules_out)))
    print('[scan] eligible near97', int(sum(r['elig97'] for r in rules_out)),
          'band80', int(sum(r['elig_band'] for r in rules_out)))

    # ---------------- freeze new rules before holdout/PBP scoring ----------------
    def caption(r):
        if r['family'] in ('drought', 'history'):
            return (r['family'], r['scope'], r.get('gate'))
        if r['family'] == 'score_context':
            return (r['family'], r['scope'], r.get('gate'))
        if r['family'] in ('confirm', 'wp_combo', 'clock_window'):
            return (r['family'], r['scope'])
        if r['family'] in ('safety', 'rate'):
            return (r['family'], r['scope'])
        return (r['family'], r['scope'])

    frozen = []
    near = [r for r in rules_out if r['elig97']]
    near.sort(key=lambda r: (-r['games'], -r['n'], r['p097']))
    seen_cap = set()
    for r in near:
        c = caption(r)
        if c in seen_cap:
            continue
        seen_cap.add(c)
        frozen.append((r, 'near97'))
    if len(frozen) > 24:
        frozen = frozen[:24]
    band = [r for r in rules_out if r['elig_band']]
    band.sort(key=lambda r: (-r['n'], -r['games']))
    cap_b = collections.Counter()
    n_frozen_before = len(frozen)
    for r in band:
        c = caption(r)
        if cap_b[c] >= 2:
            continue
        cap_b[c] += 1
        frozen.append((r, 'band80'))
        if len(frozen) - n_frozen_before >= 20:
            break
    neg = sorted([r for r in rules_out if r['family'] == 'negctrl'], key=lambda r: r['rule'])
    for r in neg:
        frozen.append((r, 'negctrl'))

    frozen_map = {}
    spec_keys = ['family', 'rule', 'kind', 'scope', 'T', 'lo', 'hi', 'M', 'gate', 'X',
                 'k', 'S', 'r', 'w', 'Tlo', 'Thi', 'confirm']
    for r, target in frozen:
        if r['rule'] in frozen_map:
            continue
        spec = {k: r[k] for k in spec_keys if k in r}
        frozen_map[r['rule']] = dict(
            target=target, spec=spec, family=r['family'], rule=r['rule'],
            discovery=dict(n=r['n'], hits=r['hits'], hit=r['hit'], games=r['games'],
                           game_hits=r['game_hits'], game_hit=r['game_hit'],
                           dates=r['dates'], p097=r['p097'], q097=r['q097'],
                           bh_pass97=r['bh_pass97'], bonf_pass97=r['bonf_pass97'],
                           p080=r['p080'], q080=r['q080'], bh_pass80=r['bh_pass80'],
                           folds=r['folds']),
        )
    frozen_list = list(frozen_map.values())
    with open(f'{RES}/refill2_frozen_rules.json', 'w') as fh:
        json.dump(dict(
            created_for='GB200-029 refill pass 2 NFL E_live_state',
            frozen_before_holdout_scoring=True,
            sport='NFL',
            discovery_dates='ET <= 2026-12-27',
            holdout_dates='ET >= 2026-12-28',
            pbp_validation='nflfastR PBP 2025 full season + 2026 games date <= 2026-12-09',
            variant_count=mcount, parameterizations=len(specs),
            collisions_skipped=collisions,
            criterion_near97=('discovery hit>=0.97 AND game-entry hit>=0.97 AND n>=50 AND games>=8 '
                              'AND dates>=5 AND folds state>=0.95 (n>=10) / game>=0.90 (games>=5)'),
            criterion_band80=('0.80<=hit<0.95 AND n>=50 AND games>=8 AND dates>=5 AND BH q080<=0.10 '
                              'AND folds state>=0.80 (n>=10) / game>=0.70 (games>=5)'),
            verdict_rule=('holdout games>=5: CONFIRMED if target hit & game-entry hit clear bar; '
                          'games 1-4: INCONCLUSIVE unless clear failure (near97 game_hit<0.90 / '
                          'band80 game_hit<0.70 -> NOT CONFIRMED); 0 matching games: INCONCLUSIVE; '
                          'negative controls never CONFIRMED. PBP replication reported separately: '
                          'games>=20, state+game hit >= target bar, every segment (games>=5) >= bar.'),
            n_frozen=len(frozen_list), rules=frozen_list,
        ), fh, indent=1, default=str)
    print('[freeze] frozen before holdout/PBP scoring:', len(frozen_list),
          dict(collections.Counter(x['target'] for x in frozen_list)))

    # ---------------- score frozen new rules once on holdout ----------------
    hold_rows = []
    for rec in frozen_list:
        m = mask_for_r2(rec['spec'], Ah)
        ev = eval_mask(m, Ah)
        if ev is None:
            ev = dict(n=0, hits=0, hit=None, games=0, game_hits=0, game_hit=None,
                      dates=0, date_allwon=0, p097=1.0, p080=1.0, folds={})
        else:
            ev.pop('idx', None)
        v = verdict_for(rec['target'], ev)
        hold_rows.append(dict(
            target=rec['target'], family=rec['family'], rule=rec['rule'],
            discovery=rec['discovery'],
            holdout=dict(n=ev['n'], hits=ev['hits'], hit=ev['hit'], games=ev['games'],
                         game_hits=ev['game_hits'], game_hit=ev['game_hit'], dates=ev['dates'],
                         wilson_lb_state=wilson_lb(ev['hits'], ev['n']),
                         wilson_lb_game=wilson_lb(ev['game_hits'], ev['games'])),
            verdict=v,
        ))
    vc = collections.Counter(x['verdict'] for x in hold_rows)
    print('[holdout] verdicts:', dict(vc))
    with open(f'{RES}/refill2_holdout_results.json', 'w') as fh:
        json.dump(dict(
            holdout_dates=Ah['dates_sorted'],
            holdout_events=sorted(set(Ah['event_id'].tolist())),
            holdout_games=len(set(Ah['event_id'].tolist())),
            holdout_states=int(Ah['n']),
            verdicts=dict(vc), rules=hold_rows,
        ), fh, indent=1, default=str)

    # ---------------- PBP validation of frozen NEW rules ----------------
    frozen_pbp = []
    for rec in frozen_list:
        m = mask_for_r2(rec['spec'], Ap)
        ev = pbp_validate(m, Ap, rec['target'])
        frozen_pbp.append(dict(target=rec['target'], family=rec['family'], rule=rec['rule'],
                               discovery=rec['discovery'], pbp=ev))
    rep_cnt = collections.Counter(str(x['pbp'].get('pbp_rep')) for x in frozen_pbp if x['target'] != 'negctrl')
    print('[pbp-new] replication status:', dict(rep_cnt))
    with open(f'{RES}/refill2_pbp_new_rules.json', 'w') as fh:
        json.dump(dict(pbp_panel=dict(
            states=int(Ap['n']), games=int(len(np.unique(Ap['event_code']))),
            dates=int(len(Ap['dates_sorted'])),
            games_by_segment={k: v['games'] for k, v in eval_mask(np.ones(Ap['n'], bool), Ap, True)['folds'].items()},
            source='nflfastR PBP 2025 (REG+POST) + 2026 date<=2026-12-09; dedup state=game/qtr/sec/score; '
                   'leader_wp proxy = nflfastR home_wp (not ESPN WP)',
        ), rules=frozen_pbp), fh, indent=1, default=str)

    # ---------------- red-team prior rules on PBP ----------------
    prior0 = json.load(open(f'{PRIOR_DIR}/results/frozen_rules.json'))
    prior1 = json.load(open(f'{PRIOR1_DIR}/results/refill1_frozen_rules.json'))
    prior_rules_to_check = []
    for r in prior0['rules_97']:
        prior_rules_to_check.append(('refill0_near97', dict(
            rule=r['rule'], spec={k: r[k] for k in ['scope', 'margin_min', 'sec_max', 'clock_col'] if k in r},
            discovery=dict(n=r['n'], hit=r['hit'], games=r['games'], game_hit=r['game_hit']))))
    for r in prior0['rules_band']:
        prior_rules_to_check.append(('refill0_band80', dict(
            rule=r['rule'], spec={k: r[k] for k in ['scope', 'margin_min', 'sec_max', 'clock_col'] if k in r},
            discovery=dict(n=r['n'], hit=r['hit'], games=r['games'], game_hit=r['game_hit']))))
    for r in prior1['rules']:
        prior_rules_to_check.append((f"refill1_{r['target']}", dict(
            rule=r['rule'], spec=r['spec'],
            discovery={k: r['discovery'].get(k) for k in ['n', 'hit', 'games', 'game_hit']})))
    # 8 unique prior 97% masks from refill0 report (some not frozen)
    extra_masks = [
        ('Q4_OT|margin>=8|period_clock<=240', dict(scope='Q4_OT', margin_min=8, sec_max=240, clock_col='period_clock')),
        ('Q4_OT|margin>=9|period_clock<=240', dict(scope='Q4_OT', margin_min=9, sec_max=240, clock_col='period_clock')),
        ('Q4_OT|margin>=11|period_clock<=420', dict(scope='Q4_OT', margin_min=11, sec_max=420, clock_col='period_clock')),
        ('Q4_OT|margin>=11|period_clock<=600', dict(scope='Q4_OT', margin_min=11, sec_max=600, clock_col='period_clock')),
        ('Q4_OT|margin>=11|period_clock<=900', dict(scope='Q4_OT', margin_min=11, sec_max=900, clock_col='period_clock')),
        ('H2|margin>=11|reg_clock<=1200', dict(scope='H2', margin_min=11, sec_max=1200, clock_col='reg_clock')),
    ]
    existing_rules = {tuple(sorted(x[1]['spec'].items())) for x in prior_rules_to_check}
    for rname, spec in extra_masks:
        if tuple(sorted(spec.items())) not in existing_rules:
            prior_rules_to_check.append(('refill0_extra97', dict(rule=rname, spec=spec, discovery=None)))

    red = []
    for tag, rec in prior_rules_to_check:
        try:
            m = mask_for_prior(rec['spec'], Ap)
        except Exception as e:
            red.append(dict(tag=tag, rule=rec['rule'], error=str(e)))
            continue
        target = 'near97' if ('near97' in tag or 'extra97' in tag) else ('band80' if 'band' in tag else None)
        if target is None:
            # refill1 target in tag
            target = 'near97' if 'near97' in tag else ('band80' if 'band80' in tag else 'negctrl')
        ev = pbp_validate(m, Ap, target if target in ('near97', 'band80') else None)
        red.append(dict(tag=tag, rule=rec['rule'], spec=rec['spec'],
                        discovery=rec['discovery'], pbp=ev,
                        losses=ev.get('losses', [])))
    print('[pbp-prior] evaluated', len(red), 'prior rules')
    key_names = ['Q4_OT|margin>=10|period_clock<=300', 'Q4_OT|margin>=8|period_clock<=240',
                 'H2|margin>=11|reg_clock<=1200', 'Q4|margin>=7|period_clock<=120|held_ge60',
                 'ALL|leader_wp>=0.98', 'H2|margin_band[11,17]|reg_clock<=1200',
                 'Q4_OT|margin>=5|period_clock<=300', 'Q4_OT|margin>=7|period_clock<=600']
    key_rt = []
    for nm in key_names:
        cand = [x for x in red if x['rule'] == nm]
        if cand:
            x = cand[0]
            key_rt.append(dict(rule=nm, tag=x['tag'], discovery=x.get('discovery'),
                               pbp={k: x['pbp'].get(k) for k in
                                    ['n', 'hits', 'hit', 'games', 'game_hits', 'game_hit',
                                     'n_loss_games', 'pbp_rep', 'cp95_game_lb', 'folds', 'losses']}))
    print('[pbp-prior] key red-team:')
    for x in key_rt:
        p = x['pbp']
        print(f"  {x['rule']}: PBP n={p['n']} hit={p['hit']} games={p['games']} "
              f"game_hit={p['game_hit']} loss_games={p['n_loss_games']} rep={p['pbp_rep']}")

    # pipeline QA: PBP-derived states on 2026-12-10..27 (NOT part of validation panel)
    overlap_qa = pbp_overlap_qa(A)
    print('[pbp-overlap QA] games', overlap_qa['pbp_overlap_games'],
          'states', overlap_qa['pbp_overlap_states'],
          'checks', [(c['rule'], c['pbp_overlap'], c['live_discovery']) for c in overlap_qa['checks']])

    # worst late lead losses across PBP (empirical 97% floor test)
    # for each game: states with Q4/OT clock<=300 & margin>=8 / >=10; did leader lose?
    collapse = []
    for scope, M, T in [('Q4_OT', 8, 240), ('Q4_OT', 10, 300), ('Q4_OT', 11, 600),
                        ('H2', 11, 1200), ('Q4', 5, 300), ('Q4', 7, 600)]:
        spec = dict(scope=scope, margin_min=M, sec_max=T,
                    clock_col=('reg_clock' if scope == 'H2' else 'period_clock'))
        m = mask_for_prior(spec, Ap)
        idx = np.flatnonzero(m)
        if len(idx) == 0:
            collapse.append(dict(rule=f'{scope}|margin>={M}|clock<={T}', n=0))
            continue
        ev_l = Ap['event_code'][idx]; y_l = Ap['y'][idx]
        _, fp = np.unique(ev_l, return_index=True)
        fi = idx[np.sort(fp)]
        losses = []
        for j in fi:
            if Ap['y'][j] == 0:
                losses.append(dict(event_id=str(Ap['event_id'][j]), date=str(Ap['et_date'][j]),
                                   period=int(Ap['period'][j]),
                                   period_clock=float(Ap['period_clock'][j]),
                                   margin_at_entry=float(Ap['abs_margin'][j]),
                                   final=f"{int(Ap['final_home'][j])}-{int(Ap['final_away'][j])}"))
        collapse.append(dict(
            rule=f'{scope}|margin>={M}|clock<={T}',
            n=int(len(idx)), hit=float(Ap['y'][idx].mean()),
            games=int(len(fi)), game_hit=float(Ap['y'][fi].mean()),
            loss_games=losses,
        ))
    for c in collapse:
        print(f"[pbp-collapse] {c['rule']}: n={c.get('n')} hit={c.get('hit')} "
              f"games={c.get('games')} game_hit={c.get('game_hit')} "
              f"losses={[(l['event_id'], l['date'], l['final']) for l in c.get('loss_games', [])]}")

    # PBP fold summary (decisive games)
    ev_all = eval_mask(np.ones(Ap['n'], bool), Ap, True)
    pbp_summary = dict(
        states=int(Ap['n']), games=int(ev_all['games']), dates=int(len(Ap['dates_sorted'])),
        segments={k: v for k, v in ev_all['folds'].items()},
        games_needed_97_95lb=math.ceil(math.log(0.05) / math.log(0.97)),
        cp95_game_lb_all_games=cp_lb(int(ev_all['game_hits']), int(ev_all['games'])),
        overlap_qa=overlap_qa,
        worst_collapses=collapse,
        redteam=red,
        key_redteam=key_rt,
    )
    with open(f'{RES}/refill2_pbp_validation.json', 'w') as fh:
        json.dump(pbp_summary, fh, indent=1, default=str)

    # ---------------- red-team diagnostic: timeouts at loss vs win states (PBP only) ----------------
    # NOT a deployable live variant (live capture has no timeout field); diagnostic only.
    # Look at Q4/OT margin>=10 & clock<=300 states in PBP: timeouts of trailing team.
    diag = []
    try:
        pbp_timeouts = pbp[pbp['y'] >= 0].copy()
        # trailing timeouts: home leads -> away_timeouts
        tr_to = np.where(pbp_timeouts['margin_home'] > 0, pbp_timeouts['away_timeouts'],
                         np.where(pbp_timeouts['margin_home'] < 0, pbp_timeouts['home_timeouts'], np.nan))
        pbp_timeouts['trailing_timeouts'] = tr_to
        for M, T in [(10, 300), (11, 300), (8, 240), (7, 120)]:
            sub = pbp_timeouts[(pbp_timeouts['period'] >= 4) & (pbp_timeouts['period_clock'] <= T) &
                               (pbp_timeouts['abs_margin'] >= M)]
            for to_grp in [0, 1, 2, 3]:
                s2 = sub[sub['trailing_timeouts'] == to_grp]
                if len(s2):
                    diag.append(dict(rule=f'Q4_OT|margin>={M}|clock<={T}',
                                     trailing_timeouts=to_grp, n=int(len(s2)),
                                     hit=round(float(s2['y'].mean()), 6),
                                     games=int(s2['event_id'].nunique())))
    except Exception as e:
        diag = [dict(error=str(e))]
    print('[pbp-timeouts diag] pairs', len(diag))

    # ---------------- summary + ledger ----------------
    fam_summary = {}
    for fam in sorted(fam_counts):
        sub = [r for r in rules_out if r['family'] == fam]
        fam_summary[fam] = dict(
            non_empty=len(sub),
            hit_ge_0p97=int(sum(1 for r in sub if r['hit'] >= 0.97)),
            elig97=int(sum(1 for r in sub if r['elig97'])),
            band_ge0p80_lt0p95=int(sum(1 for r in sub if 0.80 <= r['hit'] < 0.95)),
            bh97=int(sum(1 for r in sub if r['bh_pass97'])),
            bh80=int(sum(1 for r in sub if r['bh_pass80'])),
            frozen=int(sum(1 for x in frozen_list if x['family'] == fam)),
            best_hit=round(max(r['hit'] for r in sub), 6) if sub else None,
            max_games=int(max(r['games'] for r in sub)) if sub else None,
        )
    top_near = sorted([r for r in rules_out if r['hit'] >= 0.97 and r['games'] >= 8],
                      key=lambda r: (-r['games'], -r['n']))[:15]
    top_band = sorted([r for r in rules_out if 0.80 <= r['hit'] < 0.95 and r['n'] >= 50],
                      key=lambda r: (-r['n'], -r['games']))[:15]
    with open(f'{RES}/refill2_scan_summary.json', 'w') as fh:
        json.dump(dict(
            parameterizations=len(specs), collisions_skipped=collisions,
            non_empty=mcount, empty=empty,
            discovery_states=int(A['n']),
            discovery_events=int(len(np.unique(A['event_code']))),
            discovery_dates=A['dates_sorted'],
            folds={'F1': '<=2026-12-14', 'F2': '2026-12-15..2026-12-26', 'F3': '>=2026-12-27'},
            bh_pass=dict(h97=int(sum(r['bh_pass97'] for r in rules_out)),
                         h80=int(sum(r['bh_pass80'] for r in rules_out)),
                         bonf97=int(sum(r['bonf_pass97'] for r in rules_out)),
                         bonf80=int(sum(r['bonf_pass80'] for r in rules_out)),
                         min_p097=float(p097.min()) if len(p097) else None,
                         min_p080=float(p080.min()) if len(p080) else None),
            eligible=dict(near97=int(sum(r['elig97'] for r in rules_out)),
                          band80=int(sum(r['elig_band'] for r in rules_out))),
            frozen_counts=dict(collections.Counter(x['target'] for x in frozen_list)),
            families=fam_summary,
            top_near97=[dict(rule=r['rule'], family=r['family'], n=r['n'], hit=r['hit'],
                             games=r['games'], game_hit=r['game_hit'], dates=r['dates'],
                             p097=r['p097'], q097=r['q097'], bh_pass97=r['bh_pass97'],
                             bonf_pass97=r['bonf_pass97'], frozen=bool(r['rule'] in frozen_map))
                        for r in top_near],
            top_band=[dict(rule=r['rule'], family=r['family'], n=r['n'], hit=r['hit'],
                           games=r['games'], game_hit=r['game_hit'], dates=r['dates'],
                           p080=r['p080'], q080=r['q080'], frozen=bool(r['rule'] in frozen_map))
                      for r in top_band],
            pbp_summary=dict(states=pbp_summary['states'], games=pbp_summary['games'],
                             segments=pbp_summary['segments']),
            timeouts_diag=diag,
        ), fh, indent=1, default=str)

    frozen_rules_set = set(frozen_map.keys())
    with open(f'{RES}/refill2_variant_ledger.jsonl', 'w') as fh:
        for r in rules_out:
            spec = {k: r[k] for k in spec_keys if k in r}
            fh.write(json.dumps(dict(
                variant_id='refill2::' + r['rule'], family=r['family'], sport='NFL',
                spec=spec, n=r['n'], hits=r['hits'], hit=r['hit'],
                games=r['games'], game_hits=r['game_hits'], game_hit=r['game_hit'],
                dates=r['dates'], date_allwon=r['date_allwon'],
                p097=r['p097'], q097=r['q097'], bh_pass97=r['bh_pass97'],
                bonf_pass97=r['bonf_pass97'],
                p080=r['p080'], q080=r['q080'], bh_pass80=r['bh_pass80'],
                bonf_pass80=r['bonf_pass80'],
                elig97=r['elig97'], elig_band=r['elig_band'],
                frozen_for_holdout=bool(r['rule'] in frozen_rules_set),
                folds=r['folds'],
            ), default=str) + '\n')
    print('[wrote]', sorted(os.listdir(RES)))

    rec = dict(
        recorded_pt=datetime.now().strftime('%Y-%m-%d %H:%M'),
        lane='freebuff', key='GB200-029_refill2:NFL_E_live_state',
        theme='E_live_state', sport='NFL',
        variants_tested=mcount, parameterizations=len(specs),
        collisions_skipped=collisions, price_variants=0,
        supersedes_recorded_pt='2026-12-30 15:03 (forward-confirm look-ahead rows removed; causal confirm only)',
        bh_pass_state_097=int(sum(r['bh_pass97'] for r in rules_out)),
        bh_pass_state_080=int(sum(r['bh_pass80'] for r in rules_out)),
        pbp_games=int(pbp_summary['games']), pbp_states=int(pbp_summary['states']),
        pbp_redteam_rules=len(red), pbp_redteam_failed=int(sum(
            1 for x in red if x.get('pbp', {}).get('pbp_rep') is False)),
        frozen_rules=len(frozen_list),
        verdicts=dict(vc),
        holdout_dates=Ah['dates_sorted'],
        holdout_games=len(set(Ah['event_id'].tolist())),
        holdout_states=int(Ah['n']),
        live_leader_quotes=0,
        research_only=True,
    )
    with open(SHARED_LEDGER, 'a') as fh:
        fh.write(json.dumps(rec, default=str) + '\n')
    print('[shared ledger] appended:', rec)


if __name__ == '__main__':
    main()
