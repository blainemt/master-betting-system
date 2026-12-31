#!/usr/bin/env python3
"""CLA-898 p02 (research only): 2026 true-scramble flags, 2025-label man z, tail-total / spread boosters,
exit risk and the Week 16 Kalshi NO-ceiling quotes. Reads panel.jsonl from p01 plus csv/jsonl sources.
No database. Games dated 2026-12-27 or later are never read for results.
"""
import csv, gzip, json, math, collections
import numpy as np

ROOT = '/workspace/master-betting/'
R = ROOT + 'research/claude_architect/reports/'
OUT = R + 'CLA-898_scripts/'
BF = ROOT + 'data/_guardian_backfill/2026-12-26/nfl/'
HOLD = '2026-12-27'
K = [10, 15, 20, 25, 30, 40, 50, 60]
RES = {}
P = [json.loads(l) for l in open(OUT + 'panel.jsonl')]
PK = {(d['g'], d['pid']): d for d in P}


def zstat(vals, cl):
    """mean and cluster-robust z of a list of values clustered on cl"""
    v = np.array(vals, float); n = len(v)
    if n == 0:
        return dict(n=0)
    m = v.mean(); s = collections.defaultdict(float)
    for x, c in zip(v - m, cl):
        s[c] += x
    se = math.sqrt(sum(x * x for x in s.values())) / n
    return dict(n=n, mean=round(float(m), 4), se=round(se, 4), z=round(float(m / se), 2) if se > 0 else None)


def score(rows, f):
    """score test of feature f against base probability: sum (y-p) f, clustered by week"""
    s = collections.defaultdict(float); n = 0
    for r in rows:
        x = f(r)
        if x is None:
            continue
        s[r['t']] += (r['y'] - r['p']) * x; n += 1
    U = sum(s.values()); V = sum(x * x for x in s.values())
    return dict(n=n, U=round(U, 2), z=round(U / math.sqrt(V), 2) if V > 0 else None)


def rung_rows(pcol='c0', seasons=None, pred=None):
    out = []
    for d in P:
        if seasons and d['s'] not in seasons:
            continue
        if d[pcol][0] is None or (pred and not pred(d)):
            continue
        for k, p in zip(K, d[pcol]):
            out.append(dict(d=d, k=k, p=p, y=1.0 if d['ry'] >= k else 0.0, t=d['t']))
    return out


def leg(d, pcol, kind, thr=0.90):
    ps = d[pcol]
    if ps[0] is None:
        return None
    if kind == 'floor':
        c = [(k, p) for k, p in zip(K, ps) if p >= thr]
        if not c:
            return None
        k, p = max(c); return dict(k=k, p=p, y=1.0 if d['ry'] >= k else 0.0, t=d['t'], d=d)
    c = [(k, 1 - p) for k, p in zip(K, ps) if 1 - p >= thr]
    if not c:
        return None
    k, p = min(c); return dict(k=k, p=p, y=1.0 if d['ry'] < k else 0.0, t=d['t'], d=d)


def cell(L):
    if not L:
        return dict(n=0)
    z = zstat([x['y'] - x['p'] for x in L], [x['t'] for x in L])
    return dict(n=len(L), hit=round(100 * float(np.mean([x['y'] for x in L])), 1), mp=round(100 * float(np.mean([x['p'] for x in L])), 1),
                gap=round(100 * z['mean'], 1), se=round(100 * z['se'], 1), z=z['z'])


# ------------------------------------------------------------------ 1. man z (2025 labels) for 2026 defences
MZ = {}
for l in open(R + 'CLA-596_scripts/qb_live_join.jsonl'):
    d = json.loads(l)
    if d.get('mz') is not None:
        MZ[d['nopp']] = d['mz']
RES['man_map'] = dict(n_def=len(MZ), top=sorted(MZ.items(), key=lambda x: -x[1])[:5], bottom=sorted(MZ.items(), key=lambda x: x[1])[:5],
                      mean=round(float(np.mean(list(MZ.values()))), 3), sd=round(float(np.std(list(MZ.values()))), 3))


