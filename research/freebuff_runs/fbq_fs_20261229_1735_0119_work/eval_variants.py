#!/usr/bin/env python3
"""FBQ-FS-20261229-1735-0119 matchup_dominant_side (ALL) -- variant evaluation.

Real Kalshi entry asks (taker fee, flat-$1 stake, exact Kalshi ceil-cent fee).
Every predeclared cell is logged in the multiple-testing ledger (BH + Holm).
Split: fit/early = ET sd <= 2026-12-12, test/late = ET sd >= 2026-12-13.
"""
import json, math, sys
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path('/workspace/master-betting')
RUN = ROOT / 'research/freebuff_runs'
WORK = RUN / 'fbq_fs_20261229_1735_0119_work'
STUDY_ID = 'FBQ-FS-20261229-1735-0119'
MAX_DATE = '2026-12-26'
FIT_END = '2026-12-12'
TEST_START = '2026-12-13'
SPORTS = ['ALL', 'NBA', 'NCAAB', 'NFL', 'NHL']
B = 400
SEED = 20261229
sys.path.insert(0, str(RUN))
import frozen_evaluator as FE

panel = pd.read_parquet(WORK / 'panel.parquet')
games = pd.read_parquet(WORK / 'games.parquet')
ncaab_map = json.loads((WORK / 'ncaab_map.json').read_text())['code_to_abbr']

# sanity
assert str(panel['sd'].max()) <= MAX_DATE
assert int(panel['sd'].astype(str).str.slice(0, 10).gt(MAX_DATE).sum()) == 0
panel['y'] = pd.to_numeric(panel['y'], errors='coerce')
panel['mid_yes'] = (panel['yes_bid'] + panel['yes_ask']) / 2.0
panel['mid_no'] = (panel['no_bid'] + panel['no_ask']) / 2.0
panel['mid'] = panel['mid_yes']
panel['is_late'] = panel['sd'].astype(str) >= TEST_START
panel['is_fit'] = panel['sd'].astype(str) <= FIT_END

# model-dominant Kalshi team code
def dom_code(row):
    if not row['model_ok']:
        return None
    if row['sport'] == 'NCAAB':
        t1, t2 = row['team1'], row['team2']
        a1, a2 = ncaab_map.get(t1), ncaab_map.get(t2)
        if a1 == row['model_dom_team']:
            return t1
        if a2 == row['model_dom_team']:
            return t2
        return None
    return row['model_dom_team']
games['model_dom_code'] = games.apply(dom_code, axis=1)
# prefer code from model_dom_is_fav & fav_team when available
games['model_dom_code'] = np.where(
    games['model_ok'] & games['model_dom_is_fav'].fillna(False), games['fav_team'], games['model_dom_code'])
# when model says dog, ensure code is the opposite of fav if two-team
games['model_dom_code'] = np.where(
    games['model_ok'] & ~games['model_dom_is_fav'].fillna(False) & games['fav_team'].notna(),
    np.where(games['fav_team'] == games['team1'], games['team2'], games['team1']), games['model_dom_code'])

gcols = ['game_key', 'sport', 'sd', 'fav_team', 'dog_team', 'fav_main_line', 'has_home_away',
         'hold', 'model_ok', 'model_dom_team', 'model_dom_is_fav', 'model_p_dom_win', 'model_p_fav_win',
         'model_p_fav_cover', 'model_p_dom_cover', 'model_dom_code', 'model_sigma', 'model_train_n',
         'model_pred_margin_home', 'prev_margin_fav', 'prev_date_fav']
gcols = [c for c in gcols if c in games.columns]
gm = games[gcols].copy()
for c in ['model_ok', 'model_dom_is_fav', 'has_home_away']:
    if c in gm.columns:
        gm[c] = gm[c].fillna(False).astype(bool)
panel = panel.merge(gm.drop(columns=['sport', 'sd', 'fav_team', 'fav_main_line'], errors='ignore'),
                    on='game_key', how='left')

# ---------------------------------------------------------------------------
# Row-level evaluation helpers
# ---------------------------------------------------------------------------
def side_df(df, side, price_col=None):
    """Return rows with ask/hit/mid for the chosen side ('yes' or 'no')."""
    d = df.copy()
    if side == 'yes':
        d['ask'] = d['yes_ask'].astype(float); d['hit'] = d['y'].astype(float)
        d['mid_side'] = d['mid_yes'].astype(float)
    else:
        d['ask'] = d['no_ask'].astype(float); d['hit'] = (1.0 - d['y']).astype(float)
        d['mid_side'] = d['mid_no'].astype(float)
    d = d[d['y'].notna() & d['ask'].notna() & (d['ask'] > 0) & (d['ask'] <= 1)].copy()
    d['hit'] = d['hit'].astype(float)
    contracts = 1.0 / d['ask'].to_numpy(float)
    ask = d['ask'].to_numpy(float)
    fee = np.asarray(FE.taker_fee(contracts, ask), dtype=float)
    hit = d['hit'].to_numpy(float)
    d['contracts'] = contracts
    d['fee'] = fee
    d['profit'] = contracts * (hit - ask) - fee
    d['cost'] = contracts * ask + fee
    d['roi_row'] = d['profit'] / d['cost']
    return d

