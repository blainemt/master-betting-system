#!/usr/bin/env python3
"""GB200-019-R3 NCAAB C_frontier refill pass 3 -- DISCOVERY ONLY.

Reads ONLY pre-holdout NCAAB rows (all dates < 2026-12-28). Tests genuinely
NEW variants over new dimensions/gates/ticket structures and runs red-team
diagnostics of R2 headline candidates. Writes ledger, manifest + sha256,
summary, redteam, stdout log. No holdout rows are loaded here.
"""
import json, os, sys, hashlib
from datetime import datetime, timezone
import numpy as np
import pandas as pd

WORK = os.path.dirname(os.path.abspath(__file__))
IN_ENV = os.environ.get('AGENT37_INPUT_DIR')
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


# ---------------- load discovery data only ----------------
real_all, disc_pre, band_disc = load_real(False)
kal = load_kalshi()
fs = load_fs()
u3, fit = load_u3(False)

log('DISCOVERY REAL all:', len(real_all), 'pregame 80-95 ready:', len(disc_pre),
    'dates:', disc_pre['slate_date'].nunique(), 'games:', disc_pre['game_key'].nunique(),
    'band80_95_all:', len(band_disc))
log('KALSHI NCAAB:', len(kal), 'dates:', kal['slate_date'].nunique(),
    'games:', kal['game_key'].nunique())
log('FS NCAAB realvig >=.85:', len(fs), 'dates:', fs['slate_date'].nunique())
log('U3 NCAAB 80-95:', len(u3), 'dates:', u3['slate_date'].nunique(),
    'games:', u3['game_key'].nunique())

folds_real = fold_assign(disc_pre['slate_date'], 'fixed_real')
folds_kal = fold_assign(kal['slate_date'], 'tertile')
folds_fs = fold_assign(fs['slate_date'], 'season')
folds_u3 = fold_assign(u3['slate_date'], 'tertile')

# ---------------- collision inventory ----------------
prior_rules = set(json.load(open(inpath('prior_rules.json'))))
prior_specs = set()
seen_specs = set()
seen_rule_labels = set()


def _nz(x):
    if x is None:
        return None
    try:
        if pd.isna(x):
            return None
    except Exception:
        pass
    return x


def _num(x, nd=4):
    x = _nz(x)
    if x is None:
        return None
    try:
        return round(float(x), nd)
    except Exception:
        return None


def spec_key(source, gate, policy, floor, band, rank, max_per_game,
             date_min_games, one_per_family, bottom, k, anchor, rest):
    return json.dumps([
        str(source), str(gate), str(policy), _num(floor),
        None if band is None else [_num(band[0]), _num(band[1])],
        str(rank), int(max_per_game),
        None if _nz(date_min_games) is None else int(date_min_games),
        None if _nz(one_per_family) is None else str(one_per_family),
        bool(bottom), int(k),
        None if anchor is None else [_num(anchor[0]), _num(anchor[1])],
        None if rest is None else [_num(rest[0]), _num(rest[1])],
    ])


for fn in ['prior_r1_variants.csv', 'prior_r2_variants.csv']:
    try:
        p = pd.read_csv(inpath(fn))
    except Exception:
        continue
    for _, r in p.iterrows():
        fam = str(r.get('family', ''))
        if 'ticket' not in fam:
            continue
        src = str(r.get('source', ''))
        gate = str(r.get('gate', ''))
        pol = str(r.get('policy', ''))
        fl = _nz(r.get('floor'))
        lo, hi = _nz(r.get('band_lo')), _nz(r.get('band_hi'))
        band = None if (lo is None and hi is None) else [lo, hi]
        rank = str(r.get('rank', 'price')) if _nz(r.get('rank')) is not None else 'price'
        mpg = _num(r.get('max_per_game'))
        mpg = 1 if mpg is None else int(round(mpg))
        dmg = _nz(r.get('date_min_games'))
        opf = _nz(r.get('one_per_family'))
        bot = bool(r.get('bottom', False)) if _nz(r.get('bottom')) is not None else False
        kk = int(round(float(r.get('k'))))
        prior_specs.add(spec_key(src, gate, pol, fl, band, rank, mpg, dmg, opf, bot, kk, None, None))

ledger = []
vid = {}


def next_id(fam, prefix):
    vid[fam] = vid.get(fam, 0) + 1
    return f'{prefix}-{vid[fam]:03d}'


def add_ticket(family, prefix, source, gate, k, df, folds, gate_fn,
               floor=None, band=None, rank='price', max_per_game=1,
               date_min_games=None, one_per_family=None, bottom=False,
               anchor=None, rest=None, policy=None):
    df_gate = df[gate_fn(df, gate)].copy()
    if anchor is not None and rest is not None:
        td = build_tiered_tickets(df_gate, k, anchor[0], anchor[1], rest[0], rest[1],
                                  rank=rank, max_per_game=max_per_game)
        policy = policy or 'tiered_anchor'
    else:
        td = build_tickets(df_gate, k, floor=floor, band=band, rank=rank,
                           max_per_game=max_per_game, date_min_games=date_min_games,
                           one_per_family=one_per_family, bottom=bottom)
        if policy is None:
            policy = ('band_bottomk' if (bottom and band is not None)
                      else ('band_topk' if band is not None else 'floor_topk'))
    key = spec_key(source, gate, policy, floor, band, rank, max_per_game,
                   date_min_games, one_per_family, bottom, k, anchor, rest)
    if key in prior_specs:
        raise RuntimeError(f'COLLISION with prior ticket spec: {family} {key}')
    if key in seen_specs:
        return None
    seen_specs.add(key)
    st = eval_tickets(td, folds)
    rec = dict(family=family, id=next_id(family, prefix), source=source, gate=gate,
               policy=policy, floor=floor,
               band_lo=(band[0] if band else None), band_hi=(band[1] if band else None),
               rank=rank, max_per_game=max_per_game, date_min_games=date_min_games,
               one_per_family=one_per_family, bottom=bottom, k=k,
               anchor_lo=(anchor[0] if anchor else None),
               anchor_hi=(anchor[1] if anchor else None),
               rest_lo=(rest[0] if rest else None),
               rest_hi=(rest[1] if rest else None), **st)
    ledger.append(rec)
    return rec


