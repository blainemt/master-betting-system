#!/usr/bin/env python3
"""Priority item: minutes risk on NBA prop legs."""
import json, collections, os, math
os.chdir('/workspace/master-betting')
W = 'research/autopsy/work'
L = json.load(open(f'{W}/legs_enriched.json'))
P = [l for l in L if l['sport'] == 'nba' and l['mtype'].startswith('prop_') and l['outcome'] in ('hit', 'miss') and l.get('act_min') is not None]
print('NBA prop decided ticket-legs with minutes', len(P), 'distinct', len({(l['market_ticker'], l['side']) for l in P}))
def dd(rows):
    s = {}
    for r in rows: s.setdefault((r['market_ticker'], r['side']), r)
    return list(s.values())
def hr(rows):
    n = len(rows); h = sum(r['outcome'] == 'hit' for r in rows)
    pr = [r['price'] for r in rows if r['price'] is not None]
    return f"n={n} hit={100*h/n:.1f}% price={100*sum(pr)/len(pr):.1f}%" if n and pr else f"n={n} hit={(100*h/n if n else 0):.1f}%"

print('\n== actual minutes buckets (post-game, descriptive) ==')
for name, cond in [('DNP/0 min', lambda r: r['act_min'] == 0), ('1-9', lambda r: 0 < r['act_min'] < 10), ('10-14', lambda r: 10 <= r['act_min'] < 15),
                   ('15-19', lambda r: 15 <= r['act_min'] < 20), ('20-24', lambda r: 20 <= r['act_min'] < 25), ('25-29', lambda r: 25 <= r['act_min'] < 30),
                   ('30+', lambda r: r['act_min'] >= 30)]:
    rs = [r for r in P if cond(r)]
    yes = [r for r in rs if r['side'] == 'yes']; no = [r for r in rs if r['side'] == 'no']
    print(f"{name}: all {hr(dd(rs))} | YES {hr(dd(yes))} | NO {hr(dd(no))}")

print('\n== actual minutes vs L5 baseline ==')
Q = [r for r in P if r.get('base_l5_min')]
for name, cond in [('<50% of L5', lambda r: r['act_min'] < 0.5*r['base_l5_min']), ('50-75%', lambda r: 0.5*r['base_l5_min'] <= r['act_min'] < 0.75*r['base_l5_min']),
                   ('75-100%', lambda r: 0.75*r['base_l5_min'] <= r['act_min'] < r['base_l5_min']), ('>=100%', lambda r: r['act_min'] >= r['base_l5_min'])]:
    rs = [r for r in Q if cond(r)]
    print(f"{name}: all {hr(dd(rs))} | YES {hr(dd([r for r in rs if r['side']=='yes']))} | NO {hr(dd([r for r in rs if r['side']=='no']))}")

print('\n== pregame baseline L5 minutes (knowable before tip) ==')
for name, cond in [('<15', lambda b: b < 15), ('15-20', lambda b: 15 <= b < 20), ('20-25', lambda b: 20 <= b < 25), ('25-30', lambda b: 25 <= b < 30), ('30+', lambda b: b >= 30)]:
    rs = [r for r in Q if cond(r['base_l5_min'])]
    print(f"L5 {name}: all {hr(dd(rs))} | YES {hr(dd([r for r in rs if r['side']=='yes']))} | NO {hr(dd([r for r in rs if r['side']=='no']))}")
print('\n== pregame start rate L10 ==')
Q2 = [r for r in P if r.get('base_start_rate_l10') is not None]
for name, cond in [('bench (start rate <0.3)', lambda b: b < 0.3), ('swing 0.3-0.7', lambda b: 0.3 <= b < 0.7), ('starter >=0.7', lambda b: b >= 0.7)]:
    rs = [r for r in Q2 if cond(r['base_start_rate_l10'])]
    print(f"{name}: all {hr(dd(rs))} | YES {hr(dd([r for r in rs if r['side']=='yes']))} | NO {hr(dd([r for r in rs if r['side']=='no']))}")

print('\n== logged projected_minutes at placement ==')
Q3 = [r for r in P if r.get('proj_min_logged') is not None]
print('legs with logged projection', len(Q3), 'distinct', len(dd(Q3)))
for name, cond in [('<15', lambda b: b < 15), ('15-20', lambda b: 15 <= b < 20), ('20-25', lambda b: 20 <= b < 25), ('25-30', lambda b: 25 <= b < 30), ('30+', lambda b: b >= 30)]:
    rs = [r for r in Q3 if cond(float(r['proj_min_logged']))]
    if rs: print(f"proj {name}: all {hr(dd(rs))} | YES {hr(dd([r for r in rs if r['side']=='yes']))} | NO {hr(dd([r for r in rs if r['side']=='no']))}")

print('\n== blowout (final margin >= 20) ==')
for name, cond in [('margin>=20', lambda r: (r.get('game_margin') or 0) >= 20), ('margin<20', lambda r: r.get('game_margin') is not None and r['game_margin'] < 20)]:
    rs = [r for r in P if cond(r)]
    print(f"{name}: all {hr(dd(rs))} | YES {hr(dd([r for r in rs if r['side']=='yes']))} | NO {hr(dd([r for r in rs if r['side']=='no']))}")
print('\n== pregame abs spread ==')
for name, cond in [('<6', lambda b: b < 6), ('6-10', lambda b: 6 <= b < 10), ('10-14', lambda b: 10 <= b < 14), ('14+', lambda b: b >= 14)]:
    rs = [r for r in P if r.get('abs_spread') is not None and cond(r['abs_spread'])]
    print(f"spread {name}: all {hr(dd(rs))} | YES {hr(dd([r for r in rs if r['side']=='yes']))} | NO {hr(dd([r for r in rs if r['side']=='no']))}")

# misses attribution
M = dd([r for r in P if r['outcome'] == 'miss'])
print('\ndistinct NBA prop misses with minutes', len(M))
low = [r for r in M if r.get('base_l5_min') and r['act_min'] < 0.6 * r['base_l5_min']]
verylow = [r for r in M if r['act_min'] < 15]
print('misses where actual min < 60% of L5 baseline:', len(low), '; misses with <15 actual min:', len(verylow), '; DNP:', sum(r['act_min'] == 0 for r in M))
print('of those low-minute misses, YES side:', sum(r['side'] == 'yes' for r in low), 'NO side:', sum(r['side'] == 'no' for r in low))
for r in sorted(low, key=lambda r: r['act_min'])[:40]:
    print(f"  {r['market_ticker']} {r['side']} price={r['price']} act_min={r['act_min']} L5={r['base_l5_min']:.1f} starter={r['act_starter']} start_rate={r.get('base_start_rate_l10')} margin={r.get('game_margin')} dnp={r.get('act_dnp')} {r.get('dnp_reason')}")
# Portis history
print('\nPortis baseline:')
for r in P:
    if 'PORTIS' in r['market_ticker']:
        print(r['market_ticker'], r['side'], r['outcome'], r['price'], 'min', r['act_min'], 'L5', r.get('base_l5_min'), 'start_rate', r.get('base_start_rate_l10'), 'starter', r['act_starter'])
