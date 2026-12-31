#!/usr/bin/env python3
"""GB200-019-R3 NCAAB C_frontier refill pass 3 -- ONE-PASS HOLDOUT SCORING.

Verifies frozen_manifest.sha256 then loads holdout rows only:
  - real_distinct_legs.parquet cbb, is_holdout==1, placed_date >= 2026-12-28
  - holdout_priced_legs.parquet (model-priced Kalshi shadow, Dec 28-29 2026)
Scores every frozen R3 rule once. No rule is added, removed or tuned here.
"""
import json, os, hashlib
from datetime import datetime, timezone
import numpy as np
import pandas as pd

WORK = os.path.dirname(os.path.abspath(__file__))
IN_ENV = os.environ.get('AGENT37_INPUT_DIR')
import sys
for p in [WORK, os.path.join(WORK, 'inputs')] + ([IN_ENV, os.path.join(IN_ENV, 'inputs')] if IN_ENV else []):
    if p and os.path.isdir(p) and p not in sys.path:
        sys.path.insert(0, p)
from gb200_019_r3_defs import *  # noqa

OUT = os.environ.get('AGENT37_OUTPUT_DIR') or WORK
os.makedirs(OUT, exist_ok=True)
LOG = []


def log(*a):
    s = ' '.join(str(x) for x in a)
    print(s)
    LOG.append(s)


# ---------------- verify frozen manifest ----------------
h_expected = open(inpath('frozen_manifest.sha256')).read().strip()
h_actual = hashlib.sha256(open(inpath('frozen_manifest.json'), 'rb').read()).hexdigest()
assert h_expected == h_actual, 'frozen manifest hash mismatch'
manifest = json.load(open(inpath('frozen_manifest.json')))
log('Manifest verified:', h_actual[:16], 'tickets:', len(manifest['frozen_tickets']),
    'legs:', len(manifest['frozen_legs']), 'holdout_start:', manifest['holdout_start'])

# ---------------- load holdout data only ----------------
real_all, h_pre, _ = load_real(True)
h_all = real_all.copy()
h_pre = h_pre.copy()
band_h = h_all[(h_all['price'] >= 0.80) & (h_all['price'] < 0.95)].copy()
band_h['n_tickets'] = pd.to_numeric(band_h['n_tickets'], errors='coerce')
band_h['lead_h'] = pd.to_numeric(band_h['lead_h'], errors='coerce')
band_h['is_live'] = band_h['live'] == True
band_h['mp'] = pd.to_numeric(band_h['cal_p'], errors='coerce').fillna(
    pd.to_numeric(band_h['model_p'], errors='coerce'))
band_h['cgap'] = band_h['mp'] - band_h['price']
u3h, fit = load_u3(True)
log('Holdout real all:', len(h_all), 'pregame:', len(h_pre),
    'dates:', h_pre['slate_date'].nunique(), 'games:', h_pre['game_key'].nunique(),
    'band80_95:', len(band_h))
log('Holdout U3 band:', len(u3h), 'dates:', u3h['slate_date'].nunique(),
    'games:', u3h['game_key'].nunique(), 'p_home available:', bool(u3h['p_home'].notna().any()))


def apply_price_spec(pool, spec):
    if spec.get('anchor') is not None and spec.get('rest') is not None:
        lo = min(spec['anchor'][0], spec['rest'][0])
        hi = spec['anchor'][1]
        return pool[(pool['price'] >= lo - 1e-9) & (pool['price'] < hi - 1e-9)]
    if spec.get('band') is not None:
        b = spec['band']
        return pool[(pool['price'] >= b[0] - 1e-9) & (pool['price'] < b[1] - 1e-9)]
    if spec.get('floor') is not None:
        return pool[pool['price'] >= spec['floor'] - 1e-9]
    return pool


