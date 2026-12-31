#!/usr/bin/env python3
"""GB200-036-R2 refill pass 2: NCAAF same-game / same-player correlation.

NEW variants only (no repeat of R1 pass 1's 70 rows or refill 1b's 16 rows):
  A. 4-leg same-game quadruples (SSSS same-team same-side, TTTT same-side/no)
  B. new price/width/timing gates on SS same-team same-side and TT same-side:
     mixed 85-90/90-95 band, ask-difference asymmetry, both-30m, differing
     quote times, both-narrow width
  C. cross-game market-type controls (SS same-side, TT same-side)
  D. cross-lane red-team: subset/complement of the R2-033 leg KEEP filter
  E. leg-level (Blaine 80-95 band): hardest / middle / easiest ladder leg,
     partner vs no partner, single-leg games
  F. red-team of prior top candidates: leave-one-game-out and
     leave-one-date-out jackknife, hardest-leg benchmark and nesting check
  G. holdout audit and frozen-rule scoring (official holdout n=0; export
     holdout scored once at the end, one game, separately)

Research only. Read-only derived extracts. No DB, no bets, no git push.
Writes only into this work directory.
"""
import os, re, math, json, csv
from itertools import combinations
import numpy as np
import pandas as pd
from scipy.stats import t as tdist

BASE = '/workspace/master-betting/research/gb200_zero_miss/inputs'
OUT = ('/workspace/master-betting/research/freebuff_runs/'
       '00_FBQ-GB200-036-R2_ncaaf_D_corr_work')
os.makedirs(OUT, exist_ok=True)
R1_LEDGER = ('/workspace/master-betting/research/freebuff_runs/'
             '00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1_work/ledger_new_NCAAF_036R1.csv')
R1B_LEDGER = ('/workspace/master-betting/research/freebuff_runs/'
              '00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1b_work/ledger_new_NCAAF_036R1b.csv')
EXPORT = '/workspace/master-betting/research/claude_handoff/real_ticket_legs_export.csv'

# ------------------------------------------------------------------ load
def parse_suffix(ticker):
    suf = str(ticker).split('-')[-1]
    m = re.match(r'^([A-Z]+)(\d+)?$', suf)
    if m:
        return m.group(1), (float(m.group(2)) if m.group(2) else np.nan)
    if suf.isdigit():
        return None, float(suf)
    return None, np.nan


def market_of(ticker):
    t = str(ticker)
    if 'SPREAD' in t:
        return 'Spread'
    if 'TOTAL' in t:
        return 'Total'
    if 'GAME' in t:
        return 'ML'
    return 'Other'


k = pd.read_csv(f'{BASE}/kalshi_legs_85_95.csv.gz')
cf = k[k['sport'].astype(str).str.upper() == 'NCAAF'].copy()
cf['game_id'] = cf['game'].astype(str).str.split(':').str[-1]
parsed = cf['kalshi_ticker'].apply(lambda t: pd.Series(parse_suffix(t)))
parsed.columns = ['team_parse', 'num']
cf = pd.concat([cf, parsed], axis=1)
cf['mkt'] = cf['kalshi_ticker'].map(market_of)
cf['y'] = cf['outcome_hit'].astype(float)
cf['ask'] = cf['ask'].astype(float)
cf['bid'] = cf['bid'].astype(float)
cf['mid'] = (cf['ask'] + cf['bid']) / 2.0
cf['width'] = (cf['ask'] - cf['bid']).round(2)
cf['syes'] = (cf['side'].astype(str).str.lower() == 'yes').astype(int)
cf['date_s'] = cf['date'].astype(str)
cf['qmin'] = pd.to_numeric(cf['quote_minutes_before_start'], errors='coerce')

side_n = cf.groupby('kalshi_ticker')['side'].nunique()
dual_tickers = sorted(side_n[side_n > 1].index.tolist())
legs = cf[~cf['kalshi_ticker'].isin(dual_tickers)].reset_index(drop=True)
legs = legs[legs['mkt'].isin(['Spread', 'Total', 'ML'])].reset_index(drop=True)
n_raw, n_dual, n_legs = len(cf), len(dual_tickers), len(legs)

# R2-033 KEEP leg filter (cross-lane red-team target):
#   Spread + leg_line<=7 + side=no + 60m + width<=1c
legs['r2keep_leg'] = ((legs['mkt'] == 'Spread') & (legs['num'] <= 7) &
                      (legs['syes'] == 0) & (legs['qmin'] == 60) &
                      (legs['width'] <= 0.0101)).astype(int)

COLS = ['kalshi_ticker', 'mkt', 'team_parse', 'num', 'y', 'ask', 'mid',
        'width', 'syes', 'qmin', 'date_s', 'game_id', 'r2keep_leg']
RANK = {'ML': 0, 'Spread': 1, 'Total': 2}


def canon(a, b):
    if (RANK[b['mkt']], b['kalshi_ticker']) < (RANK[a['mkt']], a['kalshi_ticker']):
        return b, a
    return a, b


# ------------------------------------------------------------------ pairs
prows = []
for gid, sub in legs.groupby('game_id', observed=True):
    recs = sub[COLS].to_dict('records')
    for a, b in combinations(recs, 2):
        a, b = canon(a, b)
        prows.append(dict(
            game_id=gid, date=a['date_s'],
            key='+'.join(sorted([a['mkt'], b['mkt']])),
            m1=a['mkt'], m2=a['mkt'],  # overwritten below
            same_team=bool(a['team_parse'] is not None and b['team_parse'] is not None
                           and a['team_parse'] == b['team_parse']),
            s1=a['syes'], s2=b['syes'], y1=a['y'], y2=b['y'],
            ask1=a['ask'], ask2=b['ask'], mid1=a['mid'], mid2=b['mid'],
            w1=a['width'], w2=b['width'], q1=a['qmin'], q2=b['qmin'],
            num1=a['num'], num2=b['num'],
            k1=a['r2keep_leg'], k2=b['r2keep_leg'],
        ))
pairs = pd.DataFrame(prows)
pairs['m1'] = pairs['key'].str.split('+').str[0]
pairs['m2'] = pairs['key'].str.split('+').str[1]
pairs['both'] = pairs['y1'] * pairs['y2']
pairs['ask_prod'] = pairs['ask1'] * pairs['ask2']
pairs['mid_prod'] = pairs['mid1'] * pairs['mid2']
pairs['same_side'] = pairs['s1'] == pairs['s2']

# ------------------------------------------------------------------ triples
trows = []
for gid, sub in legs.groupby('game_id', observed=True):
    recs = sub[COLS].to_dict('records')
    for tri in combinations(recs, 3):
        t = sorted(tri, key=lambda r: (RANK[r['mkt']], r['kalshi_ticker']))
        a, b, c = t
        teams = [r['team_parse'] for r in t]
        sides = [r['syes'] for r in t]
        trows.append(dict(
            game_id=gid, date=a['date_s'],
            key=''.join(sorted(r['mkt'][0] for r in t)),
            mkts='+'.join(sorted(r['mkt'] for r in t)),
            all_same_team=bool(teams[0] is not None and teams[0] == teams[1] == teams[2]),
            all_same_side=bool(sides[0] == sides[1] == sides[2]),
            all_no=bool(sides[0] == 0 and sides[1] == 0 and sides[2] == 0),
            s1=sides[0], s2=sides[1], s3=sides[2],
            y1=a['y'], y2=b['y'], y3=c['y'],
            ask1=a['ask'], ask2=b['ask'], ask3=c['ask'],
            mid1=a['mid'], mid2=b['mid'], mid3=c['mid'],
        ))