def add_leg_rule(family, prefix, source, label, dimension, values, mask, sub, folds):
    label = str(label).strip()
    if label in prior_rules:
        raise RuntimeError(f'COLLISION with prior rule: {label}')
    if label in seen_rule_labels:
        return None
    seen_rule_labels.add(label)
    s = sub[mask]
    st = leg_edge_stats(s)
    if st['n'] < 15 or st['games'] < 3:
        return None
    s2 = s.copy()
    s2['fold'] = s2['slate_date'].map(folds)
    fs_ = []
    for f, g in s2.groupby('fold'):
        if len(g) < 5:
            continue
        fs_.append(float(g['hit'].mean() - g['price'].mean()))
    rec = dict(family=family, id=next_id(family, prefix), source=source,
               rule=label, dimension=dimension, op='and_eq', values=values, **st,
               p_cons=st['p'],
               folds_pos=sum(1 for x in fs_ if x > 0), folds_valid=len(fs_),
               min_fold_edge=(min(fs_) if fs_ else np.nan),
               fold_detail=';'.join(f'{x:+.3f}' for x in fs_))
    ledger.append(rec)
    return rec


# ============================================================
# 1. KAL3: Kalshi 85-95 new gates / bands / tiered-anchor shapes
# ============================================================
kal_new_gates = ['w1_q30', 'w1_q30_60', 'w1_ML', 'w1_Spread', 'w1_Total',
                 'w1_notTotal', 'w1_yes', 'w1_no', 'w1_excl090_094',
                 'w1_ask91_93', 'excl090_094', 'ask91_93', 'ask_not090',
                 'ask_not094', 'ask095', 'bid_ge088', 'game_legs_ge3',
                 'game_fams_ge2', 'game_fams_ge3', 'w1_game_legs_ge3']

# existing gate all -> new floors only
for fl in [0.86, 0.89, 0.91, 0.93, 0.94]:
    for k in [1, 2, 3, 4]:
        add_ticket('kal_ticket_r3', 'K3', 'kalshi85_95_ncaab', 'all', k, kal,
                   folds_kal, kal_gate_mask, floor=fl)
for gate in kal_new_gates:
    for fl in [0.90, 0.92]:
        for k in [2, 3, 4]:
            add_ticket('kal_ticket_r3', 'K3', 'kalshi85_95_ncaab', gate, k, kal,
                       folds_kal, kal_gate_mask, floor=fl)
for gate in ['w1_q30', 'w1_ML', 'w1_Spread', 'w1_excl090_094', 'excl090_094',
             'ask91_93', 'bid_ge088', 'game_fams_ge3']:
    for fl in [0.86, 0.88, 0.94]:
        for k in [2, 3, 4]:
            add_ticket('kal_ticket_r3', 'K3', 'kalshi85_95_ncaab', gate, k, kal,
                       folds_kal, kal_gate_mask, floor=fl)

kal_band_gates3 = ['all', 'w1_excl090_094', 'excl090_094', 'ask91_93',
                   'game_fams_ge3', 'w1_q30']
kal_new_bands3 = [(0.89, 0.91), (0.92, 0.94), (0.90, 0.94), (0.91, 0.94)]
for gate in kal_band_gates3:
    for band in kal_new_bands3:
        for k in [2, 3]:
            add_ticket('kal_ticket_r3', 'K3', 'kalshi85_95_ncaab', gate, k, kal,
                       folds_kal, kal_gate_mask, band=band)
for gate in ['all', 'w1_excl090_094', 'excl090_094']:
    add_ticket('kal_ticket_r3', 'K3', 'kalshi85_95_ncaab', gate, 4, kal,
               folds_kal, kal_gate_mask, band=(0.90, 0.94))

kal_tiers = [(0.92, 0.85), (0.93, 0.88), (0.94, 0.88), (0.90, 0.85)]
for gate in ['all', 'w1_excl090_094', 'excl090_094', 'ask91_93', 'w1_ask91_93']:
    for (alo, rlo) in kal_tiers:
        for k in [2, 3, 4]:
            add_ticket('kal_ticket_r3', 'K3', 'kalshi85_95_ncaab', gate, k, kal,
                       folds_kal, kal_gate_mask, anchor=[alo, 1.01], rest=[rlo, alo])

# ============================================================
# 2. U3T3: model-priced Kalshi NCAAB ticket shapes
# ============================================================
for fl in [0.86, 0.89, 0.91, 0.93, 0.94]:
    for k in [1, 2, 3, 4]:
        add_ticket('u3_ticket_r3', 'U3', 'u3_shadow_ncaab_80_95', 'all', k, u3,
                   folds_u3, u3_gate_mask, floor=fl)

u3_new_gates = ['ask_excl090_094', 'ask_91_93', 'team_home', 'team_away',
                'home_yes', 'home_no', 'away_yes', 'away_no', 'p_home_ge90',
                'p_home_030_050', 'delta_p_ge005', 'delta_p_ge020',
                'abs_mm_5_10', 'abs_mm_15_25', 'abs_mm_ge25',
                'min_games_8_9', 'game_fams_ge3', 'game_legs_ge10',
                'spread_home_yes']
for gate in u3_new_gates:
    for fl in [0.90, 0.92]:
        for k in [2, 3, 4]:
            add_ticket('u3_ticket_r3', 'U3', 'u3_shadow_ncaab_80_95', gate, k, u3,
                       folds_u3, u3_gate_mask, floor=fl)
for gate in ['ask_excl090_094', 'team_home', 'p_home_ge90', 'delta_p_ge005',
             'ask_91_93', 'abs_mm_15_25', 'min_games_8_9', 'game_fams_ge3']:
    for fl in [0.86, 0.88, 0.94]:
        for k in [2, 3, 4]:
            add_ticket('u3_ticket_r3', 'U3', 'u3_shadow_ncaab_80_95', gate, k, u3,
                       folds_u3, u3_gate_mask, floor=fl)