def m3(d):
    z = MZ.get(d['opp'])
    return None if z is None else ('man' if z >= 0.43 else ('zone' if z <= -0.43 else 'mid'))


rr = rung_rows('c0', seasons={2026}, pred=lambda d: d['opp'] in MZ)
MAN = dict(rung_rows=len(rr), starts=len(set((r['d']['g'], r['d']['pid']) for r in rr)))
MAN['score_man'] = score(rr, lambda r: MZ[r['d']['opp']])
MAN['score_scr_x_man'] = score(rr, lambda r: MZ[r['d']['opp']] * r['d']['zs'])
MAN['score_man_k_ge30'] = score([r for r in rr if r['k'] >= 30], lambda r: MZ[r['d']['opp']])
MAN['score_scr_x_man_k_ge30'] = score([r for r in rr if r['k'] >= 30], lambda r: MZ[r['d']['opp']] * r['d']['zs'])
for pcol in ('c0', 'p0s'):
    for kind in ('floor', 'ceil'):
        L = [x for x in (leg(d, pcol, kind) for d in P if d['s'] == 2026 and d['opp'] in MZ) if x]
        MAN['%s_90_%s' % (kind, pcol)] = dict(all=cell(L), **{b: cell([x for x in L if m3(x['d']) == b]) for b in ('man', 'mid', 'zone')})
        if kind == 'ceil':
            MAN['ceil_90_%s_k_lt50' % pcol] = {b: cell([x for x in L if m3(x['d']) == b and x['k'] < 50]) for b in ('man', 'mid', 'zone')}
for pcol in ('c0', 'p0s'):
    L = [x for x in (leg(d, pcol, 'ceil') for d in P if d['s'] == 2026 and d['opp'] in MZ) if x]
    MAN['ceil_90_%s_sbk_x_man' % pcol] = {a + '_' + b: cell([x for x in L if (x['d']['sbk'] == 'high') == (a == 'high') and m3(x['d']) == b])
                                          for a in ('high', 'nothigh') for b in ('man', 'mid', 'zone')}
# the cell the idea points at: high scrambler vs man-heavy, YES rungs
for nm, f in (('high_x_man', lambda d: d['sbk'] == 'high' and m3(d) == 'man'), ('high_x_zone', lambda d: d['sbk'] == 'high' and m3(d) == 'zone'),
              ('low_x_man', lambda d: d['sbk'] == 'low' and m3(d) == 'man'), ('low_x_zone', lambda d: d['sbk'] == 'low' and m3(d) == 'zone')):
    sub = [r for r in rr if f(r['d'])]
    MAN['yes_all_rungs_' + nm] = cell(sub)
    MAN['yes_k_ge30_' + nm] = cell([r for r in sub if r['k'] >= 30])
    ds = [d for d in P if d['s'] == 2026 and d['opp'] in MZ and f(d)]
    MAN['ry_minus_ry8_' + nm] = zstat([d['ry'] - d['ry8'] for d in ds], [d['t'] for d in ds])
# in-season weekly walk-forward of a man offset on top of c0 (fit on 2026 weeks before the scored week)
def fit_off(rows, feats, ridge=1e-3):
    X = np.array([[f(r) for f in feats] for r in rows]); y = np.array([r['y'] for r in rows])
    off = np.array([math.log(min(max(r['p'], 1e-6), 1 - 1e-6) / (1 - min(max(r['p'], 1e-6), 1 - 1e-6))) for r in rows])
    b = np.zeros(X.shape[1])
    for _ in range(40):
        p = 1 / (1 + np.exp(-(X @ b + off))); g = X.T @ (y - p) - ridge * b
        H = (X * (p * (1 - p))[:, None]).T @ X + ridge * np.eye(len(b)); dl = np.linalg.solve(H, g); b += dl
        if np.abs(dl).max() < 1e-9:
            break
    return b


