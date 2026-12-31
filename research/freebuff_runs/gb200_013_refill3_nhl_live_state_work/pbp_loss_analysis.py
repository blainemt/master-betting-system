#!/usr/bin/env python3
"""PBP loss-event deep dive for GB200-013 refill pass 3.

Streams the 4-season PBP cache once. For selected base rules, counts loss
states/games and evaluates a fixed list of new R3 filter conditions on the
same base (rescue analysis). Also stores capped loss-event examples and
feature profiles for the 3+ anchors, the 2-goal base and the 1-goal bases.
"""
import json, glob, gzip, collections, os, math, time
from live_features_r3 import Tracker, annotate_sequence, match_rule

OUT = os.path.dirname(os.path.abspath(__file__))
CACHE = '/workspace/master-betting/research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz'

BASES = [
    ('P3|margin>=3|t[0,1200]', (3, 3, '>=', 3, 0, 1200)),
    ('P3|margin==3|t[0,1200]', (3, 3, '==', 3, 0, 1200)),
    ('P3|margin>=3|t[0,300]', (3, 3, '>=', 3, 0, 300)),
    ('P3|margin==2|t[0,300]', (3, 3, '==', 2, 0, 300)),
    ('P3|margin>=2|t[0,300]', (3, 3, '>=', 2, 0, 300)),
    ('P3|margin>=2|t[0,600]', (3, 3, '>=', 2, 0, 600)),
    ('P3|margin>=2|t[0,180]', (3, 3, '>=', 2, 0, 180)),
    ('P3|margin>=1|t[0,180]', (3, 3, '>=', 1, 0, 180)),
    ('P3|margin>=1|t[0,120]', (3, 3, '>=', 1, 0, 120)),
    ('P2|margin>=3|t[1200,2400]', (2, 2, '>=', 3, 1200, 2400)),
    ('P1|margin>=2|t[2400,3600]', (1, 1, '>=', 2, 2400, 3600)),
]

FILTERS = [
    'next2_confirm', 'prev_confirm', 'next_confirm', 'margin_change300>=0',
    'margin_change300>=1', 'min_trail_age>=600', 'last_goal_not_trailer',
    'trail_goals600=0', 'trail_goals600<=1', 'lead_shrank=False',
    'trailing_recent=False', 'peak_eq2', 'peak_ge3', 'min_abs_p3>=2',
    'min_abs_p3>=3', 'tied_p3=False', 'leader_score>=4', 'total>=7',
    'p3_start_same', 'min_sustain>=120',
]


def make_base_spec(p, pmax, mop, mval, tlo, thi):
    return {'pmin': p, 'pmax': pmax, 'mop': mop, 'mval': mval,
            'tlo': float(tlo), 'thi': float(thi),
            'total_min': None, 'total_max': None, 'side': None,
            'min_lead_age': None, 'min_sustain': None, 'trailing_recent': None,
            'lead_shrank': None, 'was_behind': None, 'min_sec_remaining': None,
            'min_quiet': None, 'next_confirm': False, 'obs_ge2': False,
            'lead_changes_max': None, 'led_since_p2': None,
            'min_game_states': None, 'min_clock_span': None}


