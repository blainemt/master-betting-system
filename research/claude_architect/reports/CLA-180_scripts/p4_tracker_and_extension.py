"""CLA-180 P4:
  A. unselected tracker panel (CLA-090 legs_fl.jsonl): does the clock status of a quote (hours to start) change calibration at 0.90+?
  B. placed legs before December (CLA-101 tickets.jsonl) with start times from ESPN grading files: live vs pre-game
  C. Dec 26 windows with full timestamps
"""
import json
import math
import glob
import collections
from datetime import datetime, timezone, timedelta

S = 'research/claude_architect/reports/CLA-180_scripts/'
PT = timezone(timedelta(hours=-8))


def stat(rs, pf, df):
    n = len(rs)
    if n == 0:
        return None
    hit = sum(r['y'] for r in rs) / n
    p = sum(pf(r) for r in rs) / n
    gap = hit - p
    byd = collections.defaultdict(float)
    for r in rs:
        byd[df(r)] += (r['y'] - pf(r) - gap)
    D = len(byd)
    se = math.sqrt(D / (D - 1) * sum(v * v for v in byd.values())) / n if D > 1 else float('nan')
    br = sum((r['y'] - pf(r)) ** 2 for r in rs) / n
    return {'n': n, 'D': D, 'hit': round(100 * hit, 1), 'p': round(100 * p, 1), 'gap': round(100 * gap, 1), 'se': round(100 * se, 1), 'brier': round(br, 4)}


def lb(h):
    if h < 1:
        return 'a_0_1h'
    if h < 3:
        return 'b_1_3h'
    if h < 6:
        return 'c_3_6h'
    if h < 12:
        return 'd_6_12h'
    return 'e_12h+'


# ---------------- A. tracker
T = []
for l in open('research/claude_architect/reports/CLA-090_scripts/legs_fl.jsonl'):
    r = json.loads(l)
    tip = datetime.fromisoformat(r['tip'])
    ft = datetime.fromisoformat(r['ft'])
    lt = datetime.fromisoformat(r['lt'])
    T.append({'sp': r['s'], 'm': r['m'], 'sd': r['sd'], 'y': r['hit'], 'd': r['tip'][:10], 'fa': r['fa'], 'fm': r['fm'], 'la': r['la'], 'lm': r['lm'],
              'fl': (tip - ft).total_seconds() / 3600.0, 'll': (tip - lt).total_seconds() / 3600.0, 'ft_h': r['ft'][11:16], 'lt_h': r['lt'][11:16]})
print('tracker legs', len(T), 'dates', len(set(r['d'] for r in T)))
dd = lambda r: r['d']
for scope, f in (('NBA+NHL', lambda r: r['sp'] != 'ncaab'), ('NCAAB', lambda r: r['sp'] == 'ncaab')):
    X = [r for r in T if f(r)]
    print('\n## A1', scope, 'FIRST quote, ask 0.90+ (<1), by hours to start: ask | mid')
    g = collections.defaultdict(list)
    for r in X:
        if 0.90 <= r['fa'] < 1:
            g[lb(r['fl'])].append(r)
    for k in sorted(g):
        print('  ', k, 'ask', stat(g[k], lambda r: r['fa'], dd), '| mid', stat(g[k], lambda r: r['fm'], dd))
    print('## A2', scope, 'LAST quote, ask 0.90+ (<1), by hours to start: ask | mid')
    g = collections.defaultdict(list)
    for r in X:
        if 0.90 <= r['la'] < 1:
            g[lb(r['ll'])].append(r)
    for k in sorted(g):
        print('  ', k, 'ask', stat(g[k], lambda r: r['la'], dd), '| mid', stat(g[k], lambda r: r['lm'], dd))
    print('## A3', scope, 'cost of an early price: legs with first ask 0.90+, Brier(first mid) minus Brier(last mid), by first-quote lead')
    g = collections.defaultdict(list)
    for r in X:
        if 0.90 <= r['fa'] < 1:
            g[lb(r['fl'])].append(r)
    for k in sorted(g):
        v = g[k]
        byd = collections.defaultdict(lambda: [0, 0.0])
        for r in v:
            c = byd[r['d']]
            c[0] += 1
            c[1] += (r['fm'] - r['y']) ** 2 - (r['lm'] - r['y']) ** 2
        N = len(v)
        m = sum(c[1] for c in byd.values()) / N
        D = len(byd)
        se = math.sqrt(D / (D - 1) * sum((c[1] - m * c[0]) ** 2 for c in byd.values())) / N if D > 1 else float('nan')
        stay = sum(1 for r in v if r['la'] >= 0.90) / N
        print('  ', k, 'n', N, 'D', D, 'brier diff', round(m, 5), 'se', round(se, 5), 'share still 0.90+ at last quote', round(100 * stay, 1), 'hit', round(100 * sum(r['y'] for r in v) / N, 1), 'hit if still 0.90+', round(100 * sum(r['y'] for r in v if r['la'] >= 0.90) / max(1, sum(1 for r in v if r['la'] >= 0.90)), 1), 'hit if fell below', round(100 * sum(r['y'] for r in v if r['la'] < 0.90) / max(1, sum(1 for r in v if r['la'] < 0.90)), 1), 'n fell', sum(1 for r in v if r['la'] < 0.90))

