#!/usr/bin/env python3
"""GB200-036-R3 refill pass 3: NCAAF same-game / same-player correlation.

NEW variants only (no repeat of R1 pass 1's 70 rows, refill 1b's 16 rows, or
R2's 19 primary rows).  Focus areas:
  A. ladder-size / line-level / side / quote / weekday conditioning of the
     discovery-supported SS same-team same-side and TT same-side pairs
  B. new cross-game opposite-side controls
  C. red-team: nesting + hardest-leg benchmark for TRI/QUAD ladders,
     leave-one-team-out jackknife (new cluster)
  D. leg-level 80-95% band cells (Blaine priority): ask-band x hardest/easiest,
     ladder size, line value, quote minute, weekday, price bin, market type
  E. holdout audit and frozen-rule scoring once at the end (separate)

Research only. Read-only derived extracts. No DB, no bets, no git push.
Writes only into this work directory.
"""
import os, re, math, json
from itertools import combinations
import numpy as np
import pandas as pd
from scipy.stats import t as tdist

BASE = '/workspace/master-betting/research/gb200_zero_miss/inputs'
OUT = ('/workspace/master-betting/research/freebuff_runs/'
       '00_FBQ-GB200-036-R3_ncaaf_D_corr_work')
os.makedirs(OUT, exist_ok=True)
R1_LEDGER = ('/workspace/master-betting/research/freebuff_runs/'
             '00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1_work/ledger_new_NCAAF_036R1.csv')
R1B_LEDGER = ('/workspace/master-betting/research/freebuff_runs/'
              '00_FBQ-GB200-036-R1_ncaaf_D_corr_refill1b_work/ledger_new_NCAAF_036R1b.csv')
R2_LEDGER = ('/workspace/master-betting/research/freebuff_runs/'
             '00_FBQ-GB200-036-R2_ncaaf_D_corr_work/ledger_new_R2_NCAAF.csv')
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
del k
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
cf['dow'] = pd.to_datetime(cf['date_s'], errors='coerce').dt.dayofweek
cf['is_sat'] = (cf['dow'] == 5).astype(int)

side_n = cf.groupby('kalshi_ticker')['side'].nunique()
dual_tickers = sorted(side_n[side_n > 1].index.tolist())
legs = cf[~cf['kalshi_ticker'].isin(dual_tickers)].reset_index(drop=True)
legs = legs[legs['mkt'].isin(['Spread', 'Total', 'ML'])].reset_index(drop=True)
n_raw, n_dual, n_legs = len(cf), len(dual_tickers), len(legs)
del cf

# player-prop audit (structurally absent in NCAAF)
player_audit = dict(
    player_nonnull=int(legs['player'].notna().sum()) if 'player' in legs else None,
    leg_type_vals=sorted(legs['leg_type'].astype(str).unique().tolist()),
    stat_family_vals=sorted(legs['stat_family'].astype(str).unique().tolist()),
)

# ladder size context for spread legs (game, team, side)
sl = legs[legs['mkt'] == 'Spread'].copy()
sl['ladder_n'] = sl.groupby(['game_id', 'team_parse', 'syes'])['mid'].transform('size')
tl = legs[legs['mkt'] == 'Total'].copy()
tl['tot_n'] = tl.groupby(['game_id', 'syes'])['mid'].transform('size')
legs = pd.concat([sl, tl, legs[legs['mkt'] == 'ML']], ignore_index=True).copy()
del sl, tl

COLS = ['kalshi_ticker', 'mkt', 'team_parse', 'num', 'y', 'ask', 'bid', 'mid',
        'width', 'syes', 'qmin', 'date_s', 'game_id', 'is_sat', 'ladder_n']
for c in ('ladder_n',):
    pass
legs['ladder_n'] = legs['ladder_n'].fillna(-1) if 'ladder_n' in legs else -1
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
            game_id=gid, date=a['date_s'], is_sat=a['is_sat'],
            key='+'.join(sorted([a['mkt'], b['mkt']])),
            same_team=bool(a['team_parse'] is not None and b['team_parse'] is not None
                           and a['team_parse'] == b['team_parse']),
            team=a['team_parse'] if (a['team_parse'] is not None and
                                      a['team_parse'] == b['team_parse']) else None,
            s1=a['syes'], s2=b['syes'], y1=a['y'], y2=b['y'],
            ask1=a['ask'], ask2=b['ask'], bid1=a['bid'], bid2=b['bid'],
            mid1=a['mid'], mid2=b['mid'],
            w1=a['width'], w2=b['width'], q1=a['qmin'], q2=b['qmin'],
            num1=a['num'], num2=b['num'],
            ln1=a['ladder_n'], ln2=b['ladder_n'],
            m1=a['mkt'], m2=b['mkt'],
        ))
pairs = pd.DataFrame(prows)
del prows
pairs['both'] = pairs['y1'] * pairs['y2']
pairs['ask_prod'] = pairs['ask1'] * pairs['ask2']
pairs['mid_prod'] = pairs['mid1'] * pairs['mid2']
pairs['same_side'] = pairs['s1'] == pairs['s2']

