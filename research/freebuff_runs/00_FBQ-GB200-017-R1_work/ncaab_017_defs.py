"""GB200-017-R1 NCAAB A_band_situations refill pass 1: loaders + frozen variant definitions.

Research only. Read-only derived extracts. No DB access, no bets.
Universes (NCAAB only; never pooled):
  U1 = kalshi_legs_85_95.csv.gz NCAAB real pregame asks 0.85-0.95 (179 dates, 17,478 legs, no holdout rows)
  U2 = real_distinct_legs.parquet cbb, price 0.80-0.95, is_holdout==0 discovery / ==1 holdout (2026-12-29)
  FS = fs_parlay_legs.parquet NCAAB 80-95 ML YES, book_game_contract real-vig fair (supporting only)
"""
import re
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
INP = ROOT / 'research/gb200_zero_miss/inputs'
WORK = ROOT / 'research/freebuff_runs/00_FBQ-GB200-017-R1_work'

BAND_LO, BAND_HI = 0.80, 0.95


def parse_line(ticker):
    if pd.isna(ticker):
        return np.nan
    tail = str(ticker).rsplit('-', 1)[-1]
    m = re.search(r'(\d+(?:\.\d+)?)$', tail)
    return float(m.group(1)) if m else np.nan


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
    u['hit'] = u['outcome_hit'].astype(int)
    u['side_l'] = u['side'].astype(str).str.lower()
    u['family'] = u['stat_family'].astype(str)
    u['leg_type_l'] = u['leg_type'].astype(str)
    # game-level quote depth (liquidity / alt-line breadth proxies), computed across all NCAAB quotes
    u['qpg'] = u.groupby('game_id')['ask'].transform('size')
    u['fam_cnt'] = u.groupby(['game_id', 'family'])['ask'].transform('size')
    u['slate_games'] = u.groupby('date')['game_id'].transform('nunique')
    u['game_both_sides'] = u.groupby('game_id')['side_l'].transform(lambda s: int(s.nunique() > 1))
    u['season_l'] = np.where(u['dt'] >= pd.Timestamp('2026-09-01'), '2026-27', '2025-26')
    u['is_spread'] = u['family'].eq('Spread')
    u['is_side_no'] = u['side_l'].eq('no')
    u['is_sp_ge15'] = u['is_spread'] & (u['line_num'] >= 15)
    u['is_ask94'] = (u['ask'] >= 0.94) & (u['ask'] <= 0.9501)
    u['is_wide6'] = u['spread_cents'] >= 0.0599
    u['cluster_game'] = u['game_id']
    return u.reset_index(drop=True)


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
    r['is_live'] = r['live'].eq(True)
    r['live_na'] = r['live'].isna()
    r['gap'] = r['model_p'].astype(float) - r['price']
    r['cgap'] = r['cal_p'].astype(float) - r['price']
    # slate size within the band file (number of distinct games / legs on the placed date)
    r['slate_games'] = r.groupby('date')['game_key'].transform('nunique')
    r['slate_legs'] = r.groupby('date')['market_ticker'].transform('size')
    return r.reset_index(drop=True)