# walk-forward on first quotes at 0.90+: lead-bucket shift on the mid vs pooled shift vs raw mid
def lg(p):
    p = min(max(p, 0.005), 0.995)
    return math.log(p / (1 - p))


def sg(x):
    return 1 / (1 + math.exp(-x))


K = 200.0
F = [r for r in T if 0.90 <= r['fa'] < 1 and r['sp'] != 'ncaab']
dates = sorted(set(r['d'] for r in F))
out = []
for d in dates[5:]:
    tr = [r for r in F if r['d'] < d]
    te = [r for r in F if r['d'] == d]
    ys = sum(r['y'] for r in tr) / len(tr)
    xs = sum(r['fm'] for r in tr) / len(tr)
    pooled = lg(ys) - lg(xs)
    cells = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for r in tr:
        c = cells[lb(r['fl'])]
        c[0] += 1
        c[1] += r['y']
        c[2] += r['fm']
    for r in te:
        c = cells.get(lb(r['fl']))
        sh = pooled if not c else lg((c[1] + K * ys) / (c[0] + K)) - lg((c[2] + K * xs) / (c[0] + K))
        out.append({'d': d, 'y': r['y'], 'mid': r['fm'], 'ask': r['fa'], 'p_pool': sg(lg(r['fm']) + pooled), 'p_lead': sg(lg(r['fm']) + sh)})
n = len(out)
print('\n## A4 walk-forward, NBA+NHL first quotes at ask 0.90+: n', n, 'dates', len(set(r['d'] for r in out)))
for nm in ('ask', 'mid', 'p_pool', 'p_lead'):
    print('   ', nm, 'brier', round(sum((r[nm] - r['y']) ** 2 for r in out) / n, 5), 'gap', round(100 * (sum(r['y'] for r in out) - sum(r[nm] for r in out)) / n, 2))
byd = collections.defaultdict(lambda: [0, 0.0])
for r in out:
    c = byd[r['d']]
    c[0] += 1
    c[1] += (r['p_lead'] - r['y']) ** 2 - (r['mid'] - r['y']) ** 2
m = sum(c[1] for c in byd.values()) / n
D = len(byd)
print('    p_lead minus mid brier', round(m, 6), 'se', round(math.sqrt(D / (D - 1) * sum((c[1] - m * c[0]) ** 2 for c in byd.values())) / n, 6))

# ---------------- B. placed legs before December
ALIAS = {'WSH': 'WAS', 'UTAH': 'UTA', 'NO': 'NOP', 'GS': 'GSW', 'SA': 'SAS', 'NY': 'NYK', 'LAR': 'LA'}
MON = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC']
tips = {}
for f in glob.glob('data/raw/grading/espn_n*_*.json'):
    try:
        comp = json.load(open(f))['header']['competitions'][0]
        dt = datetime.strptime(comp['date'], '%Y-%m-%dT%H:%MZ').replace(tzinfo=timezone.utc)
        home = [c for c in comp['competitors'] if c.get('homeAway') == 'home'][0]['team']['abbreviation']
        away = [c for c in comp['competitors'] if c.get('homeAway') == 'away'][0]['team']['abbreviation']
    except Exception:
        continue
    et = dt - timedelta(hours=5)
    dcode = et.strftime('%y') + MON[et.month - 1] + et.strftime('%d')
    is_nhl = 'espn_nhl' in f
    for a in set([away, ALIAS.get(away, away) if not is_nhl else away]):
        for h in set([home, ALIAS.get(home, home) if not is_nhl else home]):
            tips[dcode + a + h] = dt