trips = pd.DataFrame(trows)
trips['y123'] = trips['y1'] * trips['y2'] * trips['y3']
trips['ask_prod'] = trips['ask1'] * trips['ask2'] * trips['ask3']
trips['mid_prod'] = trips['mid1'] * trips['mid2'] * trips['mid3']

# ------------------------------------------------------------- quadruples
qrows = []
# SSSS same-team same-side spreads
spread_legs = legs[legs['mkt'] == 'Spread'].copy()
for (gid, team, syes), sub in spread_legs.groupby(['game_id', 'team_parse', 'syes'], observed=True):
    recs = sub[COLS].to_dict('records')
    if len(recs) < 4:
        continue
    for q in combinations(recs, 4):
        qrows.append(dict(
            kind='SSSS', game_id=gid, date=q[0]['date_s'],
            y1=q[0]['y'], y2=q[1]['y'], y3=q[2]['y'], y4=q[3]['y'],
            ask1=q[0]['ask'], ask2=q[1]['ask'], ask3=q[2]['ask'], ask4=q[3]['ask'],
            mid1=q[0]['mid'], mid2=q[1]['mid'], mid3=q[2]['mid'], mid4=q[3]['mid'],
            cond='same_team_same_side',
        ))
# TTTT same-side totals and TTTT all-no totals
tot_legs = legs[legs['mkt'] == 'Total'].copy()
for (gid, syes), sub in tot_legs.groupby(['game_id', 'syes'], observed=True):
    recs = sub[COLS].to_dict('records')
    if len(recs) < 4:
        continue
    for q in combinations(recs, 4):
        qrows.append(dict(
            kind='TTTT', game_id=gid, date=q[0]['date_s'],
            y1=q[0]['y'], y2=q[1]['y'], y3=q[2]['y'], y4=q[3]['y'],
            ask1=q[0]['ask'], ask2=q[1]['ask'], ask3=q[2]['ask'], ask4=q[3]['ask'],
            mid1=q[0]['mid'], mid2=q[1]['mid'], mid3=q[2]['mid'], mid4=q[3]['mid'],
            cond='same_side', all_no=(syes == 0),
        ))
quads = pd.DataFrame(qrows)
quads['y1234'] = quads['y1'] * quads['y2'] * quads['y3'] * quads['y4']
quads['ask_prod'] = quads['ask1'] * quads['ask2'] * quads['ask3'] * quads['ask4']
quads['mid_prod'] = quads['mid1'] * quads['mid2'] * quads['mid3'] * quads['mid4']
if 'all_no' not in quads.columns:
    quads['all_no'] = False
quads['all_no'] = quads['all_no'].fillna(False).astype(bool)
quads['cond_key'] = quads['kind'] + '|' + quads['cond']

# ------------------------------------------------------ cross-game controls
xss_rows, xtt_rows = [], []
for dte, sub in legs.groupby('date_s', observed=True):
    gids = sorted(sub['game_id'].unique())
    by_g = {g: sub[sub['game_id'] == g][COLS].to_dict('records') for g in gids}
    for i in range(len(gids) - 1):
        left, right = by_g[gids[i]], by_g[gids[i + 1]]
        for a in left:
            if a['mkt'] != 'Spread' and a['mkt'] != 'Total':
                continue
            for b in right:
                if a['mkt'] != b['mkt'] or a['syes'] != b['syes']:
                    continue
                rec = dict(game_id=f'{gids[i]}|{gids[i + 1]}', date=dte,
                           s1=a['syes'], s2=b['syes'], y1=a['y'], y2=b['y'],
                           ask1=a['ask'], ask2=b['ask'], mid1=a['mid'], mid2=b['mid'])
                if a['mkt'] == 'Spread':
                    xss_rows.append(rec)
                else:
                    xtt_rows.append(rec)
xss = pd.DataFrame(xss_rows)
xtt = pd.DataFrame(xtt_rows)
for df in (xss, xtt):
    df['both'] = df['y1'] * df['y2']
    df['ask_prod'] = df['ask1'] * df['ask2']
    df['mid_prod'] = df['mid1'] * df['mid2']

print('universe: raw=%d dual=%d legs=%d pairs=%d triples=%d quads=%d '
      'xss=%d xtt=%d' % (n_raw, n_dual, n_legs, len(pairs), len(trips),
                         len(quads), len(xss), len(xtt)), flush=True)

# ------------------------------------------------------------- inference
def phi(y1, y2):
    n = len(y1)
    if n == 0:
        return np.nan
    n11 = float(np.sum((y1 == 1) & (y2 == 1)))
    n1, n2 = float(np.sum(y1)), float(np.sum(y2))
    den = math.sqrt(max(n1 * (n - n1) * n2 * (n - n2), 0.0))
    return (n11 * n - n1 * n2) / den if den else np.nan


def p_cluster(psi, cl):
    n = len(psi)
    if n < 2:
        return np.nan
    s = pd.Series(psi)
    G = pd.Series(cl).nunique()
    if G < 2:
        return np.nan
    sums = s.groupby(pd.Series(cl)).sum().to_numpy()
    var = (G / (G - 1.0)) * np.sum(sums ** 2) / (n ** 2)
    est = float(np.mean(psi))  # not used; caller passes est separately
    return var


def cons_p(p1, p2):
    vals = [p for p in (p1, p2) if p is not None and np.isfinite(p)]
    return max(vals) if vals else np.nan


def p_from(psi, cl, est):
    n = len(psi)
    if n < 2 or est is None or not np.isfinite(est):
        return np.nan
    G = pd.Series(cl).nunique()
    if G < 2:
        return np.nan
    sums = pd.Series(psi).groupby(pd.Series(cl)).sum().to_numpy()
    var = (G / (G - 1.0)) * np.sum(sums ** 2) / (n ** 2)
    if not (var > 0):
        return np.nan
    se = math.sqrt(var)
    return float(2.0 * tdist.sf(abs(est / se), df=G - 1))


def sum_pairs(d):
    n = len(d)
    if n == 0:
        return None
    y1 = d['y1'].to_numpy(float); y2 = d['y2'].to_numpy(float)
    both = d['both'].to_numpy(float)
    ap = d['ask_prod'].to_numpy(float); mp = d['mid_prod'].to_numpy(float)
    m1, m2, m11 = y1.mean(), y2.mean(), both.mean()
    delta = m11 - m1 * m2
    psi_d = (both - m11) - m2 * (y1 - m1) - m1 * (y2 - m2)
    gap_a = float(np.mean(both - ap)); psi_a = (both - ap) - gap_a
    gap_m = float(np.mean(both - mp)); psi_m = (both - mp) - gap_m
    gid = d['game_id'].to_numpy(); dte = d['date'].to_numpy()
    return dict(
        n_pairs=int(n), n_games=int(d['game_id'].nunique()),
        n_dates=int(d['date'].nunique()),
        hit1=float(m1), hit2=float(m2), joint=float(m11), indep=float(m1 * m2),
        delta=float(delta), phi=phi(y1, y2),
        mid_prod=float(mp.mean()), ask_prod=float(ap.mean()),
        delta_mid=float(gap_m), delta_ask=float(gap_a),
        p_cons_delta=cons_p(p_from(psi_d, gid, delta), p_from(psi_d, dte, delta)),
        p_cons_mid=cons_p(p_from(psi_m, gid, gap_m), p_from(psi_m, dte, gap_m)),
        p_cons_ask=cons_p(p_from(psi_a, gid, gap_a), p_from(psi_a, dte, gap_a)),
    )