# ------------------------------------------------------------------ triples/quads (same-team same-side spreads only)
spread_legs = legs[legs['mkt'] == 'Spread']
trows = []
qrows = []
for (gid, team, syes), sub in spread_legs.groupby(['game_id', 'team_parse', 'syes'], observed=True):
    recs = sub[COLS].to_dict('records')
    if len(recs) >= 3:
        for t in combinations(recs, 3):
            trows.append(dict(
                game_id=gid, date=t[0]['date_s'], team=team,
                y1=t[0]['y'], y2=t[1]['y'], y3=t[2]['y'],
                ask1=t[0]['ask'], ask2=t[1]['ask'], ask3=t[2]['ask'],
                mid1=t[0]['mid'], mid2=t[1]['mid'], mid3=t[2]['mid'],
                num1=t[0]['num'], num2=t[1]['num'], num3=t[2]['num'],
            ))
    if len(recs) >= 4:
        for q in combinations(recs, 4):
            qrows.append(dict(
                game_id=gid, date=q[0]['date_s'], team=team,
                y1=q[0]['y'], y2=q[1]['y'], y3=q[2]['y'], y4=q[3]['y'],
                ask1=q[0]['ask'], ask2=q[1]['ask'], ask3=q[2]['ask'], ask4=q[3]['ask'],
                mid1=q[0]['mid'], mid2=q[1]['mid'], mid3=q[2]['mid'], mid4=q[3]['mid'],
                num1=q[0]['num'], num2=q[1]['num'], num3=q[2]['num'], num4=q[3]['num'],
            ))
trips = pd.DataFrame(trows); del trows
quads = pd.DataFrame(qrows); del qrows
if len(trips):
    trips['y123'] = trips['y1'] * trips['y2'] * trips['y3']
    trips['ask_prod'] = trips['ask1'] * trips['ask2'] * trips['ask3']
    trips['mid_prod'] = trips['mid1'] * trips['mid2'] * trips['mid3']
if len(quads):
    quads['y1234'] = quads['y1'] * quads['y2'] * quads['y3'] * quads['y4']
    quads['ask_prod'] = (quads['ask1'] * quads['ask2'] * quads['ask3'] * quads['ask4'])
    quads['mid_prod'] = (quads['mid1'] * quads['mid2'] * quads['mid3'] * quads['mid4'])

# ------------------------------------------------------ cross-game controls (new opposite-side + same-side)
xss_rows, xtt_rows, xss_opp, xtt_opp = [], [], [], []
for dte, sub in legs.groupby('date_s', observed=True):
    gids = sorted(sub['game_id'].unique())
    by_g = {g: sub[sub['game_id'] == g][COLS].to_dict('records') for g in gids}
    for i in range(len(gids) - 1):
        left, right = by_g[gids[i]], by_g[gids[i + 1]]
        for a in left:
            if a['mkt'] not in ('Spread', 'Total'):
                continue
            for b in right:
                if a['mkt'] != b['mkt']:
                    continue
                rec = dict(game_id=f'{gids[i]}|{gids[i + 1]}', date=dte,
                           s1=a['syes'], s2=b['syes'], y1=a['y'], y2=b['y'],
                           ask1=a['ask'], ask2=b['ask'], mid1=a['mid'], mid2=b['mid'])
                if a['syes'] == b['syes']:
                    (xss_rows if a['mkt'] == 'Spread' else xtt_rows).append(rec)
                else:
                    (xss_opp if a['mkt'] == 'Spread' else xtt_opp).append(rec)
xss = pd.DataFrame(xss_rows); del xss_rows
xtt = pd.DataFrame(xtt_rows); del xtt_rows
xss_opp = pd.DataFrame(xss_opp)
xtt_opp = pd.DataFrame(xtt_opp)
for df in (xss, xtt, xss_opp, xtt_opp):
    if len(df):
        df['both'] = df['y1'] * df['y2']
        df['ask_prod'] = df['ask1'] * df['ask2']
        df['mid_prod'] = df['mid1'] * df['mid2']

print('universe: raw=%d dual=%d legs=%d pairs=%d triples=%d quads=%d '
      'xss=%d xtt=%d xss_opp=%d xtt_opp=%d' % (
          n_raw, n_dual, n_legs, len(pairs), len(trips), len(quads),
          len(xss), len(xtt), len(xss_opp), len(xtt_opp)), flush=True)

# ------------------------------------------------------------- inference
def phi(y1, y2):
    n = len(y1)
    if n == 0:
        return np.nan
    n11 = float(np.sum((y1 == 1) & (y2 == 1)))
    n1, n2 = float(np.sum(y1)), float(np.sum(y2))
    den = math.sqrt(max(n1 * (n - n1) * n2 * (n - n2), 0.0))
    return (n11 * n - n1 * n2) / den if den else np.nan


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


def sum_quads(d):
    n = len(d)
    if n == 0:
        return None
    ys = [d[f'y{i}'].to_numpy(float) for i in range(1, 5)]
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
both_yes = (pairs['s1'] == 1) & (pairs['s2'] == 1)
both_no = (pairs['s1'] == 0) & (pairs['s2'] == 0)
same_q = pairs['q1'].notna() & pairs['q2'].notna() & (pairs['q1'] == pairs['q2'])
narrow = (pairs['w1'] <= 0.0101) & (pairs['w2'] <= 0.0101)
lsize = pairs['ln1']  # same group so ln1 == ln2
line_min = pairs[['num1', 'num2']].min(axis=1)
line_max = pairs[['num1', 'num2']].max(axis=1)
line_gap = (pairs['num1'] - pairs['num2']).abs()

