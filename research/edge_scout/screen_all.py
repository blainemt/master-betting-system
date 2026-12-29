"""Edge Scout: build idea_bank.jsonl (~1000 ideas) and run the cheap screen with BH FDR (q=0.10).
Run: cd /workspace/master-betting && nice -n 15 python3 research/edge_scout/screen_all.py
Read-only inputs (explicit paths only, see edge_lib.py). Writes only research/edge_scout/{idea_bank.jsonl,screen_results.csv,screen_summary.json}.
"""
import json, os, re, sys, math, itertools
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edge_lib as E

OUT = os.path.dirname(os.path.abspath(__file__))
ROOT = E.ROOT
Q = 0.10

# ---------------------------------------------------------------- existing ideas (dedupe)
IDEAS = [json.loads(l) for l in open(os.path.join(ROOT, 'research/ideas/ideas.jsonl')) if l.strip()]
for i in IDEAS:
    i['_txt'] = (str(i.get('title', '')) + ' ' + str(i.get('hypothesis', '')) + ' ' + str(i.get('test', ''))).lower()
    i['_short'] = 'IDEA-' + str(i['id']).split('-')[-1]


def dedupe(kws, ctx=()):
    """Existing ideas whose title/hypothesis/test mention any factor keyword (and a context keyword when given)."""
    if not kws: return []
    hits = []
    for i in IDEAS:
        t = i['_txt']
        if any(k in t for k in kws) and (not ctx or any(c in t for c in ctx)):
            hits.append(i['_short'])
    return hits[:4]

# ---------------------------------------------------------------- model feature usage (read from model code, read-only)
# Served NBA model nba-p0-cv-selected: models/v2/nba/README_v2.md + v3_features.py (minutes means/EWMA/std, starter rate,
# capped rest, b2b, home, usage share, team/opp pace, per-36 rates, opp position-group allowance, three_in_four, travel_km,
# missing_minutes/rotation/usage from explicit OUT statuses, starter_projection_change; blowout_prob adjustment in predict_daily).
# NHL served model models/nhl.py (rates + home only). NFL models/nfl.py (home). Kalshi legs: cal_p via engine/alt_ladder.
MU = {
 'b2b': 'yes (NBA v2/v3: b2b)', 'three_in_four': 'yes (NBA v3: three_in_four)', 'four_in_six': 'partial (rest capped, three_in_four)',
 'rest3plus': 'yes (NBA v2: capped rest)', 'rest_disadv': 'partial (own rest only, no opp rest)', 'rest_adv': 'partial (own rest only)',
 'opp_b2b': 'no', 'long_trip': 'partial (travel_km only)', 'home_after_long_trip': 'no', 'tz_east': 'no', 'tz_west': 'no',
 'altitude_visitor': 'no', 'altitude_2nd_night': 'no', 'day_after_ot': 'no', 'early_tip': 'no', 'first_back': 'no (minutes EWMA only)',
 'travel_far': 'yes (NBA v3: travel_km)', 'home': 'yes (NBA v2: home)', 'road': 'yes (NBA v2: home)',
 'taller_than_pos_def': 'no', 'shorter_than_pos_def': 'no', 'team_taller': 'no', 'team_shorter': 'no',
 'bad_def': 'partial (opp position-group allowance, not def rating)', 'good_def': 'partial (opp position-group allowance)',
 'fast_clash': 'yes (NBA v2: team/opp pace)', 'slow_clash': 'yes (NBA v2: team/opp pace)', 'pace_mismatch': 'partial (pace levels only)',
 'dvp_soft': 'yes (NBA v2: opp position-group counts per poss)', 'dvp_tough': 'yes (NBA v2: opp position-group counts)',
 'opp_weak_dreb': 'partial (pos-group reb allowed)', 'opp_strong_dreb': 'partial', 'opp_allows_3pa': 'partial', 'opp_allows_ast': 'partial',
 'opp_fta_allowed_hi': 'no', 'opp_forces_tov': 'no', 'opp_blk_hi': 'no',
 'crew_tight': 'no', 'crew_loose': 'no', 'crew_x_fta_hi': 'no',
 'vacated_big': 'yes (NBA v3: missing_minutes/usage, explicit OUT only)', 'vacated_same_pos_hi': 'partial (missing_rotation)',
 'opp_vacated_big': 'no', 'foul_prone': 'no', 'blowout_team': 'partial (blowout_prob adjustment)', 'pull_when_leading': 'partial (blowout_prob)',
 'low_minutes_role': 'yes (minutes EWMA)', 'bench_close_known': 'partial (starter_rate, starter_projection_change)',
 'national_tv': 'no', 'star': 'no', 'revenge_former_team': 'no', 'late_season_april': 'no', 'young': 'no', 'veteran': 'no', 'weekend': 'no',
 'hot_form': 'partial (EWMA3/5 rates)', 'cold_form': 'partial (EWMA3/5 rates)', 'outlier_hi_prev': 'partial (EWMA)', 'outlier_lo_prev': 'partial (EWMA)',
 'streak_over2': 'no', 'streak_under2': 'no', 'line_up_vs_prev': 'no', 'line_down_vs_prev': 'no',
 'sharp_likes_over': 'no (book prices not a model input)', 'sharp_likes_under': 'no', 'sharp_soft_over': 'no', 'sharp_soft_under': 'no',
 'line_high_vs_avg': 'partial (model mean vs line is the model itself)', 'line_low_vs_avg': 'partial', 'low_profile': 'no', 'few_books': 'no',
}
FT_MU = 'n/a (market slice of served model legs; cal_p from engine/alt_ladder.py)'

# ---------------------------------------------------------------- factor catalog for NBA props
# (name, group, family, expr(df, qs) -> mask, markets, hypothesis text, dedupe kws, clock)
ALLM = ['all', 'player_points', 'player_rebounds', 'player_assists', 'player_threes']
def qcol(c, hi=True, p=0.8):
    return lambda d, qs: (d[c] >= qs[(c, p)]) if hi else (d[c] <= qs[(c, round(1 - p, 2))])