def load_fs():
    cols = ['sport', 'season', 'date', 'gid', 'market', 'side', 'line', 'alt_dist',
            'ask', 'fair', 'hit', 'price_source', 'f_is_conf', 'f_neutral', 'f_early', 'f_alt_line']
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
# U1 masks: only NEW dimensions vs GB200-022 U1-01..47 and T5 sweep cells
# ---------------------------------------------------------------------------
def u1_masks(u):
    f = u['family']
    s = u['side_l']
    sc = u['spread_cents']
    q = u['qmin']
    ln = u['line_num']
    sp = f.eq('Spread')
    tot = f.eq('Total')
    ml = f.eq('ML')
    ask = u['ask']
    qpg = u['qpg']
    fcnt = u['fam_cnt']
    sg = u['slate_games']
    B = (ask >= 0.85) & (ask < 0.90)
    C = (ask >= 0.90) & (ask <= 0.9501)
    old = u['season_l'].eq('2025-26')
    new = u['season_l'].eq('2026-27')
    return {
        # spread line x side (022 only had spread line>=15 x side; new short/mid/very-wide buckets)
        'sp_le7_yes': sp & (ln <= 7) & s.eq('yes'),
        'sp_le7_no': sp & (ln <= 7) & s.eq('no'),
        'sp_8_14_yes': sp & (ln >= 8) & (ln <= 14) & s.eq('yes'),
        'sp_8_14_no': sp & (ln >= 8) & (ln <= 14) & s.eq('no'),
        'sp_15_21_yes': sp & (ln >= 15) & (ln <= 21) & s.eq('yes'),
        'sp_15_21_no': sp & (ln >= 15) & (ln <= 21) & s.eq('no'),
        'sp_ge22_yes': sp & (ln >= 22) & s.eq('yes'),
        'sp_ge22_no': sp & (ln >= 22) & s.eq('no'),
        # spread line x price band
        'sp_ge15_B': sp & (ln >= 15) & B,
        'sp_ge15_C': sp & (ln >= 15) & C,
        # spread side x price band
        'sp_no_B': sp & s.eq('no') & B,
        'sp_no_C': sp & s.eq('no') & C,
        'sp_yes_B': sp & s.eq('yes') & B,
        'sp_yes_C': sp & s.eq('yes') & C,
        # total line buckets x side (new buckets 120/140/160)
        'tot_le120': tot & (ln <= 120),
        'tot_le120_yes': tot & (ln <= 120) & s.eq('yes'),
        'tot_le120_no': tot & (ln <= 120) & s.eq('no'),
        'tot_121_140_yes': tot & (ln >= 121) & (ln <= 140) & s.eq('yes'),
        'tot_121_140_no': tot & (ln >= 121) & (ln <= 140) & s.eq('no'),
        'tot_141_160_yes': tot & (ln >= 141) & (ln <= 160) & s.eq('yes'),
        'tot_141_160_no': tot & (ln >= 141) & (ln <= 160) & s.eq('no'),
        'tot_ge161': tot & (ln >= 161),
        'tot_ge161_yes': tot & (ln >= 161) & s.eq('yes'),
        'tot_ge161_no': tot & (ln >= 161) & s.eq('no'),
        # total side x price band
        'tot_yes_B': tot & s.eq('yes') & B,
        'tot_no_B': tot & s.eq('no') & B,
        'tot_yes_C': tot & s.eq('yes') & C,
        'tot_no_C': tot & s.eq('no') & C,
        # timing fine / gap band (022 missed 60-120m; new q<=10, 60-120, <=60)
        'q_le10': q <= 10,
        'q_mid_60_120': (q > 60) & (q <= 120),
        'q_gt60': q > 60,
        'tot_mid_60_120': tot & (q > 60) & (q <= 120),
        'sp_mid_60_120': sp & (q > 60) & (q <= 120),
        'tot_gt60': tot & (q > 60),
        'sp_gt60': sp & (q > 60),
        'ml_gt60': ml & (q > 60),
        # line x timing
        'sp_ge15_late30': sp & (ln >= 15) & (q <= 30),
        'sp_le7_late30': sp & (ln <= 7) & (q <= 30),
        'tot_low135_late30': tot & (ln <= 135) & (q <= 30),
        'sp_ge15_qgt60': sp & (ln >= 15) & (q > 60),
        # width x market / band
        'wide6_tot_yes': (sc >= 0.0599) & tot & s.eq('yes'),
        'wide6_tot_no': (sc >= 0.0599) & tot & s.eq('no'),
        'wide6_B': (sc >= 0.0599) & B,
        'wide6_C': (sc >= 0.0599) & C,
        'vwide10_sp': (sc >= 0.0999) & sp,
        'tight2_sp': (sc <= 0.0201) & sp,
        'tight2_no': (sc <= 0.0201) & s.eq('no'),
        'wide6_qle60': (sc >= 0.0599) & (q <= 60),
        # liquidity / slate (new)
        'qpg_le2': qpg <= 2,
        'qpg_3_5': (qpg >= 3) & (qpg <= 5),
        'qpg_6_9': (qpg >= 6) & (qpg <= 9),
        'qpg_ge10': qpg >= 10,
        'fam_cnt_ge5': fcnt >= 5,
        'slate_games_le5': sg <= 5,
        'slate_games_6_15': (sg >= 6) & (sg <= 15),
        'slate_games_ge16': sg >= 16,
        'game_both_sides': u['game_both_sides'].eq(1),
        # price exact points
        'ask_eq_85': (ask >= 0.8499) & (ask <= 0.8501),
        'ask_eq_95': (ask >= 0.9499) & (ask <= 0.9501),
        # spread/total/side x 0.90-0.95 helper
        'sp_90_95': sp & C,
        'tot_90_95': tot & C,
        # season subsets (red-team rows)
        'season_old': old,
        'season_new': new,
        'spread_old': sp & old,
        'spread_new': sp & new,
        'side_no_old': sp & s.eq('no') & old,
        'side_no_new': sp & s.eq('no') & new,
        'sp_ge15_old': sp & (ln >= 15) & old,
        'sp_ge15_new': sp & (ln >= 15) & new,
        'ask94_old': (ask >= 0.94) & (ask <= 0.9501) & old,
        'ask94_new': (ask >= 0.94) & (ask <= 0.9501) & new,
        'wide6_old': (sc >= 0.0599) & old,
        'wide6_new': (sc >= 0.0599) & new,
    }