def cluster_t(vals, clusters):
    vals = np.asarray(vals, float); clusters = np.asarray(clusters, object)
    n = len(vals)
    if n < 2:
        return np.nan, np.nan
    mean = float(vals.mean())
    s = pd.Series(vals - mean).groupby(clusters).sum().to_numpy(float)
    G = len(s)
    if G < 2:
        return np.nan, np.nan
    var = G / (G - 1.0) * float((s ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 0.0))
    if se <= 0 or not np.isfinite(se):
        return np.nan, np.nan
    t = mean / se
    p = float(2.0 * stats.t.sf(abs(t), G - 1))
    return float(t), p

def cluster_boot_ci(profit, cost, clusters, seed=SEED, B=B):
    g = pd.DataFrame({'profit': profit, 'cost': cost, 'cl': clusters}).groupby('cl').sum()
    gp = g['profit'].to_numpy(float); gc = g['cost'].to_numpy(float)
    G = len(gp)
    if G < 2:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    rp = gp[idx].sum(axis=1); rc = gc[idx].sum(axis=1)
    ok = rc > 0
    ratios = np.where(ok, rp / np.where(rc > 0, rc, 1.0), np.nan)
    ratios = ratios[np.isfinite(ratios)]
    if len(ratios) == 0:
        return (np.nan, np.nan)
    return (float(np.percentile(ratios, 2.5)), float(np.percentile(ratios, 97.5)))

def summary_stats(d):
    n = len(d)
    if n == 0:
        return {'n': 0, 'n_dates': 0, 'n_games': 0, 'hit': np.nan, 'mean_ask': np.nan, 'mean_mid': np.nan,
                'roi': np.nan, 't_date': np.nan, 'p': np.nan, 'p_game': np.nan,
                'ci_lo': np.nan, 'ci_hi': np.nan, 'ci_lo_game': np.nan, 'ci_hi_game': np.nan}
    profit = d['profit'].to_numpy(float); cost = d['cost'].to_numpy(float)
    roi = float(profit.sum() / cost.sum()) if cost.sum() > 0 else np.nan
    dates = d['sd'].astype(str).to_numpy(); gids = d['game_key'].astype(str).to_numpy()
    t_date, p_date = cluster_t(d['roi_row'].to_numpy(float), dates)
    _, p_game = cluster_t(d['roi_row'].to_numpy(float), gids)
    ci_lo, ci_hi = cluster_boot_ci(profit, cost, dates, seed=SEED + n)
    ci_lo_g, ci_hi_g = cluster_boot_ci(profit, cost, gids, seed=SEED + 7919 + n)
    return {
        'n': int(n), 'n_dates': int(pd.Series(dates).nunique()), 'n_games': int(pd.Series(gids).nunique()),
        'hit': float(d['hit'].mean()), 'mean_ask': float(d['ask'].mean()), 'mean_mid': float(d['mid_side'].mean()),
        'roi': roi, 't_date': t_date, 'p': p_date, 'p_game': p_game,
        'ci_lo': ci_lo, 'ci_hi': ci_hi, 'ci_lo_game': ci_lo_g, 'ci_hi_game': ci_hi_g,
    }

def split_stats(d):
    out = {}
    for tag, sub in [('fit', d[d['is_fit']]), ('late', d[d['is_late']])]:
        if len(sub) == 0:
            out[f'roi_{tag}'] = np.nan; out[f'n_{tag}'] = 0; out[f'hit_{tag}'] = np.nan
        else:
            out[f'roi_{tag}'] = float(sub['profit'].sum() / sub['cost'].sum())
            out[f'n_{tag}'] = int(len(sub)); out[f'hit_{tag}'] = float(sub['hit'].mean())
    return out

LEDGER = []
def add_cell(family, variant_id, sport, band, side, near_miss, inverse_side, d,
             mtype, period='full', phase='main', formal=True, extra_note='', stat_name='roi_post_fee'):
    s = summary_stats(d)
    sp = split_stats(d) if len(d) else {'roi_fit': np.nan, 'n_fit': 0, 'hit_fit': np.nan,
                                        'roi_late': np.nan, 'n_late': 0, 'hit_late': np.nan}
    row = {
        'study_id': STUDY_ID, 'phase': phase, 'family': family, 'variant_id': variant_id,
        'sport': sport, 'period': period, 'mtype': mtype, 'band': band, 'side': side,
        'near_miss': bool(near_miss), 'inverse_side': bool(inverse_side),
        'n': s['n'], 'n_dates': s['n_dates'], 'n_games': s['n_games'],
        'hit': s['hit'], 'mean_ask': s['mean_ask'], 'mean_mid': s['mean_mid'],
        'roi': s['roi'], 'roi_fit': sp['roi_fit'], 'n_fit': sp['n_fit'], 'hit_fit': sp['hit_fit'],
        'roi_late': sp['roi_late'], 'n_late': sp['n_late'], 'hit_late': sp['hit_late'],
        'ci_lo': s['ci_lo'], 'ci_hi': s['ci_hi'],
        'ci_lo_game': s['ci_lo_game'], 'ci_hi_game': s['ci_hi_game'],
        't_date': s['t_date'], 'p': s['p'], 'p_game': s['p_game'],
        'q_bh': np.nan, 'holm': np.nan, 'formal': bool(formal), 'certified': False,
        'stat_name': stat_name, 'stat': s['roi'], 'note': extra_note,
    }
    LEDGER.append(row)
    return row

