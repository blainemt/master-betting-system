#!/usr/bin/env python3
"""GB200-026 NFL supporting checks: Kalshi 85-95 NFL universe scan, historical
fs_parlay_legs NFL calibration, and live-state NFL near-lock states.
All NFL-only. Writes a separate ledger and compact summary JSON.
"""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/00_FBQ-GB200-026_nfl_B_nearlocks_work'
ledger = []


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, ctr - half), min(1.0, ctr + half))


def cluster_p_one_sided(sub, key, col='price'):
    if len(sub) < 2:
        return 1.0, 0
    r = (sub['hit'].to_numpy(float) - sub[col].to_numpy(float))
    n = len(r)
    mu = r.mean()
    groups = sub[key].to_numpy()
    u = pd.Series(r - mu).groupby(groups).sum().to_numpy()
    G = len(u)
    if G < 2:
        return 1.0, G
    var = (G / (G - 1)) * float(np.sum(u * u)) / (n * n)
    if var <= 1e-18:
        return (0.0 if mu > 0 else 1.0), G
    t = mu / math.sqrt(var)
    return float(stats.t.sf(t, df=G - 1)), G


def st(sub, price_col='price', game_col='game', date_col='date'):
    n = len(sub)
    if n == 0:
        return dict(
            n=0, hits=0, hit=None, price=None, edge=None,
            wilson_lo=None, wilson_hi=None,
            p_edge_game=None, p_edge_date=None, p_edge_binom=None,
            p_edge_cons=None, n_games=0, n_dates=0,
        )
    k = int(sub['hit'].sum())
    hit = k / n
    price = float(sub[price_col].mean())
    wlo, whi = wilson(k, n)
    pg, ng = cluster_p_one_sided(sub, game_col, price_col)
    pd_, nd = cluster_p_one_sided(sub, date_col, price_col)
    pb = float(stats.binom.sf(k - 1, n, min(max(price, 1e-9), 1 - 1e-9))) if k > 0 else 1.0
    return dict(
        n=n, hits=k, hit=round(hit, 6), price=round(price, 6),
        edge=round(hit - price, 6),
        wilson_lo=round(wlo, 6), wilson_hi=round(whi, 6),
        p_edge_game=round(pg, 6), p_edge_date=round(pd_, 6),
        p_edge_binom=round(pb, 6),
        p_edge_cons=round(max(pg, pd_, pb), 6),
        n_games=int(sub[game_col].nunique()), n_dates=int(sub[date_col].nunique()),
    )


def bh_with_bonf(df, pcol='p_edge_cons', q=0.10):
    p = df[pcol].fillna(1.0).to_numpy(float)
    m = len(p)
    order = np.argsort(p)
    qv = np.empty(m)
    prev = 1.0
    for rp in range(m - 1, -1, -1):
        i = order[rp]
        val = min(prev, p[i] * m / (rp + 1))
        qv[i] = min(1.0, val)
        prev = val
    df['q_bh_edge'] = np.round(qv, 6)
    df['bh_sig_edge_q10'] = (df['q_bh_edge'] <= q)
    df['bonf_sig_edge'] = (p <= 0.10 / m)
    return df


# =====================================================================
# 1) Kalshi 85-95c NFL universe (2026-09-27..2026-12-26; no holdout rows)
# =====================================================================
k = pd.read_csv(ROOT / 'research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz')
kn = k[k['sport'] == 'NFL'].copy().reset_index(drop=True)
kn['spread'] = (kn['ask'] - kn['bid']).round(4)
kn['hit'] = kn['outcome_hit'].astype(int)
kn['price'] = kn['ask'].astype(float)
kn['game'] = kn['game'].astype(str)
kn['date'] = kn['date'].astype(str)

# chronological 3 date folds balanced by row count
dc = kn.groupby('date').size().sort_index()
cum = dc.cumsum() / dc.sum()
fold_of_date = {}
for d, c in cum.items():
    if c <= 1 / 3:
        fold_of_date[d] = 1
    elif c <= 2 / 3:
        fold_of_date[d] = 2
    else:
        fold_of_date[d] = 3
