"""GB200-022-R1 NCAAB F_submarkets refill pass 1: loaders and NEW predicate definitions.

Research only. Read-only derived extracts. No DB access, no bets.
Universes (NCAAB / cbb only, never pooled):
  U1 = kalshi_legs_85_95.csv.gz NCAAB real Kalshi pregame quotes (17,478 legs, no holdout rows)
  U2 = real_distinct_legs.parquet cbb, price 0.80-0.95 (discovery is_holdout==0 = 507; holdout is_holdout==1 = 214, 1 slate 2026-12-29)
  FS = fs_parlay_legs.parquet NCAAB ML YES 0.80-0.95 (real-vig book_game_contract; supporting only, no holdout)
Prior GB200-022 / GB200-017-R1 / GB200-019-R1 variants are NOT repeated; novelty notes are in every variant.
"""
import re
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
INP = ROOT / 'research/gb200_zero_miss/inputs'
OUT = ROOT / 'research/freebuff_runs/00_FBQ-GB200-022-R1_work'

BAND_LO = 0.80
BAND_HI = 0.95


def parse_line(ticker):
    if pd.isna(ticker):
        return np.nan
    tail = str(ticker).rsplit('-', 1)[-1]
    m = re.search(r'(\d+(?:\.\d+)?)$', tail)
    return float(m.group(1)) if m else np.nan


# ---------------------------------------------------------------------------
# U1 load + features
# ---------------------------------------------------------------------------
def load_u1():
    k = pd.read_csv(INP / 'kalshi_legs_85_95.csv.gz')
    u = k[k['sport'] == 'NCAAB'].copy().reset_index(drop=True)
    u['date_dt'] = pd.to_datetime(u['date'])
    u['date_s'] = u['date_dt'].dt.strftime('%Y-%m-%d')
    u['gd'] = u['game'].astype(str) + '|' + u['date_s']
    u['fam'] = u['stat_family'].astype(str)
    u['side_l'] = u['side'].astype(str).str.lower()
    u['ask'] = u['ask'].astype(float)
    u['bid'] = u['bid'].astype(float)
    u['w'] = (u['ask'] - u['bid']).round(4)
    u['mid'] = (u['ask'] + u['bid']) / 2.0
    u['hit'] = u['outcome_hit'].astype(int)
    u['q'] = u['quote_minutes_before_start'].astype(float)
    u['line'] = [parse_line(t) for t in u['kalshi_ticker']]

    # distinct quoted lines per game x family (line-quoted markets only)
    tmp = u.dropna(subset=['line'])
    nl_map = tmp.groupby(['gd', 'fam'])['line'].nunique()
    u['nlines'] = [float(nl_map.get((g, f), np.nan)) if pd.notna(l) else np.nan
                   for g, f, l in zip(u['gd'], u['fam'], u['line'])]

    # game market-family coverage
    nf = u.groupby('gd')['fam'].nunique()
    u['nfam'] = u['gd'].map(nf)
    u['has_sp'] = u['gd'].map(u[u['fam'] == 'Spread'].groupby('gd').size()).fillna(0).gt(0)
    u['has_tot'] = u['gd'].map(u[u['fam'] == 'Total'].groupby('gd').size()).fillna(0).gt(0)
    u['has_ml'] = u['gd'].map(u[u['fam'] == 'ML'].groupby('gd').size()).fillna(0).gt(0)

    # season / calendar phase
    u['year'] = u['date_dt'].dt.year
    u['month'] = u['date_dt'].dt.month
    u['season'] = np.where((u['year'] == 2026) & (u['month'] >= 11), '2026-27', '2025-26')
    ph = []
    for s, m in zip(u['season'], u['month']):
        if s == '2025-26':
            ph.append('early' if m in (11, 12) else ('conf' if m in (1, 2) else 'post'))
        else:
            ph.append('nov' if m == 11 else 'dec')
    u['phase'] = ph

    u['askc'] = np.rint(u['ask'] * 100).astype(int)
    u['grid_ask'] = u['askc'].isin([85, 90, 95])
    u['grid_90_95'] = u['askc'].isin([90, 95])
    u['offgrid_88_94'] = u['askc'].between(88, 94) & (u['askc'] != 90)

    u['cluster_game'] = u['gd']
    u['cluster_date'] = u['date_s']
    return u


