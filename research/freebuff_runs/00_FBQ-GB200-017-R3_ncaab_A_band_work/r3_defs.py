"""GB200-017-R3 NCAAB A_band_situations refill pass 3: NEW variant definitions.

Research only. Read-only derived extracts. No DB access, no bets, no DB writes.
Sport scope: NCAAB only. Universes never pooled.
Reuses the R2 loaders (r2_defs) so universe definitions are identical:
  U1 kalshi_legs_85_95 NCAAB; U2 real_distinct_legs cbb 0.80-0.95;
  U3 oos_priced_legs/holdout_priced_legs 0.80-0.95; FS fs_parlay_legs NCAAB ML YES 80-95.
All masks/specs here are NEW (no R1/R2 rule key repeats). Red-team rows target the
R2 CONFIRMED rules and the R2 positive lead.
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/00_FBQ-GB200-017-R3_ncaab_A_band_work'
R2DIR = ROOT / 'research/freebuff_runs/00_FBQ-GB200-017-R2_ncaab_A_band_work'
sys.path.insert(0, str(R2DIR))
import r2_defs as D2  # noqa: E402

load_u1 = D2.load_u1
load_u2 = D2.load_u2
load_u3 = D2.load_u3
load_fs = D2.load_fs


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
    yes = s.eq('yes')
    no = s.eq('no')
    mid = (ask + bid) / 2.0

    def eq(v):
        return np.isclose(ask.values, v, atol=1e-6)

    B85 = (ask >= 0.85) & (ask < 0.90)
    C = (ask >= 0.90) & (ask <= 0.9501)
    ge15 = ln >= 15
    ge22 = ln >= 22
    return {
        # exact price x family/side (new interactions)
        'ask95_no': ((eq(0.95)) & no).values,
        'ask95_yes': ((eq(0.95)) & yes).values,
        'ask95_spread': ((eq(0.95)) & sp).values,
        'ask95_total': ((eq(0.95)) & tot).values,
        'ask90_spread': ((eq(0.90)) & sp).values,
        'ask90_total': ((eq(0.90)) & tot).values,
        'ask94_spread': ((eq(0.94)) & sp).values,
        'ask94_total': ((eq(0.94)) & tot).values,
        'ml_yes_C': (ml & yes & C).values,
        'ml_eq95': (ml & eq(0.95)).values,
        # quote width new slices
        'wide6_no': ((w >= 0.0599) & no).values,
        'wide6_yes': ((w >= 0.0599) & yes).values,
        'wide6_C_no': ((w >= 0.0599) & C & no).values,
        'wide6_C_spread': ((w >= 0.0599) & C & sp).values,
        'wide8': (w >= 0.0799).values,
        'width_1c': np.isclose(w.values, 0.01, atol=1e-6),
        'width_2c': np.isclose(w.values, 0.02, atol=1e-6),
        'width_4c': np.isclose(w.values, 0.04, atol=1e-6),
        'width_7_9': ((w >= 0.0699) & (w <= 0.0999)).values,
        'tight2_B': ((w <= 0.0201) & B85).values,
        'tight2_yes': ((w <= 0.0201) & yes).values,
        # timing new slices
        'q_le15': (q <= 15).values,
        'q_45_90': ((q > 45) & (q <= 90)).values,
        'q_gt120_C': ((q > 120) & C).values,
        'q_le60_no': ((q <= 60) & no).values,
        'q_30_60_no': ((q > 30) & (q <= 60) & no).values,
        # calendar / slate new slices
        'sat_only': (u['dow'] == 5).values,
        'sun_only': (u['dow'] == 6).values,
        'slate_ge20': (u['slate_games'] >= 20).values,
        'slate_25p': (u['slate_games'] >= 25).values,
        'game_q_ge15': (u['qpg'] >= 15).values,
        'fam_lines_3_4': ((u['fam_cnt'] >= 3) & (u['fam_cnt'] <= 4)).values,
        'wide6_nov': ((w >= 0.0599) & (u['month'] == 11)).values,
        'wide6_dec': ((w >= 0.0599) & (u['month'] == 12)).values,
        # line / family / side new combos
        'sp_ge15_B_no': (sp & ge15 & B85 & no).values,
        'sp_ge22_B': (sp & ge22 & B85).values,
        'sp_ge22_C_no': (sp & ge22 & C & no).values,
        'sp_C_no_le94': (sp & (ask >= 0.90) & (ask <= 0.941) & no).values,
        'sp_le7_C_yes': (sp & (ln <= 7) & C & yes).values,
        'sp_8_14_C_no': (sp & (ln >= 8) & (ln <= 14) & C & no).values,
        'tot_ge150_C_yes': (tot & (ln >= 150) & C & yes).values,
        'tot_ge150_B_yes': (tot & (ln >= 150) & B85 & yes).values,
        'tot_150_160_C': (tot & (ln >= 150) & (ln <= 160) & C).values,
        'tot_ge170_C': (tot & (ln >= 170) & C).values,
        # red-team masks (R2 confirmed rules, U1)
        'rt_ask90': eq(0.90),
        'rt_ask94': eq(0.94),
        'rt_sp15_C_no': (sp & ge15 & C & no).values,
        'rt_tot150_C': (tot & (ln >= 150) & C).values,
        'rt_tot150_C_no': (tot & (ln >= 150) & C & no).values,
        'rt_sp22_C': (sp & ge22 & C).values,
    }


def u2_masks(r):
    p = r['price']
    ml = r['mtype2_l'].eq('moneyline')
    alt = r['mtype2_l'].eq('alt_spread')
    tot = r['mtype2_l'].eq('total')
    sp = r['mtype2_l'].eq('spread')
    yes = r['side_l'].eq('yes')
    no = r['side_l'].eq('no')
    lead = r['lead_h'].astype(float)
    return {
        'alt_spread_ge90_no': (alt & (p >= 0.90) & no).values,
        'total_no': (tot & no).values,
        'spread_no': (sp & no).values,
        'moneyline_no': (ml & no).values,
        'n_tickets_eq1_ge90': ((r['n_tickets'] == 1) & (p >= 0.90)).values,
        'n_tickets_ge6': (r['n_tickets'] >= 6).values,
        'price_eq_92': np.isclose(p.values, 0.92, atol=1e-6),
        'lead_2_8_ge90': ((lead > 2) & (lead <= 8) & (p >= 0.90)).values,
        'no_model_p_no': (r['model_p'].isna() & no).values,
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
    absl = d['abs_line']
    cg = d['cgap']
    rg = d['rgap']
    mg = d['min_games'] if 'min_games' in d.columns else pd.Series(np.nan, index=d.index)
    mm = d['mm'].abs()
    mt = d['mt']
    ph = d['p_home'] if 'p_home' in d.columns else pd.Series(np.nan, index=d.index)
    cshift = d['p_cal'] - d['p_raw']
    B85 = (ask >= 0.85) & (ask < 0.90)
    B = (ask >= 0.80) & (ask < 0.90)
    C = (ask >= 0.90) & (ask <= 0.9501)

    def eq(v):
        return np.isclose(ask.values, v, atol=1e-6)

    return {
        # min_games fine bins (new)
        'min_games_0_1': (mg <= 1).values,
        'min_games_2_5': ((mg >= 2) & (mg <= 5)).values,
        'min_games_6_9': ((mg >= 6) & (mg <= 9)).values,
        'min_games_ge6': (mg >= 6).values,
        'min_games_le5': (mg <= 5).values,
        'min_games_le5_total': ((mg <= 5) & tot).values,
        'min_games_le5_spread': ((mg <= 5) & sp).values,
        'min_games_le5_C': ((mg <= 5) & C).values,
        # model calibration shift new
        'cshift_ge_p02': (cshift >= 0.02).values,
        'cshift_le_neg02': (cshift <= -0.02).values,
        # model home win prob bins (new)
        'p_home_ge85': (ph >= 0.85).values,
        'p_home_le15': (ph <= 0.15).values,
        'p_home_40_60': ((ph >= 0.40) & (ph <= 0.60)).values,
        # model vs market line disagreement (new)
        'mt_minus_line_gt5': (tot & ((mt - ln) > 5)).values,
        'mt_minus_line_lt_neg5': (tot & ((mt - ln) < -5)).values,
        'sp_line_minus_mm_gt5': (sp & ((ln - mm) > 5)).values,
        'sp_line_minus_mm_lt_neg5': (sp & ((ln - mm) < -5)).values,
        'tot_yes_mt_gt_line': (tot & yes & (mt > ln)).values,
        'tot_no_mt_gt_line': (tot & no & (mt > ln)).values,
        # family x side x price (new)
        'spread_no_C': (sp & no & C).values,
        'spread_yes_C': (sp & yes & C).values,
        'total_no_C': (tot & no & C).values,
        'game_no_C': (gm & no & C).values,
        'game_yes_C': (gm & yes & C).values,
        'spread_no_85_90': (sp & no & B85).values,
        'total_no_85_90': (tot & no & B85).values,
        'sp_abs_ge15_C_no': (sp & (absl >= 15) & C & no).values,
        'sp_abs_ge15_C_yes': (sp & (absl >= 15) & C & yes).values,
        'sp_abs_ge15_B_no': (sp & (absl >= 15) & B85 & no).values,
        'sp_abs_ge22_B': (sp & (absl >= 22) & B85).values,
        'sp_abs_ge22_C_no': (sp & (absl >= 22) & C & no).values,
        'sp_abs_ge22_C': (sp & (absl >= 22) & C).values,
        'sp_abs_le7_C_yes': (sp & (absl <= 7) & C & yes).values,
        'sp_abs_8_14_C_no': (sp & (absl >= 8) & (absl <= 14) & C & no).values,
        'sp_no_C_le94': (sp & (ask >= 0.90) & (ask <= 0.941) & no).values,
        'tot_ge150_C_yes': (tot & (ln >= 150) & C & yes).values,
        'tot_ge150_C': (tot & (ln >= 150) & C).values,
        'tot_ge150_C_no': (tot & (ln >= 150) & C & no).values,
        'tot_ge150_B_yes': (tot & (ln >= 150) & B85 & yes).values,
        'tot_150_160_C': (tot & (ln >= 150) & (ln <= 160) & C).values,
        'tot_ge170_C': (tot & (ln >= 170) & C).values,
        # gaps x side (new)
        'cgap_ge0_no': ((cg >= 0) & no).values,
        'cgap_ge0_yes': ((cg >= 0) & yes).values,
        'cgap_le_neg03_no': ((cg <= -0.03) & no).values,
        'cgap_le_neg03_yes': ((cg <= -0.03) & yes).values,
        # exact price x family (new)
        'ask95_no': ((eq(0.95)) & no).values,
        'ask95_yes': ((eq(0.95)) & yes).values,
        'ask95_spread': ((eq(0.95)) & sp).values,
        'ask95_total': ((eq(0.95)) & tot).values,
        'ask90_spread': ((eq(0.90)) & sp).values,
        'ask90_total': ((eq(0.90)) & tot).values,
        'ask94_spread': ((eq(0.94)) & sp).values,
        'ask94_total': ((eq(0.94)) & tot).values,
        'ask_eq_90': np.isclose(ask.values, 0.90, atol=1e-6),
        'ask_eq_94': np.isclose(ask.values, 0.94, atol=1e-6),
        'ask_ge93_no': ((ask >= 0.93) & no).values,
        'ask_ge93_yes': ((ask >= 0.93) & yes).values,
        'game_eq95': (gm & eq(0.95)).values,
        'rt_mg_le5': (mg <= 5).values,
    }


def fs_masks(f):
    t = f['f_tempo']
    pt = f['f_pred_tempo']
    hg = f['f_home_games']
    ag = f['f_away_games']
    hc = f['f_home_cont']
    ac = f['f_away_cont']
    mg = f['f_min_games']
    conf = f['f_is_conf'].fillna(0).eq(1)
    early = f['f_early'].fillna(0).eq(1)
    return {
        'fs_mg_6_10': ((mg >= 6) & (mg <= 10)).values,
        'fs_mg_11_14': ((mg >= 11) & (mg <= 14)).values,
        'fs_tempo_mid': ((t > 66) & (t < 70)).values,
        'fs_pred_gt_tempo2': ((pt - t) > 2).values,
        'fs_pred_lt_tempo2': ((pt - t) < -2).values,
        'fs_home_cont_mid': ((hc > 0.2) & (hc < 0.5)).values,
        'fs_away_cont_mid': ((ac > 0.2) & (ac < 0.5)).values,
        'fs_home_cont_gt_away': (hc > ac).values,
        'fs_games_equal': (hg == ag).values,
        'fs_neutral_conf': (f['f_neutral'].fillna(0).eq(1) & conf).values,
        'fs_conf_not_early': (conf & ~early).values,
    }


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


def variant_specs():
    S = []

    def add(universe, group, key, rule):
        S.append(dict(id='%s-%02d' % (group, sum(1 for x in S if x['group'] == group) + 1),
                      row_type='filter', universe=universe, group=group, key=key,
                      rule=rule, direction='BOTH'))

    U1 = [
        ('ask95_no', 'Ask exactly 0.95 & side NO'),
        ('ask95_yes', 'Ask exactly 0.95 & side YES'),
        ('ask95_spread', 'Ask exactly 0.95 & Spread'),
        ('ask95_total', 'Ask exactly 0.95 & Total'),
        ('ask90_spread', 'Ask exactly 0.90 & Spread'),
        ('ask90_total', 'Ask exactly 0.90 & Total'),
        ('ask94_spread', 'Ask exactly 0.94 & Spread'),
        ('ask94_total', 'Ask exactly 0.94 & Total'),
        ('ml_yes_C', 'ML & side YES & ask 0.90-0.95'),
        ('ml_eq95', 'ML & ask exactly 0.95'),
        ('wide6_no', 'Wide quote >=6c & side NO'),
        ('wide6_yes', 'Wide quote >=6c & side YES'),
        ('wide6_C_no', 'Wide quote >=6c & ask 0.90-0.95 & side NO'),
        ('wide6_C_spread', 'Wide quote >=6c & ask 0.90-0.95 & Spread'),
        ('wide8', 'Wide quote >=8c'),
        ('width_1c', 'Quote width exactly 1c'),
        ('width_2c', 'Quote width exactly 2c'),
        ('width_4c', 'Quote width exactly 4c'),
        ('width_7_9', 'Quote width 7-9c'),
        ('tight2_B', 'Tight quote <=2c & ask 0.85-0.90'),
        ('tight2_yes', 'Tight quote <=2c & side YES'),
        ('q_le15', 'Quote <=15m before start'),
        ('q_45_90', 'Quote 45-90m before start'),
        ('q_gt120_C', 'Quote >120m & ask 0.90-0.95'),
        ('q_le60_no', 'Quote <=60m & side NO'),
        ('q_30_60_no', 'Quote 30-60m & side NO'),
        ('sat_only', 'Saturday games only'),
        ('sun_only', 'Sunday games only'),
        ('slate_ge20', 'Slate >=20 games'),
        ('slate_25p', 'Slate >=25 games'),
        ('game_q_ge15', 'Game quoted with >=15 legs'),
        ('fam_lines_3_4', 'Market family has 3-4 quoted lines in game'),
        ('wide6_nov', 'Wide quote >=6c & November'),
        ('wide6_dec', 'Wide quote >=6c & December'),
        ('sp_ge15_B_no', 'Spread line >=15 & ask 0.85-0.90 & side NO'),
        ('sp_ge22_B', 'Spread line >=22 & ask 0.85-0.90'),
        ('sp_ge22_C_no', 'Spread line >=22 & ask 0.90-0.95 & side NO'),
        ('sp_C_no_le94', 'Spread side NO & ask 0.90-0.94'),
        ('sp_le7_C_yes', 'Spread line <=7 & ask 0.90-0.95 & side YES'),
        ('sp_8_14_C_no', 'Spread line 8-14 & ask 0.90-0.95 & side NO'),
        ('tot_ge150_C_yes', 'Total line >=150 & ask 0.90-0.95 & side YES'),
        ('tot_ge150_B_yes', 'Total line >=150 & ask 0.85-0.90 & side YES'),
        ('tot_150_160_C', 'Total line 150-160 & ask 0.90-0.95'),
        ('tot_ge170_C', 'Total line >=170 & ask 0.90-0.95'),
    ]
    for key, rule in U1:
        add('U1', 'U1R3', key, rule)

    U3 = [
        ('min_games_0_1', 'Team min_games 0-1'),
        ('min_games_2_5', 'Team min_games 2-5'),
        ('min_games_6_9', 'Team min_games 6-9'),
        ('min_games_le5_total', 'Team min_games <=5 & Total'),
        ('min_games_le5_spread', 'Team min_games <=5 & Spread'),
        ('min_games_le5_C', 'Team min_games <=5 & ask 0.90-0.95'),
        ('cshift_ge_p02', 'Model calibration shift (p_cal - p_raw) >= +0.02'),
        ('cshift_le_neg02', 'Model calibration shift (p_cal - p_raw) <= -0.02'),
        ('p_home_ge85', 'Model home win prob >= 0.85'),
        ('p_home_le15', 'Model home win prob <= 0.15'),
        ('p_home_40_60', 'Model home win prob 0.40-0.60'),
        ('mt_minus_line_gt5', 'Total: model mean total exceeds line by >5'),
        ('mt_minus_line_lt_neg5', 'Total: model mean total below line by >5'),
        ('sp_line_minus_mm_gt5', 'Spread: market line exceeds model mean margin by >5'),
        ('sp_line_minus_mm_lt_neg5', 'Spread: model mean margin exceeds line by >5'),
        ('tot_yes_mt_gt_line', 'Total side YES & model mean total > line'),
        ('spread_no_C', 'Spread & side NO & ask 0.90-0.95'),
        ('total_no_C', 'Total & side NO & ask 0.90-0.95'),
        ('game_no_C', 'Game ML & side NO & ask 0.90-0.95'),
        ('game_yes_C', 'Game ML & side YES & ask 0.90-0.95'),
        ('spread_no_85_90', 'Spread & side NO & ask 0.85-0.90'),
        ('total_no_85_90', 'Total & side NO & ask 0.85-0.90'),
        ('sp_abs_ge15_C_no', 'Spread |line| >=15 & ask 0.90-0.95 & side NO'),
        ('sp_abs_ge15_C_yes', 'Spread |line| >=15 & ask 0.90-0.95 & side YES'),
        ('sp_abs_ge15_B_no', 'Spread |line| >=15 & ask 0.85-0.90 & side NO'),
        ('sp_abs_ge22_B', 'Spread |line| >=22 & ask 0.85-0.90'),
        ('sp_abs_ge22_C_no', 'Spread |line| >=22 & ask 0.90-0.95 & side NO'),
        ('sp_abs_le7_C_yes', 'Spread |line| <=7 & ask 0.90-0.95 & side YES'),
        ('sp_abs_8_14_C_no', 'Spread |line| 8-14 & ask 0.90-0.95 & side NO'),
        ('sp_no_C_le94', 'Spread side NO & ask 0.90-0.94'),
        ('tot_ge150_C_yes', 'Total line >=150 & ask 0.90-0.95 & side YES'),
        ('tot_ge150_B_yes', 'Total line >=150 & ask 0.85-0.90 & side YES'),
        ('tot_150_160_C', 'Total line 150-160 & ask 0.90-0.95'),
        ('tot_ge170_C', 'Total line >=170 & ask 0.90-0.95'),
        ('cgap_ge0_no', 'Cal gap >=0 & side NO'),
        ('cgap_ge0_yes', 'Cal gap >=0 & side YES'),
        ('cgap_le_neg03_no', 'Cal gap <= -0.03 & side NO'),
        ('cgap_le_neg03_yes', 'Cal gap <= -0.03 & side YES'),
        ('ask95_no', 'Ask exactly 0.95 & side NO'),
        ('ask95_yes', 'Ask exactly 0.95 & side YES'),
        ('ask95_spread', 'Ask exactly 0.95 & Spread'),
        ('ask95_total', 'Ask exactly 0.95 & Total'),
        ('ask90_spread', 'Ask exactly 0.90 & Spread'),
        ('ask90_total', 'Ask exactly 0.90 & Total'),
        ('ask94_spread', 'Ask exactly 0.94 & Spread'),
        ('ask94_total', 'Ask exactly 0.94 & Total'),
        ('ask_ge93_no', 'Ask >=0.93 & side NO'),
        ('ask_ge93_yes', 'Ask >=0.93 & side YES'),
        ('game_eq95', 'Game ML & ask exactly 0.95'),
    ]
    for key, rule in U3:
        add('U3', 'U3R3', key, rule)

    U2 = [
        ('alt_spread_ge90_no', 'Alt spread & price >=0.90 & side NO'),
        ('total_no', 'Total & side NO'),
        ('spread_no', 'Spread & side NO'),
        ('moneyline_no', 'Moneyline & side NO'),
        ('n_tickets_eq1_ge90', 'Leg on 1 ticket only & price >=0.90'),
        ('n_tickets_ge6', 'Leg shared on >=6 tickets'),
        ('price_eq_92', 'Price exactly 0.92'),
        ('lead_2_8_ge90', 'Lead 2-8h & price >=0.90'),
        ('no_model_p_no', 'No model_p present & side NO'),
    ]
    for key, rule in U2:
        add('U2', 'U2R3', key, rule)

    FS = [
        ('fs_mg_6_10', 'FS team min_games 6-10'),
        ('fs_mg_11_14', 'FS team min_games 11-14'),
        ('fs_tempo_mid', 'FS tempo 66-70'),
        ('fs_pred_gt_tempo2', 'FS predicted tempo exceeds tempo by >2'),
        ('fs_pred_lt_tempo2', 'FS predicted tempo below tempo by >2'),
        ('fs_home_cont_mid', 'FS home continuity 0.2-0.5'),
        ('fs_away_cont_mid', 'FS away continuity 0.2-0.5'),
        ('fs_home_cont_gt_away', 'FS home continuity > away continuity'),
        ('fs_games_equal', 'FS home games == away games'),
        ('fs_neutral_conf', 'FS neutral-site conference game'),
        ('fs_conf_not_early', 'FS conference game & not early season'),
    ]
    for key, rule in FS:
        add('FS', 'FSR3', key, rule)

    RT = [
        ('rt_ask90', 'RT R2 U1R2-05: Ask exactly 0.90'),
        ('rt_ask94', 'RT R2 U1R2-09: Ask exactly 0.94'),
        ('rt_sp15_C_no', 'RT R2 U1R2-37: Spread >=15 & C & side NO'),
        ('rt_tot150_C', 'RT R2 U1R2-41: Total >=150 & ask 0.90-0.95'),
        ('rt_tot150_C_no', 'RT R2 U1R2-43: Total >=150 & C & side NO'),
        ('rt_sp22_C', 'RT R2 U1R2-45: Spread >=22 & ask 0.90-0.95'),
        ('rt_mg_le5', 'RT R2 U3R2-26: Team min_games <=5'),
    ]
    for key, rule in RT:
        S.append(dict(id='RT-' + key, row_type='redteam', universe='U3' if key == 'rt_mg_le5' else 'U1',
                      group='R3-RT', key=key, rule=rule, direction='AVOID?'))
    return S


CONTRASTS = [
    ('C-R3-01', 'U3', 'min_games <=5 minus min_games >=6', 'min_games_le5', 'min_games_ge6'),
    ('C-R3-02', 'U3', 'Spread side NO & C minus Spread side YES & C', 'spread_no_C', 'spread_yes_C'),
    ('C-R3-03', 'U3', 'Spread side NO & C minus Spread side NO & 0.85-0.90',
     'spread_no_C', 'spread_no_85_90'),
]


# U1 rule key -> U3 holdout proxy key (None if field absent in U3)
U1_TO_U3H = {
    'ask95_no': 'ask95_no', 'ask95_yes': 'ask95_yes', 'ask95_spread': 'ask95_spread',
    'ask95_total': 'ask95_total', 'ask90_spread': 'ask90_spread',
    'ask90_total': 'ask90_total', 'ask94_spread': 'ask94_spread',
    'ask94_total': 'ask94_total', 'ml_yes_C': 'game_yes_C', 'ml_eq95': 'game_eq95',
    'sp_ge15_B_no': 'sp_abs_ge15_B_no', 'sp_ge22_B': 'sp_abs_ge22_B',
    'sp_ge22_C_no': 'sp_abs_ge22_C_no', 'sp_C_no_le94': 'sp_no_C_le94',
    'sp_le7_C_yes': 'sp_abs_le7_C_yes', 'sp_8_14_C_no': 'sp_abs_8_14_C_no',
    'tot_ge150_C_yes': 'tot_ge150_C_yes', 'tot_ge150_B_yes': 'tot_ge150_B_yes',
    'tot_150_160_C': 'tot_150_160_C', 'tot_ge170_C': 'tot_ge170_C',
}