NBA_F = [
 ('b2b', 'schedule', 'stats', lambda d, q: d.b2b == 1, ALLM, 'second night of a back-to-back moves props', ['back-to-back', 'b2b'], 'pregame'),
 ('three_in_four', 'schedule', 'stats', lambda d, q: d.three_in_four == 1, ALLM, '3 games in 4 nights fatigue', ['3-in-4', 'three_in_four', '3 in 4'], 'pregame'),
 ('four_in_six', 'schedule', 'stats', lambda d, q: d.four_in_six == 1, ['all'], '4 in 6 nights fatigue', ['4-in-6', 'four_in_six'], 'pregame'),
 ('rest3plus', 'schedule', 'stats', lambda d, q: d.rest_days >= 3, ALLM, '3+ days rest (rust or freshness)', ['rest'], 'pregame'),
 ('rest_disadv', 'schedule', 'stats', lambda d, q: d.rest_adv <= -1, ALLM, 'opponent more rested', ['rest advantage', 'rest_adv', 'rest edge'], 'pregame'),
 ('rest_adv', 'schedule', 'stats', lambda d, q: d.rest_adv >= 1, ALLM, 'player team more rested', ['rest advantage', 'rest_adv', 'rest edge'], 'pregame'),
 ('opp_b2b', 'schedule', 'stats', lambda d, q: d.opp_b2b == 1, ALLM, 'opponent on a back-to-back (tired defense)', ['back-to-back', 'b2b'], 'pregame'),
 ('long_trip', 'schedule', 'stats', lambda d, q: d.trip_game_no >= 4, ALLM, '4th+ game of a road trip', ['road trip', 'trip_game'], 'pregame'),
 ('home_after_long_trip', 'schedule', 'stats', lambda d, q: d.home_after_trip_len >= 4, ['all'], 'first home game after 4+ game trip (letdown)', ['road trip', 'homecoming'], 'pregame'),
 ('tz_east', 'schedule', 'stats', lambda d, q: d.tz_shift >= 2, ALLM, 'moved 2+ time zones east', ['time zone', 'tz_', 'jet lag', 'body clock'], 'pregame'),
 ('tz_west', 'schedule', 'stats', lambda d, q: d.tz_shift <= -2, ALLM, 'moved 2+ time zones west', ['time zone', 'tz_', 'jet lag', 'body clock'], 'pregame'),
 ('altitude_visitor', 'schedule', 'stats', lambda d, q: d.altitude_visitor == 1, ALLM, 'visitor at altitude (DEN/UTA)', ['altitude', 'denver'], 'pregame'),
 ('altitude_2nd_night', 'schedule', 'stats', lambda d, q: d.altitude_second_night == 1, ['all'], 'b2b after altitude game', ['altitude'], 'pregame'),
 ('day_after_ot', 'schedule', 'stats', lambda d, q: d.day_after_ot == 1, ['all'], 'b2b after an overtime game', ['overtime'], 'pregame'),
 ('early_tip', 'schedule', 'stats', lambda d, q: d.early_tip == 1, ALLM, 'tip before 4 pm ET', ['early tip', 'matinee'], 'pregame'),
 ('first_back', 'schedule', 'stats', lambda d, q: d.first_back == 1, ALLM, 'first game back from 3+ missed games (minutes limit)', ['first game back', 'return from injury', 'first_back'], 'pregame'),
 ('travel_far', 'schedule', 'stats', lambda d, q: d.travel_miles >= 1500, ALLM, '1500+ miles travel since last game', ['travel'], 'pregame'),
 ('home', 'schedule', 'stats', lambda d, q: d.home == 1, ALLM, 'home player', ['home/road', 'home x', 'road x', 'home and road'], 'pregame'),
 ('road', 'schedule', 'stats', lambda d, q: d.home == 0, ALLM, 'road player', ['road x', 'road over', 'home/road'], 'pregame'),
 ('taller_than_pos_def', 'matchup', 'stats', qcol('height_delta_pos', True), ALLM, 'player taller than opponent position group (size edge)', ['height', 'length', 'defender size'], 'pregame'),
 ('shorter_than_pos_def', 'matchup', 'stats', qcol('height_delta_pos', False), ALLM, 'player shorter than opponent position group (defender size/length)', ['height', 'length', 'defender size'], 'pregame'),
 ('team_taller', 'matchup', 'stats', qcol('team_height_delta', True), ['all', 'player_rebounds'], 'own team taller', ['height', 'team height'], 'pregame'),
 ('team_shorter', 'matchup', 'stats', qcol('team_height_delta', False), ['all', 'player_rebounds'], 'own team shorter', ['height', 'team height'], 'pregame'),
 ('bad_def', 'scheme', 'stats', qcol('ot_def_rtg', True), ALLM, 'opponent bottom-20% defense', ['defensive rating', 'def_rtg', 'bad defense', 'weak defense'], 'pregame'),
 ('good_def', 'scheme', 'stats', qcol('ot_def_rtg', False), ALLM, 'opponent top-20% defense', ['defensive rating', 'def_rtg', 'elite defense'], 'pregame'),
 ('fast_clash', 'scheme', 'stats', qcol('pace_sum', True), ALLM, 'both teams fast (pace clash high)', ['pace'], 'pregame'),
 ('slow_clash', 'scheme', 'stats', qcol('pace_sum', False), ALLM, 'both teams slow', ['pace'], 'pregame'),
 ('pace_mismatch', 'scheme', 'stats', lambda d, q: (d.t_pace - d.ot_pace).abs() >= q[('pace_absdiff', 0.8)], ['all', 'player_points'], 'large pace mismatch', ['pace'], 'pregame'),
 ('dvp_soft', 'scheme', 'stats', qcol('dvp_stat', True), ALLM, 'opponent position defense weak for this stat (DvP top 20%)', ['dvp', 'defense vs position', 'positional defense'], 'pregame'),
 ('dvp_tough', 'scheme', 'stats', qcol('dvp_stat', False), ALLM, 'opponent position defense strong for this stat', ['dvp', 'defense vs position'], 'pregame'),
 ('opp_weak_dreb', 'scheme', 'stats', qcol('ot_dreb_pct', False), ['player_rebounds'], 'opponent weak defensive rebounding (rebounding gap)', ['rebounding gap', 'dreb', 'rebound rate'], 'pregame'),
 ('opp_strong_dreb', 'scheme', 'stats', qcol('ot_dreb_pct', True), ['player_rebounds'], 'opponent strong defensive rebounding', ['rebounding gap', 'dreb'], 'pregame'),
 ('opp_allows_3pa', 'scheme', 'stats', qcol('ot_opp3pa_rate', True), ['player_threes'], 'opponent allows many 3PA (drop/zone looks)', ['3pa', 'three-point attempt', 'drop coverage', 'zone'], 'pregame'),
 ('opp_allows_ast', 'scheme', 'stats', qcol('ot_opp_ast_per_fgm', True), ['player_assists'], 'opponent allows assisted makes (switch vs drop proxy)', ['assist', 'switch'], 'pregame'),
 ('opp_fta_allowed_hi', 'scheme', 'stats', qcol('ot_fta_allowed', True), ['all', 'player_points'], 'opponent fouls a lot', ['free throw', 'fta'], 'pregame'),
 ('opp_forces_tov', 'scheme', 'stats', qcol('ot_tov_forced', True), ['player_assists', 'player_points'], 'opponent forces turnovers', ['turnover'], 'pregame'),
 ('opp_blk_hi', 'scheme', 'stats', qcol('ot_blk_rate', True), ['player_points'], 'opponent rim protection high', ['block', 'rim protection'], 'pregame'),
 ('crew_tight', 'refs', 'stats', lambda d, q: d.crew_z >= 1, ['all', 'player_points'], 'whistle-heavy referee crew (crew_z >= 1)', ['referee', 'ref crew', 'officials'], 'close_known'),
 ('crew_loose', 'refs', 'stats', lambda d, q: d.crew_z <= -1, ['all', 'player_points'], 'whistle-light referee crew (crew_z <= -1)', ['referee', 'ref crew', 'officials'], 'close_known'),
 ('crew_x_fta_hi', 'refs', 'stats', qcol('crew_x_fta', True), ['player_points'], 'tight crew x high FT-rate player', ['referee', 'free throw'], 'close_known'),
 ('vacated_big', 'minutes_role', 'stats', lambda d, q: d.vacated_min >= 30, ALLM, 'teammates out vacate 30+ minutes (usage redistribution)', ['vacated', 'usage redistribution', 'star out', 'teammate out'], 'close_known'),
 ('vacated_same_pos_hi', 'minutes_role', 'stats', lambda d, q: d.vacated_same_pos >= 15, ALLM, 'same-position rotation minutes vacated >= 15 (starter swap; rebuilt in screen_all.py because the pickle column is all NaN)', ['vacated', 'starter swap', 'same position'], 'close_known'),
 ('opp_vacated_big', 'minutes_role', 'stats', lambda d, q: d.opp_vacated_min >= 30, ALLM, 'opponent missing 30+ rotation minutes', ['opponent injur', 'opp_vacated'], 'close_known'),
 ('foul_prone', 'minutes_role', 'stats', qcol('p_pf36', True), ALLM, 'foul-prone player (foul trouble minutes risk)', ['foul trouble', 'fouls'], 'pregame'),
 ('blowout_team', 'minutes_role', 'stats', qcol('t_blowout_game', True), ALLM, 'team often in blowouts (starter pull risk)', ['blowout'], 'pregame'),
 ('pull_when_leading', 'minutes_role', 'stats', qcol('t_pull_when_leading', True), ['all', 'player_points'], 'coach pulls starters when leading', ['blowout', 'garbage time'], 'pregame'),
 ('low_minutes_role', 'minutes_role', 'stats', lambda d, q: d.min_ewm10 < 20, ALLM, 'low-minutes role player (<20 min EWMA)', ['role player', 'bench player', 'low-minute'], 'pregame'),
 ('bench_close_known', 'minutes_role', 'stats', lambda d, q: d.starter_now == 0, ['all'], 'player not starting tonight', ['bench', 'starter'], 'close_known'),
 ('national_tv', 'situational', 'behavioral', lambda d, q: d.national == 1, ALLM, 'national-TV game (public money on overs)', ['national tv', 'national-tv', 'primetime'], 'pregame'),
 ('star', 'situational', 'behavioral', lambda d, q: d.star == 1, ALLM, 'star player (public over/star bias -> unders)', ['star', 'popular player', 'public'], 'pregame'),
 ('revenge_former_team', 'situational', 'behavioral', lambda d, q: d.revenge == 1, ALLM, 'narrative: facing former team (revenge game)', ['revenge', 'former team'], 'pregame'),
 ('late_season_april', 'situational', 'stats', lambda d, q: d.month == 4, ALLM, 'April (late-season rest/tank)', ['late season', 'tank', 'rest day'], 'pregame'),
 ('young', 'situational', 'stats', lambda d, q: d.age <= 22, ['all'], 'player age <= 22', ['age', 'rookie'], 'pregame'),
 ('veteran', 'situational', 'stats', lambda d, q: d.age >= 32, ['all'], 'player age >= 32', ['age', 'veteran'], 'pregame'),
 ('weekend', 'situational', 'behavioral', lambda d, q: d.dow >= 5, ['all'], 'Sat/Sun slate (recreational money)', ['weekend', 'day of week'], 'pregame'),
 ('hot_form', 'form', 'behavioral', lambda d, q: d.form_ratio >= 1.3, ALLM, 'last-3 avg >= 1.3x last-20 (hot hand; follow or fade)', ['hot hand', 'recent form', 'form'], 'pregame'),
 ('cold_form', 'form', 'behavioral', lambda d, q: d.form_ratio <= 0.7, ALLM, 'last-3 avg <= 0.7x last-20 (slump; follow or fade)', ['slump', 'recent form', 'form'], 'pregame'),
 ('outlier_hi_prev', 'form', 'behavioral', lambda d, q: d.prev_rel >= 0.5, ALLM, 'last game beat its line by 50%+ (recency overreaction)', ['recency', 'outlier', 'overreact'], 'pregame'),
 ('outlier_lo_prev', 'form', 'behavioral', lambda d, q: d.prev_rel <= -0.5, ALLM, 'last game missed its line by 50%+ (recency overreaction)', ['recency', 'outlier', 'overreact'], 'pregame'),
 ('streak_over2', 'form', 'behavioral', lambda d, q: d.streak_over2 == 1, ALLM, 'over hit in last 2 quoted games', ['streak', 'recency'], 'pregame'),
 ('streak_under2', 'form', 'behavioral', lambda d, q: d.streak_under2 == 1, ALLM, 'under hit in last 2 quoted games', ['streak', 'recency'], 'pregame'),
 ('line_up_vs_prev', 'lines', 'pricing', lambda d, q: (d.line - d.prev_line) / d.prev_line.clip(lower=1) >= 0.15, ALLM, 'line raised 15%+ vs previous game line', ['line movement', 'line raised', 'line move'], 'close'),
 ('line_down_vs_prev', 'lines', 'pricing', lambda d, q: (d.line - d.prev_line) / d.prev_line.clip(lower=1) <= -0.15, ALLM, 'line cut 15%+ vs previous game line', ['line movement', 'line move'], 'close'),
 ('sharp_likes_over', 'lines', 'pricing', lambda d, q: d.sharp_gap >= 0.02, ALLM, 'sharp book (BetOnline) no-vig over 2+ pts above consensus', ['sharp', 'pinnacle', 'betonline', 'soft book'], 'close'),
 ('sharp_likes_under', 'lines', 'pricing', lambda d, q: d.sharp_gap <= -0.02, ALLM, 'sharp book no-vig over 2+ pts below consensus', ['sharp', 'pinnacle', 'betonline', 'soft book'], 'close'),
 ('sharp_soft_over', 'lines', 'pricing', lambda d, q: d.sharp_soft >= 0.03, ['all'], 'sharp vs soft (FD/DK/MGM) gap 3+ pts toward over', ['sharp', 'soft book'], 'close'),
 ('sharp_soft_under', 'lines', 'pricing', lambda d, q: d.sharp_soft <= -0.03, ['all'], 'sharp vs soft gap 3+ pts toward under', ['sharp', 'soft book'], 'close'),
 ('line_high_vs_avg', 'lines', 'stats', lambda d, q: d.line_gap_rel >= 0.15, ALLM, 'line 15%+ above last-20 average (lazily set high)', ['lazy', 'line vs average', 'stale line'], 'close'),
 ('line_low_vs_avg', 'lines', 'stats', lambda d, q: d.line_gap_rel <= -0.15, ALLM, 'line 15%+ below last-20 average', ['lazy', 'line vs average'], 'close'),
 ('low_profile', 'lines', 'stats', lambda d, q: (d.min_ewm10 < 22) & (d.star == 0), ALLM, 'low-profile player (lazily set props)', ['low-profile', 'lazy', 'obscure'], 'close'),
 ('few_books', 'lines', 'pricing', lambda d, q: d.n_books <= 3, ALLM, 'prop posted by <= 3 books (thin, softer pricing)', ['thin market', 'few books', 'liquidity'], 'close'),
]
NBA_BY = {f[0]: f for f in NBA_F}
DIR = {  # hypothesised side (for stacks/Dabble views); both sides are screened for singles
 'b2b': 'under', 'three_in_four': 'under', 'four_in_six': 'under', 'rest3plus': 'over', 'rest_disadv': 'under', 'rest_adv': 'over',
 'opp_b2b': 'over', 'long_trip': 'under', 'home_after_long_trip': 'under', 'tz_east': 'under', 'tz_west': 'under', 'altitude_visitor': 'under',
 'altitude_2nd_night': 'under', 'day_after_ot': 'under', 'early_tip': 'under', 'first_back': 'under', 'travel_far': 'under', 'home': 'over', 'road': 'under',
 'taller_than_pos_def': 'over', 'shorter_than_pos_def': 'under', 'team_taller': 'over', 'team_shorter': 'under', 'bad_def': 'over', 'good_def': 'under',
 'fast_clash': 'over', 'slow_clash': 'under', 'pace_mismatch': 'over', 'dvp_soft': 'over', 'dvp_tough': 'under', 'opp_weak_dreb': 'over', 'opp_strong_dreb': 'under',
 'opp_allows_3pa': 'over', 'opp_allows_ast': 'over', 'opp_fta_allowed_hi': 'over', 'opp_forces_tov': 'under', 'opp_blk_hi': 'under',
 'crew_tight': 'over', 'crew_loose': 'under', 'crew_x_fta_hi': 'over', 'vacated_big': 'over', 'vacated_same_pos_hi': 'over', 'opp_vacated_big': 'over',
 'foul_prone': 'under', 'blowout_team': 'under', 'pull_when_leading': 'under', 'low_minutes_role': 'under', 'bench_close_known': 'under',
 'national_tv': 'under', 'star': 'under', 'revenge_former_team': 'under', 'late_season_april': 'under', 'young': 'over', 'veteran': 'under', 'weekend': 'under',
 'hot_form': 'under', 'cold_form': 'over', 'outlier_hi_prev': 'under', 'outlier_lo_prev': 'over', 'streak_over2': 'under', 'streak_under2': 'over',
 'line_up_vs_prev': 'under', 'line_down_vs_prev': 'over', 'sharp_likes_over': 'over', 'sharp_likes_under': 'under', 'sharp_soft_over': 'over', 'sharp_soft_under': 'under',
 'line_high_vs_avg': 'under', 'line_low_vs_avg': 'over', 'low_profile': 'under', 'few_books': 'under'}