def sum_quads(d):
    n = len(d)
    if n == 0:
        return None
    ys = [d[f'y{i}'].to_numpy(float) for i in range(1, 5)]
    ask = [d[f'ask{i}'].to_numpy(float) for i in range(1, 5)]
    mid = [d[f'mid{i}'].to_numpy(float) for i in range(1, 5)]
    prod_y = d['y1234'].to_numpy(float)
    ap = d['ask_prod'].to_numpy(float); mp = d['mid_prod'].to_numpy(float)
    m = [a.mean() for a in ys]
    mprod = prod_y.mean()
    indep = float(np.prod(m))
    delta = mprod - indep
    psi_d = prod_y - mprod
    for j in range(4):
        others = 1.0
        for l in range(4):
            if l != j:
                others *= m[l]
        psi_d = psi_d - others * (ys[j] - m[j])
    gap_a = float(np.mean(prod_y - ap)); psi_a = (prod_y - ap) - gap_a
    gap_m = float(np.mean(prod_y - mp)); psi_m = (prod_y - mp) - gap_m
    gid = d['game_id'].to_numpy(); dte = d['date'].to_numpy()
    return dict(
        n_pairs=int(n), n_games=int(d['game_id'].nunique()),
        n_dates=int(d['date'].nunique()),
        hit1=float(m[0]), hit2=float(m[1]), hit3=float(m[2]), hit4=float(m[3]),
        joint=float(mprod), indep=indep, delta=float(delta), phi=np.nan,
        mid_prod=float(mp.mean()), ask_prod=float(ap.mean()),
        delta_mid=float(gap_m), delta_ask=float(gap_a),
        p_cons_delta=cons_p(p_from(psi_d, gid, delta), p_from(psi_d, dte, delta)),
        p_cons_mid=cons_p(p_from(psi_m, gid, gap_m), p_from(psi_m, dte, gap_m)),
        p_cons_ask=cons_p(p_from(psi_a, gid, gap_a), p_from(psi_a, dte, gap_a)),
    )


def sum_trips(d):
    n = len(d)
    if n == 0:
        return None
    ys = [d[f'y{i}'].to_numpy(float) for i in range(1, 4)]
    prod_y = d['y123'].to_numpy(float)
    ap = d['ask_prod'].to_numpy(float); mp = d['mid_prod'].to_numpy(float)
    m = [a.mean() for a in ys]
    mprod = prod_y.mean()
    indep = float(np.prod(m))
    delta = mprod - indep
    psi_d = prod_y - mprod
    for j in range(3):
        others = 1.0
        for l in range(3):
            if l != j:
                others *= m[l]
        psi_d = psi_d - others * (ys[j] - m[j])
    gap_a = float(np.mean(prod_y - ap)); psi_a = (prod_y - ap) - gap_a
    gap_m = float(np.mean(prod_y - mp)); psi_m = (prod_y - mp) - gap_m
    gid = d['game_id'].to_numpy(); dte = d['date'].to_numpy()
    return dict(
        n_pairs=int(n), n_games=int(d['game_id'].nunique()),
        n_dates=int(d['date'].nunique()),
        hit1=float(m[0]), hit2=float(m[1]), hit3=float(m[2]),
        joint=float(mprod), indep=indep, delta=float(delta), phi=np.nan,
        mid_prod=float(mp.mean()), ask_prod=float(ap.mean()),
        delta_mid=float(gap_m), delta_ask=float(gap_a),
        p_cons_delta=cons_p(p_from(psi_d, gid, delta), p_from(psi_d, dte, delta)),
        p_cons_mid=cons_p(p_from(psi_m, gid, gap_m), p_from(psi_m, dte, gap_m)),
        p_cons_ask=cons_p(p_from(psi_a, gid, gap_a), p_from(psi_a, dte, gap_a)),
    )


def fold_of(s):
    if s <= '2026-10-17':
        return 'F1'
    if s <= '2026-11-07':
        return 'F2'
    return 'F3'


# --------------------------------------------------------------- variants
specs = []


def add(name, family, rule, df, kind='pair'):
    specs.append(dict(name=name, family=family, rule=rule, df=df, kind=kind))


ss = pairs['key'] == 'Spread+Spread'
ss_st = ss & pairs['same_team']
tt = pairs['key'] == 'Total+Total'
ss_core = ss_st & pairs['same_side']
tt_core = tt & pairs['same_side']
mixed = (((pairs['ask1'] <= 0.90) & (pairs['ask2'] > 0.90)) |
         ((pairs['ask2'] <= 0.90) & (pairs['ask1'] > 0.90)))
adiff = (pairs['ask1'] - pairs['ask2']).abs()
qdiff = pairs['q1'].notna() & pairs['q2'].notna() & (pairs['q1'] != pairs['q2'])
narrow = (pairs['w1'] <= 0.0101) & (pairs['w2'] <= 0.0101)
bothkeep = (pairs['k1'] == 1) & (pairs['k2'] == 1)

# A. quadruples
add('QUAD_SSSS_same_team_same_side', '4-leg quadruples',
    'four Spread legs, same team, same side',
    quads[quads['cond_key'] == 'SSSS|same_team_same_side'], 'quad')
add('QUAD_TTTT_same_side', '4-leg quadruples',
    'four Total legs, same side',
    quads[quads['cond_key'] == 'TTTT|same_side'], 'quad')
add('QUAD_TTTT_same_no', '4-leg quadruples',
    'four Total legs, all no',
    quads[(quads['kind'] == 'TTTT') & quads['all_no']], 'quad')

# B. new gates on SS same-team same-side and TT same-side
add('SS_st_ss_mixed_band', 'new price/width/timing gates',
    'Spread+Spread same-team same-side, one ask <=0.90 and the other >0.90',
    pairs[ss_core & mixed])
add('TT_same_side_mixed_band', 'new price/width/timing gates',
    'Total+Total same-side, one ask <=0.90 and the other >0.90',
    pairs[tt_core & mixed])
add('SS_st_ss_askdiff_ge4c', 'new price/width/timing gates',
    'Spread+Spread same-team same-side, |ask1-ask2| >= 4c',
    pairs[ss_core & (adiff >= 0.04)])
add('SS_st_ss_askdiff_le1c', 'new price/width/timing gates',
    'Spread+Spread same-team same-side, |ask1-ask2| <= 1c',
    pairs[ss_core & (adiff <= 0.01)])
add('TT_same_side_askdiff_ge4c', 'new price/width/timing gates',
    'Total+Total same-side, |ask1-ask2| >= 4c',
    pairs[tt_core & (adiff >= 0.04)])
add('TT_same_side_askdiff_le1c', 'new price/width/timing gates',
    'Total+Total same-side, |ask1-ask2| <= 1c',
    pairs[tt_core & (adiff <= 0.01)])
add('SS_st_ss_both30', 'new price/width/timing gates',
    'Spread+Spread same-team same-side, both quoted 30 min pre-start',
    pairs[ss_core & (pairs['q1'] == 30) & (pairs['q2'] == 30)])
add('TT_same_side_both30', 'new price/width/timing gates',
    'Total+Total same-side, both quoted 30 min pre-start',
    pairs[tt_core & (pairs['q1'] == 30) & (pairs['q2'] == 30)])
add('SS_st_ss_diff_quote', 'new price/width/timing gates',
    'Spread+Spread same-team same-side, legs quoted at different minutes',
    pairs[ss_core & qdiff])
add('TT_same_side_diff_quote', 'new price/width/timing gates',
    'Total+Total same-side, legs quoted at different minutes',
    pairs[tt_core & qdiff])
add('SS_st_ss_both_narrow_le1c', 'new price/width/timing gates',
    'Spread+Spread same-team same-side, both widths <= 1c',
    pairs[ss_core & narrow])
add('TT_same_side_both_narrow_le1c', 'new price/width/timing gates',
    'Total+Total same-side, both widths <= 1c',
    pairs[tt_core & narrow])

# C. cross-game market-type controls
add('XGAME_SS_same_side', 'cross-game market-type controls',
    'two Spread legs same side from adjacent different games same date',
    xss)
