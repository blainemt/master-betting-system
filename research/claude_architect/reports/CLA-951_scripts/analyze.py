#!/usr/bin/env python3
"""CLA-951 analysis: does run-level source status improve on the two-sided mid?
Input: p951.jsonl (graded, game date <= Dec 26), fwd951.jsonl (no outcomes), runs951.jsonl.
Output: prints JSON blocks; writes a951_results.json and shadow951_fwd.jsonl beside this file.
"""
import json, math, collections, statistics

D = '/workspace/master-betting/research/claude_architect/reports/CLA-951_scripts'
P = [json.loads(l) for l in open(D + '/p951.jsonl')]
F = [json.loads(l) for l in open(D + '/fwd951.jsonl')]
R = [json.loads(l) for l in open(D + '/runs951.jsonl')]


def prep(r):
    a, b = r['a'], r.get('b')
    r['two'] = int(b is not None and b >= 0.30 and a is not None and 0 < a < 1 and b <= a)
    r['m'] = (a + b) / 2 if r['two'] else None
    r['w'] = round((a - b) * 100) if r['two'] else None
    f = {}
    f['R_GAP'] = int(r['lg'] > 90)
    f['R_CHURN'] = int(r['ch'] is not None and r['ch'] >= 0.5)
    f['R_QUIET'] = int(r['ch'] is not None and r['ch'] <= 0.05)
    f['R_THIN'] = int(r['cpgr'] is not None and r['cpgr'] < 0.6)
    f['R_POSTGAP'] = int(r['pg'] is not None and r['pg'] > 180)
    f['R_SPARSE'] = int(r['n6'] <= 2)
    f['R_STORMSTALE'] = int(f['R_CHURN'] and not r['chg'])
    f['R_ANY'] = int(f['R_GAP'] or f['R_THIN'] or f['R_POSTGAP'] or f['R_SPARSE'] or f['R_CHURN'])
    f['W5'] = int(r['w'] is not None and r['w'] >= 5)
    r['f'] = f
    return r


P = [prep(r) for r in P]
F = [prep(r) for r in F]
FLAGS = ['R_GAP', 'R_CHURN', 'R_QUIET', 'R_THIN', 'R_POSTGAP', 'R_SPARSE', 'R_STORMSTALE', 'R_ANY', 'W5']
G = [r for r in P if r.get('y') is not None]
U = [r for r in G if r['two'] and r['m'] >= 0.85]
OUT = {}


def clus(rows, val):
    """mean of val(row) with date-clustered SE"""
    n = len(rows)
    if n == 0:
        return None
    vs = [val(r) for r in rows]
    mu = sum(vs) / n
    by = collections.defaultdict(float)
    for r, v in zip(rows, vs):
        by[r['d']] += v - mu
    k = len(by)
    se = math.sqrt(sum(x * x for x in by.values()) * (k / (k - 1) if k > 1 else 1)) / n
    return mu, se, k


def cell(rows):
    if not rows:
        return {'n': 0}
    n = len(rows)
    hit = sum(r['y'] for r in rows) / n
    mm = sum(r['m'] for r in rows) / n
    ma = sum(r['a'] for r in rows) / n
    mu, se, k = clus(rows, lambda r: r['y'] - r['m'])
    br = sum((r['y'] - r['m']) ** 2 for r in rows) / n
    return {'n': n, 'dates': k, 'games': len(set((r['s'], r['g']) for r in rows)), 'hit': round(100 * hit, 1),
            'mid': round(100 * mm, 1), 'ask': round(100 * ma, 1), 'res_mid': round(100 * mu, 2),
            'se': round(100 * se, 2), 'res_ask': round(100 * (hit - ma), 2), 'brier_mid': round(br, 5)}


CLS = {'ALL': lambda r: True, 'yes_floor': lambda r: r['cls'] == 'yes_floor', 'no_ceiling': lambda r: r['cls'] == 'no_ceiling',
       'tail_total': lambda r: r['cls'] == 'total', 'spread_ml': lambda r: r['cls'] in ('spread', 'ml')}
BANDS = {'m85_90': lambda r: 0.85 <= r['m'] < 0.90, 'm90p': lambda r: r['m'] >= 0.90}

