"""GB200-017-R2 NCAAB A_band_situations refill pass 2: loaders + NEW variant definitions.

Research only. Read-only derived extracts. No DB access, no bets, no DB writes.
Sport scope: NCAAB only. Universes are never pooled.

  U1 = kalshi_legs_85_95.csv.gz NCAAB real pregame asks 0.85-0.95
       (17,478 legs, 179 dates, 3,012 games; max date 2026-12-23; no own holdout rows)
       Holdout proxy for U1 market/side/price/line rules = U3 holdout (Dec 28-29).
  U2 = real_distinct_legs.parquet cbb, price 0.80-0.95
       discovery is_holdout==0 (507 legs) / holdout is_holdout==1 (214 legs, Dec 29)
  U3 = research/gb200_zero_miss/ncaab/oos_priced_legs.parquet (Dec 1-16 discovery, 5,532 band legs)
       + holdout_priced_legs.parquet (Dec 28-29 holdout, 885 band legs)
       Real Kalshi shadow quotes + NCAAB model p_raw/p_cal (derived from frozen fit).
       NEW universe in R2; not used by R1.
  FS = fs_parlay_legs.parquet NCAAB 80-95 ML YES (book_game_contract; supporting only,
       NOT real Kalshi asks; no ROI/EDGE claim). NEW feature variants in R2.

R1 tested 131 filters + 10 season red-team rows + 8 contrasts. This file defines ONLY
new dimensions / interactions and targeted red-team rows of R1 confirmed candidates.
"""
import json
import re
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path('/workspace/master-betting')
INP = ROOT / 'research/gb200_zero_miss/inputs'
NCAA = ROOT / 'research/gb200_zero_miss/ncaab'
WORK = ROOT / 'research/freebuff_runs/00_FBQ-GB200-017-R2_ncaab_A_band_work'

BAND_LO, BAND_HI = 0.80, 0.95


def parse_line(ticker):
    if pd.isna(ticker):
        return np.nan
    tail = str(ticker).rsplit('-', 1)[-1]
    m = re.search(r'(\d+(?:\.\d+)?)$', tail)
    return float(m.group(1)) if m else np.nan


# ---------------------------------------------------------------------------
# U1
# ---------------------------------------------------------------------------
def load_u1():
    k = pd.read_csv(INP / 'kalshi_legs_85_95.csv.gz')
    u = k[k['sport'] == 'NCAAB'].copy()
    u['dt'] = pd.to_datetime(u['date'])
    u['date'] = u['dt'].dt.date
    u['game_id'] = u['game']
    u['spread_cents'] = (u['ask'] - u['bid']).round(4)
    u['qmin'] = u['quote_minutes_before_start'].astype(float)
    u['line_num'] = [parse_line(t) for t in u['kalshi_ticker']]
    u['price'] = u['ask'].astype(float)
    u['bid'] = u['bid'].astype(float)
    u['hit'] = u['outcome_hit'].astype(int)
    u['side_l'] = u['side'].astype(str).str.lower()
    u['family'] = u['stat_family'].astype(str)
    u['qpg'] = u.groupby('game_id')['ask'].transform('size')
    u['fam_cnt'] = u.groupby(['game_id', 'family'])['ask'].transform('size')
    u['slate_games'] = u.groupby('date')['game_id'].transform('nunique')
    u['month'] = [pd.Timestamp(x).month for x in u['date']]
    u['dow'] = [pd.Timestamp(x).weekday() for x in u['date']]
    u['season_l'] = np.where(u['dt'] >= pd.Timestamp('2026-09-01'), '2026-27', '2025-26')
    # game-level market family mix
    g = u.groupby('game_id')['family']
    u['game_has_spread'] = u['game_id'].map(g.apply(lambda s: int(s.eq('Spread').any())))
    u['game_has_total'] = u['game_id'].map(g.apply(lambda s: int(s.eq('Total').any())))
    u['game_has_ml'] = u['game_id'].map(g.apply(lambda s: int(s.eq('ML').any())))
    u['game_nfam'] = u['game_id'].map(g.nunique())
    u['cluster_game'] = u['game_id']
    return u.reset_index(drop=True)


# ---------------------------------------------------------------------------
# U2
# ---------------------------------------------------------------------------
def load_u2(holdout):
    r = pd.read_parquet(INP / 'real_distinct_legs.parquet')
    r = r[r['sport'].astype(str).str.lower() == 'cbb'].copy()
    band = (r['price'] >= BAND_LO - 1e-9) & (r['price'] <= BAND_HI + 1e-9)
    r = r[band & (r['is_holdout'].astype(int) == (1 if holdout else 0))].copy()
    r['date'] = pd.to_datetime(r['placed_date']).dt.date
    r['line_num'] = [parse_line(t) for t in r['market_ticker']]
    r['price'] = r['price'].astype(float)
    r['hit'] = r['hit'].astype(int)
    r['side_l'] = r['side'].astype(str).str.lower()
    r['mtype_l'] = r['mtype'].astype(str).str.lower()
    r['mtype2_l'] = r['mtype2'].astype(str).str.lower()
    r['cluster_game'] = r['game_key']
    r['gap'] = r['model_p'].astype(float) - r['price']
    r['cgap'] = r['cal_p'].astype(float) - r['price']
    return r.reset_index(drop=True)