u3_band_gates3 = ['all', 'ask_excl090_094', 'team_home', 'p_home_ge90',
                  'delta_p_ge005', 'game_fams_ge3']
u3_new_bands3 = [(0.89, 0.91), (0.90, 0.94), (0.92, 0.95), (0.90, 0.92), (0.85, 0.88)]
for gate in u3_band_gates3:
    for band in u3_new_bands3:
        for k in [2, 3]:
            add_ticket('u3_ticket_r3', 'U3', 'u3_shadow_ncaab_80_95', gate, k, u3,
                       folds_u3, u3_gate_mask, band=band)
for gate in ['all', 'ask_excl090_094', 'team_home']:
    for band in [(0.90, 0.94), (0.92, 0.95)]:
        add_ticket('u3_ticket_r3', 'U3', 'u3_shadow_ncaab_80_95', gate, 4, u3,
                   folds_u3, u3_gate_mask, band=band)

u3_tiers = [(0.92, 0.85), (0.93, 0.88), (0.94, 0.88), (0.90, 0.85)]
for gate in ['all', 'ask_excl090_094', 'team_home', 'p_home_ge90']:
    for (alo, rlo) in u3_tiers:
        for k in [2, 3, 4]:
            add_ticket('u3_ticket_r3', 'U3', 'u3_shadow_ncaab_80_95', gate, k, u3,
                       folds_u3, u3_gate_mask, anchor=[alo, 1.01], rest=[rlo, alo])

for gate in ['all', 'ask_excl090_094', 'team_home']:
    for band in [(0.90, 0.95), (0.90, 0.93), (0.85, 0.90)]:
        for k in [2, 3]:
            add_ticket('u3_ticket_r3', 'U3', 'u3_shadow_ncaab_80_95', gate, k, u3,
                       folds_u3, u3_gate_mask, band=band, bottom=True)

# ============================================================
# 3. RTC3: real NCAAB ticket shapes
# ============================================================
for gate in ['not_moneyline_not_total', 'n_tickets_ge3', 'n_tickets_eq2',
             'n_tickets_le2', 'price_not090_094', 'not_moneyline_yes',
             'not_moneyline_no']:
    for fl in [0.88, 0.90, 0.92]:
        for k in [2, 3, 4]:
            add_ticket('real_ticket_r3', 'R3', 'real_pregame_ncaab', gate, k,
                       disc_pre, folds_real, real_gate_mask, floor=fl)
for gate in ['not_moneyline_not_total', 'n_tickets_ge3', 'price_not090_094', 'not_moneyline_yes']:
    for fl in [0.86, 0.94]:
        for k in [2, 3, 4]:
            add_ticket('real_ticket_r3', 'R3', 'real_pregame_ncaab', gate, k,
                       disc_pre, folds_real, real_gate_mask, floor=fl)
for gate in ['all', 'not_moneyline', 'alt_or_ml', 'not_total']:
    for fl in [0.87, 0.94]:
        for k in [1, 2, 3, 4]:
            add_ticket('real_ticket_r3', 'R3', 'real_pregame_ncaab', gate, k,
                       disc_pre, folds_real, real_gate_mask, floor=fl)

rtc_band_gates3 = ['all', 'not_moneyline', 'not_moneyline_not_total',
                   'n_tickets_ge3', 'price_not090_094', 'n_tickets_eq2']
rtc_new_bands3 = [(0.87, 0.93), (0.89, 0.91), (0.90, 0.94), (0.91, 0.93), (0.87, 0.90)]
for gate in rtc_band_gates3:
    for band in rtc_new_bands3:
        for k in [2, 3]:
            add_ticket('real_ticket_r3', 'R3', 'real_pregame_ncaab', gate, k,
                       disc_pre, folds_real, real_gate_mask, band=band)
for gate in ['all', 'not_moneyline', 'price_not090_094']:
    add_ticket('real_ticket_r3', 'R3', 'real_pregame_ncaab', gate, 4,
               disc_pre, folds_real, real_gate_mask, band=(0.90, 0.94))

rtc_tiers = [(0.92, 0.85), (0.93, 0.88), (0.94, 0.88), (0.90, 0.85)]
for gate in ['all', 'not_moneyline', 'alt_or_ml', 'n_tickets_ge3', 'price_not090_094']:
    for (alo, rlo) in rtc_tiers:
        for k in [2, 3, 4]:
            add_ticket('real_ticket_r3', 'R3', 'real_pregame_ncaab', gate, k,
                       disc_pre, folds_real, real_gate_mask, anchor=[alo, 1.01],
                       rest=[rlo, alo])

# ============================================================
# 4. FS3: supporting real-vig book shapes (no holdout)
# ============================================================
for (alo, rlo) in [(0.92, 0.85), (0.93, 0.88), (0.94, 0.88), (0.90, 0.85)]:
    for k in [2, 3, 4]:
        add_ticket('fs_ticket_r3', 'FS3', 'fs_book_realvig_ncaab', 'all', k,
                   fs, folds_fs, lambda df, g: pd.Series(True, index=df.index),
                   anchor=[alo, 1.01], rest=[rlo, alo])
for band in [(0.90, 0.93), (0.88, 0.92)]:
    for k in [2, 3]:
        add_ticket('fs_ticket_r3', 'FS3', 'fs_book_realvig_ncaab', 'all', k,
                   fs, folds_fs, lambda df, g: pd.Series(True, index=df.index),
                   band=band)
for fl in [0.86, 0.93]:
    for k in [2, 3, 4]:
        add_ticket('fs_ticket_r3', 'FS3', 'fs_book_realvig_ncaab', 'all', k,
                   fs, folds_fs, lambda df, g: pd.Series(True, index=df.index),
                   floor=fl)

