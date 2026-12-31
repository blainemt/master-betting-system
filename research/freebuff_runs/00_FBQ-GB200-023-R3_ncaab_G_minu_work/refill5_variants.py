#!/usr/bin/env python3
"""GB200-023 R3 pass: NEW NCAAB minutes/role/rest/B2B/3-in-4/blowout variants.

Disjoint from the 418 unique rule names in prior 023 ledgers (original 126 +
refill 59 + refill2 59 + refill3 81 + refill4 93). New atoms:
  - schedule density sums/diffs (games_last_4/6/7/14 pair aggregates)
  - rest asymmetry exact/bounded (sum, equal-rest, fav/dog rest levels)
  - role aggregate/gap/volatility atoms (sum shares, HHI sum/gap, top1/3 gaps,
    continuity avg/gap, depth sums and interior bands)
  - prior form sums/gaps (margin/win/total pair aggregates, opponent gaps)
  - blowout/line interior bands and blowout x schedule/role interactions
  - market/price interactions with new schedule/role atoms
  - subject extra features (rest edge exact, schedule, form, opponent)

Research only. No DB opened. Holdout scored once after freezing discovery
candidates. Writes only inside WORK.
"""
import sys, os, json
import numpy as np
import pandas as pd

sys.path.insert(0, '/workspace/master-betting/research/freebuff_runs/gb200_023_ncaab_minutes_rest_work')
import common as C

WORK = '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R3_ncaab_G_minu_work'
PREV = '/workspace/master-betting/research/freebuff_runs/gb200_023_ncaab_minutes_rest_work'
ROOT = '/workspace/master-betting'
BAND_LO, BAND_HI = 0.80, 0.95

GAME_COLS = ['fav_rest_days','dog_rest_days','fav_b2b','dog_b2b','any_b2b','both_b2b',
 'fav_three_in_four','dog_three_in_four','any_three_in_four','both_three_in_four',
 'fav_four_in_six','dog_four_in_six','any_four_in_six','min_rest_days','max_rest_days',
 'rest_diff_fav_minus_dog','rest_diff_abs','expected_blowout','expected_margin_fav',
 'expected_total','fav_starter_share_l5','dog_starter_share_l5','fav_top3_share_l5',
 'dog_top3_share_l5','fav_depth_l5','dog_depth_l5','fav_hhi_l5','dog_hhi_l5',
 'fav_starter_std_l5','dog_starter_std_l5','any_core_absent','any_star_absent',
 'fav_any_core_absent','dog_any_core_absent','fav_continuity','dog_continuity',
 'min_continuity','avg_starter_share_l5','avg_depth_l5',
 'rest_days_home','rest_days_away','b2b_home','b2b_away','three_in_four_home',
 'three_in_four_away','four_in_six_home','four_in_six_away','games_last_7_home',
 'games_last_7_away','games_last_14_home','games_last_14_away',
 'opp_rest_days_home','opp_rest_days_away','opp_b2b_home','opp_b2b_away',
 'opp_three_in_four_home','opp_three_in_four_away',
 'opp_prior_margin_l10_home','opp_prior_margin_l10_away',
 'opp_prior_win_pct_home','opp_prior_win_pct_away',
 'prior_margin_avg_home','prior_margin_avg_away',
 'role_top1_share_l5_home','role_top1_share_l5_away','hhi_l5_home','hhi_l5_away',
 'role_starter_share_l5_home','role_starter_share_l5_away',
 'role_top3_share_l5_home','role_top3_share_l5_away','n_used_l5_home','n_used_l5_away',
 'role_starter_share_std_l5_home','role_starter_share_std_l5_away',
 'role_top3_share_std_l5_home','role_top3_share_std_l5_away',
 'continuity_prev_home','continuity_prev_away',
 'prior_margin_l10_home','prior_margin_l10_away','prior_total_l10_home',
 'prior_total_l10_away','prior_win_pct_home','prior_win_pct_away',
 'fav_prior_margin','dog_prior_margin','fav_prior_total','dog_prior_total',
 'fav_prior_win','dog_prior_win','fav_team','dog_team','fav_is_home',
 'neutral_site','conference_competition','home_abbreviation','away_abbreviation']

SUBJ_COLS = ['rest_days','b2b','three_in_four','games_last_7','games_last_14',
 'games_last_4','games_last_6','prior_margin_l10','prior_margin_avg','prior_total_l10',
 'prior_win_pct','opp_rest_days','opp_b2b','opp_three_in_four',
 'opp_prior_margin_l10','opp_prior_win_pct',
 'role_starter_share_l5','role_top3_share_l5','role_top1_share_l5',
 'hhi_l5','n_used_l5','role_starter_share_std_l5','role_top3_share_std_l5',
 'any_core_absent_prev','star_absent_prev','continuity_prev']

def col(df, c):
    return df[c] if c in df.columns else pd.Series(np.nan, index=df.index)

def num(df, c):
    return pd.to_numeric(col(df, c), errors='coerce')

def cond(df, c, op, v):
    s = col(df, c)
    if op == '==': return s == v
    if op == '>=': return s >= v
    if op == '<=': return s <= v
    if op == '>': return s > v
    if op == '<': return s < v
    raise ValueError(op)

def between(df, c, lo, hi):  # [lo, hi)
    return (cond(df, c, '>=', lo)) & (cond(df, c, '<', hi))

def mask_of(df, fn):
    m = fn(df)
    if not isinstance(m, pd.Series):
        m = pd.Series(m, index=df.index)
    return m.fillna(False).astype(bool)

