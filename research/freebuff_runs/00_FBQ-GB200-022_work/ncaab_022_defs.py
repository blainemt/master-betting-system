"""GB200-022 NCAAB F_submarkets: data loaders and frozen predicate definitions.

Research only. Read-only extracts. No DB access, no bets.
Universe rules:
  U1 = kalshi_legs_85_95.csv.gz NCAAB (real Kalshi pregame quotes, 85-95c, no holdout rows)
  U2 = real_distinct_legs.parquet cbb, 0.80 <= price <= 0.95 (discovery is_holdout==0; holdout is_holdout==1)
  FS = fs_parlay_legs.parquet NCAAB (historical 2024-25/2025-26; synthetic book_game_contract asks; no holdout rows)
Only NCAAB/cbb is analyzed; sports are never pooled.
"""
import re
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
INP = ROOT / 'research/gb200_zero_miss/inputs'
OUT = ROOT / 'research/freebuff_runs/00_FBQ-GB200-022_work'

BAND_LO = 0.80
BAND_HI = 0.95


def parse_line(ticker):
    if pd.isna(ticker):
        return np.nan
    tail = str(ticker).rsplit('-', 1)[-1]
    m = re.search(r'(\d+(?:\.\d+)?)$', tail)
    return float(m.group(1)) if m else np.nan


def load_u1():
    k = pd.read_csv(INP / 'kalshi_legs_85_95.csv.gz')
    u1 = k[k['sport'] == 'NCAAB'].copy()
    u1['date'] = pd.to_datetime(u1['date']).dt.date
    u1['game_id'] = u1['game']
    u1['spread_cents'] = (u1['ask'] - u1['bid']).round(4)
    u1['qmin'] = u1['quote_minutes_before_start'].astype(float)
    u1['line_num'] = [parse_line(t) for t in u1['kalshi_ticker']]
    u1['__price'] = u1['ask'].astype(float)
    u1['hit'] = u1['outcome_hit'].astype(int)
    u1['side_l'] = u1['side'].astype(str).str.lower()
    u1['family'] = u1['stat_family'].astype(str)
    u1['cluster_game'] = u1['game_id']
    return u1.reset_index(drop=True)


def load_u2(holdout):
    r = pd.read_parquet(INP / 'real_distinct_legs.parquet')
    r = r[r['sport'] == 'cbb'].copy()
    band = (r['price'] >= BAND_LO - 1e-9) & (r['price'] <= BAND_HI + 1e-9)
    r = r[band & (r['is_holdout'].astype(int) == (1 if holdout else 0))].copy()
    r['date'] = pd.to_datetime(r['placed_date']).dt.date
    r['line_num'] = [parse_line(t) for t in r['market_ticker']]
    r['__price'] = r['price'].astype(float)
    r['hit'] = r['hit'].astype(int)
    r['side_l'] = r['side'].astype(str).str.lower()
    r['mtype_l'] = r['mtype'].astype(str).str.lower()
    r['series_l'] = r['series'].astype(str).str.upper()
    r['cluster_game'] = r['game_key']
    r['is_live'] = (r['live'] == True)  # noqa: E712
    return r.reset_index(drop=True)


def load_fs():
    cols = ['sport', 'season', 'date', 'gid', 'market', 'side', 'line', 'alt_dist',
            'ask', 'fair', 'hit', 'price_source', 'f_is_conf', 'f_neutral', 'f_early',
            'f_alt_line']
    f = pd.read_parquet(INP / 'fs_parlay_legs.parquet', columns=cols)
    c = f[f['sport'] == 'NCAAB'].copy()
    c['date'] = pd.to_datetime(c['date']).dt.date
    c['__price'] = c['ask'].astype(float)
    c['fair_price'] = c['fair'].astype(float)
    c['hit'] = c['hit'].astype(int)
    c['band_yes'] = (c['side'] == 'YES') & (c['ask'] >= BAND_LO - 1e-9) & (c['ask'] <= BAND_HI + 1e-9)
    c['cluster_game'] = c['gid'].astype(str)
    return c.reset_index(drop=True)


