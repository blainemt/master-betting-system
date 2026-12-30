#!/usr/bin/env python3
"""Counterfactual rule backtests on historical tickets + ticket math."""
import json, collections, os, math
os.chdir('/workspace/master-betting')
W = 'research/autopsy/work'
D = json.load(open(f'{W}/dataset.json'))
L = json.load(open(f'{W}/legs_enriched.json'))
T = {t['ticker']: t for t in D['tickets']}
byt = collections.defaultdict(list)
for l in L: byt[l['ticket']].append(l)

def pkey(l):
    parts = l['market_ticker'].split('-')
    return (parts[1], parts[2].rsplit('-', 1)[0]) if len(parts) > 2 else None

# annotate same-player stack membership
for t, legs in byt.items():
    byp = collections.defaultdict(list)
    for l in legs:
        if l['mtype'].startswith('prop_') and pkey(l): byp[pkey(l)].append(l)
    for pk, ls in byp.items():
        stats = sorted(set(x['mtype'] for x in ls))
        for x in ls:
            x['stack_n'] = len(stats)
            x['stack_stats'] = '+'.join(s.replace('prop_', '') for s in stats)

def is_prop(l): return l['mtype'].startswith('prop_')
def yes_nba_prop(l): return l['sport'] == 'nba' and is_prop(l) and l['side'] == 'yes'
def price(l): return l['price']

RULES = {
 'R01 drop legs priced < 90%': lambda l: price(l) is not None and price(l) < 0.90,
 'R02 drop legs priced < 92%': lambda l: price(l) is not None and price(l) < 0.92,
 'R03 drop legs priced < 85%': lambda l: price(l) is not None and price(l) < 0.85,
 'R04 drop live legs': lambda l: l['live'] is True,
 'R05 drop NBA PRA props': lambda l: l['sport'] == 'nba' and l['mtype'] == 'prop_pra',
 'R06 drop NFL pass TD / pass yds / rec yds / rush yds / TD props': lambda l: l['sport'] == 'nfl' and l['mtype'] in ('prop_passtds', 'prop_passyds', 'prop_recyds', 'prop_rshyds', 'prop_td'),
 'R07 drop CBB totals': lambda l: l['sport'] == 'cbb' and l['mtype'] == 'total',
 'R08 drop moneylines priced < 95%': lambda l: l['mtype'] == 'moneyline' and (price(l) is None or price(l) < 0.95),
 'R09 drop NBA AST props priced < 95%': lambda l: l['sport'] == 'nba' and l['mtype'] == 'prop_ast' and (price(l) is None or price(l) < 0.95),
 'R10 drop NHL team totals': lambda l: l['sport'] == 'nhl' and l['mtype'] == 'team_total',
 'R11 drop NHL AST props': lambda l: l['sport'] == 'nhl' and l['mtype'] == 'prop_ast',
 'R12 model_p >= side_ask gate (drop if model_p < price; keep if model missing)': lambda l: l['model_p'] is not None and price(l) is not None and l['model_p'] < price(l),
 'R13 drop YES NBA props with L5 minutes < 20': lambda l: yes_nba_prop(l) and l.get('base_l5_min') is not None and l['base_l5_min'] < 20,
 'R14 drop YES NBA props with L5 minutes < 25': lambda l: yes_nba_prop(l) and l.get('base_l5_min') is not None and l['base_l5_min'] < 25,
 'R15 drop YES NBA props, bench/rotation (L10 start rate < 0.5)': lambda l: yes_nba_prop(l) and l.get('base_start_rate_l10') is not None and l['base_start_rate_l10'] < 0.5,
 'R16 drop YES NBA props with logged projected minutes < 25': lambda l: yes_nba_prop(l) and l.get('proj_min_logged') is not None and float(l['proj_min_logged']) < 25,
 'R17 drop YES NBA props in games with pregame spread >= 10': lambda l: yes_nba_prop(l) and l.get('abs_spread') is not None and l['abs_spread'] >= 10,
 'R18 no same-player multi-stat stacks (drop all legs of a stacked player)': lambda l: l.get('stack_n', 1) >= 2,
 'R19 drop same-player AST+REB stacks': lambda l: l.get('stack_n', 1) >= 2 and 'ast' in l.get('stack_stats', '') and 'reb' in l.get('stack_stats', ''),
 'R20 drop period (1H/1Q) markets': lambda l: l['period'] == 'period',
 'R21 drop NFL legs': lambda l: l['sport'] == 'nfl',
 'R22 drop legs priced >= 98% (longshot-free? check)': lambda l: price(l) is not None and price(l) >= 0.98,
}