def u1_hold_masks(h):
    """Map U1 rule concepts onto the U2 holdout (2026-12-29). None if field absent."""
    f = h['mtype_l']
    s = h['side_l']
    ln = h['line_num']
    lh = h['lead_h']
    tot, sp, ml = f.eq('total'), f.eq('spread'), f.eq('moneyline')
    B = (h['price'] >= 0.85) & (h['price'] < 0.90)
    C = (h['price'] >= 0.90) & (h['price'] <= 0.9501)
    return {
        'sp_le7_yes': sp & (ln <= 7) & s.eq('yes'),
        'sp_le7_no': sp & (ln <= 7) & s.eq('no'),
        'sp_8_14_yes': sp & (ln >= 8) & (ln <= 14) & s.eq('yes'),
        'sp_8_14_no': sp & (ln >= 8) & (ln <= 14) & s.eq('no'),
        'sp_15_21_yes': sp & (ln >= 15) & (ln <= 21) & s.eq('yes'),
        'sp_15_21_no': sp & (ln >= 15) & (ln <= 21) & s.eq('no'),
        'sp_ge22_yes': sp & (ln >= 22) & s.eq('yes'),
        'sp_ge22_no': sp & (ln >= 22) & s.eq('no'),
        'sp_ge15_B': sp & (ln >= 15) & B,
        'sp_ge15_C': sp & (ln >= 15) & C,
        'sp_no_B': sp & s.eq('no') & B,
        'sp_no_C': sp & s.eq('no') & C,
        'sp_yes_B': sp & s.eq('yes') & B,
        'sp_yes_C': sp & s.eq('yes') & C,
        'tot_le120': tot & (ln <= 120),
        'tot_le120_yes': tot & (ln <= 120) & s.eq('yes'),
        'tot_le120_no': tot & (ln <= 120) & s.eq('no'),
        'tot_121_140_yes': tot & (ln >= 121) & (ln <= 140) & s.eq('yes'),
        'tot_121_140_no': tot & (ln >= 121) & (ln <= 140) & s.eq('no'),
        'tot_141_160_yes': tot & (ln >= 141) & (ln <= 160) & s.eq('yes'),
        'tot_141_160_no': tot & (ln >= 141) & (ln <= 160) & s.eq('no'),
        'tot_ge161': tot & (ln >= 161),
        'tot_ge161_yes': tot & (ln >= 161) & s.eq('yes'),
        'tot_ge161_no': tot & (ln >= 161) & s.eq('no'),
        'tot_yes_B': tot & s.eq('yes') & B,
        'tot_no_B': tot & s.eq('no') & B,
        'tot_yes_C': tot & s.eq('yes') & C,
        'tot_no_C': tot & s.eq('no') & C,
        'q_le10': lh <= (10 / 60.0),
        'q_mid_60_120': (lh > 1.0) & (lh <= 2.0),
        'q_gt60': lh > 1.0,
        'tot_mid_60_120': tot & (lh > 1.0) & (lh <= 2.0),
        'sp_mid_60_120': sp & (lh > 1.0) & (lh <= 2.0),
        'tot_gt60': tot & (lh > 1.0),
        'sp_gt60': sp & (lh > 1.0),
        'ml_gt60': ml & (lh > 1.0),
        'sp_ge15_late30': sp & (ln >= 15) & (lh <= 0.5),
        'sp_le7_late30': sp & (ln <= 7) & (lh <= 0.5),
        'tot_low135_late30': tot & (ln <= 135) & (lh <= 0.5),
        'sp_ge15_qgt60': sp & (ln >= 15) & (lh > 1.0),
        'wide6_tot_yes': None, 'wide6_tot_no': None, 'wide6_B': None, 'wide6_C': None,
        'vwide10_sp': None, 'tight2_sp': None, 'tight2_no': None, 'wide6_qle60': None,
        'qpg_le2': None, 'qpg_3_5': None, 'qpg_6_9': None, 'qpg_ge10': None,
        'fam_cnt_ge5': None, 'slate_games_le5': None, 'slate_games_6_15': None,
        'slate_games_ge16': None, 'game_both_sides': None,
        'ask_eq_85': (h['price'] >= 0.8499) & (h['price'] <= 0.8501),
        'ask_eq_95': (h['price'] >= 0.9499) & (h['price'] <= 0.9501),
        'sp_90_95': sp & C,
        'tot_90_95': tot & C,
        'season_old': None, 'season_new': None,
        'spread_old': None, 'spread_new': None,
        'side_no_old': None, 'side_no_new': None,
        'sp_ge15_old': None, 'sp_ge15_new': None,
        'ask94_old': None, 'ask94_new': None,
        'wide6_old': None, 'wide6_new': None,
    }


