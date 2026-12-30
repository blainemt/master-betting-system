#!/usr/bin/env python3
import json, collections, os, statistics
os.chdir('/workspace/master-betting')
W = 'research/autopsy/work'
L = json.load(open(f'{W}/legs_enriched.json'))
def dd(rows):
    s = {}
    for r in rows: s.setdefault((r['market_ticker'], r['side']), r)
    return list(s.values())
def hr(rows):
    rows = dd(rows); n = len(rows)
    if not n: return 'n=0'
    h = sum(r['outcome'] == 'hit' for r in rows)
    pr = [r['price'] for r in rows if r['price'] is not None]
    return f"n={n} hit={100*h/n:.1f}% price={100*sum(pr)/len(pr) if pr else float('nan'):.1f}%"
P = [l for l in L if l['sport'] == 'nba' and l['mtype'].startswith('prop_') and l['outcome'] in ('hit', 'miss')]
Y = [l for l in P if l['side'] == 'yes' and l['price'] is not None and l['price'] >= 0.85]
print('YES NBA props priced >=85, distinct', len(dd(Y)))
print('-- by L5 baseline minutes --')
for name, c in [('<20', lambda b: b < 20), ('20-25', lambda b: 20 <= b < 25), ('25-30', lambda b: 25 <= b < 30), ('30+', lambda b: b >= 30)]:
    print(' L5', name, hr([r for r in Y if r.get('base_l5_min') is not None and c(r['base_l5_min'])]))
print('-- by L10 start rate --')
for name, c in [('bench <0.5', lambda b: b < 0.5), ('starter >=0.5', lambda b: b >= 0.5)]:
    print(' ', name, hr([r for r in Y if r.get('base_start_rate_l10') is not None and c(r['base_start_rate_l10'])]))
print('-- by logged projected minutes --')
for name, c in [('<20', lambda b: b < 20), ('20-25', lambda b: 20 <= b < 25), ('25-30', lambda b: 25 <= b < 30), ('30+', lambda b: b >= 30)]:
    print(' proj', name, hr([r for r in Y if r.get('proj_min_logged') is not None and c(float(r['proj_min_logged']))]))
print('-- by minutes variability: L5 min std? use share of last games under 15? skip')
print('-- by pregame spread --')
for name, c in [('<6', lambda b: b < 6), ('6-10', lambda b: 6 <= b < 10), ('10+', lambda b: b >= 10)]:
    print(' spread', name, hr([r for r in Y if r.get('abs_spread') is not None and c(r['abs_spread'])]))
print('-- by stat --')
for m in sorted(set(r['mtype'] for r in Y)):
    print(' ', m, hr([r for r in Y if r['mtype'] == m]))
print('-- protected vs not --')
for v in (True, False):
    print('  prot', v, hr([r for r in Y if r['prot'] == v]))
print('-- holdout vs train for L5<25 vs >=25 --')
for per, c in [('train', lambda r: (r.get('placed_date') or '') < '2026-12-28'), ('holdout', lambda r: (r.get('placed_date') or '') >= '2026-12-28')]:
    print(' ', per, 'L5<25', hr([r for r in Y if c(r) and r.get('base_l5_min') is not None and r['base_l5_min'] < 25]), '| L5>=25', hr([r for r in Y if c(r) and r.get('base_l5_min') is not None and r['base_l5_min'] >= 25]))
    print(' ', per, 'bench', hr([r for r in Y if c(r) and r.get('base_start_rate_l10') is not None and r['base_start_rate_l10'] < 0.5]), '| starter', hr([r for r in Y if c(r) and r.get('base_start_rate_l10') is not None and r['base_start_rate_l10'] >= 0.5]))

# Portis today context
print('-- Portis: share of games with < 10 min among bench players baseline --')
# frequency of low-minute games for YES props by baseline
for name, c in [('L5<20', lambda b: b < 20), ('20-25', lambda b: 20 <= b < 25), ('25-30', lambda b: 25 <= b < 30), ('30+', lambda b: b >= 30)]:
    rs = dd([r for r in Y if r.get('base_l5_min') is not None and c(r['base_l5_min']) and r.get('act_min') is not None])
    if rs:
        low = sum(1 for r in rs if r['act_min'] < 0.6 * r['base_l5_min'])
        print(f'  {name}: distinct {len(rs)}, played <60% of L5 minutes: {low} ({100*low/len(rs):.1f}%)')
for name, c in [('bench <0.5', lambda b: b < 0.5), ('starter >=0.5', lambda b: b >= 0.5)]:
    rs = dd([r for r in Y if r.get('base_start_rate_l10') is not None and c(r['base_start_rate_l10']) and r.get('act_min') is not None])
    low = sum(1 for r in rs if r['act_min'] < 0.6 * r['base_l5_min'])
    print(f'  {name}: distinct {len(rs)}, played <60% of L5 minutes: {low} ({100*low/len(rs):.1f}%)')

# NO side NBA props by baseline (low minutes help NO)
N = [l for l in P if l['side'] == 'no' and l['price'] is not None and l['price'] >= 0.85]
print('-- NO NBA props >=85 by L5 --')
for name, c in [('<20', lambda b: b < 20), ('20-25', lambda b: 20 <= b < 25), ('25-30', lambda b: 25 <= b < 30), ('30+', lambda b: b >= 30)]:
    print(' L5', name, hr([r for r in N if r.get('base_l5_min') is not None and c(r['base_l5_min'])]))