# second-order stacks: (a, b, side, rationale)
STACK_BASE = ['b2b', 'road', 'long_trip', 'tz_east', 'altitude_visitor', 'first_back', 'bad_def', 'good_def', 'fast_clash', 'slow_clash',
              'vacated_big', 'star', 'national_tv', 'hot_form', 'cold_form', 'outlier_hi_prev', 'low_profile', 'crew_tight', 'taller_than_pos_def',
              'shorter_than_pos_def', 'dvp_soft', 'line_high_vs_avg', 'blowout_team', 'veteran']
CONFLICT = {frozenset(['bad_def', 'good_def']), frozenset(['fast_clash', 'slow_clash']), frozenset(['hot_form', 'cold_form']),
            frozenset(['taller_than_pos_def', 'shorter_than_pos_def']), frozenset(['b2b', 'first_back'])}

PRICE_BANDS = [(0, .40), (.40, .45), (.45, .50), (.50, .55), (.55, .60), (.60, 1.01)]

# ---------------------------------------------------------------- idea bank
bank = []
def add(**k):
    k['id'] = 'EDGE-%04d' % (len(bank) + 1)
    bank.append(k)

NBA_FILES = ['data/engine/quotes_nba.pkl', 'data/nba_factors/player_features.pkl']
mk_short = {'all': 'all stats', 'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists', 'player_threes': 'threes'}
# 1) NBA single factors x market x side, Kalshi-proxy price
for name, grp, fam, fn, mkts, hyp, kws, clock in NBA_F:
    for m in mkts:
        for side in ('over', 'under'):
            add(family=fam, market_type='kalshi_prop', sport='NBA', factor=name, factor_group=grp, stat=m, side=side,
                structure='single leg (parlay leg)', timing='close', clock=clock,
                hypothesis=f'NBA {mk_short[m]} {side.upper()} when {hyp} beats the Kalshi-proxy ask after fee',
                testable_now=True, data_files=NBA_FILES, test=dict(ds='nba', factors=[name], stat=m, side=side, view='kalshi'),
                dedupe=dedupe(kws, ['nba', 'prop', 'points', 'rebound', 'assist', 'three']), model_uses_already=MU.get(name, 'unknown'))