# ---------------------------------------------------------------------------
# U3
# ---------------------------------------------------------------------------
def _model_p(d, fit, cal):
    if cal:
        bm, km, bt, kt = (fit['bias_margin'], fit['sd_mult_margin'],
                          fit['bias_total'], fit['sd_mult_total'])
    else:
        bm, km, bt, kt = 0.0, 1.0, 0.0, 1.0
    team = d['team'].astype(str).values
    sgn = np.where(team == 'home', 1.0, -1.0)
    zm = (d['line'].values - sgn * (d['mm'].values + bm)) / (d['sm'].values * km)
    zt = (d['line'].values - (d['mt'].values + bt)) / (d['st'].values * kt)
    py = 1 - norm.cdf(np.where(d['kind'].values == 'TOTAL', zt, zm))
    return np.where(d['side'].values == 'YES', py, 1 - py)


def load_u3(holdout):
    fit = json.loads((NCAA / 'ncaab_calib_oos.json').read_text())['fit']
    fn = 'holdout_priced_legs.parquet' if holdout else 'oos_priced_legs.parquet'
    d = pd.read_parquet(NCAA / fn)
    if 'min_games' not in d.columns:
        fc = pd.read_parquet(NCAA / 'fc_finals.parquet')
        fc = fc.assign(gid=fc['gid'].astype(str))
        gmap = fc.drop_duplicates('gid').set_index('gid')['min_games']
        d['min_games'] = d['gid'].astype(str).map(gmap)
    band = (d['ask'] >= BAND_LO - 1e-9) & (d['ask'] <= BAND_HI + 1e-9)
    d = d[band].copy()
    d['date'] = pd.to_datetime(d['gd']).dt.date
    d['price'] = d['ask'].astype(float)
    d['hit'] = d['y'].astype(int)
    d['side_l'] = d['side'].astype(str).str.lower()
    d['kind_l'] = d['kind'].astype(str).str.upper()
    d['line_num'] = d['line'].astype(float)
    d['abs_line'] = d['line'].abs()
    d['abs_mm'] = d['mm'].abs()
    d['p_raw'] = _model_p(d, fit, False)
    d['p_cal'] = _model_p(d, fit, True)
    d['rgap'] = d['p_raw'] - d['price']
    d['cgap'] = d['p_cal'] - d['price']
    d['cluster_game'] = d['gid'].astype(str)
    d['team_l'] = d['team'].astype(str).str.lower()
    return d.reset_index(drop=True)


# ---------------------------------------------------------------------------
# FS
# ---------------------------------------------------------------------------
def load_fs():
    cols = ['sport', 'season', 'date', 'gid', 'market', 'side', 'ask', 'fair', 'hit',
            'price_source', 'f_early', 'f_min_games', 'f_tempo', 'f_pred_tempo',
            'f_neutral', 'f_is_conf', 'f_home_games', 'f_away_games',
            'f_home_cont', 'f_away_cont']
    f = pd.read_parquet(INP / 'fs_parlay_legs.parquet', columns=cols)
    c = f[f['sport'] == 'NCAAB'].copy()
    c['date'] = pd.to_datetime(c['date']).dt.date
    c['price'] = c['ask'].astype(float)
    c['fair_price'] = c['fair'].astype(float)
    c['hit'] = c['hit'].astype(int)
    c['band_yes'] = (c['side'] == 'YES') & (c['ask'] >= BAND_LO - 1e-9) & (c['ask'] <= BAND_HI + 1e-9)
    c['cluster_game'] = c['gid'].astype(str)
    return c[c['band_yes']].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Mask builders
