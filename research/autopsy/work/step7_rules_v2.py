#!/usr/bin/env python3
import json, collections, os, math, statistics
os.chdir('/workspace/master-betting')
W = 'research/autopsy/work'
D = json.load(open(f'{W}/dataset.json'))
L = json.load(open(f'{W}/legs_enriched.json'))
byt = collections.defaultdict(list)
for l in L: byt[l['ticket']].append(l)

def pkey(l):
    parts = l['market_ticker'].split('-')
    return (parts[1], parts[2].rsplit('-', 1)[0]) if len(parts) > 2 else None
for t, legs in byt.items():
    byp = collections.defaultdict(list)
    for l in legs:
        if l['mtype'].startswith('prop_') and pkey(l): byp[pkey(l)].append(l)
    for pk, ls in byp.items():
        stats = sorted(set(x['mtype'] for x in ls))
        for x in ls:
            x['stack_n'] = len(stats)
            x['stack_stats'] = '+'.join(s.replace('prop_', '') for s in stats)

def price(l): return l['price']
def yes_nba_prop(l): return l['sport'] == 'nba' and l['mtype'].startswith('prop_') and l['side'] == 'yes'
R = {
 'R01 drop legs priced < 90%': lambda l: price(l) is not None and price(l) < 0.90,
 'R04 drop live legs': lambda l: l['live'] is True,
 'R05 drop NBA PRA props': lambda l: l['sport'] == 'nba' and l['mtype'] == 'prop_pra',
 'R06 drop NFL yardage/TD/pass-TD props': lambda l: l['sport'] == 'nfl' and l['mtype'] in ('prop_passtds', 'prop_passyds', 'prop_recyds', 'prop_rshyds', 'prop_td'),
 'R07 drop CBB totals': lambda l: l['sport'] == 'cbb' and l['mtype'] == 'total',
 'R12 model_p >= side_ask gate': lambda l: l['model_p'] is not None and price(l) is not None and l['model_p'] < price(l),
 'R14 drop YES NBA props L5 min < 25': lambda l: yes_nba_prop(l) and l.get('base_l5_min') is not None and l['base_l5_min'] < 25,
 'R15 drop YES NBA props bench (start rate < 0.5)': lambda l: yes_nba_prop(l) and l.get('base_start_rate_l10') is not None and l['base_start_rate_l10'] < 0.5,
 'R19 drop same-player AST+REB stacks': lambda l: l.get('stack_n', 1) >= 2 and 'ast' in l.get('stack_stats', '') and 'reb' in l.get('stack_stats', ''),
 'R18 drop all same-player multi-stat stacks': lambda l: l.get('stack_n', 1) >= 2,
 'R23 drop legs with no recorded price': lambda l: price(l) is None,
}
C = {
 'C1 = R01+R04+R05+R06+R07': ['R01 drop legs priced < 90%', 'R04 drop live legs', 'R05 drop NBA PRA props', 'R06 drop NFL yardage/TD/pass-TD props', 'R07 drop CBB totals'],
 'C4 = C1 + R19': ['R01 drop legs priced < 90%', 'R04 drop live legs', 'R05 drop NBA PRA props', 'R06 drop NFL yardage/TD/pass-TD props', 'R07 drop CBB totals', 'R19 drop same-player AST+REB stacks'],
 'C6 = C4 + R15': ['R01 drop legs priced < 90%', 'R04 drop live legs', 'R05 drop NBA PRA props', 'R06 drop NFL yardage/TD/pass-TD props', 'R07 drop CBB totals', 'R19 drop same-player AST+REB stacks', 'R15 drop YES NBA props bench (start rate < 0.5)'],
}
closed = [t for t in D['tickets'] if t['ticket_result'] in ('yes', 'no') and byt.get(t['ticker'])]
def per(t): return 'holdout' if (t.get('placed_date') or '') >= '2026-12-28' else 'train'

def run(fns, ts):
    o = collections.Counter(); mults = []; legs_after = []; realized = 0.0; base_real = 0.0
    for t in ts:
        legs = byt[t['ticker']]
        keep = [l for l in legs if not any(f(l) for f in fns)]
        o['tickets'] += 1
        won = t['ticket_result'] == 'yes'
        base_real += t['pnl'] or 0
        if len(keep) < 2:
            o['no_ticket'] += 1
            continue  # stake not placed, pnl 0
        km = any(l['outcome'] == 'miss' for l in keep)
        ku = any(l['outcome'] == 'unfinalized' for l in keep)
        ps = [l['price'] for l in keep if l['price'] is not None]
        prod = math.prod(ps) if ps and len(ps) == len(keep) else None
        if prod: mults.append(1/prod)
        legs_after.append(len(keep))
        if won:
            o['win'] += 1
            realized += t['pnl'] or 0
        elif km:
            o['loss'] += 1; realized -= t['stake'] or 0
        elif ku:
            o['unknown'] += 1; realized -= t['stake'] or 0  # conservative: count unknown as loss
        else:
            o['rescued'] += 1
            if prod: realized += (t['stake'] or 0) * (1/prod) - (t['stake'] or 0)
            else: o['rescued_noprice'] += 1
    o['median_mult_after'] = statistics.median(mults) if mults else 0
    o['median_legs_after'] = statistics.median(legs_after) if legs_after else 0
    o['cf_pnl'] = realized; o['actual_pnl'] = base_real
    o['stake_placed'] = sum(t['stake'] or 0 for t in ts)
    return o

lines = ['| rule | split | tickets | actual wins kept | rescued | still lost | unknown (counted as loss) | no ticket (<2 legs) | median legs after | median implied mult after | actual P&L $ | counterfactual P&L $ (rescued paid at fair product of leg prices) |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
base = {}
for g in ('train', 'holdout', 'all'):
    ts = [t for t in closed if g == 'all' or per(t) == g]
    o = run([], ts)
    lines.append(f"| baseline (as placed) | {g} | {o['tickets']} | {o['win']} | 0 | {o['loss']} | {o['unknown']} | 0 | {o['median_legs_after']} | {o['median_mult_after']:.0f}x | {o['actual_pnl']:.2f} | {o['actual_pnl']:.2f} |")
for name, spec in list(R.items()) + list(C.items()):
    fns = [R[p] for p in spec] if isinstance(spec, list) else [spec]
    for g in ('train', 'holdout', 'all'):
        ts = [t for t in closed if g == 'all' or per(t) == g]
        o = run(fns, ts)
        lines.append(f"| {name} | {g} | {o['tickets']} | {o['win']} | {o['rescued']} | {o['loss']} | {o['unknown']} | {o['no_ticket']} | {o['median_legs_after']} | {o['median_mult_after']:.0f}x | {o['actual_pnl']:.2f} | {o['cf_pnl']:.2f} |")
open(f'{W}/step7_rules_v2.md', 'w').write('\n'.join(lines))
print('\n'.join(lines))

# correlation: same-game legs
print()
games_per_ticket = []
for t in closed:
    legs = [l for l in byt[t['ticker']] if l['outcome'] != 'void']
    gc = collections.Counter(l.get('game_id') or l['game_key'] for l in legs)
    games_per_ticket.append((len(legs), len(gc), max(gc.values()) if gc else 0))
print('avg legs per game on ticket:', round(sum(a for a, b, c in games_per_ticket)/sum(b for a, b, c in games_per_ticket), 2))
print('avg max legs from one game:', round(statistics.mean(c for a, b, c in games_per_ticket), 2))
