"""Deterministic gate tests for build_dabble16_v2 (no network). v2.2 adds payout-floor, shield-cap, model-side, 2-swap repair and NO_QUALIFYING_SLIP tests. Run: python3 research/dabble_tracking/test_build_dabble16_v2.py"""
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


# ---- v2.2 tests (DP-22: payout floor wins) ----
check('v2.2 model side: model_p 0.50 dropped', b.apply_probability_gates(leg('a', mp=0.50, fair=0.55)) == 'model_side_not_above_50')
check('v2.2 model side: model_p 0.49 dropped', b.apply_probability_gates(leg('a', mp=0.49, fair=0.55)) == 'model_side_not_above_50')
check('v2.2 model side: model_p 0.51 kept', b.apply_probability_gates(leg('a', mp=0.51, fair=0.55)) is None)

def mk(i, mult, p, league='nhl', stat='points', side=None, team=None, game=None, line=1.5):
    side = side or ('more' if i % 2 else 'less')
    return leg(f'v{i}', team=team or f'VT{i}', league=league, stat=stat, side=side, line=line, mult=mult,
               mp=max(p, 0.51), fair=p, game=game or f'VG{i}', p_est=p)

# floor gating: 16 legs x 0.8x ~197x qualifies; a pool that cannot reach the floor is rejected
pool_hi = [mk(i, 0.8, 0.62) for i in range(20)]
legs, info = b.select_payout_floor(pool_hi)
check('v2.2 floor: qualifying 16 returned', legs is not None and len(legs) == 16 and info['status'] == 'QUALIFYING')
check('v2.2 floor: payout >= 25x conservative estimate', legs is not None and b.floor_payout(legs) >= 25.0)
check('v2.2 floor uses conservative estimate not high bracket',
      legs is not None and abs(info['payout'] - b.payout_all16(legs)['estimate']) < 1e-9)

# shield-heavy pool: high-probability 0.5x DD Less legs plus lower-probability 0.8x/0.9x legs
shield_pool = []
for i in range(12):
    shield_pool.append(leg(f'dd{i}', team=f'DT{i}', league='nba', stat='double_double' if i % 4 else 'triple_double',
                           side='less', line=0.5, mult=0.5, mp=0.9, fair=0.86, game=f'DG{i // 2}', p_est=0.86))
for i in range(24):
    shield_pool.append(mk(100 + i, 0.9 if i % 2 else 0.8, 0.60 + (i % 5) * 0.01,
                          league='nhl' if i % 2 else 'nba', stat='shots_on_goal' if i % 2 else 'rebounds'))
legs, info = b.select_payout_floor(shield_pool)
check('v2.2 shield pool: qualifying slip exists', legs is not None and len(legs) == 16)
if legs:
    check('v2.2 shield cap: <= 3 NBA DD/TD Less legs', b.shield_count(legs) <= 3)
    check('v2.2 shield pool: payout >= 25x', b.floor_payout(legs) >= 25.0)
    check('v2.2 shield pool: constraints ok', b.constraint_violations(legs) == [])
    check('v2.2 every leg on model side', all(x['model_p'] > 0.5 for x in legs))
    bk = b.make_backups_floor(legs, shield_pool)
    ok = True
    for z in bk:
        idx = [i for i, x in enumerate(legs) if b.desc(x) == z['replaces']]
        if len(idx) != 1:
            ok = False
            continue
        t = legs[:idx[0]] + [z] + legs[idx[0] + 1:]
        if b.constraint_violations(t) or b.floor_payout(t) < 25.0 or b.shield_count(t) > 3:
            ok = False
    check('v2.2 backups name one replaced leg and keep floor + caps', ok and len(bk) >= 1)
    check('v2.2 backups distinct players', len({b.norm(x['player']) for x in legs + bk}) == len(legs) + len(bk))
four = [leg(f's{i}', team=f'ST{i}', league='nba', stat='double_double', side='less', line=0.5, mult=0.5, mp=0.9, fair=0.86, game=f'SG{i}') for i in range(4)]
rest = [mk(200 + i, 0.8, 0.62) for i in range(12)]
check('v2.2 4 shield legs rejected by constraints', any(v.startswith('shield_cluster') for v in b.constraint_violations(four + rest)))
check('v2.2 3 shield legs allowed by constraints', not any(v.startswith('shield_cluster') for v in b.constraint_violations(four[:3] + rest + [mk(299, 0.8, 0.62)])))
legs_cap1, _ = b.select_payout_floor(shield_pool, shield_cap=1)
check('v2.2 shield cap configurable (1)', legs_cap1 is None or b.shield_count(legs_cap1) <= 1)
b._ACTIVE_SHIELD_CAP = b.SHIELD_CLUSTER_CAP