# ============================================================
# 5. RL3: real NCAAB new leg rules (new band x side/mtype/n_tickets/lead/cgap)
# ============================================================
for mt in ['alt_spread', 'total', 'moneyline', 'spread']:
    for sd in ['yes', 'no']:
        for blbl, lo, hi in [('0.85-0.88', 0.85, 0.88), ('0.90-0.92', 0.90, 0.92),
                             ('0.92-0.95', 0.92, 0.95)]:
            label = f'mtype2={mt} AND side={sd} AND price={blbl}'
            mask = ((band_disc['mtype2'] == mt) &
                    (band_disc['side'].astype(str) == sd) &
                    (band_disc['price'] >= lo) & (band_disc['price'] < hi))
            add_leg_rule('real_leg_r3', 'RL3', 'real_all_ncaab_80_95', label,
                         'mtype2_x_side_x_band', [mt, sd, lo, hi], mask,
                         band_disc, folds_real)

for lbl, m in [('==2', band_disc['n_tickets'] == 2),
               ('>=3', band_disc['n_tickets'] >= 3)]:
    for blbl, lo, hi in [('0.85-0.90', 0.85, 0.90), ('0.90-0.92', 0.90, 0.92),
                         ('0.92-0.95', 0.92, 0.95)]:
        label = f'n_tickets {lbl} AND price={blbl}'
        add_leg_rule('real_leg_r3', 'RL3', 'real_all_ncaab_80_95', label,
                     'n_tickets_x_band', [lbl, lo, hi],
                     m & (band_disc['price'] >= lo) & (band_disc['price'] < hi),
                     band_disc, folds_real)

lead_s = pd.to_numeric(band_disc['lead_h'], errors='coerce')
for lbl, m in [('is null', lead_s.isna()), ('notnull', lead_s.notna())]:
    for blbl, lo, hi in [('0.85-0.90', 0.85, 0.90), ('0.90-0.95', 0.90, 0.95)]:
        label = f'lead_h {lbl} AND price={blbl}'
        add_leg_rule('real_leg_r3', 'RL3', 'real_all_ncaab_80_95', label,
                     'lead_missing_x_band', [lbl, lo, hi],
                     m & (band_disc['price'] >= lo) & (band_disc['price'] < hi),
                     band_disc, folds_real)

add_leg_rule('real_leg_r3', 'RL3', 'real_all_ncaab_80_95',
             'price not in {0.90,0.94} AND price=0.80-0.95',
             'price_exclusion', [0.90, 0.94],
             ~band_disc['price'].round(2).isin([0.90, 0.94]),
             band_disc, folds_real)

cgap_d = band_disc['mp'] - band_disc['price']
for lbl, m in [('cgap>=0.03', cgap_d >= 0.03), ('cgap<=-0.03', cgap_d <= -0.03),
               ('abs(cgap)<=0.02', cgap_d.abs() <= 0.02)]:
    label = f'{lbl} AND price=0.85-0.90'
    add_leg_rule('real_leg_r3', 'RL3', 'real_all_ncaab_80_95', label,
                 'cgap_x_band', [lbl, 0.85, 0.90],
                 m & (band_disc['price'] >= 0.85) & (band_disc['price'] < 0.90),
                 band_disc, folds_real)
add_leg_rule('real_leg_r3', 'RL3', 'real_all_ncaab_80_95',
             'live_all AND price=0.85-0.90', 'live_x_band', [0.85, 0.90],
             (band_disc['is_live'] == True) &
             (band_disc['price'] >= 0.85) & (band_disc['price'] < 0.90),
             band_disc, folds_real)

# ============================================================
# 6. U3L3: U3 model-priced new leg rules
# ============================================================
def add_u3_leg_rule(label, dimension, values, mask):
    return add_leg_rule('u3_leg_r3', 'U3L', 'u3_shadow_ncaab_80_95', label,
                        dimension, values, mask, u3, folds_u3)


ph = u3['p_home']
for lbl, m in [('p_home<=0.10', ph <= 0.10),
               ('p_home 0.10-0.30', (ph > 0.10) & (ph <= 0.30)),
               ('p_home 0.30-0.50', (ph > 0.30) & (ph <= 0.50)),
               ('p_home 0.50-0.70', (ph > 0.50) & (ph <= 0.70)),
               ('p_home 0.70-0.90', (ph > 0.70) & (ph <= 0.90)),
               ('p_home>=0.90', ph >= 0.90)]:
    add_u3_leg_rule(lbl, 'p_home_bin', [lbl], m)

dp = u3['delta_p']
for lbl, m in [('delta_p>=0.005', dp >= 0.005), ('delta_p>=0.02', dp >= 0.02),
               ('delta_p<=-0.02', dp <= -0.02),
               ('abs(delta_p)<=0.005', dp.abs() <= 0.005)]:
    add_u3_leg_rule(lbl, 'delta_p_bin', [lbl], m)

mm = u3['abs_mm']
for lbl, m in [('abs_mm 15-25', (mm > 15) & (mm <= 25)),
               ('abs_mm >=25', mm > 25)]:
    add_u3_leg_rule(lbl, 'abs_mm_bin', [lbl], m)

add_u3_leg_rule('min_games in {8,9}', 'min_games_bin', [8, 9],
                u3['min_games'].isin([8, 9]))
for kind in ['SPREAD', 'GAME']:
    for tm in ['home', 'away']:
        for sd in ['YES', 'NO']:
            label = f'kind={kind} AND team={tm} AND side={sd}'
            m = ((u3['kind_l'] == kind) & (u3['team_l'] == tm) &
                 (u3['side'].astype(str).str.upper() == sd))
            add_u3_leg_rule(label, 'kind_team_side', [kind, tm, sd], m)
add_u3_leg_rule('game_fams>=3', 'game_liquidity', ['fams>=3'], u3['game_fams'] >= 3)
add_u3_leg_rule('game_legs>=10', 'game_liquidity', ['legs>=10'], u3['game_legs'] >= 10)
pcal = u3['p_cal']
for lbl, m in [('p_cal 0.85-0.90', (pcal >= 0.85) & (pcal < 0.90)),
               ('p_cal 0.90-0.95', (pcal >= 0.90) & (pcal <= 0.95)),
               ('p_cal >=0.95', pcal >= 0.95)]:
    add_u3_leg_rule(lbl, 'p_cal_bin', [lbl], m)

