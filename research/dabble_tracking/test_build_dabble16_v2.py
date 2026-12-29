"""Deterministic gate tests for build_dabble16_v2 (no network). Run: python3 research/dabble_tracking/test_build_dabble16_v2.py"""
import sys, math
sys.path.insert(0, '/workspace/master-betting/research/dabble_tracking')
import build_dabble16_v2 as b

R = []
def check(name, cond):
    R.append((name, bool(cond)))
    print(('PASS ' if cond else 'FAIL ') + name)

def leg(player, team='AAA', league='nba', stat='rebounds', side='more', line=4.5, mult=0.8, mp=0.60, fair=0.58, sharp=None, game='G1', p_est=None):
    return dict(player=player, team=team, league=league, stat=stat, side=side, line=line, est_multiplier=mult,
                model_p=mp, market_fair_p=fair, sharp_p=sharp, espn_event=game, short=game, p_est=p_est if p_est is not None else min(fair + 0.03, max(mp, fair)),
                start_ts=0, dabble_raw_type=stat)

# 7 pp disagreement cap
check('disagree 7.0pp kept', b.apply_probability_gates(leg('a', mp=0.65, fair=0.58)) is None)
check('disagree 7.1pp dropped', b.apply_probability_gates(leg('a', mp=0.651, fair=0.58)) == 'disagree_gt_7pp')
# multiplier range
check('boost 1.2x dropped', b.apply_probability_gates(leg('a', mult=1.2)) == 'multiplier_outside_0.5_1.0')
check('0.5x allowed', b.apply_probability_gates(leg('a', mult=0.5)) is None)
check('no model_p dropped', b.apply_probability_gates(dict(leg('a'), model_p=None)) == 'no_model_p')
# leak markets need sharp >= 75%
for lg, st, sd, name in [('nba', 'threes', 'less', 'nba_threes_less'), ('nba', 'assists', 'less', 'nba_assists_less'),
                         ('nba', 'points', 'more', 'nba_points'), ('nba', 'points', 'less', 'nba_points'),
                         ('nhl', 'points', 'less', 'nhl_points_less'), ('nhl', 'shots_on_goal', 'less', 'nhl_sog_less')]:
    x = leg('a', league=lg, stat=st, side=sd, sharp=None)
    check(f'leak {name} without sharp dropped', b.apply_probability_gates(x) == 'leak_market_without_sharp_75:' + name)
    x = leg('a', league=lg, stat=st, side=sd, sharp=0.74)
    check(f'leak {name} sharp 74% dropped', b.apply_probability_gates(x) == 'leak_market_without_sharp_75:' + name)
    x = leg('a', league=lg, stat=st, side=sd, sharp=0.76)
    check(f'leak {name} sharp 76% kept', b.apply_probability_gates(x) is None)
check('nba threes more not leak', b.leak_market(leg('a', stat='threes', side='more')) is None)
check('nhl sog more not leak', b.leak_market(leg('a', league='nhl', stat='shots_on_goal', side='more')) is None)
check('standard 1.0x market <65 dropped', b.apply_probability_gates(leg('a', mult=1.0, fair=0.60, mp=0.60)) == 'standard_1x_market_below_65')
check('nhl goals less excluded', b.apply_probability_gates(leg('a', league='nhl', stat='goals', side='less')) == 'nhl_goals_less_standing_exclusion')
# p_est guards
pe = b.compute_p_est(0.90, 0.86, 0.95)
check('p_est <= market+3pp', pe <= 0.89 + 1e-12)
pe = b.compute_p_est(0.55, 0.60, 0.80)
check('p_est <= max(model, market) (no uplift)', pe <= 0.60 + 1e-12)
pe = b.compute_p_est(0.80, 0.50, None)
check('p_est never above market+3pp even if model high', pe <= 0.53 + 1e-12)
# anchor / medium
check('anchor if market>=80', b.is_anchor(leg('a', fair=0.81, mult=0.8)))
check('v2.1: 0.6x at 62% is not an anchor (anchor = market >= 80% only)', not b.is_anchor(leg('a', fair=0.62, mult=0.6)))
check('v2.1: 0.6x at 85% is an anchor', b.is_anchor(leg('a', fair=0.85, mult=0.6)))
check('medium 0.8x not anchor', b.is_medium(leg('a', fair=0.60, mult=0.8)))
check('0.9x neither', not b.is_anchor(leg('a', fair=0.6, mult=0.9)) and not b.is_medium(leg('a', fair=0.6, mult=0.9)))