# ---------------------------------------------------------------------------
def u1_masks(u):
    f = u['family']
    s = u['side_l']
    sp = f.eq('Spread')
    tot = f.eq('Total')
    ml = f.eq('ML')
    ask = u['ask'].astype(float)
    bid = u['bid'].astype(float)
    w = u['spread_cents']
    q = u['qmin']
    ln = u['line_num']
    B = (ask >= 0.85) & (ask < 0.90)
    C = (ask >= 0.90) & (ask <= 0.9501)
    yes = s.eq('yes')
    no = s.eq('no')
    old = u['season_l'].eq('2025-26')
    new = u['season_l'].eq('2026-27')

    def eq(v):
        return np.isclose(ask.values, v, atol=1e-6)

    m = {}
    for i, v in enumerate([0.86, 0.87, 0.88, 0.89, 0.90, 0.91, 0.92, 0.93, 0.94]):
        m['ask_eq_%d' % int(round(v * 100))] = eq(v)
    m.update({
        'ml_all': ml.values, 'ml_B': (ml & B).values, 'ml_C': (ml & C).values,
        'ml_yes': (ml & yes).values, 'ml_no': (ml & no).values,
        'ml_q_le60': (ml & (q <= 60)).values, 'ml_q_gt60': (ml & (q > 60)).values,
        'bid_le80': (bid <= 0.80 + 1e-9).values,
        'bid_80_84': ((bid > 0.80) & (bid <= 0.84 + 1e-9)).values,
        'bid_85_88': ((bid >= 0.85 - 1e-9) & (bid <= 0.88 + 1e-9)).values,
        'bid_ge89': (bid >= 0.89 - 1e-9).values,
        'width_3_5': ((w >= 0.03 - 1e-9) & (w <= 0.05 + 1e-9)).values,
        'q_le5': (q <= 5).values, 'q_5_15': ((q > 5) & (q <= 15)).values,
        'q_15_30': ((q > 15) & (q <= 30)).values, 'q_30_60': ((q > 30) & (q <= 60)).values,
        'q_120_240': ((q > 120) & (q <= 240)).values, 'q_gt240': (q > 240).values,
        'month_nov': (u['month'] == 11).values, 'month_dec': (u['month'] == 12).values,
        'month_jan_feb': u['month'].isin([1, 2]).values, 'month_mar': (u['month'] == 3).values,
        'weekday': (u['dow'] < 5).values, 'weekend': (u['dow'] >= 5).values,
        'both_spread_total': ((u['game_has_spread'] == 1) & (u['game_has_total'] == 1)).values,
        'all_three_families': (u['game_nfam'] >= 3).values,
        'only_one_family': (u['game_nfam'] == 1).values,
        'sp_ge15_C_no': (sp & (ln >= 15) & C & no).values,
        'sp_le7_C': (sp & (ln <= 7) & C).values,
        'sp_8_14_C': (sp & (ln >= 8) & (ln <= 14) & C).values,
        'tot_le135_C': (tot & (ln <= 135) & C).values,
        'tot_ge150_C': (tot & (ln >= 150) & C).values,
        'tot_le135_C_no': (tot & (ln <= 135) & C & no).values,
        'tot_ge150_C_no': (tot & (ln >= 150) & C & no).values,
        'sp_ge15_C_yes': (sp & (ln >= 15) & C & yes).values,
        'sp_ge22_C': (sp & (ln >= 22) & C).values,
        'wide6_ml': ((w >= 0.0599) & ml).values,
        'wide6_sp': ((w >= 0.0599) & sp).values,
        'tight2_total': ((w <= 0.0201) & tot).values,
        'tight2_C': ((w <= 0.0201) & C).values,
        'tot_le135_B': (tot & (ln <= 135) & B).values,
        'tot_ge150_B': (tot & (ln >= 150) & B).values,
        'sp_le7_B': (sp & (ln <= 7) & B).values,
        'q_le30_C': ((q <= 30) & C).values,
        'q_le30_B': ((q <= 30) & B).values,
        'q_le60_C': ((q <= 60) & C).values,
        'q_le60_B': ((q <= 60) & B).values,
        'q_gt60_B': ((q > 60) & B).values,
        'q_gt60_C': ((q > 60) & C).values,
        # red-team helper masks
        'rt_sp_ge22_no': (sp & (ln >= 22) & no).values,
        'rt_sp_ge15_C': (sp & (ln >= 15) & C).values,
        'rt_sp_no_C': (sp & no & C).values,
        'rt_sp_ge15_C_old': (sp & (ln >= 15) & C & old).values,
        'rt_sp_ge15_C_new': (sp & (ln >= 15) & C & new).values,
        'rt_sp_no_C_old': (sp & no & C & old).values,
        'rt_sp_no_C_new': (sp & no & C & new).values,
        'rt_sp_ge22_no_old': (sp & (ln >= 22) & no & old).values,
        'rt_sp_ge22_no_new': (sp & (ln >= 22) & no & new).values,
        'rt_sp_ge15_C_askle94': (sp & (ln >= 15) & (ask >= 0.90) & (ask <= 0.941)).values,
        'rt_sp_ge15_C_tight2': (sp & (ln >= 15) & C & (w <= 0.0201)).values,
        'rt_sp_ge15_C_wide6': (sp & (ln >= 15) & C & (w >= 0.0599)).values,
    })
    return m