def u2_masks(u, holdout=False):
    f = u['mtype_l']
    mt2 = u['mtype2_l']
    s = u['side_l']
    ln = u['line_num']
    lh = u['lead_h']
    p = u['price']
    g = u['gap']
    cg = u['cgap']
    tot, sp, ml = f.eq('total'), f.eq('spread'), f.eq('moneyline')
    alt = mt2.eq('alt_spread')
    lh_na = lh.isna()
    return {
        # finer price sub-bands (022 used 0.80-0.85/0.85-0.90/0.90-0.95)
        'p_80_83': (p >= 0.80) & (p < 0.83),
        'p_83_86': (p >= 0.83) & (p < 0.86),
        'p_86_89': (p >= 0.86) & (p < 0.89),
        'p_89_92': (p >= 0.89) & (p < 0.92),
        'p_92_95': (p >= 0.92) & (p <= 0.9501),
        'p_lt88': p < 0.88,
        'p_lt90': p < 0.90,
        'p_ge92': p >= 0.92,
        # market x finer price band (022 only had price>=0.90 x market)
        'tot_lt90': tot & (p < 0.90),
        'sp_lt90': sp & (p < 0.90),
        'tot_85_90': tot & (p >= 0.85) & (p < 0.90),
        'sp_85_90': sp & (p >= 0.85) & (p < 0.90),
        'tot_92_95': tot & (p >= 0.92) & (p <= 0.9501),
        'sp_92_95': sp & (p >= 0.92) & (p <= 0.9501),
        'sp_90_95': sp & (p >= 0.90) & (p <= 0.9501),
        'tot_90_95': tot & (p >= 0.90) & (p <= 0.9501),
        # side x lower price band (022 only had side x price>=0.90)
        'yes_lt90': s.eq('yes') & (p < 0.90),
        'no_lt90': s.eq('no') & (p < 0.90),
        'yes_85_90': s.eq('yes') & (p >= 0.85) & (p < 0.90),
        'no_85_90': s.eq('no') & (p >= 0.85) & (p < 0.90),
        # mtype2 new combos
        'alt_lt90': alt & (p < 0.90),
        'alt_yes': alt & s.eq('yes'),
        'alt_no': alt & s.eq('no'),
        'alt_90_95': alt & (p >= 0.90),
        # model minus price gap (original GB200-017 F1 claims + full buckets)
        'no_model': g.isna(),
        'has_model': g.notna(),
        'mgap_le_m05': g <= -0.05,
        'mgap_m05_m02': (g > -0.05) & (g <= -0.02),
        'mgap_m02_0': (g > -0.02) & (g <= 0.0),
        'mgap_0_p02': (g > 0.0) & (g <= 0.02),
        'mgap_p02_p05': (g > 0.02) & (g <= 0.05),
        'mgap_ge_p05': g > 0.05,
        'gap_le0': g <= 0.0,
        'gap_ge_p05': g >= 0.05,
        'keep_8087_gap_ge03': (p >= 0.80) & (p < 0.87) & (g >= 0.03),
        'keep_8087_gap_ge05': (p >= 0.80) & (p < 0.87) & (g >= 0.05),
        'keep_8087_gap_ge07': (p >= 0.80) & (p < 0.87) & (g >= 0.07),
        'avoid_9095_gap_le0': (p >= 0.90) & (p <= 0.9501) & (g <= 0.0),
        'avoid_9095_gap_le_m02': (p >= 0.90) & (p <= 0.9501) & (g <= -0.02),
        'keep_8087_gap_le0': (p >= 0.80) & (p < 0.87) & (g <= 0.0),
        'model_ge_price': g >= 0.0,
        'model_ge_price_p03': g >= 0.03,
        'model_p_ge95': u['model_p'] >= 0.95,
        # cal_p gap (new)
        'no_cal': cg.isna(),
        'has_cal': cg.notna(),
        'cal_gap_gt_p02': cg > 0.02,
        'cal_gap_le_m02': cg <= -0.02,
        'cal_gap_le0': cg <= 0.0,
        'cal_eq_price': cg.eq(0.0),
        # live / lead_h fine (022 had live/NotLive and lead >=8h,1-8h,<=1h,missing)
        'live_true': u['is_live'].eq(True),
        'live_false': u['live'].eq(False),
        'live_unknown': u['live_na'].eq(True),
        'lh_le025': lh <= 0.25,
        'lh_025_05': (lh > 0.25) & (lh <= 0.5),
        'lh_05_1': (lh > 0.5) & (lh <= 1.0),
        'lh_1_2': (lh > 1.0) & (lh <= 2.0),
        'lh_2_4': (lh > 2.0) & (lh <= 4.0),
        'lh_4_8': (lh > 4.0) & (lh <= 8.0),
        'lh_gt8': lh > 8.0,
        'lh_missing': lh_na,
        'lh_le1_yes': (lh <= 1.0) & s.eq('yes'),
        'lh_le1_no': (lh <= 1.0) & s.eq('no'),
        'lh_le1_tot': (lh <= 1.0) & tot,
        'lh_le1_sp': (lh <= 1.0) & sp,
        'lh_gt2_tot': (lh > 2.0) & tot,
        'lh_gt2_sp': (lh > 2.0) & sp,
        # n_tickets new (022 had 1, <=2, >=3)
        'nt_ge4': u['n_tickets'] >= 4,
        'nt_ge5': u['n_tickets'] >= 5,
        'nt_2_4': (u['n_tickets'] >= 2) & (u['n_tickets'] <= 4),
        'nt_ge3_p90': (u['n_tickets'] >= 3) & (p >= 0.90),
        # slate size (new)
        'slate_games_le5': u['slate_games'] <= 5,
        'slate_games_gt5': u['slate_games'] > 5,
        'slate_legs_le20': u['slate_legs'] <= 20,
        'slate_legs_gt20': u['slate_legs'] > 20,
    }