kn['fold'] = kn['date'].map(fold_of_date)
if kn['fold'].isna().any():
    for d in kn.loc[kn['fold'].isna(), 'date'].unique():
        fold_of_date[d] = 3
    kn['fold'] = kn['date'].map(fold_of_date)
kfold_dates = {f: sorted([d for d, v in fold_of_date.items() if v == f]) for f in (1, 2, 3)}

katoms = {
    'ask_band[0.85,0.88)': lambda d: (d['ask'] >= 0.85) & (d['ask'] < 0.88),
    'ask_band[0.88,0.90)': lambda d: (d['ask'] >= 0.88) & (d['ask'] < 0.90),
    'ask_band[0.90,0.92)': lambda d: (d['ask'] >= 0.90) & (d['ask'] < 0.92),
    'ask_band[0.92,0.94)': lambda d: (d['ask'] >= 0.92) & (d['ask'] < 0.94),
    'ask_band[0.94,0.95]': lambda d: (d['ask'] >= 0.94) & (d['ask'] <= 0.95),
    'ask>=0.88': lambda d: d['ask'] >= 0.88,
    'ask>=0.90': lambda d: d['ask'] >= 0.90,
    'ask>=0.92': lambda d: d['ask'] >= 0.92,
    'ask>=0.94': lambda d: d['ask'] >= 0.94,
    'spread<=0.01': lambda d: d['spread'] <= 0.01,
    'spread>=0.02': lambda d: d['spread'] >= 0.02,
    'spread>=0.03': lambda d: d['spread'] >= 0.03,
    'leg_type=player_no': lambda d: d['leg_type'] == 'player_no',
    'leg_type=player_yes': lambda d: d['leg_type'] == 'player_yes',
    'leg_type=game_team': lambda d: d['leg_type'] == 'game_team',
    'leg_type=game_total': lambda d: d['leg_type'] == 'game_total',
    'stat_family=Receiving': lambda d: d['stat_family'] == 'Receiving',
    'stat_family=Rushing': lambda d: d['stat_family'] == 'Rushing',
    'stat_family=Passing': lambda d: d['stat_family'] == 'Passing',
    'stat_family=Spread': lambda d: d['stat_family'] == 'Spread',
    'stat_family=Total': lambda d: d['stat_family'] == 'Total',
    'side=no': lambda d: d['side'] == 'no',
    'side=yes': lambda d: d['side'] == 'yes',
    'quote_min<=10': lambda d: d['quote_minutes_before_start'] <= 10,
    'quote_min<=30': lambda d: d['quote_minutes_before_start'] <= 30,
    'quote_min>60': lambda d: d['quote_minutes_before_start'] > 60,
}
kcond = {name: fn(kn).fillna(False) for name, fn in katoms.items()}
kdrop = [name for name in list(kcond) if kcond[name].sum() == 0 or kcond[name].sum() == len(kn)]
for name in kdrop:
    del kcond[name]

kvariants = {}
for name, mask in kcond.items():
    m = mask.to_numpy(bool)
    h = hashlib.md5(m.tobytes()).hexdigest()
    kvariants.setdefault(h, (name, m))
knames = list(kcond.keys())
for i in range(len(knames)):
    for j in range(i + 1, len(knames)):
        n1, n2 = knames[i], knames[j]
        m = kcond[n1].to_numpy(bool) & kcond[n2].to_numpy(bool)
        if not m.any():
            continue
        h = hashlib.md5(m.tobytes()).hexdigest()
        if h in kvariants:
            continue
        kvariants[h] = (f'{n1} & {n2}', m)