def u2_masks(r):
    p = r['price']
    ml = r['mtype2_l'].eq('moneyline')
    alt = r['mtype2_l'].eq('alt_spread')
    tot = r['mtype2_l'].eq('total')
    sp = r['mtype2_l'].eq('spread')
    yes = r['side_l'].eq('yes')
    no = r['side_l'].eq('no')
    return {
        'period_full': r['period'].astype(str).str.lower().eq('full').values,
        'period_half': (~r['period'].astype(str).str.lower().eq('full')).values,
        'moneyline_all': ml.values,
        'moneyline_lt90': (ml & (p < 0.90)).values,
        'moneyline_ge90': (ml & (p >= 0.90)).values,
        'alt_spread_lt90_no': (alt & (p < 0.90) & no).values,
        'alt_spread_ge90': (alt & (p >= 0.90)).values,
        'n_tickets_eq1': (r['n_tickets'] == 1).values,
        'n_tickets_gt1': (r['n_tickets'] > 1).values,
        'ask_eq_90': np.isclose(p.values, 0.90, atol=1e-6),
        'ask_eq_95': np.isclose(p.values, 0.95, atol=1e-6),
        'model_p_present_lt90': (r['model_p'].notna() & (p < 0.90)).values,
        'model_p_present_ge90': (r['model_p'].notna() & (p >= 0.90)).values,
        'cal_p_present_lt90': (r['cal_p'].notna() & (p < 0.90)).values,
        'cal_p_present_ge90': (r['cal_p'].notna() & (p >= 0.90)).values,
        'lead_missing_no': (r['lead_h'].isna() & no).values,
        'lead_present_no': (r['lead_h'].notna() & no).values,
        'lead_present_total': (r['lead_h'].notna() & tot).values,
    }


def u3_masks(d):
    k = d['kind_l']
    tot = k.eq('TOTAL')
    sp = k.eq('SPREAD')
    gm = k.eq('GAME')
    yes = d['side_l'].eq('yes')
    no = d['side_l'].eq('no')
    ask = d['ask'].astype(float)
    ln = d['line_num']
    B = (ask >= 0.80) & (ask < 0.90)
    C = (ask >= 0.90) & (ask <= 0.9501)
    B85 = (ask >= 0.85) & (ask < 0.90)
    cg = d['cgap']
    rg = d['rgap']
    mg = d['min_games'] if 'min_games' in d.columns else pd.Series(np.nan, index=d.index)
    mm = d['abs_mm']
    mt = d['mt']
    tm = d['team_l']
    m = {}
    for i, v in enumerate([0.86, 0.87, 0.88, 0.89, 0.90, 0.91, 0.92, 0.93, 0.94]):
        m['ask_eq_%d' % int(round(v * 100))] = np.isclose(ask.values, v, atol=1e-6)
    m.update({
        'total_all': tot.values, 'spread_all': sp.values, 'game_all': gm.values,
        'total_yes': (tot & yes).values, 'total_no': (tot & no).values,
        'spread_yes': (sp & yes).values, 'spread_no': (sp & no).values,
        'game_yes': (gm & yes).values, 'game_no': (gm & no).values,
        'spread_yes_C': (sp & yes & C).values, 'spread_yes_B': (sp & yes & B).values,
        'total_yes_C': (tot & yes & C).values, 'total_yes_B': (tot & yes & B).values,
        'total_C': (tot & C).values, 'spread_C': (sp & C).values, 'game_C': (gm & C).values,
        'game_B': (gm & B85).values,
        'cgap_ge0': (cg >= 0).values, 'cgap_gt_p03': (cg > 0.03).values,
        'cgap_le_neg03': (cg <= -0.03).values, 'cgap_lt0': (cg < 0).values,
        'rgap_ge0': (rg >= 0).values, 'rgap_gt_p03': (rg > 0.03).values,
        'rgap_le_neg03': (rg <= -0.03).values,
        'cgap_ge0_C': ((cg >= 0) & C).values, 'cgap_ge0_B': ((cg >= 0) & B).values,
        'cgap_le_neg03_C': ((cg <= -0.03) & C).values,
        'min_games_le5': (mg <= 5).values, 'min_games_le7': (mg <= 7).values,
        'min_games_ge10': (mg >= 10).values,
        'tot_line_le140': (tot & (ln <= 140)).values,
        'tot_line_141_155': (tot & (ln >= 141) & (ln <= 155)).values,
        'tot_line_ge156': (tot & (ln >= 156)).values,
        'sp_abs_le7': (sp & (d['abs_line'] <= 7)).values,
        'sp_abs_8_14': (sp & (d['abs_line'] >= 8) & (d['abs_line'] <= 14)).values,
        'sp_abs_ge15': (sp & (d['abs_line'] >= 15)).values,
        'abs_mm_le5': (mm <= 5).values, 'abs_mm_5_15': ((mm > 5) & (mm <= 15)).values,
        'abs_mm_ge15': (mm > 15).values,
        'mt_le145': (mt <= 145).values, 'mt_145_155': ((mt > 145) & (mt <= 155)).values,
        'mt_gt155': (mt > 155).values,
        'team_home': (tm == 'home').values, 'team_away': (tm == 'away').values,
        'cgap_ge0_total': ((cg >= 0) & tot).values,
        'cgap_ge0_spread': ((cg >= 0) & sp).values,
        'cgap_le_neg03_total': ((cg <= -0.03) & tot).values,
        'cgap_le_neg03_spread': ((cg <= -0.03) & sp).values,
        'spread_yes_cgap_ge0': (sp & yes & (cg >= 0)).values,
        'spread_yes_rgap_ge0': (sp & yes & (rg >= 0)).values,
        'total_yes_cgap_le_neg03': (tot & yes & (cg <= -0.03)).values,
        'ask_ge_93': (ask >= 0.93).values,
        'ask_80_85': ((ask >= 0.80) & (ask < 0.85)).values,
        'ask_85_90': ((ask >= 0.85) & (ask < 0.90)).values,
        'ask_90_95': ((ask >= 0.90) & (ask <= 0.9501)).values,
        # holdout-proxy helper masks mapping U1 concepts (band 0.80-0.95 here)
        'sp_ge15_C_no': (sp & (ln >= 15) & C & no).values,
        'sp_le7_C': (sp & (ln <= 7) & C).values,
        'sp_8_14_C': (sp & (ln >= 8) & (ln <= 14) & C).values,
        'tot_le135_C': (tot & (ln <= 135) & C).values,
        'tot_ge150_C': (tot & (ln >= 150) & C).values,
        'tot_le135_C_no': (tot & (ln <= 135) & C & no).values,
        'tot_ge150_C_no': (tot & (ln >= 150) & C & no).values,
        'sp_ge15_C_yes': (sp & (ln >= 15) & C & yes).values,
        'sp_ge22_C': (sp & (ln >= 22) & C).values,
        'tot_le135_B': (tot & (ln <= 135) & B85).values,
        'tot_ge150_B': (tot & (ln >= 150) & B85).values,
        'sp_le7_B': (sp & (ln <= 7) & B85).values,
        # red-team proxy helpers (U1R-08/10/12 concepts)
        'sp_ge15_C': (sp & (ln >= 15) & C).values,
        'sp_ge22_no_h': (sp & (ln >= 22) & no).values,
        'sp_no_C': (sp & no & C).values,
    })
    return m