# 2) NBA price bands (favourite-longshot) x side x market
for lo, hi in PRICE_BANDS:
    for m in ALLM:
        for side in ('over', 'under'):
            add(family='behavioral', market_type='kalshi_prop', sport='NBA', factor=f'pband_{lo:.2f}_{hi:.2f}', factor_group='price_flb', stat=m, side=side,
                structure='single leg (parlay leg)', timing='close', clock='close',
                hypothesis=f'Favourite-longshot bias: NBA {mk_short[m]} {side.upper()} priced {lo:.2f}-{min(hi,1):.2f} no-vig is mispriced',
                testable_now=True, data_files=NBA_FILES[:1], test=dict(ds='nba', factors=[], pband=(lo, hi), stat=m, side=side, view='kalshi'),
                dedupe=dedupe(['favorite-longshot', 'favourite-longshot', 'flb', 'longshot'], []), model_uses_already='n/a (price band)')
# 3) NBA second-order stacks (market=all, hypothesised side of factor a; both sides when directions disagree)
for a, b in itertools.combinations(STACK_BASE, 2):
    if frozenset([a, b]) in CONFLICT: continue
    if a in ('road',) and b in ('long_trip', 'tz_east', 'altitude_visitor'): pass
    sides = {DIR[a], DIR[b]}
    for side in sorted(sides):
        add(family='behavioral' if (NBA_BY[a][2] == 'behavioral' and NBA_BY[b][2] == 'behavioral') else 'stats', market_type='kalshi_prop', sport='NBA',
            factor=f'{a}+{b}', factor_group='stack:' + NBA_BY[a][1] + '+' + NBA_BY[b][1], stat='all', side=side,
            structure='single leg (parlay leg)', timing='close', clock='close_known' if 'close_known' in (NBA_BY[a][7], NBA_BY[b][7]) else 'pregame',
            hypothesis=f'Second-order stack the market may not combine: {NBA_BY[a][5]} AND {NBA_BY[b][5]} -> NBA prop {side.upper()}',
            testable_now=True, data_files=NBA_FILES, test=dict(ds='nba', factors=[a, b], stat='all', side=side, view='kalshi'),
            dedupe=dedupe(NBA_BY[a][6], NBA_BY[b][6]), model_uses_already=f'{a}: {MU.get(a)}; {b}: {MU.get(b)}')
# usage redistribution x defense quality, explicit
for dq in ('bad_def', 'good_def'):
    for m in ALLM:
        add(family='stats', market_type='kalshi_prop', sport='NBA', factor=f'vacated_big+{dq}', factor_group='stack:minutes_role+scheme', stat=m, side='over',
            structure='single leg (parlay leg)', timing='close', clock='close_known',
            hypothesis=f'Usage redistribution with teammates out (30+ min vacated) vs {dq.replace("_"," ")} -> {mk_short[m]} OVER',
            testable_now=True, data_files=NBA_FILES, test=dict(ds='nba', factors=['vacated_big', dq], stat=m, side='over', view='kalshi'),
            dedupe=dedupe(['vacated', 'usage redistribution', 'star out'], []), model_uses_already=MU['vacated_big'] + '; defense quality partial')
# 4) Dabble pick'em view of single factors (market all, hypothesised side) + price bands
for name, grp, fam, fn, mkts, hyp, kws, clock in NBA_F:
    side = DIR[name]
    add(family=fam, market_type='dabble_pickem', sport='NBA', factor=name, factor_group=grp, stat='all', side=side,
        structure='Dabble 8-pick all-in leg (break-even .5345/leg)', timing='close', clock=clock,
        hypothesis=f'Dabble pick {side.upper()} at book modal line when {hyp} hits above the .5345 per-leg break-even',
        testable_now=True, data_files=NBA_FILES + ['data/dabble_payouts.json'], test=dict(ds='nba', factors=[name], stat='all', side=side, view='dabble'),
        dedupe=dedupe(kws, ['dabble']), model_uses_already=MU.get(name, 'unknown'), caveat='assumes Dabble line == book modal line (unverified)')
for lo, hi in PRICE_BANDS[3:]:
    for side in ('over', 'under'):
        add(family='behavioral', market_type='dabble_pickem', sport='NBA', factor=f'pband_{lo:.2f}_{hi:.2f}', factor_group='price_flb', stat='all', side=side,
            structure='Dabble 8-pick all-in leg', timing='close', clock='close',
            hypothesis=f'Dabble pick {side.upper()} when books price that side {lo:.2f}-{min(hi,1):.2f} no-vig clears .5345',
            testable_now=True, data_files=NBA_FILES[:1] + ['data/dabble_payouts.json'], test=dict(ds='nba', factors=[], pband=(lo, hi), stat='all', side=side, view='dabble'),
            dedupe=dedupe(['dabble'], ['sharp', 'book', 'no-vig', 'devig']), model_uses_already='n/a', caveat='assumes Dabble line == book modal line (unverified)')

# 5) NHL / NFL props from quotes only
QF = [  # name, group, family, fn, hyp, kws
 ('outlier_hi_prev', 'form', 'behavioral', lambda d, q: d.prev_rel >= 0.5, 'last game beat its line by 50%+', ['recency', 'outlier']),
 ('outlier_lo_prev', 'form', 'behavioral', lambda d, q: d.prev_rel <= -0.5, 'last game missed its line by 50%+', ['recency', 'outlier']),
 ('streak_over2', 'form', 'behavioral', lambda d, q: d.streak_over2 == 1, 'over hit last 2 quoted games', ['streak']),
 ('streak_under2', 'form', 'behavioral', lambda d, q: d.streak_under2 == 1, 'under hit last 2 quoted games', ['streak']),
 ('line_up_vs_prev', 'lines', 'pricing', lambda d, q: d.line > d.prev_line, 'line raised vs previous game', ['line move']),
 ('line_down_vs_prev', 'lines', 'pricing', lambda d, q: d.line < d.prev_line, 'line cut vs previous game', ['line move']),
 ('sharp_likes_over', 'lines', 'pricing', lambda d, q: d.sharp_gap >= 0.02, 'sharp book likes over by 2+ pts', ['sharp', 'betonline']),
 ('sharp_likes_under', 'lines', 'pricing', lambda d, q: d.sharp_gap <= -0.02, 'sharp book likes under by 2+ pts', ['sharp', 'betonline']),
 ('few_books', 'lines', 'pricing', lambda d, q: d.n_books <= 3, 'thin: <= 3 books', ['thin market', 'few books']),
 ('weekend', 'situational', 'behavioral', lambda d, q: d.dow >= 5, 'weekend slate', ['weekend']),
]
for sp, ds, mk, files in (('NHL', 'nhl', ['all', 'player_points', 'player_shots_on_goal'], ['data/engine/quotes_nhl.pkl']),
                          ('NFL', 'nfl', ['all', 'player_reception_yds', 'player_receptions', 'player_rush_yds'], ['data/engine/quotes_nfl.pkl'])):
    for name, grp, fam, fn, hyp, kws in QF:
        for m in mk:
            for side in ('over', 'under'):
                add(family=fam, market_type='kalshi_prop', sport=sp, factor=name, factor_group=grp, stat=m, side=side, structure='single leg (parlay leg)',
                    timing='close', clock='pregame', hypothesis=f'{sp} {m} {side.upper()} when {hyp} beats Kalshi-proxy ask after fee', testable_now=True,
                    data_files=files, test=dict(ds=ds, qf=name, stat=m, side=side, view='kalshi'), dedupe=dedupe(kws, [sp.lower()]),
                    model_uses_already='no (served ' + sp + ' model uses rates/home only: models/' + ds + '.py)')
    for lo, hi in PRICE_BANDS:
        for side in ('over', 'under'):
            add(family='behavioral', market_type='kalshi_prop', sport=sp, factor=f'pband_{lo:.2f}_{hi:.2f}', factor_group='price_flb', stat='all', side=side,
                structure='single leg (parlay leg)', timing='close', clock='close', hypothesis=f'FLB: {sp} prop {side.upper()} priced {lo:.2f}-{min(hi,1):.2f} is mispriced',
                testable_now=True, data_files=files, test=dict(ds=ds, qf=None, pband=(lo, hi), stat='all', side=side, view='kalshi'),
                dedupe=dedupe(['favorite-longshot', 'longshot'], []), model_uses_already='n/a (price band)')