COMBOS = {
 'C1 R01 + R04 + R05 + R06 + R07': ['R01 drop legs priced < 90%', 'R04 drop live legs', 'R05 drop NBA PRA props', 'R06 drop NFL pass TD / pass yds / rec yds / rush yds / TD props', 'R07 drop CBB totals'],
 'C2 C1 + R14 (YES NBA props L5<25)': ['R01 drop legs priced < 90%', 'R04 drop live legs', 'R05 drop NBA PRA props', 'R06 drop NFL pass TD / pass yds / rec yds / rush yds / TD props', 'R07 drop CBB totals', 'R14 drop YES NBA props with L5 minutes < 25'],
 'C3 C1 + R15 (bench YES props)': ['R01 drop legs priced < 90%', 'R04 drop live legs', 'R05 drop NBA PRA props', 'R06 drop NFL pass TD / pass yds / rec yds / rush yds / TD props', 'R07 drop CBB totals', 'R15 drop YES NBA props, bench/rotation (L10 start rate < 0.5)'],
 'C4 C1 + R19 (no AST+REB stacks)': ['R01 drop legs priced < 90%', 'R04 drop live legs', 'R05 drop NBA PRA props', 'R06 drop NFL pass TD / pass yds / rec yds / rush yds / TD props', 'R07 drop CBB totals', 'R19 drop same-player AST+REB stacks'],
 'C5 C2 + R19': ['R01 drop legs priced < 90%', 'R04 drop live legs', 'R05 drop NBA PRA props', 'R06 drop NFL pass TD / pass yds / rec yds / rush yds / TD props', 'R07 drop CBB totals', 'R14 drop YES NBA props with L5 minutes < 25', 'R19 drop same-player AST+REB stacks'],
}

def period_of(t):
    d = t.get('placed_date') or ''
    if d >= '2026-12-28': return 'holdout'
    return 'train'

def eval_rule(dropfns, tickets):
    res = collections.Counter()
    stake_lost_saved = 0.0
    for t in tickets:
        legs = byt.get(t['ticker'], [])
        if not legs: continue
        keep = [l for l in legs if not any(f(l) for f in dropfns)]
        dropped = len(legs) - len(keep)
        res['tickets'] += 1
        res['legs_dropped'] += dropped
        res['legs_total'] += len(legs)
        miss_dropped = sum(1 for l in legs if l['outcome'] == 'miss' and any(f(l) for f in dropfns))
        res['misses_removed'] += miss_dropped
        res['misses_total'] += sum(1 for l in legs if l['outcome'] == 'miss')
        won = t['ticket_result'] == 'yes'
        keep_miss = any(l['outcome'] == 'miss' for l in keep)
        keep_unfin = any(l['outcome'] == 'unfinalized' for l in keep)
        if len(keep) < 2:
            res['tickets_killed_too_few_legs'] += 1
            continue
        if won:
            res['winners_kept'] += 1
        elif keep_miss:
            res['still_lost'] += 1
        elif keep_unfin:
            res['unknown_after'] += 1
        else:
            res['rescued'] += 1  # all misses removed, rest hit
            # payout estimate: stake * (1/prod(price)) if prices known else unknown
            ps = [l['price'] for l in keep if l['price'] is not None]
            if len(ps) == len(keep):
                prod = 1.0
                for p in ps: prod *= p
                res['rescued_fair_return'] += (t['stake'] or 0) / prod if prod > 0 else 0
            res['rescued_stake'] += t['stake'] or 0
        # price product remaining
        ps = [l['price'] for l in keep if l['price'] is not None]
        if len(ps) == len(keep) and ps:
            prod = 1.0
            for p in ps: prod *= p
            res['sum_implied_mult_after'] += 1 / prod
            res['n_mult_after'] += 1
        res['sum_legs_after'] += len(keep)
    return res

closed = [t for t in D['tickets'] if t['ticket_result'] in ('yes', 'no') and byt.get(t['ticker'])]
groups = {'train': [t for t in closed if period_of(t) == 'train'], 'holdout': [t for t in closed if period_of(t) == 'holdout'], 'all': closed}
print('closed tickets', {k: len(v) for k, v in groups.items()}, 'wins', {k: sum(t['ticket_result'] == 'yes' for t in v) for k, v in groups.items()})

results = {}
allrules = dict(RULES)
for cn, parts in COMBOS.items():
    allrules[cn] = parts
lines = []
lines.append('| rule | split | tickets | wins kept | rescued (would win) | still lost | unknown | legs dropped | misses removed / total misses | avg legs after | avg implied mult after | rescued fair return $ |')
lines.append('|---|---|---|---|---|---|---|---|---|---|---|---|')
for rn, spec in allrules.items():
    fns = [RULES[p] for p in spec] if isinstance(spec, list) else [spec]
    for g, ts in groups.items():
        r = eval_rule(fns, ts)
        results[(rn, g)] = dict(r)
        n = r['tickets'] or 1
        lines.append(f"| {rn} | {g} | {r['tickets']} | {r['winners_kept']} | {r['rescued']} | {r['still_lost']} | {r['unknown_after'] + r['tickets_killed_too_few_legs']} | {r['legs_dropped']}/{r['legs_total']} | {r['misses_removed']}/{r['misses_total']} | {r['sum_legs_after']/n:.1f} | {(r['sum_implied_mult_after']/r['n_mult_after']) if r['n_mult_after'] else 0:.0f}x | {r['rescued_fair_return']:.0f} |")
open(f'{W}/step4_rules.md', 'w').write('\n'.join(lines))
json.dump({f'{a}||{b}': v for (a, b), v in results.items()}, open(f'{W}/step4_rules.json', 'w'))
print('\n'.join(lines))