# ---------------- multiplicity correction ----------------
led = pd.DataFrame(ledger)
for fam, g in led.groupby('family'):
    p = np.where(g['p_cons'].isna(), 1.0, g['p_cons'].to_numpy(dtype=float))
    led.loc[g.index, 'q_bh_family'] = bh_q(p)
    led.loc[g.index, 'bonf_p_family'] = np.minimum(1.0, p * len(g))
p_all = np.where(led['p_cons'].isna(), 1.0, led['p_cons'].to_numpy(dtype=float))
led['q_bh_global'] = bh_q(p_all)
led['bonf_p_global'] = np.minimum(1.0, p_all * len(led))

# ============================================================
# 7. RED-TEAM diagnostics (discovery only)
# ============================================================
redteam = {}

# --- RT1: R2 K2-346 (w1, band 0.90-0.93, k=3) ---
d_k2 = kal[kal_gate_mask(kal, 'w1')].copy()
d_k2 = d_k2[(d_k2['price'] >= 0.90 - 1e-9) & (d_k2['price'] < 0.93 - 1e-9)].copy()
base_k2 = build_tickets(d_k2, 3, band=None, rank='price', max_per_game=1)
base_k2['season'] = np.where(pd.to_datetime(base_k2['date']) >= pd.Timestamp('2026-09-01'),
                             '2026-27', '2025-26')
season_tickets = {}
for s, g in base_k2.groupby('season'):
    season_tickets[s] = clean_rec(dict(
        n=int(len(g)), p0=float(g['all_hit'].mean()),
        mean_implied=float(g['implied'].mean()),
        edge=float((g['all_hit'] - g['implied']).mean()),
        payout_median=float(g['payout'].median())))
pool = d_k2
pool_season = {}
for s, g in pool.groupby(np.where(pd.to_datetime(pool['slate_date']) >= pd.Timestamp('2026-09-01'),
                                  '2026-27', '2025-26')):
    pool_season[s] = clean_rec(dict(
        n=int(len(g)), hit=float(g['hit'].mean()), ask=float(g['ask'].mean()),
        edge_ask=float((g['hit'] - g['ask']).mean()),
        mid=float(g['mid'].mean()), edge_mid=float((g['hit'] - g['mid']).mean()),
        bid=float(g['bid'].mean()), edge_bid=float((g['hit'] - g['bid']).mean())))
byfam = {}
for fam, g in pool.groupby('stat_family'):
    byfam[str(fam)] = clean_rec(dict(n=int(len(g)), hit=float(g['hit'].mean()),
                                     ask=float(g['ask'].mean()),
                                     edge=float((g['hit'] - g['ask']).mean())))
byask = {}
for a, g in pool.groupby(pool['ask'].round(2)):
    byask[str(a)] = clean_rec(dict(n=int(len(g)), hit=float(g['hit'].mean()),
                                   edge=float((g['hit'] - g['ask']).mean())))
# date leave-one-out and top date
byd = base_k2.groupby('date')['all_hit'].agg(['sum', 'size'])
k2_hits = int(base_k2['all_hit'].sum()); k2_n = len(base_k2)
loso_k2 = ((k2_hits - byd['sum']) / (k2_n - byd['size'])).astype(float)
# remove top-hit date
top_date = byd.sort_values(['sum', 'size'], ascending=[False, False]).index[0]
rem = base_k2[base_k2['date'] != top_date]
# tie-break sensitivity (200 random tie orders among equal price per date)
tie_p0, tie_edge, tie_binom_p = [], [], []
tie_cols = list(d_k2.columns)
rng_tie = np.random.default_rng(RNG_SEED)
for s in range(200):
    dd = d_k2.copy()
    dd['_u'] = rng_tie.random(len(dd))
    dd = dd.sort_values(['slate_date', 'price', '_u'], ascending=[True, False, True], kind='mergesort')
    td = build_tickets(dd.drop(columns=['_u']), 3, band=(0.90, 0.93), rank='price', max_per_game=1)
    # build_tickets with floor/band re-filters ok; use dd directly already filtered
    if len(td) == 0:
        continue
    hp = int(td['all_hit'].sum()); nn = len(td)
    mi = float(td['implied'].mean())
    tie_p0.append(hp / nn)
    tie_edge.append(float((td['all_hit'] - td['implied']).mean()))
    from scipy.stats import binom as _binom
    tie_binom_p.append(float(_binom.sf(hp - 1, nn, np.clip(mi, 1e-6, 1 - 1e-6))))
tie_p0 = np.array(tie_p0); tie_edge = np.array(tie_edge); tie_binom_p = np.array(tie_binom_p)
redteam['rt_k2_346'] = clean_rec(dict(
    base_n=int(k2_n), base_hits=int(k2_hits), base_p0=float(k2_hits / k2_n),
    base_implied=float(base_k2['implied'].mean()),
    base_edge=float((base_k2['all_hit'] - base_k2['implied']).mean()),
    base_payout_median=float(base_k2['payout'].median()),
    pool_n=int(len(pool)), pool_games=int(pool['game_key'].nunique()),
    pool_hit=float(pool['hit'].mean()), pool_ask=float(pool['ask'].mean()),
    pool_mid=float(pool['mid'].mean()), pool_bid=float(pool['bid'].mean()),
    pool_edge_ask=float((pool['hit'] - pool['ask']).mean()),
    pool_edge_mid=float((pool['hit'] - pool['mid']).mean()),
    pool_edge_bid=float((pool['hit'] - pool['bid']).mean()),
    pool_seasons=pool_season, ticket_seasons=season_tickets,
    by_family=byfam, by_ask=byask,
    top_date=str(top_date), top_date_hit_share=float(byd.loc[top_date, 'sum'] / k2_hits),
    loso_p0_min=float(loso_k2.min()), loso_p0_max=float(loso_k2.max()),
    remove_top_date=clean_rec(dict(n=int(len(rem)), p0=float(rem['all_hit'].mean()),
                                   edge=float((rem['all_hit'] - rem['implied']).mean()))),
    tie_random_seeds=int(len(tie_edge)),
    tie_p0_mean=float(tie_p0.mean()), tie_p0_min=float(tie_p0.min()),
    tie_p0_max=float(tie_p0.max()),
    tie_edge_mean=float(tie_edge.mean()), tie_edge_min=float(tie_edge.min()),
    tie_edge_max=float(tie_edge.max()),
    tie_pos_share=float((tie_edge > 0).mean()),
    tie_binom_p_median=float(np.median(tie_binom_p)),
    tie_binom_p05_share=float((tie_binom_p <= 0.05).mean()),
))

