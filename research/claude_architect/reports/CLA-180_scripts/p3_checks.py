"""CLA-180 P3: robustness checks, Dec 26 class counts, NHL finals, fill-to-posted ratios."""
import json
import math
import glob
import collections

S = 'research/claude_architect/reports/CLA-180_scripts/'
U = [json.loads(l) for l in open(S + 'panel_units.jsonl')]
hist = [r for r in U if r['d'] <= '2026-12-25']
hold = [r for r in U if r['d'] == '2026-12-26']


def dgap(rs, f):
    """gap(flagged) minus gap(not flagged), paired date-clustered SE."""
    e = [r for r in rs if f(r)]
    x = [r for r in rs if not f(r)]
    if not e or not x:
        return None
    me = sum(r['y'] - r['a'] for r in e) / len(e)
    mx = sum(r['y'] - r['a'] for r in x) / len(x)
    byd = collections.defaultdict(float)
    for r in e:
        byd[r['d']] += (r['y'] - r['a'] - me) / len(e)
    for r in x:
        byd[r['d']] -= (r['y'] - r['a'] - mx) / len(x)
    D = len(byd)
    se = math.sqrt(D / (D - 1) * sum(v * v for v in byd.values())) if D > 1 else float('nan')
    he = sum(r['y'] for r in e) / len(e)
    hx = sum(r['y'] for r in x) / len(x)
    return {'n_flag': len(e), 'n_rest': len(x), 'hit_flag': round(100 * he, 1), 'hit_rest': round(100 * hx, 1), 'ask_flag': round(100 * sum(r['a'] for r in e) / len(e), 1), 'ask_rest': round(100 * sum(r['a'] for r in x) / len(x), 1), 'd_gap': round(100 * (me - mx), 1), 'se': round(100 * se, 1), 'D': D}


k90 = [r for r in hist if 0.90 <= r['a'] < 1 and r['lv'] != 'UNK']
k80 = [r for r in hist if 0.80 <= r['a'] < 1 and r['lv'] != 'UNK']
print('LIVE minus PRE gap, ask 0.90+:', dgap(k90, lambda r: r['lv'] == 'LIVE'))
print('LIVE minus PRE gap, ask 0.80+:', dgap(k80, lambda r: r['lv'] == 'LIVE'))
print('  excluding *PROT YES, 0.90+:', dgap([r for r in k90 if r['cl'] != 'A_PROT_YES'], lambda r: r['lv'] == 'LIVE'))
print('  NO ceilings only, 0.90+:', dgap([r for r in k90 if r['cl'] == 'C_NO_CEIL'], lambda r: r['lv'] == 'LIVE'))
print('  NBA only, 0.90+:', dgap([r for r in k90 if r['sp'] == 'nba'], lambda r: r['lv'] == 'LIVE'))
print('  non-NBA, 0.90+:', dgap([r for r in k90 if r['sp'] != 'nba'], lambda r: r['lv'] == 'LIVE'))
print('  excluding Dec 18 and Dec 23, 0.90+:', dgap([r for r in k90 if r['d'] not in ('2026-12-18', '2026-12-23')], lambda r: r['lv'] == 'LIVE'))
print('  deep live (lead < -1h) vs rest of live:', dgap([r for r in k90 if r['lv'] == 'LIVE'], lambda r: r['lead'] < -1))
print('  width known rows among live 0.90+:', sum(1 for r in k90 if r['lv'] == 'LIVE' and r.get('w') is not None), 'of', sum(1 for r in k90 if r['lv'] == 'LIVE'))
print('  P3_6h vs shorter pregame, 0.90+:', dgap([r for r in k90 if r['lv'] == 'PRE'], lambda r: r['b'] in ('P3_6h', 'P6h+')))
print('  P3_6h+ vs shorter pregame, excluding *PROT YES:', dgap([r for r in k90 if r['lv'] == 'PRE' and r['cl'] != 'A_PROT_YES'], lambda r: r['b'] in ('P3_6h', 'P6h+')))
lv = [r for r in k90 if r['lv'] == 'LIVE']
print('live 0.90+ by date:', sorted(collections.Counter(r['d'] for r in lv).items()))
print('live 0.90+ by class:', collections.Counter(r['cl'] for r in lv))
print('live 0.90+ lead quartiles:', sorted(r['lead'] for r in lv)[::max(1, len(lv) // 8)])
print('holdout LIVE minus PRE, 0.90+:', dgap([r for r in hold if 0.90 <= r['a'] < 1 and r['lv'] != 'UNK'], lambda r: r['lv'] == 'LIVE'))

# Dec 26 class counts regardless of ask (ticket-leg rows)
P = [json.loads(l) for l in open(S + 'panel.jsonl')]
d26 = [r for r in P if r['d'] == '2026-12-26']
print('\nDec 26 ticket-leg rows by class (any ask):')
c = collections.defaultdict(lambda: [0, 0, 0])
for r in d26:
    w = 'pre1723' if r['pl'][11:19] < '17:23:00' else 'post1723'
    x = c[(w, r['cl'])]
    x[0] += 1
    x[1] += r['y']
    x[2] += 1 if r['a'] is None else 0
for k in sorted(c):
    print('  ', k, 'rows', c[k][0], 'hit%', round(100 * c[k][1] / c[k][0], 1), 'unpriced', c[k][2])
uq = {}
for r in d26:
    uq[(r['m'], r['s'])] = r
print('Dec 26 unique legs', len(uq), 'by class', collections.Counter(r['cl'] for r in uq.values()), 'by sport', collections.Counter(r['sp'] for r in uq.values()))
ln = [r for r in uq.values() if r['cl'] in ('D_LINE_YES', 'E_LINE_NO')]
print('Dec 26 unique line legs:', [(r['m'], r['s'], r['a'], r['y'], r['pl'][11:16]) for r in ln][:40])

# NHL and NBA finals on Dec 26 from ESPN grading files
print('\nDec 26 finals from data/raw/grading:')
for f in sorted(glob.glob('data/raw/grading/espn_n[hb][la]_*.json')):
    try:
        j = json.load(open(f))
    except Exception:
        continue
    try:
        comp = j['header']['competitions'][0]
    except Exception:
        continue
    dt = comp.get('date', '')
    if not (dt.startswith('2026-12-26T') or dt.startswith('2026-12-27T0')):
        continue
    cs = comp.get('competitors', [])
    try:
        tot = sum(int(x.get('score', 0)) for x in cs)
    except Exception:
        tot = None
    print('  ', f.split('/')[-1][:9], dt, [(x['team'].get('abbreviation'), x.get('score')) for x in cs], 'total', tot, comp.get('status', {}).get('type', {}).get('name'))