def band_filter(d, band, lo, hi):
    return d[(d['ask'] >= lo) & (d['ask'] < hi)] if band != 'all' else d

def sport_filter(d, sport):
    return d if sport == 'ALL' else d[d['sport'] == sport]

def add_family(family, variant_prefix, d, mtype, bands, side, near_miss, inverse_side,
               sports=SPORTS, fixed_sport_label=None, period='full', phase='main', formal=True,
               extra_note='', stat_name='roi_post_fee'):
    for sport in sports:
        ds = sport_filter(d, sport)
        label_sport = sport if (sport != 'ALL' or fixed_sport_label is None) else fixed_sport_label
        for bname, lo, hi in bands:
            db = band_filter(ds, bname, lo, hi)
            vid = f"{variant_prefix}_{sport}_{bname}".lower().replace(' ', '_')
            add_cell(family, vid, sport, bname, side, near_miss, inverse_side, db, mtype,
                     period=period, phase=phase, formal=formal, extra_note=extra_note, stat_name=stat_name)

ML_BANDS = [('all', 0, 1), ('50-60', 0.5, 0.6), ('60-70', 0.6, 0.7), ('70-80', 0.7, 0.8),
            ('80-90', 0.8, 0.9), ('90-95', 0.9, 0.95), ('95-99', 0.95, 0.99)]
MAIN_BANDS = [('all', 0, 1), ('30-45', 0.3, 0.45), ('45-55', 0.45, 0.55), ('55-65', 0.55, 0.65), ('65-80', 0.65, 0.8)]
NEAR_BANDS = [('all', 0, 1), ('20-40', 0.2, 0.4), ('40-60', 0.4, 0.6), ('60-80', 0.6, 0.8)]
MODEL_ML_BANDS = [('all', 0, 1), ('50-70', 0.5, 0.7), ('70-90', 0.7, 0.9)]
MODEL_SPR_BANDS = [('all', 0, 1), ('35-65', 0.35, 0.65)]
STRENGTH_BUCKETS = [('close_le3.5', 0, 3.51), ('mid_4.5_8.5', 3.51, 8.51), ('big_ge9.5', 8.51, 100.0)]

# ---------------------------------------------------------------------------
# 1. Market favorite ML YES / NO (inverse)
# ---------------------------------------------------------------------------
fav_ml = panel[(panel['market_type'] == 'moneyline') & (panel['team'] == panel['fav_team']) & panel['fav_team'].notna()].copy()
add_family('fav_ml', 'fav_ml_yes', side_df(fav_ml, 'yes'), 'moneyline', ML_BANDS, 'yes', False, False,
           extra_note='market favorite (Kalshi ML higher mid) to win; real ask; taker fee')
add_family('fav_ml', 'fav_ml_no_inverse', side_df(fav_ml, 'no'), 'moneyline', ML_BANDS, 'no', False, True,
           extra_note='inverse side: NO on favorite ML ticker = underdog ML; real ask; taker fee')

# ---------------------------------------------------------------------------
# 2. Favorite main spread cover YES / NO (inverse)
# ---------------------------------------------------------------------------
fav_main = panel[(panel['market_type'] == 'spread') & panel['is_fav_main_rung']].copy()
add_family('fav_spread_main', 'fav_spread_main_yes', side_df(fav_main, 'yes'), 'spread', MAIN_BANDS, 'yes', False, False,
           extra_note='favorite main cover rung (favorite wins by over main line); real ask; taker fee')
add_family('fav_spread_main', 'fav_spread_main_no_inverse', side_df(fav_main, 'no'), 'spread', MAIN_BANDS, 'no', False, True,
           extra_note='inverse side: NO on favorite main spread rung = underdog +line; real ask; taker fee')

# ---------------------------------------------------------------------------
# 3. Favorite near-miss ladder rungs (depth 1-2) YES / NO (inverse)
# ---------------------------------------------------------------------------
fav_near = panel[(panel['market_type'] == 'spread') & panel['is_fav_near_rung']].copy()
add_family('fav_spread_near', 'fav_spread_near_yes', side_df(fav_near, 'yes'), 'spread', NEAR_BANDS, 'yes', True, False,
           extra_note='favorite near-miss rung (depth 1-2 adjacent to main); real ask; taker fee')
add_family('fav_spread_near', 'fav_spread_near_no_inverse', side_df(fav_near, 'no'), 'spread', NEAR_BANDS, 'no', True, True,
           extra_note='inverse side of near-miss rung: NO on favorite near rung; real ask; taker fee')