# constraints
def slip(specs):
    return [leg(f'p{i}', **s) for i, s in enumerate(specs)]
base = slip([dict(team=f'T{i}', game=f'G{i}', side='more' if i % 2 else 'less', league='nhl' if i < 8 else 'nba', stat='points' if i < 8 else 'rebounds') for i in range(16)])
check('valid 16 passes', b.constraint_violations(base) == [])
check('15 legs fails', 'leg_count_15' in b.constraint_violations(base[:15]))
d = [dict(x) for x in base]; d[1]['player'] = d[0]['player']
check('duplicate player fails', 'duplicate_player' in b.constraint_violations(d))
d = [dict(x) for x in base]; d[1]['team'] = d[0]['team']; d[1]['stat'] = d[0]['stat']; d[1]['league'] = d[0]['league']
check('same team same stat fails', 'same_team_same_stat' in b.constraint_violations(d))
d = [dict(x) for x in base]; d[0]['league'] = 'nfl'
check('nfl leg fails', 'non_nba_nhl_leg' in b.constraint_violations(d))
d = slip([dict(team=f'T{i}', game='G1' if i < 3 else f'G{i}', side='less', league='nba') for i in range(16)])
check('3 NBA Less one game fails', 'nba_less_per_game_gt_2' in b.constraint_violations(d))
d = slip([dict(team=f'T{i}', game=f'G{i}', side='more', stat='threes' if i < 3 else 'rebounds', line=0.5 if i < 3 else 4.5) for i in range(16)])
check('3 NBA threes More 0.5 fails', 'nba_threes_more_half_gt_2' in b.constraint_violations(d))
d = slip([dict(team=f'T{i}', game=f'G{i}', side='more' if i < 11 else 'less', league='nhl', stat='points') for i in range(16)])
check('side cap 11 fails', 'side_cap_gt_10' in b.constraint_violations(d))

# payout floor + optimizer
pool = []
for i in range(30):
    lg = 'nhl' if i < 15 else 'nba'
    pool.append(leg(f'q{i}', team=f'T{i}', league=lg, stat=('shots_on_goal' if i % 2 else 'points') if lg == 'nhl' else ('rebounds' if i % 2 else 'double_double'),
                    side='more' if i % 3 else 'less', mult=0.5 if i % 4 == 0 else (0.6 if i % 4 == 1 else 0.8),
                    fair=0.85 if i % 4 == 0 else 0.62, mp=0.85 if i % 4 == 0 else 0.62, game=f'G{i // 3}'))
legs, info = b.optimize(pool)
check('optimizer returns 16 legs', legs is not None and len(legs) == 16)
if legs:
    check('optimizer slip satisfies constraints', b.constraint_violations(legs) == [])
    check('optimizer keeps probability: no leg below floor swapped for payout when replacements are < 70%', min(x['market_fair_p'] for x in legs) >= 0.62)
    print('   optimizer payout %.3fx anchors/medium %s info %s' % (b.payout_all16(legs)['estimate'], b.mix_counts(legs), {k: info[k] for k in ('probability_first_payout', 'payout_floor_met')}))
allshield = [leg(f's{i}', team=f'T{i}', league='nhl', stat='points', mult=0.5, game=f'G{i}') for i in range(16)]
check('sixteen 0.5x below 25x floor', b.payout_all16(allshield)['estimate'] < 25.0)
check('sixteen 0.8x ~197x', abs(b.payout_all16([dict(x, est_multiplier=0.8) for x in allshield])['estimate'] - 197.03) < 0.1)
short, info = b.optimize(pool[:10])
check('short pool -> no slip with reason', short is None and 'reason' in info)