def _team_series(df, want):
    fh = df['fav_is_home'].astype(bool) if 'fav_is_home' in df.columns else pd.Series(False, index=df.index)
    home = num(df, f"{want}_home")
    away = num(df, f"{want}_away")
    return pd.Series(np.where(fh, home, away), index=df.index), pd.Series(np.where(fh, away, home), index=df.index)

def fav_col(df, base): return _team_series(df, base)[0]
def dog_col(df, base): return _team_series(df, base)[1]

def sh(df, c): return num(df, f"{c}_home")
def sa(df, c): return num(df, f"{c}_away")

# convenience aggregates
def games14_sum(df): return sh(df,'games_last_14') + sa(df,'games_last_14')
def games7_sum(df): return sh(df,'games_last_7') + sa(df,'games_last_7')
def games4_sum(df): return sh(df,'games_last_4') + sa(df,'games_last_4')
def starter_sum(df): return num(df,'role_starter_share_l5_home') + num(df,'role_starter_share_l5_away')
def top3_sum(df): return num(df,'role_top3_share_l5_home') + num(df,'role_top3_share_l5_away')
def top1_avg(df): return (num(df,'role_top1_share_l5_home') + num(df,'role_top1_share_l5_away')) / 2.0
def hhi_sum(df): return num(df,'hhi_l5_home') + num(df,'hhi_l5_away')
def top3_std_sum(df): return num(df,'role_top3_share_std_l5_home') + num(df,'role_top3_share_std_l5_away')
def cont_avg(df): return (num(df,'continuity_prev_home') + num(df,'continuity_prev_away')) / 2.0
def depth_sum(df): return num(df,'n_used_l5_home') + num(df,'n_used_l5_away')

NEW_RULES = []
def R(name, fam, fn): NEW_RULES.append((name, fam, fn))

# ---- schedule density aggregates ----
R("sum games_last_14 >= 9", "sched_sum", lambda df: games14_sum(df) >= 9)
R("sum games_last_7 >= 5", "sched_sum", lambda df: games7_sum(df) >= 5)
R("sum games_last_4 >= 3", "sched_sum", lambda df: games4_sum(df) >= 3)
R("max team games_last_14 >= 7", "sched_sum", lambda df: np.maximum(sh(df,'games_last_14'), sa(df,'games_last_14')) >= 7)
R("min team games_last_14 >= 4", "sched_sum", lambda df: np.minimum(sh(df,'games_last_14'), sa(df,'games_last_14')) >= 4)
R("games_last_14 home-away diff >= 2", "sched_diff", lambda df: (sh(df,'games_last_14') - sa(df,'games_last_14')) >= 2)
R("games_last_7 home-away diff >= 2", "sched_diff", lambda df: (sh(df,'games_last_7') - sa(df,'games_last_7')) >= 2)
R("fav games_last_14 >= 6", "sched_team", lambda df: fav_col(df,'games_last_14') >= 6)
R("dog games_last_14 >= 6", "sched_team", lambda df: dog_col(df,'games_last_14') >= 6)
R("home games_last_4 >= 2", "sched_team", lambda df: sh(df,'games_last_4') >= 2)
R("away games_last_6 >= 3", "sched_team", lambda df: sa(df,'games_last_6') >= 3)

# ---- rest asymmetry exact / bounded ----
R("rest_days_home - rest_days_away in [1,2]", "rest_asym", lambda df: between((sh(df,'rest_days') - sa(df,'rest_days')).to_frame('x'),'x',1,3))
R("rest_days_away - rest_days_home in [1,2]", "rest_asym", lambda df: between((sa(df,'rest_days') - sh(df,'rest_days')).to_frame('x'),'x',1,3))
R("equal rest & both rest_days >= 5", "rest_asym", lambda df: (sh(df,'rest_days') == sa(df,'rest_days')) & (sh(df,'rest_days') >= 5))
R("equal rest & both rest_days <= 3", "rest_asym", lambda df: (sh(df,'rest_days') == sa(df,'rest_days')) & (sh(df,'rest_days') <= 3))
R("rest_diff_abs == 0", "rest_asym", lambda df: num(df,'rest_diff_abs') == 0)
R("rest_diff_abs == 1", "rest_asym", lambda df: num(df,'rest_diff_abs') == 1)
R("rest_diff_abs >= 4", "rest_asym", lambda df: num(df,'rest_diff_abs') >= 4)
R("min team rest_days >= 3", "rest_asym", lambda df: num(df,'min_rest_days') >= 3)
R("max team rest_days <= 5", "rest_asym", lambda df: num(df,'max_rest_days') <= 5)
R("min team rest_days <= 2", "rest_team", lambda df: num(df,'min_rest_days') <= 2)
R("fav rest_days <= 3", "rest_team", lambda df: num(df,'fav_rest_days') <= 3)
R("subject rest edge == +2 days", "subj_rest", lambda df: (num(df,'subj_rest_days') - num(df,'subj_opp_rest_days')) == 2)
R("subject rest edge == -2 days", "subj_rest", lambda df: (num(df,'subj_rest_days') - num(df,'subj_opp_rest_days')) == -2)
R("subject rest_days == 3", "subj_rest", lambda df: num(df,'subj_rest_days') == 3)
R("subject rest_days == 4", "subj_rest", lambda df: num(df,'subj_rest_days') == 4)
R("subject rest_days >= 6", "subj_rest", lambda df: num(df,'subj_rest_days') >= 6)
R("subject games_last_4 >= 3", "subj_sched", lambda df: num(df,'subj_games_last_4') >= 3)
R("subject games_last_4 <= 1", "subj_sched", lambda df: num(df,'subj_games_last_4') <= 1)
R("subject games_last_6 == 2", "subj_sched", lambda df: num(df,'subj_games_last_6') == 2)
R("subject games_last_6 >= 4", "subj_sched", lambda df: num(df,'subj_games_last_6') >= 4)