# ---------------------------------------------------------------------------
# 4. Favorite strength (spread magnitude) buckets
# ---------------------------------------------------------------------------
for tag, base, mtype, side in [('ml', fav_ml, 'moneyline', 'yes'), ('spread', fav_main, 'spread', 'yes')]:
    d0 = side_df(base, side)
    for bname, lo, hi in STRENGTH_BUCKETS:
        db = d0[(d0['fav_main_line'] >= lo) & (d0['fav_main_line'] < hi)]
        for sport in SPORTS:
            ds = sport_filter(db, sport)
            vid = f"fav_strength_{tag}_{sport}_{bname}".lower()
            add_cell('fav_strength', vid, sport, f'{tag}:{bname}', side, False, False, ds, mtype,
                     extra_note=f'fav_main_line bucket {bname}; real ask; taker fee')

# ---------------------------------------------------------------------------
# 5. Model-dominant side ML / spread cover / mismatch / edge / calibration
# ---------------------------------------------------------------------------
# model-dominant ML rows
dom_ml = fav_ml[['game_key', 'team', 'sport']].copy()  # placeholder shape; build directly from panel
dom_ml = panel[(panel['market_type'] == 'moneyline') & panel['model_ok'] &
               (panel['team'] == panel['model_dom_code']) & panel['model_dom_code'].notna()].copy()
dom_ml_s = side_df(dom_ml, 'yes')
dom_ml_s['model_p'] = dom_ml_s['model_p_dom_win'].astype(float)
dom_ml_s['edge'] = dom_ml_s['model_p'] - dom_ml_s['ask']
add_family('model_dom_ml', 'model_dom_ml_yes', dom_ml_s, 'moneyline', MODEL_ML_BANDS, 'yes', False, False,
           extra_note='walk-forward Ridge model-dominant side moneyline YES; model trained strictly on prior dates')
for tau in [0.02, 0.05, 0.08]:
    de = dom_ml_s[dom_ml_s['edge'] >= tau]
    for sport in SPORTS:
        ds = sport_filter(de, sport)
        vid = f"model_edge_ml_{sport}_tau{tau:.2f}".lower()
        add_cell('model_edge_ml', vid, sport, f'edge>={tau:.2f}', 'yes', False, False, ds, 'moneyline',
                 extra_note=f'model-dominant ML where model_p - ask >= {tau:.2f}; walk-forward')

# model-dominant spread cover: trade favorite main rung YES if model-dom==fav else NO
mod_sp_yes = fav_main[fav_main['model_ok'] & fav_main['model_dom_is_fav'].fillna(False)].copy()
mod_sp_no = fav_main[fav_main['model_ok'] & (~fav_main['model_dom_is_fav'].fillna(False))].copy()
mod_sp = pd.concat([side_df(mod_sp_yes, 'yes'), side_df(mod_sp_no, 'no')], ignore_index=True)
mod_sp['model_p'] = mod_sp['model_p_dom_cover'].astype(float)
add_family('model_dom_spread', 'model_dom_spread', mod_sp, 'spread', MODEL_SPR_BANDS, 'mixed', False, False,
           extra_note='walk-forward model-dominant side on favorite main spread (YES if fav, NO if dog); mixed side')

# model vs market mismatch: model says underdog
mis_ml = dom_ml_s[~dom_ml_s['model_dom_is_fav'].fillna(False)].copy()
add_family('model_mismatch', 'model_mismatch_ml_yes', mis_ml, 'moneyline', [('all', 0, 1)], 'yes', False, False,
           extra_note='model-dominant side != market favorite (model picks dog); ML YES on dog')
mis_fav = side_df(fav_ml[fav_ml['model_ok'] & (~fav_ml['model_dom_is_fav'].fillna(False))], 'yes')
add_family('model_mismatch', 'model_mismatch_fav_ml_yes', mis_fav, 'moneyline', [('all', 0, 1)], 'yes', False, False,
           extra_note='fade-model: market favorite ML YES when model says dog')
agree_ml = dom_ml_s[dom_ml_s['model_dom_is_fav'].fillna(False)].copy()
add_family('model_agree', 'model_agree_fav_ml_yes', agree_ml, 'moneyline', [('all', 0, 1)], 'yes', False, False,
           extra_note='model agrees with market favorite; favorite ML YES')

# ---------------------------------------------------------------------------
# 6. Prior-game near-miss gap rules (pregame observable)
# ---------------------------------------------------------------------------
fm = side_df(fav_main, 'yes').copy()
fm['L'] = fm['fav_main_line'].astype(float)
fm['pm'] = fm['prev_margin_fav'].astype(float)
rule_low = fm[np.abs(fm['pm'] - (fm['L'] - 0.5)) < 1e-6].copy()   # prior game just missed today's line by 0.5
rule_high = fm[np.abs(fm['pm'] - (fm['L'] + 0.5)) < 1e-6].copy()  # prior game just covered today's line by 0.5
# low -> inverse (NO); high -> favorite YES
r_low_no = side_df(rule_low, 'no')
r_high_yes = side_df(rule_high, 'yes')
for sport in SPORTS:
    add_cell('prior_nearmiss', f'prior_nearmiss_low_no_{sport}'.lower(), sport, 'all', 'no', True, True,
             sport_filter(r_low_no, sport), 'spread',
             extra_note='favorite prior-game margin == today main line - 0.5 -> inverse side (NO = dog +line)')
    add_cell('prior_nearmiss', f'prior_nearmiss_high_yes_{sport}'.lower(), sport, 'all', 'yes', True, False,
             sport_filter(r_high_yes, sport), 'spread',
             extra_note='favorite prior-game margin == today main line + 0.5 -> favorite main spread YES')