k_records = []
for idx, (h, (name, mask)) in enumerate(kvariants.items()):
    sub = kn[mask]
    s = st(sub, price_col='price', game_col='game', date_col='date')
    if s['n'] < 20 or s['n_games'] < 5:
        continue  # tested-variant inclusion rule (same floor as lane scans)
    folds = {f: st(sub[sub['fold'] == f], price_col='price', game_col='game', date_col='date') for f in (1, 2, 3)}
    ef = [f for f in (1, 2, 3) if folds[f]['n'] >= 10]
    fsame = sum(1 for f in ef if (folds[f]['edge'] or 0) > 0)
    fedge = [folds[f]['edge'] for f in ef]
    rec = dict(
        variant_id=idx, family='kalshi_85_95_nfl', sport='NFL', rule=name, **s,
        folds_tested=len(ef), folds_same_sign=fsame,
        min_fold_edge=round(min(fedge), 6) if fedge else None,
        max_fold_edge=round(max(fedge), 6) if fedge else None,
        fold1_n=folds[1]['n'], fold1_hit=folds[1]['hit'], fold1_edge=folds[1]['edge'],
        fold2_n=folds[2]['n'], fold2_hit=folds[2]['hit'], fold2_edge=folds[2]['edge'],
        fold3_n=folds[3]['n'], fold3_hit=folds[3]['hit'], fold3_edge=folds[3]['edge'],
        has_holdout=False,
    )
    k_records.append(rec)

kled = pd.DataFrame(k_records)
km = len(kled)
if km:
    kled = bh_with_bonf(kled)
    kled = kled.sort_values(['n', 'edge'], ascending=[False, False]).reset_index(drop=True)
    for r in kled.to_dict('records'):
        ledger.append(r)

kalshi_cov = {
    'n_rows': int(len(kn)),
    'n_dates': int(kn['date'].nunique()),
    'date_min': str(kn['date'].min()),
    'date_max': str(kn['date'].max()),
    'n_games': int(kn['game'].nunique()),
    'ask_min': float(kn['ask'].min()),
    'ask_max': float(kn['ask'].max()),
    'rows_ask_ge_0.97': int((kn['ask'] >= 0.97).sum()),
    'rows_ask_ge_0.95': int((kn['ask'] >= 0.95).sum()),
    'bid_min': float(kn['bid'].min()),
    'bid_max': float(kn['bid'].max()),
    'leg_types': kn['leg_type'].value_counts().to_dict(),
    'stat_families': kn['stat_family'].value_counts().to_dict(),
    'note': 'pregame 85-95c universe only (NFL rows 5,910; 41 dates; no holdout rows: max 2026-12-26); cannot test 97-99c near-locks',
}
kalshi_overall = st(kn, price_col='price', game_col='game', date_col='date')
kalshi_by_legtype = {}
for lt, s in kn.groupby('leg_type'):
    kalshi_by_legtype[lt] = st(s, price_col='price', game_col='game', date_col='date')
kalshi_by_family = {}
for lt, s in kn.groupby('stat_family'):
    kalshi_by_family[lt] = st(s, price_col='price', game_col='game', date_col='date')
kalshi_by_side = {}
for lt, s in kn.groupby('side'):
    kalshi_by_side[lt] = st(s, price_col='price', game_col='game', date_col='date')
kalshi_by_ab = {}
for ab, s in kn.assign(ab=pd.cut(kn['ask'], [0.85, 0.88, 0.90, 0.92, 0.94, 0.9501], right=False)).groupby('ab', observed=True):
    kalshi_by_ab[str(ab)] = st(s, price_col='price', game_col='game', date_col='date')

slate_k = []
for d, s in kn.groupby('date'):
    slate_k.append({
        'slate_date': str(d), 'n_legs': int(len(s)),
        'ask>=0.90': int((s['ask'] >= 0.90).sum()),
        'ask>=0.94': int((s['ask'] >= 0.94).sum()),
        'ask>=0.95': int((s['ask'] >= 0.95).sum()),
    })