def build_from_spec(df_gate, spec):
    if spec.get('anchor') is not None and spec.get('rest') is not None:
        return build_tiered_tickets(df_gate, int(spec['k']),
                                    spec['anchor'][0], spec['anchor'][1],
                                    spec['rest'][0], spec['rest'][1],
                                    rank=spec.get('rank', 'price'),
                                    max_per_game=int(spec.get('max_per_game', 1)))
    return build_tickets(df_gate, int(spec['k']),
                         floor=spec.get('floor'),
                         band=(tuple(spec['band']) if spec.get('band') else None),
                         rank=spec.get('rank', 'price'),
                         max_per_game=int(spec.get('max_per_game', 1)),
                         date_min_games=spec.get('date_min_games'),
                         one_per_family=spec.get('one_per_family'),
                         bottom=bool(spec.get('bottom', False)))


# Kalshi gate -> U3 holdout proxy (only gates expressible in holdout fields)
KAL_U3_MAP = {
    'all': 'all',
    'excl090_094': 'ask_excl090_094',
    'ask91_93': 'ask_91_93',
    'ask_not090': 'ask_not090',
    'ask_not094': 'ask_not094',
    'ask095': 'ask095',
    'game_legs_ge3': 'game_legs_ge3',
    'game_fams_ge2': 'game_fams_ge2',
    'game_fams_ge3': 'game_fams_ge3',
    'team_home': 'team_home',
    'team_away': 'team_away',
    'home_yes': 'home_yes',
    'home_no': 'home_no',
    'away_yes': 'away_yes',
    'away_no': 'away_no',
    'p_home_030_050': 'p_home_030_050',
    'delta_p_ge005': 'delta_p_ge005',
    'delta_p_ge020': 'delta_p_ge020',
    'abs_mm_5_10': 'abs_mm_5_10',
    'abs_mm_15_25': 'abs_mm_15_25',
    'abs_mm_ge25': 'abs_mm_ge25',
    'min_games_8_9': 'min_games_8_9',
    'game_legs_ge10': 'game_legs_ge10',
    'w1_q30': None, 'w1_q30_60': None, 'w1_ML': None, 'w1_Spread': None,
    'w1_Total': None, 'w1_notTotal': None, 'w1_yes': None, 'w1_no': None,
    'w1_excl090_094': None, 'w1_ask91_93': None,
    'bid_ge088': None, 'w1_game_legs_ge3': None,
}


def ticket_proxy_note(fam, gate):
    if fam == 'real_ticket_r3':
        return 'real holdout leg pool matching shape gate/floor/band'
    if fam == 'u3_ticket_r3':
        return 'U3 holdout leg pool matching shape gate/floor/band'
    if fam == 'kal_ticket_r3':
        if KAL_U3_MAP.get(gate):
            return f'U3 holdout proxy via gate {KAL_U3_MAP[gate]} (Kalshi width/bid/qmin not in holdout)'
        return 'n/a (Kalshi width/bid/qmin gate not in holdout)'
    return 'n/a (no 2026-12-28+ real-vig book rows)'