# ---------------------------------------------------------------------------
# 7. Model calibration formal Brier-skill tests
# ---------------------------------------------------------------------------
def brier(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))

def add_brier_cell(family, vid, sport, d, model_col):
    if len(d) == 0:
        row = add_cell(family, vid, sport, 'all', 'mixed', False, False, d, 'mixed',
                       extra_note='Brier skill vs market mid; walk-forward model')
        row['stat_name'] = 'brier_skill_vs_market'; row['stat'] = np.nan
        return
    bm = brier(d[model_col].to_numpy(float), d['hit'].to_numpy(float))
    bk = brier(d['mid_side'].to_numpy(float), d['hit'].to_numpy(float))
    diff = (d['mid_side'].to_numpy(float) - d['hit'].to_numpy(float)) ** 2 - (d[model_col].to_numpy(float) - d['hit'].to_numpy(float)) ** 2
    t, p = cluster_t(diff, d['sd'].astype(str).to_numpy())
    stat = float(1.0 - bm / bk) if bk > 0 else np.nan
    row = add_cell(family, vid, sport, 'all', 'mixed', False, False, d, 'mixed',
                   extra_note=f'Brier_skill={stat:.5f}; brier_model={bm:.5f}; brier_market={bk:.5f}; n={len(d)}')
    row['stat_name'] = 'brier_skill_vs_market'; row['stat'] = stat
    row['p'] = p; row['t_date'] = t
    row['n'] = int(len(d)); row['n_dates'] = int(d['sd'].nunique()); row['n_games'] = int(d['game_key'].nunique())
    row['roi'] = np.nan; row['roi_fit'] = np.nan; row['roi_late'] = np.nan

for sport in SPORTS:
    ds = sport_filter(dom_ml_s, sport)
    add_brier_cell('model_calib', f'model_calib_ml_{sport}'.lower(), sport, ds, 'model_p')
    dsp = sport_filter(mod_sp, sport)
    add_brier_cell('model_calib', f'model_calib_spread_{sport}'.lower(), sport, dsp, 'model_p')

# ---------------------------------------------------------------------------
# 8. Walk-forward cell selectors (selected on fit <= 2026-12-12, tested late)
# ---------------------------------------------------------------------------
def build_menu(base_fav_ml, base_fav_main):
    menu = {}
    for tag, base, mtype, side in [('ml', base_fav_ml, 'moneyline', 'yes')]:
        d_yes = side_df(base, 'yes'); d_no = side_df(base, 'no')
        for bname, lo, hi in ML_BANDS:
            for sp_ in SPORTS:
                menu[f'fav_ml_yes_{sp_}_{bname}'] = band_filter(sport_filter(d_yes, sp_), bname, lo, hi)
                menu[f'fav_ml_no_{sp_}_{bname}'] = band_filter(sport_filter(d_no, sp_), bname, lo, hi)
    d_yes = side_df(base_fav_main, 'yes'); d_no = side_df(base_fav_main, 'no')
    for bname, lo, hi in MAIN_BANDS:
        for sp_ in SPORTS:
            menu[f'fav_spread_main_yes_{sp_}_{bname}'] = band_filter(sport_filter(d_yes, sp_), bname, lo, hi)
            menu[f'fav_spread_main_no_{sp_}_{bname}'] = band_filter(sport_filter(d_no, sp_), bname, lo, hi)
    return menu

menu = build_menu(fav_ml, fav_main)
def select_and_test(menu, prefixes, vid):
    cands = []
    for name, d in menu.items():
        if not any(name.startswith(p) for p in prefixes):
            continue
        fit_d = d[d['is_fit']]
        if len(fit_d) < 25 or fit_d['profit'].sum() <= 0 or len(fit_d[d['is_late']]) < 10:
            continue
        roi_fit = fit_d['profit'].sum() / fit_d['cost'].sum()
        cands.append((roi_fit, name, d))
    if not cands:
        add_cell('walk_forward_selector', vid, 'ALL', 'selected', 'mixed', False, False,
                 pd.DataFrame(), 'mixed', period='late', phase='selector',
                 extra_note='no fit-selected cell passed n>=25 & positive fit ROI')
        return
    cands.sort(reverse=True)
    roi_fit, name, d = cands[0]
    late = d[d['is_late']]
    row = add_cell('walk_forward_selector', vid, 'ALL', 'selected', 'mixed', False, False, late, 'mixed',
                   period='late', phase='selector',
                   extra_note=f'fit-selected cell={name}; fit_n={int(len(d[d.is_fit]))}; fit_roi={roi_fit:.4f}; tested on late >= {TEST_START}')
    row['roi_fit'] = float(roi_fit); row['n_fit'] = int(len(d[d['is_fit']]))
