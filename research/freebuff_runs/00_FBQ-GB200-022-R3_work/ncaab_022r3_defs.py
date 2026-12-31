"""GB200-022-R3 NCAAB F_submarkets refill pass 3: loaders and NEW predicate definitions.

Research only. Read-only derived extracts. No DB access, no bets.
Universes (NCAAB / cbb only, never pooled):
  U1 = kalshi_legs_85_95.csv.gz NCAAB real Kalshi pregame quotes (17,478 legs, no holdout rows)
  U2 = real_distinct_legs.parquet cbb, price 0.80-0.95 (discovery is_holdout==0; holdout is_holdout==1)
  U3 = ncaab/oos_priced_legs.parquet (discovery Dec 1-16) + ncaab/holdout_priced_legs.parquet (holdout Dec 28-29), ask 0.80-0.95
  FS = fs_parlay_legs.parquet NCAAB ML YES 0.80-0.95 (real-vig book_game_contract; supporting only)

R0/R1/R2 (GB200-022) variants are NOT repeated; every variant has a novelty note.
This pass also red-teams R2's two CONFIRMED (AVOID) rules C02 and C05 against mid/bid
and width/ask-matched strata.
"""
import re
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
INP = ROOT / 'research/gb200_zero_miss/inputs'
NCAAB = ROOT / 'research/gb200_zero_miss/ncaab'
OUT = ROOT / 'research/freebuff_runs/00_FBQ-GB200-022-R3_work'

BAND_LO = 0.80
BAND_HI = 0.95


def parse_line(ticker):
    if pd.isna(ticker):
        return np.nan
    tail = str(ticker).rsplit('-', 1)[-1]
    m = re.search(r'(\d+(?:\.\d+)?)$', tail)
    return float(m.group(1)) if m else np.nan


# ---------------------------------------------------------------------------
# U1 load + NEW features (liquidity/depth, timing bins, cross-line, price point)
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
    u['wc'] = np.rint((u['ask'] - u['bid']) * 100).astype(int)
    u['w'] = (u['ask'] - u['bid']).round(4)
    u['mid'] = (u['ask'] + u['bid']) / 2.0
    u['hit'] = u['outcome_hit'].astype(int)
    u['q'] = u['quote_minutes_before_start'].astype(float)
    u['line'] = [parse_line(t) for t in u['kalshi_ticker']]
    u['askc'] = np.rint(u['ask'] * 100).astype(int)
    u['grid_ask'] = u['askc'].isin([85, 90, 95])
    u['cluster_game'] = u['gd']
    u['cluster_date'] = u['date_s']

    # NEW feature: game leg depth, slate size, ML-leg coverage
    gc = u.groupby('gd').size()
    u['game_legs'] = u['gd'].map(gc).astype(int)
    sc = u.groupby('date_s')['gd'].nunique()
    u['slate_games'] = u['date_s'].map(sc).astype(int)
    ml = u[u['fam'] == 'ML']
    mlc = ml.groupby('gd')['kalshi_ticker'].nunique()
    u['ml_legs'] = u['gd'].map(mlc).fillna(0).astype(int)

    # NEW feature: line span within game x family; game total line; game max spread line
    ul = u.dropna(subset=['line'])
    span = ul.groupby(['gd', 'fam'])['line'].agg(lambda x: x.max() - x.min())
    u['line_span'] = [span.get((gd, f), np.nan) for gd, f in zip(u['gd'], u['fam'])]
    gtot = ul[ul['fam'] == 'Total'].groupby('gd')['line'].median()
    gspmax = ul[ul['fam'] == 'Spread'].groupby('gd')['line'].max()
    u['gtot'] = u['gd'].map(gtot)
    u['gspmax'] = u['gd'].map(gspmax)

    # prior R2 features reused only for red-team diagnostics (not as new variants)
    mlmax = u[u['fam'] == 'ML'].groupby('gd')['ask'].max()
    u['gmlmax'] = u['gd'].map(mlmax)
    return u