print('\nESPN grading tips', len(tips), 'first', min(tips.values()), 'last', max(tips.values()))
B = []
nt = 0
nm_ = 0
for l in open('research/claude_architect/reports/CLA-101_scripts/tickets.jsonl'):
    t = json.loads(l)
    if not t.get('ts') or t['ts'] >= '2026-12-01':
        continue
    try:
        ts = datetime.fromisoformat(t['ts'])
    except Exception:
        continue
    nt += 1
    for lg_ in t['legs']:
        if lg_.get('o') not in ('hit', 'miss') or lg_.get('a') is None:
            continue
        g = lg_['m'].split('-')[1]
        tp = tips.get(g)
        if tp is None:
            nm_ += 1
            continue
        B.append({'d': g[:7], 'm': lg_['m'], 's': lg_['s'], 'a': lg_['a'], 'y': 1 if lg_['o'] == 'hit' else 0, 'lead': (tp - ts).total_seconds() / 3600.0, 'sp': lg_.get('sp'), 'ser': lg_.get('ser')})
print('pre-December tickets with a timestamp', nt, 'priced graded legs matched to a start time', len(B), 'unmatched', nm_)
if B:
    uq = {}
    for r in B:
        k = (r['m'], r['s'], 'LIVE' if r['lead'] < 0 else 'PRE')
        uq.setdefault(k, r)
    UB = list(uq.values())
    print('unique leg x status units', len(UB), 'dates', len(set(r['d'] for r in UB)), sorted(set(r['d'] for r in UB))[:3], sorted(set(r['d'] for r in UB))[-3:])
    for lo, hi in ((0.90, 1.0), (0.80, 0.90)):
        for st_ in ('LIVE', 'PRE'):
            v = [r for r in UB if lo <= r['a'] < hi and (('LIVE' if r['lead'] < 0 else 'PRE') == st_)]
            print('   ask', lo, hi, st_, stat(v, lambda r: r['a'], dd))
    g = collections.defaultdict(list)
    for r in UB:
        if 0.90 <= r['a'] < 1 and r['lead'] >= 0:
            g[lb(r['lead'])].append(r)
    for k in sorted(g):
        print('   pre-game 0.90+', k, stat(g[k], lambda r: r['a'], dd))

# ---------------- C. Dec 26 windows with full timestamps
P = [json.loads(l) for l in open(S + 'panel.jsonl')]
d26 = [r for r in P if r['d'] == '2026-12-26']
CUT = '2026-12-26T17:23:00-08:00'
tk = collections.defaultdict(list)
for r in d26:
    tk[r['tk']].append(r)
pre_t = [t for t, v in tk.items() if v[0]['pl'] < CUT]
post_t = [t for t, v in tk.items() if v[0]['pl'] >= CUT]
print('\n## C. Dec 26 graded tickets placed before 5:23 PM PT:', len(pre_t), 'after:', len(post_t))
for name, ts_ in (('before', pre_t), ('after', post_t)):
    rs = [r for t in ts_ for r in tk[t]]
    n = len(rs)
    print('  ', name, 'ticket-leg rows', n, 'hit%', round(100 * sum(r['y'] for r in rs) / n, 1), 'misses per ticket', round(sum(1 - r['y'] for r in rs) / len(ts_), 2), 'legs per ticket', round(n / len(ts_), 1), 'tickets with 0 miss', sum(1 for t in ts_ if all(r['y'] for r in tk[t])), 'with 1 miss', sum(1 for t in ts_ if sum(1 - r['y'] for r in tk[t]) == 1))
    uq = {}
    for r in rs:
        uq[(r['m'], r['s'])] = r
    c = collections.defaultdict(lambda: [0, 0, 0, 0.0])
    for r in uq.values():
        x = c[r['cl']]
        x[0] += 1
        x[1] += r['y']
        if r['a'] is not None:
            x[2] += 1
            x[3] += r['a']
    for k in sorted(c):
        x = c[k]
        print('      unique', k, 'n', x[0], 'hit%', round(100 * x[1] / x[0], 1), 'priced', x[2], 'mean ask', round(100 * x[3] / x[2], 1) if x[2] else None)
for t in sorted(post_t, key=lambda t: tk[t][0]['pl']):
    v = tk[t]
    print('   post ticket', v[0]['pl'][11:19], v[0].get('tag'), 'graded legs', len(v), 'misses', sum(1 - r['y'] for r in v), 'live legs', sum(1 for r in v if r['lead'] is not None and r['lead'] < 0), 'line legs', sum(1 for r in v if r['cl'] in ('D_LINE_YES', 'E_LINE_NO')), 'line misses', sum(1 - r['y'] for r in v if r['cl'] in ('D_LINE_YES', 'E_LINE_NO')))