def fs_masks(c):
    al = c['f_alt_line'].fillna(0)
    return {
        'AltLine': al.ne(0),
        'MainLine': al.eq(0),
    }


def variant_specs():
    """Frozen variant definitions (masks attached later by discovery/holdout)."""
    V = []
    u1defs = [
        ('U1R-01', 'Spread line <=7 & side YES', 'sp_le7_yes', 'KEEP'),
        ('U1R-02', 'Spread line <=7 & side NO', 'sp_le7_no', 'AVOID'),
        ('U1R-03', 'Spread line 8-14 & side YES', 'sp_8_14_yes', 'KEEP'),
        ('U1R-04', 'Spread line 8-14 & side NO', 'sp_8_14_no', 'AVOID'),
        ('U1R-05', 'Spread line 15-21 & side YES', 'sp_15_21_yes', 'KEEP'),
        ('U1R-06', 'Spread line 15-21 & side NO', 'sp_15_21_no', 'AVOID'),
        ('U1R-07', 'Spread line >=22 & side YES', 'sp_ge22_yes', 'KEEP'),
        ('U1R-08', 'Spread line >=22 & side NO', 'sp_ge22_no', 'AVOID'),
        ('U1R-09', 'Spread line >=15 & ask 0.85-0.90', 'sp_ge15_B', 'AVOID'),
        ('U1R-10', 'Spread line >=15 & ask 0.90-0.95', 'sp_ge15_C', 'AVOID'),
        ('U1R-11', 'Spread side NO & ask 0.85-0.90', 'sp_no_B', 'AVOID'),
        ('U1R-12', 'Spread side NO & ask 0.90-0.95', 'sp_no_C', 'AVOID'),
        ('U1R-13', 'Spread side YES & ask 0.85-0.90', 'sp_yes_B', 'KEEP'),
        ('U1R-14', 'Spread side YES & ask 0.90-0.95', 'sp_yes_C', 'KEEP'),
        ('U1R-15', 'Total line <=120', 'tot_le120', 'KEEP'),
        ('U1R-16', 'Total line <=120 & side YES', 'tot_le120_yes', 'KEEP'),
        ('U1R-17', 'Total line <=120 & side NO', 'tot_le120_no', 'AVOID'),
        ('U1R-18', 'Total line 121-140 & side YES', 'tot_121_140_yes', 'KEEP'),
        ('U1R-19', 'Total line 121-140 & side NO', 'tot_121_140_no', 'AVOID'),
        ('U1R-20', 'Total line 141-160 & side YES', 'tot_141_160_yes', 'KEEP'),
        ('U1R-21', 'Total line 141-160 & side NO', 'tot_141_160_no', 'AVOID'),
        ('U1R-22', 'Total line >=161', 'tot_ge161', 'KEEP'),
        ('U1R-23', 'Total line >=161 & side YES', 'tot_ge161_yes', 'KEEP'),
        ('U1R-24', 'Total line >=161 & side NO', 'tot_ge161_no', 'AVOID'),
        ('U1R-25', 'Total side YES & ask 0.85-0.90', 'tot_yes_B', 'KEEP'),
        ('U1R-26', 'Total side NO & ask 0.85-0.90', 'tot_no_B', 'AVOID'),
        ('U1R-27', 'Total side YES & ask 0.90-0.95', 'tot_yes_C', 'KEEP'),
        ('U1R-28', 'Total side NO & ask 0.90-0.95', 'tot_no_C', 'AVOID'),
        ('U1R-29', 'Quote <=10m before start', 'q_le10', 'AVOID'),
        ('U1R-30', 'Quote 60-120m before start', 'q_mid_60_120', 'KEEP'),
        ('U1R-31', 'Quote >60m before start', 'q_gt60', 'KEEP'),
        ('U1R-32', 'Total quote 60-120m', 'tot_mid_60_120', 'KEEP'),
        ('U1R-33', 'Spread quote 60-120m', 'sp_mid_60_120', 'KEEP'),
        ('U1R-34', 'Total quote >60m', 'tot_gt60', 'KEEP'),
        ('U1R-35', 'Spread quote >60m', 'sp_gt60', 'KEEP'),
        ('U1R-36', 'ML quote >60m', 'ml_gt60', 'KEEP'),
        ('U1R-37', 'Spread line >=15 & quote <=30m', 'sp_ge15_late30', 'AVOID'),
        ('U1R-38', 'Spread line <=7 & quote <=30m', 'sp_le7_late30', 'AVOID'),
        ('U1R-39', 'Total line <=135 & quote <=30m', 'tot_low135_late30', 'AVOID'),
        ('U1R-40', 'Spread line >=15 & quote >60m', 'sp_ge15_qgt60', 'AVOID'),
        ('U1R-41', 'Wide quote >=6c & Total side YES', 'wide6_tot_yes', 'AVOID'),
        ('U1R-42', 'Wide quote >=6c & Total side NO', 'wide6_tot_no', 'AVOID'),
        ('U1R-43', 'Wide quote >=6c & ask 0.85-0.90', 'wide6_B', 'AVOID'),
        ('U1R-44', 'Wide quote >=6c & ask 0.90-0.95', 'wide6_C', 'AVOID'),
        ('U1R-45', 'Very wide quote >=10c & Spread', 'vwide10_sp', 'AVOID'),
        ('U1R-46', 'Tight quote <=2c & Spread', 'tight2_sp', 'KEEP'),
        ('U1R-47', 'Tight quote <=2c & side NO', 'tight2_no', 'KEEP'),
        ('U1R-48', 'Wide quote >=6c & quote <=60m', 'wide6_qle60', 'AVOID'),
        ('U1R-49', 'Game quoted with <=2 legs', 'qpg_le2', 'KEEP'),
        ('U1R-50', 'Game quoted with 3-5 legs', 'qpg_3_5', 'KEEP'),
        ('U1R-51', 'Game quoted with 6-9 legs', 'qpg_6_9', 'AVOID'),
        ('U1R-52', 'Game quoted with >=10 legs', 'qpg_ge10', 'AVOID'),
        ('U1R-53', 'Market family has >=5 quoted lines in game', 'fam_cnt_ge5', 'AVOID'),
        ('U1R-54', 'Slate <=5 games', 'slate_games_le5', 'KEEP'),
        ('U1R-55', 'Slate 6-15 games', 'slate_games_6_15', 'KEEP'),
        ('U1R-56', 'Slate >=16 games', 'slate_games_ge16', 'AVOID'),
        ('U1R-57', 'Both sides quoted in same game', 'game_both_sides', 'KEEP'),
        ('U1R-58', 'Ask exactly 0.85', 'ask_eq_85', 'AVOID'),
        ('U1R-59', 'Ask exactly 0.95', 'ask_eq_95', 'AVOID'),
    ]
    for vid, rule, key, d in u1defs:
        V.append(dict(id=vid, row_type='filter', universe='U1', rule=rule, key=key,
                      direction=d, group='U1_new'))
    for key, rule, d in [
        ('spread_old', 'RT: Spread season 2025-26', 'AVOID'),
        ('spread_new', 'RT: Spread season 2026-27', 'AVOID'),
        ('side_no_old', 'RT: Spread side NO season 2025-26', 'AVOID'),
        ('side_no_new', 'RT: Spread side NO season 2026-27', 'AVOID'),
        ('sp_ge15_old', 'RT: Spread line >=15 season 2025-26', 'AVOID'),
        ('sp_ge15_new', 'RT: Spread line >=15 season 2026-27', 'AVOID'),
        ('ask94_old', 'RT: Ask 0.94-0.95 season 2025-26', 'AVOID'),
        ('ask94_new', 'RT: Ask 0.94-0.95 season 2026-27', 'AVOID'),
        ('wide6_old', 'RT: Wide quote >=6c season 2025-26', 'AVOID'),
        ('wide6_new', 'RT: Wide quote >=6c season 2026-27', 'AVOID'),
    ]:
        V.append(dict(id=f'RT-{key}', row_type='redteam', universe='U1', rule=rule, key=key,
                      direction=d, group='U1_season_redteam', hold_note='season diagnostic'))
    u2defs = [
        ('U2R-01', 'Price 0.80-0.83', 'p_80_83', 'AVOID'),
        ('U2R-02', 'Price 0.83-0.86', 'p_83_86', 'AVOID'),
        ('U2R-03', 'Price 0.86-0.89', 'p_86_89', 'KEEP'),
        ('U2R-04', 'Price 0.89-0.92', 'p_89_92', 'KEEP'),
        ('U2R-05', 'Price 0.92-0.95', 'p_92_95', 'KEEP'),
        ('U2R-06', 'Price <0.88', 'p_lt88', 'AVOID'),
        ('U2R-07', 'Price <0.90', 'p_lt90', 'AVOID'),
        ('U2R-08', 'Price >=0.92', 'p_ge92', 'KEEP'),
        ('U2R-09', 'Total & price <0.90', 'tot_lt90', 'AVOID'),
        ('U2R-10', 'Spread & price <0.90', 'sp_lt90', 'AVOID'),
        ('U2R-11', 'Total & price 0.85-0.90', 'tot_85_90', 'AVOID'),
        ('U2R-12', 'Spread & price 0.85-0.90', 'sp_85_90', 'AVOID'),
        ('U2R-13', 'Total & price 0.92-0.95', 'tot_92_95', 'KEEP'),
        ('U2R-14', 'Spread & price 0.92-0.95', 'sp_92_95', 'KEEP'),
        ('U2R-15', 'Side YES & price <0.90', 'yes_lt90', 'AVOID'),
        ('U2R-16', 'Side NO & price <0.90', 'no_lt90', 'AVOID'),
        ('U2R-17', 'Side YES & price 0.85-0.90', 'yes_85_90', 'AVOID'),
        ('U2R-18', 'Side NO & price 0.85-0.90', 'no_85_90', 'AVOID'),
        ('U2R-19', 'Alt spread & price <0.90', 'alt_lt90', 'AVOID'),
        ('U2R-20', 'Alt spread & side YES', 'alt_yes', 'KEEP'),
        ('U2R-21', 'Alt spread & side NO', 'alt_no', 'AVOID'),
        ('U2R-22', 'Alt spread & price >=0.90', 'alt_90_95', 'KEEP'),
        ('U2R-23', 'No model_p present', 'no_model', 'AVOID'),
        ('U2R-24', 'Has model_p present', 'has_model', 'KEEP'),
        ('U2R-25', 'Model gap <= -0.05 (model under price)', 'mgap_le_m05', 'AVOID'),
        ('U2R-26', 'Model gap -0.05..-0.02', 'mgap_m05_m02', 'AVOID'),
        ('U2R-27', 'Model gap -0.02..0', 'mgap_m02_0', 'AVOID'),
        ('U2R-28', 'Model gap 0..+0.02', 'mgap_0_p02', 'KEEP'),
        ('U2R-29', 'Model gap +0.02..+0.05', 'mgap_p02_p05', 'KEEP'),
        ('U2R-30', 'Model gap > +0.05 (model over price)', 'mgap_ge_p05', 'KEEP'),
        ('U2R-31', 'RT-orig: price 0.80-0.87 & gap >= +0.03', 'keep_8087_gap_ge03', 'KEEP'),
        ('U2R-32', 'RT-orig: price 0.80-0.87 & gap >= +0.05', 'keep_8087_gap_ge05', 'KEEP'),
        ('U2R-33', 'RT-orig: price 0.80-0.87 & gap >= +0.07', 'keep_8087_gap_ge07', 'KEEP'),
        ('U2R-34', 'RT-orig: price 0.90-0.95 & gap <= 0', 'avoid_9095_gap_le0', 'AVOID'),
        ('U2R-35', 'RT-orig: price 0.90-0.95 & gap <= -0.02', 'avoid_9095_gap_le_m02', 'AVOID'),
        ('U2R-36', 'RT-orig inverse: price 0.80-0.87 & gap <= 0', 'keep_8087_gap_le0', 'AVOID'),
        ('U2R-37', 'Model_p >= price', 'model_ge_price', 'KEEP'),
        ('U2R-38', 'Model_p >= price + 0.03', 'model_ge_price_p03', 'KEEP'),
        ('U2R-39', 'Model_p >= 0.95', 'model_p_ge95', 'KEEP'),
        ('U2R-40', 'No cal_p present', 'no_cal', 'AVOID'),
        ('U2R-41', 'Has cal_p present', 'has_cal', 'KEEP'),
        ('U2R-42', 'Cal gap > +0.02', 'cal_gap_gt_p02', 'KEEP'),
        ('U2R-43', 'Cal gap <= -0.02', 'cal_gap_le_m02', 'AVOID'),
        ('U2R-44', 'Cal gap <= 0', 'cal_gap_le0', 'AVOID'),
        ('U2R-45', 'Cal_p equals price exactly', 'cal_eq_price', 'AVOID'),
        ('U2R-46', 'Live leg (placed after start)', 'live_true', 'KEEP'),
        ('U2R-47', 'Explicit pregame (live=False)', 'live_false', 'KEEP'),
        ('U2R-48', 'Live field missing/unknown', 'live_unknown', 'AVOID'),
        ('U2R-49', 'Lead <= 0.25h', 'lh_le025', 'AVOID'),
        ('U2R-50', 'Lead 0.25-0.5h', 'lh_025_05', 'AVOID'),
        ('U2R-51', 'Lead 0.5-1h', 'lh_05_1', 'AVOID'),
        ('U2R-52', 'Lead 1-2h', 'lh_1_2', 'KEEP'),
        ('U2R-53', 'Lead 2-4h', 'lh_2_4', 'KEEP'),
        ('U2R-54', 'Lead 4-8h', 'lh_4_8', 'KEEP'),
        ('U2R-55', 'Lead >8h', 'lh_gt8', 'KEEP'),
        ('U2R-56', 'Lead missing', 'lh_missing', 'KEEP'),
        ('U2R-57', 'Lead <=1h & side YES', 'lh_le1_yes', 'AVOID'),
        ('U2R-58', 'Lead <=1h & side NO', 'lh_le1_no', 'AVOID'),
        ('U2R-59', 'Lead <=1h & Total', 'lh_le1_tot', 'AVOID'),
        ('U2R-60', 'Lead <=1h & Spread', 'lh_le1_sp', 'AVOID'),
        ('U2R-61', 'Lead >2h & Total', 'lh_gt2_tot', 'KEEP'),
        ('U2R-62', 'Lead >2h & Spread', 'lh_gt2_sp', 'KEEP'),
        ('U2R-63', 'Shared leg n_tickets >=4', 'nt_ge4', 'KEEP'),
        ('U2R-64', 'Shared leg n_tickets >=5', 'nt_ge5', 'KEEP'),
        ('U2R-65', 'n_tickets 2-4', 'nt_2_4', 'KEEP'),
        ('U2R-66', 'n_tickets >=3 & price >=0.90', 'nt_ge3_p90', 'KEEP'),
        ('U2R-67', 'Slate <=5 games', 'slate_games_le5', 'AVOID'),
        ('U2R-68', 'Slate >5 games', 'slate_games_gt5', 'KEEP'),
        ('U2R-69', 'Slate <=20 band legs', 'slate_legs_le20', 'AVOID'),
        ('U2R-70', 'Slate >20 band legs', 'slate_legs_gt20', 'KEEP'),
    ]
    for vid, rule, key, d in u2defs:
        V.append(dict(id=vid, row_type='filter', universe='U2', rule=rule, key=key,
                      direction=d, group='U2_new'))
    V.append(dict(id='FSR-01', row_type='filter', universe='FS',
                  rule='FS ML YES band & alternate line (f_alt_line != 0)', key='AltLine',
                  direction='KEEP', group='FS_new'))
    V.append(dict(id='FSR-02', row_type='filter', universe='FS',
                  rule='FS ML YES band & main line (f_alt_line == 0)', key='MainLine',
                  direction='KEEP', group='FS_new'))
    return V


