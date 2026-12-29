#!/usr/bin/env python3
"""CLA-190 test 1b (NBA): per-stat half-lives on twelve box stats, the rate/minutes two-speed split, a twin of the
production 3-game EWM feature (engine/matchup_feed.py HALFLIFE = 3.0), and common-rung floor/ceiling calibration."""
import json, glob, re, math
import numpy as np, pandas as pd
from scipy.stats import nbinom, poisson
B = '/workspace/master-betting/'
OUT = B + 'research/claude_architect/reports/CLA-190_scripts/'
def nk(s): return re.sub('[^a-z]', '', s.lower())
rows = []
for f in sorted(glob.glob(B + 'data/raw/nba_v2/summary/4019*.json')):
    try: j = json.load(open(f))
    except Exception: continue
    comp = j['header']['competitions'][0]
    if not comp['status']['type'].get('completed'): continue
    gid = j['header']['id']; dte = comp['date']
    for tb in j.get('boxscore', {}).get('players', []):
        tm = tb['team'].get('abbreviation')
        for stt in tb.get('statistics', [])[:1]:
            keys = stt.get('keys', [])
            for a in stt.get('athletes', []):
                st = a.get('stats') or []
                if a.get('didNotPlay') or len(st) != len(keys): continue
                d = dict(zip(keys, st))
                try:
                    mn = float(d['minutes'])
                    fg = d['fieldGoalsMade-fieldGoalsAttempted'].split('-'); tp = d['threePointFieldGoalsMade-threePointFieldGoalsAttempted'].split('-'); ft = d['freeThrowsMade-freeThrowsAttempted'].split('-')
                    rows.append({'g': gid, 'dte': dte, 'tm': tm, 'k': nk(a['athlete']['displayName']), 'min': mn, 'pts': float(d['points']), 'reb': float(d['rebounds']), 'ast': float(d['assists']),
                                 'tpm': float(tp[0]), 'tpa': float(tp[1]), 'fga': float(fg[1]), 'fta': float(ft[1]), 'stl': float(d['steals']), 'blk': float(d['blocks']), 'tov': float(d['turnovers']),
                                 'oreb': float(d['offensiveRebounds']), 'dreb': float(d['defensiveRebounds'])})
                except Exception: continue
box = pd.DataFrame(rows)
box = box[box['min'] > 0].sort_values(['dte', 'g']).reset_index(drop=True); box['d'] = box['dte'].str[:10]
STATS = ['pts', 'reb', 'ast', 'tpm', 'stl', 'blk', 'tov', 'fga', 'tpa', 'fta', 'oreb', 'dreb']
H = [1, 2, 3, 5, 8, 12, 20, 40, 80]
lg = dict((s, box[s].sum() / box['min'].sum()) for s in STATS)
PM = 60.0
A3 = 1 - math.exp(math.log(0.5) / 3.0)
out = []
for k, g in box.groupby('k', sort=False):
    g = g.sort_values('dte'); mins = g['min'].values; n = len(g)
    st = dict((s, g[s].values) for s in STATS); gid = g['g'].values; dd = g['d'].values
    ew = dict((s, None) for s in STATS)
    for i in range(n):
        rec = {'k': k, 'g': gid[i], 'd': dd[i], 'np': i, 'min': mins[i]}
        for s in STATS: rec[s] = st[s][i]
        if i >= 1:
            ago = np.arange(i, 0, -1).astype(float)
            for h in H:
                w = 0.5 ** ((ago - 1) / h); wm = (w * mins[:i]).sum()
                rec['m_%d' % h] = float(wm / w.sum())
                for s in STATS: rec['%s_%d' % (s, h)] = float(((w * st[s][:i]).sum() + PM * lg[s]) / (wm + PM))
            for s in STATS: rec['%s_e3' % s] = ew[s]
            pr = dict((s, st[s][:i]) for s in ['pts', 'reb', 'ast', 'tpm'])
            for s in pr:
                rec['%s_q10' % s] = float(np.quantile(pr[s], 0.10, method='lower')); rec['%s_q90' % s] = float(np.quantile(pr[s], 0.90, method='higher'))
        for s in STATS: ew[s] = st[s][i] if ew[s] is None else (1 - A3) * ew[s] + A3 * st[s][i]
        out.append(rec)
F = pd.DataFrame(out)
E = F[F['np'] >= 8].copy().reset_index(drop=True)
print('player-games', len(F), 'eval rows (>=8 prior games)', len(E), E['d'].min(), E['d'].max())
def pdev(y, mu):
    mu = np.maximum(mu, 1e-6)
    return 2 * (np.where(y > 0, y * np.log(np.maximum(y, 1e-12) / mu), 0) - (y - mu))