# model side inside selector: a high-probability leg with model_p <= 0.5 is never chosen
ms_pool = [mk(300 + i, 0.8, 0.62) for i in range(16)]
bad = dict(mk(399, 0.8, 0.95), model_p=0.45)
legs, info = b.select_payout_floor(ms_pool + [bad])
check('v2.2 selector excludes model_p <= 0.5 leg', legs is not None and all(x['player'] != bad['player'] for x in legs))

# teammate points Less/More pair
tp = [mk(400, 0.8, 0.62, stat='points', side='more', team='TT'), mk(401, 0.8, 0.62, stat='points', side='less', team='TT')]
check('v2.2 teammate points Less+More pair rejected', 'teammate_points_less_more_pair' in b.constraint_violations(tp + [mk(410 + i, 0.8, 0.62) for i in range(14)], require_n=None))

# NO_QUALIFYING_SLIP: all 0.5x legs cannot reach 25x
low = [mk(500 + i, 0.5, 0.80) for i in range(20)]
legs, info = b.select_payout_floor(low)
check('v2.2 no qualifying slip -> None', legs is None)
check('v2.2 NO_QUALIFYING_SLIP status', info.get('status') == 'NO_QUALIFYING_SLIP' and 'reason' in info)
check('v2.2 NO_QUALIFYING_SLIP reports best achievable payout', info.get('best_achievable_payout') is not None and info['best_achievable_payout'] < 25.0)
check('v2.2 NO_QUALIFYING_SLIP keeps best-probability reference', isinstance(info.get('best_probability_reference'), dict) and len(info['best_probability_reference']['legs']) == 16)

# 2-swap repair: side-cap lift blocks every 1-leg payout swap; only a paired swap restores feasibility
tw = []
for i in range(11):
    tw.append(leg(f'L{i}', team=f'LT{i}', league='nhl', stat='shots_on_goal', side='less', mult=0.5, mp=0.8, fair=0.80, game=f'LG{i}', p_est=0.80))
for i in range(5):
    tw.append(leg(f'M{i}', team=f'MT{i}', league='nhl', stat='points', side='more', mult=0.5, mp=0.6, fair=0.60, game=f'MG{i}', p_est=0.60))
A = leg('A_lowless', team='AT', league='nhl', stat='shots_on_goal', side='less', mult=0.9, mp=0.7, fair=0.70, game='AG', p_est=0.70)
B = leg('B_more', team='BT', league='nhl', stat='points', side='more', mult=0.5, mp=0.6, fair=0.60, game='BG', p_est=0.60)
check('v2.2 2-swap setup: start valid and below floor', b.constraint_violations(tw) == [] and b.floor_payout(tw) < 0.18)
ups = [t for t in b._one_swaps(tw, tw + [A, B]) if b._lm(t) > b._lm(tw) + 1e-12]
check('v2.2 2-swap setup: no 1-leg swap raises payout', len(ups) == 0)
rep = b._repair_to_floor(tw, tw + [A, B], 0.18)
check('v2.2 2-swap repair reaches floor', rep is not None and b.floor_payout(rep) >= 0.18 and b.constraint_violations(rep) == [])
check('v2.2 2-swap repair brought in both paired legs', rep is not None and {'A_lowless', 'B_more'} <= {x['player'] for x in rep})
legs, info = b.select_payout_floor(tw + [A, B], payout_floor=0.18)
check('v2.2 selector finds the 2-swap-only feasible slip', legs is not None and b.floor_payout(legs) >= 0.18 and len(legs) == 16)

# fast checker agrees with constraint_violations
import random
random.seed(3)
allc = shield_pool + tw + [A, B]
b._prep(allc)
mism = 0
for _ in range(3000):
    smp = random.sample(allc, 16)
    if b.fast_valid(smp) != (not b.constraint_violations(smp)):
        mism += 1
check('v2.2 fast constraint checker matches constraint_violations', mism == 0)

# ---- v2.2 bounded search and clean output ----
import tempfile, json, time
t0 = time.monotonic()
tiny, tiny_info = b.select_payout_floor(shield_pool, time_budget=1e-9)
check('v2.2 time budget stops selector and records it', tiny_info.get('time_budget_reached') and time.monotonic() - t0 < 5)
check('v2.2 time budget never returns a sub-floor slip', tiny is None or (len(tiny) == 16 and b.floor_payout(tiny) >= 25))

tl, ti = b.select_payout_floor(pool_hi, time_budget=45)
check('v2.2 normal run reports bounded search settings', ti.get('two_swap_top_k') == b.TWO_SWAP_TOP_K and ti.get('time_budget_seconds') == 45)

with tempfile.TemporaryDirectory() as td:
    b._prep(tl)
    jp, mp_ = b.write_outputs(td, 'clean', dict(legs=tl, backups=[]), 'clean')
    saved = json.load(open(jp))
    check('v2.2 output excludes internal cache fields', all(not any(k in b._INTERNAL_LEG_KEYS for k in x) for x in saved['legs']))


fails = [n for n, ok in R if not ok]
print(f'\n{len(R) - len(fails)}/{len(R)} passed')
sys.exit(1 if fails else 0)