def fs_masks(f):
    t = f['f_tempo']
    pt = f['f_pred_tempo']
    hg = f['f_home_games']
    ag = f['f_away_games']
    hc = f['f_home_cont']
    ac = f['f_away_cont']
    mg = f['f_min_games']
    return {
        'fs_early': f['f_early'].fillna(0).eq(1).values,
        'fs_neutral': f['f_neutral'].fillna(0).eq(1).values,
        'fs_conf': f['f_is_conf'].fillna(0).eq(1).values,
        'fs_min_games_le5': (mg <= 5).values,
        'fs_min_games_ge15': (mg >= 15).values,
        'fs_tempo_hi': (t >= 70).values,
        'fs_tempo_lo': (t <= 66).values,
        'fs_pred_tempo_hi': (pt >= 70).values,
        'fs_pred_tempo_lo': (pt <= 66).values,
        'fs_pred_minus_tempo_pos': ((pt - t) > 0).values,
        'fs_home_games_gt_away': (hg > ag).values,
        'fs_away_games_gt_home': (ag > hg).values,
        'fs_home_cont_hi': (hc >= 0.5).values,
        'fs_home_cont_lo': (hc <= 0.2).values,
        'fs_away_cont_hi': (ac >= 0.5).values,
        'fs_away_cont_lo': (ac <= 0.2).values,
        'fs_conf_early': (f['f_is_conf'].fillna(0).eq(1) & f['f_early'].fillna(0).eq(1)).values,
    }