def u1_masks(u):
    fam, side = u['fam'], u['side_l']
    sp, tot, ml = fam.eq('Spread'), fam.eq('Total'), fam.eq('ML')
    ln, q = u['line'], u['q']
    gl, sg, mll = u['game_legs'], u['slate_games'], u['ml_legs']
    m = {}
    # Family L: low-liquidity / depth / coverage (NEW thresholds & features)
    m['L01_game_le2'] = gl <= 2
    m['L02_game_3_5'] = (gl >= 3) & (gl <= 5)
    m['L03_game_ge11'] = gl >= 11
    m['L04_slate_le5'] = sg <= 5
    m['L05_slate_6_10'] = (sg >= 6) & (sg <= 10)
    m['L06_slate_11_19'] = (sg >= 11) & (sg <= 19)
    m['L07_spread_ml1'] = sp & (mll == 1)
    m['L08_total_ml1'] = tot & (mll == 1)
    m['L09_spread_ml2'] = sp & (mll == 2)
    m['L10_total_ml2'] = tot & (mll == 2)
    m['L11_ml_ml1'] = ml & (mll == 1)
    # Family L2: spread alt-line span
    m['L12_spread_span_ge8'] = sp & (u['line_span'] >= 8)
    m['L13_spread_span_ge12'] = sp & (u['line_span'] >= 12)
    m['L14_spread_span_le3'] = sp & (u['line_span'] <= 3)
    # Family M: NEW timing bins (60-120m, 240-720m, 720-1440m)
    m['M01_q_60_120'] = (q >= 60) & (q <= 120)
    m['M02_q_240_720'] = (q >= 240) & (q < 720)
    m['M03_q_720_1440'] = (q >= 720) & (q <= 1440)
    # Family N: NEW cross-market line interactions
    m['N01_spread_gtot_ge150'] = sp & (u['gtot'] >= 150)
    m['N02_spread_gtot_le130'] = sp & (u['gtot'] <= 130)
    m['N03_total_gspmax_ge15'] = tot & (u['gspmax'] >= 15)
    m['N04_total_gspmax_le7'] = tot & (u['gspmax'] <= 7)
    # Family P: NEW price point
    m['P01_ask_exact85'] = u['askc'] == 85
    return {k: np.asarray(v.fillna(False), dtype=bool) for k, v in m.items()}


def u1_diag_masks(u):
    sp = u['fam'].eq('Spread')
    return {
        'C02_spread_no_mlmax_ge90': np.asarray(sp & ~(u['gmlmax'] >= 0.90), bool),
        'C01_spread_mlmax_ge90': np.asarray(sp & (u['gmlmax'] >= 0.90), bool),
        'C05_spread_line_ge25': np.asarray(sp & (u['line'] >= 25), bool),
        'C05comp_spread_line_15_24': np.asarray(sp & (u['line'] >= 15) & (u['line'] < 25), bool),
        'early_q_ge720': np.asarray(u['q'] >= 720, bool),
        'late_q_le30': np.asarray(u['q'] <= 30, bool),
    }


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
    r['pricec'] = np.rint(r['price'] * 100).astype(int)
    r['cluster_game'] = r['game_key'].astype(str)
    r['cluster_date'] = r['date_s']
    return r


def u2_masks(r):
    fam = r['mtype2_l']
    alt = fam.eq('alt_spread')
    tot = fam.eq('total')
    sp = fam.eq('spread')
    ml = fam.eq('moneyline')
    side = r['side_l']
    price = r['price'].astype(float)
    cal = r['cal_p'].astype(float)
    mod = r['model_p'].astype(float)
    calmod = cal - mod
    nt = r['n_tickets']
    m = {}
    # Family R: NEW U2 slices (side YES by market, cal-model shift, mid ticket count, alt spread low price)
    m['R01_total_side_yes'] = tot & side.eq('yes')
    m['R02_altspread_side_yes'] = alt & side.eq('yes')
    m['R03_moneyline_side_yes'] = ml & side.eq('yes')
    m['R04_price_lt90_side_yes'] = (price < 0.90 - 1e-9) & side.eq('yes')
    m['R05_cal_minus_model_ge0'] = calmod >= 0
    m['R06_cal_minus_model_le_neg02'] = calmod <= -0.02
    m['R07_ntickets_2_5'] = (nt >= 2) & (nt <= 5)
    m['R08_altspread_price_80_90'] = alt & (price >= 0.80 - 1e-9) & (price < 0.90 - 1e-9)
    return {k: np.asarray(v.fillna(False), dtype=bool) for k, v in m.items()}


# ---------------------------------------------------------------------------
# U3 load + NEW masks / NEW U1 holdout proxy masks
# ---------------------------------------------------------------------------
def _load_u3_raw(holdout):
    if holdout:
        return pd.read_parquet(NCAAB / 'holdout_priced_legs.parquet')
    return pd.read_parquet(NCAAB / 'oos_priced_legs.parquet')


