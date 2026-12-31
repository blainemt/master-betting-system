#!/usr/bin/env python3
"""CLA-977 analysis: follow-through on CLA-951 (run-level source status; shadow lead S951-1).

Input: CLA-977_scripts/p977.jsonl (pre-seal legs with outcome), f977.jsonl (forward legs, quotes only).
Output: CLA-977_scripts/a977.json. Standard library only. No database. No Dec 27+ outcome exists in the inputs.
"""
import json, math, collections, statistics, random

D = '/workspace/master-betting/research/claude_architect/reports/CLA-977_scripts'
P = [json.loads(l) for l in open(D + '/p977.jsonl')]
F = [json.loads(l) for l in open(D + '/f977.jsonl')]
assert all(r['d'] <= '2026-12-26' for r in P)
assert all('y' not in r for r in F)
OUT = {}
NFITS = [0]


def lgt(p):
    p = min(max(p, 0.005), 0.995)
    return math.log(p / (1 - p))


def expit(x):
    return 1 / (1 + math.exp(-x))


def view(r, hz):
    h = r['h'].get(str(hz))
    if not h:
        return None
    a, b = h['a'], h['b']
    if not (b is not None and b >= 0.30 and a is not None and 0 < a < 1 and b <= a):
        return None
    v = dict(h)
    v.update(l=r['l'], s=r['s'], cls=r['cls'], g=(r['s'], r['g']), d=r['d'], mk=r['mk'], y=r.get('y'), m=(a + b) / 2,
             tiph=r['tiph'])
    v['_l'] = lgt(v['m'])
    if v['ct'] == 'F':
        v['typ'] = 'first_listing'
    elif v['ct'] == 'M':
        v['typ'] = 'model_only'
    elif v['dm'] is None:
        v['typ'] = 'quote_na'
    elif v['dm'] > 0:
        v['typ'] = 'quote_up'
    elif v['dm'] < 0:
        v['typ'] = 'quote_down'
    else:
        v['typ'] = 'quote_flat'
    return v


def clus(rows, val, key):
    n = len(rows)
    vs = [val(r) for r in rows]
    mu = sum(vs) / n
    by = collections.defaultdict(float)
    for r, v in zip(rows, vs):
        by[key(r)] += v - mu
    k = len(by)
    se = math.sqrt(sum(x * x for x in by.values()) * (k / (k - 1) if k > 1 else 1)) / n
    return mu, se, k


def cell(rows):
    if not rows:
        return {'n': 0}
    n = len(rows)
    mu, seg, kg = clus(rows, lambda r: r['y'] - r['m'], lambda r: r['g'])
    _, sed, kd = clus(rows, lambda r: r['y'] - r['m'], lambda r: r['d'])
    return {'n': n, 'games': kg, 'dates': kd, 'hit': round(100 * sum(r['y'] for r in rows) / n, 1),
            'mid': round(100 * sum(r['m'] for r in rows) / n, 1), 'ask': round(100 * sum(r['a'] for r in rows) / n, 1),
            'res': round(100 * mu, 2), 'se_game': round(100 * seg, 2), 'z_game': round(mu / seg, 2) if seg > 0 else None,
            'se_date': round(100 * sed, 2), 'brier_mid': round(sum((r['y'] - r['m']) ** 2 for r in rows) / n, 5)}


V = {hz: [v for v in (view(r, hz) for r in P) if v is not None] for hz in (30, 60, 90, 120, 180)}
U60 = [v for v in V[60] if v['m'] >= 0.85 and v['ch'] is not None]
DATES = sorted(set(v['d'] for v in U60))
CLS = {'yes_floor': lambda r: r['cls'] == 'yes_floor', 'no_ceiling': lambda r: r['cls'] == 'no_ceiling',
       'tail_total': lambda r: r['cls'] == 'total', 'spread_ml': lambda r: r['cls'] in ('spread', 'ml')}
BANDS = {'m85_90': lambda r: 0.85 <= r['m'] < 0.90, 'm90p': lambda r: r['m'] >= 0.90}


