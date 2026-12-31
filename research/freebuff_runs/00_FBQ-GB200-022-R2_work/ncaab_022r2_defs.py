"""GB200-022-R2 NCAAB F_submarkets refill pass 2: loaders and NEW predicate definitions.

Research only. Read-only derived extracts. No DB access, no bets.
Universes (NCAAB / cbb only, never pooled):
  U1 = kalshi_legs_85_95.csv.gz NCAAB real Kalshi pregame quotes (17,478 legs, no holdout rows)
  U2 = real_distinct_legs.parquet cbb, price 0.80-0.95 (discovery is_holdout==0; holdout is_holdout==1)
  U3 = ncaab/oos_priced_legs.parquet (discovery Dec 1-16) + ncaab/holdout_priced_legs.parquet (holdout Dec 28-29), ask 0.80-0.95
  FS = fs_parlay_legs.parquet NCAAB ML YES 0.80-0.95 (real-vig book_game_contract; supporting only)

R1 (00_FBQ-GB200-022-R1) variants are NOT repeated; every variant has a novelty note.
"""
import re
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
INP = ROOT / 'research/gb200_zero_miss/inputs'
NCAAB = ROOT / 'research/gb200_zero_miss/ncaab'
OUT = ROOT / 'research/freebuff_runs/00_FBQ-GB200-022-R2_work'

BAND_LO = 0.80
BAND_HI = 0.95


def parse_line(ticker):
    if pd.isna(ticker):
        return np.nan
    tail = str(ticker).rsplit('-', 1)[-1]
    m = re.search(r'(\d+(?:\.\d+)?)$', tail)
    return float(m.group(1)) if m else np.nan


# ---------------------------------------------------------------------------
# U1 load + NEW features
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
    u['askc'] = np.rint(u['ask'] * 100).astype(int)
    u['grid_ask'] = u['askc'].isin([85, 90, 95])
    u['cluster_game'] = u['gd']
    u['cluster_date'] = u['date_s']

    # NEW feature 1: sibling alt-line ladder residual (within game x family x side, >=3 quoted lines)
    resid = np.full(len(u), np.nan)
    ul = u.dropna(subset=['line'])
    for (gd, fam, side), g in ul.groupby(['gd', 'fam', 'side_l']):
        if g['line'].nunique() >= 3 and len(g) >= 3 and g['line'].std() > 0:
            x = g['line'].values.astype(float)
            y = g['ask'].values.astype(float)
            b, a = np.polyfit(x, y, 1)
            resid[g.index] = y - (a + b * x)
    u['resid'] = resid
    u['ladder_rich'] = u['resid'].notna()

    # NEW feature 2: cross-market favorite strength = max ML ask in the same game (if any ML leg quoted)
    mlmax = u[u['fam'] == 'ML'].groupby('gd')['ask'].max()
    u['gmlmax'] = u['gd'].map(mlmax)

    # NEW feature 3: snapshot clock granularity / exact round clock flags
    u['q_exact60'] = np.isclose(u['q'], 60.0)
    u['q_exact30'] = np.isclose(u['q'], 30.0)
    u['q_exact120'] = np.isclose(u['q'], 120.0)
    u['q_mult30'] = np.isclose(u['q'] % 30.0, 0.0)
    return u


def u1_masks(u):
    fam, side = u['fam'], u['side_l']
    sp, tot, ml = fam.eq('Spread'), fam.eq('Total'), fam.eq('ML')
    ln = u['line']
    r = u['resid']
    gm = u['gmlmax']
    m = {}
    # Family B: sibling ladder residual (NEW)
    m['B01_resid_le_neg02'] = r <= -0.02
    m['B02_resid_le_neg01'] = r <= -0.01
    m['B03_resid_ge_pos01'] = r >= 0.01
    m['B04_resid_ge_pos02'] = r >= 0.02
    m['B05_ladder_rich'] = u['ladder_rich']
    # Family C: cross-market favorite strength + extreme obscure lines (NEW thresholds/feature)
    m['C01_spread_mlmax_ge90'] = sp & (gm >= 0.90)
    m['C02_spread_no_mlmax_ge90'] = sp & ~(gm >= 0.90)
    m['C03_total_mlmax_ge90'] = tot & (gm >= 0.90)
    m['C04_ml_leg_mlmax_ge90'] = ml & (gm >= 0.90)
    m['C05_spread_line_ge25'] = sp & (ln >= 25)
    m['C06_spread_line_le3'] = sp & (ln <= 3)
    m['C07_total_line_ge160'] = tot & (ln >= 160)
    m['C08_total_line_le120'] = tot & (ln <= 120)
    # Family D: snapshot clock artifact (NEW)
    m['D01_quote_exact60'] = u['q_exact60']
    m['D02_quote_exact30'] = u['q_exact30']
    m['D03_quote_exact120'] = u['q_exact120']
    m['D04_quote_mult30'] = u['q_mult30']
    return {k: np.asarray(v, dtype=bool) for k, v in m.items()}