# ---------------------------------------------------------------------------
# U1 predicate helpers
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
    return {
        'ML': ml, 'Spread': sp, 'Total': tot,
        'ML_yes': ml & s.eq('yes'), 'ML_no': ml & s.eq('no'),
        'S_yes': sp & s.eq('yes'), 'S_no': sp & s.eq('no'),
        'T_yes': tot & s.eq('yes'), 'T_no': tot & s.eq('no'),
        'ask_85_88': (u['ask'] >= 0.85) & (u['ask'] < 0.88),
        'ask_88_90': (u['ask'] >= 0.88) & (u['ask'] < 0.90),
        'ask_90_92': (u['ask'] >= 0.90) & (u['ask'] < 0.92),
        'ask_92_94': (u['ask'] >= 0.92) & (u['ask'] < 0.94),
        'ask_94_95': (u['ask'] >= 0.94) & (u['ask'] <= 0.9501),
        'tight_le2': sc <= 0.0201,
        'mid_3_5': (sc >= 0.0299) & (sc <= 0.0501),
        'wide_ge6': sc >= 0.0599,
        'vwide_ge10': sc >= 0.0999,
        'extreme_ge20': sc >= 0.1999,
        'early_gt120': q > 120,
        'vearly_gt240': q > 240,
        'late_le30': q <= 30,
        'vlate_le15': q <= 15,
        'mid_30_60': (q > 30) & (q <= 60),
        'sp_le7': sp & (ln <= 7), 'sp_8_14': sp & (ln >= 8) & (ln <= 14),
        'sp_15_21': sp & (ln >= 15) & (ln <= 21), 'sp_ge22': sp & (ln >= 22),
        'sp_wide_ge15': sp & (ln >= 15), 'sp_extreme_ge30': sp & (ln >= 30),
        'tot_le130': tot & (ln <= 130), 'tot_131_150': tot & (ln >= 131) & (ln <= 150),
        'tot_ge151': tot & (ln >= 151), 'tot_low_le135': tot & (ln <= 135),
        'sp_wide_no': sp & (ln >= 15) & s.eq('no'),
        'sp_wide_yes': sp & (ln >= 15) & s.eq('yes'),
        'tot_low_yes': tot & (ln <= 135) & s.eq('yes'),
        'tot_low_no': tot & (ln <= 135) & s.eq('no'),
        'tot_late': tot & (q <= 30), 'tot_early': tot & (q > 120),
        'sp_late': sp & (q <= 30), 'sp_early': sp & (q > 120),
        'ml_late': ml & (q <= 30), 'ml_early': ml & (q > 120),
        'tight_tot': tot & (sc <= 0.0201),
        'wide_sp': sp & (sc >= 0.0599),
        'low_tot_wide': tot & (ln <= 135) & (sc >= 0.0599),
        'sp_short': sp & (ln < 15),
        'tot_gt135': tot & (ln > 135),
        'tot_high_yes': tot & (ln > 135) & s.eq('yes'),
    }