def walk(rows_on, dates=DATES):
    """Same walk-forward as CLA-951 walk1: one shift on the mid log-odds, fitted on earlier dates only."""
    NFITS[0] += 1
    by = collections.defaultdict(list)
    for r in rows_on:
        by[r['d']].append(r)
    per, res, n = [], [], 0
    for k, d in enumerate(dates):
        if k < 5 or d not in by:
            continue
        tr = [r for r in rows_on if r['d'] < d]
        if len(tr) < 30:
            continue
        dl = 0.0
        for _ in range(30):
            g = h = 0.0
            for r in tr:
                p = expit(r['_l'] + dl)
                g += r['y'] - p
                h += p * (1 - p)
            st = g / max(h, 1e-9)
            dl += max(min(st, 1), -1)
            if abs(st) < 1e-7:
                break
        s = 0.0
        for r in by[d]:
            p0 = min(max(r['m'], 0.005), 0.995)
            s += (r['y'] - expit(r['_l'] + dl)) ** 2 - (r['y'] - p0) ** 2
        per.append(s)
        n += len(by[d])
        res.extend(by[d])
    if len(per) < 4:
        return None
    K = len(per)
    mu = sum(per) / K
    sd = statistics.pstdev(per) * math.sqrt(K / (K - 1))
    o = clus(res, lambda r: r['y'] - r['m'], lambda r: r['g'])
    return {'n_test': n, 'test_dates': K, 'dBrier_per_leg': round(sum(per) / n, 6),
            't_brier': round(mu / (sd / math.sqrt(K)), 2) if sd > 0 else 0.0,
            'oos_res_pp': round(100 * o[0], 2), 'oos_se_game_pp': round(100 * o[1], 2)}


def dev(r, thr=0.5, key='ch'):
    return bool(r['chg']) != (r[key] >= thr)


NC = [r for r in U60 if r['cls'] == 'no_ceiling']
NC85 = [r for r in NC if r['m'] < 0.90]
NC90 = [r for r in NC if r['m'] >= 0.90]

# ---- S0 replication of CLA-951 section 3.10
on = [r for r in NC85 if dev(r)]
off = [r for r in NC85 if not dev(r)]
OUT['S0_replication'] = {'universe_m85p': len(U60), 'dates': len(DATES), 'dev_on': cell(on), 'dev_off': cell(off), 'wf_dev_on': walk(on),
                         'quad': {f'chg{c}_busy{b}': cell([r for r in NC85 if r['chg'] == c and int(r['ch'] >= 0.5) == b])
                                  for c in (0, 1) for b in (0, 1)}}
NFITS[0] -= 1  # the replication fit was already counted in the CLA-951 ledger

# ---- S1 decomposition by type and direction of the in-force row
TYPS = ('first_listing', 'quote_up', 'quote_down', 'quote_flat', 'quote_na', 'model_only')
s1 = {}
for nm, base in (('nc_m85_90', NC85), ('nc_m90p', NC90)):
    for c in (0, 1):
        for b in (0, 1):
            q = [r for r in base if r['chg'] == c and int(r['ch'] >= 0.5) == b]
            s1[f'{nm}|chg{c}_busy{b}'] = {t: cell([r for r in q if r['typ'] == t]) for t in TYPS}
    s1[f'{nm}|all_by_typ_chg1'] = {t: cell([r for r in base if r['chg'] == 1 and r['typ'] == t]) for t in TYPS}
    s1[f'{nm}|all_by_typ_chg0'] = {t: cell([r for r in base if r['chg'] == 0 and r['typ'] == t]) for t in TYPS}
OUT['S1_type_direction'] = s1

# ---- S2 first listings removed
s2 = {}
nf = [r for r in NC85 if not (r['chg'] == 1 and r['ct'] == 'F')]
s2['a_drop_first_listed_in_run|dev_on'] = cell([r for r in nf if dev(r)])
s2['a_drop_first_listed_in_run|dev_off'] = cell([r for r in nf if not dev(r)])
s2['a_wf'] = walk([r for r in nf if dev(r)])
nfx = [r for r in nf if r['chx'] is not None]
s2['b_churn_ex_first|dev_on'] = cell([r for r in nfx if dev(r, 0.5, 'chx')])
s2['b_churn_ex_first|dev_off'] = cell([r for r in nfx if not dev(r, 0.5, 'chx')])
s2['b_wf'] = walk([r for r in nfx if dev(r, 0.5, 'chx')])
s2['b_quad'] = {f'chg{c}_busyx{b}': cell([r for r in nfx if r['chg'] == c and int(r['chx'] >= 0.5) == b]) for c in (0, 1) for b in (0, 1)}
s2['share_busy_ch'] = round(sum(1 for r in NC85 if r['ch'] >= 0.5) / len(NC85), 3)
s2['share_busy_chx'] = round(sum(1 for r in nfx if r['chx'] >= 0.5) / len(nfx), 3)
OUT['S2_first_listings_removed'] = s2