add('XGAME_TT_same_side', 'cross-game market-type controls',
    'two Total legs same side from adjacent different games same date',
    xtt)

# D. cross-lane red-team: R2-033 leg KEEP subset and complement
add('SS_st_ss_both_R2KEEPleg', 'R2-033 KEEP cross-check',
    'Spread+Spread same-team same-side, both legs satisfy R2-033 KEEP leg '
    'filter (Spread, line<=7, side=no, 60m, width<=1c)',
    pairs[ss_core & bothkeep])
add('SS_st_ss_not_both_R2KEEPleg', 'R2-033 KEEP cross-check',
    'Spread+Spread same-team same-side, at least one leg outside R2-033 KEEP filter',
    pairs[ss_core & (~bothkeep)])

# ---------------------------------------------------------- evaluation
results = []
for sp in specs:
    d = sp['df']
    rec = dict(variant=sp['name'], family=sp['family'], rule=sp['rule'], kind=sp['kind'])
    if len(d) == 0:
        rec.update(n_pairs=0, n_games=0, n_dates=0, evaluable=False)
        results.append(rec)
        continue
    if sp['kind'] == 'quad':
        s = sum_quads(d)
    elif sp['kind'] == 'triple':
        s = sum_trips(d)
    else:
        s = sum_pairs(d)
    rec.update(s)
    rec['evaluable'] = bool(rec['n_pairs'] >= 100 and rec['n_games'] >= 30 and rec['n_dates'] >= 5)
    d2 = d.copy()
    d2['fold'] = d2['date'].map(fold_of)
    sign = np.sign(rec['delta'])
    same = ev = 0
    for f in ['F1', 'F2', 'F3']:
        df_ = d2[d2['fold'] == f]
        if len(df_) == 0:
            rec[f'{f}_n'] = 0; rec[f'{f}_delta'] = np.nan; rec[f'{f}_joint'] = np.nan
            continue
        fs = sum_quads(df_) if sp['kind'] == 'quad' else (
            sum_trips(df_) if sp['kind'] == 'triple' else sum_pairs(df_))
        if fs is None:
            rec[f'{f}_n'] = 0; rec[f'{f}_delta'] = np.nan; rec[f'{f}_joint'] = np.nan
            continue
        rec[f'{f}_n'] = fs['n_pairs']; rec[f'{f}_delta'] = fs['delta']; rec[f'{f}_joint'] = fs['joint']
        if fs['n_pairs'] >= 30:
            ev += 1
            if np.sign(fs['delta']) == sign and sign != 0:
                same += 1
    rec['folds_eval'] = ev; rec['folds_same'] = same
    rec['fold_stability'] = f'{same}/{ev}'
    rec['fold_ok'] = bool(ev > 0 and same == ev)
    results.append(rec)

res = pd.DataFrame(results)

# ------------------------------------------------------ multiplicity
def bh(p):
    p = np.asarray(p, dtype=float)
    n = len(p)
    out = np.full(n, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    v = p[ok]
    order = np.argsort(v)
    ranked = v[order]
    q = ranked * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0, 1)
    tmp = np.empty(n); tmp[order] = q
    out[ok] = tmp[ok]
    return out


ev_mask = res['evaluable'].astype(bool) & (res['kind'] != 'leg')
m_new = int(ev_mask.sum())
for src, dst in [('p_cons_delta', 'q_bh_delta'), ('p_cons_ask', 'q_bh_ask'),
                 ('p_cons_mid', 'q_bh_mid')]:
    q = np.full(len(res), np.nan)
    q[ev_mask.to_numpy()] = bh(res.loc[ev_mask, src].to_numpy())
    res[dst] = q
res['p_bonf_delta'] = res['p_cons_delta'] * m_new
res['p_bonf_ask'] = res['p_cons_ask'] * m_new
res['bh_pass_delta'] = (res['q_bh_delta'] <= 0.10) & res['fold_ok']
res['bh_pass_ask'] = (res['q_bh_ask'] <= 0.10) & res['fold_ok']
res['bonf_pass_delta'] = (res['p_bonf_delta'] <= 0.05) & res['fold_ok']
res['bonf_pass_ask'] = (res['p_bonf_ask'] <= 0.05) & res['fold_ok']
res['discovery_pass_delta'] = res['bh_pass_delta'] & res['bonf_pass_delta']
res['discovery_pass_ask'] = res['bh_pass_ask'] & res['bonf_pass_ask']

# combined BH with prior R1/R1b evaluable new rows (delta)
prior_p = []
prior_names = set()
for path in (R1_LEDGER, R1B_LEDGER):
    try:
        pr = pd.read_csv(path)
        prior_names |= set(pr['variant'].astype(str).tolist())
        if 'evaluable' in pr.columns and 'p_cons_delta' in pr.columns:
            mask = pr['evaluable'].astype(bool)
            if 'kind' in pr.columns:
                mask &= (pr['kind'] != 'leg')
            if 'is_new_variant' in pr.columns:
                mask &= pr['is_new_variant'].astype(bool)
            prior_p += pr.loc[mask, 'p_cons_delta'].dropna().astype(float).tolist()
    except Exception as e:
        print('prior ledger load error', path, e)
comb = np.array(prior_p + res.loc[ev_mask, 'p_cons_delta'].dropna().astype(float).tolist())
q_comb_all = bh(comb)
n_prior = len(prior_p)
new_ps = res.loc[ev_mask, 'p_cons_delta'].to_numpy(float)
qmap = {}
for pv, qv in zip(comb, q_comb_all):
    pass
# align: compute combined q for each new row via rank mapping
q_new_combined = np.full(len(res), np.nan)
if len(new_ps):
    tmp = bh(np.concatenate([new_ps, np.array(prior_p, float)]))
    # rows order: new_ps first then prior
    q_new_combined[ev_mask.to_numpy()] = tmp[:len(new_ps)]
res['q_bh_delta_combined'] = q_new_combined


def verdict(r):
    if not r.get('evaluable', False):
        return 'NOT CONFIRMED (n too small)'
    if r['family'] == 'cross-game market-type controls':
        return ('CONTROL OK (null as expected)'
                if (abs(r['delta']) < 0.02 and not r['discovery_pass_delta'])
                else 'CONTROL DEVIATES (inspect)')
    if r['discovery_pass_delta'] and r['discovery_pass_ask']:
        return 'INCONCLUSIVE (discovery-supported on delta and ask gap; no NCAAF holdout)'
    if r['discovery_pass_delta']:
        return 'NOT CONFIRMED (correlation only; ask-gap pricing test fails)'
    if r['bh_pass_delta']:
        return 'NOT CONFIRMED (BH-only delta pass; Bonferroni/fold criteria fail)'
    if abs(r['delta']) >= 0.02 and r['fold_ok']:
        return 'NOT CONFIRMED (effect size present but multiplicity criteria fail)'
    return 'NOT CONFIRMED (discovery null)'


res['verdict'] = res.apply(verdict, axis=1)
res['prior_name_overlap'] = res['variant'].isin(prior_names)

# ---------------------------------------------------- leg-level analysis
legs['game_legs'] = legs.groupby('game_id')['kalshi_ticker'].transform('size')