def filter_ok(fname, r, mv):
    if fname == 'next2_confirm':
        return bool(r.get('next2_confirm_ok') and (r.get('next2_abs_margin') or 0) >= mv)
    if fname == 'prev_confirm':
        return bool(r.get('prev_confirm_ok') and (r.get('prev_abs_margin') or 0) >= mv)
    if fname == 'next_confirm':
        return bool(r.get('next_confirm_ok') and (r.get('next_abs_margin') or 0) >= mv)
    if fname == 'margin_change300>=0':
        v = r.get('margin_change_300')
        return v is not None and v >= 0
    if fname == 'margin_change300>=1':
        v = r.get('margin_change_300')
        return v is not None and v >= 1
    if fname == 'min_trail_age>=600':
        v = r.get('trail_goal_age_eff')
        return v is not None and v >= 600
    if fname == 'last_goal_not_trailer':
        v = r.get('last_goal_by_trailer')
        return v is not None and v is False
    if fname == 'trail_goals600=0':
        return bool(r.get('goal_history_complete') and r.get('trail_goals_600') == 0)
    if fname == 'trail_goals600<=1':
        v = r.get('trail_goals_600')
        return bool(r.get('goal_history_complete') and v is not None and v <= 1)
    if fname == 'lead_shrank=False':
        return bool(r.get('lead_shrank') is False)
    if fname == 'trailing_recent=False':
        return bool(r.get('trailing_recent') is False)
    if fname == 'peak_eq2':
        return r.get('peak_margin') == 2
    if fname == 'peak_ge3':
        return (r.get('peak_margin') or 0) >= 3
    if fname == 'min_abs_p3>=2':
        return bool(r.get('p3_start_known') and (r.get('p3_min_abs') or 0) >= 2)
    if fname == 'min_abs_p3>=3':
        return bool(r.get('p3_start_known') and (r.get('p3_min_abs') or 0) >= 3)
    if fname == 'tied_p3=False':
        return bool(r.get('p3_start_known') and not r.get('tied_in_p3'))
    if fname == 'leader_score>=4':
        v = r.get('leader_score')
        return v is not None and v >= 4
    if fname == 'total>=7':
        return r['total'] >= 7
    if fname == 'p3_start_same':
        return bool(r.get('p3_start_known') and r.get('p3_entry_leader') is not None
                    and r.get('p3_entry_leader') == r.get('lead_side'))
    if fname == 'min_sustain>=120':
        s = (r.get('sustain') or {}).get(mv)
        return s is not None and s >= 120
    return False


def parse_time(s):
    try:
        m, sec = s.split(':')
        return int(m) * 60 + int(sec)
    except Exception:
        return 0


base_specs = {name: make_base_spec(*tup) for name, tup in BASES}
acc = {}
for name, tup in BASES:
    p, pmax, mop, mval, tlo, thi = tup
    acc[name] = {
        'n': 0, 'k': 0, 'games': set(), 'loss_games': set(),
        'seasons': collections.Counter(), 'loss_seasons': collections.Counter(),
        'loss_examples': [],
        'filters': {f: {'n': 0, 'k': 0, 'loss_games': set()} for f in FILTERS},
    }

season_games = collections.Counter()
nfiles = 0
t0 = time.time()
for f in sorted(glob.glob(CACHE)):
    try:
        with gzip.open(f, 'rt') as fh:
            d = json.load(fh)
    except Exception:
        continue
    nfiles += 1
    if d.get('gameType') != 2:
        continue
    hs = (d.get('homeTeam') or {}).get('score')
    as_ = (d.get('awayTeam') or {}).get('score')
    if hs is None or as_ is None or hs == as_:
        continue
    season = str(d.get('season'))
    season_games[season] += 1
    winner_home = hs > as_
    key = d.get('id') or os.path.basename(f)

    goals = []
    for p in (d.get('plays') or []):
        if p.get('type') == 'goal' and p.get('period') is not None:
            gh, ga = p.get('homeScore'), p.get('awayScore')
            if gh is not None and ga is not None:
                goals.append((int(p['period']), parse_time(p.get('time', '0:00')),
                              int(gh), int(ga), p.get('sortOrder') or 0))
    goals.sort(key=lambda x: (x[0], x[1], x[4]))
    tr = Tracker()
    gi = 0
    ng = len(goals)
    cur_h = cur_a = 0
    ticks = []
    for period in (1, 2, 3):
        for tick in range(30, 1201, 30):
            while gi < ng and (goals[gi][0] < period or
                               (goals[gi][0] == period and goals[gi][1] <= tick)):
                cur_h, cur_a = goals[gi][2], goals[gi][3]
                gi += 1
            sec_rem = (4 - period) * 1200.0 - tick
            feat = tr.update(period, sec_rem, cur_h, cur_a)
            feat['event_id'] = key
            ticks.append(feat)
    led_p2_end = 'unknown'
    for t in ticks:
        if t['period'] == 2:
            led_p2_end = t['lead_side']
    for t in ticks:
        if t['period'] == 3:
            t['led_since_p2'] = bool(led_p2_end in ('home', 'away') and
                                     led_p2_end == t['lead_side'])
        else:
            t['led_since_p2'] = False
    annotate_sequence(ticks, [t['elapsed'] for t in ticks])
    feats = []
    for t in ticks:
        if t['lead_side'] is None:
            continue
        t['y'] = 1 if ((t['lead_side'] == 'home') == winner_home) else 0
        feats.append(t)

    for name, spec in base_specs.items():
        a = acc[name]
        mv = spec['mval']
        for r in feats:
            if not match_rule(spec, r):
                continue
            a['n'] += 1
            a['k'] += r['y']
            a['games'].add(key)
            a['seasons'][season] += 1
            if r['y'] == 0:
                a['loss_games'].add(key)
                a['loss_seasons'][season] += 1
                if len(a['loss_examples']) < 40:
                    a['loss_examples'].append({
                        'season': season, 'game_id': key, 'period': r['period'],
                        'sec_remaining': r['sec_remaining'],
                        'score': f"{r['home_score']}-{r['away_score']}",
                        'margin': r['abs_margin'], 'lead_side': r['lead_side'],
                        'peak_margin': r['peak_margin'],
                        'lead_shrank': r['lead_shrank'],
                        'trailing_recent': r['trailing_recent'],
                        'trail_goal_age_eff': r.get('trail_goal_age_eff'),
                        'margin_change_300': r.get('margin_change_300'),
                        'min_abs_p3': r.get('p3_min_abs'),
                        'tied_in_p3': r.get('tied_in_p3'),
                        'next2_confirm_ok': r.get('next2_confirm_ok'),
                        'last_goal_by_trailer': r.get('last_goal_by_trailer'),
                    })
            for fname in FILTERS:
                if filter_ok(fname, r, mv):
                    fa = a['filters'][fname]
                    fa['n'] += 1
                    fa['k'] += r['y']
                    if r['y'] == 0:
                        fa['loss_games'].add(key)

