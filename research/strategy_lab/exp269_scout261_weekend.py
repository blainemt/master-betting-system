#!/usr/bin/env python3
"""Exp 269: Scout #261 CBB weekend totals. Spec exp269_SPEC_scout261_weekend.md (hash-locked). PAPER, read-only, no network.
  python3 exp269_scout261_weekend.py"""
import os, sys, json, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp253_scout252 as E3
X = E3.X; ROOT = E3.ROOT; B = 4000; SEED = 269; NC = [0]
rng = np.random.default_rng(SEED)
def ccount(): NC[0] += 1
def r2(x): return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 3)
def clus_boot(df, stat, cl, b=B):
    ids = df[cl].unique(); grp = {k: v.index.values for k, v in df.groupby(cl)}; out = []
    for _ in range(b):
        s = rng.choice(ids, len(ids)); ix = np.concatenate([grp[k] for k in s]); out.append(stat(df.loc[ix]))
    out = np.array([o for o in out if o is not None and not np.isnan(o)]); return [r2(np.percentile(out, 2.5)), r2(np.percentile(out, 97.5))]
def gap(d, col): w = d[d.wk == 1][col]; k = d[d.wk == 0][col]; return float(w.mean() - k.mean()) if len(w) and len(k) else np.nan
def ols_wk(d):
    Xm = pd.get_dummies(d[['hb', 'mon', 'season']].astype(str), drop_first=True).astype(float); Xm.insert(0, 'wk', d.wk.astype(float)); Xm.insert(0, 'c', 1.0)
    beta, *_ = np.linalg.lstsq(Xm.values, d.tr.values, rcond=None); return float(beta[1])
def partA():
    cl = pd.read_parquet(os.path.join(ROOT, 'data/cbb/closing_lines.parquet')).dropna(subset=['total', 'home_spread']).sort_values('priority').drop_duplicates('game_id')
    g = pd.read_parquet(os.path.join(ROOT, 'data/cbb/games.parquet')); g = g[g.final == True]
    d = g.merge(cl[['game_id', 'total']], on='game_id'); t = pd.to_datetime(d.start_utc, utc=True).dt.tz_convert('America/New_York')
    d['h'] = t.dt.hour + t.dt.minute / 60; d['dow'] = t.dt.dayofweek; d['date'] = t.dt.strftime('%Y-%m-%d'); d['mon'] = t.dt.month
    d['tr'] = d.home_score + d.away_score - d.total; d = d[d.h >= 9].copy()
    d['hb'] = pd.cut(d.h, [0, 14.99, 17.99, 19.49, 21.49, 24], labels=['<3pm', '3-6pm', '6-7:30pm', '7:30-9:30pm', '9:30pm+']).astype(str)
    d['wk'] = (d.dow >= 5).astype(int); d['u10'] = (d.tr < 10).astype(float); d = d.reset_index(drop=True)
    out = dict(n_games=len(d), seasons={})
    for s in sorted(d.season.unique()):
        x = d[d.season == s].reset_index(drop=True)
        r = dict(n=len(x), n_wknd=int(x.wk.sum()), dates=f"{x.date.min()}..{x.date.max()}", n_dates=x.date.nunique())
        r['raw_gap_pts'] = r2(gap(x, 'tr')); r['raw_CI_game'] = clus_boot(x, lambda z: gap(z, 'tr'), 'game_id', 1500); r['raw_CI_date'] = clus_boot(x, lambda z: gap(z, 'tr'), 'date', 1500); ccount()
        r['adj_gap_pts'] = r2(ols_wk(x)); r['adj_CI_date'] = clus_boot(x, ols_wk, 'date', 600); ccount()
        r['u10_gap_pp'] = r2(100 * gap(x, 'u10')); r['u10_CI_date'] = [r2(100 * v) for v in clus_boot(x, lambda z: gap(z, 'u10'), 'date', 1500)]; ccount()
        r['wknd_share_by_hourbin'] = {k: r2(v) for k, v in x.groupby('hb').wk.mean().items()}
        out['seasons'][str(s)] = r
    for nm, x in (('pooled_all', d), ('train_2024_2025', d[d.season <= 2025]), ('holdout_2026_2027', d[d.season >= 2026])):
        x = x.reset_index(drop=True)
        out[nm] = dict(n=len(x), raw_gap_pts=r2(gap(x, 'tr')), raw_CI_date=clus_boot(x, lambda z: gap(z, 'tr'), 'date', 1500), adj_gap_pts=r2(ols_wk(x)), adj_CI_date=clus_boot(x, ols_wk, 'date', 500),
                       u10_gap_pp=r2(100 * gap(x, 'u10')), u10_CI_date=[r2(100 * v) for v in clus_boot(x, lambda z: gap(z, 'u10'), 'date', 1500)]); NC[0] += 3
    # replicate scout's raw numbers for audit
    out['scout_replicate'] = {nm: dict(wknd=r2(x[x.wk == 1].tr.mean()), wkday=r2(x[x.wk == 0].tr.mean()), n_wknd=int(x.wk.sum()), n_wkday=int((x.wk == 0).sum()), u10_wknd=r2(100 * x[x.wk == 1].u10.mean()), u10_wkday=r2(100 * x[x.wk == 0].u10.mean()))
                              for nm, x in (('train <=2025', d[d.season <= 2025]), ('holdout 2026+', d[d.season >= 2026]))}
    return out