kalshi_slate_summary = {
    'n_dates': len(slate_k),
    'mean_legs_per_slate': round(float(np.mean([x['n_legs'] for x in slate_k])), 2),
    'mean_ask>=0.90_per_slate': round(float(np.mean([x['ask>=0.90'] for x in slate_k])), 2),
    'mean_ask>=0.94_per_slate': round(float(np.mean([x['ask>=0.94'] for x in slate_k])), 2),
    'total_ask>=0.90': int(sum(x['ask>=0.90'] for x in slate_k)),
    'total_ask>=0.94': int(sum(x['ask>=0.94'] for x in slate_k)),
    'per_slate': slate_k,
}

# =====================================================================
# 2) fs_parlay_legs NFL historical (book_contract prices; real-vig; no holdout)
# =====================================================================
fs = pd.read_parquet(
    ROOT / 'research/gb200_zero_miss/inputs/fs_parlay_legs.parquet',
    columns=['sport', 'season', 'date', 'gid', 'market', 'side', 'ask', 'fair', 'hit', 'price_source'],
)
fn = fs[fs['sport'] == 'NFL'].copy().reset_index(drop=True)
fn['price'] = fn['ask'].astype(float)
fn['hit'] = fn['hit'].astype(int)
fn['game'] = fn['gid'].astype(str)
fn['date'] = fn['date'].astype(str)
fs_atoms = {
    'ask_band[0.80,0.85)': lambda d: (d['ask'] >= 0.80) & (d['ask'] < 0.85),
    'ask_band[0.85,0.90)': lambda d: (d['ask'] >= 0.85) & (d['ask'] < 0.90),
    'ask_band[0.90,0.95)': lambda d: (d['ask'] >= 0.90) & (d['ask'] < 0.95),
    'ask_band[0.95,0.97)': lambda d: (d['ask'] >= 0.95) & (d['ask'] < 0.97),
    'ask_band[0.97,0.98)': lambda d: (d['ask'] >= 0.97) & (d['ask'] < 0.98),
    'ask_band[0.98,0.99)': lambda d: (d['ask'] >= 0.98) & (d['ask'] < 0.99),
    'ask_band[0.99,1.0]': lambda d: d['ask'] >= 0.99,
    'ask>=0.80': lambda d: d['ask'] >= 0.80,
    'ask>=0.90': lambda d: d['ask'] >= 0.90,
    'ask>=0.95': lambda d: d['ask'] >= 0.95,
    'ask>=0.97': lambda d: d['ask'] >= 0.97,
    'side=YES': lambda d: d['side'] == 'YES',
    'side=NO': lambda d: d['side'] == 'NO',
    'market=player_reception_yds': lambda d: d['market'] == 'player_reception_yds',
    'market=player_rush_yds': lambda d: d['market'] == 'player_rush_yds',
    'market=player_receptions': lambda d: d['market'] == 'player_receptions',
    'season=2023-24': lambda d: d['season'] == '2023-24',
    'season=2024-25': lambda d: d['season'] == '2024-25',
    'season=2025-26': lambda d: d['season'] == '2025-26',
}
fs_records = []
for name, fnm in fs_atoms.items():
    mask = fnm(fn).fillna(False)
    sub = fn[mask]
    s = st(sub, price_col='price', game_col='game', date_col='date')
    season_stats = {}
    for season, ss in sub.groupby('season'):
        season_stats[season] = {
            'n': int(len(ss)), 'hit': None if len(ss) == 0 else round(float(ss['hit'].mean()), 6),
            'ask': None if len(ss) == 0 else round(float(ss['ask'].mean()), 6),
        }
    seasons_pos = sum(1 for v in season_stats.values() if v['n'] >= 10 and v['hit'] is not None and v['hit'] > v['ask'])
    rec = dict(
        family='fs_historical_nfl', sport='NFL', rule=name,
        price_source='book_contract (real-vig, fair != ask)', **s,
        season_stats=season_stats, folds_tested=len([1 for v in season_stats.values() if v['n'] >= 10]),
        folds_same_sign=seasons_pos,
        has_holdout=False,
        note='historical sportsbook contract prices, not Kalshi asks; no ROI/EDGE claim',
    )
    fs_records.append(rec)
    ledger.append(rec)