spread_mask = legs['mkt'] == 'Spread'
tot_mask = legs['mkt'] == 'Total'
# rank within same-team same-side spread ladders by mid
sl = legs[spread_mask].copy()
sl['grp_n'] = sl.groupby(['game_id', 'team_parse', 'syes'])['mid'].transform('size')
sl['grp_min_mid'] = sl.groupby(['game_id', 'team_parse', 'syes'])['mid'].transform('min')
sl['grp_max_mid'] = sl.groupby(['game_id', 'team_parse', 'syes'])['mid'].transform('max')
sl['is_hardest'] = (sl['grp_n'] >= 2) & (sl['mid'] <= sl['grp_min_mid'] + 1e-12)
sl['is_easiest'] = (sl['grp_n'] >= 2) & (sl['mid'] >= sl['grp_max_mid'] - 1e-12)
sl['is_middle'] = (sl['grp_n'] >= 3) & (~sl['is_hardest']) & (~sl['is_easiest'])
# tie guard: if all mids equal, do not label both ends; treat as tied middle
tie_grp = sl.groupby(['game_id', 'team_parse', 'syes'])['mid'].transform('nunique') == 1
sl.loc[tie_grp, ['is_hardest', 'is_easiest']] = False
tl = legs[tot_mask].copy()
tl['grp_n'] = tl.groupby(['game_id', 'syes'])['mid'].transform('size')
tl['grp_min_mid'] = tl.groupby(['game_id', 'syes'])['mid'].transform('min')
tl['grp_max_mid'] = tl.groupby(['game_id', 'syes'])['mid'].transform('max')
tl['is_hardest'] = (tl['grp_n'] >= 2) & (tl['mid'] <= tl['grp_min_mid'] + 1e-12)
tl['is_easiest'] = (tl['grp_n'] >= 2) & (tl['mid'] >= tl['grp_max_mid'] - 1e-12)
tl['is_middle'] = (tl['grp_n'] >= 3) & (~tl['is_hardest']) & (~tl['is_easiest'])
tie_t = tl.groupby(['game_id', 'syes'])['mid'].transform('nunique') == 1
tl.loc[tie_t, ['is_hardest', 'is_easiest']] = False

leg_groups = [
    ('LEG_all_8595_baseline', legs,
     'all NCAAF legs in 85-95c extract'),
    ('LEG_spread_hardest_ss_ladder', sl[sl['is_hardest']],
     'Spread legs that are the hardest (lowest mid) leg of a same-team same-side ladder'),
    ('LEG_spread_middle_ss_ladder', sl[sl['is_middle']],
     'Spread legs in the middle of a same-team same-side ladder (>=3 lines)'),
    ('LEG_spread_easiest_ss_ladder', sl[sl['is_easiest']],
     'Spread legs that are the easiest (highest mid) leg of a same-team same-side ladder'),
    ('LEG_spread_no_ss_partner', sl[sl['grp_n'] == 1],
     'Spread legs with no same-team same-side ladder partner'),
    ('LEG_total_hardest_same_side', tl[tl['is_hardest']],
     'Total legs that are the hardest (lowest mid) leg among same-side totals in game'),
    ('LEG_total_easiest_same_side', tl[tl['is_easiest']],
     'Total legs that are the easiest (highest mid) leg among same-side totals in game'),
    ('LEG_total_no_partner', tl[tl['grp_n'] == 1],
     'Total legs with no same-side total partner in game'),
    ('LEG_single_leg_game', legs[legs['game_legs'] == 1],
     'legs in games with only one leg in the 85-95c extract'),
    ('LEG_game_has_other_legs', legs[legs['game_legs'] > 1],
     'legs in games with at least two legs in the 85-95c extract'),
]


def leg_stats(d):
    n = len(d)
    if n == 0:
        return None
    y = d['y'].to_numpy(float); ask = d['ask'].to_numpy(float); mid = d['mid'].to_numpy(float)
    hit = float(y.mean()); edge = float(np.mean(y - ask)); edge_mid = float(np.mean(y - mid))
    psi = (y - ask) - edge
    gid = d['game_id'].to_numpy(); dte = d['date_s'].to_numpy()
    p = cons_p(p_from(psi, gid, edge), p_from(psi, dte, edge))
    # Wilson lower bound
    z = 1.959963984540054
    den = 1 + z * z / n
    cent = (hit + z * z / (2 * n)) / den
    half = z * math.sqrt((hit * (1 - hit) + z * z / (4 * n)) / n) / den
    return dict(n=int(n), games=int(d['game_id'].nunique()), dates=int(d['date_s'].nunique()),
                hit=hit, ask=float(ask.mean()), mid=float(mid.mean()), edge_ask=edge,
                edge_mid=edge_mid, wilson_lo=float(cent - half), p_cons_edge_ask=p)


leg_rows = []
for name, d, rule in leg_groups:
    st = leg_stats(d)
    if st is None:
        leg_rows.append(dict(variant=name, rule=rule, n=0, evaluable=False))
    else:
        rec = dict(variant=name, rule=rule, **st)
        rec['evaluable'] = bool(rec['n'] >= 100 and rec['games'] >= 30)
        leg_rows.append(rec)
legres = pd.DataFrame(leg_rows)


def contrast_leg(dA, dB, name, rule):
    """Cluster-robust two-sample contrast in mean(y-ask) (A - B)."""
    if len(dA) == 0 or len(dB) == 0:
        return dict(variant=name, rule=rule, nA=len(dA), nB=len(dB), diff_edge_ask=np.nan)
    a = pd.DataFrame({'v': dA['y'].to_numpy(float) - dA['ask'].to_numpy(float),
                      'g': 1, 'cl': dA['game_id'].to_numpy()})
    b = pd.DataFrame({'v': dB['y'].to_numpy(float) - dB['ask'].to_numpy(float),
                      'g': 0, 'cl': dB['game_id'].to_numpy()})
    dat = pd.concat([a, b], ignore_index=True)
    mA, mB = a['v'].mean(), b['v'].mean()
    pA, pB = len(a) / len(dat), len(b) / len(dat)
    psi = np.where(dat['g'].to_numpy() == 1, (dat['v'].to_numpy() - mA) / pA,
                   -(dat['v'].to_numpy() - mB) / pB)
    est = float(mA - mB)
    p = p_from(psi, dat['cl'].to_numpy(), est)
    dte = np.concatenate([dA['date_s'].to_numpy(), dB['date_s'].to_numpy()])
    p2 = p_from(psi, dte, est)
    p_con = cons_p(p, p2)
    return dict(variant=name, rule=rule, nA=int(len(a)), nB=int(len(b)),
                hitA=float(dA['y'].mean()), hitB=float(dB['y'].mean()),
                askA=float(dA['ask'].mean()), askB=float(dB['ask'].mean()),
                diff_edge_ask=est, p_cons=float(p_con))


contrasts = [
    contrast_leg(sl[sl['is_hardest']], sl[sl['is_easiest']],
                 'LEG_CONTRAST_spread_hardest_minus_easiest',
                 'hardest minus easiest leg edge vs ask in same-team same-side spread ladders'),
    contrast_leg(sl[sl['grp_n'] >= 2], sl[sl['grp_n'] == 1],
                 'LEG_CONTRAST_spread_has_SS_partner_minus_none',
                 'spread leg with a same-team same-side ladder partner minus no partner'),
    contrast_leg(tl[tl['is_hardest']], tl[tl['is_easiest']],
                 'LEG_CONTRAST_total_hardest_minus_easiest',
                 'hardest minus easiest leg edge vs ask among same-side totals'),
]
legres = pd.concat([legres, pd.DataFrame(contrasts)], ignore_index=True)

