#!/usr/bin/env python3
"""CLA-898 p01 (research only, read-only on sources): rebuild the QB rushing panel from source CSVs and run
season-fold and weekly rolling-origin walk-forward ladders, a walk-forward recalibration layer, and the
scramble / defence-index add-ons on top of it.

Sources (csv only, no database):
  data/raw/nfl_week_2020..2025.csv, data/_guardian_backfill/2026-12-26/nfl/{nfl_week_2026,nfl_games}.csv,
  data/raw/nfl_v2/v3/pbp_teams.csv
Outputs (beside the report): CLA-898_scripts/panel.jsonl, res_p01.json
Holdout: games dated 2026-12-27 or later are dropped before any result is read.
"""
import json, math, collections
import numpy as np, pandas as pd

ROOT = '/workspace/master-betting/'
OUT = ROOT + 'research/claude_architect/reports/CLA-898_scripts/'
BF = ROOT + 'data/_guardian_backfill/2026-12-26/nfl/'
HOLD = '2026-12-27'
K = [10, 15, 20, 25, 30, 40, 50, 60]
RES = {}

# ---------------------------------------------------------------- games
g = pd.read_csv(BF + 'nfl_games.csv', dtype=str)
g = g[g.season.astype(int) >= 2020]
g = g[(g.gameday < HOLD) & g.home_score.notna() & (g.home_score != '')]
G = {}
for r in g.to_dict('records'):
    G[r['game_id']] = dict(s=int(r['season']), w=int(r['week']), t=int(r['season']) * 100 + int(r['week']),
                           day=r['gameday'], home=r['home_team'], away=r['away_team'],
                           hs=float(r['home_score']), as_=float(r['away_score']),
                           spread=float(r['spread_line']) if isinstance(r['spread_line'], str) and r['spread_line'] else None,
                           tot=float(r['total_line']) if isinstance(r['total_line'], str) and r['total_line'] else None,
                           hq=r['home_qb_id'], aq=r['away_qb_id'])
RES['games'] = dict(n=len(G), max_day=max(v['day'] for v in G.values()),
                    by_season=dict(collections.Counter(v['s'] for v in G.values())))

# ---------------------------------------------------------------- player weeks
cols = ['player_id', 'player_display_name', 'position', 'season', 'week', 'game_id', 'team', 'opponent_team',
        'attempts', 'sacks_suffered', 'carries', 'rushing_yards', 'passing_yards']
fr = [pd.read_csv(ROOT + 'data/raw/nfl_week_%d.csv' % y, usecols=cols) for y in range(2020, 2026)]
fr.append(pd.read_csv(BF + 'nfl_week_2026.csv', usecols=cols))
wk = pd.concat(fr, ignore_index=True)
wk = wk[wk.game_id.isin(G.keys())]
for c in ['attempts', 'sacks_suffered', 'carries', 'rushing_yards', 'passing_yards']:
    wk[c] = wk[c].fillna(0).astype(float)
tm = wk.groupby(['game_id', 'team'])[['attempts', 'sacks_suffered']].sum()
TATT = {k: (v['attempts'], v['sacks_suffered']) for k, v in tm.to_dict('index').items()}
pt = pd.read_csv(ROOT + 'data/raw/nfl_v2/v3/pbp_teams.csv')
TDB = {(r.game_id, r.posteam): float(r.qb_dropback) for r in pt.itertuples()}
OPP = {(r.game_id, r.posteam): r.defteam for r in pt.itertuples()}

