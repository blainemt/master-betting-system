#!/usr/bin/env python3
import json, collections, os, math
os.chdir('/workspace/master-betting')
W = 'research/autopsy/work'
L = json.load(open(f'{W}/legs_enriched.json'))
def dd(rows):
    s = {}
    for r in rows: s.setdefault((r['market_ticker'], r['side']), r)
    return list(s.values())
def wilson(h, n, z=1.96):
    if n == 0: return (0, 0)
    ph = h/n; d = 1+z*z/n; c = (ph+z*z/(2*n))/d; r = z*math.sqrt(ph*(1-ph)/n+z*z/(4*n*n))/d
    return c-r, c+r
dec = dd([l for l in L if l['outcome'] in ('hit', 'miss')])
for r in dec:
    r['per'] = 'holdout' if (r.get('placed_date') or '') >= '2026-12-28' else 'train'
print('== model gate, distinct legs priced >= 90 with model_p, by period ==')
for per in ('train', 'holdout', 'all'):
    rs = [r for r in dec if r['price'] is not None and r['price'] >= 0.9 and r['model_p'] is not None and (per == 'all' or r['per'] == per)]
    for name, c in [('model>=price', lambda r: r['model_p'] >= r['price']), ('model<price', lambda r: r['model_p'] < r['price'])]:
        xs = [r for r in rs if c(r)]
        if not xs: continue
        h = sum(x['outcome'] == 'hit' for x in xs); n = len(xs); lo, hi = wilson(h, n)
        print(f" {per} {name}: n={n} hit={100*h/n:.1f}% [{100*lo:.1f},{100*hi:.1f}] price={100*sum(x['price'] for x in xs)/n:.1f}% model={100*sum(x['model_p'] for x in xs)/n:.1f}%")
print('== model calibration overall (distinct, all prices) ==')
rs = [r for r in dec if r['model_p'] is not None]
print(' n', len(rs), 'hit', round(100*sum(r['outcome']=='hit' for r in rs)/len(rs),1), 'model', round(100*sum(r['model_p'] for r in rs)/len(rs),1))
# Brier comparison model vs price where both exist
rs = [r for r in dec if r['model_p'] is not None and r['price'] is not None]
bm = sum((r['model_p'] - (r['outcome']=='hit'))**2 for r in rs)/len(rs)
bp = sum((r['price'] - (r['outcome']=='hit'))**2 for r in rs)/len(rs)
print(' Brier model', round(bm,4), 'Brier price', round(bp,4), 'n', len(rs))
rs9 = [r for r in rs if r['price'] >= 0.9]
bm = sum((r['model_p'] - (r['outcome']=='hit'))**2 for r in rs9)/len(rs9)
bp = sum((r['price'] - (r['outcome']=='hit'))**2 for r in rs9)/len(rs9)
print(' 90+ Brier model', round(bm,4), 'Brier price', round(bp,4), 'n', len(rs9))

print('== candidate weak categories: distinct legs, by period ==')
cats = {
 'NBA PRA': lambda r: r['sport']=='nba' and r['mtype']=='prop_pra',
 'NBA AST': lambda r: r['sport']=='nba' and r['mtype']=='prop_ast',
 'NBA PTS': lambda r: r['sport']=='nba' and r['mtype']=='prop_pts',
 'NBA REB': lambda r: r['sport']=='nba' and r['mtype']=='prop_reb',
 'NBA 3PT': lambda r: r['sport']=='nba' and r['mtype']=='prop_3pt',
 'CBB total': lambda r: r['sport']=='cbb' and r['mtype']=='total',
 'CBB alt_spread': lambda r: r['sport']=='cbb' and r['mtype2']=='alt_spread',
 'CBB moneyline': lambda r: r['sport']=='cbb' and r['mtype']=='moneyline',
 'NHL AST': lambda r: r['sport']=='nhl' and r['mtype']=='prop_ast',
 'NHL team_total': lambda r: r['sport']=='nhl' and r['mtype']=='team_total',
 'NFL props': lambda r: r['sport']=='nfl' and r['mtype'].startswith('prop_'),
 'moneyline any <95': lambda r: r['mtype']=='moneyline' and r['price'] is not None and r['price']<0.95,
 'live': lambda r: r['live'] is True,
 'period markets': lambda r: r['period']=='period',
}
for cn, c in cats.items():
    line = f' {cn}:'
    for per in ('train', 'holdout'):
        for pb, pc in (('all', lambda r: True), ('90+', lambda r: r['price'] is not None and r['price'] >= 0.9)):
            xs = [r for r in dec if c(r) and r['per'] == per and pc(r)]
            if not xs: line += f' | {per} {pb}: n=0'; continue
            h = sum(x['outcome']=='hit' for x in xs); n = len(xs)
            pr = [x['price'] for x in xs if x['price'] is not None]
            line += f" | {per} {pb}: n={n} hit={100*h/n:.1f}% px={100*sum(pr)/len(pr) if pr else float('nan'):.1f}%"
    print(line)

print('== 90+ legs by band and side ==')
for s in ('yes', 'no'):
    for b, lo_, hi_ in [('90-92', .9, .92), ('92-95', .92, .95), ('95-98', .95, .98), ('98+', .98, 1.01)]:
        xs = [r for r in dec if r['side'] == s and r['price'] is not None and lo_ <= r['price'] < hi_]
        if xs:
            h = sum(x['outcome']=='hit' for x in xs)
            print(f" {s} {b}: n={len(xs)} hit={100*h/len(xs):.1f}% px={100*sum(x['price'] for x in xs)/len(xs):.1f}%")