dev = {}
for s in STATS:
    for hr in H:
        for hm in H: dev[(s, hr, hm)] = pdev(E[s].values, E['%s_%d' % (s, hr)].values * E['m_%d' % hm].values)
    dev[(s, 'e3')] = pdev(E[s].values, np.maximum(E['%s_e3' % s].values, 0.02))
res = {'n_eval': int(len(E)), 'full_sample': {}}
for s in STATS:
    br = min(H, key=lambda h: dev[(s, h, 2)].mean()); bm = min(H, key=lambda h: dev[(s, 80, h)].mean())
    res['full_sample'][s] = {'best_rate_h_at_min2': br, 'best_min_h_at_rate80': bm, 'dev_by_rate_h_at_min2': dict((str(h), round(float(dev[(s, h, 2)].mean()), 4)) for h in H),
                             'dev_e3_prod_twin': round(float(dev[(s, 'e3')].mean()), 4), 'dev_best': round(float(min(dev[(s, a, b)].mean() for a in H for b in H)), 4)}
    print(s, json.dumps(res['full_sample'][s]))
mm = dict((h, float(np.abs(E['min'].values - E['m_%d' % h].values).mean())) for h in H)
res['minutes_mae'] = dict((str(h), round(v, 3)) for h, v in mm.items()); print('minutes MAE', res['minutes_mae'])
E['wk'] = pd.to_datetime(E['d']).dt.strftime('%G-%V'); weeks = sorted(E['wk'].unique()); wkv = E['wk'].values
acc = dict((s, dict((m, []) for m in ['ps', 'split', 'single', 'e3', 'wk'])) for s in STATS)
picks = []
sel = {}
for wi, w in enumerate(weeks):
    if wi < 2: continue
    tr = wkv < w; te = wkv == w
    if tr.sum() < 300: continue
    single = min(H, key=lambda h: sum(dev[(s, h, h)][tr].mean() / dev[(s, 12, 12)][tr].mean() for s in STATS))
    split = min(((a, b) for a in H for b in H), key=lambda t: sum(dev[(s, t[0], t[1])][tr].mean() / dev[(s, 12, 12)][tr].mean() for s in STATS))
    pk = {'wk': w, 'single': single, 'split': list(split)}
    for s in STATS:
        b = min(((a, c) for a in H for c in H), key=lambda t: dev[(s, t[0], t[1])][tr].mean()); pk[s] = list(b)
        acc[s]['ps'].append(dev[(s,) + b][te]); acc[s]['split'].append(dev[(s,) + split][te]); acc[s]['single'].append(dev[(s, single, single)][te]); acc[s]['e3'].append(dev[(s, 'e3')][te]); acc[s]['wk'].append(np.full(int(te.sum()), wi))
    picks.append(pk); sel[w] = pk
res['picks'] = picks; res['wf'] = {}
print('picks first', json.dumps(picks[0])); print('picks last', json.dumps(picks[-1]))
def cse(d, cl_id):
    cl = pd.Series(d).groupby(cl_id).sum().values; C = len(cl)
    return math.sqrt(C / (C - 1.0) * (cl ** 2).sum()) / len(d), int((cl < 0).sum()), C
for s in STATS:
    a = dict((k, np.concatenate(v)) for k, v in acc[s].items())
    r = {'n': int(len(a['ps'])), 'dev_per_stat': round(float(a['ps'].mean()), 4), 'dev_split_global': round(float(a['split'].mean()), 4), 'dev_single_global': round(float(a['single'].mean()), 4), 'dev_e3_prod_twin': round(float(a['e3'].mean()), 4)}
    for nm, x, y in [('ps_vs_split', a['ps'], a['split']), ('split_vs_single', a['split'], a['single']), ('split_vs_e3', a['split'], a['e3'])]:
        se, wb, C = cse(x - y, a['wk']); r[nm] = {'diff': round(float((x - y).mean()), 5), 'se_wk': round(se, 5), 'weeks_better': wb, 'weeks': C}
    res['wf'][s] = r; print('WF', s, json.dumps(r))
# ---------------- common-rung floor / ceiling calibration (identical events, different probability models)
def nbp_ge(t, mu, a):
    mu = np.maximum(mu, 1e-6)
    if a < 1e-4: return poisson.sf(t - 1, mu)
    n = 1.0 / a; return nbinom.sf(t - 1, n, n / (n + mu))