def u1_hold_masks(h):
    """Holdout U2 masks corresponding to U1 rules (holdout has no bid/ask/quote time)."""
    f = h['mtype_l']
    s = h['side_l']
    ln = h['line_num']
    lh = h['lead_h']
    tot = f.eq('total')
    sp = f.eq('spread')
    ml = f.eq('moneyline')
    return {
        'ML': ml, 'Spread': sp, 'Total': tot,
        'ML_yes': ml & s.eq('yes'), 'ML_no': ml & s.eq('no'),
        'S_yes': sp & s.eq('yes'), 'S_no': sp & s.eq('no'),
        'T_yes': tot & s.eq('yes'), 'T_no': tot & s.eq('no'),
        'ask_85_88': (h['price'] >= 0.85) & (h['price'] < 0.88),
        'ask_88_90': (h['price'] >= 0.88) & (h['price'] < 0.90),
        'ask_90_92': (h['price'] >= 0.90) & (h['price'] < 0.92),
        'ask_92_94': (h['price'] >= 0.92) & (h['price'] < 0.94),
        'ask_94_95': (h['price'] >= 0.94) & (h['price'] <= 0.9501),
        'tight_le2': None, 'mid_3_5': None, 'wide_ge6': None,
        'vwide_ge10': None, 'extreme_ge20': None,
        'early_gt120': lh > 2.0, 'vearly_gt240': lh > 4.0,
        'late_le30': lh <= 0.5, 'vlate_le15': lh <= 0.25,
        'mid_30_60': (lh > 0.5) & (lh <= 1.0),
        'sp_le7': sp & (ln <= 7), 'sp_8_14': sp & (ln >= 8) & (ln <= 14),
        'sp_15_21': sp & (ln >= 15) & (ln <= 21), 'sp_ge22': sp & (ln >= 22),
        'sp_wide_ge15': sp & (ln >= 15), 'sp_extreme_ge30': sp & (ln >= 30),
        'tot_le130': tot & (ln <= 130), 'tot_131_150': tot & (ln >= 131) & (ln <= 150),
        'tot_ge151': tot & (ln >= 151), 'tot_low_le135': tot & (ln <= 135),
        'sp_wide_no': sp & (ln >= 15) & s.eq('no'),
        'sp_wide_yes': sp & (ln >= 15) & s.eq('yes'),
        'tot_low_yes': tot & (ln <= 135) & s.eq('yes'),
        'tot_low_no': tot & (ln <= 135) & s.eq('no'),
        'tot_late': tot & (lh <= 0.5), 'tot_early': tot & (lh > 2.0),
        'sp_late': sp & (lh <= 0.5), 'sp_early': sp & (lh > 2.0),
        'ml_late': ml & (lh <= 0.5), 'ml_early': ml & (lh > 2.0),
        'tight_tot': None, 'wide_sp': None, 'low_tot_wide': None,
        'sp_short': sp & (ln < 15),
        'tot_gt135': tot & (ln > 135),
        'tot_high_yes': tot & (ln > 135) & s.eq('yes'),
    }


def u2_masks(u):
    f = u['mtype_l']
    ser = u['series_l']
    mt2 = u['mtype2'].astype(str).str.lower()
    s = u['side_l']
    ln = u['line_num']
    lh = u['lead_h']
    tot = f.eq('total')
    sp = f.eq('spread')
    ml = f.eq('moneyline')
    return {
        'Total': tot, 'Spread': sp, 'Moneyline': ml,
        'AltSpread': mt2.eq('alt_spread'), 'MainSpread': mt2.eq('spread'),
        'YES': s.eq('yes'), 'NO': s.eq('no'),
        'P_80_85': (u['price'] >= 0.80) & (u['price'] < 0.85),
        'P_85_90': (u['price'] >= 0.85) & (u['price'] < 0.90),
        'P_90_95': (u['price'] >= 0.90) & (u['price'] <= 0.9501),
        'NotLive': ~u['is_live'], 'Live': u['is_live'],
        'Early_ge8h': lh >= 8.0, 'Mid_1_8h': (lh >= 1.0) & (lh < 8.0),
        'Late_le1h': lh <= 1.0, 'LeadMissing': lh.isna(),
        'nt_1': u['n_tickets'].eq(1), 'nt_le2': u['n_tickets'] <= 2,
        'nt_ge3': u['n_tickets'] >= 3,
        'SpLine_ge15': sp & (ln >= 15), 'SpLine_ge20': sp & (ln >= 20),
        'SpLine_lt15': sp & (ln < 15),
        'Tot_lo135': tot & (ln <= 135), 'Tot_hi160': tot & (ln >= 160),
        'AltSp_ge15': mt2.eq('alt_spread') & sp & (ln >= 15),
        'Tot_nt1': tot & u['n_tickets'].eq(1),
        'Sp_nt1': sp & u['n_tickets'].eq(1),
        'Tot_lo135_no': tot & (ln <= 135) & s.eq('no'),
        'Tot_lo135_yes': tot & (ln <= 135) & s.eq('yes'),
        'P90_Tot': (u['price'] >= 0.90) & tot,
        'P90_Spread': (u['price'] >= 0.90) & sp,
        'P90_YES': (u['price'] >= 0.90) & s.eq('yes'),
        'P90_NO': (u['price'] >= 0.90) & s.eq('no'),
        'Tot_gt135': tot & (ln > 135),
    }