# ---------------------------------------------------------------------------
# Variant specs (NEW only; R1 ids NOT repeated)
# ---------------------------------------------------------------------------
def variant_specs():
    S = []

    def add(universe, group, key, rule):
        S.append(dict(id='%s-%02d' % (group, sum(1 for x in S if x['group'] == group) + 1),
                      row_type='filter', universe=universe, group=group, key=key,
                      rule=rule, direction='BOTH'))

    # ---- U1 new ----
    for v in ['0.86', '0.87', '0.88', '0.89', '0.90', '0.91', '0.92', '0.93', '0.94']:
        add('U1', 'U1R2', 'ask_eq_%d' % int(round(float(v) * 100)), 'Ask exactly %s' % v)
    add('U1', 'U1R2', 'ml_all', 'Moneyline (ML) family overall')
    add('U1', 'U1R2', 'ml_B', 'ML & ask 0.85-0.90')
    add('U1', 'U1R2', 'ml_C', 'ML & ask 0.90-0.95')
    add('U1', 'U1R2', 'ml_yes', 'ML & side YES')
    add('U1', 'U1R2', 'ml_no', 'ML & side NO')
    add('U1', 'U1R2', 'ml_q_le60', 'ML & quote <=60m')
    add('U1', 'U1R2', 'ml_q_gt60', 'ML & quote >60m')
    add('U1', 'U1R2', 'bid_le80', 'Bid <=0.80')
    add('U1', 'U1R2', 'bid_80_84', 'Bid 0.80-0.84')
    add('U1', 'U1R2', 'bid_85_88', 'Bid 0.85-0.88')
    add('U1', 'U1R2', 'bid_ge89', 'Bid >=0.89')
    add('U1', 'U1R2', 'width_3_5', 'Quote width 3-5c')
    add('U1', 'U1R2', 'q_le5', 'Quote <=5m before start')
    add('U1', 'U1R2', 'q_5_15', 'Quote 5-15m before start')
    add('U1', 'U1R2', 'q_15_30', 'Quote 15-30m before start')
    add('U1', 'U1R2', 'q_30_60', 'Quote 30-60m before start')
    add('U1', 'U1R2', 'q_120_240', 'Quote 120-240m before start')
    add('U1', 'U1R2', 'q_gt240', 'Quote >240m before start')
    add('U1', 'U1R2', 'month_nov', 'Calendar month November')
    add('U1', 'U1R2', 'month_dec', 'Calendar month December')
    add('U1', 'U1R2', 'month_jan_feb', 'Calendar month Jan-Feb')
    add('U1', 'U1R2', 'month_mar', 'Calendar month March')
    add('U1', 'U1R2', 'weekday', 'Weekday (Mon-Fri) game')
    add('U1', 'U1R2', 'weekend', 'Weekend (Sat-Sun) game')
    add('U1', 'U1R2', 'both_spread_total', 'Game quotes both Spread and Total')
    add('U1', 'U1R2', 'all_three_families', 'Game quotes all 3 families (ML+Spread+Total)')
    add('U1', 'U1R2', 'only_one_family', 'Game quotes only 1 family')
    add('U1', 'U1R2', 'sp_ge15_C_no', 'Spread line >=15 & C & side NO')
    add('U1', 'U1R2', 'sp_le7_C', 'Spread line <=7 & ask 0.90-0.95')
    add('U1', 'U1R2', 'sp_8_14_C', 'Spread line 8-14 & ask 0.90-0.95')
    add('U1', 'U1R2', 'tot_le135_C', 'Total line <=135 & ask 0.90-0.95')
    add('U1', 'U1R2', 'tot_ge150_C', 'Total line >=150 & ask 0.90-0.95')
    add('U1', 'U1R2', 'tot_le135_C_no', 'Total line <=135 & C & side NO')
    add('U1', 'U1R2', 'tot_ge150_C_no', 'Total line >=150 & C & side NO')
    add('U1', 'U1R2', 'sp_ge15_C_yes', 'Spread line >=15 & C & side YES')
    add('U1', 'U1R2', 'sp_ge22_C', 'Spread line >=22 & ask 0.90-0.95')
    add('U1', 'U1R2', 'wide6_ml', 'Wide quote >=6c & ML')
    add('U1', 'U1R2', 'wide6_sp', 'Wide quote >=6c & Spread')
    add('U1', 'U1R2', 'tight2_total', 'Tight quote <=2c & Total')
    add('U1', 'U1R2', 'tight2_C', 'Tight quote <=2c & ask 0.90-0.95')
    add('U1', 'U1R2', 'tot_le135_B', 'Total line <=135 & ask 0.85-0.90')
    add('U1', 'U1R2', 'tot_ge150_B', 'Total line >=150 & ask 0.85-0.90')
    add('U1', 'U1R2', 'sp_le7_B', 'Spread line <=7 & ask 0.85-0.90')
    add('U1', 'U1R2', 'q_le30_C', 'Quote <=30m & ask 0.90-0.95')
    add('U1', 'U1R2', 'q_le30_B', 'Quote <=30m & ask 0.85-0.90')
    add('U1', 'U1R2', 'q_le60_C', 'Quote <=60m & ask 0.90-0.95')
    add('U1', 'U1R2', 'q_le60_B', 'Quote <=60m & ask 0.85-0.90')
    add('U1', 'U1R2', 'q_gt60_B', 'Quote >60m & ask 0.85-0.90')
    add('U1', 'U1R2', 'q_gt60_C', 'Quote >60m & ask 0.90-0.95')

    # ---- U3 new ----
    U3 = [
        ('total_all', 'Total family overall'), ('spread_all', 'Spread family overall'),
        ('game_all', 'Game (moneyline) family overall'),
        ('total_yes', 'Total & side YES'), ('total_no', 'Total & side NO'),
        ('spread_yes', 'Spread & side YES'), ('spread_no', 'Spread & side NO'),
        ('game_yes', 'Game ML & side YES'), ('game_no', 'Game ML & side NO'),
        ('spread_yes_C', 'Spread side YES & ask 0.90-0.95'),
        ('spread_yes_B', 'Spread side YES & ask 0.80-0.90'),
        ('total_yes_C', 'Total side YES & ask 0.90-0.95'),
        ('total_yes_B', 'Total side YES & ask 0.80-0.90'),
        ('total_C', 'Total & ask 0.90-0.95'), ('spread_C', 'Spread & ask 0.90-0.95'),
        ('game_C', 'Game ML & ask 0.90-0.95'),
        ('cgap_ge0', 'Model cal_p >= ask (cal gap >= 0)'),
        ('cgap_gt_p03', 'Model cal_p - ask > +0.03'),
        ('cgap_le_neg03', 'Model cal_p - ask <= -0.03'),
        ('rgap_ge0', 'Model raw_p >= ask (raw gap >= 0)'),
        ('rgap_gt_p03', 'Model raw_p - ask > +0.03'),
        ('rgap_le_neg03', 'Model raw_p - ask <= -0.03'),
        ('cgap_ge0_C', 'Cal gap >= 0 & ask 0.90-0.95'),
        ('cgap_ge0_B', 'Cal gap >= 0 & ask 0.80-0.90'),
        ('cgap_le_neg03_C', 'Cal gap <= -0.03 & ask 0.90-0.95'),
        ('min_games_le5', 'Team min_games <=5 (early season)'),
        ('min_games_le7', 'Team min_games <=7'),
        ('min_games_ge10', 'Team min_games >=10'),
        ('tot_line_le140', 'Total line <=140'), ('tot_line_141_155', 'Total line 141-155'),
        ('tot_line_ge156', 'Total line >=156'),
        ('sp_abs_le7', 'Spread |line| <=7'), ('sp_abs_8_14', 'Spread |line| 8-14'),
        ('sp_abs_ge15', 'Spread |line| >=15'),
        ('abs_mm_le5', '|Model mean margin| <=5 (close game)'),
        ('abs_mm_5_15', '|Model mean margin| 5-15'),
        ('abs_mm_ge15', '|Model mean margin| >15 (blowout expected)'),
        ('mt_le145', 'Model mean total <=145'), ('mt_145_155', 'Model mean total 145-155'),
        ('mt_gt155', 'Model mean total >155'),
        ('team_home', 'Non-total leg on home team'), ('team_away', 'Non-total leg on away team'),
        ('cgap_ge0_total', 'Cal gap >= 0 & Total'),
        ('cgap_ge0_spread', 'Cal gap >= 0 & Spread'),
        ('cgap_le_neg03_total', 'Cal gap <= -0.03 & Total'),
        ('cgap_le_neg03_spread', 'Cal gap <= -0.03 & Spread'),
        ('spread_yes_cgap_ge0', 'Spread side YES & cal gap >= 0'),
        ('spread_yes_rgap_ge0', 'Spread side YES & raw gap >= 0'),
        ('total_yes_cgap_le_neg03', 'Total side YES & cal gap <= -0.03'),
        ('ask_ge_93', 'Ask >=0.93'),
        ('ask_80_85', 'Ask 0.80-0.85'), ('ask_85_90', 'Ask 0.85-0.90'),
        ('ask_90_95', 'Ask 0.90-0.95'),
    ]
    for key, rule in U3:
        add('U3', 'U3R2', key, rule)

    # ---- U2 new ----
    U2 = [
        ('period_full', 'Full-game period only'), ('period_half', 'Half/period market (not full)'),
        ('moneyline_all', 'Moneyline mtype2 overall'),
        ('moneyline_lt90', 'Moneyline & price <0.90'),
        ('moneyline_ge90', 'Moneyline & price >=0.90'),
        ('alt_spread_lt90_no', 'Alt spread & price <0.90 & side NO'),
        ('alt_spread_ge90', 'Alt spread & price >=0.90'),
        ('n_tickets_eq1', 'Leg appears on 1 ticket only'),
        ('n_tickets_gt1', 'Leg shared on >1 ticket'),
        ('ask_eq_90', 'Price exactly 0.90'), ('ask_eq_95', 'Price exactly 0.95'),
        ('model_p_present_lt90', 'Has model_p & price <0.90'),
        ('model_p_present_ge90', 'Has model_p & price >=0.90'),
        ('cal_p_present_lt90', 'Has cal_p & price <0.90'),
        ('cal_p_present_ge90', 'Has cal_p & price >=0.90'),
        ('lead_missing_no', 'Lead missing & side NO'),
        ('lead_present_no', 'Lead present & side NO'),
        ('lead_present_total', 'Lead present & Total'),
    ]
    for key, rule in U2:
        add('U2', 'U2R2', key, rule)

    # ---- FS new ----
    FS = [
        ('fs_early', 'FS early-season flag'), ('fs_neutral', 'FS neutral-site game'),
        ('fs_conf', 'FS conference game'), ('fs_min_games_le5', 'FS team min_games <=5'),
        ('fs_min_games_ge15', 'FS team min_games >=15'),
        ('fs_tempo_hi', 'FS tempo >=70'), ('fs_tempo_lo', 'FS tempo <=66'),
        ('fs_pred_tempo_hi', 'FS predicted tempo >=70'),
        ('fs_pred_tempo_lo', 'FS predicted tempo <=66'),
        ('fs_pred_minus_tempo_pos', 'FS predicted tempo > tempo'),
        ('fs_home_games_gt_away', 'FS home games > away games'),
        ('fs_away_games_gt_home', 'FS away games > home games'),
        ('fs_home_cont_hi', 'FS home continuity >=0.5'),
        ('fs_home_cont_lo', 'FS home continuity <=0.2'),
        ('fs_away_cont_hi', 'FS away continuity >=0.5'),
        ('fs_away_cont_lo', 'FS away continuity <=0.2'),
        ('fs_conf_early', 'FS conference & early season'),
    ]
    for key, rule in FS:
        add('FS', 'FSR2', key, rule)

    # ---- Red-team rows (diagnostics; counted as redteam, not filters) ----
    RT = [
        ('rt_sp_ge22_no', 'RT R1 U1R-08: Spread >=22 & side NO (overall)'),
        ('rt_sp_ge15_C', 'RT R1 U1R-10: Spread >=15 & ask 0.90-0.95'),
        ('rt_sp_no_C', 'RT R1 U1R-12: Spread side NO & ask 0.90-0.95'),
        ('rt_sp_ge15_C_old', 'RT U1R-10 season 2025-26'),
        ('rt_sp_ge15_C_new', 'RT U1R-10 season 2026-27'),
        ('rt_sp_no_C_old', 'RT U1R-12 season 2025-26'),
        ('rt_sp_no_C_new', 'RT U1R-12 season 2026-27'),
        ('rt_sp_ge22_no_old', 'RT U1R-08 season 2025-26'),
        ('rt_sp_ge22_no_new', 'RT U1R-08 season 2026-27'),
        ('rt_sp_ge15_C_askle94', 'RT U1R-10 excluding ask 0.95 (ask 0.90-0.94)'),
        ('rt_sp_ge15_C_tight2', 'RT U1R-10 narrow quotes <=2c only'),
        ('rt_sp_ge15_C_wide6', 'RT U1R-10 wide quotes >=6c only'),
    ]
    for key, rule in RT:
        S.append(dict(id='RT-' + key, row_type='redteam', universe='U1',
                      group='R2-RT', key=key, rule=rule, direction='AVOID?'))
    return S