# A1. SS same-team same-side ladder structure / side / quote / timing
add('SS_st_ss_ladder2', 'ladder structure',
    'Spread+Spread same-team same-side, team-side ladder has exactly 2 lines',
    pairs[ss_core & (lsize == 2)])
add('SS_st_ss_ladder3plus', 'ladder structure',
    'Spread+Spread same-team same-side, team-side ladder has >=3 lines',
    pairs[ss_core & (lsize >= 3)])
add('SS_st_ss_both_line_le3', 'ladder structure',
    'Spread+Spread same-team same-side, both lines <=3',
    pairs[ss_core & (line_max <= 3)])
add('SS_st_ss_both_line_4_7', 'ladder structure',
    'Spread+Spread same-team same-side, both lines 4-7',
    pairs[ss_core & (line_min >= 4) & (line_max <= 7)])
add('SS_st_ss_any_line_ge8', 'ladder structure',
    'Spread+Spread same-team same-side, at least one line >=8',
    pairs[ss_core & (line_max >= 8)])
add('SS_st_ss_adjacent_lines', 'ladder structure',
    'Spread+Spread same-team same-side, line gap exactly 1',
    pairs[ss_core & (line_gap == 1)])
add('SS_st_ss_line_gap_ge2', 'ladder structure',
    'Spread+Spread same-team same-side, line gap >=2',
    pairs[ss_core & (line_gap >= 2)])
add('SS_st_ss_both_yes', 'side conditioning',
    'Spread+Spread same-team same-side, both legs side=yes',
    pairs[ss_core & both_yes])
add('SS_st_ss_both_no', 'side conditioning',
    'Spread+Spread same-team same-side, both legs side=no',
    pairs[ss_core & both_no])
add('SS_st_ss_same_quote', 'quote/timing conditioning',
    'Spread+Spread same-team same-side, both legs quoted at the same minute',
    pairs[ss_core & same_q])
add('SS_st_ss_both60_narrow', 'quote/timing conditioning',
    'Spread+Spread same-team same-side, both quoted 60m and both width<=1c',
    pairs[ss_core & (pairs['q1'] == 60) & (pairs['q2'] == 60) & narrow])
add('SS_st_ss_weekday_sat', 'weekday conditioning',
    'Spread+Spread same-team same-side, Saturday games',
    pairs[ss_core & (pairs['is_sat'] == 1)])
add('SS_st_ss_weekday_non_sat', 'weekday conditioning',
    'Spread+Spread same-team same-side, non-Saturday games',
    pairs[ss_core & (pairs['is_sat'] == 0)])
add('SS_st_ss_any_ask_ge93', 'price tail conditioning',
    'Spread+Spread same-team same-side, at least one ask >=93c',
    pairs[ss_core & ((pairs['ask1'] >= 0.93) | (pairs['ask2'] >= 0.93))])
add('SS_st_ss_both_bid_ge85', 'price tail conditioning',
    'Spread+Spread same-team same-side, both bids >=85c',
    pairs[ss_core & (pairs['bid1'] >= 0.85) & (pairs['bid2'] >= 0.85)])

# A2. TT same-side new conditioning
add('TT_same_side_total_le44', 'TT line/timing conditioning',
    'Total+Total same-side, both totals <=44',
    pairs[tt_core & (line_max <= 44)])
add('TT_same_side_total_45_54', 'TT line/timing conditioning',
    'Total+Total same-side, both totals 45-54',
    pairs[tt_core & (line_min >= 45) & (line_max <= 54)])
add('TT_same_side_total_ge55', 'TT line/timing conditioning',
    'Total+Total same-side, both totals >=55',
    pairs[tt_core & (line_min >= 55)])
add('TT_same_side_same_quote', 'TT line/timing conditioning',
    'Total+Total same-side, both quoted at the same minute',
    pairs[tt_core & same_q])
add('TT_same_side_both30_narrow', 'TT line/timing conditioning',
    'Total+Total same-side, both quoted 30m and both width<=1c',
    pairs[tt_core & (pairs['q1'] == 30) & (pairs['q2'] == 30) & narrow])
add('TT_same_side_weekday_sat', 'TT weekday conditioning',
    'Total+Total same-side, Saturday games',
    pairs[tt_core & (pairs['is_sat'] == 1)])
add('TT_same_side_weekday_non_sat', 'TT weekday conditioning',
    'Total+Total same-side, non-Saturday games',
    pairs[tt_core & (pairs['is_sat'] == 0)])
add('TT_same_side_any_ask_ge93', 'TT price tail conditioning',
    'Total+Total same-side, at least one ask >=93c',
    pairs[tt_core & ((pairs['ask1'] >= 0.93) | (pairs['ask2'] >= 0.93))])

# B. new cross-game controls
add('XGAME_SS_opp_side', 'cross-game controls (new)',
    'two Spread legs opposite side from adjacent different games same date',
    xss_opp)
add('XGAME_TT_opp_side', 'cross-game controls (new)',
    'two Total legs opposite side from adjacent different games same date',
    xtt_opp)

# ---------------------------------------------------------- evaluation
results = []
for sp in specs:
    d = sp['df']
    rec = dict(variant=sp['name'], family=sp['family'], rule=sp['rule'], kind=sp['kind'])
    if len(d) == 0:
        rec.update(n_pairs=0, n_games=0, n_dates=0, evaluable=False)
        results.append(rec)
        continue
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
        fs = sum_pairs(df_)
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
del pairs, xss, xtt, xss_opp, xtt_opp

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
    q = ranked * len(v) / np.arange(1, len(v) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0, 1)
    tmp = np.empty(len(v)); tmp[order] = q
    out[ok] = tmp
    return out