# ---- S3 game-level churn
s3 = {}
for cn, cf in CLS.items():
    for bn, bf in BANDS.items():
        base = [r for r in U60 if cf(r) and bf(r) and r['gch'] is not None]
        o1 = [r for r in base if dev(r, 0.5, 'gch')]
        o0 = [r for r in base if not dev(r, 0.5, 'gch')]
        s3[f'{cn}|{bn}'] = {'on': cell(o1), 'off': cell(o0), 'wf': walk(o1)}
g85 = [r for r in NC85 if r['gch'] is not None]
s3['nc_m85_90_quad_game'] = {f'chg{c}_gbusy{b}': cell([r for r in g85 if r['chg'] == c and int(r['gch'] >= 0.5) == b]) for c in (0, 1) for b in (0, 1)}
s3['nc_m85_90_three_way'] = {f'chg{c}_sbusy{b}_gbusy{gb}': cell([r for r in g85 if r['chg'] == c and int(r['ch'] >= 0.5) == b and int(r['gch'] >= 0.5) == gb])
                             for c in (0, 1) for b in (0, 1) for gb in (0, 1)}
gx = [r for r in g85 if r['gchx'] is not None and not (r['chg'] == 1 and r['ct'] == 'F')]
s3['nc_m85_90_game_ex_first'] = {'on': cell([r for r in gx if dev(r, 0.5, 'gchx')]), 'off': cell([r for r in gx if not dev(r, 0.5, 'gchx')]),
                                 'wf': walk([r for r in gx if dev(r, 0.5, 'gchx')])}
OUT['S3_game_level'] = s3

# ---- S4 robustness grid
s4 = {'horizon_x_threshold': {}, 'bands_h60_thr50': {}, 'wf_by_horizon_thr50': {}, 'arms_wf': {}}
for hz in (30, 60, 90, 120, 180):
    base = [r for r in V[hz] if r['cls'] == 'no_ceiling' and 0.85 <= r['m'] < 0.90 and r['ch'] is not None]
    for thr in (0.3, 0.4, 0.5, 0.6, 0.7):
        o1 = [r for r in base if dev(r, thr)]
        o0 = [r for r in base if not dev(r, thr)]
        c1, c0 = cell(o1), cell(o0)
        s4['horizon_x_threshold'][f'h{hz}_t{thr}'] = {'n_on': c1.get('n'), 'res_on': c1.get('res'), 'z_on': c1.get('z_game'),
                                                      'n_off': c0.get('n'), 'res_off': c0.get('res')}
    if hz != 60:
        dts = sorted(set(v['d'] for v in V[hz] if v['m'] >= 0.85 and v['ch'] is not None))
        s4['wf_by_horizon_thr50'][f'h{hz}'] = walk([r for r in base if dev(r)], dts)
for lo, hi in ((0.75, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.0)):
    base = [r for r in V[60] if r['cls'] == 'no_ceiling' and lo <= r['m'] < hi and r['ch'] is not None]
    s4['bands_h60_thr50'][f'{lo}_{hi}'] = {'on': cell([r for r in base if dev(r)]), 'off': cell([r for r in base if not dev(r)])}
s4['arms_wf']['changed_calm'] = walk([r for r in NC85 if r['chg'] == 1 and r['ch'] < 0.5])
s4['arms_wf']['unchanged_busy'] = walk([r for r in NC85 if r['chg'] == 0 and r['ch'] >= 0.5])
OUT['S4_robustness'] = s4