# --- RT2: R2 RT2-021 not_moneyline floor 0.88 k=4 ---
rt2_pool = disc_pre[disc_pre['mtype2'] != 'moneyline'].copy()
rt2_pool = rt2_pool[rt2_pool['price'] >= 0.88 - 1e-9]
rt2_td = build_tickets(disc_pre[disc_pre['mtype2'] != 'moneyline'], 4, floor=0.88,
                       rank='price', max_per_game=1)
rt2_leg = leg_edge_stats(rt2_pool)
byrt = rt2_td.groupby('date')['all_hit'].agg(['sum', 'size'])
rt_hits = int(rt2_td['all_hit'].sum()); rt_n = len(rt2_td)
rt_loso = ((rt_hits - byrt['sum']) / (rt_n - byrt['size'])).astype(float)
rt_top = byrt.sort_values(['sum', 'size'], ascending=[False, False]).index[0]
rt_rem = rt2_td[rt2_td['date'] != rt_top]
redteam['rt_rt2021_not_moneyline_f088_k4'] = clean_rec(dict(
    ticket_n=int(rt_n), ticket_hits=int(rt_hits), p0=float(rt_hits / rt_n),
    implied=float(rt2_td['implied'].mean()),
    edge=float((rt2_td['all_hit'] - rt2_td['implied']).mean()),
    payout_median=float(rt2_td['payout'].median()),
    dates=[str(d) for d in rt2_td['date'].tolist()],
    loso_p0_min=float(rt_loso.min()), loso_p0_max=float(rt_loso.max()),
    top_date=str(rt_top), top_date_hit_share=float(byrt.loc[rt_top, 'sum'] / rt_hits),
    remove_top_date=clean_rec(dict(n=int(len(rt_rem)), p0=float(rt_rem['all_hit'].mean()))),
    leg_pool_n=rt2_leg['n'], leg_pool_games=rt2_leg['games'],
    leg_pool_hit=rt2_leg['hit'], leg_pool_price=rt2_leg['price'],
    leg_pool_edge=rt2_leg['edge'], leg_pool_p=rt2_leg['p'],
))

# --- RT3: R2 U3T-224 / U3T-076 100% cells ---
u3_rt224 = build_tickets(u3, 3, band=(0.90, 0.93), rank='price', max_per_game=1)
u3_rt076 = build_tickets(u3[u3['cgap'] >= 0], 4, floor=0.88, rank='price', max_per_game=1)


def summarize_td(td):
    n = len(td)
    return clean_rec(dict(
        n=n, hits=int(td['all_hit'].sum()) if n else 0,
        p0=float(td['all_hit'].mean()) if n else None,
        implied=float(td['implied'].mean()) if n else None,
        edge=float((td['all_hit'] - td['implied']).mean()) if n else None,
        payout_median=float(td['payout'].median()) if n else None,
        dates=[str(x) for x in td['date'].tolist()] if n else [],
    ))


redteam['rt_u3_100_cells'] = dict(
    rt224=summarize_td(u3_rt224),
    rt076=summarize_td(u3_rt076),
    note='R2 holdout scored these as NOT CONFIRMED (ticket 2/0.500; pool -2.70pp / -4.62pp).',
)

# --- RT4: R2 RL2-002 alt_spread side=no 0.90-0.95 ---
m_rl2 = ((band_disc['mtype2'] == 'alt_spread') &
         (band_disc['side'].astype(str) == 'no') &
         (band_disc['price'] >= 0.90) & (band_disc['price'] < 0.95))
sub_rl2 = band_disc[m_rl2].copy()
st_rl2 = leg_edge_stats(sub_rl2)
sub_rl2['fold'] = sub_rl2['slate_date'].map(folds_real)
fold_e = {}
for f, g in sub_rl2.groupby('fold'):
    fold_e[str(f)] = clean_rec(dict(n=int(len(g)), hit=float(g['hit'].mean()),
                                    price=float(g['price'].mean()),
                                    edge=float((g['hit'] - g['price']).mean())))
date_edges = pd.Series({d: float(g['hit'].mean() - g['price'].mean())
                        for d, g in sub_rl2.groupby('slate_date')})
redteam['rt_rl2_002'] = clean_rec(dict(
    n=int(st_rl2['n']), games=int(st_rl2['games']), hit=st_rl2['hit'],
    price=st_rl2['price'], edge=st_rl2['edge'],
    p_cluster=st_rl2['p_cluster'], p_binom=st_rl2['p_binom'], p=st_rl2['p'],
    fold_edges=fold_e, dates=int(sub_rl2['slate_date'].nunique()),
    date_edge_min=float(date_edges.min()), date_edge_max=float(date_edges.max()),
    date_edge_pos_share=float((date_edges > 0).mean()),
    note='R2 holdout n=39 hit 87.2% vs price 91.8% (-4.64pp) = NOT CONFIRMED.',
))

# --- RT5: R2 K2-346 raw-width audit (re-confirm cent-rounding issue) ---
w_raw = (kal['ask'] - kal['bid'])
kal_gate_audit = dict(
    raw_le_1c=int((w_raw <= 0.01 + 1e-9).sum()),
    rounded_le_1c=int((np.round(kal['width'], 4) <= 0.01 + 1e-9).sum()),
    raw_le_2c=int((w_raw <= 0.02 + 1e-9).sum()),
    rounded_le_2c=int((np.round(kal['width'], 4) <= 0.02 + 1e-9).sum()),
)
redteam['kal_width_audit_r3'] = kal_gate_audit