CONTRAST_SPECS = [
    ('C01', 'U1', 'Spread minus Total (overall)', 'spread_all', 'total_all'),
    ('C02', 'U2', 'Spread minus Total (overall)', 'spread_all', 'total_all'),
    ('C03', 'U2', 'Spread minus Total within price 0.90-0.95', 'sp_90_95', 'tot_90_95'),
    ('C04', 'U2', 'Side YES minus side NO within price <0.90', 'yes_lt90', 'no_lt90'),
    ('C05', 'U2', 'Model gap >=+0.05 minus gap <=0', 'gap_ge_p05', 'gap_le0'),
    ('C06', 'U2', 'Alt spread 0.90-0.95 minus Spread 0.90-0.95', 'alt_90_95', 'sp_90_95'),
    ('C07', 'U2', 'Live minus explicit pregame', 'live_true', 'live_false'),
    ('C08', 'U2', 'Lead <=1h Total minus lead >2h Total', 'lh_le1_tot', 'lh_gt2_tot'),
]


def disc_mask_for(spec, u1, u2d, fs):
    uni, key = spec['universe'], spec['key']
    if uni == 'U1':
        mm = u1_masks(u1)
    elif uni == 'U2':
        mm = u2_masks(u2d)
    else:
        mm = fs_masks(fs)
    return mm[key]