# ---------------- frozen tickets ----------------
ticket_results = []
for item in manifest['frozen_tickets']:
    spec = item['spec']
    fam = item['family']
    gate = spec['gate']
    rec = dict(id=item['id'], family=fam, source=item['source'],
               spec=json.dumps(spec, sort_keys=True),
               disc_n=item['disc_n'], disc_hits=item['disc_hits'],
               disc_p0=item['disc_p0'], disc_price=item['disc_price'],
               disc_payout_median=item['disc_payout_median'],
               disc_folds=item['disc_folds'], disc_p_cons=item['disc_p_cons'],
               disc_q_bh=item['disc_q_bh'],
               hold_ticket_n=0, hold_ticket_p0=np.nan,
               hold_ticket_payout_median=np.nan,
               proxy_note=ticket_proxy_note(fam, gate))
    if fam == 'real_ticket_r3':
        dg = h_pre[real_gate_mask(h_pre, gate)].copy()
        td = build_from_spec(dg, spec)
        rec['hold_ticket_n'] = int(len(td))
        rec['hold_ticket_p0'] = float(td['all_hit'].mean()) if len(td) else np.nan
        rec['hold_ticket_payout_median'] = float(td['payout'].median()) if len(td) else np.nan
        pool = apply_price_spec(dg, spec)
        st = leg_edge_stats(pool)
        rec.update({f'hold_leg_{k}': v for k, v in st.items()})
    elif fam == 'u3_ticket_r3':
        dg = u3h[u3_gate_mask(u3h, gate)].copy()
        td = build_from_spec(dg, spec)
        rec['hold_ticket_n'] = int(len(td))
        rec['hold_ticket_p0'] = float(td['all_hit'].mean()) if len(td) else np.nan
        rec['hold_ticket_payout_median'] = float(td['payout'].median()) if len(td) else np.nan
        pool = apply_price_spec(dg, spec)
        st = leg_edge_stats(pool)
        rec.update({f'hold_leg_{k}': v for k, v in st.items()})
    elif fam == 'kal_ticket_r3':
        g2 = KAL_U3_MAP.get(gate)
        if g2:
            dg = u3h[u3_gate_mask(u3h, g2)].copy()
            td = build_from_spec(dg, spec)
            rec['hold_ticket_n'] = int(len(td))
            rec['hold_ticket_p0'] = float(td['all_hit'].mean()) if len(td) else np.nan
            rec['hold_ticket_payout_median'] = float(td['payout'].median()) if len(td) else np.nan
            pool = apply_price_spec(dg, spec)
            st = leg_edge_stats(pool)
            rec.update({f'hold_leg_{k}': v for k, v in st.items()})
    ticket_results.append(rec)


# ---------------- frozen real legs ----------------
def real_hold_mask(df, spec):
    dim = spec['dimension']
    vals = spec['values']
    if dim == 'mtype2_x_side_x_band':
        mt, sd, lo, hi = vals
        return ((df['mtype2'] == mt) & (df['side'].astype(str) == sd) &
                (df['price'] >= float(lo)) & (df['price'] < float(hi)))
    if dim == 'n_tickets_x_band':
        lbl, lo, hi = vals
        m = (df['n_tickets'] == 2) if lbl == '==2' else (df['n_tickets'] >= 3)
        return m & (df['price'] >= float(lo)) & (df['price'] < float(hi))
    if dim == 'lead_missing_x_band':
        lbl, lo, hi = vals
        m = df['lead_h'].isna() if lbl == 'is null' else df['lead_h'].notna()
        return m & (df['price'] >= float(lo)) & (df['price'] < float(hi))
    if dim == 'price_exclusion':
        ex = [float(x) for x in vals]
        return ~df['price'].round(2).isin(ex)
    if dim == 'cgap_x_band':
        lbl, lo, hi = vals
        d = df['mp'] - df['price']
        if lbl == 'cgap>=0.03':
            m = d >= 0.03
        elif lbl == 'cgap<=-0.03':
            m = d <= -0.03
        else:
            m = d.abs() <= 0.02
        return m & (df['price'] >= float(lo)) & (df['price'] < float(hi))
    if dim == 'live_x_band':
        lo, hi = vals
        return ((df['is_live'] == True) &
                (df['price'] >= float(lo)) & (df['price'] < float(hi)))
    return pd.Series(False, index=df.index)


# ---------------- frozen U3 legs ----------------
def _parse_range_lbl(lbl, prefix):
    s = lbl.replace(prefix, '').strip()
    if s.startswith('<='):
        return None, float(s[2:])
    if s.startswith('>='):
        return float(s[2:]), None
    if s.startswith('<'):
        return None, float(s[1:])
    if s.startswith('>'):
        return float(s[1:]), None
    if '-' in s:
        a, b = s.split('-')
        return float(a), float(b)
    raise ValueError(lbl)


