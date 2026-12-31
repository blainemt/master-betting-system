#!/usr/bin/env python3
"""CLA-898 p03 (research only): scramble-bucket x man-tercile cells for 2026, man main-effect tests, Wilson bounds for the
total-floor booster lead, and the shadow-row prototype (schema cla898.qb_scramble_wf4.v1) replayed on 2026 starts.
Reads panel.jsonl (p01), CLA-596 qb_live_join.jsonl (2025-label man z) and nfl_games.csv. No database, no Dec 27+ result.
p_shift is always 0.0: nothing here changes a probability, a gate or a stake.
"""
import csv, json, math, collections
import numpy as np

ROOT = '/workspace/master-betting/'
R = ROOT + 'research/claude_architect/reports/'
OUT = R + 'CLA-898_scripts/'
BF = ROOT + 'data/_guardian_backfill/2026-12-26/nfl/'
K = [10, 15, 20, 25, 30, 40, 50, 60]
MAN_CUT, TOP10_TAIL_K, CEIL_SAFE_K = 0.43, 40, 50
P = [json.loads(l) for l in open(OUT + 'panel.jsonl')]
MZ = {}
for l in open(R + 'CLA-596_scripts/qb_live_join.jsonl'):
    d = json.loads(l)
    if d.get('mz') is not None:
        MZ[d['nopp']] = d['mz']


def m3(z):
    return None if z is None else ('man' if z >= MAN_CUT else ('zone' if z <= -MAN_CUT else 'mid'))


def zstat(vals, cl):
    v = np.array(vals, float); n = len(v)
    if n == 0:
        return dict(n=0)
    m = v.mean(); s = collections.defaultdict(float)
    for x, c in zip(v - m, cl):
        s[c] += x
    se = math.sqrt(sum(x * x for x in s.values())) / n
    return dict(n=n, mean=round(float(m), 3), se=round(se, 3), z=round(float(m / se), 2) if se > 0 else None)


def pick(d, pcol, kind, thr=0.90):
    ps = d[pcol]
    if ps[0] is None:
        return None
    if kind == 'floor':
        c = [(k, p) for k, p in zip(K, ps) if p >= thr]
        return None if not c else dict(k=max(c)[0], p=round(max(c)[1], 4))
    c = [(k, 1 - p) for k, p in zip(K, ps) if 1 - p >= thr]
    return None if not c else dict(k=min(c)[0], p=round(min(c)[1], 4))


def wilson(h, n, z=1.96):
    if n == 0:
        return None
    p = h / n; den = 1 + z * z / n; c = p + z * z / (2 * n); r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round(100 * (c - r) / den, 1), round(100 * (c + r) / den, 1)]


RES = {}
P26 = [d for d in P if d['s'] == 2026 and d['opp'] in MZ]
# --- 9-cell table: QB rushing yards against own last-8 average, low-rung YES and NO-ceiling outcomes
cells = {}
for sb in ('low', 'mid', 'high'):
    for mt in ('man', 'mid', 'zone'):
        ds = [d for d in P26 if d['sbk'] == sb and m3(MZ[d['opp']]) == mt]
        ce = [(d, pick(d, 'c0', 'ceil')) for d in ds]
        ce = [(d, c) for d, c in ce if c]
        cells[sb + '_x_' + mt] = dict(starts=len(ds), ry_minus_ry8=zstat([d['ry'] - d['ry8'] for d in ds], [d['t'] for d in ds]),
                                      mean_ry=round(float(np.mean([d['ry'] for d in ds])), 1) if ds else None,
                                      ceil90=dict(n=len(ce), hit=round(100 * float(np.mean([d['ry'] < c['k'] for d, c in ce])), 1) if ce else None,
                                                  mp=round(100 * float(np.mean([c['p'] for d, c in ce])), 1) if ce else None))
RES['cells_2026_sbk_x_man'] = cells
# --- man main effect (per SD of 2025-label man z), all 2026 starts and by scramble bucket
RES['man_main_effect_ry_minus_ry8'] = {b: zstat([(d['ry'] - d['ry8']) * MZ[d['opp']] for d in P26 if b == 'all' or d['sbk'] == b],
                                                [d['t'] for d in P26 if b == 'all' or d['sbk'] == b]) for b in ('all', 'low', 'mid', 'high')}