select_and_test(menu, ['fav_ml_yes_', 'fav_ml_no_'], 'wf_selector_fav_ml')
select_and_test(menu, ['fav_spread_main'], 'wf_selector_fav_spread')

# ---------------------------------------------------------------------------
# 9. Post-game near-miss outcome diagnostic (not tradable; excluded from multiplicity)
# ---------------------------------------------------------------------------
# Build score lookup for Dec 3-26 games from derived historical files
tg = pd.read_parquet(ROOT / 'research/freebuff_runs/matchup_rating_work/team_games.parquet')
tg = tg[(tg['et_date'] >= '2026-12-03') & (tg['et_date'] <= MAX_DATE) & (tg['home'] == 1) &
        tg['team_score'].notna() & tg['opp_score'].notna()].copy()
scores = {}
for r in tg.itertuples(index=False):
    scores[(r.sport, str(r.et_date)[:10], frozenset([str(r.team), str(r.opp)]))] = (float(r.team_score), float(r.opp_score), str(r.team))
cbb = pd.read_parquet(ROOT / 'data/cbb/games.parquet',
                      columns=['start_utc', 'home_abbr', 'away_abbr', 'home_score', 'away_score'])
cbb['et_date'] = pd.to_datetime(cbb['start_utc'], utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
cbb = cbb[(cbb['et_date'] >= '2026-12-03') & (cbb['et_date'] <= MAX_DATE) &
          cbb['home_score'].notna() & cbb['away_score'].notna()]
for r in cbb.itertuples(index=False):
    scores[('NCAAB', r.et_date, frozenset([str(r.home_abbr), str(r.away_abbr)]))] = (float(r.home_score), float(r.away_score), str(r.home_abbr))

def get_fav_margin(row):
    key = (row['sport'], row['sd'], frozenset([str(row['team']), str(row['dog_team'])]))
    sc = scores.get(key)
    if sc is None:
        return np.nan
    hs, as_, ht = sc
    fav = str(row['team'])
    if not row['is_fav_main_rung']:
        return np.nan
    return (hs - as_) if fav == ht else (as_ - hs)

fm_diag = fm.copy()
fm_diag['fav_margin'] = fm_diag.apply(get_fav_margin, axis=1)
fm_diag = fm_diag[fm_diag['fav_margin'].notna()].copy()
fm_diag['near_miss_outcome'] = np.abs(fm_diag['fav_margin'] - fm_diag['L']) < 1e-6 + 0.5  # difference == 0.5
fm_diag['near_miss_outcome'] = np.abs(np.abs(fm_diag['fav_margin'] - fm_diag['L']) - 0.5) < 1e-6
nm = fm_diag[fm_diag['near_miss_outcome']]
diag = {
    'n_graded_fav_main_with_margin': int(len(fm_diag)),
    'n_near_miss_outcome': int(len(nm)),
    'frac_near_miss_outcome': float(len(nm) / len(fm_diag)) if len(fm_diag) else None,
    'near_miss_by_sport': fm_diag.groupby('sport').apply(lambda x: {
        'n': int(len(x)), 'near_miss': int(x['near_miss_outcome'].sum()),
        'frac': float(x['near_miss_outcome'].mean())}).to_dict(),
    'note': 'Near-miss outcome = final favorite margin lands exactly 0.5 from the main spread line. Post-game selected; not tradable; excluded from multiplicity.',
}
if len(nm):
    yes_nm = side_df(nm, 'yes'); no_nm = side_df(nm, 'no')
    diag['near_miss_yes_hit_rate'] = float(yes_nm['hit'].mean())
    diag['near_miss_no_inverse_hit_rate'] = float(no_nm['hit'].mean())
    diag['near_miss_no_inverse_roi_post_fee'] = float(no_nm['profit'].sum() / no_nm['cost'].sum())
    diag['near_miss_yes_roi_post_fee'] = float(yes_nm['profit'].sum() / yes_nm['cost'].sum())
    # which direction: margin = L-0.5 (missed cover, NO wins) vs L+0.5 (covered, YES wins)
    diag['n_miss_by_0.5'] = int((np.abs(fm_diag['fav_margin'] - (fm_diag['L'] - 0.5)) < 1e-6).sum())
    diag['n_cover_by_0.5'] = int((np.abs(fm_diag['fav_margin'] - (fm_diag['L'] + 0.5)) < 1e-6).sum())
    # unconditional inverse-side ROI for reference
    all_no = side_df(fm_diag, 'no')
    diag['unconditional_fav_main_no_inverse_roi_post_fee'] = float(all_no['profit'].sum() / all_no['cost'].sum())
# add diagnostic rows to ledger with formal=False
if len(nm):
    for sport in SPORTS:
        sub = sport_filter(nm, sport)
        if sport == 'ALL' or len(sub):
            side_n = side_df(sub, 'no')
            add_cell('near_miss_outcome_diagnostic', f'diag_nearmiss_inverse_{sport}'.lower(), sport, 'all', 'no',
                     True, True, side_n, 'spread', phase='diagnostic', formal=False,
                     extra_note='POST-GAME SELECTED diagnostic only (final margin within 0.5 of line), not tradable, excluded from multiplicity')

# ---------------------------------------------------------------------------
# 10. Calibration tables (market & model) -- descriptive
# ---------------------------------------------------------------------------
def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))