# ---------------------------------------------------------------------------
# U2 load + NEW masks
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
    r['pricec'] = np.rint(r['price'] * 100).astype(int)
    r['cluster_game'] = r['game_key'].astype(str)
    r['cluster_date'] = r['date_s']
    return r


def u2_masks(r):
    fam = r['mtype2_l']
    sp_any = r['spread_any']
    alt = fam.eq('alt_spread')
    tot = fam.eq('total')
    sp = fam.eq('spread')
    side = r['side_l']
    m = {}
    # Family F: model/calibration gaps on U2 (NEW on U2; R1 did not use model_p/cal_p)
    calgap = r['cal_p'].astype(float) - r['price'].astype(float)
    rawgap = r['model_p'].astype(float) - r['price'].astype(float)
    m['F01_cal_gap_ge0'] = calgap >= 0
    m['F02_cal_gap_le_neg03'] = calgap <= -0.03
    m['F03_raw_gap_ge0'] = rawgap >= 0
    m['F04_raw_gap_le_neg03'] = rawgap <= -0.03
    m['F05_live_true'] = r['live'].eq(True)
    m['F06_altspread_side_no'] = alt & side.eq('no')
    m['F07_total_side_no'] = tot & side.eq('no')
    m['F08_spread_side_no'] = sp & side.eq('no')
    m['F09_spread_any_side_no'] = sp_any & side.eq('no')
    return {k: np.asarray(v.fillna(False), dtype=bool) for k, v in m.items()}


# ---------------------------------------------------------------------------
# U3 load + NEW masks and holdout proxy masks
# ---------------------------------------------------------------------------
def load_u3(holdout):
    if holdout:
        df = pd.read_parquet(NCAAB / 'holdout_priced_legs.parquet')
    else:
        df = pd.read_parquet(NCAAB / 'oos_priced_legs.parquet')
    raw = df.copy()
    df = df[(df['ask'] >= BAND_LO - 1e-9) & (df['ask'] <= BAND_HI + 1e-9)].copy().reset_index(drop=True)
    df['kind'] = df['kind'].astype(str).str.upper()
    df['side_u'] = df['side'].astype(str).str.upper()
    df['ask'] = df['ask'].astype(float)
    df['hit'] = df['y'].astype(int)
    df['line'] = df['line'].astype(float)
    df['line_abs'] = df['line'].abs()
    df['date_s'] = df['gd'].astype(str)
    df['askc'] = np.rint(df['ask'] * 100).astype(int)
    df['grid_ask'] = df['askc'].isin([85, 90, 95])
    df['cluster_game'] = df['gid'].astype(str)
    df['cluster_date'] = df['date_s']
    df['min_games'] = df['min_games'].astype(float) if 'min_games' in df.columns else np.nan
    # full-universe game-level GAME (moneyline) max ask, computed BEFORE band filter
    raw['kind'] = raw['kind'].astype(str).str.upper()
    raw['gid_s'] = raw['gid'].astype(str)
    gmax = raw[raw['kind'] == 'GAME'].groupby('gid_s')['ask'].max()
    df['gmlmax'] = df['gid'].astype(str).map(gmax)
    return df


def u3_masks(d):
    kind, side = d['kind'], d['side_u']
    K = kind.eq
    sp, tot, gm = K('SPREAD'), K('TOTAL'), K('GAME')
    ln = d['line_abs']
    ask = d['ask']
    team = d['team'].astype(str).str.lower()
    m = {}
    # Family E: NEW U3 sub-market variants (not in 017-R2's 53 U3 tests)
    m['E01_sp_ge15_ask8590'] = sp & (ln >= 15) & (ask >= 0.85 - 1e-9) & (ask < 0.90 - 1e-9)
    m['E02_tot_ge150_ask8590'] = tot & (ln >= 150) & (ask >= 0.85 - 1e-9) & (ask < 0.90 - 1e-9)
    m['E03_sp_8_14_ask9095'] = sp & (ln >= 8) & (ln <= 14) & (ask >= 0.90 - 1e-9) & (ask <= 0.95 + 1e-9)
    m['E04_tot_141_155_ask9095'] = tot & (ln >= 141) & (ln <= 155) & (ask >= 0.90 - 1e-9) & (ask <= 0.95 + 1e-9)
    m['E05_tot_side_no_ge150'] = tot & side.eq('NO') & (ln >= 150)
    m['E06_sp_side_no_ge15'] = sp & side.eq('NO') & (ln >= 15)
    m['E07_home_side_no'] = (~tot) & team.eq('home') & side.eq('NO')
    m['E08_home_side_yes'] = (~tot) & team.eq('home') & side.eq('YES')
    m['E09_sp_le7_side_yes'] = sp & (ln <= 7) & side.eq('YES')
    m['E10_tot_side_no_ask9095'] = tot & side.eq('NO') & (ask >= 0.90 - 1e-9) & (ask <= 0.95 + 1e-9)
    return {k: np.asarray(v, dtype=bool) for k, v in m.items()}