# ---------------------------------------------------------------------------
# U2 load + features
# ---------------------------------------------------------------------------
def load_u2(holdout, full=None):
    if full is None:
        full = pd.read_parquet(INP / 'real_distinct_legs.parquet')
    r = full[full['sport'] == 'cbb'].copy()
    band = (r['price'] >= BAND_LO - 1e-9) & (r['price'] <= BAND_HI + 1e-9)
    r = r[band & (r['is_holdout'].astype(int) == (1 if holdout else 0))].copy().reset_index(drop=True)
    r['date_dt'] = pd.to_datetime(r['placed_date'])
    r['date_s'] = r['date_dt'].dt.strftime('%Y-%m-%d')
    r['mtype_l'] = r['mtype'].astype(str).str.lower()
    r['mtype2_l'] = r['mtype2'].astype(str).str.lower()
    r['side_l'] = r['side'].astype(str).str.lower()
    r['ask'] = r['price'].astype(float)
    r['hit'] = r['hit'].astype(int)
    r['line'] = [parse_line(t) for t in r['market_ticker']]
    r['spread_any'] = r['mtype2_l'].isin(['spread', 'alt_spread'])

    # family for line depth
    fam = np.where(r['spread_any'], 'spread', r['mtype2_l'])
    r['line_fam'] = fam
    tmp = r.dropna(subset=['line'])
    nl_map = tmp.groupby(['game_key', 'line_fam'])['line'].nunique()
    r['nlines'] = [float(nl_map.get((g, f), np.nan)) if pd.notna(l) else np.nan
                   for g, f, l in zip(r['game_key'], r['line_fam'], r['line'])]

    # ticket structure (metadata only; no other-sport outcomes used)
    tsize = full.groupby('ticket').size()
    tns = full.groupby('ticket')['sport'].nunique()
    tcbb = full[full['sport'] == 'cbb'].groupby('ticket').size()
    r['ticket_size'] = r['ticket'].map(tsize).astype(float)
    r['ticket_nsports'] = r['ticket'].map(tns).astype(float)
    r['ticket_cbb_n'] = r['ticket'].map(tcbb).fillna(0).astype(float)

    r['pricec'] = np.rint(r['price'] * 100).astype(int)
    r['grid_price'] = r['pricec'].isin([85, 90, 95])
    r['grid_90_95'] = r['pricec'].isin([90, 95])
    r['offgrid_88_94'] = r['pricec'].between(88, 94) & (r['pricec'] != 90)
    r['price_eq_90'] = r['pricec'] == 90
    r['price_eq_95'] = r['pricec'] == 95

    r['cluster_game'] = r['game_key'].astype(str)
    r['cluster_date'] = r['date_s']
    return r