def ece_bins(p, y, nb=10):
    p = np.asarray(p, float); y = np.asarray(y, float)
    edges = np.linspace(0, 1, nb + 1)
    e = 0.0
    for i in range(nb):
        m = (p >= edges[i]) & (p < edges[i + 1]) if i < nb - 1 else (p >= edges[i]) & (p <= edges[i + 1])
        if m.sum() > 0:
            e += abs(p[m].mean() - y[m].mean()) * m.sum() / len(p)
    return float(e)

def calib_stats(p, y, ask=None):
    p = np.asarray(p, float); y = np.asarray(y, float)
    n = len(y)
    if n == 0:
        return {}
    out = {'n': int(n), 'hit': float(y.mean()), 'mean_p': float(p.mean()),
           'bias_p': float(y.mean() - p.mean()),
           'brier': brier(p, y),
           'logloss': float(-np.mean(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6)))),
           'ece10': ece_bins(p, y)}
    if ask is not None and len(ask) == n:
        out['mean_ask'] = float(np.mean(ask))
        out['ask_minus_p'] = float(np.mean(ask) - out['mean_p'])
    if y.min() < y.max():
        try:
            from sklearn.linear_model import LogisticRegression
            X = logit(p).reshape(-1, 1)
            lr = LogisticRegression(C=1e9, solver='lbfgs', max_iter=1000).fit(X, y)
            out['cal_intercept'] = float(lr.intercept_[0]); out['cal_slope'] = float(lr.coef_[0, 0])
        except Exception:
            out['cal_intercept'] = np.nan; out['cal_slope'] = np.nan
    return out

CAL = []
def add_cal(tag, variant, subset, bands, sports=SPORTS):
    for sport in sports:
        ds = sport_filter(subset, sport)
        for bname, lo, hi in bands:
            db = band_filter(ds, bname, lo, hi)
            for period, ptag in [(db, 'full'), (db[db['is_late']], 'test')]:
                if len(ptag) == 0:
                    continue
                st = calib_stats(ptag['mid_side'], ptag['hit'], ptag['ask'])
                if st.get('n', 0) < 10:
                    continue
                CAL.append({'study_id': STUDY_ID, 'tag': tag, 'variant': variant, 'sport': sport, 'band': bname,
                            'period': period, **st})

add_cal('market_ml_fav', 'fav_ml_yes', side_df(fav_ml, 'yes'), ML_BANDS)
add_cal('market_spread_fav', 'fav_spread_main_yes', fm, MAIN_BANDS)
add_cal('model_ml', 'model_dom_ml_yes', dom_ml_s, [('all', 0, 1)])
add_cal('model_spread', 'model_dom_spread', mod_sp, [('all', 0, 1)])

# model calibration detail on test subset (p_model vs p_market)
model_cal = {}
for sport in SPORTS:
    ds = sport_filter(dom_ml_s, sport)
    model_cal[sport] = {}
    for tag, sub in [('full', ds), ('test', ds[ds['is_late']])]:
        if len(sub) == 0:
            continue
        model_cal[sport][tag] = {
            'model': calib_stats(sub['model_p'], sub['hit']),
            'market_mid': calib_stats(sub['mid_side'], sub['hit'], sub['ask']),
            'brier_skill': float(1 - brier(sub['model_p'], sub['hit']) / brier(sub['mid_side'], sub['hit'])) if brier(sub['mid_side'], sub['hit']) > 0 else None,
        }

# ---------------------------------------------------------------------------
# 11. Multiple-testing correction (BH + Holm) across formal rows with finite p
# ---------------------------------------------------------------------------
led = pd.DataFrame(LEDGER)
formal_mask = led['formal'].astype(bool) & led['p'].notna()
pvals = led.loc[formal_mask, 'p'].astype(float).to_numpy()
m = len(pvals)
q_bh = np.full(len(led), np.nan); holm = np.full(len(led), np.nan)
if m > 0:
    order = np.argsort(pvals)
    ranked = pvals[order]
    q_sorted = ranked * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0, 1)
    holm_sorted = np.minimum.accumulate(np.clip((m - np.arange(1, m + 1) + 1) * ranked, 0, 1))
    idx = led.index[formal_mask].to_numpy()
    led.loc[idx[order], 'q_bh'] = q_sorted
    led.loc[idx[order], 'holm'] = holm_sorted

# certification gate (predeclared): positive full & late ROI, n>=50, dates>=5, n_late>=20, q<=0.05, holm<=0.05
cert = (led['formal'] & (led['stat_name'] == 'roi_post_fee') & (led['n'] >= 50) & (led['n_dates'] >= 5) &
        (led['n_late'] >= 20) & (led['roi'] > 0) & (led['roi_late'] > 0) &
        (led['q_bh'] <= 0.05) & (led['holm'] <= 0.05))
led['certified'] = cert.fillna(False).astype(bool)