def u3_proxy_masks(d):
    """Masks on U3 (discovery/holdout) used to score U1 rules that map on kind/side/ask/line."""
    kind, side = d['kind'], d['side_u']
    K = kind.eq
    sp, tot, gm = K('SPREAD'), K('TOTAL'), K('GAME')
    ln = d['line_abs']
    ask = d['ask']
    m = {}
    m['PX_sp_mlmax90'] = sp & (d['gmlmax'] >= 0.90)
    m['PX_sp_no_mlmax90'] = sp & ~(d['gmlmax'] >= 0.90)
    m['PX_tot_mlmax90'] = tot & (d['gmlmax'] >= 0.90)
    m['PX_mlmax90'] = gm & (d['gmlmax'] >= 0.90)
    m['PX_sp_ge25'] = sp & (ln >= 25)
    m['PX_sp_le3'] = sp & (ln <= 3)
    m['PX_tot_ge160'] = tot & (ln >= 160)
    m['PX_tot_le120'] = tot & (ln <= 120)
    return {k: np.asarray(v, dtype=bool) for k, v in m.items()}


# ---------------------------------------------------------------------------
# FS load + NEW masks (supporting only, real-vig book_game_contract)
# ---------------------------------------------------------------------------
def load_fs():
    cols = ['sport', 'season', 'date', 'gid', 'market', 'side', 'ask', 'fair', 'hit',
            'price_source', 'f_is_conf', 'f_neutral', 'f_early', 'f_tempo', 'f_pred_tempo',
            'f_min_games', 'f_home_cont', 'f_away_cont']
    f = pd.read_parquet(INP / 'fs_parlay_legs.parquet', columns=cols)
    fn = f[f['sport'] == 'NCAAB'].copy()
    fn['date_dt'] = pd.to_datetime(fn['date'])
    fn['date_s'] = fn['date_dt'].dt.strftime('%Y-%m-%d')
    fn['ask'] = fn['ask'].astype(float)
    fn['fair'] = fn['fair'].astype(float)
    fn['hit'] = fn['hit'].astype(int)
    fn['cluster_game'] = fn['gid'].astype(str)
    fn['cluster_date'] = fn['date_s']
    b = fn[(fn['side'] == 'YES') & (fn['market'] == 'moneyline') &
           (fn['ask'] >= BAND_LO - 1e-9) & (fn['ask'] <= BAND_HI + 1e-9)].copy().reset_index(drop=True)
    tq75 = b['f_tempo'].quantile(0.75)
    tq25 = b['f_tempo'].quantile(0.25)
    b['tempo_hi'] = b['f_tempo'] >= tq75
    b['tempo_lo'] = b['f_tempo'] <= tq25
    return b


def fs_masks(b):
    early = b['f_early'].eq(1.0)
    conf = b['f_is_conf'].eq(1.0)
    mg = b['f_min_games']
    hc, ac = b['f_home_cont'], b['f_away_cont']
    m = {
        'G01_early_line': early,
        'G02_early_home_cont_lo': early & (hc <= 0.2),
        'G03_early_away_cont_hi': early & (ac >= 0.5),
        'G04_mingames_6_9': (mg >= 6) & (mg <= 9),
        'G05_mingames_10_14': (mg >= 10) & (mg <= 14),
        'G06_home_cont_mid': (hc > 0.2) & (hc < 0.5),
        'G07_away_cont_mid': (ac > 0.2) & (ac < 0.5),
        'G08_early_home_cont_hi': early & (hc >= 0.5),
        'G09_early_tempo_lo': early & b['tempo_lo'],
        'G10_early_tempo_hi': early & b['tempo_hi'],
    }
    return {k: np.asarray(v.fillna(False), dtype=bool) for k, v in m.items()}


