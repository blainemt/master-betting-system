"""CLA-180 P2: placement-status tables and walk-forward. Reads panel.jsonl (built by p1)."""
import json
import math
import collections
from datetime import datetime, timezone, timedelta

S = 'research/claude_architect/reports/CLA-180_scripts/'
PT = timezone(timedelta(hours=-8))
rows = [json.loads(l) for l in open(S + 'panel.jsonl')]

# ---- A. fill missing leads from a game-code -> tip map
tip = {}
for r in rows:
    if r['lead'] is not None and r['pl']:
        g = r['m'].split('-')[1]
        t = datetime.fromisoformat(r['pl']) + timedelta(hours=r['lead'])
        tip.setdefault(g, []).append(t)
tipmap = {}
for g, ts in tip.items():
    ts.sort()
    tipmap[g] = ts[len(ts) // 2]
for l in open('research/claude_architect/reports/CLA-174_scripts/panel_dec26.jsonl'):
    r = json.loads(l)
    if r['g'] not in tipmap and r.get('tip'):
        tipmap[r['g']] = datetime.fromisoformat(r['tip']).replace(tzinfo=PT)
nfill = 0
for r in rows:
    if r['lead'] is None and r['pl']:
        g = r['m'].split('-')[1]
        if g in tipmap:
            r['lead'] = round((tipmap[g] - datetime.fromisoformat(r['pl'])).total_seconds() / 3600.0, 3)
            nfill += 1
print('leads filled from game map:', nfill)
print('Dec 26 lead coverage:', sum(1 for r in rows if r['d'] == '2026-12-26' and r['lead'] is not None), 'of', sum(1 for r in rows if r['d'] == '2026-12-26'))
unk = collections.Counter(r['m'].split('-')[1] for r in rows if r['d'] == '2026-12-26' and r['lead'] is None)
print('Dec 26 games with unknown tip:', unk.most_common(12))
d26g = sorted((v.astimezone(PT).strftime('%m-%d %H:%M'), g) for g, v in tipmap.items() if '26DEC26' in g or '26DEC27' in g)
print('Dec 26/27 game tips (PT):', d26g)


def bucket(lead):
    if lead is None:
        return 'UNK'
    if lead < 0:
        return 'LIVE'
    if lead < 1:
        return 'P0_1h'
    if lead < 3:
        return 'P1_3h'
    if lead < 6:
        return 'P3_6h'
    return 'P6h+'


for r in rows:
    r['b'] = bucket(r['lead'])
    r['lv'] = 'LIVE' if r['b'] == 'LIVE' else ('UNK' if r['b'] == 'UNK' else 'PRE')
    hh = r['pl'][11:16] if r['pl'] else None
    r['clk'] = None if hh is None else ('a_before_1500' if hh < '15:00' else ('b_1500_1722' if hh < '17:23' else 'c_1723_on'))

# unit of analysis: unique leg x slate x bucket (a leg sits on many tickets)
def dedupe(rs, keyf):
    g = collections.OrderedDict()
    for r in rs:
        if r['a'] is None:
            continue
        k = (r['d'], r['m'], r['s'], keyf(r))
        g.setdefault(k, []).append(r)
    out = []
    for k, v in g.items():
        x = dict(v[0])
        x['a'] = sum(z['a'] for z in v) / len(v)
        x['nt'] = len(v)
        out.append(x)
    return out


def stat(rs, pf=lambda r: r['a']):
    n = len(rs)
    if n == 0:
        return None
    hit = sum(r['y'] for r in rs) / n
    p = sum(pf(r) for r in rs) / n
    gap = hit - p
    byd = collections.defaultdict(float)
    for r in rs:
        byd[r['d']] += (r['y'] - pf(r) - gap)
    D = len(byd)
    se = math.sqrt(D / (D - 1) * sum(v * v for v in byd.values())) / n if D > 1 else float('nan')
    br = sum((r['y'] - pf(r)) ** 2 for r in rs) / n
    return {'n': n, 'D': D, 'hit': round(100 * hit, 1), 'p': round(100 * p, 1), 'gap': round(100 * gap, 1), 'se': round(100 * se, 1), 'brier': round(br, 4)}


def table(title, rs, keyf, pf=lambda r: r['a']):
    print('\n## ' + title)
    g = collections.defaultdict(list)
    for r in rs:
        g[keyf(r)].append(r)
    for k in sorted(g, key=lambda x: str(x)):
        print('  ', k, stat(g[k], pf))


hist = [r for r in rows if r['d'] <= '2026-12-25']
hold = [r for r in rows if r['d'] == '2026-12-26']
print('\nticket-leg rows hist', len(hist), 'hold', len(hold))
print('ticket-leg rows by bucket (hist):', collections.Counter(r['b'] for r in hist))
print('ticket-leg rows by bucket (hold):', collections.Counter(r['b'] for r in hold))

U = dedupe(hist, lambda r: r['b'])
U90 = [r for r in U if 0.90 <= r['a'] < 1.0]
U80 = [r for r in U if 0.80 <= r['a'] < 0.90]
print('unique leg-bucket units hist', len(U), 'at 0.90+', len(U90))
table('T1 hist ask 0.90+ by lead bucket', U90, lambda r: r['b'])
table('T1b hist ask 0.80-0.90 by lead bucket', U80, lambda r: r['b'])
table('T2 hist ask 0.90+ by class x live/pre', U90, lambda r: r['cl'] + '|' + r['lv'])
table('T3 hist ask 0.90+ by sport x live/pre', U90, lambda r: str(r['sp']) + '|' + r['lv'])
table('T4 hist ask 0.90+ by ask band x live/pre', U90, lambda r: ('90_93' if r['a'] < 0.93 else ('93_96' if r['a'] < 0.96 else '96p')) + '|' + r['lv'])
table('T4b hist ask 0.90+ pre-game only, class x lead bucket', [r for r in U90 if r['lv'] == 'PRE'], lambda r: r['cl'][:1] + '|' + r['b'])
Uc = dedupe(hist, lambda r: r['clk'])
table('T5 hist ask 0.90+ by placement clock (PT)', [r for r in Uc if 0.90 <= r['a'] < 1.0], lambda r: str(r['clk']))
table('T5b hist ask 0.90+ clock x live/pre', [r for r in dedupe(hist, lambda r: (r['clk'], r['lv'])) if 0.90 <= r['a'] < 1.0], lambda r: str(r['clk']) + '|' + r['lv'])
# time blocks for the live gap
table('T6 hist ask 0.90+ live/pre by block', U90, lambda r: ('1_Dec02_11' if r['d'] <= '2026-12-11' else ('2_Dec12_21' if r['d'] <= '2026-12-21' else '3_Dec22_25')) + '|' + r['lv'])
# per-date sign count for live minus pre gap
byd = collections.defaultdict(lambda: collections.defaultdict(list))
for r in U90:
    byd[r['d']][r['lv']].append(r)
sign = []
for d in sorted(byd):
    if len(byd[d]['LIVE']) >= 15 and len(byd[d]['PRE']) >= 15:
        gl = stat(byd[d]['LIVE'])
        gp = stat(byd[d]['PRE'])
        sign.append((d, gl['n'], gl['gap'], gp['n'], gp['gap']))
print('\n## per-date live vs pre gap (dates with 15+ each):')
for s in sign:
    print('  ', s)

# ---- C. walk-forward: does a status shift beat the ask and a pooled shift?
def lg(p):
    p = min(max(p, 0.005), 0.995)
    return math.log(p / (1 - p))


def sg(x):
    return 1 / (1 + math.exp(-x))


K = 200.0


def shifts(tr, keyf):
    n = len(tr)
    ys = sum(r['y'] for r in tr) / n
    xs = sum(r['a'] for r in tr) / n
    pooled = lg(ys) - lg(xs)
    cells = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for r in tr:
        c = cells[keyf(r)]
        c[0] += 1
        c[1] += r['y']
        c[2] += r['a']
    out = {}
    for k, (cn, sy, sx) in cells.items():
        out[k] = lg((sy + K * ys) / (cn + K)) - lg((sx + K * xs) / (cn + K))
    return pooled, out


def walk(units, keyfs, min_dates=5, min_train=200, test=None):
    dates = sorted(set(r['d'] for r in units))
    res = []
    for d in dates[min_dates:]:
        tr = [r for r in units if r['d'] < d]
        te = [r for r in units if r['d'] == d]
        if len(tr) < min_train:
            continue
        for r in te:
            o = {'d': d, 'y': r['y'], 'a': r['a'], 'cl': r['cl'], 'lv': r['lv'], 'b': r['b'], 'sp': r['sp']}
            for name, kf in keyfs.items():
                pooled, cs = shifts(tr, kf)
                o['p_pool'] = sg(lg(r['a']) + pooled)
                o['p_' + name] = sg(lg(r['a']) + cs.get(kf(r), pooled))
            res.append(o)
    return res


def score(res, names):
    n = len(res)
    out = {'n': n, 'D': len(set(r['d'] for r in res))}
    for nm in names:
        out['brier_' + nm] = round(sum((r[nm] - r['y']) ** 2 for r in res) / n, 5)
        out['ll_' + nm] = round(-sum(math.log(r[nm]) if r['y'] else math.log(1 - r[nm]) for r in res) / n, 5)
        out['gap_' + nm] = round(100 * (sum(r['y'] for r in res) / n - sum(r[nm] for r in res) / n), 2)
    return out


def cdiff(res, f, g):
    byd = collections.defaultdict(lambda: [0, 0.0])
    for r in res:
        c = byd[r['d']]
        c[0] += 1
        c[1] += (r[f] - r['y']) ** 2 - (r[g] - r['y']) ** 2
    N = sum(c[0] for c in byd.values())
    m = sum(c[1] for c in byd.values()) / N
    D = len(byd)
    se = math.sqrt(D / (D - 1) * sum((c[1] - m * c[0]) ** 2 for c in byd.values())) / N if D > 1 else float('nan')
    return {'diff': round(m, 5), 'se': round(se, 5), 'D': D}


keyfs = {'lv': lambda r: r['lv'], 'bk': lambda r: r['b'], 'cl': lambda r: r['cl'], 'cllv': lambda r: r['cl'] + '|' + r['lv']}
names = ['a', 'p_pool', 'p_lv', 'p_bk', 'p_cl', 'p_cllv']
known = [r for r in U90 if r['lv'] != 'UNK']
wf = walk(known, keyfs)
print('\n## WF hist ask 0.90+ (lead known):', score(wf, names))
for f in ['p_pool', 'p_lv', 'p_bk', 'p_cl', 'p_cllv']:
    print('   brier', f, 'minus ask', cdiff(wf, f, 'a'), '| minus pooled', cdiff(wf, f, 'p_pool'))
for sub, fn in (('LIVE', lambda r: r['lv'] == 'LIVE'), ('PRE', lambda r: r['lv'] == 'PRE'), ('PROT_YES', lambda r: r['cl'] == 'A_PROT_YES'), ('NO_CEIL', lambda r: r['cl'] == 'C_NO_CEIL'), ('LINES', lambda r: r['cl'] in ('D_LINE_YES', 'E_LINE_NO'))):
    ss = [r for r in wf if fn(r)]
    if ss:
        print('   sub', sub, score(ss, ['a', 'p_pool', 'p_lv', 'p_cllv']), 'lv-ask', cdiff(ss, 'p_lv', 'a'))

# selection test: top-16 by ask vs top-16 by status-adjusted probability per slate
sel = collections.defaultdict(list)
for r in wf:
    sel[r['d']].append(r)
ta = tb = tc = 0
ns = 0
for d, v in sel.items():
    if len(v) < 32:
        continue
    ns += 1
    ta += sum(r['y'] for r in sorted(v, key=lambda r: -r['a'])[:16])
    tb += sum(r['y'] for r in sorted(v, key=lambda r: -r['p_lv'])[:16])
    tc += sum(r['y'] for r in sorted(v, key=lambda r: -r['p_cllv'])[:16])
print('   top-16 per slate hits: by ask', ta, 'by p_lv', tb, 'by p_cllv', tc, 'of', 16 * ns, 'slates', ns)

# ---- D. Dec 26 holdout with frozen shifts (fit on all dates <= Dec 25)
H = dedupe(hold, lambda r: r['b'])
H90 = [r for r in H if 0.90 <= r['a'] < 1.0]
print('\nholdout unique units', len(H), 'at 0.90+', len(H90))
table('H1 Dec 26 ask 0.90+ by lead bucket', H90, lambda r: r['b'])
table('H2 Dec 26 ask 0.90+ by class x live/pre', H90, lambda r: r['cl'] + '|' + r['lv'])
table('H2b Dec 26 ask 0.80+ by live/pre', [r for r in H if 0.80 <= r['a'] < 1.0], lambda r: r['lv'])
frozen = {}
for name, kf in keyfs.items():
    frozen[name] = shifts(known, kf)
hres = []
for r in H90:
    if r['lv'] == 'UNK':
        continue
    o = {'d': r['d'], 'y': r['y'], 'a': r['a'], 'lv': r['lv'], 'cl': r['cl']}
    for name, kf in keyfs.items():
        pooled, cs = frozen[name]
        o['p_pool'] = sg(lg(r['a']) + pooled)
        o['p_' + name] = sg(lg(r['a']) + cs.get(kf(r), pooled))
    hres.append(o)
print('## Dec 26 frozen-shift scores:', score(hres, names))
print('   frozen shifts lv:', dict((k, round(v, 3)) for k, v in frozen['lv'][1].items()), 'pooled', round(frozen['lv'][0], 3))
print('   frozen shifts cllv:', dict((k, round(v, 3)) for k, v in sorted(frozen['cllv'][1].items())))
for sub in ('LIVE', 'PRE'):
    ss = [r for r in hres if r['lv'] == sub]
    if ss:
        print('   sub', sub, score(ss, ['a', 'p_pool', 'p_lv', 'p_cllv']))

# status windows on Dec 26 (ticket-leg rows, then unique legs per window)
def win(r):
    hh = r['pl'][11:19]
    if hh < '17:23:00':
        return 'W1_before_1723'
    if hh < '17:58:10':
        return 'W2_research_running'
    return 'W3_after_reports'


for r in hold:
    r['win'] = win(r)
print('\nDec 26 ticket-leg rows by window:', collections.Counter(r['win'] for r in hold))
Hw = dedupe(hold, lambda r: r['win'])
table('H3 Dec 26 all priced legs by window', Hw, lambda r: r['win'])
table('H4 Dec 26 ask 0.90+ by window x class', [r for r in Hw if 0.90 <= r['a'] < 1.0], lambda r: r['win'] + '|' + r['cl'])
table('H5 Dec 26 ask 0.90+ by window x live/pre', [r for r in dedupe(hold, lambda r: (r['win'], r['lv'])) if 0.90 <= r['a'] < 1.0], lambda r: r['win'] + '|' + r['lv'])

# tickets: misses by window and by share of live legs
tk = collections.defaultdict(list)
for r in rows:
    tk[(r['d'], r['tk'])].append(r)
print('\n## tickets (graded legs only) by live share, hist and holdout')
agg = collections.defaultdict(lambda: [0, 0, 0, 0, 0.0])
for (d, t), v in tk.items():
    n = len(v)
    if n < 6:
        continue
    known_n = sum(1 for r in v if r['lead'] is not None)
    if known_n < 0.8 * n:
        continue
    ls = sum(1 for r in v if r['lead'] is not None and r['lead'] < 0) / known_n
    miss = sum(1 - r['y'] for r in v)
    k = ('hold' if d == '2026-12-26' else 'hist') + '|' + ('all_pre' if ls == 0 else ('mixed' if ls < 0.5 else 'mostly_live'))
    a = agg[k]
    a[0] += 1
    a[1] += n
    a[2] += miss
    a[3] += 1 if miss <= 1 else 0
    a[4] += ls
for k in sorted(agg):
    a = agg[k]
    print('  ', k, 'tickets', a[0], 'legs/ticket', round(a[1] / a[0], 1), 'misses/ticket', round(a[2] / a[0], 2), 'miss rate', round(100 * a[2] / a[1], 1), 'tickets with <=1 miss', a[3])

with open(S + 'wf_rows.jsonl', 'w') as fh:
    for r in wf:
        fh.write(json.dumps(r) + '\n')
with open(S + 'panel_units.jsonl', 'w') as fh:
    for r in U + H:
        fh.write(json.dumps(r) + '\n')