# ---------------------------------------------------------------------------
# FS load + features (supporting only, real-vig book_game_contract)
# ---------------------------------------------------------------------------
def load_fs():
    cols = ['sport', 'season', 'date', 'gid', 'market', 'side', 'ask', 'fair', 'hit',
            'price_source', 'f_is_conf', 'f_neutral', 'f_early', 'f_tempo', 'f_pred_tempo']
    f = pd.read_parquet(INP / 'fs_parlay_legs.parquet', columns=cols)
    fn = f[f['sport'] == 'NCAAB'].copy()
    fn['date_dt'] = pd.to_datetime(fn['date'])
    fn['date_s'] = fn['date_dt'].dt.strftime('%Y-%m-%d')
    fn['ask'] = fn['ask'].astype(float)
    fn['fair'] = fn['fair'].astype(float)
    fn['hit'] = fn['hit'].astype(int)
    # full-NCAAB tempo quartile thresholds (pre-specified from all NCAAB rows)
    tq = fn['f_tempo'].quantile([0.25, 0.75])
    ptq = fn['f_pred_tempo'].quantile([0.25, 0.75])
    fn['tempo_q25'] = tq.loc[0.25]
    fn['tempo_q75'] = tq.loc[0.75]
    fn['ptempo_q25'] = ptq.loc[0.25]
    fn['ptempo_q75'] = ptq.loc[0.75]
    # focus band: ML YES 0.80-0.95 (prior FS-01 definition; real-vig, supporting only)
    b = fn[(fn['side'] == 'YES') & (fn['market'] == 'moneyline') &
           (fn['ask'] >= BAND_LO - 1e-9) & (fn['ask'] <= BAND_HI + 1e-9)].copy().reset_index(drop=True)
    b['cluster_game'] = b['gid'].astype(str)
    b['cluster_date'] = b['date_s']
    return b


