#!/usr/bin/env python3
import json, collections, os
os.chdir('/workspace/master-betting')
W = 'research/autopsy/work'
L = json.load(open(f'{W}/legs_enriched.json'))
D = json.load(open(f'{W}/dataset.json')); T = {t['ticker']: t for t in D['tickets']}
byt = collections.defaultdict(list)
for l in L: byt[l['ticket']].append(l)

def split(l):
    d = l.get('placed_date') or ''
    return 'holdout' if d >= '2026-12-28' else 'train'

# ---- situations ----
def dd(rows):
    s = {}
    for r in rows: s.setdefault((r['market_ticker'], r['side']), r)
    return list(s.values())
def line(name, rows):
    rows = dd([r for r in rows if r['outcome'] in ('hit', 'miss')])
    if not rows: return
    n = len(rows); h = sum(r['outcome'] == 'hit' for r in rows)
    pr = [r['price'] for r in rows if r['price'] is not None]
    print(f"{name}: distinct {n}, hit {100*h/n:.1f}%, avg price {100*sum(pr)/len(pr) if pr else float('nan'):.1f}% (priced {len(pr)})")

dec = [l for l in L if l['outcome'] in ('hit', 'miss')]
print('== home/away (subject team), all decided ==')
for ha in ('home', 'away'):
    line(ha, [l for l in dec if l.get('home_away') == ha])
    line(ha + ' props', [l for l in dec if l.get('home_away') == ha and l['mtype'].startswith('prop_')])
print('== back-to-back ==')
for v in (True, False):
    line(f'b2b={v}', [l for l in dec if l.get('b2b') is v])
    line(f'b2b={v} props', [l for l in dec if l.get('b2b') is v and l['mtype'].startswith('prop_')])
    line(f'opp b2b={v}', [l for l in dec if l.get('opp_b2b') is v])
print('== college vs pro, priced >=85 ==')
for grp, sps in [('college', ('cbb', 'cfb', 'cwbb')), ('pro', ('nba', 'nfl', 'nhl'))]:
    line(grp, [l for l in dec if l['sport'] in sps and l['price'] is not None and l['price'] >= 0.85])
    line(grp + ' 90+', [l for l in dec if l['sport'] in sps and l['price'] is not None and l['price'] >= 0.90])
print('== props vs game lines 90+ ==')
line('props 90+', [l for l in dec if l['mtype'].startswith('prop_') and l['price'] is not None and l['price'] >= 0.9])
line('game lines 90+', [l for l in dec if not l['mtype'].startswith('prop_') and l['price'] is not None and l['price'] >= 0.9])
print('== lead time ==')
for name, cond in [('live', lambda l: l['live'] is True), ('0-2h', lambda l: l['live'] is False and l['lead_h'] is not None and l['lead_h'] < 2),
                   ('2-6h', lambda l: l['live'] is False and l['lead_h'] is not None and 2 <= l['lead_h'] < 6),
                   ('6-12h', lambda l: l['live'] is False and l['lead_h'] is not None and 6 <= l['lead_h'] < 12),
                   ('12h+', lambda l: l['live'] is False and l['lead_h'] is not None and l['lead_h'] >= 12)]:
    line(name, [l for l in dec if cond(l)])

# ---- correlation: same player stacks, same game ----
print('\n== same-player stacks within a ticket ==')
stack_stats = collections.Counter()
for t, legs in byt.items():
    tk = T.get(t, {})
    if tk.get('ticket_result') not in ('yes', 'no'): continue
    byp = collections.defaultdict(list)
    for l in legs:
        if l['sport'] in ('nba', 'nhl', 'nfl') and l['mtype'].startswith('prop_'):
            parts = l['market_ticker'].split('-')
            if len(parts) > 2:
                pk = (parts[1], parts[2].rsplit('-', 1)[0])
                byp[pk].append(l)
    for pk, ls in byp.items():
        stats = set(x['mtype'] for x in ls)
        if len(ls) >= 2 and len(stats) >= 2:
            k = 'stack_miss' if any(x['outcome'] == 'miss' for x in ls) else ('stack_hit' if all(x['outcome'] == 'hit' for x in ls) else 'stack_other')
            stack_stats[(split(legs[0]), k)] += 1
            if k == 'stack_miss':
                stack_stats[(split(legs[0]), 'stack_multi_miss' if sum(x['outcome'] == 'miss' for x in ls) >= 2 else 'stack_one_miss')] += 1
print(sorted(stack_stats.items()))

# game clustering: misses per game within ticket
print('\n== miss clustering by game ==')
tot_miss = 0; clustered = 0
for t, legs in byt.items():
    tk = T.get(t, {})
    if tk.get('ticket_result') != 'no': continue
    misses = [l for l in legs if l['outcome'] == 'miss']
    c = collections.Counter(l['game_key'] for l in misses)
    tot_miss += len(misses)
    clustered += sum(v for v in c.values() if v >= 2)
print('missed ticket-legs on losing tickets', tot_miss, 'in games with 2+ misses on same ticket', clustered)

# distinct missed legs that killed the most tickets
kill = collections.Counter(); info = {}
for t, legs in byt.items():
    tk = T.get(t, {})
    if tk.get('ticket_result') != 'no': continue
    for l in legs:
        if l['outcome'] == 'miss':
            k = (l['market_ticker'], l['side']); kill[k] += 1; info[k] = l
print('\n== top killer legs (distinct missed legs by # losing tickets they sat on) ==')
for k, v in kill.most_common(25):
    l = info[k]
    print(v, k[0], k[1], 'price', l['price'], 'model', l['model_p'], l['sport'], l['mtype2'], 'live' if l['live'] else '', 'min', l.get('act_min'), 'L5', round(l['base_l5_min'], 1) if l.get('base_l5_min') else None, 'exp', l.get('expiration_value'))
print('distinct missed legs', len(kill), 'missed ticket-legs', sum(kill.values()))
# one-miss tickets: which legs
one = collections.Counter()
for t, legs in byt.items():
    tk = T.get(t, {})
    if tk.get('ticket_result') != 'no': continue
    misses = [l for l in legs if l['outcome'] == 'miss']
    if len(misses) == 1:
        l = misses[0]; one[(l['market_ticker'], l['side'])] += 1
print('\n== legs that were the lone miss (ticket lost by one leg) ==')
for k, v in one.most_common(20):
    l = info[k]
    print(v, k[0], k[1], 'price', l['price'], 'model', l['model_p'], l['sport'], l['mtype2'], 'min', l.get('act_min'))
print('one-miss tickets', sum(one.values()))
# miss share by type
print('\n== share of missed ticket-legs by type vs share of all ticket-legs ==')
allc = collections.Counter(f"{l['sport']}:{l['mtype2']}" for l in dec)
mc = collections.Counter(f"{l['sport']}:{l['mtype2']}" for l in dec if l['outcome'] == 'miss')
tm = sum(mc.values()); ta = sum(allc.values())
for k, v in mc.most_common(20):
    print(f"{k}: misses {v} ({100*v/tm:.1f}% of misses) vs {100*allc[k]/ta:.1f}% of legs; miss rate {100*v/allc[k]:.1f}%")
