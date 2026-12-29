"""V-237a NHL descriptive, per PREREG section 5. Paper only."""
import json, glob, sys
import numpy as np, pandas as pd
from scipy.stats import nbinom
import score_nba as S

def load():
    rows = []
    for f in sorted(glob.glob('/workspace/master-betting/data/raw/nhl_box/*.json')):
        j = json.load(open(f))
        if j.get('gameState') not in (None, 'OFF', 'FINAL'): pass
        for side, opp in (('awayTeam', 'homeTeam'), ('homeTeam', 'awayTeam')):
            ab = j[side]['abbrev']; ob = j[opp]['abbrev']
            for grp in ('forwards', 'defense'):
                for p in j['playerByGameStats'][side][grp]:
                    mm, ss = p['toi'].split(':')
                    if int(mm) * 60 + int(ss) <= 0: continue
                    rows.append(dict(gid=j['id'], date=j['gameDate'], pid=p['playerId'], team=ab, opp=ob, grp='D' if grp == 'defense' else 'F', sog=p['sog'], pts=p['points']))
    return pd.DataFrame(rows)

def prep():
    d = load().sort_values(['pid', 'date', 'gid']).reset_index(drop=True)
    day = d.groupby(['grp', 'date']).agg(n=('pid', 'size'), sog=('sog', 'sum'), pts=('pts', 'sum')).sort_index()
    out = {}
    for s in ('sog', 'pts'):
        cs = day.groupby(level=0)[['n', s]].cumsum()
        prev = cs.groupby(level=0).shift(1)
        out[s] = (prev[s] / prev['n'])
    g = d.groupby('pid'); d['nprior'] = g.cumcount()
    for s in ('sog', 'pts'):
        lg = pd.Series([out[s].get((a, b), np.nan) for a, b in zip(d.grp, d.date)], index=d.index)
        ps = g[s].transform(lambda x: x.shift(1).fillna(0).cumsum())
        d['mu_' + s] = (ps + 10 * lg) / (d.nprior + 10)
    d = d[(d.nprior >= 5) & d.mu_sog.notna()].copy()
    d['fold'] = np.where(d.date < '2026-11-15', 'TRAIN', 'TEST')
    return d

def legs(d):
    tr = d[d.fold == 'TRAIN']
    mu = tr.mu_sog.clip(lower=1e-3).values; x = tr.sog.values
    r = max(S.RGRID, key=lambda r: S.nb_ll(x, mu, r))
    ks = np.arange(1, 15)
    mu = d.mu_sog.clip(lower=1e-3).values
    P = S.nb_sf_ge(ks[None, :], mu[:, None], r)
    j = np.abs(P - 0.8).argmin(1); k = ks[j]; Pk = P[np.arange(len(d)), j]
    keep = (Pk >= .74) & (Pk <= .86)
    a = d.loc[keep, ['gid', 'pid', 'team', 'opp', 'fold', 'date']].copy()
    a['stat'] = 'sog'; a['P'] = Pk[keep]; a['y'] = (d.loc[keep, 'sog'].values >= k[keep]).astype(int)
    P0 = np.exp(-d.mu_pts.clip(lower=1e-3).values)
    keep = (P0 >= .74) & (P0 <= .86)
    b = d.loc[keep, ['gid', 'pid', 'team', 'opp', 'fold', 'date']].copy()
    b['stat'] = 'ptsno'; b['P'] = P0[keep]; b['y'] = (d.loc[keep, 'pts'].values == 0).astype(int)
    return pd.concat([a, b], ignore_index=True), r

if __name__ == '__main__':
    S.STATS = ['sog', 'ptsno']
    d = prep(); L, r = legs(d)
    delta_tr = {s: S.solve_delta(L[(L.fold == 'TRAIN') & (L.stat == s)].P.values, L[(L.fold == 'TRAIN') & (L.stat == s)].y.values) for s in S.STATS}
    delta_te = {s: S.solve_delta(L[(L.fold == 'TEST') & (L.stat == s)].P.values, L[(L.fold == 'TEST') & (L.stat == s)].y.values) for s in S.STATS}
    Ltr = S.apply_delta(L[L.fold == 'TRAIN'].copy(), delta_tr)
    Lte = S.apply_delta(L[L.fold == 'TEST'].copy(), delta_te)
    Lte_pred = S.apply_delta(L[L.fold == 'TEST'].copy(), delta_tr)
    rng = np.random.default_rng(S.SEED)
    tabs, stats, Ws = S.rho_tables(Ltr, Lte, rng, 'nhl')
    meta = dict(r_sog=r, legs={f: int((L.fold == f).sum()) for f in ('TRAIN', 'TEST')}, games={f: int(L[L.fold == f].gid.nunique()) for f in ('TRAIN', 'TEST')},
                hit={f'{f} {s}': dict(n=int(((L.fold == f) & (L.stat == s)).sum()), hit=float(L[(L.fold == f) & (L.stat == s)].y.mean()), meanP=float(L[(L.fold == f) & (L.stat == s)].P.mean())) for f in ('TRAIN', 'TEST') for s in S.STATS},
                legs_per_game={f: float(L[L.fold == f].groupby('gid').size().mean()) for f in ('TRAIN', 'TEST')})
    out = dict(meta=meta, rho={nm: {t: {k: v for k, v in e.items() if k != 'boot'} for t, e in tabs[nm].items() if t != '_detail'} for nm in tabs},
               rho_detail={nm: {c: {k: v for k, v in e.items() if k != 'boot'} for c, e in tabs[nm]['_detail'].items()} for nm in tabs})
    print({nm:{t:(e['rho'],e['npairs']) for t,e in tabs[nm].items() if t!='_detail'} for nm in tabs}); print(meta)
    rho_lit = {t: (tabs['TRAIN'][t]['rho_lit'] if np.isfinite(tabs['TRAIN'][t]['rho_lit']) else 0.0) for t in S.TYPES}
    rho_typed = {t: (tabs['TRAIN'][t]['rho'] if np.isfinite(tabs['TRAIN'][t]['rho']) else 0.0) for t in S.TYPES}
    out['rho_typed_used'] = rho_typed
    sets = S.sets_score(Lte_pred, rho_typed, {t: 0.0 for t in S.TYPES}, S.SEED, rho_lit=rho_lit)
    out['sets'] = S.set_summaries(sets, (stats['TEST'][1], Ws['TEST']), Ws['TEST'])
    json.dump(out, open(S.OUT + 'results_nhl.json', 'w'), indent=1, default=float)
    print(json.dumps(meta, indent=1))