def wf_offset(rows, feats, min_w):
    d, cl, bs = [], [], []
    for t in sorted(set(r['t'] for r in rows)):
        tr = [r for r in rows if r['t'] < t]
        if len(set(r['t'] for r in tr)) < min_w:
            continue
        b = fit_off(tr, feats); bs.append(b)
        for r in [r for r in rows if r['t'] == t]:
            lo = math.log(r['p'] / (1 - r['p'])) + sum(bi * f(r) for bi, f in zip(b, feats))
            p1 = 1 / (1 + math.exp(-lo))
            d.append((p1 - r['y']) ** 2 - (r['p'] - r['y']) ** 2); cl.append(t)
    z = zstat(d, cl); z['last_coef'] = [round(float(x), 3) for x in bs[-1]] if bs else None
    return z


feats = [lambda r: MZ[r['d']['opp']], lambda r: MZ[r['d']['opp']] * r['d']['zs']]
MAN['wf_inseason_offset_brier_delta'] = wf_offset(rr, feats, 5)
RES['man_2026'] = MAN

# ------------------------------------------------------------------ 2. true scramble flags, 2026 play by play
games = {g['game_id']: g for g in csv.DictReader(open(BF + 'nfl_games.csv')) if g['season'] == '2026' and g['gameday'] < HOLD and g['home_score'] != ''}
TS = collections.defaultdict(lambda: dict(n=0, yds=0.0, big=0, kneel=0.0, db=0, plays=[]))
DEFG = collections.defaultdict(lambda: dict(scr=0, yds=0.0, db=0))
with gzip.open(BF + 'play_by_play_2026.csv.gz', 'rt') as f:
    for p in csv.DictReader(f):
        gid = p['game_id']
        if gid not in games:
            continue
        if p['qb_dropback'] == '1':
            pid = p['passer_id'] or p['rusher_player_id'] or p['rusher_id']
            if pid:
                TS[(gid, pid)]['db'] += 1
            DEFG[(gid, p['defteam'])]['db'] += 1
        if p['qb_scramble'] == '1':
            pid = p['rusher_player_id'] or p['passer_id'] or p['rusher_id']
            y = float(p['rushing_yards'] or 0) if p['play_type'] != 'no_play' else None
            if pid:
                TS[(gid, pid)]['n'] += 1
                if y is not None:
                    TS[(gid, pid)]['yds'] += y; TS[(gid, pid)]['big'] += int(y >= 10); TS[(gid, pid)]['plays'].append(y)
            DEFG[(gid, p['defteam'])]['scr'] += 1; DEFG[(gid, p['defteam'])]['yds'] += (y or 0)
        if p.get('qb_kneel') == '1' and (p['rusher_player_id'] or p['rusher_id']):
            TS[(gid, p['rusher_player_id'] or p['rusher_id'])]['kneel'] += float(p['rushing_yards'] or 0)
P26 = [d for d in P if d['s'] == 2026 and d['g'] in games]
for d in P26:
    x = TS.get((d['g'], d['pid']))
    d['ts'] = dict(n=x['n'], yds=x['yds'], big=x['big'], kneel=x['kneel'], db=x['db'], plays=x['plays']) if x else dict(n=0, yds=0.0, big=0, kneel=0.0, db=0, plays=[])
TR = dict(starts=len(P26), true_scr=sum(d['ts']['n'] for d in P26), twin_scr=round(sum(d['scr_twin'] for d in P26), 1),
          r_twin_true=round(float(np.corrcoef([d['scr_twin'] for d in P26], [d['ts']['n'] for d in P26])[0, 1]), 3),
          scr_yds_share_of_ry=round(sum(d['ts']['yds'] for d in P26) / sum(d['ry'] for d in P26), 3),
          mean_scr_yds=round(float(np.mean([d['ts']['yds'] for d in P26])), 2),
          mean_designed=round(float(np.mean([d['ry'] - d['ts']['yds'] - d['ts']['kneel'] for d in P26])), 2),
          mean_yards_per_scramble=round(sum(d['ts']['yds'] for d in P26) / max(sum(len(d['ts']['plays']) for d in P26), 1), 2))