def u3_hold_mask(df, spec):
    dim = spec['dimension']
    vals = spec['values']
    if dim == 'p_home_bin':
        lo, hi = _parse_range_lbl(vals[0], 'p_home')
        if vals[0].startswith('p_home<='):
            return df['p_home'] <= hi
        if vals[0].startswith('p_home>='):
            return df['p_home'] >= lo
        return (df['p_home'] > lo) & (df['p_home'] <= hi)
    if dim == 'delta_p_bin':
        lbl = vals[0]
        if lbl.startswith('delta_p>='):
            return df['delta_p'] >= float(lbl.split('>=')[1])
        if lbl.startswith('delta_p<='):
            return df['delta_p'] <= float(lbl.split('<=')[1])
        if lbl.startswith('abs(delta_p)<='):
            return df['delta_p'].abs() <= float(lbl.split('<=')[1])
        return pd.Series(False, index=df.index)
    if dim == 'abs_mm_bin':
        lbl = vals[0]
        if lbl == 'abs_mm 15-25':
            return (df['abs_mm'] > 15) & (df['abs_mm'] <= 25)
        if lbl == 'abs_mm >=25':
            return df['abs_mm'] > 25
        return pd.Series(False, index=df.index)
    if dim == 'min_games_bin':
        return df['min_games'].isin(vals)
    if dim == 'kind_team_side':
        kind, tm, sd = vals
        return ((df['kind_l'] == kind) & (df['team_l'] == tm) &
                (df['side'].astype(str).str.upper() == sd))
    if dim == 'game_liquidity':
        if vals[0] == 'fams>=3':
            return df['game_fams'] >= 3
        if vals[0] == 'legs>=10':
            return df['game_legs'] >= 10
        return pd.Series(False, index=df.index)
    if dim == 'p_cal_bin':
        lbl = vals[0]
        if lbl.startswith('p_cal>='):
            return df['p_cal'] >= float(lbl.split('>=')[1])
        lo, hi = _parse_range_lbl(lbl, 'p_cal')
        if lbl.endswith('0.90-0.95'):
            return (df['p_cal'] >= lo) & (df['p_cal'] <= hi)
        return (df['p_cal'] >= lo) & (df['p_cal'] < hi)
    return pd.Series(False, index=df.index)


leg_results = []
for item in manifest['frozen_legs']:
    fam = item['family']
    rec = dict(id=item['id'], family=fam, rule=item['rule'],
               disc_n=item['disc_n'], disc_games=item['disc_games'],
               disc_hit=item['disc_hit'], disc_price=item['disc_price'],
               disc_edge=item['disc_edge'], disc_p=item['disc_p'],
               disc_folds=item['disc_folds'], disc_q_bh=item['disc_q_bh'])
    if fam == 'real_leg_r3':
        mask = real_hold_mask(band_h, item['spec'])
        st = leg_edge_stats(band_h[mask])
    elif fam == 'u3_leg_r3':
        mask = u3_hold_mask(u3h, item['spec'])
        st = leg_edge_stats(u3h[mask])
    else:
        st = leg_edge_stats(band_h.iloc[0:0])
    rec.update({f'hold_{k}': v for k, v in st.items()})
    leg_results.append(rec)


