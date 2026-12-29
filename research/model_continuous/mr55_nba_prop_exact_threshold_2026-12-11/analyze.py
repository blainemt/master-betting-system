"""MR-55 analysis: exact-threshold gaps, PIT, variants. Reads /tmp/mr55/*.npz (built by d1_build.py, d2_build.py). Writes results.json."""
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import varlib as V
SEED = 20261211; B = 2000
STATS = ['points', 'rebounds', 'assists', 'threes']; LABEL = {'points': 'PTS', 'rebounds': 'REB', 'assists': 'AST', 'threes': '3PT'}
LOW = {'rebounds': 2, 'assists': 2, 'points': 5}
VARS = ['V1', 'V2', 'V3', 'V4', 'V5', 'V6']

def norm_pmf(P):
    P = np.asarray(P, np.float64); return P/np.maximum(P.sum(1, keepdims=True), 1e-300)

def boot_ratio(cid, G, num, den=None, seed=SEED):
    """cluster bootstrap CI of sum(num)/sum(den) (den None -> mean over events via counts)."""
    n = np.bincount(cid, weights=num, minlength=G)
    d = np.bincount(cid, weights=den if den is not None else np.ones(len(cid)), minlength=G)
    rng = np.random.default_rng(seed); idx = rng.integers(0, G, size=(B, G))
    ns = n[idx].sum(1); ds = d[idx].sum(1)
    r = ns/np.maximum(ds, 1e-12)
    est = n.sum()/max(d.sum(), 1e-12)
    return float(est), [float(np.quantile(r, .025)), float(np.quantile(r, .975))], r

def pval(r):
    return float(max(2*min((r <= 0).mean(), (r >= 0).mean()), 1/B))

def events(pmfs, y, X):
    """pmfs: dict variant -> normalized pmf matrix; returns per-row arrays for threshold X: ge prob per variant, eq prob V0, outcome."""
    yy = np.asarray(y)
    out = {}
    for v, P in pmfs.items(): out[v] = P[:, X:].sum(1)
    out['pmfX'] = pmfs['V0'][:, X]
    out['ge'] = (yy >= X).astype(float); out['eq'] = (yy == X).astype(float)
    return out

def ll(p, o):
    p = np.clip(p, 1e-6, 1-1e-6); return -(o*np.log(p) + (1-o)*np.log1p(-p))

def build_events(stat, pmfs, y, cid, extra=None):
    """Long event table over ladder thresholds."""
    L = {k: [] for k in ['row', 'X', 'ge', 'eq', 'pmfX'] + list(pmfs)}
    N = len(y)
    for X in V.LADDER[stat]:
        e = events(pmfs, y, X)
        for k in e: L[k].append(e[k])
        L['row'].append(np.arange(N)); L['X'].append(np.full(N, X))
    return {k: np.concatenate(v) for k, v in L.items()}

def sets_of(ev, stat, minutes_role=None, hi=.8):
    p0 = ev['V0']
    S = {'S1': np.ones(len(p0), bool), 'S2': (1-p0) >= hi, 'S2_90': (1-p0) >= .9, 'S3': p0 >= hi}
    if stat in LOW and minutes_role is not None:
        S['S4'] = (ev['X'] == LOW[stat]) & (p0 >= hi) & minutes_role[ev['row']]
    return S

def gaps(ev, cid_rows, G, mask):
    c = cid_rows[ev['row'][mask]]
    out = {'n_events': int(mask.sum())}
    if mask.sum() == 0: return out
    eqg = boot_ratio(c, G, ev['eq'][mask]-ev['pmfX'][mask])
    tlg = boot_ratio(c, G, ev['ge'][mask]-ev['V0'][mask])
    out['exact'] = dict(obs=float(ev['eq'][mask].mean()), model=float(ev['pmfX'][mask].mean()), gap=eqg[0], ci=eqg[1])
    out['tail'] = dict(obs=float(ev['ge'][mask].mean()), model=float(ev['V0'][mask].mean()), gap=tlg[0], ci=tlg[1])
    # share of tail events (Y>=X) that sit exactly at X: observed vs model expectation
    obs_share = ev['eq'][mask].sum()/max(ev['ge'][mask].sum(), 1); exp_share = ev['pmfX'][mask].sum()/max(ev['V0'][mask].sum(), 1e-12)
    # bootstrap the difference of ratios
    n1 = np.bincount(c, weights=ev['eq'][mask], minlength=G); d1 = np.bincount(c, weights=ev['ge'][mask], minlength=G)
    n2 = np.bincount(c, weights=ev['pmfX'][mask], minlength=G); d2 = np.bincount(c, weights=ev['V0'][mask], minlength=G)
    rng = np.random.default_rng(SEED); idx = rng.integers(0, G, size=(B, G))
    diff = n1[idx].sum(1)/np.maximum(d1[idx].sum(1), 1) - n2[idx].sum(1)/np.maximum(d2[idx].sum(1), 1e-12)
    out['miss_share_exact'] = dict(observed=float(obs_share), model_expected=float(exp_share), diff=float(obs_share-exp_share), ci=[float(np.quantile(diff, .025)), float(np.quantile(diff, .975))], n_tail_events=int(ev['ge'][mask].sum()))
    return out