# ---------------------------------------------------------------------------
# U1 masks (NEW variants only)
# ---------------------------------------------------------------------------
def u1_masks(u):
    fam, side = u['fam'], u['side_l']
    sp, tot, ml = fam.eq('Spread'), fam.eq('Total'), fam.eq('ML')
    w, q, ln = u['w'], u['q'], u['line']
    nl, nf = u['nlines'], u['nfam']
    season, phase = u['season'], u['phase']
    m = {}
    # Family A: mid-calibration of quote-width buckets (red-team of prior ask-based wide-quote finding)
    m['A01_tight_le2'] = w <= 0.0201
    m['A02_mid_3_5'] = (w >= 0.0299) & (w <= 0.0501)
    m['A03_wide_ge6'] = w >= 0.0599
    m['A04_vwide_ge10'] = w >= 0.0999
    m['A05_extreme_ge20'] = w >= 0.1999
    m['A06_width_le1'] = w <= 0.0101
    m['A07_width_eq2'] = (w >= 0.0199) & (w <= 0.0201)
    m['A08_width_6_9'] = (w >= 0.0599) & (w <= 0.0901)
    m['A09_width_10_19'] = (w >= 0.0999) & (w < 0.1999)
    m['A10_wide_spread'] = (w >= 0.0599) & sp
    m['A11_wide_total'] = (w >= 0.0599) & tot
    m['A12_wide_ask90_95'] = (w >= 0.0599) & (u['ask'] >= 0.90) & (u['ask'] <= 0.9501)

    # Family B: game market-family coverage (liquidity/depth proxy; NEW)
    m['B01_game_all3fam'] = nf == 3
    m['B02_game_1fam'] = nf == 1
    m['B03_game_2fam'] = nf == 2
    m['B04_game_spread_total'] = u['has_sp'] & u['has_tot']
    m['B05_game_ml_spread'] = u['has_ml'] & u['has_sp']
    m['B06_game_ml_total'] = u['has_ml'] & u['has_tot']
    m['B07_spread_in_game_with_total'] = sp & u['has_tot']
    m['B08_total_in_game_with_spread'] = tot & u['has_sp']

    # Family C: quoted line depth per game x market (number of distinct lines in extract; NEW)
    m['C01_spread_1line'] = sp & (nl == 1)
    m['C02_spread_2_3lines'] = sp & (nl >= 2) & (nl <= 3)
    m['C03_spread_ge4lines'] = sp & (nl >= 4)
    m['C04_total_1line'] = tot & (nl == 1)
    m['C05_total_2_3lines'] = tot & (nl >= 2) & (nl <= 3)
    m['C06_total_ge4lines'] = tot & (nl >= 4)
    m['C07_linequoted_1line'] = u['line'].notna() & (nl == 1)
    m['C08_linequoted_ge4lines'] = u['line'].notna() & (nl >= 4)

    # Family D: NCAAB season / calendar phase (NEW; holdout has only one Dec date -> not scorable)
    m['D01_s2526_early'] = (season == '2025-26') & (phase == 'early')
    m['D02_s2526_conf'] = (season == '2025-26') & (phase == 'conf')
    m['D03_s2526_post'] = (season == '2025-26') & (phase == 'post')
    m['D04_s2627_nov'] = (season == '2026-27') & (phase == 'nov')
    m['D05_s2627_dec'] = (season == '2026-27') & (phase == 'dec')
    m['D06_s2526_all'] = season == '2025-26'
    m['D07_s2627_all'] = season == '2026-27'
    m['D08_sp_s2526_early'] = sp & (season == '2025-26') & (phase == 'early')
    m['D09_sp_s2526_conf'] = sp & (season == '2025-26') & (phase == 'conf')
    m['D10_sp_s2627_nov'] = sp & (season == '2026-27') & (phase == 'nov')
    m['D11_sp_s2627_dec'] = sp & (season == '2026-27') & (phase == 'dec')
    m['D12_tot_s2526_early'] = tot & (season == '2025-26') & (phase == 'early')
    m['D13_tot_s2526_conf'] = tot & (season == '2025-26') & (phase == 'conf')
    m['D14_tot_s2627_nov'] = tot & (season == '2026-27') & (phase == 'nov')
    m['D15_tot_s2627_dec'] = tot & (season == '2026-27') & (phase == 'dec')
    m['D16_ml_s2526_all'] = ml & (season == '2025-26')
    m['D17_ml_s2627_all'] = ml & (season == '2026-27')

    # Family E: round-number ask grid (5c grid 85/90/95; NEW ask granularity test; holdout proxy = U2 price grid)
    m['E01_ask_grid_85_90_95'] = u['grid_ask']
    m['E02_ask_grid_90_95'] = u['grid_90_95']
    m['E03_ask_eq90'] = u['askc'] == 90
    m['E04_ask_offgrid_88_94'] = u['offgrid_88_94']
    m['E05_spread_grid_90_95'] = sp & u['grid_90_95']
    m['E06_total_grid_90_95'] = tot & u['grid_90_95']
    m['E07_total_ask_eq95'] = tot & (u['askc'] == 95)
    m['E08_spread_ask_eq95'] = sp & (u['askc'] == 95)

    # Family F: quote-timing x quote-width interaction (NEW combos; prior tested timing and wide separately)
    m['F01_wide_early_gt120'] = (w >= 0.0599) & (q > 120)
    m['F02_wide_lead_30_120'] = (w >= 0.0599) & (q > 30) & (q <= 120)
    m['F03_wide_late_le30'] = (w >= 0.0599) & (q <= 30)
    m['F04_tight_early_gt120'] = (w <= 0.0201) & (q > 120)
    m['F05_tight_late_le30'] = (w <= 0.0201) & (q <= 30)
    return {k: np.asarray(v, dtype=bool) for k, v in m.items()}