def load_u3(holdout):
    raw = _load_u3_raw(holdout).copy()
    raw['kind'] = raw['kind'].astype(str).str.upper()
    raw['gid_s'] = raw['gid'].astype(str)
    # full-universe game features (computed BEFORE band filter)
    gmax = raw[raw['kind'] == 'GAME'].groupby('gid_s')['ask'].max()
    hasgame = raw.groupby('gid_s')['kind'].apply(lambda s: bool((s == 'GAME').any()))
    gtot = raw[raw['kind'] == 'TOTAL'].groupby('gid_s')['line'].median()
    gspmax = raw[raw['kind'] == 'SPREAD'].groupby('gid_s')['line'].max()
    spspan = raw[raw['kind'] == 'SPREAD'].groupby('gid_s')['line'].agg(lambda x: x.max() - x.min())

    df = raw[(raw['ask'] >= BAND_LO - 1e-9) & (raw['ask'] <= BAND_HI + 1e-9)].copy().reset_index(drop=True)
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
    df['gmlmax'] = df['gid'].astype(str).map(gmax)
    # NEW full-universe coverage / line features
    df['has_game_quote'] = df['gid'].astype(str).map(hasgame).fillna(False).astype(bool)
    df['gtot'] = df['gid'].astype(str).map(gtot)
    df['gspmax'] = df['gid'].astype(str).map(gspmax)
    df['sp_span'] = df['gid'].astype(str).map(spspan)
    # NEW favorite / underdog (model margin sign)
    fav = np.where(df['mm'].astype(float) > 0, 'home',
                   np.where(df['mm'].astype(float) < 0, 'away', ''))
    df['fav_team'] = fav
    team = df['team'].astype(str).str.lower()
    df['team_l'] = team
    df['is_fav'] = (team == df['fav_team']) & team.isin(['home', 'away'])
    df['is_underdog'] = (team != df['fav_team']) & team.isin(['home', 'away'])
    df['ask_80_85'] = (df['ask'] >= 0.80 - 1e-9) & (df['ask'] < 0.85 - 1e-9)
    # p_home exists on discovery only; holdout frame lacks it (consistent with 017-R3)
    df['p_home'] = df['p_home'].astype(float) if 'p_home' in df.columns else np.nan
    return df


def u3_masks(d):
    kind, side = d['kind'], d['side_u']
    sp, tot, gm = kind.eq('SPREAD'), kind.eq('TOTAL'), kind.eq('GAME')
    ln = d['line']
    ask = d['ask']
    team = d['team_l']
    m = {}
    # Family Q: NEW U3 sub-market / coverage / favorite-team / combo slices
    m['Q01_spread_no_fav'] = sp & side.eq('NO') & d['is_fav']
    m['Q02_spread_no_dog'] = sp & side.eq('NO') & d['is_underdog']
    m['Q03_spread_yes_fav'] = sp & side.eq('YES') & d['is_fav']
    m['Q04_spread_home'] = sp & team.eq('home')
    m['Q05_spread_away'] = sp & team.eq('away')
    m['Q06_ml_home'] = gm & team.eq('home')
    m['Q07_ml_away'] = gm & team.eq('away')
    m['Q08_game_missing_ml'] = ~d['has_game_quote']
    m['Q09_spread_ge15_mt_ge150'] = sp & (ln >= 15) & (d['mt'] >= 150)
    m['Q10_spread_ge15_mt_le140'] = sp & (ln >= 15) & (d['mt'] <= 140)
    m['Q11_total_ge150_gspmax_ge15'] = tot & (ln >= 150) & (d['gspmax'] >= 15)
    ph = pd.Series(d['p_home'], index=d.index, dtype=float)
    m['Q12_phome_60_85'] = (ph >= 0.60) & (ph < 0.85)
    m['Q13_phome_15_40'] = (ph >= 0.15) & (ph < 0.40)
    m['Q14_spread_ask_80_85'] = sp & d['ask_80_85']
    m['Q15_total_ask_80_85'] = tot & d['ask_80_85']
    m['Q16_ml_ask_80_85'] = gm & d['ask_80_85']
    return {k: np.asarray(v.fillna(False), dtype=bool) for k, v in m.items()}