def fs_masks(c):
    by = c['band_yes']
    return {
        'BandMLyes': by,
        'InConf': by & c['f_is_conf'].eq(1),
        'NonConf': by & c['f_is_conf'].eq(0),
        'Early': by & c['f_early'].eq(1),
        'Late': by & c['f_early'].eq(0),
        'Neutral': by & c['f_neutral'].eq(1),
        'NonNeutral': by & c['f_neutral'].eq(0),
        'S2425': by & c['season'].eq('2024-25'),
        'S2526': by & c['season'].eq('2025-26'),
    }


def build_variants(u1, u2d, u2h, fs):
    """Return frozen variant list with actual boolean disc/hold mask arrays."""
    m1 = u1_masks(u1)
    h1 = u1_hold_masks(u2h)
    m2 = u2_masks(u2d)
    h2 = u2_masks(u2h)
    mf = fs_masks(fs)
    V = []

    def add(vid, universe, rule, disc_key, hold_key=None, hold_note=''):
        if universe == 'U1':
            dm = m1[disc_key]
            hm = h1.get(hold_key) if hold_key else None
        elif universe == 'U2':
            dm = m2[disc_key]
            hm = h2.get(hold_key) if hold_key else None
        else:
            dm = mf[disc_key]
            hm = None
        V.append(dict(id=vid, row_type='filter', universe=universe, rule=rule,
                      disc_key=disc_key, hold_key=hold_key,
                      disc_mask=dm.reset_index(drop=True),
                      hold_mask=None if hm is None else hm.reset_index(drop=True),
                      hold_note=hold_note))

    # ---- U1: real Kalshi 85-95c NCAAB pregame quotes ----
    add('U1-01', 'U1', 'Moneyline (ML)', 'ML', 'ML')
    add('U1-02', 'U1', 'Spread (incl. alternate spreads)', 'Spread', 'Spread')
    add('U1-03', 'U1', 'Total', 'Total', 'Total')
    add('U1-04', 'U1', 'ML side YES', 'ML_yes', 'ML_yes')
    add('U1-05', 'U1', 'ML side NO', 'ML_no', 'ML_no')
    add('U1-06', 'U1', 'Spread side YES', 'S_yes', 'S_yes')
    add('U1-07', 'U1', 'Spread side NO', 'S_no', 'S_no')
    add('U1-08', 'U1', 'Total side YES', 'T_yes', 'T_yes')
    add('U1-09', 'U1', 'Total side NO', 'T_no', 'T_no')
    add('U1-10', 'U1', 'Ask 0.85-0.88', 'ask_85_88', 'ask_85_88')
    add('U1-11', 'U1', 'Ask 0.88-0.90', 'ask_88_90', 'ask_88_90')
    add('U1-12', 'U1', 'Ask 0.90-0.92', 'ask_90_92', 'ask_90_92')
    add('U1-13', 'U1', 'Ask 0.92-0.94', 'ask_92_94', 'ask_92_94')
    add('U1-14', 'U1', 'Ask 0.94-0.95', 'ask_94_95', 'ask_94_95')
    add('U1-15', 'U1', 'Tight quote <=2c', 'tight_le2', None, 'no bid/ask in holdout')
    add('U1-16', 'U1', 'Mid quote 3-5c', 'mid_3_5', None, 'no bid/ask in holdout')
    add('U1-17', 'U1', 'Wide quote >=6c', 'wide_ge6', None, 'no bid/ask in holdout')
    add('U1-18', 'U1', 'Very wide quote >=10c', 'vwide_ge10', None, 'no bid/ask in holdout')
    add('U1-19', 'U1', 'Extreme quote >=20c', 'extreme_ge20', None, 'no bid/ask in holdout')
    add('U1-20', 'U1', 'Early quote >120m', 'early_gt120', 'early_gt120', 'proxy: lead_h >2h')
    add('U1-21', 'U1', 'Very early quote >240m', 'vearly_gt240', 'vearly_gt240', 'proxy: lead_h >4h')
    add('U1-22', 'U1', 'Late quote <=30m', 'late_le30', 'late_le30', 'proxy: lead_h <=0.5h')
    add('U1-23', 'U1', 'Very late quote <=15m', 'vlate_le15', 'vlate_le15', 'proxy: lead_h <=0.25h')
    add('U1-24', 'U1', 'Mid quote 30-60m', 'mid_30_60', 'mid_30_60', 'proxy: lead_h 0.5-1h')
    add('U1-25', 'U1', 'Spread line <=7 (short handicap)', 'sp_le7', 'sp_le7')
    add('U1-26', 'U1', 'Spread line 8-14', 'sp_8_14', 'sp_8_14')
    add('U1-27', 'U1', 'Spread line 15-21 (wide spread)', 'sp_15_21', 'sp_15_21')
    add('U1-28', 'U1', 'Spread line >=22 (very wide spread)', 'sp_ge22', 'sp_ge22')
    add('U1-29', 'U1', 'Spread line >=15', 'sp_wide_ge15', 'sp_wide_ge15')
    add('U1-30', 'U1', 'Spread line >=30 (extreme)', 'sp_extreme_ge30', 'sp_extreme_ge30')
    add('U1-31', 'U1', 'Total line <=130 (low total)', 'tot_le130', 'tot_le130')
    add('U1-32', 'U1', 'Total line 131-150', 'tot_131_150', 'tot_131_150')
    add('U1-33', 'U1', 'Total line >=151 (high total)', 'tot_ge151', 'tot_ge151')
    add('U1-34', 'U1', 'Total line <=135 (small-conf/low-scoring proxy)', 'tot_low_le135', 'tot_low_le135')
    add('U1-35', 'U1', 'Spread wide >=15 & side NO', 'sp_wide_no', 'sp_wide_no')
    add('U1-36', 'U1', 'Spread wide >=15 & side YES', 'sp_wide_yes', 'sp_wide_yes')
    add('U1-37', 'U1', 'Total low <=135 & side YES', 'tot_low_yes', 'tot_low_yes')
    add('U1-38', 'U1', 'Total low <=135 & side NO', 'tot_low_no', 'tot_low_no')
    add('U1-39', 'U1', 'Total late <=30m', 'tot_late', 'tot_late', 'proxy: lead_h <=0.5h')
    add('U1-40', 'U1', 'Total early >120m', 'tot_early', 'tot_early', 'proxy: lead_h >2h')
    add('U1-41', 'U1', 'Spread late <=30m', 'sp_late', 'sp_late', 'proxy: lead_h <=0.5h')
    add('U1-42', 'U1', 'Spread early >120m', 'sp_early', 'sp_early', 'proxy: lead_h >2h')
    add('U1-43', 'U1', 'ML late <=30m', 'ml_late', 'ml_late', 'proxy: lead_h <=0.5h')
    add('U1-44', 'U1', 'ML early >120m', 'ml_early', 'ml_early', 'proxy: lead_h >2h')
    add('U1-45', 'U1', 'Tight quote <=2c & Total', 'tight_tot', None, 'no bid/ask in holdout')
    add('U1-46', 'U1', 'Wide quote >=6c & Spread', 'wide_sp', None, 'no bid/ask in holdout')
    add('U1-47', 'U1', 'Low total <=135 & wide quote >=6c', 'low_tot_wide', None, 'no bid/ask in holdout')

    # ---- U2: real distinct CBB ticket legs in 0.80-0.95 band ----
    add('U2-01', 'U2', 'Total', 'Total', 'Total')
    add('U2-02', 'U2', 'Spread', 'Spread', 'Spread')
    add('U2-03', 'U2', 'Moneyline', 'Moneyline', 'Moneyline')
    add('U2-04', 'U2', 'Alternate spread (mtype2=alt_spread)', 'AltSpread', 'AltSpread')
    add('U2-05', 'U2', 'Main spread (mtype2=spread)', 'MainSpread', 'MainSpread')
    add('U2-06', 'U2', 'Side YES', 'YES', 'YES')
    add('U2-07', 'U2', 'Side NO', 'NO', 'NO')
    add('U2-08', 'U2', 'Price 0.80-0.85', 'P_80_85', 'P_80_85')
    add('U2-09', 'U2', 'Price 0.85-0.90', 'P_85_90', 'P_85_90')
    add('U2-10', 'U2', 'Price 0.90-0.95', 'P_90_95', 'P_90_95')
    add('U2-11', 'U2', 'Not live (pregame or unknown)', 'NotLive', 'NotLive')
    add('U2-12', 'U2', 'Live leg (placed after start)', 'Live', 'Live')
    add('U2-13', 'U2', 'Early placement lead_h >=8h', 'Early_ge8h', 'Early_ge8h')
    add('U2-14', 'U2', 'Mid placement lead_h 1-8h', 'Mid_1_8h', 'Mid_1_8h')
    add('U2-15', 'U2', 'Late placement lead_h <=1h', 'Late_le1h', 'Late_le1h')
    add('U2-16', 'U2', 'Placement lead_h missing', 'LeadMissing', 'LeadMissing')
    add('U2-17', 'U2', 'Low liquidity proxy n_tickets==1', 'nt_1', 'nt_1')
    add('U2-18', 'U2', 'Low liquidity proxy n_tickets<=2', 'nt_le2', 'nt_le2')
    add('U2-19', 'U2', 'Shared leg n_tickets>=3', 'nt_ge3', 'nt_ge3')
    add('U2-20', 'U2', 'Spread line >=15 (wide spread)', 'SpLine_ge15', 'SpLine_ge15')
    add('U2-21', 'U2', 'Spread line >=20 (very wide spread)', 'SpLine_ge20', 'SpLine_ge20')
    add('U2-22', 'U2', 'Spread line <15', 'SpLine_lt15', 'SpLine_lt15')
    add('U2-23', 'U2', 'Total line <=135 (low total)', 'Tot_lo135', 'Tot_lo135')
    add('U2-24', 'U2', 'Total line >=160 (high total)', 'Tot_hi160', 'Tot_hi160')
    add('U2-25', 'U2', 'Alt spread & line>=15', 'AltSp_ge15', 'AltSp_ge15')
    add('U2-26', 'U2', 'Total & n_tickets==1', 'Tot_nt1', 'Tot_nt1')
    add('U2-27', 'U2', 'Spread & n_tickets==1', 'Sp_nt1', 'Sp_nt1')
    add('U2-28', 'U2', 'Total low<=135 & side NO', 'Tot_lo135_no', 'Tot_lo135_no')
    add('U2-29', 'U2', 'Total low<=135 & side YES', 'Tot_lo135_yes', 'Tot_lo135_yes')
    add('U2-30', 'U2', 'Price >=0.90 & Total', 'P90_Tot', 'P90_Tot')
    add('U2-31', 'U2', 'Price >=0.90 & Spread', 'P90_Spread', 'P90_Spread')
    add('U2-32', 'U2', 'Price >=0.90 & side YES', 'P90_YES', 'P90_YES')
    add('U2-33', 'U2', 'Price >=0.90 & side NO', 'P90_NO', 'P90_NO')

    # ---- FS: historical NCAAB 80-95c moneyline YES (synthetic book asks; supporting only) ----
    add('FS-01', 'FS', 'ML YES band 0.80-0.95 (all)', 'BandMLyes')
    add('FS-02', 'FS', 'ML YES band & in-conference', 'InConf')
    add('FS-03', 'FS', 'ML YES band & non-conference', 'NonConf')
    add('FS-04', 'FS', 'ML YES band & early line', 'Early')
    add('FS-05', 'FS', 'ML YES band & late line', 'Late')
    add('FS-06', 'FS', 'ML YES band & neutral site', 'Neutral')
    add('FS-07', 'FS', 'ML YES band & non-neutral', 'NonNeutral')
    add('FS-08', 'FS', 'ML YES band & 2024-25', 'S2425')
    add('FS-09', 'FS', 'ML YES band & 2025-26', 'S2526')

    def cm(universe, key):
        return {'U1': m1, 'U2': m2, 'FS': mf}[universe][key]

    def hcm(universe, key):
        if universe == 'U1':
            return h1.get(key)
        if universe == 'U2':
            return h2.get(key)
        return None

    cdefs = [
        ('C01', 'U1', 'Total early >120m minus Total late <=30m', ('U1', 'tot_early'), ('U1', 'tot_late')),
        ('C02', 'U1', 'Spread early >120m minus Spread late <=30m', ('U1', 'sp_early'), ('U1', 'sp_late')),
        ('C03', 'U1', 'Spread wide line>=15 minus Spread short line<15', ('U1', 'sp_wide_ge15'), ('U1', 'sp_short')),
        ('C04', 'U1', 'Low total <=135 minus Total >135', ('U1', 'tot_low_le135'), ('U1', 'tot_gt135')),
        ('C05', 'U1', 'Wide quote >=6c minus tight quote <=2c', ('U1', 'wide_ge6'), ('U1', 'tight_le2')),
        ('C06', 'U1', 'Spread minus Moneyline', ('U1', 'Spread'), ('U1', 'ML')),
        ('C07', 'U1', 'Total minus Moneyline', ('U1', 'Total'), ('U1', 'ML')),
        ('C08', 'U1', 'Spread wide>=15 minus Moneyline', ('U1', 'sp_wide_ge15'), ('U1', 'ML')),
        ('C09', 'U1', 'Total low<=135 minus Moneyline', ('U1', 'tot_low_le135'), ('U1', 'ML')),
        ('C10', 'U1', 'Total low<=135 YES minus Total high>135 YES', ('U1', 'tot_low_yes'), ('U1', 'tot_high_yes')),
        ('C11', 'U2', 'Alternate spread minus main spread', ('U2', 'AltSpread'), ('U2', 'MainSpread')),
        ('C12', 'U2', 'Total minus Spread', ('U2', 'Total'), ('U2', 'Spread')),
        ('C13', 'U2', 'Total minus Moneyline', ('U2', 'Total'), ('U2', 'Moneyline')),
        ('C14', 'U2', 'Price 0.80-0.85 minus price 0.90-0.95', ('U2', 'P_80_85'), ('U2', 'P_90_95')),
        ('C15', 'U2', 'n_tickets==1 minus n_tickets>=3', ('U2', 'nt_1'), ('U2', 'nt_ge3')),
        ('C16', 'U2', 'Spread line>=15 minus spread line<15', ('U2', 'SpLine_ge15'), ('U2', 'SpLine_lt15')),
        ('C17', 'U2', 'Total line<=135 minus total line>135', ('U2', 'Tot_lo135'), ('U2', 'Tot_gt135')),
        ('C18', 'U2', 'Early lead_h>=8h minus late lead_h<=1h', ('U2', 'Early_ge8h'), ('U2', 'Late_le1h')),
        ('C19', 'U2', 'Side YES minus side NO', ('U2', 'YES'), ('U2', 'NO')),
        ('C20', 'FS', 'In-conference minus non-conference (band ML YES)', ('FS', 'InConf'), ('FS', 'NonConf')),
        ('C21', 'FS', 'Early minus late (band ML YES)', ('FS', 'Early'), ('FS', 'Late')),
        ('C22', 'FS', 'Neutral minus non-neutral (band ML YES)', ('FS', 'Neutral'), ('FS', 'NonNeutral')),
    ]
    C = []
    for cid, uni, rule, (ua, ka), (ub, kb) in cdefs:
        da = cm(ua, ka); db = cm(ub, kb)
        ha = hcm(ua, ka); hb = hcm(ub, kb)
        C.append(dict(id=cid, row_type='contrast', universe=uni, rule=rule,
                      disc_key_a=ka, disc_key_b=kb, hold_key_a=ka, hold_key_b=kb,
                      disc_a=da.reset_index(drop=True), disc_b=db.reset_index(drop=True),
                      hold_a=None if ha is None else ha.reset_index(drop=True),
                      hold_b=None if hb is None else hb.reset_index(drop=True),
                      hold_note='contrast'))
    return V, C