# ---------------------------------------------------------------------------
# Variant registry (45 NEW filter variants)
# ---------------------------------------------------------------------------
def build_variants():
    V = []

    def add(vid, family, universe, rule, key, novelty, metric='ask', hold_key=None,
            hold_note='', phase_split=False):
        V.append(dict(variant_id=vid, family=family, universe=universe, rule=rule,
                      mask_key=key, novelty=novelty, metric=metric,
                      hold_key=hold_key, hold_note=hold_note, phase_split=phase_split))

    # U1 Family B: sibling alt-line ladder residual (NEW feature)
    for vid, key, rule in [
        ('B01', 'B01_resid_le_neg02', 'Alt-line ladder residual <= -2c (cheap vs sibling lines)'),
        ('B02', 'B02_resid_le_neg01', 'Alt-line ladder residual <= -1c'),
        ('B03', 'B03_resid_ge_pos01', 'Alt-line ladder residual >= +1c (expensive vs sibling lines)'),
        ('B04', 'B04_resid_ge_pos02', 'Alt-line ladder residual >= +2c'),
        ('B05', 'B05_ladder_rich', 'Leg in game x family x side with >=3 quoted lines (ladder-rich)'),
    ]:
        add(vid, 'B_ladder_resid', 'U1', rule, key,
            'NEW: relative pricing within same game x family x side alt-line ladder (OLS ask~line residual); not tested in R1/017/019.',
            hold_key=None, hold_note='no holdout sibling-line ladder field (INCONCLUSIVE if qualified)')

    # U1 Family C: cross-market favorite strength + extreme obscure lines
    for vid, key, rule, hk in [
        ('C01', 'C01_spread_mlmax_ge90', 'Spread & game has ML quote >= 0.90 (heavy fav)', 'PX_sp_mlmax90'),
        ('C02', 'C02_spread_no_mlmax_ge90', 'Spread & game has no ML quote >= 0.90', 'PX_sp_no_mlmax90'),
        ('C03', 'C03_total_mlmax_ge90', 'Total & game has ML quote >= 0.90 (heavy fav)', 'PX_tot_mlmax90'),
        ('C04', 'C04_ml_leg_mlmax_ge90', 'ML leg in game with ML ask >= 0.90 (heavy fav)', 'PX_mlmax90'),
        ('C05', 'C05_spread_line_ge25', 'Spread line >= 25', 'PX_sp_ge25'),
        ('C06', 'C06_spread_line_le3', 'Spread line <= 3', 'PX_sp_le3'),
        ('C07', 'C07_total_line_ge160', 'Total line >= 160', 'PX_tot_ge160'),
        ('C08', 'C08_total_line_le120', 'Total line <= 120', 'PX_tot_le120'),
    ]:
        add(vid, 'C_cross_market_extreme', 'U1', rule, key,
            'NEW: cross-market favorite strength (max ML ask in game) or extreme line thresholds (spread>=25/<=3, total>=160/<=120) beyond R1/017 bins.',
            hold_key=hk, hold_note='U3 holdout proxy (kind x line x side / game ML max)')

    # U1 Family D: snapshot clock artifact
    for vid, key, rule in [
        ('D01', 'D01_quote_exact60', 'Quote exactly 60m before start'),
        ('D02', 'D02_quote_exact30', 'Quote exactly 30m before start'),
        ('D03', 'D03_quote_exact120', 'Quote exactly 120m before start'),
        ('D04', 'D04_quote_mult30', 'Quote at exact multiple of 30m'),
    ]:
        add(vid, 'D_snapshot_clock', 'U1', rule, key,
            'NEW: snapshot clock-roundness artifact (exact 30/60/120m and multiple-of-30 flags), not identical to R1/017 timing windows.',
            hold_key=None, hold_note='no holdout quote-time field (INCONCLUSIVE if qualified)')

    # U3 Family E (new U3 use in this lane; not in 017-R2 53 U3 tests)
    for vid, key, rule in [
        ('E01', 'E01_sp_ge15_ask8590', 'Spread line >=15 & ask 0.85-0.90'),
        ('E02', 'E02_tot_ge150_ask8590', 'Total line >=150 & ask 0.85-0.90'),
        ('E03', 'E03_sp_8_14_ask9095', 'Spread line 8-14 & ask 0.90-0.95'),
        ('E04', 'E04_tot_141_155_ask9095', 'Total line 141-155 & ask 0.90-0.95'),
        ('E05', 'E05_tot_side_no_ge150', 'Total side NO & line >=150'),
        ('E06', 'E06_sp_side_no_ge15', 'Spread side NO & line >=15'),
        ('E07', 'E07_home_side_no', 'Non-total leg on home team & side NO'),
        ('E08', 'E08_home_side_yes', 'Non-total leg on home team & side YES'),
        ('E09', 'E09_sp_le7_side_yes', 'Spread line <=7 & side YES'),
        ('E10', 'E10_tot_side_no_ask9095', 'Total side NO & ask 0.90-0.95'),
    ]:
        add(vid, 'E_u3_new', 'U3', rule, key,
            'NEW U3 sub-market interaction (line magnitude x ask band, line x side, home/away x side); none of these 10 cells is in 017-R2 U3 list or R1.',
            hold_key=key, hold_note='direct U3 holdout (Dec 28-29, multi-date)')

    # U2 Family F (new on U2)
    for vid, key, rule in [
        ('F01', 'F01_cal_gap_ge0', 'U2 cal_p - price >= 0'),
        ('F02', 'F02_cal_gap_le_neg03', 'U2 cal_p - price <= -0.03'),
        ('F03', 'F03_raw_gap_ge0', 'U2 model_p - price >= 0'),
        ('F04', 'F04_raw_gap_le_neg03', 'U2 model_p - price <= -0.03'),
        ('F05', 'F05_live_true', 'U2 live leg (in-game quote)'),
        ('F06', 'F06_altspread_side_no', 'U2 alt_spread & side NO'),
        ('F07', 'F07_total_side_no', 'U2 total & side NO'),
        ('F08', 'F08_spread_side_no', 'U2 spread & side NO'),
        ('F09', 'F09_spread_any_side_no', 'U2 spread/alt_spread & side NO'),
    ]:
        add(vid, 'F_u2_new', 'U2', rule, key,
            'NEW on U2: model/calibration gap thresholds, live flag, and family x side NO cells (R1 U2 used ticket structure/line depth/price grid only).',
            hold_key=key,
            hold_note='direct U2 holdout where field exists; model/cal/live fields are null/absent on U2 holdout -> INCONCLUSIVE if qualified')

    # FS Family G (supporting only)
    for vid, key, rule in [
        ('G01', 'G01_early_line', 'FS ML YES band & early line flag (f_early=1)'),
        ('G02', 'G02_early_home_cont_lo', 'FS ML YES band & early line & home continuity <=0.2'),
        ('G03', 'G03_early_away_cont_hi', 'FS ML YES band & early line & away continuity >=0.5'),
        ('G04', 'G04_mingames_6_9', 'FS ML YES band & team min_games 6-9'),
        ('G05', 'G05_mingames_10_14', 'FS ML YES band & team min_games 10-14'),
        ('G06', 'G06_home_cont_mid', 'FS ML YES band & home continuity 0.2-0.5'),
        ('G07', 'G07_away_cont_mid', 'FS ML YES band & away continuity 0.2-0.5'),
        ('G08', 'G08_early_home_cont_hi', 'FS ML YES band & early line & home continuity >=0.5'),
        ('G09', 'G09_early_tempo_lo', 'FS ML YES band & early line & low tempo (Q1)'),
        ('G10', 'G10_early_tempo_hi', 'FS ML YES band & early line & high tempo (Q4)'),
    ]:
        add(vid, 'G_fs_new', 'FS', rule, key,
            'NEW supporting-only: early-line vs closing-line flag (f_early), middle min_games/continuity bins, and early-line interactions; R1 used tempo only and 017 used other FS slices.',
            hold_key=None, hold_note='real-vig book contract supporting only; no holdout rows')
    return V