# mechanism: scrambles vs expected and yards per scramble by opposing man tercile (2025 labels)
MECH = {}
for b in ('man', 'mid', 'zone'):
    ds = [d for d in P26 if m3(d) == b and not d['part']]
    exp = sum(d['ts']['db'] * d['sr8'] for d in ds); act = sum(d['ts']['n'] for d in ds)
    plays = [y for d in ds for y in d['ts']['plays']]
    MECH[b] = dict(starts=len(ds), scr=act, expected=round(exp, 1), ratio=round(act / exp, 3) if exp else None,
                   scr_per_game=round(act / max(len(ds), 1), 2), yds_per_scramble=round(float(np.mean(plays)), 2) if plays else None,
                   share_10plus=round(float(np.mean([y >= 10 for y in plays])), 3) if plays else None,
                   scr_yds_per_game=round(sum(plays) / max(len(ds), 1), 2), ry_minus_ry8=round(float(np.mean([d['ry'] - d['ry8'] for d in ds])), 2))
ds = [d for d in P26 if d['opp'] in MZ and not d['part']]
MECH['reg_scr_minus_exp_on_mz'] = zstat([(d['ts']['n'] - d['ts']['db'] * d['sr8']) * MZ[d['opp']] for d in ds], [d['t'] for d in ds])
MECH['reg_scr_minus_exp_on_zs_x_mz'] = zstat([(d['ts']['n'] - d['ts']['db'] * d['sr8']) * MZ[d['opp']] * d['zs'] for d in ds], [d['t'] for d in ds])
# yards per scramble with the QB's own leave-one-game-out mean removed
byqb = collections.defaultdict(list)
for d in ds:
    byqb[d['pid']].append(d)
vals, cl, vals_big = [], [], []
for pid, L in byqb.items():
    for d in L:
        oth = [y for e in L if e is not d for y in e['ts']['plays']]
        if len(oth) < 5 or not d['ts']['plays']:
            continue
        mu = float(np.mean(oth)); mb = float(np.mean([y >= 10 for y in oth]))
        for y in d['ts']['plays']:
            vals.append((y - mu) * MZ[d['opp']]); vals_big.append(((y >= 10) - mb) * MZ[d['opp']]); cl.append(d['g'])
MECH['reg_scramble_yards_on_mz_qb_adjusted'] = zstat(vals, cl)
MECH['reg_scramble_10plus_on_mz_qb_adjusted'] = zstat(vals_big, cl)
TR['mechanism_by_man'] = MECH
# defence persistence with true flags
bydef = collections.defaultdict(list)
for gid, g in games.items():
    for off, de, qb in ((g['home_team'], g['away_team'], g['home_qb_id']), (g['away_team'], g['home_team'], g['away_qb_id'])):
        x = DEFG.get((gid, de))
        if not x or not x['db']:
            continue
        pr = PK.get((gid, qb)); sr = pr['sr8'] if pr else 0.0507
        bydef[de].append(dict(w=int(g['week']), a=x['scr'], e=x['db'] * sr, y=x['yds'], db=x['db']))
xa, ya, xy, yy, h1, h2 = [], [], [], [], [], []
for de, L in bydef.items():
    L.sort(key=lambda v: v['w'])
    for i in range(4, len(L)):
        pa = sum(v['a'] for v in L[:i]); pe = sum(v['e'] for v in L[:i]); pdb = sum(v['db'] for v in L[:i]); py = sum(v['y'] for v in L[:i])
        xa.append((pa + 3) / (pe + 3)); ya.append((L[i]['a'] + 0.5) / (L[i]['e'] + 0.5))
        xy.append(py / pdb); yy.append(L[i]['y'] / L[i]['db'])
    od = L[0::2]; evn = L[1::2]
    h1.append(sum(v['a'] for v in od) / max(sum(v['e'] for v in od), 1e-9)); h2.append(sum(v['a'] for v in evn) / max(sum(v['e'] for v in evn), 1e-9))
TR['def_persistence_true'] = dict(n=len(xa), r_asof_ratio_vs_next=round(float(np.corrcoef(xa, ya)[0, 1]), 3),
                                  r_asof_scr_yds_per_db_vs_next=round(float(np.corrcoef(xy, yy)[0, 1]), 3),
                                  split_half_r_32_def=round(float(np.corrcoef(h1, h2)[0, 1]), 3))