def legcell(S, label):
    ccount()
    if not S: return dict(label=label, n=0)
    v = [X.e_leg(x['y'], x['ask']) for x in S]; m, cg = X.boot_mean(v, [x['game'] for x in S])
    return dict(label=label, n=len(S), n_games=len({x['game'] for x in S}), n_days=len({x['legdate'] for x in S}), hit=r2(np.mean([x['y'] for x in S])), ask=r2(np.mean([x['ask'] for x in S])), e_c=X.pp(m), CI95_game=[X.pp(cg[0]), X.pp(cg[1])])
def dcell(A, Bs, label, f):
    ccount()
    if not A or not Bs: return dict(label=label, n=0)
    va = [f(x) for x in A]; vb = [f(x) for x in Bs]; ga = [x['game'] for x in A]; gb = [x['game'] for x in Bs]
    m, ci = X.boot_diff(va, ga, vb, gb)
    return dict(label=label, n_wknd=len(A), n_wkday=len(Bs), games_wknd=len(set(ga)), games_wkday=len(set(gb)), diff_c=X.pp(m), CI95_game=[X.pp(ci[0]), X.pp(ci[1])])
def partB():
    g = E3.games_df(); SR, nl = E3.slice_R('KXNCAAMBTOTAL-'); SRS = E3.slice_RS('KXNCAAMBTOTAL-'); excl = {x['game'] for x in SR} | {x['game'] for x in SRS}
    ST, uns = E3.slice_T(g, excl); SR2, drop = E3.slice_R2(g, excl); SR2 = [x for x in SR2 if x['legdate'] <= '2026-12-02']
    S = ST + SR2
    for x in S: x['wk'] = datetime.date.fromisoformat(x['legdate']).weekday() >= 5
    out = dict(n_T=len(ST), n_R2_dec1_2=len(SR2), T_unsettled_or_nogame=uns, legdates=sorted({x['legdate'] for x in S}), wknd_dates=sorted({x['legdate'] for x in S if x['wk']}))
    EE = lambda x: X.e_leg(x['y'], x['ask']); HA = lambda x: x['y'] - x['ask']
    for sn, sd in (('over', 'yes'), ('under', 'no')):
        W = [x for x in S if x['side'] == sd]; O = E3.opg(W)
        for vn, V in (('all', W), ('opg', O)):
            a = [x for x in V if x['wk']]; b = [x for x in V if not x['wk']]
            out[f'{sn}|{vn}'] = dict(wknd=legcell(a, f'{sn} {vn} wknd'), wkday=legcell(b, f'{sn} {vn} wkday'), diff_e=dcell(a, b, f'{sn} {vn} wknd-wkday e', EE), diff_hit_ask_pp=dcell(a, b, f'{sn} {vn} wknd-wkday hit-ask', HA))
    return out
if __name__ == '__main__':
    t0 = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    A = partA(); Bk = partB()
    pooled = A['pooled_all']; s27 = A['seasons'].get('2027', {})
    signs = {s: np.sign(v['adj_gap_pts']) for s, v in A['seasons'].items()}
    kill = []
    if pooled['adj_gap_pts'] < 0.2: kill.append(f"pooled adjusted gap {pooled['adj_gap_pts']} < +0.2 pts")
    if s27.get('adj_gap_pts') is not None and s27['adj_gap_pts'] <= 0: kill.append(f"season 2027 adjusted gap {s27['adj_gap_pts']} <= 0")
    u = Bk['under|opg']['diff_hit_ask_pp']; binding = min(u.get('games_wknd', 0), u.get('games_wkday', 0)) >= 150 if u.get('n_wknd') else False
    if binding and u['diff_c'] > -0.5: kill.append('Kalshi under-leg gap > -0.5pp')
    passed = pooled['adj_CI_date'][0] > 0 and s27.get('adj_gap_pts', 0) > 0 and len(set(signs.values())) == 1
    verdict = 'KILLED' if kill else ('PASS (shadow-worthy)' if passed else 'INCONCLUSIVE')
    res = dict(exp=269, run_at=t0, spec_sha=open(os.path.join(H, 'exp269_SHA256.txt')).read().split()[0], partA=A, partB=Bk, kill_reasons=kill, partB_binding=binding, verdict=verdict, m_cells=NC[0])
    json.dump(res, open(os.path.join(H, 'exp269_scout261_weekend_results.json'), 'w'), indent=1, default=float)
    print(json.dumps(dict(verdict=verdict, kill=kill, m=NC[0], pooled=pooled, train=A['train_2024_2025'], hold=A['holdout_2026_2027'], seasons={k: {kk: v[kk] for kk in ('n', 'n_wknd', 'raw_gap_pts', 'raw_CI_date', 'adj_gap_pts', 'adj_CI_date', 'u10_gap_pp', 'u10_CI_date')} for k, v in A['seasons'].items()}, scout=A['scout_replicate']), indent=1, default=float))
    print(json.dumps({k: v for k, v in Bk.items()}, indent=1, default=float))