# ------------------------------------------------------- red-team jackknife
def jackknife(d, kind):
    """Leave-one-game-out and leave-one-date-out delta jackknife."""
    if kind == 'triple':
        cols = ['y1', 'y2', 'y3']; prod = 'y123'
        def est_from(g):
            n = g['n'].sum(); m1 = g['s1'].sum() / n; m2 = g['s2'].sum() / n
            m3 = g['s3'].sum() / n; mj = g['sp'].sum() / n
            return mj - m1 * m2 * m3
    elif kind == 'quad':
        cols = ['y1', 'y2', 'y3', 'y4']; prod = 'y1234'
        def est_from(g):
            n = g['n'].sum(); m = [g[f's{i}'].sum() / n for i in range(1, 5)]
            return g['sp'].sum() / n - float(np.prod(m))
    else:
        cols = ['y1', 'y2']; prod = 'both'
        def est_from(g):
            n = g['n'].sum(); m1 = g['s1'].sum() / n; m2 = g['s2'].sum() / n
            return g['sp'].sum() / n - m1 * m2
    dat = d.copy()
    dat['_n'] = 1
    for i, c in enumerate(cols, 1):
        dat[f'_s{i}'] = dat[c]
    dat['_sp'] = dat[prod]
    def grp_sum(by):
        g = dat.groupby(by, observed=True).agg(
            n=('_n', 'sum'), sp=('_sp', 'sum'),
            **{f's{i}': (f'_s{i}', 'sum') for i in range(1, len(cols) + 1)})
        return g
    full_delta = est_from(grp_sum(lambda x: 0) if False else pd.DataFrame({
        'n': [len(dat)], 'sp': [dat['_sp'].sum()],
        **{f's{i}': [dat[f'_s{i}'].sum()] for i in range(1, len(cols) + 1)}}))
    out = dict(full_delta=float(full_delta))
    for label, by in [('game', 'game_id'), ('date', 'date')]:
        g = grp_sum(by)
        tot = {'n': g['n'].sum(), 'sp': g['sp'].sum()}
        for i in range(1, len(cols) + 1):
            tot[f's{i}'] = g[f's{i}'].sum()
        vals = []
        for idx, row in g.iterrows():
            n2 = tot['n'] - row['n']
            if n2 <= 0:
                continue
            d2 = {'n': n2, 'sp': tot['sp'] - row['sp']}
            for i in range(1, len(cols) + 1):
                d2[f's{i}'] = tot[f's{i}'] - row[f's{i}']
            vals.append(est_from(pd.DataFrame([d2])))
        vals = np.array(vals, float)
        out[f'lo{label}_n'] = len(vals)
        out[f'lo{label}_min'] = float(vals.min()) if len(vals) else np.nan
        out[f'lo{label}_median'] = float(np.median(vals)) if len(vals) else np.nan
        out[f'lo{label}_max'] = float(vals.max()) if len(vals) else np.nan
        out[f'lo{label}_frac_pos'] = float((vals > 0).mean()) if len(vals) else np.nan
    # per-game standalone delta
    g = grp_sum('game_id')
    per_game = []
    for idx, row in g.iterrows():
        if row['n'] <= 0:
            continue
        d2 = {'n': row['n'], 'sp': row['sp']}
        for i in range(1, len(cols) + 1):
            d2[f's{i}'] = row[f's{i}']
        per_game.append(est_from(pd.DataFrame([d2])))
    per_game = np.array(per_game, float)
    out['per_game_frac_pos'] = float((per_game > 0).mean()) if len(per_game) else np.nan
    return out


rt_specs = [
    ('RT_SS_same_team_same_side', pairs[ss_core], 'pair'),
    ('RT_SS_both60', pairs[ss_core & (pairs['q1'] == 60) & (pairs['q2'] == 60)], 'pair'),
    ('RT_TT_same_side', pairs[tt_core], 'pair'),
    ('RT_TRI_SSS_same_team_same_side',
     trips[(trips['key'] == 'SSS') & trips['all_same_team'] & trips['all_same_side']], 'triple'),
    ('RT_QUAD_SSSS_same_team_same_side',
     quads[quads['cond_key'] == 'SSSS|same_team_same_side'], 'quad'),
]
rt_rows = []
for name, d, kind in rt_specs:
    full = sum_trips(d) if kind == 'triple' else (sum_quads(d) if kind == 'quad' else sum_pairs(d))
    jk = jackknife(d, kind)
    rt_rows.append(dict(
        redteam_id=name, kind=kind, n=int(full['n_pairs']),
        n_games=full['n_games'], n_dates=full['n_dates'],
        joint=full['joint'], indep=full['indep'], delta=full['delta'],
        delta_ask=full['delta_ask'], p_cons_delta=full['p_cons_delta'],
        logo_min_delta=jk['logame_min'], logo_median_delta=jk['logame_median'],
        logo_frac_pos=jk['logame_frac_pos'],
        lodo_min_delta=jk['lodate_min'], lodo_median_delta=jk['lodate_median'],
        lodo_frac_pos=jk['lodate_frac_pos'],
        per_game_frac_pos=jk['per_game_frac_pos'],
    ))

# hardest-leg / nesting benchmark for SS and TT same-side pairs
def hardest_bench(d, label):
    if len(d) == 0:
        return dict(redteam_id=label, n=0)
    hard1 = (d['mid1'] <= d['mid2']).to_numpy()
    y1 = d['y1'].to_numpy(float); y2 = d['y2'].to_numpy(float)
    a1 = d['ask1'].to_numpy(float); a2 = d['ask2'].to_numpy(float)
    m1 = d['mid1'].to_numpy(float); m2 = d['mid2'].to_numpy(float)
    y_hard = np.where(hard1, y1, y2); y_easy = np.where(hard1, y2, y1)
    ask_hard = np.where(hard1, a1, a2); mid_hard = np.where(hard1, m1, m2)
    joint = y1 * y2
    both = joint
    v10 = float(np.mean((y_hard == 1) & (y_easy == 0)))  # harder hits, easier misses = violation
    v01 = float(np.mean((y_hard == 0) & (y_easy == 1)))
    gap_hard = float(np.mean(both - y_hard))  # == -v10
    gap_askhard = float(np.mean(both - ask_hard))
    gap_midhard = float(np.mean(both - mid_hard))
    gid = d['game_id'].to_numpy(); dte = d['date'].to_numpy()
    psi = (both - ask_hard) - gap_askhard
    p_askhard = cons_p(p_from(psi, gid, gap_askhard), p_from(psi, dte, gap_askhard))
    psi2 = (both - mid_hard) - gap_midhard
    p_midhard = cons_p(p_from(psi2, gid, gap_midhard), p_from(psi2, dte, gap_midhard))
    return dict(
        redteam_id=label, n=int(len(d)),
        joint=float(both.mean()), hard_hit=float(y_hard.mean()),
        easy_hit=float(y_easy.mean()),
        hard_ask=float(ask_hard.mean()), hard_mid=float(mid_hard.mean()),
        ask_prod=float((a1 * a2).mean()),
        gap_vs_hard_hit=gap_hard, gap_vs_hard_ask=gap_askhard,
        gap_vs_hard_mid=gap_midhard, p_cons_gap_vs_hard_ask=p_askhard,
        p_cons_gap_vs_hard_mid=p_midhard,
        violation_hard1_easy0=v10, hard0_easy1=v01,
        cond_easy_given_hard_hit=float(y_easy[y_hard == 1].mean()) if (y_hard == 1).any() else np.nan,
        cond_easy_given_hard_miss=float(y_easy[y_hard == 0].mean()) if (y_hard == 0).any() else np.nan,
    )


bench_rows = [
    hardest_bench(pairs[ss_core], 'RT_BENCH_SS_same_team_same_side'),
    hardest_bench(pairs[tt_core], 'RT_BENCH_TT_same_side'),
]
redteam = pd.DataFrame(rt_rows + bench_rows)

# ------------------------------------------------------------- holdout
hold = {}
hold['kalshi_ncaaf_rows_ge_2026_12_28'] = int(
    (legs['date_s'] >= '2026-12-28').sum())