fs_80_95_by_side = {}
for side, s in fn[(fn['ask'] >= 0.80) & (fn['ask'] < 0.95)].groupby('side'):
    fs_80_95_by_side[side] = st(s, price_col='price', game_col='game', date_col='date')
fs_summary = {
    'n_rows_all_nfl': int(len(fn)),
    'price_sources': fn['price_source'].value_counts().to_dict(),
    'fair_equals_ask_share': float((fn['fair'] == fn['ask']).mean()),
    'seasons': fn['season'].value_counts().to_dict(),
    'markets': fn['market'].value_counts().to_dict(),
    'sides': fn['side'].value_counts().to_dict(),
    'ask_max': float(fn['ask'].max()),
    'rows_ask_ge_0.95': int((fn['ask'] >= 0.95).sum()),
    'rows_ask_ge_0.97': int((fn['ask'] >= 0.97).sum()),
    'band_80_95_by_side': fs_80_95_by_side,
    'high_price_rows': fn[fn['ask'] >= 0.95][['season', 'date', 'gid', 'market', 'side', 'ask', 'fair', 'hit']].to_dict('records'),
    'high_price_stats': st(fn[fn['ask'] >= 0.95], price_col='price', game_col='game', date_col='date'),
    'note': 'high-price NFL rows are 7 only (all NO side, ask 0.95-0.98); descriptive only',
}

# =====================================================================
# 3) Live-state NFL near-lock game states (discovery + holdout)
# =====================================================================
def load_live(paths):
    """Return (snapshots_df, finals_dict) for NFL only."""
    snaps = []
    finals = {}
    for path in paths:
        if not Path(path).exists():
            continue
        with open(path) as f:
            for line in f:
                try:
                    r = json.loads(line)
                except Exception:
                    continue
                if r.get('league') != 'nfl':
                    continue
                eid = r.get('event_id')
                if r.get('is_final'):
                    finals[eid] = (r.get('home_score'), r.get('away_score'), r.get('date'))
                else:
                    snaps.append(r)
    rows = []
    for r in snaps:
        eid = r.get('event_id')
        su = r.get('start_utc')
        try:
            et = pd.to_datetime(su, utc=True).tz_convert('America/New_York').date()
        except Exception:
            et = r.get('date')
        rows.append({
            'event_id': eid,
            'start_utc': su,
            'slate_date': str(et),
            'fetched_at': r.get('fetched_at'),
            'period': r.get('period'),
            'sec_remaining': r.get('sec_remaining'),
            'margin_home': r.get('margin_home'),
            'espn_wp_home': r.get('espn_wp_home'),
            'home_abbr': r.get('home_abbr'),
            'away_abbr': r.get('away_abbr'),
        })
    return pd.DataFrame(rows), finals


def match_finals(snaps, finals):
    rows = []
    if len(snaps) == 0:
        return pd.DataFrame()
    for eid, g in snaps.groupby('event_id'):
        if eid not in finals:
            continue
        hs, aw, _ = finals[eid]
        if hs is None or aw is None or hs == aw:
            continue
        final_home = hs > aw
        for _, r in g.iterrows():
            m = r['margin_home']
            if m is None or pd.isna(m) or m == 0:
                continue
            leader_home = m > 0
            wp = r.get('espn_wp_home')
            try:
                wp = float(wp)
            except Exception:
                wp = np.nan
            leader_wp = wp if leader_home else (1.0 - wp if not pd.isna(wp) else np.nan)
            rows.append({
                'event_id': eid,
                'slate_date': r['slate_date'],
                'fetched_at': r['fetched_at'],
                'period': r['period'],
                'sec_remaining': r['sec_remaining'],
                'abs_margin': abs(m),
                'leader_home': leader_home,
                'leader_wp': leader_wp,
                'leader_won': int(leader_home == final_home),
            })
    return pd.DataFrame(rows)