# ---------------- verdicts (fixed in manifest before holdout) ----------------
def verdict_ticket(rec):
    if rec['family'] == 'fs_ticket_r3':
        return 'INCONCLUSIVE'
    disc_edge = rec['disc_p0'] - rec['disc_price']
    hl_n = rec.get('hold_leg_n', 0)
    hl_edge = rec.get('hold_leg_edge', np.nan)
    if hl_n and hl_n >= 20 and pd.notna(hl_edge):
        if (disc_edge > 0 and hl_edge < 0) or (disc_edge < 0 and hl_edge > 0):
            return 'NOT CONFIRMED'
    if rec.get('hold_ticket_n', 0) >= 1 and disc_edge > 0 and rec.get('hold_ticket_p0', np.nan) == 0:
        return 'NOT CONFIRMED'
    folds = str(rec['disc_folds']).split('/')
    fold_stable = False
    if len(folds) == 2 and int(folds[1]) >= 2:
        fp, fv = int(folds[0]), int(folds[1])
        fold_stable = fp >= max(1, fv - 1)
    if (rec['disc_q_bh'] <= 0.10 and fold_stable and
            rec.get('hold_ticket_n', 0) >= 5 and
            rec.get('hold_ticket_p0', np.nan) >= rec['disc_p0'] - 0.05):
        return 'CONFIRMED'
    return 'INCONCLUSIVE'


def verdict_leg(rec):
    n = rec.get('hold_n', 0)
    he = rec.get('hold_edge', np.nan)
    de = rec['disc_edge']
    qualified = (rec['disc_q_bh'] <= 0.10)
    folds = str(rec['disc_folds']).split('/')
    fold_same = False
    if len(folds) == 2 and int(folds[1]) >= 2:
        fp, fv = int(folds[0]), int(folds[1])
        fold_same = (fp == fv) if de > 0 else (fp == 0)
    if n is None or n < 20 or pd.isna(he):
        return 'INCONCLUSIVE'
    if (de > 0 and he < 0) or (de < 0 and he > 0):
        return 'NOT CONFIRMED'
    if qualified and fold_same and abs(he) >= 0.005:
        return 'CONFIRMED'
    return 'INCONCLUSIVE'


for r in ticket_results:
    r['verdict'] = verdict_ticket(r)
for r in leg_results:
    r['verdict'] = verdict_leg(r)
ticket_results = [clean_rec(r) for r in ticket_results]
leg_results = [clean_rec(r) for r in leg_results]

tr = pd.DataFrame(ticket_results)
lr = pd.DataFrame(leg_results)

# ---------------- descriptive holdout calibration (no selection) ----------------
h_band = band_h.copy()
h_band['pb'] = pd.cut(h_band['price'], [0.80, 0.85, 0.88, 0.90, 0.92, 0.95],
                      labels=['0.80-0.85', '0.85-0.88', '0.88-0.90',
                              '0.90-0.92', '0.92-0.95'], right=False)
cal = []
for (pbl, mt), g in h_band.groupby(['pb', 'mtype2'], observed=True):
    st = leg_edge_stats(g)
    cal.append(clean_rec(dict(price_band=str(pbl), mtype2=str(mt), **st)))
cal_u3 = []
u3h['pb'] = pd.cut(u3h['price'], [0.80, 0.85, 0.88, 0.90, 0.92, 0.95],
                   labels=['0.80-0.85', '0.85-0.88', '0.88-0.90',
                           '0.90-0.92', '0.92-0.95'], right=False)
for pbl, g in u3h.groupby('pb', observed=True):
    st = leg_edge_stats(g)
    cal_u3.append(clean_rec(dict(price_band=str(pbl), **st)))

out = dict(
    created_utc=datetime.now(timezone.utc).isoformat(),
    manifest_sha256=h_actual,
    holdout_universe=dict(
        real_all_legs=int(len(h_all)), real_pregame_legs=int(len(h_pre)),
        real_dates=int(h_pre['slate_date'].nunique()),
        real_games=int(h_pre['game_key'].nunique()),
        real_band_80_95_legs=int(len(band_h)),
        u3_band_legs=int(len(u3h)), u3_dates=int(u3h['slate_date'].nunique()),
        u3_games=int(u3h['game_key'].nunique()),
        u3_p_home_available=bool(u3h['p_home'].notna().any()),
        kal_holdout_rows=0, fs_holdout_rows=0),
    ticket_verdicts=tr['verdict'].value_counts().to_dict(),
    leg_verdicts=lr['verdict'].value_counts().to_dict(),
    ticket_family_verdicts={str(fam): g['verdict'].value_counts().to_dict()
                            for fam, g in tr.groupby('family')},
    leg_family_verdicts={str(fam): g['verdict'].value_counts().to_dict()
                         for fam, g in lr.groupby('family')},
    tickets=ticket_results,
    legs=leg_results,
    holdout_calibration_real=cal,
    holdout_calibration_u3=cal_u3,
)
json.dump(out, open(f'{OUT}/holdout_eval.json', 'w'), indent=1, default=str)
tr.to_csv(f'{OUT}/holdout_tickets.csv', index=False)
lr.to_csv(f'{OUT}/holdout_legs.csv', index=False)