ev = []
for wi, w in enumerate(weeks):
    if w not in sel: continue
    pk = sel[w]; tr = E[wkv < w]; te = E[wkv == w]
    for s in ['pts', 'reb', 'ast', 'tpm']:
        mus = {'per_stat': ('%s_%d' % (s, pk[s][0]), 'm_%d' % pk[s][1]), 'split': ('%s_%d' % (s, pk['split'][0]), 'm_%d' % pk['split'][1]), 'single': ('%s_%d' % (s, pk['single']), 'm_%d' % pk['single'])}
        for nm in ['per_stat', 'split', 'single', 'e3']:
            if nm == 'e3': mtr = np.maximum(tr['%s_e3' % s].values, 0.02); mte = np.maximum(te['%s_e3' % s].values, 0.02)
            else: mtr = tr[mus[nm][0]].values * tr[mus[nm][1]].values; mte = te[mus[nm][0]].values * te[mus[nm][1]].values
            ytr = tr[s].values; a = max(0.0, float(((ytr - mtr) ** 2 - mtr).mean() / (mtr ** 2).mean()))
            tf = np.maximum(te['%s_q10' % s].values, 1.0); tc = te['%s_q90' % s].values + 1.0
            y = te[s].values
            pf = nbp_ge(tf, mte, a); pc = 1 - nbp_ge(tc, mte, a)
            ev.append(pd.DataFrame({'d': te['d'].values, 's': s, 'm': nm, 'kind': 'floor', 'p': pf, 'y': (y >= tf).astype(int)}))
            ev.append(pd.DataFrame({'d': te['d'].values, 's': s, 'm': nm, 'kind': 'ceiling', 'p': pc, 'y': (y < tc).astype(int)}))
EV = pd.concat(ev).reset_index(drop=True)
EV['b'] = (EV['p'] - EV['y']) ** 2
res['rungs'] = {}
for kind in ['floor', 'ceiling']:
    for nm in ['per_stat', 'split', 'single', 'e3']:
        x = EV[(EV['kind'] == kind) & (EV['m'] == nm)]
        hi = x[x['p'] >= 0.90]; vh = x[x['p'] >= 0.95]
        r = {'n': int(len(x)), 'base_hit': round(float(x['y'].mean()), 4), 'mean_p': round(float(x['p'].mean()), 4), 'brier': round(float(x['b'].mean()), 5),
             'n_p90': int(len(hi)), 'pred_p90': round(float(hi['p'].mean()), 4) if len(hi) else None, 'hit_p90': round(float(hi['y'].mean()), 4) if len(hi) else None,
             'n_p95': int(len(vh)), 'pred_p95': round(float(vh['p'].mean()), 4) if len(vh) else None, 'hit_p95': round(float(vh['y'].mean()), 4) if len(vh) else None}
        res['rungs'][kind + '|' + nm] = r; print(kind, nm, json.dumps(r))
    for a_, b_ in [('per_stat', 'split'), ('split', 'single'), ('split', 'e3')]:
        xa = EV[(EV['kind'] == kind) & (EV['m'] == a_)].reset_index(drop=True); xb = EV[(EV['kind'] == kind) & (EV['m'] == b_)].reset_index(drop=True)
        d = (xa['b'] - xb['b']).values; se, wb, C = cse(d, xa['d'].values)
        res['rungs'][kind + '|' + a_ + '_minus_' + b_] = {'brier_diff': round(float(d.mean()), 5), 'se_date': round(se, 5), 'dates_better': wb, 'dates': C}
        print(kind, a_, 'minus', b_, json.dumps(res['rungs'][kind + '|' + a_ + '_minus_' + b_]))
for s in ['pts', 'reb', 'ast', 'tpm']:
    for kind in ['floor', 'ceiling']:
        o = {}
        for nm in ['split', 'single', 'e3']:
            x = EV[(EV['kind'] == kind) & (EV['m'] == nm) & (EV['s'] == s)]; hi = x[x['p'] >= 0.90]
            o[nm] = {'brier': round(float(x['b'].mean()), 5), 'n_p90': int(len(hi)), 'pred_p90': round(float(hi['p'].mean()), 4) if len(hi) else None, 'hit_p90': round(float(hi['y'].mean()), 4) if len(hi) else None}
        res['rungs']['%s|%s' % (s, kind)] = o; print(s, kind, json.dumps(o))
json.dump(res, open(OUT + 'res_t1b_halflife_ext.json', 'w'), indent=1, default=str)