# U1 rule -> U3 proxy mask key
U1_HOLD_PROXY = {
    'C01_spread_mlmax_ge90': 'PX_sp_mlmax90',
    'C02_spread_no_mlmax_ge90': 'PX_sp_no_mlmax90',
    'C03_total_mlmax_ge90': 'PX_tot_mlmax90',
    'C04_ml_leg_mlmax_ge90': 'PX_mlmax90',
    'C05_spread_line_ge25': 'PX_sp_ge25',
    'C06_spread_line_le3': 'PX_sp_le3',
    'C07_total_line_ge160': 'PX_tot_ge160',
    'C08_total_line_le120': 'PX_tot_le120',
}

# R1 CONFIRMED E rules (frozen in R1) for red-team diagnostics
R1_E_RULES = {
    'E01': lambda u: u['grid_ask'],
    'E02': lambda u: np.rint(u['ask'] * 100).astype(int).isin([90, 95]),
    'E03': lambda u: np.rint(u['ask'] * 100).astype(int) == 90,
    'E05': lambda u: u['fam'].eq('Spread') & np.rint(u['ask'] * 100).astype(int).isin([90, 95]),
    'E06': lambda u: u['fam'].eq('Total') & np.rint(u['ask'] * 100).astype(int).isin([90, 95]),
}