# ---- role aggregates / gaps / volatility ----
R("sum starter shares l5 >= 1.35", "role_sum", lambda df: starter_sum(df) >= 1.35)
R("sum starter shares l5 <= 1.20", "role_sum", lambda df: starter_sum(df) <= 1.20)
R("sum top3 shares l5 >= 1.20", "role_sum", lambda df: top3_sum(df) >= 1.20)
R("sum top3 shares l5 <= 1.00", "role_sum", lambda df: top3_sum(df) <= 1.00)
R("avg top1 share l5 >= 0.18", "role_top1", lambda df: top1_avg(df) >= 0.18)
R("fav top1 share l5 in [0.15,0.18)", "role_top1", lambda df: between(fav_col(df,'role_top1_share_l5').to_frame('x'),'x',0.15,0.18))
R("dog top1 share l5 in [0.15,0.18)", "role_top1", lambda df: between(dog_col(df,'role_top1_share_l5').to_frame('x'),'x',0.15,0.18))
R("top1 share gap fav-dog >= 0.03", "role_gap", lambda df: (fav_col(df,'role_top1_share_l5') - dog_col(df,'role_top1_share_l5')) >= 0.03)
R("top1 share gap dog-fav >= 0.03", "role_gap", lambda df: (dog_col(df,'role_top1_share_l5') - fav_col(df,'role_top1_share_l5')) >= 0.03)
R("top3 share gap fav-dog in [0.01,0.05)", "role_gap", lambda df: between((fav_col(df,'role_top3_share_l5') - dog_col(df,'role_top3_share_l5')).to_frame('x'),'x',0.01,0.05))
R("fav/dog HHI gap >= 0.02", "role_gap", lambda df: (fav_col(df,'hhi_l5') - dog_col(df,'hhi_l5')).abs() >= 0.02)
R("HHI sum l5 >= 0.27", "role_hhi", lambda df: hhi_sum(df) >= 0.27)
R("HHI sum l5 <= 0.22", "role_hhi", lambda df: hhi_sum(df) <= 0.22)
R("avg HHI l5 in [0.115,0.13)", "role_hhi", lambda df: between((hhi_sum(df)/2.0).to_frame('x'),'x',0.115,0.13))
R("fav HHI l5 >= 0.15", "role_hhi", lambda df: fav_col(df,'hhi_l5') >= 0.15)
R("dog HHI l5 >= 0.15", "role_hhi", lambda df: dog_col(df,'hhi_l5') >= 0.15)
R("fav HHI l5 <= 0.10", "role_hhi", lambda df: fav_col(df,'hhi_l5') <= 0.10)
R("dog HHI l5 <= 0.10", "role_hhi", lambda df: dog_col(df,'hhi_l5') <= 0.10)
R("avg starter-share volatility l5 <= 0.04", "role_vol", lambda df: ((num(df,'role_starter_share_std_l5_home') + num(df,'role_starter_share_std_l5_away')) / 2.0) <= 0.04)
R("max team starter-share volatility l5 >= 0.08", "role_vol", lambda df: np.maximum(num(df,'role_starter_share_std_l5_home'), num(df,'role_starter_share_std_l5_away')) >= 0.08)
R("min team starter-share volatility l5 <= 0.03", "role_vol", lambda df: np.minimum(num(df,'role_starter_share_std_l5_home'), num(df,'role_starter_share_std_l5_away')) <= 0.03)
R("sum top3-share volatility l5 >= 0.12", "role_vol", lambda df: top3_std_sum(df) >= 0.12)
R("avg continuity >= 0.90", "role_cont", lambda df: cont_avg(df) >= 0.90)
R("avg continuity <= 0.80", "role_cont", lambda df: cont_avg(df) <= 0.80)
R("continuity gap fav-dog >= 0.05", "role_cont", lambda df: (fav_col(df,'continuity_prev') - dog_col(df,'continuity_prev')) >= 0.05)
R("continuity gap dog-fav >= 0.05", "role_cont", lambda df: (dog_col(df,'continuity_prev') - fav_col(df,'continuity_prev')) >= 0.05)
R("both teams continuity < 0.90", "role_cont", lambda df: (num(df,'continuity_prev_home') < 0.90) & (num(df,'continuity_prev_away') < 0.90))
R("fav depth l5 in [8,10)", "role_depth", lambda df: between(fav_col(df,'n_used_l5').to_frame('x'),'x',8,10))
R("dog depth l5 in [9,11)", "role_depth", lambda df: between(dog_col(df,'n_used_l5').to_frame('x'),'x',9,11))
R("avg depth l5 in [10,12)", "role_depth", lambda df: between((depth_sum(df)/2.0).to_frame('x'),'x',10,12))
R("depth sum l5 >= 24", "role_depth", lambda df: depth_sum(df) >= 24)
R("depth sum l5 <= 16", "role_depth", lambda df: depth_sum(df) <= 16)
R("fav top3 share l5 in [0.45,0.55)", "role_top3", lambda df: between(fav_col(df,'role_top3_share_l5').to_frame('x'),'x',0.45,0.55))
R("dog top3 share l5 in [0.45,0.55)", "role_top3", lambda df: between(dog_col(df,'role_top3_share_l5').to_frame('x'),'x',0.45,0.55))