# 6) NFL game lines (data/raw/nfl_games.csv: wind, roof, temp, rest, div, spread/total with odds)
NFLG = [
 ('wind15', 'weather', 'stats', 'wind >= 15 mph (outdoors)', ['wind']), ('wind10', 'weather', 'stats', 'wind >= 10 mph', ['wind']),
 ('cold32', 'weather', 'stats', 'temp <= 32F', ['cold', 'temperature']), ('dome', 'weather', 'stats', 'dome/closed roof', ['dome', 'roof']),
 ('div_game', 'situational', 'stats', 'divisional game', ['division']), ('rest_adv_home', 'schedule', 'stats', 'home team 3+ more rest days', ['rest', 'bye']),
 ('rest_adv_away', 'schedule', 'stats', 'away team 3+ more rest days', ['rest', 'bye']), ('big_total', 'lines', 'behavioral', 'total >= 50 (public overs)', ['total', 'public']),
 ('small_total', 'lines', 'behavioral', 'total <= 38', ['total']), ('primetime', 'situational', 'behavioral', 'Mon/Thu/Sun-night kickoff (national TV)', ['national tv', 'primetime']),
 ('late_season', 'situational', 'stats', 'week >= 15', ['late season']), ('big_fav', 'lines', 'behavioral', 'home favourite by 7+', ['favorite', 'favourite']),
 ('home_dog', 'lines', 'behavioral', 'home underdog', ['home dog', 'underdog']),
]
for name, grp, fam, hyp, kws in NFLG:
    for mk, sides in (('total', ('over', 'under')), ('spread', ('home', 'away'))):
        for side in sides:
            add(family=fam, market_type='kalshi_game', sport='NFL', factor=name, factor_group=grp, stat=mk, side=side, structure='single leg (parlay leg)',
                timing='close', clock='pregame', hypothesis=f'NFL {mk} {side.upper()} when {hyp} beats Kalshi-proxy ask after fee', testable_now=True,
                data_files=['data/raw/nfl_games.csv'], test=dict(ds='nflg', g=name, stat=mk, side=side, view='kalshi'),
                dedupe=dedupe(kws, ['nfl']), model_uses_already='no (models/nfl.py: home only)' if name not in ('rest_adv_home', 'rest_adv_away') else 'no')
# NFL wind x total stacks
for a, b in (('wind15', 'big_total'), ('wind15', 'div_game'), ('cold32', 'big_total'), ('wind10', 'late_season'), ('primetime', 'big_total'), ('home_dog', 'div_game'), ('home_dog', 'primetime')):
    mk = 'total' if 'total' in a + b or 'wind' in a or 'cold' in a else 'spread'
    side = 'under' if mk == 'total' else 'home'
    add(family='stats', market_type='kalshi_game', sport='NFL', factor=f'{a}+{b}', factor_group='stack', stat=mk, side=side, structure='single leg (parlay leg)',
        timing='close', clock='pregame', hypothesis=f'NFL stack {a} AND {b} -> {mk} {side.upper()}', testable_now=True,
        data_files=['data/raw/nfl_games.csv'], test=dict(ds='nflg', g=[a, b], stat=mk, side=side, view='kalshi'), dedupe=dedupe(['wind', 'total'], ['nfl']), model_uses_already='no')

# 7) Kalshi forward-tracker legs (real asks): pricing / timing / gap / liquidity slices
FT_FILES = ['research/forward_tracker/log.jsonl', 'research/forward_tracker/results.jsonl']
SPORTS = ['all', 'nba', 'nhl', 'ncaab']
def ftadd(name, grp, fam, cond, hyp, kws, sport='all', side='any', timing='close (last pre-tip snapshot)'):
    add(family=fam, market_type='kalshi_leg', sport=sport.upper(), factor=name, factor_group=grp, stat='all', side=side, structure='single leg (parlay leg)',
        timing=timing, clock='pregame', hypothesis=hyp, testable_now=True, data_files=FT_FILES,
        test=dict(ds='ft', cond=cond, sport=sport, side=side), dedupe=dedupe(kws, ['kalshi']), model_uses_already=FT_MU)
for sp in SPORTS:
    for side in ('any', 'yes', 'no'):
        for lo, hi in ((.5, .6), (.6, .7), (.7, .8), (.8, .9), (.9, .97), (.97, 1.0)):
            ftadd(f'ask_{lo:.2f}_{hi:.2f}', 'price_flb', 'behavioral', f'(ask>={lo})&(ask<{hi})', f'FLB on Kalshi: {sp} {side} legs with ask {lo:.2f}-{hi:.2f} beat the ask after fee', ['favorite-longshot', 'flb', 'price band'], sp, side)
    for nm, c, h in (('wide_spread', 'spread>=0.03', 'thin/wide-spread legs (spread >= 3c)'), ('tight_spread', 'spread<=0.01', 'tight legs (spread <= 1c)'),
                     ('wide_hi_model', '(spread>=0.03)&(cal_p>=0.80)', 'wide-spread legs with cal p >= .80'), ('wide_below_floor', '(spread>=0.03)&(cal_p<0.80)&(model_p>ask)', 'wide-spread legs below the .80 floor with model above ask'),
                     ('gap10_cagnoni', 'gap_model>=0.10', 'Cagnoni-style gap: raw model - ask >= 10 pts'), ('gap5_10', '(gap_model>=0.05)&(gap_model<0.10)', 'raw model - ask 5-10 pts'),
                     ('gap_neg5', 'gap_model<=-0.05', 'raw model 5+ pts BELOW ask (market right?)'), ('calgap5', 'gap_cal>=0.05', 'cal p - ask >= 5 pts'),
                     ('cal80', 'cal_p>=0.80', 'cal p >= .80 floor legs'), ('cal75', 'cal_p>=0.75', 'cal p >= .75 floor legs'), ('model80', 'model_p>=0.80', 'raw model p >= .80'),
                     ('tt_lt1', 'hrs_to_tip<1', 'last quote < 1 h before tip (close)'), ('tt_1_3', '(hrs_to_tip>=1)&(hrs_to_tip<3)', 'last quote 1-3 h before tip (mid)'),
                     ('tt_3_8', '(hrs_to_tip>=3)&(hrs_to_tip<8)', 'last quote 3-8 h before tip'), ('tt_ge8', 'hrs_to_tip>=8', 'last quote 8+ h before tip (open)'),
                     ('steam_up', 'move>=0.03', 'ask rose 3c+ since first snapshot (steam toward)'), ('drift_down', 'move<=-0.03', 'ask fell 3c+ since first snapshot'),
                     ('stable', 'move.abs()<0.01', 'ask unchanged since first snapshot'), ('early_tip', 'tip_hour<17', 'tip before 5 pm PT'), ('late_tip', 'tip_hour>=19', 'tip 7 pm PT or later'),
                     ('weekend', 'dow>=5', 'weekend tips'), ('high_rung', 'threshold>=3', 'prop rung threshold >= 3'), ('low_rung', 'threshold<=1', 'prop rung threshold <= 1'),
                     ('gap10_cal80', '(gap_model>=0.10)&(cal_p>=0.80)', 'gap >= 10 and cal >= .80'), ('cal80_tight', '(cal_p>=0.80)&(spread<=0.01)', 'cal >= .80 tight legs')):
        grp = 'liquidity' if 'spread' in nm or 'wide' in nm else 'gap' if 'gap' in nm or 'cal' in nm or 'model' in nm else 'timing' if nm.startswith('tt') or 'tip' in nm else 'line_move' if nm in ('steam_up', 'drift_down', 'stable') else 'misc'
        kws = {'liquidity': ['spread', 'thin', 'liquidity', 'wide'], 'gap': ['gap', 'cagnoni', 'model minus'], 'timing': ['time to tip', 'near tip', 'early'], 'line_move': ['line movement', 'clv', 'steam']}.get(grp, ['weekend'])
        ftadd(nm, grp, 'pricing', c, f'Kalshi {sp} legs: {h} beat the ask after fee', kws, sp, 'any',
              timing={'tt_lt1': 'close', 'tt_1_3': 'mid', 'tt_3_8': 'mid', 'tt_ge8': 'open'}.get(nm, 'close (last pre-tip snapshot)'))
