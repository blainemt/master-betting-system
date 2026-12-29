"""CLA-180 P7: first-hour in-play placed legs scored against the last pre-game tracker mid.

Uses the sibling extract CLA-182_scripts/placed_status.jsonl (unique placed legs, Dec 1-25, with
hz_m = minutes to scheduled start at placement and tmid = latest tracker mid at or before placement).
The tracker stops at the start, so for an in-play placement tmid is the last pre-game mid.
"""
import json
import math
import collections

rows = [json.loads(l) for l in open('research/claude_architect/reports/CLA-182_scripts/placed_status.jsonl')]
print('rows', len(rows), 'with hz_m', sum(1 for r in rows if r.get('hz_m') is not None), 'with tmid', sum(1 for r in rows if r.get('tmid') is not None))


def bk(h):
    if h >= 15:
        return 'a_pre_>15min'
    if h >= 0:
        return 'b_pre_last15min'
    if h >= -15:
        return 'c_0_15min_after'
    if h >= -60:
        return 'd_15_60min_after'
    return 'e_60min+_after'


def stat(v, pf):
    n = len(v)
    hit = sum(r['y'] for r in v) / n
    p = sum(pf(r) for r in v) / n
    byd = collections.defaultdict(float)
    for r in v:
        byd[r['d']] += r['y'] - pf(r) - (hit - p)
    D = len(byd)
    se = math.sqrt(D / (D - 1) * sum(x * x for x in byd.values())) / n if D > 1 else float('nan')
    return 'hit %.1f p %.1f gap %.1f se %.1f' % (100 * hit, 100 * p, 100 * (hit - p), 100 * se)


for lo, hi in ((0.90, 1.0), (0.80, 0.90)):
    print('## ask', lo, hi, '- all placed legs with a known lead: gap against the ask')
    g = collections.defaultdict(list)
    for r in rows:
        if r.get('hz_m') is None or r.get('ask') is None or not (lo <= r['ask'] < hi) or r['y'] not in (0, 1):
            continue
        g[bk(r['hz_m'])].append(r)
    for k in sorted(g):
        v = g[k]
        w = [r for r in v if r.get('tmid') is not None]
        line = '   %-18s n %4d D %2d ask: %s' % (k, len(v), len(set(r['d'] for r in v)), stat(v, lambda r: r['ask']))
        if len(w) >= 5:
            line += ' || with tracker mid n %4d: ask %s | mid %s | mean ask-mid %.1f' % (len(w), stat(w, lambda r: r['ask']), stat(w, lambda r: r['tmid']), 100 * sum(r['ask'] - r['tmid'] for r in w) / len(w))
        print(line)
# first hour pooled, NBA
for name, f in (('first hour, all sports', lambda r: True), ('first hour, NBA', lambda r: r['sport'] == 'nba')):
    v = [r for r in rows if r.get('hz_m') is not None and -60 <= r['hz_m'] < 0 and r.get('ask') is not None and 0.90 <= r['ask'] < 1 and r.get('tmid') is not None and f(r)]
    if v:
        print('##', name, 'ask 0.90+ with tracker mid: n', len(v), 'D', len(set(r['d'] for r in v)), '| ask', stat(v, lambda r: r['ask']), '| mid', stat(v, lambda r: r['tmid']), '| qage median (min)', sorted(r['qage_m'] for r in v)[len(v) // 2], '| by class prot', sum(1 for r in v if r.get('prot')))