# ---- prior form sums / gaps ----
R("fav prior margin_avg - dog prior margin_avg <= -10", "form_gap", lambda df: (fav_col(df,'prior_margin_avg') - dog_col(df,'prior_margin_avg')) <= -10)
R("fav prior win pct + dog prior win pct >= 1.20", "form_sum", lambda df: (num(df,'fan_win_ph') if False else (num(df,'prior_win_pct_home') + num(df,'prior_win_pct_away'))) >= 1.20)
R("fav prior win pct + dog prior win pct <= 0.80", "form_sum", lambda df: (num(df,'prior_win_pct_home') + num(df,'prior_win_pct_away')) <= 0.80)
R("fav prior total l10 + dog prior total l10 >= 300", "form_sum", lambda df: (num(df,'prior_total_l10_home') + num(df,'prior_total_l10_away')) >= 300)
R("fav prior total l10 + dog prior total l10 <= 270", "form_sum", lambda df: (num(df,'prior_total_l10_home') + num(df,'prior_total_l10_away')) <= 270)
R("fav prior win pct in [0.40,0.60)", "form_band", lambda df: between(fav_col(df,'prior_win_pct').to_frame('x'),'x',0.40,0.60))
R("dog prior win pct in [0.40,0.60)", "form_band", lambda df: between(dog_col(df,'prior_win_pct').to_frame('x'),'x',0.40,0.60))
R("away prior margin_avg >= 8", "form_ha", lambda df: num(df,'prior_margin_avg_away') >= 8)
R("home prior margin_avg <= -6", "form_ha", lambda df: num(df,'prior_margin_avg_home') <= -6)
R("fav prior margin l10 in [-4,4)", "form_band", lambda df: between(fav_col(df,'prior_margin_l10').to_frame('x'),'x',-4,4))
R("dog prior margin l10 in [-4,4)", "form_band", lambda df: between(dog_col(df,'prior_margin_l10').to_frame('x'),'x',-4,4))
R("fav opp prior margin l10 - dog opp prior margin l10 >= 10", "form_gap", lambda df: (fav_col(df,'opp_prior_margin_l10') - dog_col(df,'opp_prior_margin_l10')) >= 10)
R("fav opp prior win pct - dog opp prior win pct >= 0.20", "form_gap", lambda df: (fav_col(df,'opp_prior_win_pct') - dog_col(df,'opp_prior_win_pct')) >= 0.20)
R("subject prior win pct <= 0.35", "subj_form", lambda df: num(df,'subj_prior_win_pct') <= 0.35)
R("subject prior total l10 >= 150", "subj_form", lambda df: num(df,'subj_prior_total_l10') >= 150)
R("subject prior margin_avg <= -6", "subj_form", lambda df: num(df,'subj_prior_margin_avg') <= -6)
R("subject opp prior margin l10 >= 8", "subj_form", lambda df: num(df,'subj_opp_prior_margin_l10') >= 8)
R("subject opp prior win pct >= 0.65", "subj_form", lambda df: num(df,'subj_opp_prior_win_pct') >= 0.65)

# ---- blowout / line interior and interactions ----
R("expected_margin_fav in [15,22)", "blowout_band", lambda df: between(df,'expected_margin_fav',15,22))
R("expected_margin_fav >= 22", "blowout_band", lambda df: num(df,'expected_margin_fav') >= 22)
R("expected_total in [140,150)", "line_band", lambda df: between(df,'expected_total',140,150))
R("expected_total in [150,160)", "line_band", lambda df: between(df,'expected_total',150,160))
R("total_line in [130,150)", "line_band", lambda df: between(df,'total_line',130,150))
R("spread_line in [3,6)", "line_band", lambda df: between(df,'spread_line',3,6))
R("|expected_margin - spread_line| in [1,3)", "line_gap", lambda df: between((num(df,'expected_margin_fav') - num(df,'spread_line')).abs().to_frame('x'),'x',1,3))
R("expected_margin_fav >= 12 & any b2b", "interaction_fatigue", lambda df: (num(df,'expected_margin_fav') >= 12) & (num(df,'any_b2b') == 1))
R("expected_margin_fav <= 5 & any b2b", "interaction_fatigue", lambda df: (num(df,'expected_margin_fav') <= 5) & (num(df,'any_b2b') == 1))
R("expected_margin_fav >= 12 & rest_diff_abs >= 2", "interaction_fatigue", lambda df: (num(df,'expected_margin_fav') >= 12) & (num(df,'rest_diff_abs') >= 2))
R("expected_margin_fav <= 5 & rest_diff_abs >= 2", "interaction_fatigue", lambda df: (num(df,'expected_margin_fav') <= 5) & (num(df,'rest_diff_abs') >= 2))
R("expected_margin_fav >= 12 & dog b2b", "interaction_fatigue", lambda df: (num(df,'expected_margin_fav') >= 12) & (num(df,'dog_b2b') == 1))
R("expected_margin_fav >= 12 & fav b2b", "interaction_fatigue", lambda df: (num(df,'expected_margin_fav') >= 12) & (num(df,'fav_b2b') == 1))
R("expected_total >= 160 & sum starter shares l5 >= 1.30", "interaction_role", lambda df: (num(df,'expected_total') >= 160) & (starter_sum(df) >= 1.30))
R("expected_total <= 135 & sum starter shares l5 <= 1.20", "interaction_role", lambda df: (num(df,'expected_total') <= 135) & (starter_sum(df) <= 1.20))
R("expected_margin_fav >= 12 & avg depth l5 >= 12", "interaction_role", lambda df: (num(df,'expected_margin_fav') >= 12) & ((depth_sum(df)/2.0) >= 12))
R("expected_margin_fav <= 5 & avg depth l5 <= 10", "interaction_role", lambda df: (num(df,'expected_margin_fav') <= 5) & ((depth_sum(df)/2.0) <= 10))

# ---- market / price interactions ----
def mkt(df):
    return df['mkt_norm'].astype(str) if 'mkt_norm' in df.columns else pd.Series('', index=df.index)