# sharp consensus math
idx = {('nba', 'test player', 'rebounds', 4.5): {'over': {'pinnacle': 1.80, 'fanduel': 1.75}, 'under': {'pinnacle': 2.10, 'fanduel': 2.05}, 'yes': {}, 'no': {}}}
sc = b.sharp_consensus(idx, 'nba', 'Test Player', 'rebounds', 4.5, 'under')
exp = (1/2.10) / (1/1.80 + 1/2.10)
check('sharp consensus uses pinnacle no-vig', sc and abs(sc['sharp_p'] - exp) < 1e-9 and sc['consensus_tier'] == 'sharp')
check('unmatched sharp returns None', b.sharp_consensus(idx, 'nba', 'Nobody', 'rebounds', 4.5, 'under') is None)


# ---- v2.1 tests ----
check('v2.1 disagree exemption: model +10pp but market 85% kept', b.apply_probability_gates(leg('a', mp=0.95, fair=0.85)) is None)
check('v2.1 disagree: model +10pp and market 70% dropped', b.apply_probability_gates(leg('a', mp=0.80, fair=0.70)) == 'disagree_gt_7pp')
check('v2.1 model 11pp below market dropped', b.apply_probability_gates(leg('a', mp=0.60, fair=0.72)) == 'model_below_market_gt_10pp')
check('v2.1 sharp vs dabble gap 9pp dropped', b.apply_probability_gates(dict(leg('a', mp=0.80, fair=0.80), book_disagreement=0.09)) == 'sharp_vs_dabble_disagree_gt_8pp')
check('v2.1 sharp vs dabble gap 5pp kept', b.apply_probability_gates(dict(leg('a', mp=0.80, fair=0.80), book_disagreement=0.05)) is None)
check('v2.1 soccer leg dropped', b.apply_probability_gates(leg('a', league='soccer')) == 'non_core_sport')
check('v2.1 tennis leg dropped', b.apply_probability_gates(leg('a', league='tennis')) == 'non_core_sport')
check('v2.1 p_est equals market anchor (cal cannot pull below)', abs(b.compute_p_est(0.771, 0.817, 0.667) - 0.817) < 1e-12)

def dd(i, team, game, fair=0.86, side='less'):
    return leg(f'dd{i}', team=team, stat='double_double', side=side, line=0.5, mult=0.5, mp=fair, fair=fair, game=game)
alldd = [dd(i, f'T{i}', f'G{i // 2}') for i in range(16)]
check('v2.1 side cap lifted for 16 high-prob Less legs', 'side_cap_gt_10' not in b.constraint_violations(alldd))
lowless = [leg(f'l{i}', team=f'T{i}', game=f'G{i}', side='less', league='nhl', stat='points', fair=0.60) for i in range(16)]
check('side cap still applies to 16 low-prob Less legs', 'side_cap_gt_10' in b.constraint_violations(lowless))
ddg = [dd(0, 'A', 'G1'), dd(1, 'B', 'G1'), dd(2, 'C', 'G1'), dd(3, 'D', 'G2')] + [leg(f'z{i}', team=f'Z{i}', game=f'H{i}', league='nhl', stat='points', side='more') for i in range(12)]
check('v2.1 3 DD Less in one game allowed', 'nba_rare_less_per_game_gt_3' not in b.constraint_violations(ddg) and 'nba_less_per_game_gt_2' not in b.constraint_violations(ddg))
ddg4 = ddg + [dd(4, 'E', 'G1')]
check('v2.1 4 DD Less in one game rejected', 'nba_rare_less_per_game_gt_3' in b.constraint_violations(ddg4, require_n=None))
g5 = [leg(f'g{i}', team=f'Q{i}', game='SAME', league='nhl', stat=f's{i}', side='more' if i % 2 else 'less') for i in range(5)]
check('v2.1 5 legs one game rejected', 'legs_per_game_gt_4' in b.constraint_violations(g5, require_n=None))
dist = b.hit_distribution([0.5] * 2)
check('poisson-binomial sums to 1', abs(sum(b.hit_distribution([0.8] * 16)) - 1) < 1e-9)
check('poisson-binomial 2 coins', abs(dist[1] - 0.5) < 1e-12)

fails = [n for n, ok in R if not ok]
print(f'\n{len(R) - len(fails)}/{len(R)} passed')
sys.exit(1 if fails else 0)