# ---------------- freeze manifest ----------------
led = led.reset_index(drop=True)


def ticket_spec_row(r):
    return dict(
        gate=r['gate'], policy=r['policy'],
        floor=(None if _nz(r.get('floor')) is None else float(r['floor'])),
        band=(None if _nz(r.get('band_lo')) is None else [float(r['band_lo']), float(r['band_hi'])]),
        rank=str(r.get('rank', 'price')), k=int(r['k']),
        max_per_game=int(r.get('max_per_game', 1)),
        date_min_games=(None if _nz(r.get('date_min_games')) is None else int(r['date_min_games'])),
        one_per_family=(None if _nz(r.get('one_per_family')) is None else str(r['one_per_family'])),
        bottom=bool(r.get('bottom', False)),
        anchor=(None if _nz(r.get('anchor_lo')) is None else [float(r['anchor_lo']), float(r['anchor_hi'])]),
        rest=(None if _nz(r.get('rest_lo')) is None else [float(r['rest_lo']), float(r['rest_hi'])]),
    )


frozen_tickets = []
rt = led[led.family == 'real_ticket_r3']
rt_sel = pd.concat([rt[rt.n >= 5],
                    rt[(rt.n >= 3) & (rt.n < 5)].sort_values('p_cons').head(10)],
                   ignore_index=True).drop_duplicates('id')
for _, r in rt_sel.iterrows():
    frozen_tickets.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source, spec=ticket_spec_row(r),
        disc_n=int(r.n), disc_hits=int(r.hits), disc_p0=float(r.p0),
        disc_price=float(r.mean_implied), disc_payout_median=float(r.payout_median),
        disc_folds=f'{int(r.folds_pos)}/{int(r.folds_valid)}',
        disc_p_cons=float(r.p_cons), disc_q_bh=float(r.q_bh_family))))

ut = led[led.family == 'u3_ticket_r3']
ut_sel = pd.concat([ut[ut.n >= 5],
                    ut[(ut.n >= 3) & (ut.n < 5)].sort_values('p_cons').head(10)],
                   ignore_index=True).drop_duplicates('id')
for _, r in ut_sel.iterrows():
    frozen_tickets.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source, spec=ticket_spec_row(r),
        disc_n=int(r.n), disc_hits=int(r.hits), disc_p0=float(r.p0),
        disc_price=float(r.mean_implied), disc_payout_median=float(r.payout_median),
        disc_folds=f'{int(r.folds_pos)}/{int(r.folds_valid)}',
        disc_p_cons=float(r.p_cons), disc_q_bh=float(r.q_bh_family))))

kt = led[led.family == 'kal_ticket_r3']
kt_sel = kt[kt.n >= 30].sort_values('p_cons').head(25)
kt_extra = kt[(kt.n >= 20) & (kt.n < 30)].sort_values('p_cons').head(10)
kt_sel = pd.concat([kt_sel, kt_extra], ignore_index=True).drop_duplicates('id')
for _, r in kt_sel.iterrows():
    frozen_tickets.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source, spec=ticket_spec_row(r),
        disc_n=int(r.n), disc_hits=int(r.hits), disc_p0=float(r.p0),
        disc_price=float(r.mean_implied), disc_payout_median=float(r.payout_median),
        disc_folds=f'{int(r.folds_pos)}/{int(r.folds_valid)}',
        disc_p_cons=float(r.p_cons), disc_q_bh=float(r.q_bh_family))))

fst = led[led.family == 'fs_ticket_r3']
fs_sel = fst[fst.n >= 20].sort_values('p_cons').head(8)
for _, r in fs_sel.iterrows():
    frozen_tickets.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source, spec=ticket_spec_row(r),
        disc_n=int(r.n), disc_hits=int(r.hits), disc_p0=float(r.p0),
        disc_price=float(r.mean_implied), disc_payout_median=float(r.payout_median),
        disc_folds=f'{int(r.folds_pos)}/{int(r.folds_valid)}',
        disc_p_cons=float(r.p_cons), disc_q_bh=float(r.q_bh_family))))

frozen_legs = []
for _, r in led[led.family.isin(['real_leg_r3', 'u3_leg_r3'])].iterrows():
    vals = r['values']
    if isinstance(vals, str):
        try:
            vals = json.loads(vals.replace("'", '"'))
        except Exception:
            vals = [vals]
    elif not isinstance(vals, list):
        vals = [vals]
    frozen_legs.append(clean_rec(dict(
        id=r['id'], family=r.family, source=r.source, rule=r['rule'],
        spec=dict(dimension=r['dimension'], values=list(vals)),
        disc_n=int(r['n']), disc_games=int(r['games']),
        disc_hit=float(r['hit']), disc_price=float(r['price']),
        disc_edge=float(r['edge']), disc_p=float(r['p']),
        disc_p_cluster=float(r['p_cluster']) if pd.notna(r['p_cluster']) else None,
        disc_p_binom=float(r['p_binom']),
        disc_folds=f"{int(r['folds_pos'])}/{int(r['folds_valid'])}",
        disc_q_bh=float(r['q_bh_family']))))