def is_total(df): return mkt(df) == 'total'
def is_spread(df): return mkt(df) == 'spread'
def is_ml(df): return mkt(df) == 'moneyline'

R("price 0.82-0.88 & no team b2b", "interaction_price", lambda df: (num(df,'price') >= 0.82) & (num(df,'price') < 0.88) & (num(df,'any_b2b') == 0))
R("price 0.88-0.92 & any team three-in-four", "interaction_price", lambda df: (num(df,'price') >= 0.88) & (num(df,'price') < 0.92) & (num(df,'any_three_in_four') == 1))
R("price 0.80-0.85 & subject team fav & no team b2b", "interaction_price", lambda df: (num(df,'price') >= 0.80) & (num(df,'price') < 0.85) & (num(df,'subject_is_fav') == 1) & (num(df,'any_b2b') == 0))
R("moneyline & dog b2b", "interaction_market", lambda df: is_ml(df) & (num(df,'dog_b2b') == 1))
R("moneyline & any team three-in-four", "interaction_market", lambda df: is_ml(df) & (num(df,'any_three_in_four') == 1))
R("spread leg & fav b2b", "interaction_market", lambda df: is_spread(df) & (num(df,'fav_b2b') == 1))
R("spread leg & any team three-in-four", "interaction_market", lambda df: is_spread(df) & (num(df,'any_three_in_four') == 1))
R("spread leg & dog rest_days <= 2", "interaction_market", lambda df: is_spread(df) & (num(df,'dog_rest_days') <= 2))
R("total leg & expected_margin_fav <= 3", "interaction_market", lambda df: is_total(df) & (num(df,'expected_margin_fav') <= 3))
R("total leg & both teams rest_days >= 5", "interaction_market", lambda df: is_total(df) & (num(df,'rest_days_home') >= 5) & (num(df,'rest_days_away') >= 5))
R("total leg & sum games_last_14 >= 8", "interaction_market", lambda df: is_total(df) & (games14_sum(df) >= 8))
R("side == no & no team b2b", "interaction_side", lambda df: (df.get('side', pd.Series('', index=df.index)).astype(str).str.lower() == 'no') & (num(df,'any_b2b') == 0))
R("side == yes & no team three-in-four", "interaction_side", lambda df: (df.get('side', pd.Series('', index=df.index)).astype(str).str.lower() == 'yes') & (num(df,'any_three_in_four') == 0))
R("total leg & fav top3 share l5 >= 0.55", "interaction_market", lambda df: is_total(df) & (fav_col(df,'role_top3_share_l5') >= 0.55))
R("moneyline & sum starter shares l5 <= 1.25", "interaction_market", lambda df: is_ml(df) & (starter_sum(df) <= 1.25))

def assign_mkt(df):
    s = None
    if 'stat_family' in df.columns:  # kalshi
        s = df['stat_family'].astype(str).str.lower().map({'ml':'moneyline'}).fillna(df['stat_family'].astype(str).str.lower())
    elif 'mtype' in df.columns:  # real
        s = df['mtype'].astype(str).str.lower()
    elif 'market' in df.columns:  # fs
        s = df['market'].astype(str).str.lower()
    if s is None:
        s = pd.Series('', index=df.index)
    df['mkt_norm'] = s
    return df

def load_cache(path, extra=()):
    import pyarrow.parquet as pq
    avail = set(pq.read_schema(path).names)
    cols = [c for c in dict.fromkeys(['game_key','game_id','slate_date','hit','price','fold','spread_line','total_line','side','stat_family','mtype','market','subject_team']
            + GAME_COLS + ['subj_'+c for c in SUBJ_COLS] + list(extra)) if c in avail]
    d = pd.read_parquet(path, columns=cols)
    d = d[(d['price'] >= BAND_LO) & (d['price'] < BAND_HI)].copy()
    d['hit'] = pd.to_numeric(d['hit'], errors='coerce')
    d['price'] = pd.to_numeric(d['price'], errors='coerce')
    d = assign_mkt(d)
    return d

_SCHED = None
_TG = None

def _sched_tables():
    global _SCHED, _TG
    if _SCHED is not None:
        return _SCHED, _TG
    tg = pd.read_parquet(PREV + '/cache_team_games.parquet')
    tg['game_id'] = tg['game_id'].astype(str)
    tg['team'] = tg['team'].astype(str)
    _TG = tg
    sc_cols = ['games_last_4', 'games_last_6']
    h = tg[tg['home_away'] == 'home'][['game_id'] + sc_cols].rename(
        columns={c: c + '_home' for c in sc_cols}).drop_duplicates('game_id')
    a = tg[tg['home_away'] == 'away'][['game_id'] + sc_cols].rename(
        columns={c: c + '_away' for c in sc_cols}).drop_duplicates('game_id')
    _SCHED = h.merge(a, on='game_id', how='outer')
    return _SCHED, _TG

def add_schedule_and_subject(df, gid_col='game_id', sid_col=None):
    sched, tg = _sched_tables()
    df = df.copy()
    df['_gid'] = df[gid_col].astype(str)
    sched2 = sched.rename(columns={'game_id': '_gid'})
    add_cols = [c for c in sched2.columns if c not in df.columns]
    df = df.merge(sched2[['_gid'] + add_cols], on='_gid', how='left')
    if sid_col is not None and sid_col in df.columns:
        sc_all = ['games_last_4','games_last_6','prior_margin_avg','opp_prior_margin_l10','opp_prior_win_pct']
        sc = [c for c in sc_all if ('subj_' + c) not in df.columns]
        if not sc:
            return df
        t = tg[['game_id','team'] + sc].copy()
        t = t.rename(columns={c: 'subj_' + c for c in sc}).rename(columns={'game_id': '_gid', 'team': '_sid'})
        t = t.drop_duplicates(['_gid', '_sid'])
        df['_sid'] = df[sid_col].astype(str)
        df = df.merge(t, on=['_gid','_sid'], how='left')
    return df