# ---- S5 permutation placebo: shuffle the busy label across runs
random.seed(977)
cells = {}
for cn, cf in CLS.items():
    for bn, bf in BANDS.items():
        agg = collections.defaultdict(lambda: [0, 0.0])
        for r in U60:
            if cf(r) and bf(r):
                a = agg[((r['s'], r['tr']), r['g'], r['chg'])]
                a[0] += 1
                a[1] += r['y'] - r['m']
        cells[f'{cn}|{bn}'] = [(k[0], k[1], k[2], v[0], v[1]) for k, v in agg.items()]
run_busy = {}
run_date = {}
for r in U60:
    run_busy[(r['s'], r['tr'])] = r['ch'] >= 0.5
    run_date[(r['s'], r['tr'])] = r['d']


def zstats(groups, busy):
    S = collections.defaultdict(float)
    N = collections.defaultdict(int)
    n = 0
    tot = 0.0
    n0 = 0
    tot0 = 0.0
    for rk, g, chg, cnt, sm in groups:
        if bool(chg) != busy[rk]:
            S[g] += sm
            N[g] += cnt
            n += cnt
            tot += sm
        else:
            n0 += cnt
            tot0 += sm
    if n < 30 or len(S) < 5:
        return 0.0, 0.0
    mu = tot / n
    k = len(S)
    se = math.sqrt(sum((S[g] - N[g] * mu) ** 2 for g in S) * k / (k - 1)) / n
    return (mu / se if se > 0 else 0.0), (mu - (tot0 / n0 if n0 else 0.0))


obs = {c: zstats(g, run_busy) for c, g in cells.items()}
TARGET = 'no_ceiling|m85_90'


def perm(scheme, nperm=2000):
    keys = list(run_busy.keys())
    blocks = collections.defaultdict(list)
    for k in keys:
        blocks[(k[0],) if scheme == 'sport' else (k[0], run_date[k])].append(k)
    ge_single = ge_single_diff = ge_fam = ge_fam_abs = 0
    zs = []
    for _ in range(nperm):
        b = {}
        for blk, ks in blocks.items():
            labs = [run_busy[k] for k in ks]
            random.shuffle(labs)
            for k, v in zip(ks, labs):
                b[k] = v
        st = {c: zstats(g, b) for c, g in cells.items()}
        zt = st[TARGET][0]
        zs.append(zt)
        ge_single += zt >= obs[TARGET][0]
        ge_single_diff += st[TARGET][1] >= obs[TARGET][1]
        ge_fam += max(v[0] for v in st.values()) >= obs[TARGET][0]
        ge_fam_abs += max(abs(v[0]) for v in st.values()) >= abs(obs[TARGET][0])
    zs.sort()
    return {'nperm': nperm, 'p_single_z': (ge_single + 1) / (nperm + 1), 'p_single_diff': (ge_single_diff + 1) / (nperm + 1),
            'p_family_max_z': (ge_fam + 1) / (nperm + 1), 'p_family_max_abs_z': (ge_fam_abs + 1) / (nperm + 1),
            'perm_z_mean': round(sum(zs) / nperm, 2), 'perm_z_p95': round(zs[int(0.95 * nperm)], 2), 'perm_z_p99': round(zs[int(0.99 * nperm)], 2),
            'perm_z_max': round(zs[-1], 2)}


OUT['S5_permutation'] = {'observed_z_game_and_diff': {c: [round(v[0], 2), round(100 * v[1], 2)] for c, v in obs.items()},
                         'runs_in_universe': len(run_busy), 'busy_share_of_runs': round(sum(run_busy.values()) / len(run_busy), 3),
                         'within_sport': perm('sport'), 'within_sport_date': perm('sport_date')}
# run-clustered z of the observed cell
mu, se, k = clus(on, lambda r: r['y'] - r['m'], lambda r: (r['s'], r['tr']))
OUT['S5_permutation']['observed_run_clustered'] = {'res': round(100 * mu, 2), 'se': round(100 * se, 2), 'runs': k}

# ---- S6 confounds within NO ceilings 0.85-0.90
def split(rows, fn):
    by = collections.defaultdict(list)
    for r in rows:
        by[fn(r)].append(r)
    return {str(k): {'on': cell([r for r in v if dev(r)]), 'off': cell([r for r in v if not dev(r)])} for k, v in sorted(by.items(), key=lambda x: str(x[0]))}