def u3_proxy_masks(d):
    """Masks on U3 discovery/holdout to score U1 rules that map on full-universe coverage/lines/ask."""
    kind = d['kind']
    sp, tot = kind.eq('SPREAD'), kind.eq('TOTAL')
    m = {}
    m['PX_ask_exact85'] = d['askc'] == 85
    m['PX_sp_gtot_ge150'] = sp & (d['gtot'] >= 150)
    m['PX_sp_gtot_le130'] = sp & (d['gtot'] <= 130)
    m['PX_tot_gspmax_ge15'] = tot & (d['gspmax'] >= 15)
    m['PX_tot_gspmax_le7'] = tot & (d['gspmax'] <= 7)
    m['PX_sp_span_ge8'] = sp & (d['sp_span'] >= 8)
    m['PX_sp_span_ge12'] = sp & (d['sp_span'] >= 12)
    m['PX_sp_span_le3'] = sp & (d['sp_span'] <= 3)
    return {k: np.asarray(v.fillna(False), dtype=bool) for k, v in m.items()}


# ---------------------------------------------------------------------------
# FS load + NEW masks (supporting only, real-vig book_game_contract)
# ---------------------------------------------------------------------------
def load_fs():
    cols = ['sport', 'season', 'date', 'gid', 'market', 'side', 'ask', 'fair', 'hit',
            'f_early', 'f_min_games', 'f_tempo', 'f_pred_tempo', 'f_neutral', 'f_is_conf',
            'f_home_games', 'f_away_games', 'f_home_cont', 'f_away_cont']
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
    return b


def fs_masks(b):
    mg = b['f_min_games']
    hg, ag = b['f_home_games'], b['f_away_games']
    tempo, ptemp = b['f_tempo'], b['f_pred_tempo']
    hc = b['f_home_cont']
    m = {
        'S01_mingames_15_20': (mg >= 15) & (mg <= 20),
        'S02_mingames_ge21': mg >= 21,
        'S03_home_away_games_diff_ge2': (hg - ag).abs() >= 2,
        'S04_tempo_ge75': tempo >= 75,
        'S05_tempo_le60': tempo <= 60,
        'S06_pred_minus_tempo_gt5': (ptemp - tempo) > 5,
        'S07_pred_minus_tempo_lt_neg5': (ptemp - tempo) < -5,
        'S08_early_neutral': b['f_early'].eq(1.0) & b['f_neutral'].eq(1.0),
        'S09_home_cont_50_70': (hc >= 0.5) & (hc < 0.7),
    }
    return {k: np.asarray(v.fillna(False), dtype=bool) for k, v in m.items()}