CONTRASTS = [
    ('C-R2-01', 'U3', 'Spread YES minus Spread NO', 'spread_yes', 'spread_no'),
    ('C-R2-02', 'U3', 'Spread overall minus Total overall', 'spread_all', 'total_all'),
    ('C-R2-03', 'U3', 'Cal gap >=0 minus Cal gap <0', 'cgap_ge0', 'cgap_lt0'),
]


def masks_for(universe, df):
    if universe == 'U1':
        return u1_masks(df)
    if universe == 'U2':
        return u2_masks(df)
    if universe == 'U3':
        return u3_masks(df)
    if universe == 'FS':
        return fs_masks(df)
    raise ValueError(universe)


# U1 rule key -> U3 holdout proxy key (None if field absent in U3 holdout)
U1_TO_U3H = {
    'ask_eq_86': 'ask_eq_86', 'ask_eq_87': 'ask_eq_87', 'ask_eq_88': 'ask_eq_88',
    'ask_eq_89': 'ask_eq_89', 'ask_eq_90': 'ask_eq_90', 'ask_eq_91': 'ask_eq_91',
    'ask_eq_92': 'ask_eq_92', 'ask_eq_93': 'ask_eq_93', 'ask_eq_94': 'ask_eq_94',
    'ml_all': 'game_all', 'ml_B': 'game_B', 'ml_C': 'game_C',
    'ml_yes': 'game_yes', 'ml_no': 'game_no',
    'sp_ge15_C_no': 'sp_ge15_C_no', 'sp_le7_C': 'sp_le7_C',
    'sp_8_14_C': 'sp_8_14_C', 'tot_le135_C': 'tot_le135_C',
    'tot_ge150_C': 'tot_ge150_C', 'tot_le135_C_no': 'tot_le135_C_no',
    'tot_ge150_C_no': 'tot_ge150_C_no', 'sp_ge15_C_yes': 'sp_ge15_C_yes',
    'sp_ge22_C': 'sp_ge22_C', 'tot_le135_B': 'tot_le135_B',
    'tot_ge150_B': 'tot_ge150_B', 'sp_le7_B': 'sp_le7_B',
}