disc_snaps, disc_finals = load_live([ROOT / 'research/gb200_zero_miss/inputs/live_states_preholdout.jsonl'])
disc_lv = match_finals(disc_snaps, disc_finals)
hold_snaps, hold_finals = load_live([
    ROOT / 'research/live_game/capture/2026-12-28.jsonl',
    ROOT / 'research/live_game/capture/2026-12-29.jsonl',
])
hold_lv = match_finals(hold_snaps, hold_finals)

state_rules = []
for sec in (60, 120, 180, 300, 600, 900):
    for margin in (1, 3, 4, 7, 8, 10, 14):
        state_rules.append(('period>=4 & sec<=%d & abs_margin>=%d' % (sec, margin),
                            lambda lv, s=sec, m=margin: (lv['period'].fillna(0) >= 4) &
                            (lv['sec_remaining'].fillna(9999) <= s) & (lv['abs_margin'] >= m)))
for sec in (300, 600):
    for margin in (14, 17, 21):
        state_rules.append(('period>=3 & sec<=%d & abs_margin>=%d' % (sec, margin),
                            lambda lv, s=sec, m=margin: (lv['period'].fillna(0) >= 3) &
                            (lv['sec_remaining'].fillna(9999) <= s) & (lv['abs_margin'] >= m)))
for wp in (0.90, 0.95, 0.97, 0.99):
    state_rules.append(('leader_implied_wp>=%.2f' % wp,
                        lambda lv, w=wp: lv['leader_wp'].fillna(0) >= w))


def state_stats(lv, fnm):
    if len(lv) == 0:
        return dict(n_snapshots=0, n_events=0, snapshot_hit=None, event_hit=None)
    sub = lv[fnm(lv).fillna(False)]
    n = int(len(sub))
    ne = int(sub['event_id'].nunique())
    if n == 0:
        return dict(n_snapshots=0, n_events=0, snapshot_hit=None, event_hit=None)
    snap_hit = float(sub['leader_won'].mean())
    ev = sub.sort_values('fetched_at').groupby('event_id').first()
    ev_hit = float(ev['leader_won'].mean())
    k = int(ev['leader_won'].sum())
    wlo, whi = wilson(k, ne)
    return dict(
        n_snapshots=n, n_events=ne,
        snapshot_hit=round(snap_hit, 6), event_hit=round(ev_hit, 6),
        event_wilson_lo=round(wlo, 6), event_wilson_hi=round(whi, 6),
        n_slates=int(sub['slate_date'].nunique()),
    )


live_records = []
for rname, fnm in state_rules:
    d = state_stats(disc_lv, fnm)
    h = state_stats(hold_lv, fnm)
    rec = dict(
        family='live_state_nfl', sport='NFL', rule=rname,
        disc=d, hold=h,
        note='game-state measurement only; no leg-level live score/price join in extract',
    )
    live_records.append(rec)
    ledger.append(rec)

ref = disc_lv[(disc_lv['period'].fillna(0) >= 4) & (disc_lv['sec_remaining'].fillna(9999) <= 300) & (disc_lv['abs_margin'] >= 8)]
ref_events = ref.sort_values('fetched_at').groupby('event_id').first().reset_index()
live_per_slate = ref_events.groupby('slate_date')['event_id'].nunique().to_dict()
ref_h = hold_lv[(hold_lv['period'].fillna(0) >= 4) & (hold_lv['sec_remaining'].fillna(9999) <= 300) & (hold_lv['abs_margin'] >= 8)]
ref_events_h = ref_h.sort_values('fetched_at').groupby('event_id').first().reset_index() if len(ref_h) else pd.DataFrame()
live_per_slate_h = ref_events_h.groupby('slate_date')['event_id'].nunique().to_dict() if len(ref_events_h) else {}