hold['kalshi_ncaaf_max_date'] = str(legs['date_s'].max())
try:
    real = pd.read_parquet(f'{BASE}/real_distinct_legs.parquet')
    rc = real[real['sport'].astype(str).str.upper().isin(['CFB', 'NCAAF'])].copy()
    hold['real_distinct_cfb_rows'] = int(len(rc))
    hold['real_distinct_cfb_holdout_rows'] = int(rc['is_holdout'].sum()) if 'is_holdout' in rc.columns else None
    hold['real_distinct_cfb_max_placed_date'] = str(rc['placed_date'].max()) if len(rc) else None
    hold['real_distinct_cfb_player_prop_rows'] = int(
        rc['mtype'].astype(str).str.contains('player', case=False, na=False).sum())
    # late supplemental same-game pairs in real_distinct cfb (pre-holdout by date)
    rc['team_tok'] = rc['market_ticker'].apply(lambda t: parse_suffix(t)[0])
    rc['num'] = rc['market_ticker'].apply(lambda t: parse_suffix(t)[1])
    rc['mk'] = rc['market_ticker'].apply(market_of)
    rc['syes'] = (rc['side'].astype(str).str.lower() == 'yes').astype(int)
    prs = []
    for gk, sub in rc.groupby('game_key'):
        recs = sub.to_dict('records')
        for a, b in combinations(recs, 2):
            prs.append(dict(game_id=gk, date=str(a['placed_date']), key='+'.join(sorted([a['mk'], b['mk']])),
                            m1=a['mk'], m2=b['mk'],
                            same_team=bool(a['team_tok'] is not None and a['team_tok'] == b['team_tok']),
                            s1=a['syes'], s2=b['syes'],
                            y1=float(a['hit']), y2=float(b['hit']),
                            ask1=float(a['price']), ask2=float(b['price']),
                            mid1=float(a['price']), mid2=float(b['price'])))
    rp = pd.DataFrame(prs)
    hold['real_distinct_cfb_same_game_pairs'] = int(len(rp))
    if len(rp):
        rp['both'] = rp['y1'] * rp['y2']
        rp['ask_prod'] = rp['ask1'] * rp['ask2']
        rp['mid_prod'] = rp['mid1'] * rp['mid2']
        rp['same_side'] = rp['s1'] == rp['s2']
        ss_rp = rp[(rp['key'] == 'Spread+Spread') & rp['same_team'] & rp['same_side']]
        hold['real_distinct_cfb_SS_same_team_same_side_pairs'] = int(len(ss_rp))
        hold['real_distinct_cfb_SS_pair_joint'] = float(ss_rp['both'].mean()) if len(ss_rp) else None
        hold['real_distinct_cfb_SS_pair_askprod'] = float(ss_rp['ask_prod'].mean()) if len(ss_rp) else None
except Exception as e:
    hold['real_distinct_error'] = str(e)[:200]

# export holdout audit (ET slate date conversion; never slice UTC)
try:
    ex = pd.read_csv(EXPORT, low_memory=False)
    exn = ex[ex['sport'].astype(str).str.upper().isin(['NCAAF', 'CFB'])].copy()
    ts = pd.to_datetime(exn['time_placed_utc'], errors='coerce', utc=True)
    exn['slate_date'] = ts.dt.tz_convert('America/New_York').dt.date.astype(str)
    ho = exn[exn['slate_date'] >= '2026-12-28'].copy()
    hold['export_ncaaf_holdout_legs'] = int(len(ho))
    hold['export_ncaaf_holdout_settled_legs'] = int(ho['leg_result'].isin(['hit', 'miss']).sum())
    hold['export_ncaaf_holdout_games'] = int(ho['game_or_event'].nunique())
    hold['export_ncaaf_holdout_tickets'] = int(ho['ticket_id'].nunique())
    hold['export_ncaaf_holdout_unique_markets'] = int(ho['market_or_ticker'].nunique())
    sett = ho[ho['leg_result'].isin(['hit', 'miss'])].copy()
    hold['export_settled_games'] = int(sett['game_or_event'].nunique())
    hold['export_settled_tickets'] = int(sett['ticket_id'].nunique())
    hold['export_settled_unique_markets'] = int(sett['market_or_ticker'].nunique())
    hold['export_settled_leg_hit_rate'] = float((sett['leg_result'] == 'hit').mean()) if len(sett) else None
    # frozen prior rule: settled same-game 2-leg ticket groups
    scores = []
    for (tk, gm), sub in sett.groupby(['ticket_id', 'game_or_event']):
        if len(sub) < 2 or sub['fill_price'].isna().any():
            continue
        ys = (sub['leg_result'] == 'hit').astype(float).to_numpy()
        ps = sub['fill_price'].astype(float).to_numpy()
        scores.append((float(np.prod(ys)), float(np.prod(ps)), len(sub)))
    hold['export_holdout_prior_frozen_rule_n'] = len(scores)
    if scores:
        hold['export_holdout_prior_frozen_rule_joint'] = float(np.mean([s[0] for s in scores]))
        hold['export_holdout_prior_frozen_rule_fillprod'] = float(np.mean([s[1] for s in scores]))
        hold['export_holdout_prior_frozen_rule_gap_pp'] = (
            hold['export_holdout_prior_frozen_rule_joint'] -
            hold['export_holdout_prior_frozen_rule_fillprod']) * 100.0
    # R2 frozen candidate rules scored separately on settled holdout groups:
    # rule keys are ticker last-suffix team tokens; ET dates already applied.
    def leg_parse(t):
        return parse_suffix(str(t))
    hold['export_holdout_spread_legs_settled'] = int(
        sett['market_or_ticker'].astype(str).str.startswith('KXNCAAFSPREAD').sum())
    hold['export_holdout_total_legs_settled'] = int(
        sett['market_or_ticker'].astype(str).str.startswith('KXNCAAFTOTAL').sum())
    # SS same-team same-side spread pairs inside a settled ticket
    ss_scores = []
    tt_scores = []
    for (tk, gm), sub in sett.groupby(['ticket_id', 'game_or_event']):
        recs = sub.to_dict('records')
        for a, b in combinations(recs, 2):
            ta, tb = str(a['market_or_ticker']), str(b['market_or_ticker'])
            if (ta.startswith('KXNCAAFSPREAD') and tb.startswith('KXNCAAFSPREAD')
                    and str(a['side']).lower() == str(b['side']).lower()):
                ta_tok, ta_num = leg_parse(ta); tb_tok, tb_num = leg_parse(tb)
                if ta_tok is not None and ta_tok == tb_tok and ta_num != tb_num:
                    ys = [float(a['leg_result'] == 'hit'), float(b['leg_result'] == 'hit')]
                    ps = [float(a['fill_price']), float(b['fill_price'])]
                    ss_scores.append((float(np.prod(ys)), float(np.prod(ps))))
            if (ta.startswith('KXNCAAFTOTAL') and tb.startswith('KXNCAAFTOTAL')
                    and str(a['side']).lower() == str(b['side']).lower()):
                ys = [float(a['leg_result'] == 'hit'), float(b['leg_result'] == 'hit')]
                ps = [float(a['fill_price']), float(b['fill_price'])]
                tt_scores.append((float(np.prod(ys)), float(np.prod(ps))))
    hold['export_holdout_SS_rule_n'] = len(ss_scores)
    hold['export_holdout_TT_rule_n'] = len(tt_scores)
    if ss_scores:
        hold['export_holdout_SS_rule_joint'] = float(np.mean([s[0] for s in ss_scores]))
        hold['export_holdout_SS_rule_fillprod'] = float(np.mean([s[1] for s in ss_scores]))
    if tt_scores:
        hold['export_holdout_TT_rule_joint'] = float(np.mean([s[0] for s in tt_scores]))
        hold['export_holdout_TT_rule_fillprod'] = float(np.mean([s[1] for s in tt_scores]))
    # pseudo-replication diagnostics
    hold['export_settled_legs_per_market_max'] = int(
        sett.groupby('market_or_ticker').size().max()) if len(sett) else 0
    hold['export_settled_n_unique_legs_vs_ticket_legs'] = (
        f"{sett['market_or_ticker'].nunique()} unique / {len(sett)} rows")
