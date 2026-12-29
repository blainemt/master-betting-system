"""CLA-180 P6: where inside the in-play window does the gap sit? (ask 0.90+ and 0.80+)"""
import json
import math
import collections

S = 'research/claude_architect/reports/CLA-180_scripts/'
U = [json.loads(l) for l in open(S + 'panel_units.jsonl')]


def stat(v):
    n = len(v)
    if not n:
        return None
    hit = sum(r['y'] for r in v) / n
    p = sum(r['a'] for r in v) / n
    byd = collections.defaultdict(float)
    for r in v:
        byd[r['d']] += r['y'] - r['a'] - (hit - p)
    D = len(byd)
    se = math.sqrt(D / (D - 1) * sum(x * x for x in byd.values())) / n if D > 1 else float('nan')
    return 'n %d D %d hit %.1f ask %.1f gap %.1f se %.1f' % (n, D, 100 * hit, 100 * p, 100 * (hit - p), 100 * se)


def fine(lead):
    if lead >= 0.25:
        return 'a_pre_>15min'
    if lead >= 0:
        return 'b_pre_last15min'
    if lead >= -0.25:
        return 'c_0_15min_after_start'
    if lead >= -1:
        return 'd_15_60min_after'
    return 'e_60min+_after'


for lo, hi, name in ((0.90, 1.0, 'ask 0.90+'), (0.80, 0.90, 'ask 0.80-0.90')):
    for scope in ('hist', 'hold'):
        X = [r for r in U if lo <= r['a'] < hi and r['lead'] is not None and ((r['d'] == '2026-12-26') == (scope == 'hold'))]
        g = collections.defaultdict(list)
        for r in X:
            g[fine(r['lead'])].append(r)
        print('##', name, scope)
        for k in sorted(g):
            print('  ', k, stat(g[k]))
X = [r for r in U if 0.90 <= r['a'] < 1 and r['lead'] is not None and -1 <= r['lead'] < 0 and r['d'] <= '2026-12-25']
print('## hist first-hour in-play legs at 0.90+ by date:')
g = collections.defaultdict(list)
for r in X:
    g[r['d']].append(r)
for k in sorted(g):
    v = g[k]
    print('  ', k, 'n', len(v), 'hit', sum(r['y'] for r in v), 'mean ask', round(100 * sum(r['a'] for r in v) / len(v), 1), 'classes', dict(collections.Counter(r['cl'][:1] for r in v)), 'sports', dict(collections.Counter(r['sp'] for r in v)))
print('## hist first-hour in-play legs at 0.90+ by class:')
g = collections.defaultdict(list)
for r in X:
    g[r['cl']].append(r)
for k in sorted(g):
    print('  ', k, stat(g[k]))
print('## hist first-hour in-play legs at 0.90+ by sport:')
g = collections.defaultdict(list)
for r in X:
    g[str(r['sp'])].append(r)
for k in sorted(g):
    print('  ', k, stat(g[k]))
w = [r for r in X if r.get('w') is not None]
print('## width known on', len(w), 'of', len(X), 'first-hour legs; mean width (c):', round(100 * sum(r['w'] for r in w) / max(1, len(w)), 1) if w else None, 'wide (>5c):', sum(1 for r in w if r['w'] > 0.05))
P = [r for r in U if 0.90 <= r['a'] < 1 and r['lead'] is not None and r['lead'] >= 0 and r['d'] <= '2026-12-25' and r.get('w') is not None]
print('   pre-game legs with width known:', len(P), 'mean width (c):', round(100 * sum(r['w'] for r in P) / max(1, len(P)), 1), 'wide:', sum(1 for r in P if r['w'] > 0.05))
# leave-one-date-out on the first-hour gap
ds = sorted(set(r['d'] for r in X))
print('## leave-one-date-out, first-hour gap (pp):', [(d[5:], round(100 * (sum(r['y'] - r['a'] for r in X if r['d'] != d) / max(1, sum(1 for r in X if r['d'] != d))), 1)) for d in ds])