# does the defence's 2025 man z line up with true scrambles allowed in 2026 (season level)?
sa = [(MZ[de], sum(v['a'] for v in L) / max(sum(v['e'] for v in L), 1e-9), sum(v['y'] for v in L) / sum(v['db'] for v in L)) for de, L in bydef.items() if de in MZ]
TR['season_r_man_z_vs_allow_ratio'] = round(float(np.corrcoef([a[0] for a in sa], [a[1] for a in sa])[0, 1]), 3)
TR['season_r_man_z_vs_scr_yds_per_db'] = round(float(np.corrcoef([a[0] for a in sa], [a[2] for a in sa])[0, 1]), 3)
# in-season true-flag as-of features (prior 2026 games only) scored against the recalibrated ladder
hist = collections.defaultdict(list)
for d in sorted(P26, key=lambda v: v['t']):
    h = [e for e in hist[d['pid']] if not e['part']]
    if len(h) >= 4:
        n = sum(e['ts']['n'] for e in h); db = sum(e['ts']['db'] for e in h)
        d['tf'] = dict(ts_rate=(n + 2.5) / (db + 50), sy_pg=sum(e['ts']['yds'] for e in h) / len(h),
                       dy_pg=sum(e['ry'] - e['ts']['yds'] - e['ts']['kneel'] for e in h) / len(h),
                       sy_share=(sum(e['ts']['yds'] for e in h) + 5) / (sum(max(e['ry'], 0) for e in h) + 10))
    hist[d['pid']].append(d)