def hb(h):
    return 'a_before_noon' if h < 12 else ('b_12_15' if h < 16 else 'c_16_plus')


s6 = {'by_sport': split(NC85, lambda r: r['s']), 'by_run_hour': split(NC85, lambda r: hb(r['hr'])),
      'by_tip_hour': split(NC85, lambda r: r['tiph']), 'by_market': split(NC85, lambda r: r['mk']),
      'by_look_gap': split(NC85, lambda r: 'a_0_20' if r['lg'] < 20 else ('b_20_40' if r['lg'] < 40 else 'c_40p')),
      'by_week': split(NC85, lambda r: 'a_dec03_10' if r['d'] <= '2026-12-10' else ('b_dec11_18' if r['d'] <= '2026-12-18' else 'c_dec19_26'))}
tb = collections.defaultdict(lambda: [0, 0, 0])
for r in NC85:
    t = tb[(r['s'], r['tiph'])]
    t[0] += 1
    t[1] += r['ch'] >= 0.5
    t[2] += r['chg']
s6['busy_and_chg_share_by_sport_tip_hour'] = {f'{k[0]}_{k[1]}': {'n': v[0], 'busy': round(v[1] / v[0], 2), 'chg': round(v[2] / v[0], 2)} for k, v in sorted(tb.items())}
# within game x market contrast: on minus off, weighted
num = den = 0.0
byg = collections.defaultdict(lambda: [[], []])
for r in NC85:
    byg[(r['g'], r['mk'])][int(dev(r))].append(r['y'] - r['m'])
gsum = collections.defaultdict(float)
gw = collections.defaultdict(float)
for (g, mk), (o0, o1) in byg.items():
    if o0 and o1:
        w = len(o0) * len(o1) / (len(o0) + len(o1))
        dlt = sum(o1) / len(o1) - sum(o0) / len(o0)
        gsum[g] += w * dlt
        gw[g] += w
W = sum(gw.values())
est = sum(gsum.values()) / W
k = len(gsum)
se = math.sqrt(sum((gsum[g] - gw[g] * est) ** 2 for g in gsum) * k / (k - 1)) / W
s6['within_game_market_contrast'] = {'diff_pp': round(100 * est, 2), 'se_pp': round(100 * se, 2), 'games': k}
OUT['S6_confounds'] = s6

# ---- S7 forward counts (quotes only; no outcomes exist in f977)
FV = [v for v in (view(r, 60) for r in F) if v is not None and v['d'] <= '2026-12-29' and v['ch'] is not None]
fb = [v for v in FV if v['cls'] == 'no_ceiling' and 0.85 <= v['m'] < 0.90]
s7 = {'band_legs': len(fb), 'dev_on': sum(1 for v in fb if dev(v)), 'by_date': {}, 'typ_of_dev_on': dict(collections.Counter(v['typ'] for v in fb if dev(v))),
      'quad': dict(collections.Counter(f"chg{v['chg']}_busy{int(v['ch'] >= 0.5)}" for v in fb)),
      'dev_game_level_on': sum(1 for v in fb if v['gch'] is not None and dev(v, 0.5, 'gch'))}
for d in sorted(set(v['d'] for v in fb)):
    x = [v for v in fb if v['d'] == d]
    s7['by_date'][d] = {'band': len(x), 'dev_on': sum(1 for v in x if dev(v)), 'share': round(sum(1 for v in x if dev(v)) / len(x), 3)}
hist_share = collections.OrderedDict()
for d in DATES:
    x = [v for v in NC85 if v['d'] == d]
    if x:
        hist_share[d] = [len(x), round(sum(1 for v in x if dev(v)) / len(x), 2)]
s7['history_share_by_date'] = hist_share
OUT['S7_forward_counts'] = s7
OUT['new_walk_forward_fits_this_pass'] = NFITS[0]
json.dump(OUT, open(D + '/a977.json', 'w'), indent=1)
print(json.dumps({k: OUT[k] for k in ('S0_replication', 'S2_first_listings_removed', 'S5_permutation', 'new_walk_forward_fits_this_pass')}, indent=None))