# ---------------------------------------------------------------------------
# U2 masks (work on discovery AND holdout frames)
# ---------------------------------------------------------------------------
def u2_masks(r):
    fam = r['mtype2_l']
    sp, tot, ml = r['spread_any'], fam.eq('total'), fam.eq('moneyline')
    side = r['side_l']
    nl = r['nlines']
    m = {}
    # Family G: ticket-structure context (ticket metadata only; NEW)
    m['G01_ticket_size_ge20'] = r['ticket_size'] >= 20
    m['G02_ticket_size_10_19'] = (r['ticket_size'] >= 10) & (r['ticket_size'] < 20)
    m['G03_ticket_size_lt10'] = r['ticket_size'] < 10
    m['G04_ticket_multisport'] = r['ticket_nsports'] > 1
    m['G05_ticket_singlesport'] = r['ticket_nsports'] == 1
    m['G06_ticket_cbb_ge2'] = r['ticket_cbb_n'] >= 2
    m['G07_ticket_cbb_eq1'] = r['ticket_cbb_n'] == 1
    # line depth within game x market (NEW)
    m['G08_spread_ge2lines'] = sp & (nl >= 2)
    m['G09_spread_1line'] = sp & (nl == 1)
    m['G10_total_ge2lines'] = tot & (nl >= 2)
    m['G11_total_1line'] = tot & (nl == 1)
    # price grid (holdout-ready; matches E family proxy keys)
    m['G12_price_grid_85_90_95'] = r['grid_price']
    m['G13_price_offgrid'] = ~r['grid_price']
    m['G14_price_eq90'] = r['price_eq_90']
    m['G15_price_eq95'] = r['price_eq_95']
    # holdout proxy keys for U1 E-family rules
    m['PX_grid_85_90_95'] = r['grid_price']
    m['PX_grid_90_95'] = r['grid_90_95']
    m['PX_eq_90'] = r['price_eq_90']
    m['PX_offgrid_88_94'] = r['offgrid_88_94']
    m['PX_spread_grid_90_95'] = sp & r['grid_90_95']
    m['PX_total_grid_90_95'] = tot & r['grid_90_95']
    m['PX_total_eq_95'] = tot & r['price_eq_95']
    m['PX_spread_eq_95'] = sp & r['price_eq_95']
    return {k: np.asarray(v, dtype=bool) for k, v in m.items()}


# ---------------------------------------------------------------------------
# FS masks (supporting only)
# ---------------------------------------------------------------------------
def fs_masks(b):
    t, pt = b['f_tempo'], b['f_pred_tempo']
    conf, neu = b['f_is_conf'].eq(1.0), b['f_neutral'].eq(1.0)
    lowt = t <= b['tempo_q25'].iloc[0]
    hit_ = t >= b['tempo_q75'].iloc[0]
    lowpt = pt <= b['ptempo_q25'].iloc[0]
    highpt = pt >= b['ptempo_q75'].iloc[0]
    m = {
        'H01_low_tempo': lowt,
        'H02_high_tempo': hit_,
        'H03_low_pred_tempo': lowpt,
        'H04_high_pred_tempo': highpt,
        'H05_nonconf_low_tempo': (~conf) & lowt,
        'H06_conf_low_tempo': conf & lowt,
        'H07_neutral_low_tempo': neu & lowt,
        'H08_nonneutral_high_tempo': (~neu) & hit_,
        'H09_nonconf_high_tempo': (~conf) & hit_,
    }
    return {k: np.asarray(v, dtype=bool) for k, v in m.items()}