rt = rung_rows('c0', seasons={2026}, pred=lambda d: 'tf' in d)
TF = dict(rung_rows=len(rt), starts=len(rt) // 8)
if rt:
    def zf(name):
        v = np.array([d['tf'][name] for d in P26 if 'tf' in d]); mu, sd = v.mean(), v.std()
        return lambda r: (r['d']['tf'][name] - mu) / sd
    f_rate, f_dy, f_share = zf('ts_rate'), zf('dy_pg'), zf('sy_share')
    TF['score_true_rate'] = score(rt, f_rate)
    TF['score_true_minus_twin'] = score(rt, lambda r: f_rate(r) - r['d']['zs'])
    TF['score_designed_yds'] = score(rt, f_dy)
    TF['score_scramble_share'] = score(rt, f_share)
    TF['score_scramble_share_k_ge30'] = score([r for r in rt if r['k'] >= 30], f_share)
    TF['score_true_rate_x_man'] = score([r for r in rt if r['d']['opp'] in MZ], lambda r: f_rate(r) * MZ[r['d']['opp']])
    TF['wf_inseason_offset_true_rate_minus_twin'] = wf_offset(rt, [lambda r: f_rate(r) - r['d']['zs']], 4)
    TF['wf_inseason_offset_share_and_designed'] = wf_offset(rt, [f_share, f_dy], 4)
    TF['r_true_rate_vs_twin_sr8'] = round(float(np.corrcoef([d['tf']['ts_rate'] for d in P26 if 'tf' in d], [d['sr8'] for d in P26 if 'tf' in d])[0, 1]), 3)
TR['true_flag_features'] = TF
RES['true_2026'] = TR

# ------------------------------------------------------------------ 3. exit risk (official starters)
EX = {}
for nm, f in (('low', lambda d: d['sbk'] == 'low'), ('mid', lambda d: d['sbk'] == 'mid'), ('high', lambda d: d['sbk'] == 'high'), ('top10', lambda d: d['top10'] == 1)):
    ds = [d for d in P if d['s'] >= 2021 and d['sbk'] != 'nocut' and f(d)]
    early = [d for d in ds if d['sh'] < 0.5]
    EX[nm] = dict(starts=len(ds), left_under_half=len(early), rate=round(100 * len(early) / max(len(ds), 1), 2))
a, b = EX['top10'], EX['low']
p1, p2 = a['left_under_half'] / a['starts'], b['left_under_half'] / b['starts']
pp = (a['left_under_half'] + b['left_under_half']) / (a['starts'] + b['starts'])
EX['z_top10_vs_low'] = round((p1 - p2) / math.sqrt(pp * (1 - pp) * (1 / a['starts'] + 1 / b['starts'])), 2)
L = [x for x in (leg(d, 'c0', 'floor') for d in P if d['s'] >= 2022) if x]
EX['floor90_when_left_under_half'] = cell([x for x in L if x['d']['sh'] < 0.5])
EX['floor90_when_full'] = cell([x for x in L if x['d']['sh'] >= 0.5])
RES['exit_risk'] = EX

# ------------------------------------------------------------------ 4. tail-total and spread boosters
allg = {g['game_id']: g for g in csv.DictReader(open(BF + 'nfl_games.csv')) if 2020 <= int(g['season']) <= 2026 and g['gameday'] < HOLD and g['home_score'] != '' and g['total_line'] and g['spread_line']}
GM = []
for gid, g in allg.items():
    h, a = PK.get((gid, g['home_qb_id'])), PK.get((gid, g['away_qb_id']))
    if not h or not a or h['sbk'] == 'nocut':
        continue
    tot = float(g['home_score']) + float(g['away_score']); mar = float(g['home_score']) - float(g['away_score'])
    cl_t, cl_s = float(g['total_line']), float(g['spread_line'])
    nh = int(h['sbk'] == 'high') + int(a['sbk'] == 'high'); nl = int(h['sbk'] == 'low') + int(a['sbk'] == 'low')
    favm = (mar - cl_s) if cl_s >= 0 else -(mar - cl_s)     # favourite margin minus favourite spread
    GM.append(dict(g=gid, s=int(g['season']), t=int(g['season']) * 100 + int(g['week']), nh=nh, nl=nl, ry8sum=h['ry8'] + a['ry8'],
                   legs=dict(T_NO14=tot < cl_t + 14, T_NO17=tot < cl_t + 17, T_YES14=tot > cl_t - 14, T_YES17=tot > cl_t - 17, T_YES21=tot > cl_t - 21,
                             T_IN14=abs(tot - cl_t) < 14, S_IN14=abs(mar - cl_s) < 14, S_FAVNO14=favm < 14, S_FAVNO17=favm < 17,
                             S_DOGNO14=favm > -14, S_DOGNO17=favm > -17, S_IN17=abs(mar - cl_s) < 17)))
for S in sorted(set(x['s'] for x in GM)):
    prev = [x['ry8sum'] for x in GM if x['s'] < S]
    cut = float(np.quantile(prev, 2 / 3)) if len(prev) >= 100 else None
    for x in GM:
        if x['s'] == S:
            x['rtop'] = None if cut is None else int(x['ry8sum'] >= cut)
BO = dict(games=len(GM), by_season=dict(collections.Counter(x['s'] for x in GM)),
          group_n=dict(HH=sum(x['nh'] == 2 for x in GM), one_high=sum(x['nh'] == 1 for x in GM), none_high=sum(x['nh'] == 0 for x in GM), LL=sum(x['nl'] == 2 for x in GM)))
GR = dict(HH=lambda x: x['nh'] == 2, LL=lambda x: x['nl'] == 2, RTOP=lambda x: x.get('rtop') == 1)
LEGS = list(GM[0]['legs'].keys())
tab = {}
for lg_ in LEGS:
    tab[lg_] = {}
    for gn, gf in GR.items():
        row = {}
        for span, sf in (('s2021', lambda x: x['s'] == 2021), ('s2022_24', lambda x: 2022 <= x['s'] <= 2024), ('s2025_26', lambda x: x['s'] >= 2025), ('all', lambda x: x['s'] >= 2021)):
            ing = [x for x in GM if sf(x) and gf(x) and (gn != 'RTOP' or x.get('rtop') is not None)]
            out = [x for x in GM if sf(x) and not gf(x) and (gn != 'RTOP' or x.get('rtop') is not None)]
            if not ing or not out:
                row[span] = dict(n=len(ing)); continue
            pi, po = np.mean([x['legs'][lg_] for x in ing]), np.mean([x['legs'][lg_] for x in out])
            pq = (pi * len(ing) + po * len(out)) / (len(ing) + len(out))     # pooled variance (unpooled breaks at 100%)
            se = math.sqrt(pq * (1 - pq) * (1 / len(ing) + 1 / len(out)))
            row[span] = dict(n=len(ing), hit=round(100 * float(pi), 1), rest_n=len(out), rest_hit=round(100 * float(po), 1), diff=round(100 * float(pi - po), 1),
                             se=round(100 * se, 1), z=round(float((pi - po) / se), 2) if se > 0 else None)
        # walk-forward: expanding base rate vs shrunk group rate from earlier seasons, scored on 2022-2026
        d, cl = [], []
        for x in [x for x in GM if x['s'] >= 2022 and (gn != 'RTOP' or x.get('rtop') is not None)]:
            prev = [e for e in GM if e['s'] < x['s'] and (gn != 'RTOP' or e.get('rtop') is not None)]
            if len(prev) < 100:
                continue
            pb = float(np.mean([e['legs'][lg_] for e in prev]))
            pg_ = [e for e in prev if gf(e) == gf(x)]
            p1 = (sum(e['legs'][lg_] for e in pg_) + 50 * pb) / (len(pg_) + 50)
            y = float(x['legs'][lg_]); d.append((p1 - y) ** 2 - (pb - y) ** 2); cl.append(x['t'])
        row['wf_brier_delta_2022_26'] = zstat(d, cl)
        row['by_season'] = {str(S): [sum(1 for x in GM if x['s'] == S and gf(x) and (gn != 'RTOP' or x.get('rtop') is not None)),
                                     sum(1 for x in GM if x['s'] == S and gf(x) and (gn != 'RTOP' or x.get('rtop') is not None) and x['legs'][lg_])] for S in range(2021, 2027)}
        tab[lg_][gn] = row
BO['table'] = tab
RES['boosters'] = BO

# ------------------------------------------------------------------ 5. Week 16 Kalshi QB rushing quotes (pre-game capture, no results)
Q = [json.loads(l) for l in open(R + 'CLA-132_scripts/kx16_qb_scored.jsonl')]
KX = dict(quotes=len(Q), players=len(set(q['pl'] for q in Q)))
no = [dict(q, no_ask=1 - q['yb'], no_mid=1 - q['mid'], w=q['ya'] - q['yb'], p_no=1 - q['p0']) for q in Q if q.get('yb') is not None and q.get('ya') is not None]
for lo, hi in ((0.85, 0.90), (0.90, 0.95), (0.95, 1.0)):
    s = [x for x in no if lo <= x['no_ask'] < hi]
    if s:
        KX['no_ask_%.2f_%.2f' % (lo, hi)] = dict(n=len(s), rungs=dict(collections.Counter(x['k'] for x in s)), mean_no_ask=round(float(np.mean([x['no_ask'] for x in s])), 4),
                                                 mean_no_mid=round(float(np.mean([x['no_mid'] for x in s])), 4), mean_width=round(float(np.mean([x['w'] for x in s])), 4),
                                                 mean_ladder_no=round(float(np.mean([x['p_no'] for x in s])), 4),
                                                 mean_mult=round(float(np.mean([1 / x['no_ask'] for x in s])), 4),
                                                 ladder_over_ask=round(float(np.mean([x['p_no'] / x['no_ask'] for x in s])), 4))
yes = [q for q in Q if q.get('ya') is not None and q['ya'] >= 0.85]
KX['yes_ask_ge_85'] = dict(n=len(yes), max_yes_mid=max(q['mid'] for q in Q), max_yes_ask=max(q['ya'] for q in Q if q.get('ya') is not None))
RES['kalshi_w16'] = KX

json.dump(RES, open(OUT + 'res_p02.json', 'w'), indent=1)
print(json.dumps({k: v for k, v in RES['man_2026'].items() if 'sbk_x_man' in k}))
for lg_, t in RES['boosters']['table'].items():
    for gn, row in t.items():
        print(lg_, gn, 'all', json.dumps(row['all']), 'wf', json.dumps(row['wf_brier_delta_2022_26']), 'season[n,hit]', json.dumps(row['by_season']),
              '| 2021', row['s2021'].get('z'), '| 22-24', row['s2022_24'].get('z'), '| 25-26', row['s2025_26'].get('z'))