for sm in ['nba|player_points', 'nba|player_rebounds', 'nba|player_assists', 'nba|player_threes', 'nhl|player_points', 'ncaab|total', 'ncaab|spread', 'ncaab|moneyline']:
    sp, mkt = sm.split('|')
    for side in ('yes', 'no'):
        for nm, c in (('all', 'ask>0'), ('cal80', 'cal_p>=0.80'), ('ask75plus', 'ask>=0.75')):
            ftadd(f'{mkt}_{nm}', 'market_side', 'pricing', f'(market=="{mkt}")&({c})', f'Kalshi {sp} {mkt} {side.upper()} {nm} legs beat ask after fee', ['kalshi', mkt.replace('player_', '')], sp, side)
# selection drift
for nm, h in (('bet_legs', 'legs we actually bet (real tickets) beat the ask'), ('bet_legs_no', 'NO legs we bet beat the ask'), ('bet_legs_yes', 'YES legs we bet beat the ask'),
              ('model_top_unbet', "model's top-ranked legs (cal >= .80, gap >= 0) we did NOT bet beat the ask")):
    add(family='behavioral', market_type='kalshi_leg', sport='ALL', factor=nm, factor_group='selection_drift', stat='all', side='any', structure='parlay leg (real tickets)',
        timing='placement time', clock='pregame', hypothesis='Selection drift: ' + h, testable_now=True, data_files=['data/real_kalshi_combos.jsonl'] + FT_FILES,
        test=dict(ds='real', sel=nm), dedupe=dedupe(['selection', 'drift', 'bet legs', 'placed legs'], []), model_uses_already='n/a')

# 8) Untestable-now ideas (data gaps) - explicit list with what blocks them
UNT = []
def unt(sport, mt, factor, grp, fam, hyp, gap, kws, timing='close'):
    add(family=fam, market_type=mt, sport=sport, factor=factor, factor_group=grp, stat='n/a', side='both', structure='single leg (parlay leg)', timing=timing,
        clock='pregame', hypothesis=hyp, testable_now=False, data_files=[], data_gap=gap, test=None, dedupe=dedupe(kws, []), model_uses_already='no')
for sp in ('NBA', 'NHL', 'NCAAB'):
    unt(sp, 'kalshi_leg', 'late_scratch_lag', 'late_news', 'pricing', f'{sp}: Kalshi asks lag sportsbooks for minutes after a late scratch', 'needs per-minute Kalshi+book quote capture around injury timestamps (news_watch capture stalled since Dec 6 8:58 PM PT per NOTES.md)', ['late scratch', 'late news', 'stale'])
    unt(sp, 'kalshi_leg', 'inplay_overreaction', 'in_play', 'behavioral', f'{sp}: in-play Kalshi prices overreact to early runs', 'no in-play quote history; standing orders forbid live betting anyway', ['in-play', 'live'], 'in-play')
    unt(sp, 'kalshi_combo', 'combo_maker_cut_by_time', 'combo_pricing', 'pricing', f'{sp}: combo RFQ maker cut is smaller at some times of day', 'owned by Kalshi Market Scout (sweep16); needs repeated RFQ quotes by hour', ['maker', 'markup', 'rfq'])
    unt(sp, 'kalshi_combo', 'same_game_vs_cross_game_cut', 'combo_pricing', 'pricing', f'{sp}: same-game combos priced with less markup than cross-game', 'needs RFQ quotes with matched leg sets (Market Scout)', ['same-game', 'correlation'])
    unt(sp, 'kalshi_combo', 'leg_count_cut', 'combo_pricing', 'pricing', f'{sp}: maker cut grows with leg count; find the cheapest leg count', 'Market Scout sweep16 / Blindspots 2026-12-08 fair-ratio note; needs more filled RFQs', ['leg count', 'maker'])
    unt(sp, 'kalshi_leg', 'open_vs_close_clv', 'line_move', 'pricing', f'{sp}: legs bought at open beat closing ask (CLV)', 'forward tracker starts ~hours pre-tip; needs listing-time quotes (Line Movement Watcher)', ['clv', 'open'], 'open')
for sp, f, h, g in (
    ('NBA', 'contract_year', 'contract-year players beat props', 'no contract-status table on box'),
    ('NBA', 'milestone_chase', 'players near milestones overs (narrative hype)', 'no milestone tracker'),
    ('NBA', 'lookahead_letdown', 'game before marquee opponent -> unders (lookahead)', 'needs opponent-strength schedule join (buildable from team_games.pkl)'),
    ('NBA', 'switch_vs_drop_scheme', 'switch-heavy D suppresses assists; drop D allows pull-up 3s', 'no scheme/tracking data (nba_tracking raw not joined)'),
    ('NBA', 'proj_minutes_delta', 'projected minutes delta from lineup news beats stale props', 'no historical projected-minutes feed'),
    ('NBA', 'crew_pace', 'referee crew pace effect on totals', 'needs NBA game totals with prices (game_lines.db is live capture; not opened)'),
    ('NBA', 'game_totals_b2b', 'NBA game totals under on double back-to-back', 'no historical NBA game-line prices file outside live DBs'),
    ('NCAAB', 'neutral_site', 'neutral-site CBB games mispriced vs home-court assumption', 'CBB forward legs lack neutral flag join (research/cbb features not wired to ft log)'),
    ('NCAAB', 'bench_depth', 'thin-bench teams fade late (unders/spread)', 'no CBB depth feature joined to priced legs'),
    ('NCAAB', 'conf_tourney_fatigue', 'conference-tournament 3rd game in 3 days -> unders', 'season starts March; no history of priced conf-tourney legs'),
    ('NHL', 'starting_goalie_rest', 'backup / tired starting goalie -> overs and opp skater points', 'starting-goalie confirmations not stored with prop prices'),
    ('NHL', 'penalty_kill_weak', 'weak PK opponent -> skater points over', 'NHL PK feature not joined to quotes_nhl'),
    ('NHL', 'b2b_travel', 'NHL b2b + travel -> unders', 'NHL schedule features not joined to quotes_nhl (models/nhl_situ exists, not cached)'),
    ('MLB', 'all_factors', 'MLB props/game lines (pitcher rest, park, wind)', 'offseason; no MLB priced history on box'),
    ('NFL', 'props_weather', 'NFL receiving yards under in wind >= 15', 'quotes_nfl gid not yet mapped to nfl_games.csv (can be built)'),
    ('NFL', 'qb_out_redistribution', 'backup QB -> WR receptions under', 'no injury history join'),
    ('ALL', 'dabble_line_drift', 'Dabble lines lag book moves (stale Dabble lines)', 'no historical Dabble board with timestamps outside dabble_board.db'),
    ('ALL', 'dabble_vs_kalshi_xarb', 'same leg cheaper on Dabble pick vs Kalshi ask', 'needs simultaneous Dabble board + Kalshi quotes'),
    ('ALL', 'model_market_blend_live', 'Dec 8 model+market blend legs beat ask', 'no blend-built leg has settled yet (first grade Dec 9; NOTES.md section 3)'),
    ('ALL', 'public_betting_pct', 'fade heavy public % sides', 'no public-betting % history on box'),
):
    for mt in ('kalshi_prop', 'kalshi_game', 'dabble_pickem'):
        unt(sp, mt, f, 'data_gap', 'stats' if f not in ('milestone_chase', 'public_betting_pct', 'dabble_line_drift') else 'behavioral', f'{sp} {mt}: {h}', g, [f.split('_')[0]])