# ---------------------------------------------------------------------------
# Variant registry (55 NEW filter variants)
# ---------------------------------------------------------------------------
def build_variants():
    V = []

    def add(vid, family, universe, rule, key, novelty, metric='ask', hold_key=None,
            hold_note=''):
        V.append(dict(variant_id=vid, family=family, universe=universe, rule=rule,
                      mask_key=key, novelty=novelty, metric=metric,
                      hold_key=hold_key, hold_note=hold_note))

    # U1 Family L: low-liquidity / depth / coverage / spread span (NEW)
    u1_L = [
        ('L01', 'L01_game_le2', 'Game has <=2 quoted legs in 85-95c extract', None),
        ('L02', 'L02_game_3_5', 'Game has 3-5 quoted legs in 85-95c extract', None),
        ('L03', 'L03_game_ge11', 'Game has >=11 quoted legs in 85-95c extract', None),
        ('L04', 'L04_slate_le5', 'Date slate has <=5 NCAAB games', None),
        ('L05', 'L05_slate_6_10', 'Date slate has 6-10 NCAAB games', None),
        ('L06', 'L06_slate_11_19', 'Date slate has 11-19 NCAAB games', None),
        ('L07', 'L07_spread_ml1', 'Spread & game has exactly 1 ML-quoted leg', None),
        ('L08', 'L08_total_ml1', 'Total & game has exactly 1 ML-quoted leg', None),
        ('L09', 'L09_spread_ml2', 'Spread & game has 2 ML-quoted legs', None),
        ('L10', 'L10_total_ml2', 'Total & game has 2 ML-quoted legs', None),
        ('L11', 'L11_ml_ml1', 'ML leg & game has exactly 1 ML-quoted leg', None),
        ('L12', 'L12_spread_span_ge8', 'Spread & game spread-line span >=8', 'PX_sp_span_ge8'),
        ('L13', 'L13_spread_span_ge12', 'Spread & game spread-line span >=12', 'PX_sp_span_ge12'),
        ('L14', 'L14_spread_span_le3', 'Spread & game spread-line span <=3', 'PX_sp_span_le3'),
    ]
    for vid, key, rule, hk in u1_L:
        note = ('U3 holdout proxy (full-universe spread line span)' if hk else
                'no holdout field (INCONCLUSIVE if qualified)')
        add(vid, 'L_liquidity_depth', 'U1', rule, key,
            'NEW: game leg depth / slate size / ML-leg coverage / spread alt-line span; '
            '017-R3 tested only game>=15 legs; 022-R1 tested line counts 1/2-3/>=4 and Tickets only in U2.',
            hold_key=hk, hold_note=note)

    # U1 Family M: timing bins (NEW)
    for vid, key, rule in [
        ('M01', 'M01_q_60_120', 'Quote 60-120m before start'),
        ('M02', 'M02_q_240_720', 'Quote 240-720m before start'),
        ('M03', 'M03_q_720_1440', 'Quote 720-1440m before start'),
    ]:
        add(vid, 'M_timing_bins', 'U1', rule, key,
            'NEW: timing bins between/over the prior <=30/30-60/60-120/120-240/>240 boundaries '
            '(017-R2 and 022-R1 did not test 60-120, 240-720, or 720-1440 exact bins).',
            hold_key=None, hold_note='no holdout quote-time field (INCONCLUSIVE if qualified)')

    # U1 Family N: cross-market line interactions (NEW)
    for vid, key, rule, hk in [
        ('N01', 'N01_spread_gtot_ge150', 'Spread & game total line >=150', 'PX_sp_gtot_ge150'),
        ('N02', 'N02_spread_gtot_le130', 'Spread & game total line <=130', 'PX_sp_gtot_le130'),
        ('N03', 'N03_total_gspmax_ge15', 'Total & game max spread line >=15', 'PX_tot_gspmax_ge15'),
        ('N04', 'N04_total_gspmax_le7', 'Total & game max spread line <=7', 'PX_tot_gspmax_le7'),
    ]:
        add(vid, 'N_cross_line', 'U1', rule, key,
            'NEW: cross-market raw-line interaction (spread leg filtered by game total line; '
            'total leg filtered by game max spread line); prior passes tested single-family line bins only.',
            hold_key=hk, hold_note='U3 holdout proxy (full-universe game total/spread lines)')

    # U1 Family P: price point 0.85 (NEW)
    add('P01', 'P_price_point', 'U1', 'Ask exactly 0.85', 'P01_ask_exact85',
        'NEW: exact ask 0.85 price point (017-R2 tested exact 0.86-0.94; 022-R1 tested 5c grid and exact 0.90; 017-R3 tested exact 0.90/0.94/0.95).',
        hold_key='PX_ask_exact85', hold_note='U3 holdout proxy (ask exactly 0.85)')

    # U3 Family Q: NEW U3 sub-market / coverage / favorite-team / combo slices
    for vid, key, rule in [
        ('Q01', 'Q01_spread_no_fav', 'Spread side NO & team is model favorite'),
        ('Q02', 'Q02_spread_no_dog', 'Spread side NO & team is model underdog'),
        ('Q03', 'Q03_spread_yes_fav', 'Spread side YES & team is model favorite'),
        ('Q04', 'Q04_spread_home', 'Spread leg on home team'),
        ('Q05', 'Q05_spread_away', 'Spread leg on away team'),
        ('Q06', 'Q06_ml_home', 'Moneyline leg (GAME) on home team'),
        ('Q07', 'Q07_ml_away', 'Moneyline leg (GAME) on away team'),
        ('Q08', 'Q08_game_missing_ml', 'Leg in game with no GAME (moneyline) quote in full priced universe'),
        ('Q09', 'Q09_spread_ge15_mt_ge150', 'Spread line >=15 & model mean total >=150'),
        ('Q10', 'Q10_spread_ge15_mt_le140', 'Spread line >=15 & model mean total <=140'),
        ('Q11', 'Q11_total_ge150_gspmax_ge15', 'Total leg line >=150 & game max spread line >=15'),
        ('Q12', 'Q12_phome_60_85', 'Model home win prob 0.60-0.85'),
        ('Q13', 'Q13_phome_15_40', 'Model home win prob 0.15-0.40'),
        ('Q14', 'Q14_spread_ask_80_85', 'Spread & ask 0.80-0.85'),
        ('Q15', 'Q15_total_ask_80_85', 'Total & ask 0.80-0.85'),
        ('Q16', 'Q16_ml_ask_80_85', 'Moneyline (GAME) & ask 0.80-0.85'),
    ]:
        add(vid, 'Q_u3_new', 'U3', rule, key,
            'NEW: U3 favorite/underdog dimension (model margin sign x team), kind-split home/away, '
            'missing-GAME coverage, model-total cross-line combos, p_home middle bins, and family x 0.80-0.85 ask band; '
            'not in 017-R2/R3 or 022-R2.',
            hold_key=key, hold_note='direct U3 holdout (Dec 28-29, multi-date)')

    # U2 Family R: NEW U2 slices
    for vid, key, rule, hk in [
        ('R01', 'R01_total_side_yes', 'U2 total & side YES', 'R01_total_side_yes'),
        ('R02', 'R02_altspread_side_yes', 'U2 alt_spread & side YES', 'R02_altspread_side_yes'),
        ('R03', 'R03_moneyline_side_yes', 'U2 moneyline & side YES', 'R03_moneyline_side_yes'),
        ('R04', 'R04_price_lt90_side_yes', 'U2 price <0.90 & side YES', 'R04_price_lt90_side_yes'),
        ('R05', 'R05_cal_minus_model_ge0', 'U2 cal_p - model_p >= 0', 'R05_cal_minus_model_ge0'),
        ('R06', 'R06_cal_minus_model_le_neg02', 'U2 cal_p - model_p <= -0.02', 'R06_cal_minus_model_le_neg02'),
        ('R07', 'R07_ntickets_2_5', 'U2 n_tickets 2-5', 'R07_ntickets_2_5'),
        ('R08', 'R08_altspread_price_80_90', 'U2 alt_spread & price 0.80-0.90', 'R08_altspread_price_80_90'),
    ]:
        note = ('direct U2 holdout where field exists; cal_p/model_p are null on U2 holdout (INCONCLUSIVE if qualified)'
                if vid in ('R05', 'R06') else 'direct U2 holdout (Dec 29, single slate)')
        add(vid, 'R_u2_new', 'U2', rule, key,
            'NEW on U2: side YES by market (017-R3/022-R2 tested side NO cells only), '
            'cal_p-model_p calibration shift, exact n_tickets 2-5, alt_spread low-price; not in prior 022 U2 ledgers.',
            hold_key=hk, hold_note=note)

    # FS Family S: NEW supporting-only slices
    for vid, key, rule in [
        ('S01', 'S01_mingames_15_20', 'FS ML YES band & team min_games 15-20'),
        ('S02', 'S02_mingames_ge21', 'FS ML YES band & team min_games >=21'),
        ('S03', 'S03_home_away_games_diff_ge2', 'FS ML YES band & |home_games - away_games| >=2'),
        ('S04', 'S04_tempo_ge75', 'FS ML YES band & tempo >=75'),
        ('S05', 'S05_tempo_le60', 'FS ML YES band & tempo <=60'),
        ('S06', 'S06_pred_minus_tempo_gt5', 'FS ML YES band & predicted tempo exceeds tempo by >5'),
        ('S07', 'S07_pred_minus_tempo_lt_neg5', 'FS ML YES band & predicted tempo below tempo by >5'),
        ('S08', 'S08_early_neutral', 'FS ML YES band & early line & neutral site'),
        ('S09', 'S09_home_cont_50_70', 'FS ML YES band & home continuity 0.5-0.7'),
    ]:
        add(vid, 'S_fs_new', 'FS', rule, key,
            'NEW supporting-only: min_games 15-20/>=21 sub-bins, home/away game-count imbalance, '
            'extreme tempo tails >=75/<=60, stronger +/-5 pred-tempo gap, early x neutral, home continuity 0.5-0.7; '
            '017-R2/R3 and 022-R1/R2 tested only other bins/interactions.',
            hold_key=None, hold_note='real-vig book contract supporting only; no holdout rows')

    return V


# U1 rule mask_key -> U3 proxy mask key (for holdout scoring)
U1_HOLD_PROXY = {
    'L12_spread_span_ge8': 'PX_sp_span_ge8',
    'L13_spread_span_ge12': 'PX_sp_span_ge12',
    'L14_spread_span_le3': 'PX_sp_span_le3',
    'N01_spread_gtot_ge150': 'PX_sp_gtot_ge150',
    'N02_spread_gtot_le130': 'PX_sp_gtot_le130',
    'N03_total_gspmax_ge15': 'PX_tot_gspmax_ge15',
    'N04_total_gspmax_le7': 'PX_tot_gspmax_le7',
    'P01_ask_exact85': 'PX_ask_exact85',
}