def delta_ll(ev, cid_rows, G, mask, v):
    c = cid_rows[ev['row'][mask]]
    d = ll(ev['V0'][mask], ev['ge'][mask]) - ll(ev[v][mask], ev['ge'][mask])
    est, ci, r = boot_ratio(c, G, d)
    return dict(d=est, ci=ci, p=pval(r), n=int(mask.sum()), ll0=float(ll(ev['V0'][mask], ev['ge'][mask]).mean()), llv=float(ll(ev[v][mask], ev['ge'][mask]).mean()))

def pit(P, y, rng):
    P = norm_pmf(P); yy = np.minimum(np.asarray(y).astype(int), P.shape[1]-1)
    cdf = np.cumsum(P, 1); lo = np.where(yy > 0, cdf[np.arange(len(yy)), np.maximum(yy-1, 0)], 0.)
    u = lo + rng.random(len(yy))*P[np.arange(len(yy)), yy]
    return u

def pit_summary(u, cid, G):
    h = np.histogram(u, bins=10, range=(0, 1))[0]/len(u)
    top = boot_ratio(cid, G, (u >= .9).astype(float))
    bot = boot_ratio(cid, G, (u < .1).astype(float))
    return dict(shares=[round(float(x), 4) for x in h], top_decile=dict(share=top[0], ci=top[1]), bottom_decile=dict(share=bot[0], ci=bot[1]), n=int(len(u)))

def load_d1(stat):
    z = np.load(f'/tmp/mr55/d1_{stat}.npz', allow_pickle=True); meta = json.load(open(f'/tmp/mr55/d1_{stat}_meta.json'))
    return {k: z[k] for k in z.files}, meta

def pa_pmfs(stat, d, meta):
    """P-A: variant pmfs with params fit on each fold's training rows (in sample)."""
    n = len(d['y']); K = V.KMAX[stat]; out = {k: np.zeros((n, K+1)) for k in ['V0', 'V1', 'V2', 'V3', 'V4', 'V5'] + (['V6'] if stat != 'rebounds' else [])}
    for f in np.unique(d['fold']):
        m = d['fold'] == f; P = meta['foldpar'][str(f)]['P']
        pm = V.pmf_variants(stat, d['mu'][m], d['pmf'][m].astype(np.float64), P, d['mm10'][m].astype(float), d['ms10'][m].astype(float))
        for k in out: out[k][m] = pm[k]
    return {k: norm_pmf(v) for k, v in out.items()}

def pb_params(stat, d, mask_fit, with_min=True):
    pm0 = d['pmf'][mask_fit].astype(np.float64); y = d['y'][mask_fit].astype(int); K = V.KMAX[stat]
    p0y = np.maximum(pm0[np.arange(len(y)), np.minimum(y, K)], 1e-12)
    return V.fit_all(stat, y, d['mu'][mask_fit], p0y, np.maximum(pm0[:, 0], 1e-12), np.maximum(pm0[:, 1], 1e-12), d['mm10'][mask_fit].astype(float) if with_min else None, d['ms10'][mask_fit].astype(float) if with_min else None)