print('pbp files', nfiles, 'scan_seconds', round(time.time() - t0, 1))

out = {'games_by_season': dict(season_games), 'bases': {}}
for name, tup in BASES:
    a = acc[name]
    n, k = a['n'], a['k']
    hit = k / n if n else None
    seasons = {}
    for ssn in sorted(season_games):
        sn = a['seasons'].get(ssn, 0)
        if sn:
            # re-derive k per season is not stored; store n and loss count only
            seasons[ssn] = {'n': sn, 'loss_states': a['loss_seasons'].get(ssn, 0)}
    filters = {}
    for fname in FILTERS:
        fa = a['filters'][fname]
        if fa['n'] == 0:
            continue
        filters[fname] = {
            'n': fa['n'], 'hit': round(fa['k'] / fa['n'], 4),
            'loss_games': len(fa['loss_games']),
            'loss_states': fa['n'] - fa['k'],
            'winners_dropped_pct': round(1 - fa['k'] / k, 4) if k else None,
            'loss_states_captured_pct': round((n - k - (fa['n'] - fa['k'])) / (n - k), 4)
            if (n - k) > 0 else None,
        }
    out['bases'][name] = {
        'n_snap': n, 'n_games': len(a['games']), 'hit': round(hit, 4) if hit is not None else None,
        'loss_states': n - k, 'loss_games': len(a['loss_games']),
        'season_stats': seasons, 'filters': filters,
        'loss_examples': a['loss_examples'],
    }
with open(f'{OUT}/pbp_loss_analysis.json', 'w') as f:
    json.dump(out, f, indent=2)

for name, tup in BASES:
    b = out['bases'][name]
    print(f"\n{name}: n={b['n_snap']} g={b['n_games']} hit={b['hit']} "
          f"loss_states={b['loss_states']} loss_games={b['loss_games']}")
    for fname, fs in sorted(b['filters'].items(),
                            key=lambda kv: -(kv[1]['hit']))[:8]:
        print(f"   {fname:24s} n={fs['n']:6d} hit={fs['hit']:.4f} "
              f"LG={fs['loss_games']:3d} loss_captured={fs['loss_states_captured_pct']} "
              f"winners_dropped={fs['winners_dropped_pct']}")