# 9) NFL props x weather (game_id mapped: quotes_nfl gid 'YYYY_WW_AWAY_HOME' == nfl_games.csv game_id)
for wn, wh in (('wind15', 'wind >= 15 mph outdoors'), ('wind10', 'wind >= 10 mph outdoors'), ('cold32', 'temp <= 32F'), ('dome', 'dome/closed roof')):
    for m in ('all', 'player_reception_yds', 'player_receptions', 'player_rush_yds'):
        for side in ('over', 'under'):
            add(family='stats', market_type='kalshi_prop', sport='NFL', factor=wn, factor_group='weather', stat=m, side=side, structure='single leg (parlay leg)',
                timing='close', clock='pregame', hypothesis=f'NFL {m} {side.upper()} when {wh} beats Kalshi-proxy ask after fee', testable_now=True,
                data_files=['data/engine/quotes_nfl.pkl', 'data/raw/nfl_games.csv'], test=dict(ds='nflp', g=wn, stat=m, side=side, view='kalshi'),
                dedupe=dedupe(['wind'], ['nfl']), model_uses_already='no (models/nfl.py: home only; engine/projection_guard.py has a wind mention, not a model feature)')

# ---------------------------------------------------------------- datasets
print('loading data', flush=True)
nba = E.nba_props(); nhl = E.nhl_props(); nfl = E.nfl_props(); ft = E.ft_legs(); real = E.real_legs()
nba = nba.copy(); nba['pace_absdiff'] = (nba.t_pace - nba.ot_pace).abs()
def rebuild_vsp():
    # same-position vacated minutes: for each team-game, rotation players (>=3 of previous 5 team games) absent tonight,
    # minutes = their mean over those 5 games; summed over absentees sharing the player's posg. Uses only prior games (as-of safe);
    # absence itself is close-known (same status as vacated_min).
    pf = pd.read_pickle(os.path.join(ROOT, 'data/nba_factors/player_features.pkl'))[['gid', 'pid', 'team', 'date', 'min', 'posg']]
    pf = pf.sort_values(['date', 'gid'])
    pos = pf.groupby('pid').posg.agg(lambda x: x.mode().iat[0] if len(x.mode()) else 'F')
    tg = pf.groupby(['team', 'gid']).date.first().reset_index().sort_values(['team', 'date'])
    played = {k: g for k, g in pf.groupby(['team', 'gid'])}
    out = {}
    for team, g in tg.groupby('team'):
        gids = g.gid.tolist(); mins = []
        for i, gid in enumerate(gids):
            prev = mins[-5:]
            cur = played[(team, gid)]; cur_p = set(cur.pid)
            tot = {}
            cnt = {}
            for m in prev:
                for p, v in m.items(): tot[p] = tot.get(p, 0) + v; cnt[p] = cnt.get(p, 0) + 1
            vac = {}
            for p, c in cnt.items():
                if c >= 3 and p not in cur_p and tot[p] / c >= 18:
                    vac[p] = tot[p] / c
            for pid in cur_p:
                ps = pos.get(pid, 'F')
                out[(gid, pid)] = sum(v for p, v in vac.items() if pos.get(p, 'F') == ps)
            mins.append({r.pid: r.min for r in cur.itertuples()})
    return out
_vsp = rebuild_vsp()
nba['vacated_same_pos'] = [_vsp.get((a, b), np.nan) for a, b in zip(nba.gid, nba.pid)]
print('vacated_same_pos rebuilt: nonnull %.3f, >=15: %.3f' % (nba.vacated_same_pos.notna().mean(), (nba.vacated_same_pos >= 15).mean()), flush=True)
SPLIT = {'nba': lambda d: d.season <= 2024, 'nhl': lambda d: d.season <= 2025, 'nfl': lambda d: d.season <= 2024}
QS = {}
scr = nba[SPLIT['nba'](nba)]
for c in ['height_delta_pos', 'team_height_delta', 'ot_def_rtg', 'pace_sum', 'pace_absdiff', 'dvp_stat', 'ot_dreb_pct', 'ot_opp3pa_rate', 'ot_opp_ast_per_fgm',
          'ot_fta_allowed', 'ot_tov_forced', 'ot_blk_rate', 'crew_x_fta', 'p_pf36', 't_blowout_game', 't_pull_when_leading']:
    for p in (0.2, 0.8):
        QS[(c, p)] = scr[c].quantile(p)
NBA_MASK = {f[0]: f[3](nba, QS).fillna(False).values for f in NBA_F}
DSQ = {'nhl': nhl, 'nfl': nfl}
QMASK = {(k, f[0]): f[3](d, None).fillna(False).values for k, d in DSQ.items() for f in QF}

g = pd.read_csv(os.path.join(ROOT, 'data/raw/nfl_games.csv'))
g = g[(g.game_type == 'REG') & g.result.notna() & g.total_line.notna() & g.over_odds.notna() & g.home_spread_odds.notna()].copy()
def imp(a):
    a = a.astype(float); return np.where(a < 0, -a / (-a + 100), 100 / (a + 100))
po, pu = imp(g.over_odds), imp(g.under_odds); g['p_over'] = po / (po + pu)
ph, pa = imp(g.home_spread_odds), imp(g.away_spread_odds); g['p_home'] = ph / (ph + pa)
g = g[(g.total != g.total_line) & (g.result != g.spread_line)].copy()  # drop pushes
g['y_over'] = (g.total > g.total_line).astype(int); g['y_home'] = (g.result > g.spread_line).astype(int)  # result = home - away; spread_line = home favoured by
outd = g.roof.isin(['outdoors', 'open'])
GM = {'wind15': (outd & (g.wind >= 15)).values, 'wind10': (outd & (g.wind >= 10)).values, 'cold32': (g.temp <= 32).values, 'dome': g.roof.isin(['dome', 'closed']).values,
      'div_game': (g.div_game == 1).values, 'rest_adv_home': ((g.home_rest - g.away_rest) >= 3).values, 'rest_adv_away': ((g.away_rest - g.home_rest) >= 3).values,
      'big_total': (g.total_line >= 50).values, 'small_total': (g.total_line <= 38).values,
      'primetime': (g.weekday.isin(['Monday', 'Thursday']) | ((g.weekday == 'Sunday') & (g.gametime.astype(str) >= '20:00'))).values,
      'late_season': (g.week >= 15).values, 'big_fav': (g.spread_line >= 7).values, 'home_dog': (g.spread_line < 0).values}
g_scr = (g.season <= 2019).values
_gall = pd.read_csv(os.path.join(ROOT, 'data/raw/nfl_games.csv'))
_gall['outd'] = _gall.roof.isin(['outdoors', 'open'])
_fl = {'wind15': (_gall.outd & (_gall.wind >= 15)), 'wind10': (_gall.outd & (_gall.wind >= 10)), 'cold32': (_gall.temp <= 32), 'dome': _gall.roof.isin(['dome', 'closed'])}
_has = {'wind15': _gall.wind.notna(), 'wind10': _gall.wind.notna(), 'cold32': _gall.temp.notna(), 'dome': _gall.roof.notna()}
NFLP_FLAG = {k: dict(zip(_gall.game_id, zip(_fl[k].values, _has[k].values))) for k in _fl}  # screen 2006-2019 (odds coverage), pseudo-OOS 2020-2025

def kalshi_price(ps):
    a = np.minimum(ps + 0.01, 0.99); return a, 0.07 * a * (1 - a)

def eval_props(d, mask, stat, side, view, pband=None):
    m = np.array(mask, dtype=bool)
    if stat != 'all': m &= (d.market == stat).values
    yo = d.y.values; pn = d.p_nv.values
    y = yo if side == 'over' else 1 - yo; ps = pn if side == 'over' else 1 - pn
    if pband: m &= (ps >= pband[0]) & (ps < pband[1])
    return y, ps, m

def block(y, ps, m, view, cl):
    if view == 'dabble':
        pr = np.full(m.sum(), E.DABBLE_BE); fee = np.zeros(m.sum())
    else:
        pr, fee = kalshi_price(ps[m])
    s = E.stats(y[m], pr, fee, cl[m])
    if s.get('n'): s['hit_minus_nv'] = float(np.mean(y[m] - ps[m]))
    return s