manifest = {
    'created_utc': datetime.now(timezone.utc).isoformat(),
    'sport': 'cbb/NCAAB only',
    'holdout_start': HOLDOUT_START,
    'discovery_universe': {
        'real_pregame_legs': int(len(disc_pre)),
        'real_pregame_dates': int(disc_pre['slate_date'].nunique()),
        'real_pregame_games': int(disc_pre['game_key'].nunique()),
        'real_all_band_80_95_legs': int(len(band_disc)),
        'kalshi_legs': int(len(kal)),
        'kalshi_dates': int(kal['slate_date'].nunique()),
        'kalshi_games': int(kal['game_key'].nunique()),
        'fs_legs': int(len(fs)),
        'u3_band_legs': int(len(u3)),
        'u3_dates': int(u3['slate_date'].nunique()),
        'u3_games': int(u3['game_key'].nunique()),
    },
    'variant_counts': {str(k): int(v) for k, v in led.family.value_counts().to_dict().items()},
    'total_variants': int(len(led)),
    'frozen_tickets': frozen_tickets,
    'frozen_legs': frozen_legs,
    'verdict_rules': {
        'ticket_confirmed': 'requires discovery BH q<=0.10, fold-stable, and holdout ticket n>=5 with P0>=disc-0.05 (not achievable with 1-2 holdout slates); NOT CONFIRMED if holdout leg pool n>=20 sign-flips vs discovery edge, or discovery edge>0 and holdout tickets n>=1 all miss; else INCONCLUSIVE',
        'leg_confirmed': 'requires discovery BH q<=0.10, fold-stable, holdout n>=20 same sign and |edge|>=0.5pp; NOT CONFIRMED if holdout n>=20 sign flip; else INCONCLUSIVE',
        'kal_proxy_note': 'Kalshi ticket shapes are scored on U3 holdout proxy only where the gate maps to U3 holdout fields (ask/kind/team/game features); width/bid/qmin gates have no holdout field and are INCONCLUSIVE.',
    },
}
with open(f'{OUT}/frozen_manifest.json', 'w') as f:
    json.dump(manifest, f, indent=1, default=str, sort_keys=True)
h = hashlib.sha256(open(f'{OUT}/frozen_manifest.json', 'rb').read()).hexdigest()
open(f'{OUT}/frozen_manifest.sha256', 'w').write(h + '\n')

# ---------------- write outputs ----------------
led.to_json(f'{OUT}/discovery_ledger.jsonl', orient='records', lines=True, default_handler=str)
led.to_csv(f'{OUT}/discovery_variants.csv', index=False)
json.dump(redteam, open(f'{OUT}/redteam.json', 'w'), indent=1, default=str)

summary = {
    'real_pregame_discovery': {'n': int(len(disc_pre)), 'dates': int(disc_pre['slate_date'].nunique()),
                               'games': int(disc_pre['game_key'].nunique())},
    'kalshi': {'n': int(len(kal)), 'dates': int(kal['slate_date'].nunique()),
               'games': int(kal['game_key'].nunique())},
    'fs': {'n': int(len(fs)), 'dates': int(fs['slate_date'].nunique())},
    'u3': {'n': int(len(u3)), 'dates': int(u3['slate_date'].nunique()),
           'games': int(u3['game_key'].nunique())},
    'variant_counts': manifest['variant_counts'],
    'total_variants': int(len(led)),
    'frozen_tickets': len(frozen_tickets),
    'frozen_legs': len(frozen_legs),
    'manifest_sha256': h,
    'bh_pass': {str(fam): int((g['q_bh_family'] <= 0.10).sum())
                for fam, g in led.groupby('family')},
    'bonf_pass': {str(fam): int((g['bonf_p_family'] <= 0.05).sum())
                  for fam, g in led.groupby('family')},
    'global_bh_pass': int((led['q_bh_global'] <= 0.10).sum()),
    'global_bonf_pass': int((led['bonf_p_global'] <= 0.05).sum()),
    'prior_rule_collisions': 0,
    'prior_ticket_spec_collisions': 0,
    'kal_width_audit_r3': kal_gate_audit,
}
json.dump(summary, open(f'{OUT}/discovery_summary.json', 'w'), indent=1, default=str)

log('\nVARIANTS:', led.family.value_counts().to_dict(), 'TOTAL:', len(led))
log('FROZEN tickets:', len(frozen_tickets), 'legs:', len(frozen_legs), 'sha256:', h[:16])
log('BH pass:', summary['bh_pass'], 'GLOBAL BH:', summary['global_bh_pass'],
    'GLOBAL Bonf:', summary['global_bonf_pass'])
for fam, g in led.groupby('family'):
    log(f'\n[{fam}] n={len(g)} bh(q<=.10)={int((g.q_bh_family<=0.10).sum())} '
        f'bonf(p<=.05)={int((g.bonf_p_family<=0.05).sum())} min_p={g.p_cons.min():.4g}')
    top = g.sort_values('p_cons').head(8)
    if fam.endswith('leg_r3'):
        log(top[['id', 'rule', 'n', 'games', 'hit', 'price', 'edge', 'p_cluster', 'p_binom',
                 'p', 'folds_pos', 'folds_valid', 'q_bh_family']].to_string(index=False))
    else:
        cols = ['id', 'gate', 'policy', 'floor', 'band_lo', 'band_hi', 'k', 'n', 'hits',
                'p0', 'mean_implied', 'payout_median', 'edge', 'folds_pos', 'folds_valid',
                'p_cons', 'q_bh_family']
        log(top[cols].to_string(index=False))

for thr in [1.25, 1.50]:
    for fam in ['real_ticket_r3', 'u3_ticket_r3', 'kal_ticket_r3']:
        nmin = 20 if fam == 'kal_ticket_r3' else 5
        x = led[(led.family == fam) & (led.payout_median >= thr) & (led.n >= nmin)].sort_values(
            ['p0', 'n'], ascending=[False, False]).head(6)
        log(f'\n{fam} top shapes at payout>={thr}x (n>={nmin}):')
        if len(x):
            log(x[['id', 'gate', 'policy', 'floor', 'band_lo', 'band_hi', 'k', 'n', 'hits',
                   'p0', 'mean_implied', 'payout_median', 'edge', 'p_cons']].to_string(index=False))

log('\nRED-TEAM K2-346:', json.dumps(redteam['rt_k2_346'], indent=1, default=str)[:4000])
log('\nRED-TEAM RT2-021:', json.dumps(redteam['rt_rt2021_not_moneyline_f088_k4'], indent=1, default=str)[:2500])
log('\nRED-TEAM U3 100 cells:', json.dumps(redteam['rt_u3_100_cells'], indent=1, default=str)[:2000])
log('\nRED-TEAM RL2-002:', json.dumps(redteam['rt_rl2_002'], indent=1, default=str)[:2000])
open(f'{OUT}/discovery_stdout.txt', 'w').write('\n'.join(LOG) + '\n')
print('DONE discovery; outputs in', OUT)