def hold_mask_for(spec, u2h):
    uni, key = spec['universe'], spec['key']
    if uni == 'U1':
        mm = u1_hold_masks(u2h)
        return mm.get(key)
    if uni == 'U2':
        mm = u2_masks(u2h, holdout=True)
        return mm.get(key)
    return None


def contrast_masks(uni, key, u1, u2):
    """Return (mask, vacuous_total_flag) for a contrast side in discovery (u1/u2 as needed)."""
    if uni == 'U1':
        m = u1_masks(u1)
        if key == 'spread_all':
            return np.asarray(u1['family'].eq('Spread'), dtype=bool)
        if key == 'total_all':
            return np.asarray(u1['family'].eq('Total'), dtype=bool)
        return np.asarray(m[key], dtype=bool) if m.get(key) is not None else None
    if uni == 'U2':
        m = u2_masks(u2)
        if key == 'spread_all':
            return np.asarray(u2['mtype_l'].eq('spread'), dtype=bool)
        if key == 'total_all':
            return np.asarray(u2['mtype_l'].eq('total'), dtype=bool)
        if key == 'yes_all':
            return np.asarray(u2['side_l'].eq('yes'), dtype=bool)
        if key == 'no_all':
            return np.asarray(u2['side_l'].eq('no'), dtype=bool)
        return np.asarray(m[key], dtype=bool) if m.get(key) is not None else None
    return None


def contrast_hold_masks(uni, key, u2h):
    if uni == 'U1':
        m = u1_hold_masks(u2h)
        if key == 'spread_all':
            return np.asarray(u2h['mtype_l'].eq('spread'), dtype=bool)
        if key == 'total_all':
            return np.asarray(u2h['mtype_l'].eq('total'), dtype=bool)
        v = m.get(key)
        return None if v is None else np.asarray(v, dtype=bool)
    if uni == 'U2':
        m = u2_masks(u2h, holdout=True)
        if key == 'spread_all':
            return np.asarray(u2h['mtype_l'].eq('spread'), dtype=bool)
        if key == 'total_all':
            return np.asarray(u2h['mtype_l'].eq('total'), dtype=bool)
        if key == 'yes_all':
            return np.asarray(u2h['side_l'].eq('yes'), dtype=bool)
        if key == 'no_all':
            return np.asarray(u2h['side_l'].eq('no'), dtype=bool)
        v = m.get(key)
        return None if v is None else np.asarray(v, dtype=bool)
    return None