QG = {}            # (game, pid) -> row
HIST = collections.defaultdict(list)
q = wk[(wk.attempts > 0) | (wk.sacks_suffered > 0) | ((wk.position == 'QB') & (wk.carries > 0))]
miss_db = 0
for r in q.itertuples():
    key = (r.game_id, r.team)
    tatt, tsk = TATT[key]
    tdb = TDB.get(key)
    if tdb is None:
        miss_db += 1
        continue
    raw = tdb - tatt - tsk
    sh = (r.attempts + r.sacks_suffered) / (tatt + tsk) if (tatt + tsk) > 0 else 0.0
    gg = G[r.game_id]
    row = dict(g=r.game_id, pid=r.player_id, nm=r.player_display_name, pos=r.position, tm=r.team,
               opp=r.opponent_team, s=gg['s'], w=gg['w'], t=gg['t'], att=r.attempts, sk=r.sacks_suffered,
               car=r.carries, ry=r.rushing_yards, py=r.passing_yards, sh=sh, raw=raw, scr=max(raw, 0.0) * sh,
               tdb=tdb, qual=(r.attempts + r.sacks_suffered) >= 10)
    QG[(r.game_id, r.player_id)] = row
    HIST[r.player_id].append(row)
for v in HIST.values():
    v.sort(key=lambda x: x['t'])
RES['qb_game_rows'] = dict(n=len(QG), missing_team_dropbacks=miss_db)