def load_holdout():
    h = pd.read_parquet(os.path.join(ROOT, 'research/gb200_zero_miss/ncaab/holdout_priced_legs.parquet'))
    h = h[(h['ask'] >= BAND_LO) & (h['ask'] < BAND_HI)].copy()
    h['game_key'] = h['gid'].astype(str); h['slate_date'] = h['gd'].astype(str)
    h['hit'] = pd.to_numeric(h['y'], errors='coerce'); h['price'] = pd.to_numeric(h['ask'], errors='coerce')
    h['side'] = h['side'].astype(str).str.lower()
    h['mkt_norm'] = h['kind'].astype(str).str.lower().map({'game':'moneyline'}).fillna(
        h['kind'].astype(str).str.lower())
    ln = pd.to_numeric(h['line'], errors='coerce')
    h['spread_line'] = np.where(h['mkt_norm'] == 'spread', ln.abs(), np.nan)
    h['total_line'] = np.where(h['mkt_norm'] == 'total', ln, np.nan)
    g = pd.read_parquet(PREV + '/cache_games.parquet')
    g['game_id'] = g['game_id'].astype(str)
    g = g.drop_duplicates('game_id')
    gcols = list(dict.fromkeys([c for c in ['game_id','fav_team','dog_team','fav_is_home','home_abbreviation','away_abbreviation'] + GAME_COLS if c in g.columns]))
    h['gid'] = h['gid'].astype(str)
    g2 = g[gcols].copy(); g2['gid'] = g2['game_id'].astype(str)
    h = h.merge(g2.drop(columns=['game_id']), on='gid', how='left')
    subj_team = np.where(h['mkt_norm'].isin(['spread','moneyline']),
                         np.where(h['team'].astype(str) == 'home', h['home_abbreviation'], h['away_abbreviation']), None)
    h['subj_team'] = pd.Series(subj_team, index=h.index)
    tg = _TG if _TG is not None else pd.read_parquet(PREV + '/cache_team_games.parquet')
    tcols = [c for c in ['game_id','team'] + SUBJ_COLS if c in tg.columns]
    tg2 = tg[tcols].copy()
    tg2['game_id'] = tg2['game_id'].astype(str); tg2['team'] = tg2['team'].astype(str)
    tg2 = tg2.rename(columns={c: 'subj_' + c for c in SUBJ_COLS if c in tg2.columns})
    tg2 = tg2.rename(columns={'game_id': 'subj_game_id', 'team': 'subj_team'})
    h['subj_team'] = h['subj_team'].astype(str)
    h = h.merge(tg2.drop_duplicates(['subj_game_id', 'subj_team']),
                left_on=['gid', 'subj_team'], right_on=['subj_game_id', 'subj_team'], how='left')
    h['game_id'] = h['gid'].astype(str)
    h = add_schedule_and_subject(h, gid_col='gid', sid_col='subj_team')
    return h

def eval_universe(df, universe, folds):
    rows = []
    for i, (name, fam, fn) in enumerate(NEW_RULES, 1):
        mask = mask_of(df, fn)
        s = C.summarize(df, mask, cluster_game='game_key', cluster_date='slate_date', folds=folds)
        diff, p_diff = C.cluster_p_diff(df, mask, cluster='game_key')
        row = {'variant_id': f'{universe}_{i:03d}', 'universe': universe, 'sport': 'NCAAB',
               'rule': name, 'family': fam, 'n': s['n'], 'games': s['games'], 'dates': s['dates'],
               'hits': s['hits'], 'hit': s['hit'], 'price': s['price'], 'edge': s['edge'],
               'wilson_lo': s['wilson_lo'], 'p_game': s['p_game'], 'p_date': s['p_date'],
               'p_binom': s['p_binom'], 'p_cons': s['p_cons'], 'diff_vs_rest': diff, 'p_diff': p_diff,
               'fold_stable': s['fold_stable'], 'fold_n_valid': s['fold_n_valid'],
               'fold_same_sign': s['fold_same_sign'], 'fold_min_edge': s['fold_min_edge']}
        for f in folds:
            fd = s['folds'].get(str(f), {}) if isinstance(s['folds'], dict) else {}
            row[f'fold{int(f)}_n'] = fd.get('n', 0); row[f'fold{int(f)}_hit'] = fd.get('hit')
            row[f'fold{int(f)}_price'] = fd.get('price'); row[f'fold{int(f)}_edge'] = fd.get('edge')
        rows.append(row)
    led = pd.DataFrame(rows); m = len(led)
    qv, bh = C.bh_pass(led['p_cons'].values, q=0.10)
    led['bh_q'] = qv; led['bh_pass_q10'] = bh
    led['bonf_pass_05'] = pd.to_numeric(led['p_cons'], errors='coerce').values <= (0.05 / max(m,1))
    qd, bhd = C.bh_pass(led['diff_vs_rest'].values, q=0.10)
    led['diff_q'] = qd; led['diff_bh_pass_q10'] = bhd
    led['diff_bonf_pass_05'] = pd.to_numeric(led['diff_vs_rest'], errors='coerce').values <= (0.05 / max(m,1))
    def is_cand(r):
        return bool((r['n'] >= 100) and (r['dates'] >= 5) and (r['games'] >= 30)
                    and bool(r['bh_pass_q10']) and bool(r['fold_stable'])
                    and pd.notna(r['edge']) and abs(r['edge']) >= 0.01)
    led['candidate_pool'] = led.apply(is_cand, axis=1)
    return led

