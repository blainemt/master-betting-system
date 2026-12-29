"""CLA-180 P5: ledger live-flag audit, game state at the 5:23 PM PT status time, post-status tickets."""
import json
import math
import collections
from datetime import datetime, timezone, timedelta

S = 'research/claude_architect/reports/CLA-180_scripts/'
PT = timezone(timedelta(hours=-8))
P = [json.loads(l) for l in open(S + 'panel.jsonl')]

# tip map as in p2
tip = collections.defaultdict(list)
for r in P:
    if r['lead'] is not None and r['pl']:
        tip[r['m'].split('-')[1]].append(datetime.fromisoformat(r['pl']) + timedelta(hours=r['lead']))
tipmap = {}
for g, ts in tip.items():
    ts.sort()
    tipmap[g] = ts[len(ts) // 2]
for l in open('research/claude_architect/reports/CLA-174_scripts/panel_dec26.jsonl'):
    r = json.loads(l)
    if r['g'] not in tipmap and r.get('tip'):
        tipmap[r['g']] = datetime.fromisoformat(r['tip']).replace(tzinfo=PT)
# NFL kickoffs from data/raw/nfl_games.csv (Eastern time in the file): CIN@IND 16:30 ET, WAS@MIN 20:00 ET
tipmap.setdefault('26DEC26CININD', datetime(2026, 12, 26, 13, 30, tzinfo=PT))
tipmap.setdefault('26DEC26WASMIN', datetime(2026, 12, 26, 17, 0, tzinfo=PT))
for r in P:
    if r['lead'] is None and r['pl']:
        g = r['m'].split('-')[1]
        if g in tipmap:
            r['lead'] = (tipmap[g] - datetime.fromisoformat(r['pl'])).total_seconds() / 3600.0

# 1. ledger live flag vs computed in-play status (ticket-leg rows)
ct = collections.Counter()
for r in P:
    if r['lead'] is None:
        continue
    ct[('hold' if r['d'] == '2026-12-26' else 'hist', 'inplay' if r['lead'] < 0 else 'pregame', 'flag_live' if r['live'] else 'flag_not_live')] += 1
print('## live-flag audit (ticket-leg rows):')
for k in sorted(ct):
    print('  ', k, ct[k])

# 2. game state at 5:23 PM PT on Dec 26, by unique leg
STATUS = datetime(2026, 12, 26, 17, 23, tzinfo=PT)
DUR = {'nba': 2.4, 'nhl': 2.6, 'nfl': 3.2, 'ncaaf': 3.5}
d26 = [r for r in P if r['d'] == '2026-12-26']


def state(r):
    g = r['m'].split('-')[1]
    t = tipmap.get(g)
    if t is None:
        return 'unknown_start'
    if t > STATUS:
        return 'c_not_started'
    if t + timedelta(hours=DUR.get(r['sp'], 2.6)) < STATUS:
        return 'a_final_or_ending'
    return 'b_in_play'


uq = {}
for r in d26:
    uq.setdefault((r['m'], r['s']), r)
print('\n## Dec 26 unique placed legs by game state at 5:23 PM PT (duration rule of thumb, not a status feed):')
c = collections.defaultdict(lambda: [0, 0, 0, 0.0, 0])
for r in uq.values():
    x = c[state(r)]
    x[0] += 1
    x[1] += r['y']
    if r['a'] is not None:
        x[2] += 1
        x[3] += r['a']
        x[4] += r['y']
for k in sorted(c):
    x = c[k]
    print('  ', k, 'legs', x[0], 'hit%', round(100 * x[1] / x[0], 1), 'priced', x[2], 'mean ask', round(100 * x[3] / max(1, x[2]), 1), 'hit% priced', round(100 * x[4] / max(1, x[2]), 1))
games = collections.Counter()
for g, t in tipmap.items():
    if g.startswith('26DEC26'):
        games['started_by_1723' if t <= STATUS else 'not_started'] += 1
print('   Dec 26 games with a known start:', dict(games), sorted((t.astimezone(PT).strftime('%H:%M'), g[7:]) for g, t in tipmap.items() if g.startswith('26DEC26')))

# 3. tickets after the status time
tk = collections.defaultdict(list)
for r in d26:
    tk[r['tk']].append(r)
CUT = '2026-12-26T17:23:00-08:00'
print('\n## Dec 26 tickets placed after 5:23 PM PT:')
for t in sorted(tk, key=lambda t: tk[t][0]['pl']):
    v = tk[t]
    if v[0]['pl'] < CUT:
        continue
    kn = [r for r in v if r['lead'] is not None]
    print('  ', v[0]['pl'][11:19], v[0].get('tag'), 'graded legs', len(v), 'misses', sum(1 - r['y'] for r in v), 'in-play legs', sum(1 for r in kn if r['lead'] < 0), 'of known', len(kn), 'games', len(set(r['m'].split('-')[1] for r in v)), 'line legs', sum(1 for r in v if r['cl'] in ('D_LINE_YES', 'E_LINE_NO')), 'line misses', sum(1 - r['y'] for r in v if r['cl'] in ('D_LINE_YES', 'E_LINE_NO')), 'PROT YES', sum(1 for r in v if r['cl'] == 'A_PROT_YES'), 'PROT misses', sum(1 - r['y'] for r in v if r['cl'] == 'A_PROT_YES'))
pre = [t for t in tk if tk[t][0]['pl'] < CUT]
ms = sorted(sum(1 - r['y'] for r in tk[t]) for t in pre)
print('   before-status tickets:', len(pre), 'miss counts', ms)
# in-play share of before-status ticket-leg rows
kn = [r for t in pre for r in tk[t] if r['lead'] is not None]
print('   before-status rows with known start', len(kn), 'in-play at placement', sum(1 for r in kn if r['lead'] < 0))

# 4. shallow vs deep in-play, hist + holdout, ask 0.90+
U = {}
for r in P:
    if r['a'] is None or r['lead'] is None or not (0.90 <= r['a'] < 1):
        continue
    b = 'pre' if r['lead'] >= 0 else ('live_first_hour' if r['lead'] >= -1 else 'live_after_first_hour')
    U.setdefault((r['d'], r['m'], r['s'], b), dict(r, b=b))
g = collections.defaultdict(list)
for r in U.values():
    g[('hold' if r['d'] == '2026-12-26' else 'hist') + '|' + r['b']].append(r)
print('\n## ask 0.90+ by depth of play at placement (unique leg x bucket):')
for k in sorted(g):
    v = g[k]
    n = len(v)
    hit = sum(r['y'] for r in v) / n
    p = sum(r['a'] for r in v) / n
    byd = collections.defaultdict(float)
    for r in v:
        byd[r['d']] += r['y'] - r['a'] - (hit - p)
    D = len(byd)
    se = math.sqrt(D / (D - 1) * sum(x * x for x in byd.values())) / n if D > 1 else float('nan')
    print('  ', k, 'n', n, 'D', D, 'hit', round(100 * hit, 1), 'ask', round(100 * p, 1), 'gap', round(100 * (hit - p), 1), 'se', round(100 * se, 1))

# 5. power for the shadow-flag promotion rule: P(pass) under a true gap, normal approximation with a design effect
def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


print('\n## promotion rule power: pass if clustered z <= -2 on (hit - ask), ask 0.93, design effect 2')
for n in (300, 600, 900):
    for true_gap in (0.0, -0.02, -0.038):
        se = math.sqrt(0.93 * 0.07 / n * 2.0)
        print('   n', n, 'true gap', true_gap, 'P(pass)', round(phi((-2 * se - true_gap) / se), 3))
