#!/usr/bin/env python3
"""Shared atom/token definitions for GB200-010-R3 (NHL B_nearlocks refill pass 3).

Includes all R1 atoms (via rules_nhl) and all R2 tokens so prior variant masks
can be rebuilt and hash-deduplicated, plus R3 NEW atoms built from dimensions
not tested in R1/R2.
"""
import sys
from pathlib import Path
import numpy as np

ROOT = Path('/workspace/master-betting')
PRIOR_R1 = ROOT / 'research/freebuff_runs/00_FBQ-GB200-010_work'
sys.path.insert(0, str(PRIOR_R1))
import rules_nhl  # noqa: E402

R1_ATOMS = dict(rules_nhl.ATOMS)


def build_tokens(d):
    """Return dict token -> bool ndarray on frame d (already feature-joined)."""
    T = {}
    # ---- R1 atoms ----
    for name, fn in R1_ATOMS.items():
        T[name] = np.asarray(fn(d).fillna(False) if hasattr(fn(d), 'fillna') else fn(d),
                             dtype=bool)

    # ---- R2 tokens (new atoms, base labels, extras) ----
    T['l10_side_rate>=0.6'] = (d['l10_side_rate'] >= 0.6).to_numpy(bool)
    T['l10_side_rate>=0.7'] = (d['l10_side_rate'] >= 0.7).to_numpy(bool)
    T['l10_side_rate>=0.8'] = (d['l10_side_rate'] >= 0.8).to_numpy(bool)
    T['l10_side_rate>=0.9'] = (d['l10_side_rate'] >= 0.9).to_numpy(bool)
    T['l10_side_rate<=0.5'] = (d['l10_side_rate'] <= 0.5).to_numpy(bool)
    T['l10_reach<=0.1'] = (d['l10_reach'] <= 0.1).to_numpy(bool)
    T['l10_reach>=0.5'] = (d['l10_reach'] >= 0.5).to_numpy(bool)
    T['l10_mean>=1.0'] = (d['l10_mean'] >= 1.0).to_numpy(bool)
    T['l10_mean>=1.5'] = (d['l10_mean'] >= 1.5).to_numpy(bool)
    T['l5_min<15'] = (d['l5_min'] < 15).to_numpy(bool)
    T['l5_min>=20'] = (d['l5_min'] >= 20).to_numpy(bool)
    T['season_min>=18'] = (d['season_min'] >= 18).to_numpy(bool)
    T['pos=C'] = (d['pos'] == 'C').to_numpy(bool)
    T['pos=D'] = (d['pos'] == 'D').to_numpy(bool)
    T['pos=wing'] = d['pos'].isin(['L', 'R']).to_numpy(bool)
    T['stat=pts'] = (d['stat'] == 'pts').to_numpy(bool)
    T['stat=goals'] = (d['stat'] == 'goals').to_numpy(bool)
    T['has_model=True'] = (d['has_model'] == True).to_numpy(bool)  # noqa: E712
    T['fallback_cal_eq_price=True'] = (d['fallback_cal_eq_price'] == True).to_numpy(bool)  # noqa: E712
    T['model_p-price>=0.05'] = ((d['model_p'] - d['price']) >= 0.05).to_numpy(bool)
    T['cal_p-price>=0.05'] = ((d['cal_p'] - d['price']) >= 0.05).to_numpy(bool)
    T['model_p<price'] = (d['model_p'] < d['price']).to_numpy(bool)
    T['price_cent=95'] = (d['price_cent'] == 95).to_numpy(bool)
    T['price_cent=96'] = (d['price_cent'] == 96).to_numpy(bool)
    T['price_cent=97'] = (d['price_cent'] == 97).to_numpy(bool)
    T['price_band[0.95,0.96)'] = ((d['price'] >= 0.95) & (d['price'] < 0.96)).to_numpy(bool)
    T['price_band[0.96,0.97)'] = ((d['price'] >= 0.96) & (d['price'] < 0.97)).to_numpy(bool)
    T['price_band[0.93,0.95)'] = ((d['price'] >= 0.93) & (d['price'] < 0.95)).to_numpy(bool)
    T['has_live_state_text'] = (d['has_live_state_text'] == True).to_numpy(bool)  # noqa: E712
    T['lead_h<=1'] = ((d['lead_h'] > 0) & (d['lead_h'] <= 1)).to_numpy(bool)
    T['lead_h(2,4]'] = ((d['lead_h'] > 2) & (d['lead_h'] <= 4)).to_numpy(bool)
    T['lead_h>12'] = (d['lead_h'] > 12).to_numpy(bool)
    T['rest_days==2'] = (d['rest_days'] == 2).to_numpy(bool)
    T['rest_days==3'] = (d['rest_days'] == 3).to_numpy(bool)
    T['rest_days>=4'] = (d['rest_days'] >= 4).to_numpy(bool)
    T['n_tickets=1'] = (d['n_tickets'] == 1).to_numpy(bool)
    T['player_multi_leg'] = (d['player_multi_leg'] == True).to_numpy(bool)  # noqa: E712
    # base labels used in R2 rule strings
    T['base_price95_away'] = ((d['price'] >= 0.95) & (d['home_away'] == 'away')).to_numpy(bool)
    T['base_price93_oppb2b'] = ((d['price'] >= 0.93) & (d['opp_b2b'] == True)).to_numpy(bool)  # noqa: E712
    T['base_price95_live'] = ((d['price'] >= 0.95) & (d['live'] == True)).to_numpy(bool)  # noqa: E712
    T['base_price95'] = (d['price'] >= 0.95).to_numpy(bool)
    T['base_band90_95'] = ((d['price'] >= 0.90) & (d['price'] < 0.95)).to_numpy(bool)
    T['base_band80_95'] = ((d['price'] >= 0.80) & (d['price'] < 0.95)).to_numpy(bool)
    T['base_price93'] = (d['price'] >= 0.93).to_numpy(bool)
    T['base_price90'] = (d['price'] >= 0.90).to_numpy(bool)
    T['base_band85_90'] = ((d['price'] >= 0.85) & (d['price'] < 0.90)).to_numpy(bool)
    T['live=False'] = (d['live'] == False).to_numpy(bool)  # noqa: E712
    T['n_tickets=1'] = (d['n_tickets'] == 1).to_numpy(bool)

    # ---- R3 NEW atoms (not in R1 48 or R2 token set) ----
    px = d['price'].to_numpy(float)
    # finer price ticks 85-94 and narrow bands
    for c in range(85, 95):
        T[f'price_cent={c}'] = np.isclose(px * 100, c, atol=1e-6)
    for lo in range(85, 95):
        T[f'price_band[{lo / 100:.2f},{(lo + 1) / 100:.2f})'] = (px >= lo / 100) & (px < (lo + 1) / 100)
    T['price_band[0.90,0.92)'] = (px >= 0.90) & (px < 0.92)
    T['price_band[0.92,0.94)'] = (px >= 0.92) & (px < 0.94)
    T['price_band[0.95,0.98)'] = (px >= 0.95) & (px < 0.98)
    T['price<=0.85'] = px <= 0.85

    # schedule / placement time (ET)
    T['start_hour_et>=20'] = (d['start_hour_et'] >= 20).to_numpy(bool)
    T['start_hour_et>=21'] = (d['start_hour_et'] >= 21).to_numpy(bool)
    T['start_hour_et==19'] = (d['start_hour_et'] == 19).to_numpy(bool)
    T['start_hour_et==22'] = (d['start_hour_et'] == 22).to_numpy(bool)
    T['weekend_et=True'] = (d['weekend_et'] == True).to_numpy(bool)  # noqa: E712
    T['lead_h_missing'] = d['lead_h'].isna().to_numpy(bool)
    T['lead_h<=0'] = (d['lead_h'] <= 0).to_numpy(bool)
    T['lead_h(0,1]'] = ((d['lead_h'] > 0) & (d['lead_h'] <= 1)).to_numpy(bool)
    T['lead_h(1,2]'] = ((d['lead_h'] > 1) & (d['lead_h'] <= 2)).to_numpy(bool)
    T['lead_h(2,3]'] = ((d['lead_h'] > 2) & (d['lead_h'] <= 3)).to_numpy(bool)
    T['lead_h(3,6]'] = ((d['lead_h'] > 3) & (d['lead_h'] <= 6)).to_numpy(bool)
    T['lead_h(6,12]'] = ((d['lead_h'] > 6) & (d['lead_h'] <= 12)).to_numpy(bool)
    T['lead_h(12,24]'] = ((d['lead_h'] > 12) & (d['lead_h'] <= 24)).to_numpy(bool)
    T['lead_h>24'] = (d['lead_h'] > 24).to_numpy(bool)

    # rest / b2b combinations
    T['rest_days>=5'] = (d['rest_days'] >= 5).to_numpy(bool)
    T['rest_days_missing'] = d['rest_days'].isna().to_numpy(bool)
    bb = (d['b2b'] == True)  # noqa: E712
    ob = (d['opp_b2b'] == True)  # noqa: E712
    T['both_b2b'] = (bb & ob).to_numpy(bool)
    T['own_b2b_only'] = (bb & ~ob).to_numpy(bool)
    T['opp_b2b_only'] = (~bb & ob).to_numpy(bool)
    T['neither_b2b'] = (d['b2b'].notna() & d['opp_b2b'].notna() & ~bb & ~ob).to_numpy(bool)

    # slate / game context
    T['games_on_date<=4'] = (d['games_on_date'] <= 4).to_numpy(bool)
    T['games_on_date>=8'] = (d['games_on_date'] >= 8).to_numpy(bool)
    T['games_on_date>=10'] = (d['games_on_date'] >= 10).to_numpy(bool)
    T['slate_legs>=50'] = (d['slate_legs'] >= 50).to_numpy(bool)
    T['slate_legs>=100'] = (d['slate_legs'] >= 100).to_numpy(bool)
    T['slate_legs<=20'] = (d['slate_legs'] <= 20).to_numpy(bool)
    T['same_game_legs>=5'] = (d['same_game_legs'] >= 5).to_numpy(bool)
    T['same_game_legs>=10'] = (d['same_game_legs'] >= 10).to_numpy(bool)
    T['same_game_legs>=20'] = (d['same_game_legs'] >= 20).to_numpy(bool)
    T['same_game_highprice_other'] = (d['same_game_highprice_other'] == True).to_numpy(bool)  # noqa: E712
    T['same_game_highprice95_other'] = (d['same_game_highprice95_other'] == True).to_numpy(bool)  # noqa: E712
    T['price_is_game_max'] = (d['price_is_game_max'] == True).to_numpy(bool)  # noqa: E712
    T['price_below_game_max'] = (d['price_below_game_max'] == True).to_numpy(bool)  # noqa: E712
    T['game_has_price_ge97'] = (d['game_has_price_ge97'] == True).to_numpy(bool)  # noqa: E712

    # joined preholdout extra features (F2/F3 coverage only)
    T['l10_mean<0.5'] = (d['l10_mean'] < 0.5).to_numpy(bool)
    T['l10_mean[0.5,1.0)'] = ((d['l10_mean'] >= 0.5) & (d['l10_mean'] < 1.0)).to_numpy(bool)
    T['l10_reach<=0.2'] = (d['l10_reach'] <= 0.2).to_numpy(bool)
    T['l10_reach>=0.2'] = (d['l10_reach'] >= 0.2).to_numpy(bool)
    T['l10_reach>=0.3'] = (d['l10_reach'] >= 0.3).to_numpy(bool)
    T['l10_reach>=0.4'] = (d['l10_reach'] >= 0.4).to_numpy(bool)
    T['l10_side_rate>=0.55'] = (d['l10_side_rate'] >= 0.55).to_numpy(bool)
    T['l10_side_rate(0.5,0.7)'] = ((d['l10_side_rate'] > 0.5) & (d['l10_side_rate'] < 0.7)).to_numpy(bool)
    T['l10_ppp>=1'] = (d['l10_ppp'] >= 1).to_numpy(bool)
    T['l10_ppp>=2'] = (d['l10_ppp'] >= 2).to_numpy(bool)
    T['l10_ppp>=3'] = (d['l10_ppp'] >= 3).to_numpy(bool)
    T['n_prior>=20'] = (d['n_prior'] >= 20).to_numpy(bool)
    T['n_prior<=10'] = (d['n_prior'] <= 10).to_numpy(bool)
    T['l5_min>=18'] = (d['l5_min'] >= 18).to_numpy(bool)
    T['season_min>=20'] = (d['season_min'] >= 20).to_numpy(bool)
    T['pos_missing'] = d['pos'].isna().to_numpy(bool)
    T['stat=ast'] = (d['stat'] == 'ast').to_numpy(bool)

    # model-gap / fallback structure not covered in R1/R2
    T['has_model=False'] = (d['has_model'] == False).to_numpy(bool)  # noqa: E712
    T['model_p-cal_p>=0.05'] = ((d['model_p'] - d['cal_p']) >= 0.05).to_numpy(bool)
    T['cal_p-model_p>=0.05'] = ((d['cal_p'] - d['model_p']) >= 0.05).to_numpy(bool)
    T['model_only_no_cal'] = (d['model_p'].notna() & d['cal_p'].isna()).to_numpy(bool)
    T['cal_only_no_model'] = (d['cal_p'].notna() & d['model_p'].isna()).to_numpy(bool)
    T['neither_model_nor_cal'] = (d['model_p'].isna() & d['cal_p'].isna()).to_numpy(bool)

    # series exact / market metadata
    T['series=KXNHLTEAMTOTAL'] = (d['series'] == 'KXNHLTEAMTOTAL').to_numpy(bool)
    T['series=KXNHLGAME'] = (d['series'] == 'KXNHLGAME').to_numpy(bool)
    T['series=KXNHLSPREAD'] = (d['series'] == 'KXNHLSPREAD').to_numpy(bool)
    T['series=KXNHLTOTAL'] = (d['series'] == 'KXNHLTOTAL').to_numpy(bool)
    T['injury_status_present'] = d['injury_status'].notna().to_numpy(bool)
    T['ticket_n_legs>=10'] = (d['ticket_n_legs_ph'] >= 10).to_numpy(bool)
    T['placed_in_game'] = (d['placed_in_game_ph'] == True).to_numpy(bool)  # noqa: E712
    return T


def eval_rule(tokens, rule):
    m = np.ones(len(next(iter(tokens.values()))), dtype=bool)
    for p in [x.strip() for x in rule.split(' & ')]:
        if p not in tokens:
            raise KeyError(f'unknown token in prior rule: {p!r}')
        m &= tokens[p]
    return m