def main():
    prior = set()
    for f in [PREV+'/discovery_ledger.csv', PREV+'/kalshi_discovery_ledger.csv',
              PREV+'/fs_supporting_ledger.csv',
              '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill_work/redteam_ledger.csv',
              '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill2_work/refill2_ledger.csv',
              '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R1_refill3_work/refill3_ledger.csv',
              '/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-023-R2_work/refill4_ledger.csv']:
        d = pd.read_csv(f, usecols=['rule'])
        prior.update(d['rule'].astype(str).str.strip())
    new_names = [n for n,_,_ in NEW_RULES]
    coll = [n for n in new_names if n in prior]
    print('prior unique rule names:', len(prior), '| new rules:', len(new_names), '| collisions:', coll if coll else 'none')
    assert not coll, coll
    assert len(new_names) == len(set(new_names)), 'duplicate new rule names'

    real = load_cache(PREV+'/cache_real_cbb.parquet', extra=['is_holdout'])
    real = add_schedule_and_subject(real, gid_col='game_id', sid_col='subject_team')
    real_disc = real[real['is_holdout'] == 0].copy()
    kal = load_cache(PREV+'/cache_kalshi_cbb.parquet')
    kal = add_schedule_and_subject(kal, gid_col='game_id', sid_col='subject_team')
    fs = load_cache(PREV+'/cache_fs_cbb.parquet')
    fs = add_schedule_and_subject(fs, gid_col='game_id', sid_col=None)
    fs_raw = pd.read_parquet(PREV+'/cache_fs_cbb.parquet', columns=['fair','ask','price'])
    fs_raw = fs_raw[(fs_raw['price'] >= BAND_LO) & (fs_raw['price'] < BAND_HI)]
    fs_fair_lt_ask = float((fs_raw['fair'] < fs_raw['ask']).mean()) if len(fs_raw) else None
    print('discovery n: real_disc=%d kalshi=%d fs=%d | fs fair<ask frac=%.3f' % (
        len(real_disc), len(kal), len(fs), fs_fair_lt_ask))

    led_real = eval_universe(real_disc, 'real', (1,2,3))
    led_kal = eval_universe(kal, 'kalshi', (1,2,3))
    led_fs = eval_universe(fs, 'fs', (1,2))
    led = pd.concat([led_real, led_kal, led_fs], ignore_index=True)
    led.to_csv(os.path.join(WORK,'refill5_ledger.csv'), index=False)
    with open(os.path.join(WORK,'refill5_ledger.jsonl'),'w') as fh:
        for _, r in led.iterrows():
            fh.write(json.dumps(C.clean_json(r.to_dict())) + '\n')
    for u in ['real','kalshi','fs']:
        sub = led[led['universe']==u]
        dfu = {'real': real_disc, 'kalshi': kal, 'fs': fs}[u]
        print('%s: variants=%d bh_pass=%d bonf=%d fold_stable=%d candidates=%d | base n=%d hit=%.4f price=%.4f edge_pp=%.2f' % (
            u, len(sub), int(sub['bh_pass_q10'].sum()), int(sub['bonf_pass_05'].sum()),
            int(sub['fold_stable'].sum()), int(sub['candidate_pool'].sum()),
            len(dfu), dfu['hit'].mean(), dfu['price'].mean(), 100*(dfu['hit'].mean()-dfu['price'].mean())))

    cand_rows = led[led['candidate_pool'] == True]
    frozen = cand_rows[['variant_id','universe','rule','family','n','games','dates','hit','price','edge']].to_dict('records')
    with open(os.path.join(WORK,'frozen_candidates.json'),'w') as f:
        json.dump({'criteria':'n>=100 & dates>=5 & games>=30 & BH q<=0.10 (within universe) & fold-stable & |edge|>=1pp',
                   'n_frozen': len(frozen), 'frozen': frozen}, f, indent=1)
    print('frozen candidates:', len(frozen))

    # ---- HOLDOUT scored once ----
    hold = load_holdout()
    print('holdout band n=%d games=%d dates=%s hit=%.4f price=%.4f subj_matched=%d' % (
        len(hold), hold['game_key'].nunique(), sorted(hold['slate_date'].dropna().unique().tolist()),
        hold['hit'].mean(), hold['price'].mean(), int(hold['subj_rest_days'].notna().sum())))
    rows = []
    for i,(name,fam,fn) in enumerate(NEW_RULES,1):
        s = C.summarize(hold, mask_of(hold,fn), cluster_game='game_key', cluster_date='slate_date', folds=())
        rows.append({'variant_id': f'hold_{i:03d}', 'rule': name, 'family': fam, 'n': s['n'], 'games': s['games'],
                     'dates': s['dates'], 'hits': s['hits'], 'hit': s['hit'], 'price': s['price'],
                     'edge': s['edge'], 'p_cons': s['p_cons']})
    hold_stats = pd.DataFrame(rows)
    hold_stats.to_csv(os.path.join(WORK,'refill5_holdout.csv'), index=False)
    hold_map = {r['rule']: r for _,r in hold_stats.iterrows()}

    cand_out = []
    for _, r in cand_rows.iterrows():
        h = hold_map.get(r['rule'])
        rec = {'rule': r['rule'], 'family': r['family'], 'disc_universe': r['universe'],
               'disc_variant_id': r['variant_id'], 'disc_n': int(r['n']), 'disc_games': int(r['games']),
               'disc_dates': int(r['dates']), 'disc_hits': int(r['hits']), 'disc_hit': r['hit'],
               'disc_price': r['price'], 'disc_edge_pp': None if pd.isna(r['edge']) else round(r['edge']*100,3),
               'disc_fold_stable': bool(r['fold_stable']), 'disc_fold_n_valid': int(r['fold_n_valid']),
               'disc_fold_same_sign': int(r['fold_same_sign']), 'bh_q': None if pd.isna(r['bh_q']) else round(r['bh_q'],4),
               'bh_pass_q10': bool(r['bh_pass_q10']),
               'hold_n': None if h is None else int(h['n']), 'hold_games': None if h is None else int(h['games']),
               'hold_dates': None if h is None else int(h['dates']), 'hold_hits': None if h is None else int(h['hits']),
               'hold_hit': None if h is None else h['hit'], 'hold_price': None if h is None else h['price'],
               'hold_edge_pp': None if h is None or pd.isna(h['edge']) else round(h['edge']*100,3)}
        if h is None or h['n'] < 30 or h['dates'] < 2:
            rec['verdict'] = 'INCONCLUSIVE'
        elif pd.notna(r['edge']) and pd.notna(h['edge']) and np.sign(h['edge']) == np.sign(r['edge']) and abs(h['edge']) >= 0.005:
            rec['verdict'] = 'CONFIRMED'
        else:
            rec['verdict'] = 'NOT CONFIRMED'
        rec['disc_positive_edge'] = bool(pd.notna(r['edge']) and r['edge'] > 0)
        cand_out.append(rec)
    cands_df = pd.DataFrame(cand_out)
    cands_df.to_csv(os.path.join(WORK,'refill5_candidates.csv'), index=False)

    # ---- red-team crosstabs on kalshi discovery and holdout (descriptive) ----
    ct_rules = [
        ('sum_games_last_14_ge_9', lambda df: games14_sum(df) >= 9),
        ('sum_games_last_7_ge_5', lambda df: games7_sum(df) >= 5),
        ('sum_starter_shares_ge_135', lambda df: starter_sum(df) >= 1.35),
        ('sum_starter_shares_le_120', lambda df: starter_sum(df) <= 1.20),
        ('hhi_sum_ge_027', lambda df: hhi_sum(df) >= 0.27),
        ('cont_avg_le_080', lambda df: cont_avg(df) <= 0.80),
        ('expected_margin_ge_15', lambda df: num(df,'expected_margin_fav') >= 15),
        ('expected_margin_le_5', lambda df: num(df,'expected_margin_fav') <= 5),
    ]
    ct_rows = []
    for uname, d in [('kalshi', kal), ('holdout', hold)]:
        base = {'n': len(d), 'hit': d['hit'].mean(), 'price': d['price'].mean(),
                'edge_pp': 100*(d['hit'].mean()-d['price'].mean())}
        for name, fn in ct_rules:
            m = mask_of(d, fn)
            s = C.summarize(d, m, cluster_game='game_key', cluster_date='slate_date', folds=())
            ct_rows.append({'universe': uname, 'group': name, 'flagged': True,
                            'n': s['n'], 'hit': s['hit'], 'price': s['price'],
                            'edge_pp': None if s['edge'] is None else round(100*s['edge'],3)})
        ct_rows.append({'universe': uname, 'group': 'baseline', 'flagged': False,
                        'n': base['n'], 'hit': base['hit'], 'price': base['price'],
                        'edge_pp': round(base['edge_pp'],3)})
    pd.DataFrame(ct_rows).to_csv(os.path.join(WORK,'refill5_redteam_crosstabs.csv'), index=False)

    summary = {'lane':'GB200-023','run':'00_FBQ-GB200-023-R3','sport':'NCAAB','band':[BAND_LO,BAND_HI],
      'prior_unique_rule_names_checked': len(prior), 'new_rule_count': len(NEW_RULES),
      'collisions_with_prior': coll, 'total_variant_universe_evaluations': int(len(led)),
      'fs_fair_lt_ask_frac': fs_fair_lt_ask,
      'per_universe': {u:{'n_variants': int((led['universe']==u).sum()),
        'n_bh_pass_q10': int(led.loc[led['universe']==u,'bh_pass_q10'].sum()),
        'n_bonf_pass': int(led.loc[led['universe']==u,'bonf_pass_05'].sum()),
        'n_diff_bh_pass': int(led.loc[led['universe']==u,'diff_bh_pass_q10'].sum()),
        'n_fold_stable': int(led.loc[led['universe']==u,'fold_stable'].sum()),
        'n_candidate_pool': int(led.loc[led['universe']==u,'candidate_pool'].sum())} for u in ['real','kalshi','fs']},
      'discovery_n': {'real': int(len(real_disc)), 'kalshi': int(len(kal)), 'fs': int(len(fs))},
      'holdout_universe': {'n_rows': int(len(hold)), 'dates': sorted(hold['slate_date'].dropna().unique().tolist()),
                           'games': int(hold['game_key'].nunique()),
                           'subject_feature_rows': int(hold['subj_rest_days'].notna().sum())},
      'n_candidates_frozen': int(len(cands_df)),
      'candidate_verdict_counts': {v: int((cands_df['verdict']==v).sum()) for v in ['CONFIRMED','NOT CONFIRMED','INCONCLUSIVE']} if len(cands_df) else {},
      'n_candidates_positive_edge': int(cands_df['disc_positive_edge'].sum()) if len(cands_df) else 0,
      'new_rule_names': new_names,
      'wrote_holdout_redteam_crosstabs': True}
    with open(os.path.join(WORK,'refill5_summary.json'),'w') as f:
        json.dump(C.clean_json(summary), f, indent=1)
    print('candidates table:')
    print(cands_df[['rule','disc_n','disc_hit','disc_price','disc_edge_pp','hold_n','hold_hit','hold_price','hold_edge_pp','verdict']].to_string(index=False) if len(cands_df) else '(none)')
    print('done')

if __name__ == '__main__':
    main()