# ---------------------------------------------------------------------------
# Variant registry
# ---------------------------------------------------------------------------
def build_variants():
    V = []

    def add(vid, family, universe, rule, key, novelty, metric='ask', hold_key=None,
            hold_note='', phase_split=False):
        V.append(dict(variant_id=vid, family=family, universe=universe, rule=rule,
                      mask_key=key, novelty=novelty, metric=metric,
                      hold_key=hold_key, hold_note=hold_note,
                      phase_split=phase_split))

    # --- U1 Family A: mid-calibration (metric = mid) ---
    for vid, key, rule in [
        ('A01', 'A01_tight_le2', 'Tight quote <=2c (edge vs MID)'),
        ('A02', 'A02_mid_3_5', 'Mid quote 3-5c (edge vs MID)'),
        ('A03', 'A03_wide_ge6', 'Wide quote >=6c (edge vs MID)'),
        ('A04', 'A04_vwide_ge10', 'Very wide quote >=10c (edge vs MID)'),
        ('A05', 'A05_extreme_ge20', 'Extreme quote >=20c (edge vs MID)'),
        ('A06', 'A06_width_le1', 'Width <=1c (edge vs MID)'),
        ('A07', 'A07_width_eq2', 'Width exactly 2c (edge vs MID)'),
        ('A08', 'A08_width_6_9', 'Width 6-9c (edge vs MID)'),
        ('A09', 'A09_width_10_19', 'Width 10-19c (edge vs MID)'),
        ('A10', 'A10_wide_spread', 'Wide quote >=6c & Spread (edge vs MID)'),
        ('A11', 'A11_wide_total', 'Wide quote >=6c & Total (edge vs MID)'),
        ('A12', 'A12_wide_ask90_95', 'Wide quote >=6c & ask 0.90-0.95 (edge vs MID)'),
    ]:
        add(vid, 'A_mid_calibration', 'U1', rule, key,
            'NEW: same width pools as prior GB200-022 U1-15..19/46 but edge measured vs bid-ask MID (prior used ask only); red-team of wide-quote overpricing.',
            metric='mid', hold_key=None, hold_note='no holdout bid/ask (INCONCLUSIVE if qualified)')

    # --- U1 Family B: game market-family coverage ---
    for vid, key, rule in [
        ('B01', 'B01_game_all3fam', 'Game quotes all 3 families (ML+Spread+Total)'),
        ('B02', 'B02_game_1fam', 'Game quoted in exactly 1 market family'),
        ('B03', 'B03_game_2fam', 'Game quoted in exactly 2 market families'),
        ('B04', 'B04_game_spread_total', 'Game quotes both Spread & Total'),
        ('B05', 'B05_game_ml_spread', 'Game quotes both ML & Spread'),
        ('B06', 'B06_game_ml_total', 'Game quotes both ML & Total'),
        ('B07', 'B07_spread_in_game_with_total', 'Spread leg in game that also quotes Total'),
        ('B08', 'B08_total_in_game_with_spread', 'Total leg in game that also quotes Spread'),
    ]:
        add(vid, 'B_family_coverage', 'U1', rule, key,
            'NEW: game-level market-family coverage; prior GB200-017-R1 tested leg count per game and both outcome sides, not family coverage.',
            hold_key=None, hold_note='no holdout full quote universe (INCONCLUSIVE if qualified)')

    # --- U1 Family C: line depth ---
    for vid, key, rule in [
        ('C01', 'C01_spread_1line', 'Spread & game quotes 1 spread line only'),
        ('C02', 'C02_spread_2_3lines', 'Spread & game quotes 2-3 spread lines'),
        ('C03', 'C03_spread_ge4lines', 'Spread & game quotes >=4 spread lines'),
        ('C04', 'C04_total_1line', 'Total & game quotes 1 total line only'),
        ('C05', 'C05_total_2_3lines', 'Total & game quotes 2-3 total lines'),
        ('C06', 'C06_total_ge4lines', 'Total & game quotes >=4 total lines'),
        ('C07', 'C07_linequoted_1line', 'Line-quoted leg & 1 line quoted in its game/family'),
        ('C08', 'C08_linequoted_ge4lines', 'Line-quoted leg & >=4 lines quoted in its game/family'),
    ]:
        add(vid, 'C_line_depth', 'U1', rule, key,
            'NEW: number of distinct quoted lines per game x market (alt-line richness); prior GB200-022 tested absolute line size, prior 017-R1 tested total quoted legs, not per-market line depth.',
            hold_key=None, hold_note='no holdout full quote-line universe (INCONCLUSIVE if qualified)')

    # --- U1 Family D: season phase ---
    for vid, key, rule in [
        ('D01', 'D01_s2526_early', '2025-26 early non-conf (Nov-Dec 2025)'),
        ('D02', 'D02_s2526_conf', '2025-26 conference (Jan-Feb 2026)'),
        ('D03', 'D03_s2526_post', '2025-26 postseason (Mar 2026)'),
        ('D04', 'D04_s2627_nov', '2026-27 November'),
        ('D05', 'D05_s2627_dec', '2026-27 December'),
        ('D06', 'D06_s2526_all', '2025-26 full season'),
        ('D07', 'D07_s2627_all', '2026-27 fall (Nov-Dec 2026)'),
        ('D08', 'D08_sp_s2526_early', 'Spread & 2025-26 early non-conf'),
        ('D09', 'D09_sp_s2526_conf', 'Spread & 2025-26 conference'),
        ('D10', 'D10_sp_s2627_nov', 'Spread & 2026-27 November'),
        ('D11', 'D11_sp_s2627_dec', 'Spread & 2026-27 December'),
        ('D12', 'D12_tot_s2526_early', 'Total & 2025-26 early non-conf'),
        ('D13', 'D13_tot_s2526_conf', 'Total & 2025-26 conference'),
        ('D14', 'D14_tot_s2627_nov', 'Total & 2026-27 November'),
        ('D15', 'D15_tot_s2627_dec', 'Total & 2026-27 December'),
        ('D16', 'D16_ml_s2526_all', 'ML & 2025-26 full season'),
        ('D17', 'D17_ml_s2627_all', 'ML & 2026-27 fall'),
    ]:
        add(vid, 'D_season_phase', 'U1', rule, key,
            'NEW: NCAAB calendar/season phase (early non-conf vs conference vs postseason; prior GB200-022 tested early-vs-late LINE timing, not season phase).',
            hold_key=None, hold_note='holdout is a single Dec-2026 date; cannot test Jan-Mar/conference phase',
            phase_split=True)

    # --- U1 Family E: round ask grid ---
    for vid, key, rule, hk in [
        ('E01', 'E01_ask_grid_85_90_95', 'Ask on 5c grid (0.85/0.90/0.95)', 'PX_grid_85_90_95'),
        ('E02', 'E02_ask_grid_90_95', 'Ask on 5c grid (0.90/0.95)', 'PX_grid_90_95'),
        ('E03', 'E03_ask_eq90', 'Ask exactly 0.90', 'PX_eq_90'),
        ('E04', 'E04_ask_offgrid_88_94', 'Off-grid ask 0.88-0.94 (not 0.90)', 'PX_offgrid_88_94'),
        ('E05', 'E05_spread_grid_90_95', 'Spread & ask on grid 0.90/0.95', 'PX_spread_grid_90_95'),
        ('E06', 'E06_total_grid_90_95', 'Total & ask on grid 0.90/0.95', 'PX_total_grid_90_95'),
        ('E07', 'E07_total_ask_eq95', 'Total & ask exactly 0.95', 'PX_total_eq_95'),
        ('E08', 'E08_spread_ask_eq95', 'Spread & ask exactly 0.95', 'PX_spread_eq_95'),
    ]:
        add(vid, 'E_round_ask_grid', 'U1', rule, key,
            'NEW: round-number ask granularity (5c grid vs off-grid); prior GB200-022 tested ask 0.94-0.95 band and exact 0.95/0.85, not the grid vs off-grid contrast.',
            hold_key=hk, hold_note='holdout proxy = U2 holdout real ticket price grid')

    # --- U1 Family F: timing x width ---
    for vid, key, rule in [
        ('F01', 'F01_wide_early_gt120', 'Wide >=6c & quote >120m'),
        ('F02', 'F02_wide_lead_30_120', 'Wide >=6c & quote 30-120m'),
        ('F03', 'F03_wide_late_le30', 'Wide >=6c & quote <=30m'),
        ('F04', 'F04_tight_early_gt120', 'Tight <=2c & quote >120m'),
        ('F05', 'F05_tight_late_le30', 'Tight <=2c & quote <=30m'),
    ]:
        add(vid, 'F_timing_width', 'U1', rule, key,
            'NEW: timing x quote-width interactions; prior 017-R1 tested wide & <=60m and timing alone, not early-tight / late-tight / 30-120 wide combos.',
            hold_key=None, hold_note='no holdout bid/ask width (INCONCLUSIVE if qualified)')

    # --- U2 Family G ---
    for vid, key, rule in [
        ('G01', 'G01_ticket_size_ge20', 'Ticket size >=20 legs'),
        ('G02', 'G02_ticket_size_10_19', 'Ticket size 10-19 legs'),
        ('G03', 'G03_ticket_size_lt10', 'Ticket size <10 legs'),
        ('G04', 'G04_ticket_multisport', 'Ticket includes multiple sports'),
        ('G05', 'G05_ticket_singlesport', 'Ticket is single-sport'),
        ('G06', 'G06_ticket_cbb_ge2', 'Ticket has >=2 NCAAB legs'),
        ('G07', 'G07_ticket_cbb_eq1', 'Ticket has 1 NCAAB leg'),
        ('G08', 'G08_spread_ge2lines', 'Spread leg & game has >=2 spread lines in extract'),
        ('G09', 'G09_spread_1line', 'Spread leg & game has 1 spread line in extract'),
        ('G10', 'G10_total_ge2lines', 'Total leg & game has >=2 total lines in extract'),
        ('G11', 'G11_total_1line', 'Total leg & game has 1 total line in extract'),
        ('G12', 'G12_price_grid_85_90_95', 'Price on 5c grid (0.85/0.90/0.95)'),
        ('G13', 'G13_price_offgrid', 'Price off 5c grid'),
        ('G14', 'G14_price_eq90', 'Price exactly 0.90'),
        ('G15', 'G15_price_eq95', 'Price exactly 0.95'),
    ]:
        add(vid, 'G_u2_structure', 'U2', rule, key,
            'NEW: U2 ticket structure (ticket size / cross-sport / NCAAB leg count), alt-line depth, or exact price grid; prior 022 used n_tickets and bands only, prior 019 tested ticket shapes.',
            hold_key=key, hold_note='direct U2 holdout (line-depth holds are sparse-extract proxy)')

    # --- FS supporting Family H ---
    for vid, key, rule in [
        ('H01', 'H01_low_tempo', 'FS ML YES band & low tempo (Q1)'),
        ('H02', 'H02_high_tempo', 'FS ML YES band & high tempo (Q3)'),
        ('H03', 'H03_low_pred_tempo', 'FS ML YES band & low predicted tempo (Q1)'),
        ('H04', 'H04_high_pred_tempo', 'FS ML YES band & high predicted tempo (Q3)'),
        ('H05', 'H05_nonconf_low_tempo', 'FS ML YES band & non-conf & low tempo'),
        ('H06', 'H06_conf_low_tempo', 'FS ML YES band & in-conf & low tempo'),
        ('H07', 'H07_neutral_low_tempo', 'FS ML YES band & neutral & low tempo'),
        ('H08', 'H08_nonneutral_high_tempo', 'FS ML YES band & non-neutral & high tempo'),
        ('H09', 'H09_nonconf_high_tempo', 'FS ML YES band & non-conf & high tempo'),
    ]:
        add(vid, 'H_fs_tempo', 'FS', rule, key,
            'NEW supporting-only check: tempo quartiles (small-conference/low-scoring proxy) and tempo x conference/neutral; prior 022 tested conference/neutral directly.',
            hold_key=None, hold_note='real-vig book contract supporting only; no 2026-12-28+ book rows')
    return V


# Holdout proxy map for U1 E rules -> U2 holdout mask keys
U1_E_HOLD_KEY = {
    'E01_ask_grid_85_90_95': 'PX_grid_85_90_95',
    'E02_ask_grid_90_95': 'PX_grid_90_95',
    'E03_ask_eq90': 'PX_eq_90',
    'E04_ask_offgrid_88_94': 'PX_offgrid_88_94',
    'E05_spread_grid_90_95': 'PX_spread_grid_90_95',
    'E06_total_grid_90_95': 'PX_total_grid_90_95',
    'E07_total_ask_eq95': 'PX_total_eq_95',
    'E08_spread_ask_eq95': 'PX_spread_eq_95',
}