ev_mask = res['evaluable'].astype(bool)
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

# combined BH with prior R1/R1b/R2 evaluable new rows (delta)
prior_p = []
prior_names = set()
for path in (R1_LEDGER, R1B_LEDGER, R2_LEDGER):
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
n_prior = len(prior_p)
new_ps = res.loc[ev_mask, 'p_cons_delta'].to_numpy(float)
q_new_combined = np.full(len(res), np.nan)
if len(new_ps):
    tmp = bh(np.concatenate([new_ps, np.array(prior_p, float)]))
    q_new_combined[ev_mask.to_numpy()] = tmp[:len(new_ps)]
res['q_bh_delta_combined'] = q_new_combined


def verdict(r):
    if not r.get('evaluable', False):
        return 'NOT CONFIRMED (n too small)'
    if r['family'].startswith('cross-game controls'):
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

sl = legs[spread_mask].copy()
sl['grp_n'] = sl.groupby(['game_id', 'team_parse', 'syes'])['mid'].transform('size')
sl['grp_min_mid'] = sl.groupby(['game_id', 'team_parse', 'syes'])['mid'].transform('min')
sl['grp_max_mid'] = sl.groupby(['game_id', 'team_parse', 'syes'])['mid'].transform('max')
sl['is_hardest'] = (sl['grp_n'] >= 2) & (sl['mid'] <= sl['grp_min_mid'] + 1e-12)
sl['is_easiest'] = (sl['grp_n'] >= 2) & (sl['mid'] >= sl['grp_max_mid'] - 1e-12)
sl['is_middle'] = (sl['grp_n'] >= 3) & (~sl['is_hardest']) & (~sl['is_easiest'])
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

hi = legs['ask'] >= 0.90
lo = legs['ask'] < 0.90