def run():
    R = {'meta': dict(seed=SEED, B=B, thresholds=V.LADDER, sets='S1 all ladder events; S2 NO legs with V0 P(Y<=X-1)>=0.80; S2_90 same at 0.90; S3 YES legs V0 P(Y>=X)>=0.80; S4 low YES floors (REB2,AST2,PTS5) role players min_mean10<20, V0 p>=0.80'), 'stats': {}}
    allp = []
    for stat in STATS:
        d, meta = load_d1(stat); R['stats'][stat] = S = {'repro': meta['repro'], 'repo_summary': meta['repo_summary']}
        gid = d['gid'].astype(str); season = d['season'].astype(str); y = d['y'].astype(int)
        # D2 forward
        z2 = np.load(f'/tmp/mr55/d2_{stat}.npz', allow_pickle=True); d2 = {k: z2[k] for k in z2.files}
        S['d2_pmf_tail_mass_max'] = float(d2['tail'].max())
        # ---------- V0 gaps on D1/D2
        pa = pa_pmfs(stat, d, meta)
        datasets = {}
        for nm, m in (('cv2425', season == '2024-25'), ('hold2526', season == '2025-26')):
            ids, cid = np.unique(gid[m], return_inverse=True)
            pm = {k: v[m] for k, v in pa.items()}
            datasets[nm] = dict(m=m, cid=cid, G=len(ids), pm=pm, y=y[m], mm10=d['mm10'][m].astype(float), ms10=d['ms10'][m].astype(float))
        # P-B params
        fit24 = season == '2024-25'; PB = pb_params(stat, d, fit24)
        S['PB_params_fit_2024_25'] = PB
        m25 = season == '2025-26'
        pm0 = d['pmf'][m25].astype(np.float64)
        pbp = V.pmf_variants(stat, d['mu'][m25], pm0, PB, d['mm10'][m25].astype(float), d['ms10'][m25].astype(float))
        datasets['PB_hold2526'] = dict(m=m25, cid=datasets['hold2526']['cid'], G=datasets['hold2526']['G'], pm={k: norm_pmf(v) for k, v in pbp.items()}, y=y[m25], mm10=datasets['hold2526']['mm10'], ms10=datasets['hold2526']['ms10'])
        # live D2 params: fit on 2024-25 + 2025-26
        PBL = pb_params(stat, d, np.ones(len(y), bool), with_min=False); S['PB_params_fit_2425_2526'] = PBL
        mu2 = d2['mu']; pmf2 = d2['pmf'].astype(np.float64)
        pl = V.pmf_variants(stat, mu2, pmf2, PBL)
        ids2, cid2 = np.unique(d2['gid'].astype(str), return_inverse=True)
        datasets['PB_live2627'] = dict(m=None, cid=cid2, G=len(ids2), pm={k: norm_pmf(v) for k, v in pl.items()}, y=d2['y'].astype(int), mm10=None, ms10=None)
        S['n_rows'] = {k: int(len(v['y'])) for k, v in datasets.items()}
        S['gaps'] = {}; S['variants'] = {}; S['pit'] = {}
        rng = np.random.default_rng(SEED)
        for nm, D in datasets.items():
            ev = build_events(stat, D['pm'], D['y'], D['cid'])
            role = (D['mm10'] < 20) if D['mm10'] is not None else None
            sets = sets_of(ev, stat, role)
            if nm in ('cv2425', 'hold2526', 'PB_live2627'):
                S['gaps'][nm] = {s: gaps(ev, D['cid'], D['G'], mk) for s, mk in sets.items()}
                # by threshold within S2
                S['gaps'][nm]['S2_by_X'] = {int(X): gaps(ev, D['cid'], D['G'], sets['S2'] & (ev['X'] == X)) for X in V.LADDER[stat] if (sets['S2'] & (ev['X'] == X)).sum() >= 30}
                S['pit'][nm] = pit_summary(pit(D['pm']['V0'], D['y'], rng), D['cid'], D['G'])
            S['variants'][nm] = {}
            for v in [x for x in VARS if x in D['pm']]:
                if v not in ev: continue
                S['variants'][nm][v] = {s: delta_ll(ev, D['cid'], D['G'], mk, v) for s, mk in sets.items() if mk.sum() > 0}
        # S4 by minutes-variance tercile (D1, 2025-26, V0 calibration only)
        D = datasets['hold2526']
        if stat in LOW:
            ev = build_events(stat, D['pm'], D['y'], D['cid']); role = D['mm10'] < 20; sets = sets_of(ev, stat, role)
            cvr = (D['ms10']/np.maximum(D['mm10'], 1))[ev['row']]
            base = sets['S4']
            q = np.quantile(cvr[base], [1/3, 2/3]) if base.sum() > 30 else None
            S['S4_by_minutes_cv'] = {}
            if q is not None:
                for nmq, mk in (('low', cvr <= q[0]), ('mid', (cvr > q[0]) & (cvr <= q[1])), ('high', cvr > q[1])):
                    g = gaps(ev, D['cid'], D['G'], base & mk); S['S4_by_minutes_cv'][nmq] = dict(cv_cut=[float(q[0]), float(q[1])], tail=g.get('tail'), n=g['n_events'])
                    S['S4_by_minutes_cv'][nmq]['V4'] = delta_ll(ev, D['cid'], D['G'], base & mk, 'V4') if 'V4' in ev else None
                    S['S4_by_minutes_cv'][nmq]['V5'] = delta_ll(ev, D['cid'], D['G'], base & mk, 'V5') if 'V5' in ev else None
    json.dump(R, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results_d1d2.json'), 'w'), indent=1, default=float)
    return R

if __name__ == '__main__':
    run()