# --- NO ceiling (90%+ rated, recalibrated ladder): man-heavy vs zone-heavy among non-high scramblers, difference with week clusters
for nm, f in (('nothigh', lambda d: d['sbk'] != 'high'), ('all', lambda d: True), ('nothigh_k_lt50', lambda d: d['sbk'] != 'high')):
    rows = []
    for d in P26:
        c = pick(d, 'c0', 'ceil')
        if not c or not f(d) or m3(MZ[d['opp']]) == 'mid' or (nm.endswith('lt50') and c['k'] >= CEIL_SAFE_K):
            continue
        rows.append(dict(y=float(d['ry'] < c['k']), p=c['p'], man=m3(MZ[d['opp']]) == 'man', t=d['t']))
    a = [r for r in rows if r['man']]; b = [r for r in rows if not r['man']]
    wk = sorted(set(r['t'] for r in rows))
    # cluster bootstrap over weeks for the hit-rate difference
    rng = np.random.default_rng(898); diffs = []
    byw = {t: [r for r in rows if r['t'] == t] for t in wk}
    for _ in range(2000):
        samp = [r for t in rng.choice(wk, len(wk)) for r in byw[t]]
        x = [r['y'] for r in samp if r['man']]; y = [r['y'] for r in samp if not r['man']]
        if x and y:
            diffs.append(np.mean(x) - np.mean(y))
    dm = float(np.mean([r['y'] for r in a]) - np.mean([r['y'] for r in b]))
    RES['ceil90_man_vs_zone_' + nm] = dict(man_n=len(a), man_hit=round(100 * float(np.mean([r['y'] for r in a])), 1), zone_n=len(b),
                                           zone_hit=round(100 * float(np.mean([r['y'] for r in b])), 1), diff_pp=round(100 * dm, 1),
                                           boot_se_pp=round(100 * float(np.std(diffs)), 1), z=round(dm / float(np.std(diffs)), 2))
# --- Wilson bounds for the total-floor lead (hits from p02 output)
RES['wilson_T_YES21'] = dict(HH=wilson(184, 186), rest_of_HH=wilson(1047, 1097), RTOP=wilson(377, 383), rest_of_RTOP=wilson(635, 668))
# --- floor supply by season at each rating
RES['floor_supply'] = {str(S): {str(t): sum(1 for d in P if d['s'] == S and pick(d, 'c0', 'floor', t)) for t in (0.85, 0.90, 0.95)} for S in range(2022, 2027)}
RES['starts_by_season'] = {str(S): sum(1 for d in P if d['s'] == S and d['c0'][0] is not None) for S in range(2022, 2027)}

# --- shadow rows (prototype). One row per official starter; flags are zero-weight, p_shift is always 0.0
games = {g['game_id']: g for g in csv.DictReader(open(BF + 'nfl_games.csv')) if g['season'] == '2026'}
bygame = collections.defaultdict(list)
for d in P:
    if d['s'] == 2026:
        bygame[d['g']].append(d)
n_rows = 0; flag_n = collections.Counter(); flag_stats = collections.defaultdict(list)
with open(OUT + 'shadow_cla898_2026_replay.jsonl', 'w') as f:
    for d in P:
        if d['s'] != 2026 or d['c0'][0] is None:
            continue
        mz = MZ.get(d['opp']); mt = m3(mz)
        fl, ce = pick(d, 'c0', 'floor'), pick(d, 'c0', 'ceil')
        both_high = len(bygame[d['g']]) == 2 and all(x['sbk'] == 'high' for x in bygame[d['g']])
        flags = dict(no_ceiling_man_caution=bool(ce and d['sbk'] != 'high' and mt == 'man' and ce['k'] < CEIL_SAFE_K),
                     no_ceiling_under_50=bool(ce and ce['k'] < CEIL_SAFE_K),
                     right_tail_overrated=bool(d['top10']),
                     qb_exit_risk_top10=bool(d['top10']),
                     hh_total_floor_lead=bool(both_high))
        row = dict(schema='cla898.qb_scramble_wf4.v1', asof='pre_kickoff', g=d['g'], day=d['day'], tm=d['tm'], opp=d['opp'], pid=d['pid'], nm=d['nm'],
                   sr8=round(d['sr8'], 4), scramble_bucket=d['sbk'], top10=d['top10'], zs=round(d['zs'], 3), def_scramble_index=None if d['oadj8'] is None else round(d['oadj8'], 3),
                   man_prev_z=None if mz is None else round(mz, 3), man_tercile=mt, ladder_k=K, ladder_p=d['c0'], floor90=fl, ceil90=ce, flags=flags,
                   p_shift=0.0, live_effect='none', protected_required_for_yes=True,
                   graded=dict(ry=d['ry'], floor_hit=None if not fl else int(d['ry'] >= fl['k']), ceil_hit=None if not ce else int(d['ry'] < ce['k']), part=d['part']))
        f.write(json.dumps(row) + '\n'); n_rows += 1
        for k, v in flags.items():
            flag_n[k] += int(v)
        if ce:
            flag_stats['ceil|caution=%d' % int(flags['no_ceiling_man_caution'])].append(row['graded']['ceil_hit'])
            flag_stats['ceil|under50=%d' % int(flags['no_ceiling_under_50'])].append(row['graded']['ceil_hit'])
RES['shadow_replay'] = dict(rows=n_rows, flags=dict(flag_n), ceil_hit_by_flag={k: dict(n=len(v), hit=round(100 * float(np.mean(v)), 1)) for k, v in sorted(flag_stats.items())})
json.dump(RES, open(OUT + 'res_p03.json', 'w'), indent=1)
for k, v in RES.items():
    print(k, json.dumps(v))