leg_groups = [
    ('LEG_spread_hardest_ask85_90', sl[sl['is_hardest'] & (sl['ask'] < 0.90)],
     'hardest leg of same-team same-side spread ladder, ask 85-89.9c'),
    ('LEG_spread_hardest_ask90_95', sl[sl['is_hardest'] & (sl['ask'] >= 0.90)],
     'hardest leg of same-team same-side spread ladder, ask 90-95c'),
    ('LEG_spread_easiest_ask85_90', sl[sl['is_easiest'] & (sl['ask'] < 0.90)],
     'easiest leg of same-team same-side spread ladder, ask 85-89.9c'),
    ('LEG_spread_easiest_ask90_95', sl[sl['is_easiest'] & (sl['ask'] >= 0.90)],
     'easiest leg of same-team same-side spread ladder, ask 90-95c'),
    ('LEG_spread_middle_ask85_90', sl[sl['is_middle'] & (sl['ask'] < 0.90)],
     'middle leg of >=3-line same-team same-side spread ladder, ask 85-89.9c'),
    ('LEG_spread_middle_ask90_95', sl[sl['is_middle'] & (sl['ask'] >= 0.90)],
     'middle leg of >=3-line same-team same-side spread ladder, ask 90-95c'),
    ('LEG_total_hardest_ask85_90', tl[tl['is_hardest'] & (tl['ask'] < 0.90)],
     'hardest same-side total, ask 85-89.9c'),
    ('LEG_total_hardest_ask90_95', tl[tl['is_hardest'] & (tl['ask'] >= 0.90)],
     'hardest same-side total, ask 90-95c'),
    ('LEG_total_easiest_ask85_90', tl[tl['is_easiest'] & (tl['ask'] < 0.90)],
     'easiest same-side total, ask 85-89.9c'),
    ('LEG_total_easiest_ask90_95', tl[tl['is_easiest'] & (tl['ask'] >= 0.90)],
     'easiest same-side total, ask 90-95c'),
    ('LEG_spread_ladder_size_2', sl[sl['grp_n'] == 2],
     'Spread legs in a 2-line same-team same-side ladder'),
    ('LEG_spread_ladder_size_3plus', sl[sl['grp_n'] >= 3],
     'Spread legs in a >=3-line same-team same-side ladder'),
    ('LEG_spread_line_le3', sl[sl['num'] <= 3],
     'Spread legs with line <=3'),
    ('LEG_spread_line_4_7', sl[(sl['num'] >= 4) & (sl['num'] <= 7)],
     'Spread legs with line 4-7'),
    ('LEG_spread_line_ge8', sl[sl['num'] >= 8],
     'Spread legs with line >=8'),
    ('LEG_quote_60', legs[legs['qmin'] == 60], 'legs quoted 60m pre-start'),
    ('LEG_quote_30', legs[legs['qmin'] == 30], 'legs quoted 30m pre-start'),
    ('LEG_weekday_sat', legs[legs['is_sat'] == 1], 'legs in Saturday games'),
    ('LEG_weekday_non_sat', legs[legs['is_sat'] == 0], 'legs in non-Saturday games'),
    ('LEG_ask_bin_85_87', legs[(legs['ask'] >= 0.85) & (legs['ask'] < 0.88)],
     'legs with ask 85-87c'),
    ('LEG_ask_bin_88_90', legs[(legs['ask'] >= 0.88) & (legs['ask'] < 0.91)],
     'legs with ask 88-90c'),
    ('LEG_ask_bin_91_92', legs[(legs['ask'] >= 0.91) & (legs['ask'] < 0.93)],
     'legs with ask 91-92c'),
    ('LEG_ask_bin_93_95', legs[(legs['ask'] >= 0.93) & (legs['ask'] <= 0.95)],
     'legs with ask 93-95c'),
    ('LEG_market_ML', legs[legs['mkt'] == 'ML'], 'Moneyline legs'),
    ('LEG_market_Spread', sl, 'Spread legs'),
    ('LEG_market_Total', tl, 'Total legs'),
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
    if len(dA) == 0 or len(dB) == 0:
        return dict(variant=name, rule=rule, nA=len(dA), nB=len(dB), diff_edge_ask=np.nan)
    a = pd.DataFrame({'v': dA['y'].to_numpy(float) - dA['ask'].to_numpy(float),
                      'g': 1, 'cl': dA['game_id'].to_numpy(), 'd': dA['date_s'].to_numpy()})
    b = pd.DataFrame({'v': dB['y'].to_numpy(float) - dB['ask'].to_numpy(float),
                      'g': 0, 'cl': dB['game_id'].to_numpy(), 'd': dB['date_s'].to_numpy()})
    dat = pd.concat([a, b], ignore_index=True)
    mA, mB = a['v'].mean(), b['v'].mean()
    pA, pB = len(a) / len(dat), len(b) / len(dat)
    psi = np.where(dat['g'].to_numpy() == 1, (dat['v'].to_numpy() - mA) / pA,
                   -(dat['v'].to_numpy() - mB) / pB)
    est = float(mA - mB)
    p = p_from(psi, dat['cl'].to_numpy(), est)
    p2 = p_from(psi, dat['d'].to_numpy(), est)
    return dict(variant=name, rule=rule, nA=int(len(a)), nB=int(len(b)),
                hitA=float(dA['y'].mean()), hitB=float(dB['y'].mean()),
                askA=float(dA['ask'].mean()), askB=float(dB['ask'].mean()),
                diff_edge_ask=est, p_cons=float(cons_p(p, p2)))


contrasts = [
    contrast_leg(sl[sl['is_hardest'] & (sl['ask'] >= 0.90)], sl[sl['is_easiest'] & (sl['ask'] >= 0.90)],
                 'LEG_CONTRAST_spread_hardest_minus_easiest_90_95',
                 'hardest minus easiest leg edge vs ask in 90-95c spread ladders'),
    contrast_leg(sl[sl['is_hardest'] & (sl['ask'] >= 0.90)], sl[sl['is_hardest'] & (sl['ask'] < 0.90)],
                 'LEG_CONTRAST_spread_hardest_90_95_minus_85_90',
                 'hardest spread ladder leg edge vs ask, 90-95c minus 85-90c'),
    contrast_leg(tl[tl['is_hardest'] & (tl['ask'] >= 0.90)], tl[tl['is_easiest'] & (tl['ask'] >= 0.90)],
                 'LEG_CONTRAST_total_hardest_minus_easiest_90_95',
                 'hardest minus easiest same-side total edge vs ask, 90-95c'),
]
legres = pd.concat([legres, pd.DataFrame(contrasts)], ignore_index=True)

# ------------------------------------------------------- red-team (new)
# nesting + hardest-leg benchmark for TRI/QUAD same-team same-side spread ladders
def hardest_bench_k(d, k):
    n = len(d)
    if n == 0:
        return dict(redteam_id=f'RT_BENCH_{k}', n=0)
    ys = np.column_stack([d[f'y{i}'].to_numpy(float) for i in range(1, k + 1)])
    asks = np.column_stack([d[f'ask{i}'].to_numpy(float) for i in range(1, k + 1)])
    mids = np.column_stack([d[f'mid{i}'].to_numpy(float) for i in range(1, k + 1)])
    joint = np.prod(ys, axis=1)
    # hardest = lowest mid; choose index argmin mid
    hi_idx = np.argmin(mids, axis=1)
    y_hard = ys[np.arange(n), hi_idx]
    ask_hard = asks[np.arange(n), hi_idx]
    mid_hard = mids[np.arange(n), hi_idx]
    # violation: harder hits (1) while any easier misses (0)
    any_easy_miss = np.zeros(n, dtype=bool)
    for j in range(k):
        maskj = (hi_idx != j)
        any_easy_miss |= maskj & (ys[:, j] == 0)
    v_hard1_easymiss = float(np.mean((y_hard == 1) & any_easy_miss))
    v_hard0_easyall = float(np.mean((y_hard == 0) & np.all(ys == 1, axis=1)))
    joint_hard_gap = float(np.mean(joint - y_hard))
    gap_askhard = float(np.mean(joint - ask_hard))
    gap_midhard = float(np.mean(joint - mid_hard))
    gid = d['game_id'].to_numpy(); dte = d['date'].to_numpy()
    psi_a = (joint - ask_hard) - gap_askhard
    psi_m = (joint - mid_hard) - gap_midhard
    return dict(
        redteam_id=f'RT_BENCH_{k}s_same_team_same_side', n=int(n),
        joint=float(joint.mean()), hard_hit=float(y_hard.mean()),
        hard_ask=float(ask_hard.mean()), hard_mid=float(mid_hard.mean()),
        ask_prod=float(d['ask_prod'].mean()),
        gap_vs_hard_hit=joint_hard_gap,
        gap_vs_hard_ask=gap_askhard, gap_vs_hard_mid=gap_midhard,
        p_cons_gap_vs_hard_ask=cons_p(p_from(psi_a, gid, gap_askhard), p_from(psi_a, dte, gap_askhard)),
        p_cons_gap_vs_hard_mid=cons_p(p_from(psi_m, gid, gap_midhard), p_from(psi_m, dte, gap_midhard)),
        violation_hard1_easymiss=v_hard1_easymiss,
        violation_hard0_easyall=v_hard0_easyall,
        cond_easy_all_given_hard_hit=float(np.mean(np.all(ys == 1, axis=1)[y_hard == 1])) if (y_hard == 1).any() else np.nan,
        cond_easy_all_given_hard_miss=float(np.mean(np.all(ys == 1, axis=1)[y_hard == 0])) if (y_hard == 0).any() else np.nan,
    )


bench_rows = [hardest_bench_k(trips, 3), hardest_bench_k(quads, 4)]

# leave-one-team-out jackknife for SS-based candidates (new cluster vs R2 LOGO/LODO)
def jackknife_team_ss(d, kind):
    if len(d) == 0:
        return dict(n=0)
    if kind == 'triple':
        cols = [f'y{i}' for i in range(1, 4)]; prod = 'y123'
        def est(g):
            n = g['n'].sum(); m = [g[f's{i}'].sum() / n for i in range(1, 4)]
            return g['sp'].sum() / n - float(np.prod(m))
    elif kind == 'quad':
        cols = [f'y{i}' for i in range(1, 5)]; prod = 'y1234'
        def est(g):
            n = g['n'].sum(); m = [g[f's{i}'].sum() / n for i in range(1, 5)]
            return g['sp'].sum() / n - float(np.prod(m))
    else:
        cols = ['y1', 'y2']; prod = 'both'
        def est(g):
            n = g['n'].sum(); m1 = g['s1'].sum() / n; m2 = g['s2'].sum() / n
            return g['sp'].sum() / n - m1 * m2
    dat = d.copy()
    dat['_n'] = 1
    for i, c in enumerate(cols, 1):
        dat[f'_s{i}'] = dat[c]
    dat['_sp'] = dat[prod]
    g = dat.groupby('team', observed=True).agg(
        n=('_n', 'sum'), sp=('_sp', 'sum'),
        **{f's{i}': (f'_s{i}', 'sum') for i in range(1, len(cols) + 1)})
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
        vals.append(est(pd.DataFrame([d2])))
    vals = np.array(vals, float)
    return dict(loteam_n=len(vals), loteam_min=float(vals.min()) if len(vals) else np.nan,
                loteam_median=float(np.median(vals)) if len(vals) else np.nan,
                loteam_max=float(vals.max()) if len(vals) else np.nan,
                loteam_frac_pos=float((vals > 0).mean()) if len(vals) else np.nan)


ss_pairs_core = None  # rebuild from full spec list frames is costly; use legs directly? use stored frames below
# keep references to key frames before deletion? pairs was deleted; recompute lightweight from specs? Instead
# compute SS/TT frames from specs stored earlier is not possible after del pairs, so use legs to rebuild only SS core.
# (cheap: pairs deleted above; build SS core pairs from legs)
legs_ss = legs[legs['mkt'] == 'Spread']
core_rows = []
for (gid, team, syes), sub in legs_ss.groupby(['game_id', 'team_parse', 'syes'], observed=True):
    recs = sub[COLS].to_dict('records')
    if len(recs) < 2:
        continue
    for a, b in combinations(recs, 2):
        core_rows.append(dict(game_id=gid, date=a['date_s'], team=team,
                              y1=a['y'], y2=b['y'], both=a['y'] * b['y']))
ss_core_df = pd.DataFrame(core_rows); del core_rows
rt_rows = []
for name, d, kind in [
    ('RT_LOTEAM_SS_same_team_same_side', ss_core_df, 'pair'),
    ('RT_LOTEAM_TRI_SSS', trips, 'triple'),
    ('RT_LOTEAM_QUAD_SSSS', quads, 'quad'),
]:
    jk = jackknife_team_ss(d, kind)
    full = sum_trips(d) if kind == 'triple' else (sum_quads(d) if kind == 'quad' else None)
    if full is None:
        # pair delta = joint - mean1*mean2
        y1 = d['y1'].to_numpy(float); y2 = d['y2'].to_numpy(float)
        delta = float(d['both'].mean() - y1.mean() * y2.mean())
        n = len(d)
    else:
        delta = full['delta']; n = full['n_pairs']
    rt_rows.append(dict(redteam_id=name, kind=kind, n=int(n), delta=delta, **jk))

redteam = pd.DataFrame(bench_rows + rt_rows)

# also keep pre-deletion key candidate recomputations for report: SS/TT discovery candidates
# (use legs reconstruction for SS/TT core; delta & ask gap)
def pair_stats_from_legs():
    rows = []
    # SS same-team same-side all
    d = ss_core_df
    y1 = d['y1'].to_numpy(float); y2 = d['y2'].to_numpy(float)
    rows.append(dict(name='SS_same_team_same_side', n=len(d),
                     joint=float(d['both'].mean()),
                     indep=float(y1.mean() * y2.mean()),
                     delta=float(d['both'].mean() - y1.mean() * y2.mean())))
    return rows


# ------------------------------------------------------------- holdout
hold = {}
hold['kalshi_ncaaf_rows_ge_2026_12_28'] = int((legs['date_s'] >= '2026-12-28').sum())
hold['kalshi_ncaaf_max_date'] = str(legs['date_s'].max())
try:
    real = pd.read_parquet(f'{BASE}/real_distinct_legs.parquet')
    rc = real[real['sport'].astype(str).str.upper().isin(['CFB', 'NCAAF'])].copy()
    hold['real_distinct_cfb_rows'] = int(len(rc))
    hold['real_distinct_cfb_holdout_rows'] = int(rc['is_holdout'].sum()) if 'is_holdout' in rc.columns else None
    hold['real_distinct_cfb_max_placed_date'] = str(rc['placed_date'].max()) if len(rc) else None
    hold['real_distinct_cfb_player_prop_rows'] = int(
        rc['mtype'].astype(str).str.contains('player', case=False, na=False).sum())
except Exception as e:
    hold['real_distinct_error'] = str(e)[:200]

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
    hold['export_holdout_spread_legs_settled'] = int(
        sett['market_or_ticker'].astype(str).str.startswith('KXNCAAFSPREAD').sum())
    hold['export_holdout_total_legs_settled'] = int(
        sett['market_or_ticker'].astype(str).str.startswith('KXNCAAFTOTAL').sum())
    # R3 frozen candidate rules: SS same-team same-side (ladder2, ladder3plus, both_no, etc.)
    rules = {
        'SS_st_ss_any': lambda a, b: (str(a['market_or_ticker']).startswith('KXNCAAFSPREAD')
                                      and str(b['market_or_ticker']).startswith('KXNCAAFSPREAD')
                                      and str(a['side']).lower() == str(b['side']).lower()
                                      and parse_suffix(str(a['market_or_ticker']))[0] is not None
                                      and parse_suffix(str(a['market_or_ticker']))[0] == parse_suffix(str(b['market_or_ticker']))[0]),
        'TT_same_side_any': lambda a, b: (str(a['market_or_ticker']).startswith('KXNCAAFTOTAL')
                                          and str(b['market_or_ticker']).startswith('KXNCAAFTOTAL')
                                          and str(a['side']).lower() == str(b['side']).lower()),
    }
    for rname, fn in rules.items():
        sc = []
        for (tk, gm), sub in sett.groupby(['ticket_id', 'game_or_event']):
            recs = sub.to_dict('records')
            for a, b in combinations(recs, 2):
                if fn(a, b):
                    ys = [float(a['leg_result'] == 'hit'), float(b['leg_result'] == 'hit')]
                    ps = [float(a['fill_price']), float(b['fill_price'])] if not (pd.isna(a['fill_price']) or pd.isna(b['fill_price'])) else [np.nan, np.nan]
                    sc.append((float(np.prod(ys)), float(np.prod(ps)) if not np.isnan(ps[0]) else np.nan))
        hold[f'export_holdout_{rname}_n'] = len(sc)
        if sc:
            hold[f'export_holdout_{rname}_joint'] = float(np.mean([s[0] for s in sc]))
            valid = [s[1] for s in sc if np.isfinite(s[1])]
            hold[f'export_holdout_{rname}_fillprod'] = float(np.mean(valid)) if valid else None
    hold['export_settled_legs_per_market_max'] = int(
        sett.groupby('market_or_ticker').size().max()) if len(sett) else 0
    hold['export_settled_n_unique_legs_vs_ticket_legs'] = (
        f"{sett['market_or_ticker'].nunique()} unique / {len(sett)} rows")
except Exception as e:
    hold['export_error'] = str(e)[:200]

# frozen top new rule (before touching holdout): highest delta_ask among discovery-supported
ev_new = res[res['evaluable']]
disc = ev_new[ev_new['discovery_pass_delta'] & ev_new['discovery_pass_ask']]
top_rule = None
if len(disc):
    top = disc.sort_values('delta_ask', ascending=False).iloc[0]
    top_rule = dict(variant=top['variant'], family=top['family'], rule=top['rule'],
                    n=int(top['n_pairs']), joint=float(top['joint']),
                    ask_prod=float(top['ask_prod']), delta_ask=float(top['delta_ask']),
                    holdout_status='not evaluable in export (no matching settled pair)')
hold['frozen_top_new_rule'] = top_rule

# --------------------------------------------------------------- outputs
res.to_csv(f'{OUT}/ledger_new_R3_NCAAF.csv', index=False)
legres.to_csv(f'{OUT}/leglevel_R3_NCAAF.csv', index=False)
redteam.to_csv(f'{OUT}/redteam_R3_NCAAF.csv', index=False)

holdout_rows = [
    dict(source='kalshi_legs_85_95 NCAAF', scope='rows date >= 2026-12-28',
         n=hold['kalshi_ncaaf_rows_ge_2026_12_28'], joint=None, price=None, gap_pp=None,
         note=f"max date {hold['kalshi_ncaaf_max_date']}"),
    dict(source='real_distinct_legs cfb', scope='is_holdout=1',
         n=hold.get('real_distinct_cfb_holdout_rows'), joint=None, price=None, gap_pp=None,
         note=f"max placed {hold.get('real_distinct_cfb_max_placed_date')}; cfb rows={hold.get('real_distinct_cfb_rows')}"),
    dict(source='real_ticket_legs_export NCAAF', scope='settled same-game 2-leg groups >=2026-12-28 ET',
         n=hold.get('export_holdout_prior_frozen_rule_n'),
         joint=hold.get('export_holdout_prior_frozen_rule_joint'),
         price=hold.get('export_holdout_prior_frozen_rule_fillprod'),
         gap_pp=hold.get('export_holdout_prior_frozen_rule_gap_pp'),
         note=f"ONE game ({hold.get('export_settled_games')} game), {hold.get('export_settled_tickets')} tickets, {hold.get('export_settled_unique_markets')} unique markets; pseudo-replicated"),
    dict(source='real_ticket_legs_export NCAAF', scope='R3 SS same-team same-side rule',
         n=hold.get('export_holdout_SS_st_ss_any_n'), joint=hold.get('export_holdout_SS_st_ss_any_joint'),
         price=hold.get('export_holdout_SS_st_ss_any_fillprod'), gap_pp=None,
         note='no settled SS pair in export holdout' if not hold.get('export_holdout_SS_st_ss_any_n') else 'scored'),
    dict(source='real_ticket_legs_export NCAAF', scope='R3 TT same-side rule',
         n=hold.get('export_holdout_TT_same_side_any_n'), joint=hold.get('export_holdout_TT_same_side_any_joint'),
         price=hold.get('export_holdout_TT_same_side_any_fillprod'), gap_pp=None,
         note='no settled TT pair in export holdout' if not hold.get('export_holdout_TT_same_side_any_n') else 'scored'),
]
pd.DataFrame(holdout_rows).to_csv(f'{OUT}/holdout_score_R3.csv', index=False)


def rc(x):
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else float(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    return x


top_preview = []
for _, r in ev_new.sort_values('delta_ask', ascending=False).head(25).iterrows():
    top_preview.append(dict(
        variant=r['variant'], family=r['family'], n=int(r['n_pairs']),
        joint=rc(r['joint']), indep=rc(r['indep']),
        delta_pp=rc(r['delta'] * 100), ask_prod=rc(r['ask_prod']),
        delta_ask_pp=rc(r['delta_ask'] * 100),
        fold_stability=str(r['fold_stability']),
        q_bh_delta=rc(r['q_bh_delta']), q_bh_ask=rc(r['q_bh_ask']),
        q_bh_delta_combined=rc(r['q_bh_delta_combined']),
        p_bonf_delta=rc(r['p_bonf_delta']),
        discovery_pass_delta=bool(r['discovery_pass_delta']),
        discovery_pass_ask=bool(r['discovery_pass_ask']),
        verdict=str(r['verdict']),
    ))
rt_preview = redteam.replace({np.nan: None}).to_dict('records')
leg_preview = legres.replace({np.nan: None}).to_dict('records')

summ = dict(
    universe=dict(raw_ncaaf_rows=n_raw, dual_side_tickers=n_dual,
                  primary_legs=n_legs, n_pairs=None,
                  n_triples=int(len(trips)), n_quads=int(len(quads)),
                  base_leg_hit=float(legs['y'].mean()),
                  base_mean_ask=float(legs['ask'].mean()),
                  base_mean_mid=float(legs['mid'].mean()),
                  date_min=str(legs['date_s'].min()), date_max=str(legs['date_s'].max()),
                  n_games=int(legs['game_id'].nunique()), n_dates=int(legs['date_s'].nunique())),
    player_audit=player_audit,
    variants=dict(new_primary_rows=int(len(res)),
                  new_evaluable=int(m_new),
                  m_bh_new=m_new,
                  prior_names_loaded=n_prior,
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
with open(f'{OUT}/summary_R3_NCAAF.json', 'w') as f:
    json.dump(summ, f, indent=1, default=str)

with open(f'{OUT}/multiple_testing_ledger_R3.jsonl', 'w') as f:
    f.write(json.dumps(dict(
        recorded_pt='2026-12-30', lane='GB200-036-R3_ncaaf_D_corr',
        theme='D_correlation', sport='NCAAF',
        new_variants=int(len(res)), new_evaluable=int(m_new),
        bh_pass_delta=int(res['bh_pass_delta'].sum()),
        discovery_pass_delta=int(res['discovery_pass_delta'].sum()),
        discovery_pass_ask=int(res['discovery_pass_ask'].sum()),
        confirmed=0, research_only=True)) + '\n')

cols = ['variant', 'family', 'n_pairs', 'n_games', 'joint', 'indep', 'delta',
        'ask_prod', 'delta_ask', 'fold_stability', 'q_bh_delta', 'q_bh_ask',
        'q_bh_delta_combined', 'p_bonf_delta', 'discovery_pass_delta',
        'discovery_pass_ask', 'verdict']
print(res[cols].to_string(index=False, max_colwidth=38))
print('\nLEG LEVEL')
print(legres[['variant', 'n', 'hit', 'ask', 'mid', 'edge_ask', 'edge_mid',
              'wilson_lo', 'p_cons_edge_ask']].to_string(index=False, max_colwidth=38))
print('\nREDTEAM')
print(redteam.to_string(index=False, max_colwidth=38))
print('\nHOLDOUT', json.dumps(hold, default=str))
import resource
print('peak_rss_mb', int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024))