rows = []
ftm = {}
for idea in bank:
    t = idea.get('test')
    r = dict(id=idea['id'], family=idea['family'], market_type=idea['market_type'], sport=idea['sport'], factor=idea['factor'], stat=idea['stat'], side=idea['side'])
    if not t:
        r['status'] = 'untestable'; rows.append(r); continue
    ds = t['ds']
    if ds in ('nba', 'nhl', 'nfl'):
        d = {'nba': nba, 'nhl': nhl, 'nfl': nfl}[ds]
        if ds == 'nba':
            mask = np.ones(len(d), bool)
            for f in t['factors']: mask &= NBA_MASK[f]
        else:
            mask = QMASK[(ds, t['qf'])].copy() if t.get('qf') else np.ones(len(d), bool)
        y, ps, m = eval_props(d, mask, t['stat'], t['side'], t['view'], t.get('pband'))
        sp = SPLIT[ds](d).values; cl = d.gid.astype(str).values
        a = block(y, ps, m & sp, t['view'], cl); b = block(y, ps, m & ~sp, t['view'], cl)
        r['screen_period'] = {'nba': '2023-24+2024-25', 'nhl': '2023-2025 seasons', 'nfl': '2023+2024'}[ds]; r['oos_period'] = {'nba': '2025-26', 'nhl': '2026 season', 'nfl': '2025'}[ds]
        r['price_view'] = 'dabble .5345' if t['view'] == 'dabble' else 'kalshi proxy nv+1c+fee'
    elif ds == 'nflp':
        d = nfl
        fl = NFLP_FLAG[t['g']]
        mask = np.array([fl.get(x, (False, False))[0] and fl.get(x, (False, False))[1] for x in d.gid.values], dtype=bool)
        y, ps, m = eval_props(d, mask, t['stat'], t['side'], t['view'])
        sp = SPLIT['nfl'](d).values; cl = d.gid.astype(str).values
        a = block(y, ps, m & sp, 'kalshi', cl); b = block(y, ps, m & ~sp, 'kalshi', cl)
        r['screen_period'] = '2023+2024'; r['oos_period'] = '2025'; r['price_view'] = 'kalshi proxy nv+1c+fee'
    elif ds == 'nflg':
        names = t['g'] if isinstance(t['g'], list) else [t['g']]
        mask = np.ones(len(g), bool)
        for nm in names: mask &= GM[nm]
        if t['stat'] == 'total':
            y = g.y_over.values if t['side'] == 'over' else 1 - g.y_over.values; ps = g.p_over.values if t['side'] == 'over' else 1 - g.p_over.values
        else:
            y = g.y_home.values if t['side'] == 'home' else 1 - g.y_home.values; ps = g.p_home.values if t['side'] == 'home' else 1 - g.p_home.values
        cl = g.game_id.astype(str).values
        a = block(y, ps, mask & g_scr, 'kalshi', cl); b = block(y, ps, mask & ~g_scr, 'kalshi', cl)
        r['screen_period'] = '2006-2019'; r['oos_period'] = '2020-2025'; r['price_view'] = 'kalshi proxy nv+1c+fee'
    elif ds == 'ft':
        d = ft
        m = np.array(d.eval(t['cond']).fillna(False).values, dtype=bool) if t['cond'] else np.ones(len(d), bool)
        if t['sport'] != 'all': m &= (d.sport == t['sport']).values
        if t['side'] != 'any': m &= (d.side == t['side']).values
        sp = (d.tip_date <= '2026-12-05').values
        def fb(mm):
            s = E.stats(d.y.values[mm], d.ask.values[mm], d.fee.values[mm], d.cluster.values[mm])
            if s.get('n'): s['hit_minus_nv'] = float(np.mean(d.y.values[mm] - d.ask.values[mm]))
            return s
        a = fb(m & sp); b = fb(m & ~sp)
        r['screen_period'] = 'tips Dec 3-5'; r['oos_period'] = 'tips Dec 6-7'; r['price_view'] = 'kalshi ask + logged fee'
    elif ds == 'real':
        rl = real[real.result.notna()].copy(); rl['y'] = (rl.result == rl.side).astype(int)
        rl = rl[pd.to_numeric(rl.ask, errors='coerce').notna()].copy(); rl['ask'] = rl.ask.astype(float); rl = rl.drop_duplicates(['ticker', 'side']); rl['fee'] = rl.fee.fillna(0.07 * rl.ask * (1 - rl.ask))
        sel = t['sel']
        if sel == 'model_top_unbet':
            bet = set(zip(real.ticker, real.side))
            d = ft[(ft.cal_p >= 0.80) & (ft.ask <= ft.cal_p)].copy()
            d = d[[(tk, sd) not in bet for tk, sd in zip(d.ticker, d.side)]]
            d['slate'] = d.tip_date
        else:
            d = rl if sel == 'bet_legs' else rl[rl.side == ('no' if sel.endswith('no') else 'yes')]
            d = d.copy(); d['slate'] = d.slate_date
        sp = (d.slate <= '2026-12-03').values
        def fr(mm):
            s = E.stats(d.y.values[mm], d.ask.values[mm].astype(float), d.fee.values[mm].astype(float), d.cluster.values[mm])
            if s.get('n'): s['hit_minus_nv'] = float(np.mean(d.y.values[mm] - d.ask.values[mm].astype(float)))
            return s
        a = fr(sp); b = fr(~sp)
        r['screen_period'] = 'slate/tips <= Dec 3'; r['oos_period'] = 'Dec 4-7'; r['price_view'] = 'kalshi ask + fee'
    for k, v in a.items(): r['s_' + k] = v
    for k, v in b.items(): r['o_' + k] = v
    mn, mc = (30, 10) if ds in ('ft', 'real') else (100, 30)
    r['status'] = 'tested' if a.get('n', 0) >= mn and a.get('clusters', 0) >= mc and a.get('p') == a.get('p') else 'insufficient_n'
    rows.append(r)

res = pd.DataFrame(rows)
tested = res.status == 'tested'
passed, qv, thr = E.bh(res.loc[tested, 's_p'].values, Q)
res['bh_q'] = np.nan; res.loc[tested, 'bh_q'] = qv
res['bh_pass'] = False; res.loc[tested, 'bh_pass'] = passed
res['oos_confirms'] = res.bh_pass & (res.o_roi > 0) & (res.o_p < 0.10)
res['verdict'] = np.where(res.status != 'tested', res.status, np.where(res.bh_pass, 'PROMISING - needs fresh OOS', 'fail_screen'))
# attach verdict + frozen rule to bank
byid = res.set_index('id')
for idea in bank:
    rr = byid.loc[idea['id']]
    idea['screen_status'] = rr['verdict']
    if rr['verdict'].startswith('PROMISING'):
        t = idea['test']
        idea['frozen_rule'] = f"FROZEN {pd.Timestamp.now(tz='America/Los_Angeles'):%Y-%m-%d %H:%M %Z}: test={json.dumps(t)}; quantile cutoffs from screen period: {json.dumps({str(k): round(float(v), 4) for k, v in QS.items() if k[0] in str(t)})}; grade ONLY games tipping after 2026-12-08; buy at live Kalshi ask, P&L after taker fee; success = ROI > 0 with one-sided p < .05 on >= 300 legs / 60 games"
with open(os.path.join(OUT, 'idea_bank.jsonl'), 'w') as f:
    for idea in bank: f.write(json.dumps(idea, default=str) + '\n')
cols = ['id', 'family', 'market_type', 'sport', 'factor', 'stat', 'side', 'price_view', 'status', 'screen_period', 's_n', 's_clusters', 's_hit', 's_avg_price', 's_avg_fee', 's_roi',
        's_hit_minus_nv', 's_z', 's_p', 'bh_q', 'bh_pass', 'oos_period', 'o_n', 'o_clusters', 'o_hit', 'o_avg_price', 'o_roi', 'o_hit_minus_nv', 'o_p', 'oos_confirms', 'verdict']
res[cols].to_csv(os.path.join(OUT, 'screen_results.csv'), index=False, float_format='%.5g')
summ = dict(total=len(bank), testable=int(sum(1 for i in bank if i['testable_now'])), tested=int(tested.sum()), insufficient=int((res.status == 'insufficient_n').sum()),
            untestable=int((res.status == 'untestable').sum()), bh_survivors=int(res.bh_pass.sum()), bh_p_threshold=thr, q=Q,
            raw_p05=int((res.loc[tested, 's_p'] < 0.05).sum()), expected_null_p05=round(0.05 * tested.sum(), 1),
            oos_confirmed=int(res.oos_confirms.sum()), by_family=res[tested].groupby('family').size().to_dict(),
            survivors_by_family=res[res.bh_pass].groupby('family').size().to_dict(), quantiles={str(k): float(v) for k, v in QS.items()})
json.dump(summ, open(os.path.join(OUT, 'screen_summary.json'), 'w'), indent=1, default=str)
print(json.dumps(summ, indent=1, default=str)[:3000])