# A. universe
OUT['A_universe'] = {'graded': len(G), 'void': sum(1 for r in P if r.get('void')), 'two_sided': sum(r['two'] for r in G),
                     'one_sided': sum(1 for r in G if not r['two']), 'U_mid85': len(U),
                     'by_sport_cls': dict(collections.Counter(r['s'] + ':' + r['cls'] for r in U)),
                     'dates': len(set(r['d'] for r in U)),
                     'ALL_m90p': cell([r for r in U if r['m'] >= 0.90]), 'ALL_m85_90': cell([r for r in U if r['m'] < 0.90])}

# B. bucket tables: flag x class x band
tab = {}
for fl in FLAGS:
    for cn, cf in CLS.items():
        for bn, bf in BANDS.items():
            base = [r for r in U if cf(r) and bf(r)]
            on = [r for r in base if r['f'][fl]]
            off = [r for r in base if not r['f'][fl]]
            if len(on) < 20:
                continue
            tab[f'{fl}|{cn}|{bn}'] = {'on': cell(on), 'off': cell(off)}
OUT['B_buckets'] = tab

# C. continuous terciles (run metrics) at m90p
def terc(key, rows):
    xs = sorted(r[key] for r in rows if r[key] is not None)
    if len(xs) < 300:
        return None
    c1, c2 = xs[len(xs) // 3], xs[2 * len(xs) // 3]
    out = {'cuts': [round(c1, 3), round(c2, 3)]}
    out['lo'] = cell([r for r in rows if r[key] is not None and r[key] <= c1])
    out['mid'] = cell([r for r in rows if r[key] is not None and c1 < r[key] <= c2])
    out['hi'] = cell([r for r in rows if r[key] is not None and r[key] > c2])
    return out


OUT['C_terciles_m90p'] = {k: {cn: terc(k, [r for r in U if r['m'] >= 0.90 and cf(r)]) for cn, cf in CLS.items()}
                          for k in ('ch', 'lg', 'cpgr', 'pg', 'n6', 'gl')}


# D. walk-forward one-parameter offset on the mid
def lgt(p):
    p = min(max(p, 0.005), 0.995)
    return math.log(p / (1 - p))


def expit(x):
    return 1 / (1 + math.exp(-x))


def fit_delta(rows):
    d = 0.0
    for _ in range(30):
        g = h = 0.0
        for r in rows:
            p = expit(r['_l'] + d)
            g += r['y'] - p
            h += p * (1 - p)
        if h < 1e-9:
            break
        step = g / h
        d += max(min(step, 1.0), -1.0)
        if abs(step) < 1e-7:
            break
    se = 1 / math.sqrt(h) if h > 1e-9 else None
    return d, se


for r in U:
    r['_l'] = lgt(r['m'])
dates = sorted(set(r['d'] for r in U))
MIN_TRAIN_DATES = 5


def walk(rows_fn, fl, adopt_z=None):
    rows = [r for r in U if rows_fn(r)]
    on = [r for r in rows if r['f'][fl]]
    by_d = collections.defaultdict(list)
    for r in on:
        by_d[r['d']].append(r)
    per_date, n_test, adopted, d_last = [], 0, 0, None
    res_rows = []
    for k, d in enumerate(dates):
        if k < MIN_TRAIN_DATES or d not in by_d:
            continue
        train = [r for r in on if r['d'] < d]
        if len(train) < 30:
            continue
        dl, se = fit_delta(train)
        d_last = dl
        if adopt_z is not None and (se is None or abs(dl / se) < adopt_z):
            dl_use = 0.0
        else:
            dl_use = dl
            adopted += 1
        sb = sl = 0.0
        for r in by_d[d]:
            p0 = min(max(r['m'], 0.005), 0.995)
            p1 = expit(r['_l'] + dl_use)
            sb += (r['y'] - p1) ** 2 - (r['y'] - p0) ** 2
            sl += -(r['y'] * math.log(p1) + (1 - r['y']) * math.log(1 - p1)) + (r['y'] * math.log(p0) + (1 - r['y']) * math.log(1 - p0))
        per_date.append((sb, sl, len(by_d[d])))
        n_test += len(by_d[d])
        res_rows.extend(by_d[d])
    if len(per_date) < 3:
        return None
    K = len(per_date)
    def tstat(ix):
        xs = [x[ix] for x in per_date]
        mu = sum(xs) / K
        sd = statistics.pstdev(xs) * math.sqrt(K / (K - 1))
        return (mu / (sd / math.sqrt(K))) if sd > 0 else 0.0
    oos = clus(res_rows, lambda r: r['y'] - r['m'])
    return {'n_test': n_test, 'test_dates': K, 'adopted_dates': adopted, 'delta_last': round(d_last, 3),
            'dBrier_per_leg': round(sum(x[0] for x in per_date) / n_test, 6), 't_brier': round(tstat(0), 2),
            'dLogloss_per_leg': round(sum(x[1] for x in per_date) / n_test, 6), 't_logloss': round(tstat(1), 2),
            'oos_res_mid_pp': round(100 * oos[0], 2), 'oos_se_pp': round(100 * oos[1], 2)}


wf = {}
for fl in FLAGS:
    for cn, cf in CLS.items():
        for bn, bf in (('m85p', lambda r: True), ('m90p', lambda r: r['m'] >= 0.90)):
            fn = (lambda cf, bf: (lambda r: cf(r) and bf(r)))(cf, bf)
            a = walk(fn, fl)
            if a is None:
                continue
            b = walk(fn, fl, adopt_z=2.0)
            a['adopt2_dates'] = b['adopted_dates'] if b else None
            a['adopt2_dBrier'] = b['dBrier_per_leg'] if b else None
            a['adopt2_t'] = b['t_brier'] if b else None
            wf[f'{fl}|{cn}|{bn}'] = a
OUT['D_walk_forward'] = wf
# Holm over run-level fits (W5 is a control, excluded)
def pval(t):
    return math.erfc(abs(t) / math.sqrt(2))
fits = [(k, v['t_brier']) for k, v in wf.items() if not k.startswith('W5')]
ps = sorted((pval(t), k, t) for k, t in fits)
OUT['D_holm'] = {'n_fits': len(ps), 'best': [{'k': k, 't_brier': t, 'p': round(p, 4), 'holm_thr': round(0.05 / (len(ps) - i), 5)} for i, (p, k, t) in enumerate(ps[:6])],
                 'n_improving_t_le_-2': sum(1 for _, t in fits if t <= -2), 'n_worse_t_ge_2': sum(1 for _, t in fits if t >= 2),
                 'n_negative': sum(1 for _, t in fits if t < 0)}

# E. slate-level: sport x date run health vs residual on m90p legs
runs_by = collections.defaultdict(list)
for h in R:
    runs_by[(h['s'], h['d'])].append(h)
sl = []
by_sd = collections.defaultdict(list)
for r in U:
    if r['m'] >= 0.90:
        by_sd[(r['s'], r['d'])].append(r)
for (s, d), rows in by_sd.items():
    hs = runs_by.get((s, d), [])
    n = len(rows)
    res = sum(r['y'] - r['m'] for r in rows) / n
    gaps = [h['pgap'] for h in hs if h['pgap'] is not None and 8 <= h['hr'] <= 20]
    sl.append({'s': s, 'd': d, 'n': n, 'res': res, 'n_runs': len(hs), 'max_gap': max(gaps) if gaps else None,
               'any_share': sum(r['f']['R_ANY'] for r in rows) / n,
               'mean_ch': statistics.mean([h['churn'] for h in hs if h['churn'] is not None]) if hs else None})


def wcorr(xs, ys, ws):
    sw = sum(ws)
    mx = sum(w * x for w, x in zip(ws, xs)) / sw
    my = sum(w * y for w, y in zip(ws, ys)) / sw
    cov = sum(w * (x - mx) * (y - my) for w, x, y in zip(ws, xs, ys))
    vx = sum(w * (x - mx) ** 2 for w, x in zip(ws, xs))
    vy = sum(w * (y - my) ** 2 for w, y in zip(ws, ys))
    return cov / math.sqrt(vx * vy) if vx > 0 and vy > 0 else None


def slate_test(key):
    u = [x for x in sl if x[key] is not None and x['n'] >= 30]
    if len(u) < 10:
        return None
    r = wcorr([x[key] for x in u], [x['res'] for x in u], [x['n'] for x in u])
    ru = wcorr([x[key] for x in u], [x['res'] for x in u], [1 for x in u])
    return {'units': len(u), 'r_weighted': round(r, 3), 'r_unweighted': round(ru, 3),
            'approx_t_unw': round(ru * math.sqrt((len(u) - 2) / max(1e-9, 1 - ru * ru)), 2)}


OUT['E_slate_level'] = {k: slate_test(k) for k in ('n_runs', 'max_gap', 'any_share', 'mean_ch')}
deg = [x for x in sl if x['n'] >= 30 and ((x['max_gap'] is not None and x['max_gap'] > 180) or x['n_runs'] <= 6)]
ok = [x for x in sl if x['n'] >= 30 and x not in deg]
def pool(xs):
    n = sum(x['n'] for x in xs)
    return {'units': len(xs), 'legs': n, 'res_mid_pp': round(100 * sum(x['res'] * x['n'] for x in xs) / n, 2) if n else None,
            'unit_mean_pp': round(100 * statistics.mean([x['res'] for x in xs]), 2) if xs else None,
            'unit_se_pp': round(100 * statistics.pstdev([x['res'] for x in xs]) / math.sqrt(max(1, len(xs) - 1)), 2) if len(xs) > 1 else None}
OUT['E_degraded_days'] = {'degraded(max_gap>180m_8to20h or n_runs<=6)': pool(deg), 'normal': pool(ok),
                          'degraded_list': sorted([(x['d'], x['s'], x['n_runs'], x['max_gap'] and round(x['max_gap']), x['n'], round(100 * x['res'], 1)) for x in deg])}
OUT['E_runs_per_day'] = {d: {s: len(runs_by[(s, d)]) for s in ('nba', 'ncaab', 'nhl') if (s, d) in runs_by} for d in sorted(set(h['d'] for h in R))}

# F. Dabble-16 style and 10-leg replay with/without run-status exclusion
def pick(rows, k, excl=None):
    c = [r for r in rows if r['m'] >= 0.90 and r['w'] <= 4 and not (excl and excl(r))]
    c.sort(key=lambda r: (-r['m'], r['w'], r['l']))
    seen, out = set(), []
    for r in c:
        key = (r['g'], r['pl'] or r['mk'])
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
        if len(out) == k:
            break
    return out


def replay(k, excl):
    tot = hits = perfect = slates = 0
    lnask = lnmid = 0.0
    paired = []
    by = collections.defaultdict(list)
    for r in U:
        by[r['d']].append(r)
    for d in sorted(by):
        s0 = pick(by[d], k)
        s1 = pick(by[d], k, excl)
        if len(s0) < k or len(s1) < k:
            continue
        slates += 1
        h = sum(r['y'] for r in s1)
        hits += h
        tot += k
        perfect += int(h == k)
        lnask += sum(math.log(r['a']) for r in s1)
        lnmid += sum(math.log(r['m']) for r in s1)
        paired.append(h - sum(r['y'] for r in s0))
    if not slates:
        return None
    hr = hits / tot
    return {'slates': slates, 'legs': tot, 'hits': hits, 'hit_pct': round(100 * hr, 2), 'perfect': perfect,
            'kappa_real': round(tot * math.log(hr) / lnask, 3) if hr < 1 else 0.0, 'kappa_mid': round(lnmid / lnask, 3),
            'paired_hits_vs_base': sum(paired), 'paired_se': round(statistics.pstdev(paired) * math.sqrt(len(paired)), 2) if len(paired) > 1 else None,
            'swapped_slates': sum(1 for x in paired if x != 0)}


rep = {}
for k in (16, 10):
    rep[f'k{k}_base'] = replay(k, None)
    for fl in ('R_ANY', 'R_CHURN', 'R_STORMSTALE', 'R_GAP', 'R_SPARSE', 'R_POSTGAP', 'R_THIN'):
        rep[f'k{k}_excl_{fl}'] = replay(k, (lambda fl: (lambda r: r['f'][fl]))(fl))
OUT['F_replay'] = rep

# G. voids by run status (player props, all quotes)
vp = [r for r in P if r['cls'] in ('yes_floor', 'no_ceiling')]
def vr(rows):
    n = len(rows)
    pg = set((r['g'], r['pl']) for r in rows)
    pgv = set((r['g'], r['pl']) for r in rows if r.get('void'))
    return {'legs': n, 'void_legs': sum(1 for r in rows if r.get('void')), 'player_games': len(pg), 'void_player_games': len(pgv),
            'void_pg_pct': round(100 * len(pgv) / len(pg), 2) if pg else None}
OUT['G_voids'] = {fl: {'on': vr([r for r in vp if r['f'][fl]]), 'off': vr([r for r in vp if not r['f'][fl]])} for fl in ('R_ANY', 'R_GAP', 'R_SPARSE', 'R_CHURN', 'R_POSTGAP')}

# H. one-sided books by run status (ask >= 0.90): are thin runs where one-sided books come from?
one = [r for r in G if r['a'] is not None and r['a'] >= 0.90]
OUT['H_one_sided_by_run'] = {fl: {'on_n': sum(1 for r in one if r['f'][fl]), 'on_one_sided_pct': round(100 * sum(1 for r in one if r['f'][fl] and not r['two']) / max(1, sum(1 for r in one if r['f'][fl])), 2),
                                  'off_n': sum(1 for r in one if not r['f'][fl]), 'off_one_sided_pct': round(100 * sum(1 for r in one if not r['f'][fl] and not r['two']) / max(1, sum(1 for r in one if not r['f'][fl])), 2)}
                             for fl in ('R_ANY', 'R_GAP', 'R_SPARSE', 'R_CHURN', 'R_THIN', 'R_POSTGAP')}
os_rows = [r for r in one if not r['two'] and r.get('b') is not None]
OUT['H_one_sided_cell'] = {'n': len(os_rows), 'hit': round(100 * sum(r['y'] for r in os_rows) / max(1, len(os_rows)), 1),
                           'ask': round(100 * sum(r['a'] for r in os_rows) / max(1, len(os_rows)), 1)}

# I. forward flag rates (no outcomes exist in fwd951)
fw = collections.defaultdict(lambda: collections.Counter())
with open(D + '/shadow951_fwd.jsonl', 'w') as fh:
    for r in F:
        if not r['two'] or r['m'] < 0.85:
            continue
        k = (r['d'], r['s'])
        fw[k]['n'] += 1
        fw[k]['m90'] += int(r['m'] >= 0.90)
        for fl in FLAGS:
            fw[k][fl] += r['f'][fl]
        fh.write(json.dumps({'schema': 'cla951.run_status.v1', 'leg': r['l'], 'sport': r['s'], 'cls': r['cls'], 'game_date': r['d'],
                             'asof': 'tip-60m', 'ask': r['a'], 'bid': r['b'], 'mid': r['m'], 'width_c': r['w'],
                             'run_look_gap_min': r['lg'], 'run_churn': r['ch'] and round(r['ch'], 3), 'run_cpg_ratio': r['cpgr'] and round(r['cpgr'], 3),
                             'run_prev_gap_min': r['pg'] and round(r['pg'], 1), 'runs_6h': r['n6'], 'leg_changed_in_run': r['chg'],
                             'flags': [k2 for k2, v in r['f'].items() if v and k2 != 'W5'], 'p_leg': r['m'], 'action': 'TELEMETRY_ONLY'}, separators=(',', ':')) + '\n')
OUT['I_forward_rates'] = {f'{d}|{s}': {'n': c['n'], 'm90': c['m90'], **{fl: round(100 * c[fl] / c['n'], 1) for fl in FLAGS}} for (d, s), c in sorted(fw.items())}
hist = collections.Counter()
for r in U:
    hist['n'] += 1
    for fl in FLAGS:
        hist[fl] += r['f'][fl]
OUT['I_history_rates'] = {fl: round(100 * hist[fl] / hist['n'], 1) for fl in FLAGS}

json.dump(OUT, open(D + '/a951_results.json', 'w'), indent=1)
for k in ('A_universe', 'D_holm', 'E_slate_level', 'E_degraded_days', 'F_replay', 'G_voids', 'H_one_sided_by_run', 'H_one_sided_cell', 'I_history_rates', 'I_forward_rates'):
    print(k, json.dumps(OUT[k]))