live_summary = {
    'discovery_nonfinal_snapshots': int(len(disc_snaps)),
    'discovery_matched_snapshots': int(len(disc_lv)),
    'discovery_matched_events': int(disc_lv['event_id'].nunique()) if len(disc_lv) else 0,
    'discovery_dates': sorted(disc_lv['slate_date'].dropna().unique().tolist()) if len(disc_lv) else [],
    'holdout_nonfinal_snapshots': int(len(hold_snaps)),
    'holdout_matched_snapshots': int(len(hold_lv)),
    'holdout_matched_events': int(hold_lv['event_id'].nunique()) if len(hold_lv) else 0,
    'holdout_dates': sorted(hold_lv['slate_date'].dropna().unique().tolist()) if len(hold_lv) else [],
    'ref_state_definition': 'period>=4 & sec_remaining<=300 & abs_margin>=8',
    'ref_state_discovery_events_by_slate': {str(kk): int(v) for kk, v in live_per_slate.items()},
    'ref_state_holdout_events_by_slate': {str(kk): int(v) for kk, v in live_per_slate_h.items()},
    'top_states': sorted(live_records, key=lambda x: (x['disc']['n_events'] or 0, x['disc']['snapshot_hit'] or 0), reverse=True)[:12],
}

with open(OUT / 'supporting_ledger.jsonl', 'w') as f:
    for r in ledger:
        f.write(json.dumps(r, default=str) + '\n')

supporting_summary = {
    'kalshi_85_95_nfl': {
        'coverage': kalshi_cov,
        'overall': kalshi_overall,
        'by_leg_type': kalshi_by_legtype,
        'by_stat_family': kalshi_by_family,
        'by_side': kalshi_by_side,
        'by_ask_band': kalshi_by_ab,
        'variant_count_tested': int(len(kled)),
        'variants_n_ge_20': int((kled['n'] >= 20).sum()) if km else 0,
        'bh_sig_edge_q10_count': int(kled['bh_sig_edge_q10'].sum()) if km else 0,
        'bonf_sig_edge_count': int(kled['bonf_sig_edge'].sum()) if km else 0,
        'fold_dates': {str(kk): v for kk, v in kfold_dates.items()},
        'top_edge': kled.head(12).to_dict('records') if km else [],
        'bh_sig': kled[kled['bh_sig_edge_q10']].to_dict('records') if km else [],
        'per_slate_summary': kalshi_slate_summary,
    },
    'fs_historical_nfl': fs_summary,
    'live_states_nfl': live_summary,
    'supporting_variant_count': int(len(ledger)),
    'kalshi_variant_count': int(len(kled)),
    'fs_variant_count': int(len(fs_records)),
    'live_state_variant_count': int(len(live_records)),
}
with open(OUT / 'supporting_summary.json', 'w') as f:
    json.dump(supporting_summary, f, indent=1, default=str)

print('KALSHI 85-95 NFL rows:', len(kn), 'dates:', kn['date'].nunique(), 'tested variants:', len(kled),
      'BH sig:', int(kled['bh_sig_edge_q10'].sum()) if km else 0,
      'Bonf:', int(kled['bonf_sig_edge'].sum()) if km else 0)
print('Kalshi overall:', kalshi_overall)
print('Kalshi by leg_type:')
for lt, s in kalshi_by_legtype.items():
    print(' ', lt, s)
print('Kalshi by ask band:')
for lt, s in kalshi_by_ab.items():
    print(' ', lt, s)
print('\nKalshi top edge variants:')
if km:
    print(kled[['rule', 'n', 'hit', 'price', 'edge', 'p_edge_cons', 'q_bh_edge', 'folds_tested', 'folds_same_sign']].head(15).to_string(index=False))
print('\nFS historical high price:')
for r in fs_records:
    if r['n']:
        print(' ', r['rule'], 'n', r['n'], 'hit', r['hit'], 'ask', r['price'], 'edge', r['edge'], 'p', r['p_edge_cons'])
print('\nLIVE states discovery/holdout matched:', len(disc_lv), len(hold_lv),
      'events:', disc_lv['event_id'].nunique() if len(disc_lv) else 0, hold_lv['event_id'].nunique() if len(hold_lv) else 0)
print('interesting live states:')
for r in live_records:
    if (r['disc']['n_events'] or 0) >= 5:
        print(' ', r['rule'], '| D', r['disc'], '| H', r['hold'])
print('supporting variants total:', len(ledger))