except Exception as e:
    hold['export_error'] = str(e)[:200]

# frozen rule(s): pick discovery-supported top new rule (before touching holdout)
ev_new = res[res['evaluable'] & (res['kind'] != 'leg')]
disc = ev_new[ev_new['discovery_pass_delta'] & ev_new['discovery_pass_ask']]
top_rule = None
if len(disc):
    top = disc.sort_values('delta_ask', ascending=False).iloc[0]
    top_rule = dict(variant=top['variant'], family=top['family'], rule=top['rule'],
                    n=int(top['n_pairs']), joint=float(top['joint']),
                    ask_prod=float(top['ask_prod']), delta_ask=float(top['delta_ask']),
                    holdout_status='not evaluable in export (no matching settled legs)'
                    if top['variant'] not in ('SS_st_ss_both_R2KEEPleg',) else 'n=0 spreads')
hold['frozen_top_new_rule'] = top_rule

# --------------------------------------------------------------- outputs
res.to_csv(f'{OUT}/ledger_new_R2_NCAAF.csv', index=False)
legres.to_csv(f'{OUT}/leglevel_R2_NCAAF.csv', index=False)
redteam.to_csv(f'{OUT}/redteam_R2_NCAAF.csv', index=False)

holdout_rows = [
    dict(source='kalshi_legs_85_95 NCAAF', scope='rows date >= 2026-12-28', n=hold['kalshi_ncaaf_rows_ge_2026_12_28'],
         joint=None, price=None, gap_pp=None,
         note=f"max date {hold['kalshi_ncaaf_max_date']}"),
    dict(source='real_distinct_legs cfb', scope='is_holdout=1', n=hold.get('real_distinct_cfb_holdout_rows'),
         joint=None, price=None, gap_pp=None,
         note=f"max placed {hold.get('real_distinct_cfb_max_placed_date')}; SS same-team same-side pairs in late supplemental={hold.get('real_distinct_cfb_SS_same_team_same_side_pairs')}"),
    dict(source='real_ticket_legs_export NCAAF', scope='settled same-game 2-leg groups >=2026-12-28 ET',
         n=hold.get('export_holdout_prior_frozen_rule_n'),
         joint=hold.get('export_holdout_prior_frozen_rule_joint'),
         price=hold.get('export_holdout_prior_frozen_rule_fillprod'),
         gap_pp=hold.get('export_holdout_prior_frozen_rule_gap_pp'),
         note=f"ONE game ({hold.get('export_settled_games')} game), {hold.get('export_settled_tickets')} tickets, {hold.get('export_settled_unique_markets')} unique markets; pseudo-replicated"),
    dict(source='real_ticket_legs_export NCAAF', scope='R2 SS same-team same-side spread rule', n=hold.get('export_holdout_SS_rule_n'),
         joint=hold.get('export_holdout_SS_rule_joint'), price=hold.get('export_holdout_SS_rule_fillprod'), gap_pp=None,
         note='no settled SS pair in export holdout'),
    dict(source='real_ticket_legs_export NCAAF', scope='R2 TT same-side rule', n=hold.get('export_holdout_TT_rule_n'),
         joint=hold.get('export_holdout_TT_rule_joint'), price=hold.get('export_holdout_TT_rule_fillprod'), gap_pp=None,
         note='no settled TT pair in export holdout'),
]
pd.DataFrame(holdout_rows).to_csv(f'{OUT}/holdout_score_R2.csv', index=False)

# compact summary JSON
def rc(x):
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else float(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    return x


top_preview = []
for _, r in ev_new.sort_values('delta_ask', ascending=False).head(12).iterrows():
    top_preview.append(dict(
        variant=r['variant'], family=r['family'], n=int(r['n_pairs']),
        joint=rc(r['joint']), indep=rc(r['indep']),
        delta_pp=rc(r['delta'] * 100), ask_prod=rc(r['ask_prod']),
        delta_ask_pp=rc(r['delta_ask'] * 100),
        fold_stability=str(r['fold_stability']),
        q_bh_delta=rc(r['q_bh_delta']), q_bh_ask=rc(r['q_bh_ask']),
        p_bonf_delta=rc(r['p_bonf_delta']),
        discovery_pass_delta=bool(r['discovery_pass_delta']),
        discovery_pass_ask=bool(r['discovery_pass_ask']),
        verdict=str(r['verdict']),
    ))
rt_preview = redteam.to_dict('records')
leg_preview = legres.replace({np.nan: None}).to_dict('records')

summ = dict(
    universe=dict(raw_ncaaf_rows=n_raw, dual_side_tickers=n_dual,
                  primary_legs=n_legs, n_pairs=len(pairs), n_triples=len(trips),
                  n_quads=int(len(quads)), n_xss=int(len(xss)), n_xtt=int(len(xtt)),
                  base_leg_hit=float(legs['y'].mean()),
                  date_min=str(legs['date_s'].min()), date_max=str(legs['date_s'].max()),
                  n_games=int(legs['game_id'].nunique()), n_dates=int(legs['date_s'].nunique())),
    variants=dict(new_primary_rows=int(len(res)),
                  new_evaluable=int(m_new),
                  m_bh_new=m_new,
                  prior_names_overlapped=int(res['prior_name_overlap'].sum()),
                  bh_pass_delta=int(res['bh_pass_delta'].sum()),
                  bh_pass_ask=int(res['bh_pass_ask'].sum()),
                  bonf_pass_delta=int(res['bonf_pass_delta'].sum()),
                  discovery_pass_delta=int(res['discovery_pass_delta'].sum()),
                  discovery_pass_ask=int(res['discovery_pass_ask'].sum()),
                  leg_level_rows=int(len(legres)),
                  redteam_rows=int(len(redteam))),
    top_new_variants=top_preview,
    leg_level=leg_preview,
    redteam=rt_preview,
    holdout=hold,
)
with open(f'{OUT}/summary_R2_NCAAF.json', 'w') as f:
    json.dump(summ, f, indent=1, default=str)

# append to project ledger in OUT only (do not touch shared ledger)
with open(f'{OUT}/multiple_testing_ledger_R2.jsonl', 'w') as f:
    f.write(json.dumps(dict(
        recorded_pt='2026-12-30', lane='GB200-036-R2_ncaaf_D_corr',
        theme='D_correlation', sport='NCAAF',
        new_variants=int(len(res)), new_evaluable=int(m_new),
        bh_pass_delta=int(res['bh_pass_delta'].sum()),
        discovery_pass_delta=int(res['discovery_pass_delta'].sum()),
        discovery_pass_ask=int(res['discovery_pass_ask'].sum()),
        confirmed=0, research_only=True)) + '\n')

# compact stdout
cols = ['variant', 'family', 'n_pairs', 'n_games', 'joint', 'indep', 'delta',
        'ask_prod', 'delta_ask', 'fold_stability', 'q_bh_delta', 'q_bh_ask',
        'discovery_pass_delta', 'discovery_pass_ask', 'verdict']
print(res[cols].to_string(index=False, max_colwidth=40))
print('\nLEG LEVEL')
print(legres.to_string(index=False, max_colwidth=40))
print('\nREDTEAM')
print(redteam.to_string(index=False, max_colwidth=40))
print('\nHOLDOUT', json.dumps(hold, default=str))
import resource
print('peak_rss_mb', int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024))