log('\nHoldout universe:', out['holdout_universe'])
log('Ticket verdicts:', out['ticket_verdicts'])
log('Ticket family verdicts:', out['ticket_family_verdicts'])
log('Leg verdicts:', out['leg_verdicts'])
log('Leg family verdicts:', out['leg_family_verdicts'])
log('\n--- Frozen REAL ticket shapes (top 15 by disc p_cons) ---')
rt_ = tr[tr.family == 'real_ticket_r3'].sort_values('disc_p_cons')
cols = ['id', 'spec', 'disc_n', 'disc_p0', 'disc_price', 'disc_payout_median',
        'disc_folds', 'disc_p_cons', 'hold_ticket_n', 'hold_ticket_p0',
        'hold_leg_n', 'hold_leg_hit', 'hold_leg_price', 'hold_leg_edge', 'verdict']
if len(rt_):
    log(rt_[cols].head(15).round(4).to_string(index=False))
log('\n--- Frozen U3 ticket shapes (top 15 by disc p_cons) ---')
ut_ = tr[tr.family == 'u3_ticket_r3'].sort_values('disc_p_cons')
if len(ut_):
    log(ut_[cols].head(15).round(4).to_string(index=False))
log('\n--- Frozen KALSHI ticket shapes (top 20 by disc p_cons) ---')
kt_ = tr[tr.family == 'kal_ticket_r3'].sort_values('disc_p_cons')
if len(kt_):
    log(kt_[cols].head(20).round(4).to_string(index=False))
log('\n--- Frozen FS ticket shapes ---')
fst_ = tr[tr.family == 'fs_ticket_r3']
if len(fst_):
    log(fst_[cols].round(4).to_string(index=False))
log('\n--- Frozen RL3 real leg rules ---')
rl_ = lr[lr.family == 'real_leg_r3']
if len(rl_):
    c2 = ['id', 'rule', 'disc_n', 'disc_games', 'disc_hit', 'disc_price', 'disc_edge',
          'disc_folds', 'disc_q_bh', 'hold_n', 'hold_games', 'hold_hit', 'hold_price',
          'hold_edge', 'hold_p', 'verdict']
    log(rl_[c2].round(4).to_string(index=False))
log('\n--- Frozen U3L leg rules ---')
ul_ = lr[lr.family == 'u3_leg_r3']
if len(ul_):
    c2 = ['id', 'rule', 'disc_n', 'disc_games', 'disc_hit', 'disc_price', 'disc_edge',
          'disc_folds', 'disc_q_bh', 'hold_n', 'hold_games', 'hold_hit', 'hold_price',
          'hold_edge', 'hold_p', 'verdict']
    log(ul_[c2].round(4).to_string(index=False))
log('\n--- Holdout real calibration (band x mtype2) ---')
log(pd.DataFrame(cal).round(4).to_string(index=False))
log('\n--- Holdout U3 calibration ---')
log(pd.DataFrame(cal_u3).round(4).to_string(index=False))
open(f'{OUT}/holdout_stdout.txt', 'w').write('\n'.join(LOG) + '\n')
print('DONE holdout; outputs in', OUT)