def asof(pid, t, s):
    win = [x for x in HIST.get(pid, []) if x['qual'] and x['t'] < t and x['s'] >= s - 1][-8:]
    if len(win) < 4:
        return None
    scr = sum(x['scr'] for x in win)
    db = sum(x['att'] + x['sk'] + x['scr'] for x in win)
    rys = sorted(x['ry'] for x in win)
    n = len(rys)
    md = rys[n // 2] if n % 2 else 0.5 * (rys[n // 2 - 1] + rys[n // 2])
    return dict(sr8=(scr + 5) / (db + 100), ry8=sum(rys) / n, rymd=md, car8=sum(x['car'] for x in win) / n,
                db8=db / n, nwin=n)


# ---------------------------------------------------------------- defence scramble index (twin, opponent adjusted)
DEFH = collections.defaultdict(list)
for gid, gg in G.items():
    for off, de, qb in ((gg['home'], gg['away'], gg['hq']), (gg['away'], gg['home'], gg['aq'])):
        tdb = TDB.get((gid, off))
        if tdb is None:
            continue
        tatt, tsk = TATT.get((gid, off), (0, 0))
        f = asof(qb, gg['t'], gg['s']) if isinstance(qb, str) else None
        sr = f['sr8'] if f else 0.0507
        DEFH[de].append(dict(t=gg['t'], s=gg['s'], allowed=max(tdb - tatt - tsk, 0.0), exp=tdb * sr, db=tdb))
for v in DEFH.values():
    v.sort(key=lambda x: x['t'])


def defidx(de, t, s):
    win = [x for x in DEFH.get(de, []) if x['t'] < t and x['s'] >= s - 1][-8:]
    if len(win) < 4:
        return None
    return (sum(x['allowed'] for x in win) + 10) / (sum(x['exp'] for x in win) + 10)


# ---------------------------------------------------------------- panel: official starters with 4+ prior games
P = []
drop = collections.Counter()
for gid, gg in G.items():
    for tmn, opp, qb in ((gg['home'], gg['away'], gg['hq']), (gg['away'], gg['home'], gg['aq'])):
        if not isinstance(qb, str):
            drop['no_starter_id'] += 1
            continue
        row = QG.get((gid, qb))
        if row is None:
            drop['starter_not_in_box'] += 1
            continue
        f = asof(qb, gg['t'], gg['s'])
        if f is None:
            drop['under_4_prior_games'] += 1
            continue
        oi = defidx(opp, gg['t'], gg['s'])
        home = tmn == gg['home']
        fav = None if gg['spread'] is None else (gg['spread'] if home else -gg['spread'])
        d = dict(g=gid, pid=qb, nm=row['nm'], tm=tmn, opp=opp, s=gg['s'], w=gg['w'], t=gg['t'], day=gg['day'],
                 ry=row['ry'], car=row['car'], att=row['att'], sk=row['sk'], sh=row['sh'], scr_twin=row['scr'],
                 part=int(not (row['att'] >= 10 and row['sh'] >= 0.75)), fav=fav, tot=gg['tot'], oadj8=oi, **f)
        d['zs'] = (d['sr8'] - 0.0507) / 0.0214
        d['zo'] = 0.0 if oi is None else (oi - 1) / 0.1765
        P.append(d)
P.sort(key=lambda x: (x['t'], x['g'], x['tm']))
RES['panel'] = dict(n=len(P), dropped=dict(drop), by_season=dict(collections.Counter(x['s'] for x in P)),
                    part=sum(x['part'] for x in P), mean_ry=float(np.mean([x['ry'] for x in P])),
                    sr8_mean=float(np.mean([x['sr8'] for x in P])), sr8_sd=float(np.std([x['sr8'] for x in P])),
                    oadj_mean=float(np.mean([x['oadj8'] for x in P if x['oadj8'] is not None])),
                    oadj_sd=float(np.std([x['oadj8'] for x in P if x['oadj8'] is not None])))

# persistence checks (defence index vs next-game allowance ratio; QB sr8 vs next-game rate)
xs, ys, xq, yq = [], [], [], []
for d in P:
    if d['part']:
        continue
    tdb = TDB.get((d['g'], d['tm']))
    real = QG[(d['g'], d['pid'])]['scr']
    if d['oadj8'] is not None and tdb:
        xs.append(d['oadj8']); ys.append((real + 0.5) / (tdb * d['sr8'] + 0.5))
    xq.append(d['sr8']); yq.append(real / max(d['att'] + d['sk'] + real, 1))
RES['persistence'] = dict(n_def=len(xs), r_def_index_vs_next_ratio=float(np.corrcoef(xs, ys)[0, 1]),
                          n_qb=len(xq), r_qb_sr8_vs_next_rate=float(np.corrcoef(xq, yq)[0, 1]))

# scramble buckets from earlier-season cuts
for S in sorted(set(x['s'] for x in P)):
    prev = np.array([x['sr8'] for x in P if x['s'] < S])
    cuts = None if len(prev) < 200 else [float(np.quantile(prev, v)) for v in (1 / 3, 2 / 3, 0.9)]
    for x in P:
        if x['s'] == S:
            x['sbk'] = 'nocut' if cuts is None else ('low' if x['sr8'] < cuts[0] else ('high' if x['sr8'] >= cuts[1] else 'mid'))
            x['top10'] = int(cuts is not None and x['sr8'] >= cuts[2])
    RES.setdefault('sbk_cuts', {})[str(S)] = cuts

# ---------------------------------------------------------------- rung rows
rows = []
for i, d in enumerate(P):
    for k in K:
        lr = math.log((k + 3) / (max(d['ry8'], 0) + 3)); lm = math.log((k + 3) / (max(d['rymd'], 0) + 3))
        c8 = math.log(1 + d['car8']) - 1.45; lk = math.log(k / 25)
        rows.append((i, k, d['t'], d['s'], 1.0, lr, lr * lr, lm, c8, lk, lr * lk, d['zs'], d['zo'], d['zs'] * d['zo'],
                     1.0 if d['ry'] >= k else 0.0))
A = np.array(rows)
IDX = A[:, 0].astype(int); KK = A[:, 1]; T = A[:, 2]; SS = A[:, 3]; Y = A[:, -1]
XB = A[:, 4:11]; X1 = A[:, 4:12]; X3 = A[:, 4:14]
ZS = A[:, 11]; ZO = A[:, 12]


def fit(X, y, off=None, ridge=1e-4, it=40):
    b = np.zeros(X.shape[1])
    o = 0.0 if off is None else off
    for _ in range(it):
        p = 1 / (1 + np.exp(-(X @ b + o)))
        Wt = p * (1 - p)
        grad = X.T @ (y - p) - ridge * b
        H = (X * Wt[:, None]).T @ X + ridge * np.eye(len(b))
        dlt = np.linalg.solve(H, grad)
        b += dlt
        if np.abs(dlt).max() < 1e-9:
            break
    return b


def pred(X, b, off=None):
    return 1 / (1 + np.exp(-(X @ b + (0.0 if off is None else off))))


N = len(Y)
PR = {k: np.full(N, np.nan) for k in ['p0s', 'p1s', 'p3s', 'p0w', 'p1w', 'p3w', 'c0', 'c1', 'c3']}
coef = {}
# season folds (CLA-132 protocol)
for S in range(2022, 2027):
    tr = SS < S; te = SS == S
    for nm, X in (('p0s', XB), ('p1s', X1), ('p3s', X3)):
        b = fit(X[tr], Y[tr]); PR[nm][te] = pred(X[te], b)
        coef['%s_%d' % (nm, S)] = [round(float(v), 4) for v in b]
# weekly rolling origin (new in pass 4): refit before every week from 2021 week 1
weeks = sorted(set(T[SS >= 2021]))
for t in weeks:
    tr = T < t; te = T == t
    if tr.sum() < 800:
        continue
    for nm, X in (('p0w', XB), ('p1w', X1), ('p3w', X3)):
        PR[nm][te] = pred(X[te], fit(X[tr], Y[tr]))


def lg(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


# walk-forward recalibration by rung group on earlier out-of-sample weekly predictions, with and without add-ons
GRP = np.where(KK <= 20, 0, np.where(KK <= 40, 1, 2))
L0 = lg(np.where(np.isnan(PR['p0w']), 0.5, PR['p0w']))
D = np.zeros((N, 6))
for gi in range(3):
    D[:, gi] = (GRP == gi); D[:, 3 + gi] = (GRP == gi) * L0
C0 = D; C1 = np.column_stack([D, ZS]); C3 = np.column_stack([D, ZS, ZO, ZS * ZO])
have = ~np.isnan(PR['p0w'])
cal_coef = {}
for t in sorted(set(T[SS >= 2022])):
    tr = have & (T < t); te = T == t
    if tr.sum() < 1500:
        continue
    for nm, X in (('c0', C0), ('c1', C1), ('c3', C3)):
        b = fit(X[tr], Y[tr]); PR[nm][te] = pred(X[te], b)
        if t in (202201, 202401, 202616):
            cal_coef['%s_%d' % (nm, t)] = [round(float(v), 4) for v in b]
RES['coef_season_fold'] = coef
RES['coef_recal'] = cal_coef

CL = (T).astype(int)   # cluster = season-week


def clus_se(d, cl):
    m = d.mean(); n = len(d)
    df = pd.DataFrame(dict(d=d - m, c=cl)).groupby('c').d.sum()
    return float(m), float(np.sqrt((df ** 2).sum()) / n)


def metrics(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    br = float(np.mean((p - y) ** 2)); ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    bins = np.minimum((p * 10).astype(int), 9); ece = 0.0
    for b in range(10):
        m = bins == b
        if m.any():
            ece += m.mean() * abs(p[m].mean() - y[m].mean())
    return dict(n=int(len(y)), brier=round(br, 5), logloss=round(ll, 5), ece=round(float(ece), 5),
                mean_p=round(float(p.mean()), 4), hit=round(float(y.mean()), 4))


ev = (SS >= 2022) & ~np.isnan(PR['c0']) & ~np.isnan(PR['p0s'])
RES['eval_rows'] = int(ev.sum())
RES['metrics_all'] = {k: metrics(PR[k][ev], Y[ev]) for k in PR}
RES['metrics_by_season'] = {str(S): {k: metrics(PR[k][ev & (SS == S)], Y[ev & (SS == S)]) for k in ('p0s', 'p3s', 'p0w', 'p3w', 'c0', 'c1', 'c3')}
                            for S in range(2022, 2027)}
pairs = [('p1s', 'p0s'), ('p3s', 'p0s'), ('p0w', 'p0s'), ('p1w', 'p0w'), ('p3w', 'p0w'), ('c0', 'p0w'), ('c1', 'c0'), ('c3', 'c0')]
RES['brier_diffs'] = {}
for a, b in pairs:
    d = (PR[a][ev] - Y[ev]) ** 2 - (PR[b][ev] - Y[ev]) ** 2
    m, se = clus_se(d, CL[ev])
    RES['brier_diffs']['%s_minus_%s' % (a, b)] = dict(diff=round(m, 6), se=round(se, 6), t=round(m / se, 2) if se > 0 else None)
# by rung calibration for p0s, p0w, c0
RES['by_rung'] = {}
for k in K:
    m = ev & (KK == k)
    RES['by_rung'][str(k)] = dict(n=int(m.sum()), hit=round(float(Y[m].mean()), 4),
                                  **{c: round(float(PR[c][m].mean()), 4) for c in ('p0s', 'p0w', 'c0', 'c3')})

# ---------------------------------------------------------------- leg panels
byq = collections.defaultdict(list)
for j in range(N):
    byq[IDX[j]].append(j)


def legs(pcol, kind, thr):
    out = []
    for i, js in byq.items():
        d = P[i]
        if d['s'] < 2022 or np.isnan(PR[pcol][js[0]]) or np.isnan(PR['c0'][js[0]]):
            continue
        if kind == 'floor':
            c = [j for j in js if PR[pcol][j] >= thr]
            if not c:
                continue
            j = max(c, key=lambda z: KK[z]); p = PR[pcol][j]; y = Y[j]
        else:
            c = [j for j in js if 1 - PR[pcol][j] >= thr]
            if not c:
                continue
            j = min(c, key=lambda z: KK[z]); p = 1 - PR[pcol][j]; y = 1 - Y[j]
        out.append(dict(i=i, j=j, k=int(KK[j]), p=float(p), y=float(y), t=d['t'], s=d['s'], sbk=d['sbk'], top10=d['top10'],
                        zo=d['zo'], zs=d['zs'], part=d['part'], oi=d['oadj8']))
    return out


def cell(L):
    if not L:
        return dict(n=0)
    y = np.array([x['y'] for x in L]); p = np.array([x['p'] for x in L]); cl = np.array([x['t'] for x in L])
    m, se = clus_se(y - p, cl)
    return dict(n=len(L), hit=round(100 * float(y.mean()), 1), mp=round(100 * float(p.mean()), 1), gap=round(100 * m, 1),
                se=round(100 * se, 1), z=round(m / se, 2) if se > 0 else None, brier=round(float(np.mean((p - y) ** 2)), 4))


def dcat(x):
    return 'noidx' if x['oi'] is None else ('leaky' if x['zo'] >= 0.43 else ('stingy' if x['zo'] <= -0.43 else 'mid'))


LEG = {}
for kind in ('floor', 'ceil'):
    for thr in (0.85, 0.90, 0.95):
        for pcol in ('p0s', 'p0w', 'c0', 'c3'):
            L = legs(pcol, kind, thr)
            key = '%s|%.2f|%s' % (kind, thr, pcol)
            LEG[key] = dict(all=cell(L))
            if thr == 0.90:
                LEG[key]['by_sbk'] = {b: cell([x for x in L if x['sbk'] == b]) for b in ('low', 'mid', 'high')}
                LEG[key]['top10'] = cell([x for x in L if x['top10']])
                LEG[key]['by_def'] = {b: cell([x for x in L if dcat(x) == b]) for b in ('leaky', 'mid', 'stingy', 'noidx')}
                LEG[key]['high_x_leaky'] = cell([x for x in L if x['sbk'] == 'high' and dcat(x) == 'leaky'])
                LEG[key]['high_x_stingy'] = cell([x for x in L if x['sbk'] == 'high' and dcat(x) == 'stingy'])
                LEG[key]['low_x_leaky'] = cell([x for x in L if x['sbk'] == 'low' and dcat(x) == 'leaky'])
                LEG[key]['low_x_stingy'] = cell([x for x in L if x['sbk'] == 'low' and dcat(x) == 'stingy'])
                LEG[key]['by_season'] = {str(S): cell([x for x in L if x['s'] == S]) for S in range(2022, 2027)}
                LEG[key]['part'] = cell([x for x in L if x['part']])
                LEG[key]['by_k'] = {str(k): cell([x for x in L if x['k'] == k]) for k in K}
                if kind == 'ceil':
                    LEG[key]['k_lt50'] = cell([x for x in L if x['k'] < 50]); LEG[key]['k_ge50'] = cell([x for x in L if x['k'] >= 50])
RES['legs'] = LEG
# selection change: recalibrated base (c0) vs base + scramble x defence add-on (c3)
SEL = {}
for kind in ('floor', 'ceil'):
    a = {(x['i'], x['k']): x for x in legs('c0', kind, 0.90)}; b = {(x['i'], x['k']): x for x in legs('c3', kind, 0.90)}
    SEL[kind] = dict(kept=cell([a[k] for k in a if k in b]), dropped_by_addon=cell([a[k] for k in a if k not in b]),
                     added_by_addon=cell([b[k] for k in b if k not in a]))
RES['selection_change_c0_vs_c3'] = SEL
# right tail
RT = {}
for pcol in ('p0s', 'p0w', 'c0', 'c3'):
    m = ev & (KK >= 40) & (PR[pcol] >= 0.05)
    L = [dict(y=float(Y[j]), p=float(PR[pcol][j]), t=int(T[j]), sbk=P[IDX[j]]['sbk'], top10=P[IDX[j]]['top10'],
              zo=P[IDX[j]]['zo'], oi=P[IDX[j]]['oadj8']) for j in np.where(m)[0]]
    RT[pcol] = dict(all=cell(L), top10=cell([x for x in L if x['top10']]), high=cell([x for x in L if x['sbk'] == 'high']),
                    high_x_leaky=cell([x for x in L if x['sbk'] == 'high' and dcat(x) == 'leaky']),
                    high_x_stingy=cell([x for x in L if x['sbk'] == 'high' and dcat(x) == 'stingy']))
RES['right_tail'] = RT

# reproduction check against the surviving CLA-132 2026 ladder rows
ref = {}
for l in open(ROOT + 'research/claude_architect/reports/CLA-596_scripts/rung2026.jsonl'):
    d = json.loads(l)
    ref[(d['g'], d['pid'], d['k'])] = (d['p'], d['y'], d['zs'], d['zo'], d['ry8'])
a, b, dz, dzo, dry, ymm = [], [], [], [], [], 0
for j in range(N):
    d = P[IDX[j]]
    r = ref.get((d['g'], d['pid'], int(KK[j])))
    if r is None or np.isnan(PR['p0s'][j]):
        continue
    a.append(PR['p0s'][j]); b.append(r[0]); dz.append(abs(d['zs'] - r[2])); dzo.append(abs(d['zo'] - r[3])); dry.append(abs(d['ry8'] - r[4]))
    ymm += int(Y[j] != r[1])
RES['repro_vs_cla132_2026'] = dict(n=len(a), ref_rows=len(ref), corr_p=round(float(np.corrcoef(a, b)[0, 1]), 4),
                                   mean_abs_dp=round(float(np.mean(np.abs(np.array(a) - np.array(b)))), 4),
                                   mean_abs_dzs=round(float(np.mean(dz)), 4), mean_abs_dzo=round(float(np.mean(dzo)), 4),
                                   mean_abs_dry8=round(float(np.mean(dry)), 4), y_mismatch=ymm)

# save
with open(OUT + 'panel.jsonl', 'w') as f:
    for i, d in enumerate(P):
        js = byq[i]
        o = dict(d)
        for c in ('p0s', 'p3s', 'p0w', 'p3w', 'c0', 'c1', 'c3'):
            o[c] = [None if np.isnan(PR[c][j]) else round(float(PR[c][j]), 5) for j in js]
        f.write(json.dumps(o) + '\n')
json.dump(RES, open(OUT + 'res_p01.json', 'w'), indent=1)
for k in ('games', 'qb_game_rows', 'panel', 'persistence', 'sbk_cuts', 'eval_rows', 'metrics_all', 'brier_diffs', 'by_rung',
          'repro_vs_cla132_2026', 'selection_change_c0_vs_c3', 'right_tail', 'coef_recal'):
    print(k, json.dumps(RES[k]))
print('metrics_by_season', json.dumps(RES['metrics_by_season']))
for k, v in LEG.items():
    print(k, json.dumps(v))