# family summary
fam = (led[led['formal']].groupby('family')
       .agg(n_cells=('variant_id', 'count'), n_nonempty=('n', lambda s: int((s > 0).sum())),
            total_rows=('n', 'sum'), best_roi=('roi', 'max'), best_p=('p', 'min'),
            n_certified=('certified', 'sum'), mins_q=('q_bh', 'min')).reset_index())
fam['best_roi'] = fam['best_roi'].round(5)
fam['mins_q'] = fam['mins_q'].round(5)
fam['best_p'] = fam['best_p'].round(5)
fam = fam.sort_values('mins_q')

# ---------------------------------------------------------------------------
# 12. Save results & summary tables
# ---------------------------------------------------------------------------
led.to_csv(WORK / 'multiple_testing_ledger.csv', index=False)
pd.DataFrame(CAL).to_csv(WORK / 'calibration.csv', index=False)
fam.to_csv(WORK / 'variant_summary.csv', index=False)

top = led[led['formal'] & led['roi'].notna()].copy()
top['abs_p'] = top['p'].fillna(1.0)
top_pos_full = top[top['roi'] > 0].sort_values('p').head(15)
top_pos_both = top[(top['roi'] > 0) & (top['roi_late'] > 0)].sort_values('p').head(15)

summary = {
    'study_id': STUDY_ID, 'family': 'matchup_dominant_side', 'focus_sport': 'ALL',
    'built_at_utc': pd.Timestamp.now('UTC').isoformat(),
    'cost_model': 'real Kalshi yes/no entry ask; taker fee ceil(0.07*C*P*(1-P)*100)/100; flat-$1 stake; ROI = sum(profit)/sum(cost)',
    'split': {'fit_end': FIT_END, 'test_start': TEST_START, 'full': '2026-12-03..2026-12-26'},
    'p_value_method': 'ET date-cluster robust t on per-row post-fee ROI; CI = date-cluster bootstrap 95% (B=400); p_game also computed',
    'multiple_testing': {'n_formal_cells': int(led['formal'].sum()), 'n_formal_with_p': int(m),
                         'n_all_ledger_rows': int(len(led)), 'n_certified': int(led['certified'].sum()),
                         'bh_threshold_min_p': float(0.05 / m) if m else None,
                         'n_p_le_0.05_nominal': int((led.loc[led['formal'], 'p'] <= 0.05).sum()) if m else 0},
    'verdict': 'NO_DEPLOYABLE_EDGE' if int(led['certified'].sum()) == 0 else 'CHECK_CERTIFIED',
    'n_certified': int(led['certified'].sum()),
    'family_summary': fam.to_dict(orient='records'),
    'top_positive_full_roi': top_pos_full[['family', 'variant_id', 'sport', 'band', 'side', 'n', 'n_dates', 'hit',
                                           'mean_ask', 'roi', 'roi_fit', 'n_fit', 'roi_late', 'n_late', 'p', 'q_bh', 'holm']].to_dict(orient='records'),
    'top_positive_full_and_late_roi': top_pos_both[['family', 'variant_id', 'sport', 'band', 'side', 'n', 'n_dates',
                                                     'hit', 'mean_ask', 'roi', 'roi_fit', 'n_fit', 'roi_late', 'n_late', 'p', 'q_bh', 'holm']].to_dict(orient='records'),
    'near_miss_outcome_diagnostic': diag,
    'model_calibration': model_cal,
    'coverage_audit_path': str((WORK / 'coverage_audit.json').relative_to(ROOT)),
    'leakage_check_path': str((WORK / 'leakage_check.json').relative_to(ROOT)),
}
(WORK / 'eval_results.json').write_text(json.dumps(summary, indent=2, default=str))
# compact calibration artifacts
cal_df = pd.DataFrame(CAL)
cal_df.to_csv(WORK / 'calibration.csv', index=False)

print('cells formal', int(led['formal'].sum()), 'with p', m, 'certified', int(led['certified'].sum()),
      'nominal p<=0.05', int((led.loc[led['formal'], 'p'] <= 0.05).sum()) if m else 0)
print('\nTop positive full-sample ROI cells:')
print(top_pos_full[['family', 'variant_id', 'n', 'hit', 'mean_ask', 'roi', 'roi_late', 'p', 'q_bh']].to_string(index=False))
print('\nTop positive full+late ROI cells:')
print(top_pos_both[['family', 'variant_id', 'n', 'hit', 'mean_ask', 'roi', 'roi_late', 'p', 'q_bh']].to_string(index=False))
print('\nFamily summary:')
print(fam.to_string(index=False))
print('\nNear-miss outcome diagnostic:', {k: v for k, v in diag.items() if k != 'near_miss_by_sport'})
print('\nWalk-forward selector rows:')
print(led[led['phase'] == 'selector'][['variant_id', 'n', 'roi', 'p', 'note']].to_string(index=False))
print('\nModel calibration test (ALL):', {k: {kk: round(vv, 4) if isinstance(vv, float) else vv for kk, vv in v.items() if kk in ['n', 'hit', 'mean_p', 'bias_p', 'brier', 'ece10', 'cal_slope']} for k, v in model_cal.get('ALL', {}).items()})
