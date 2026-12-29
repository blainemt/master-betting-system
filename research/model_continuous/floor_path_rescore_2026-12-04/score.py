"""Floor-path rescore on Exp 182 alt holdout. PREREG.md (commit 62843f83d) fixed everything before this ran. Paper only, read-only."""
import os, sys, json, math, time, collections
import numpy as np, pandas as pd
R = '/workspace/master-betting'; OUT = f'{R}/research/model_continuous/floor_path_rescore_2026-12-04'; SD = f'{R}/research/strategy_lab'
sys.path.insert(0, R); os.chdir(R)
T0 = time.time(); B = 2000; SEED = 20261203; rng = np.random.default_rng(SEED)
# ---------- reuse Exp 182 prefix verbatim (data load, dispersion fit, CV cut, alts()) ----------
src = open(f'{SD}/exp182_partB_alt_holdout.py').read()
pre = src[:src.index('HOLD = [m for m in M')]
ns = {'__name__': 'e182prefix'}; exec(compile(pre, 'e182prefix', 'exec'), ns)
KA, M, P_all, cvof, CUT, FIT, DS = (ns[k] for k in ('KA', 'M', 'P_all', 'cvof', 'CUT', 'FIT', 'DS'))
from models.harness import nb_sf
from engine import floor_cal, book_floor
from scipy.stats import nbinom
print('prefix done', round(time.time() - T0), flush=True)
MK = {'player_points': ('points', 'pts'), 'player_rebounds': ('rebounds', 'reb'), 'player_assists': ('assists', 'ast'), 'player_threes': ('threes', 'tpm')}
STAT = {'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists', 'player_threes': 'threes'}
# ---------- prior-only features (replicates models.nba.feats / walk) from player_features.pkl ----------
PF = pd.read_pickle(f'{R}/data/nba_factors/player_features.pkl')[['pid', 'gid', 'date', 'min', 'pts', 'reb', 'ast', 'tpm', 'dnp']]
PF = PF[(PF.dnp == 0) & (PF['min'] > 0) & PF.pts.notna()].copy(); PF['pid'] = PF.pid.astype(str); PF['date'] = PF.date.astype(str); PF = PF.sort_values(['date', 'gid']).reset_index(drop=True)
KS = ('pts', 'reb', 'ast', 'tpm'); KMAP = dict(zip(KS, ('points', 'rebounds', 'assists', 'threes')))
ud = np.array(sorted(PF.date.unique())); cum = {k: np.concatenate([[0.], np.cumsum(PF.groupby('date')[k].sum().reindex(ud).values)]) for k in KS + ('min',)}
def league_before(D):
    i = np.searchsorted(ud, D, 'left'); tm = cum['min'][i]
    return {k: (cum[k][i] / tm if tm else dict(pts=.46, reb=.18, ast=.11, tpm=.05)[k]) for k in KS}
LG = {}
by = {}
for pid, g in PF.sort_values(['pid', 'date', 'gid']).groupby('pid'):
    by[pid] = dict(D=g.date.values.astype(str), **{k: np.concatenate([[0.], np.cumsum(g[k].values.astype(float))]) for k in KS + ('min',)})
def feats(pid, D):
    h = by.get(pid)
    if h is None: return None
    c = int(np.searchsorted(h['D'], D, 'left'))
    if c < 3: return None
    a10 = max(0, c - 10); a25 = max(0, c - 25)
    if D not in LG: LG[D] = league_before(D)
    lg = LG[D]; emin = (h['min'][c] - h['min'][a10]) / (c - a10); m25 = h['min'][c] - h['min'][a25]; out = dict(n=c, emin=emin)
    for k in KS:
        rate = ((h[k][c] - h[k][a25]) + 150.0 * lg[k]) / (m25 + 150.0); out[k] = emin * rate; out[k + '_b'] = (h[k][c] - h[k][a10]) / (c - a10)
    return out
FEAT = {}
def feat(pid, D):
    key = (pid, D)
    if key not in FEAT: FEAT[key] = feats(pid, D)
    return FEAT[key]
# ---------- constants: shipped and clean ----------
FCV = json.load(open(f'{R}/data/iteration/floor_cal_v1.json'))['markets']; COEF = json.load(open(f'{R}/models/nba_coefficients.json'))['r']
SHIP = dict(fc=FCV, coef=dict(COEF), size={'points': 8., 'rebounds': 12., 'assists': 12., 'threes': 5.})
# clean refit: dates <= 2025-06-30
fitrows = {k: [] for k in KS}
for r in PF[PF.date <= '2025-06-30'].itertuples():
    f = feat(r.pid, r.date)
    if f is None: continue
    for k in KS: fitrows[k].append((r.date, max(f[k], .05), float(getattr(r, k)), f[k + '_b']))
clean_fc = {}; clean_coef = {}; clean_size = {}
import copy
CFC = copy.deepcopy(FCV)
for st, k in (('points', 'pts'), ('rebounds', 'reb'), ('assists', 'ast'), ('threes', 'tpm')):
    rows = [(d, mu, y) for d, mu, y, b in fitrows[k]]
    clean_fc[st] = floor_cal.fit_r(rows[::2])  # every 2nd row (speed); deterministic
    fit = fitrows[k][::3]
    def ll(r_):
        s = 0
        for d, mu, y, b in fit:
            line = math.floor(b) + .5; p = min(max(nb_sf(line, mu, r_), 1e-6), 1 - 1e-6); s -= math.log(p if y > line else 1 - p)
        return s
    clean_coef[st] = min([2, 4, 8, 15, 30, 60, 1000], key=ll)
    CFC[f'nba:{st}']['r'] = clean_fc[st]
    sel = [m for m in FIT if m['market'] == 'player_' + st if True] if False else [m for m in FIT if STAT.get(m['market']) == st and m['line'] % 1 == .5 and 0 < m['p'] < 1]
    clean_size[st] = float(KA.fit_dispersion([m['actual'] for m in sel], [m['line'] for m in sel], [m['p'] for m in sel]))
CLEAN = dict(fc=CFC, coef=clean_coef, size=clean_size)
print('clean consts', clean_fc, clean_coef, clean_size, 'shipped floor r', {k: v.get('r') for k, v in FCV.items() if k.startswith('nba')}, COEF, round(time.time() - T0), flush=True)
def live_pieces(C, st, k_arr, mu_arr, line_arr, p_arr):
    """vectorized: returns p_floor, p_book, p_live for integer thresholds k."""
    fl = C['fc'].get(f'nba:{st}', {}); floors = fl.get('floors', []); rfl = fl.get('r')
    pf = np.empty(len(k_arr))
    for i, (k, mu) in enumerate(zip(k_arr, mu_arr)):
        pr = floor_cal.probability('nba', st, int(k), float(mu), params=C['fc'])
        pf[i] = pr if pr is not None else nb_sf(k - .5, max(mu, .05), C['coef'][st] if isinstance(C['coef'], dict) else C['coef'])
    size = C['size'][st]
    lo = np.zeros(len(line_arr)); hi = np.maximum(10., 2 * (line_arr + 1)); fl_ = np.floor(line_arr)
    tail = lambda mu: nbinom.sf(fl_, size, size / (size + mu))
    for _ in range(60):
        m = tail(hi) < p_arr
        if not m.any(): break
        hi = np.where(m, hi * 2, hi)
    for _ in range(48):
        mid = (lo + hi) / 2; t = tail(mid) < p_arr; lo = np.where(t, mid, lo); hi = np.where(t, hi, mid)
    mu_b = (lo + hi) / 2; pb = nbinom.sf(k_arr - 1, size, size / (size + mu_b))
    return pf, pb, .5 * pf + .5 * pb
# ---------- build legs ----------
HOLD = [m for m in M if m['date'] >= '2025-07-01']
def build(market):
    st = STAT[market]; rows = []
    for m in HOLD:
        if m['market'] != market or m['line'] % 1 != .5: continue
        key = 'nba|PROP:' + m['market'] + '|' + KA.bucket(m['line'])
        if key not in P_all: continue
        c = cvof(m) if market == 'player_points' else None
        for d in DS:
            al = m['line'] - d
            if al < .5: continue
            try: pka = KA.fair_probability('nba', 'PROP:' + market, al, m['line'], m['p'], P_all[key])[0]
            except Exception: continue
            rows.append(dict(pka=pka, y=int(m['actual'] > al), d=d, gid=m['gid'], pid=m['pid'], date=m['date'], cv=c, main=m['line'], pmain=m['p'], al=al, k=int(al + .5)))
    df = pd.DataFrame(rows)
    if market == 'player_points': df['hiG'] = df.cv.notna() & (df.cv > CUT)
    return df
CUTS = json.load(open(f'{SD}/exp181_fixed_params.json'))['cv_cuts']
def tier(mean):
    for t, (lo, hi) in {'[14, 18)': (14, 18), '[18, 22)': (18, 22), '[22, 26)': (22, 26), '[26, 99)': (26, 99)}.items():
        if lo <= mean < hi: return t
    return None
# in-season prior points mean/sd for HI_T (same construction as exp182 cv: >=8 prior games same season, dnp==0)
PFall = pd.read_pickle(f'{R}/data/nba_factors/player_features.pkl')[['pid', 'gid', 'date', 'season', 'dnp', 'pts']]; PFall = PFall[(PFall.dnp == 0) & PFall.pts.notna()].sort_values(['pid', 'date'])
HIT = {}
for (pid, ssn), g in PFall.groupby(['pid', 'season']):
    if ssn != 2025: continue
    pts = g.pts.values.astype(float); gids = g.gid.values
    for i in range(8, len(pts)):
        mu = pts[:i].mean(); sd = pts[:i].std(ddof=1); t = tier(mu)
        HIT[(str(pid), str(gids[i]))] = bool(t is not None and mu > 0 and sd / mu >= CUTS[t][1])
del PFall
RES = {}; LEGS = {}
for market in MK:
    df = build(market); st = STAT[market]; print(market, 'alts', len(df), round(time.time() - T0), flush=True)
    # features by (pid, date)
    f = [feat(p, d) for p, d in zip(df.pid, df.date)]; ok = np.array([x is not None for x in f]); mu = np.array([x[MK[market][1]] if x else np.nan for x in f]); df['mu'] = mu; df['has_mu'] = ok
    for nm, C in (('shipped', SHIP), ('clean', CLEAN)):
        pf = np.full(len(df), np.nan); pb = pf.copy(); pl = pf.copy()
        if ok.any():
            a, b_, c_ = live_pieces(C, st, df.k.values[ok], mu[ok], df.main.values[ok], df.pmain.values[ok]); pf[ok] = a; pb[ok] = b_; pl[ok] = c_
        df['FC_' + nm] = pf; df['BK_' + nm] = pb; df['LIVE_' + nm] = pl
    if market == 'player_points':
        df['hiT'] = [HIT.get((p, g), False) for p, g in zip(df.pid, df.gid)]
        df['KA_cut'] = np.clip(df.pka - np.where(df.hiG, .03, .02), 1e-6, 1 - 1e-6)
    df['KA_raw'] = df.pka; LEGS[market] = df
    print(market, 'features done', round(time.time() - T0), 'has_mu share', round(ok.mean(), 4), flush=True)
# ---------- check: replica of book_floor_prob on a sample ----------
dfp = LEGS['player_points']; samp = dfp[dfp.has_mu].sample(300, random_state=1); chk = []
for r in samp.itertuples(): chk.append(abs(book_floor.book_floor_prob(r.main, r.pmain, r.k, 'player_points', 'nba') - r.BK_shipped))
repl_err = float(max(chk)); print('book replica max abs err', repl_err, flush=True)
# ---------- stats ----------
def prep(g):
    ids = {}; idx = np.array([ids.setdefault(x, len(ids)) for x in g]); return idx, len(ids)
def stat_cell(df, col, mask, label, ci=True):
    d = df[mask & df[col].notna()]
    if len(d) == 0: return dict(label=label, n=0)
    p = d[col].values; y = d.y.values.astype(float); out = dict(label=label, col=col, n=int(len(d)), n_games=int(d.gid.nunique()), n_players=int(d.pid.nunique()), hit=round(float(y.mean()), 4), mean_p=round(float(p.mean()), 4), gap_pp=round(float((p.mean() - y.mean()) * 100), 2))
    if ci:
        for key, nmk in (('gid', 'game'), ('pid', 'player')):
            idx, nC = prep(d[key].values); cn = np.bincount(idx, minlength=nC).astype(float); cg = np.bincount(idx, weights=p - y, minlength=nC); vals = np.empty(B)
            for b in range(B):
                w = np.bincount(rng.integers(nC, size=nC), minlength=nC); vals[b] = (w * cg).sum() / (w * cn).sum() * 100
            out[f'gap_{nmk}_CI95'] = [round(float(np.percentile(vals, 2.5)), 2), round(float(np.percentile(vals, 97.5)), 2)]
            if key == 'gid': out['p_two_sided'] = float((min((vals <= 0).sum(), (vals >= 0).sum()) * 2 + 1) / (B + 1))
    return out
def paired(df, a, b, mask):
    d = df[mask & df[a].notna() & df[b].notna()]; y = d.y.values.astype(float); pa = np.clip(d[a].values, 1e-6, 1 - 1e-6); pb = np.clip(d[b].values, 1e-6, 1 - 1e-6)
    ll = lambda p: -(y * np.log(p) + (1 - y) * np.log(1 - p)); br = lambda p: (p - y) ** 2
    idx, nC = prep(d.gid.values); cn = np.bincount(idx, minlength=nC).astype(float); res = dict(n=int(len(d)), n_games=nC)
    for nm, fn in (('logloss', ll), ('brier', br)):
        dd = fn(pa) - fn(pb); cs = np.bincount(idx, weights=dd, minlength=nC); vals = np.empty(B)
        for i in range(B):
            w = np.bincount(rng.integers(nC, size=nC), minlength=nC); vals[i] = (w * cs).sum() / (w * cn).sum()
        res[f'{nm}_{a}_minus_{b}'] = dict(mean=round(float(dd.mean()), 5), CI95=[round(float(np.percentile(vals, 2.5)), 5), round(float(np.percentile(vals, 97.5)), 5)], note='negative => first method better')
    res['ll_a'] = round(float(ll(pa).mean()), 5); res['ll_b'] = round(float(ll(pb).mean()), 5); res['brier_a'] = round(float(br(pa).mean()), 5); res['brier_b'] = round(float(br(pb).mean()), 5)
    return res
def reliab(df, col, mask):
    d = df[mask & df[col].notna()]; o = []
    for lo, hi in ((.8, .85), (.85, .9), (.9, .95), (.95, 1.01)):
        s = d[(d[col] >= lo) & (d[col] < hi)]
        if len(s): o.append(dict(bin=f'{lo}-{min(hi,1)}', n=int(len(s)), mean_p=round(float(s[col].mean()), 4), hit=round(float(s.y.mean()), 4), gap_pp=round(float((s[col].mean() - s.y.mean()) * 100), 2)))
    return o
res = dict(prereg_commit='62843f83d', B=B, seed=SEED, book_replica_max_abs_err=repl_err, clean_consts=dict(floor_r=clean_fc, coef_r=clean_coef, book_size=clean_size), shipped_consts=dict(floor_r={k: v.get('r') for k, v in FCV.items() if k.startswith('nba')}, coef_r=COEF, book_size=SHIP['size']))
dfp = LEGS['player_points']; allm = pd.Series(True, index=dfp.index)
S182 = dfp.KA_raw >= .80
res['repro_exp182'] = stat_cell(dfp, 'KA_raw', S182, 'S182 reproduction (KA_raw>=.80)'); res['repro_exp182_expected'] = dict(n=21092, games=432, players=403, hit=.8699, mean_p=.8922, gap=2.23)
res['universe'] = dict(n_alts=int(len(dfp)), with_mu=int(dfp.has_mu.sum()), S182_n=int(S182.sum()), S182_with_mu=int((S182 & dfp.has_mu).sum()))
hasmu = dfp.has_mu
methods = ['LIVE_shipped', 'LIVE_clean', 'FC_shipped', 'FC_clean', 'BK_shipped', 'BK_clean', 'KA_raw', 'KA_cut']
own = {}
for m in methods:
    for thr in (.80, .90):
        mask = dfp[m] >= thr
        own[f'{m}|own>={thr}'] = stat_cell(dfp, m, mask, f'{m} OWN p>={thr}')
        own[f'{m}|own>={thr}|hiT'] = stat_cell(dfp, m, mask & dfp.hiT, f'{m} OWN p>={thr} HI_T')
        own[f'{m}|own>={thr}|hiG'] = stat_cell(dfp, m, mask & dfp.hiG, f'{m} OWN p>={thr} HI_G')
        own[f'{m}|own>={thr}|notHiT'] = stat_cell(dfp, m, mask & ~dfp.hiT, f'{m} OWN p>={thr} not HI_T')
    print('own', m, round(time.time() - T0), flush=True)
res['own_selection_points'] = own
matched = {}
for thr in (.80, .90):
    base = dfp.KA_raw >= thr
    for m in methods:
        matched[f'{m}|KA_raw>={thr}'] = stat_cell(dfp, m, base, f'{m} on legs with KA_raw>={thr}')
res['matched_points'] = matched
# matched restricted to legs where LIVE exists (apples to apples)
mm = {}
for m in methods: mm[m] = stat_cell(dfp, m, (dfp.KA_raw >= .80) & hasmu, f'{m} on S182 legs with mu')
res['matched_S182_with_mu'] = mm
res['reliability_own'] = {m: reliab(dfp, m, allm) for m in methods}
res['reliability_matched_S182'] = {m: reliab(dfp.assign(_s=1), m, S182) for m in methods}
res['paired_matched_S182_with_mu'] = {}
msk = S182 & hasmu
for a, b_ in (('LIVE_shipped', 'KA_raw'), ('LIVE_shipped', 'KA_cut'), ('KA_cut', 'KA_raw'), ('LIVE_clean', 'KA_raw'), ('LIVE_shipped', 'FC_shipped'), ('LIVE_shipped', 'BK_shipped')):
    res['paired_matched_S182_with_mu'][f'{a}_vs_{b_}'] = paired(dfp, a, b_, msk)
# secondary markets
sec = {}
for market in ('player_rebounds', 'player_assists', 'player_threes'):
    d = LEGS[market]
    sec[market] = {}
    for m in ('LIVE_shipped', 'LIVE_clean', 'FC_shipped', 'BK_shipped', 'KA_raw'):
        for thr in (.80, .90): sec[market][f'{m}|own>={thr}'] = stat_cell(d, m, d[m] >= thr, f'{market} {m} OWN p>={thr}')
    sec[market]['reliability_LIVE_shipped'] = reliab(d, 'LIVE_shipped', pd.Series(True, index=d.index))
res['secondary'] = sec
# anchor on main lines (descriptive)
Hm = [m for m in HOLD if m['market'] == 'player_points' and m['line'] % 1 == .5 and 0 < m['p'] < 1]
mp = np.array([m['p'] for m in Hm]); my = np.array([float(m['actual'] > m['line']) for m in Hm])
res['anchor_main_lines_points'] = dict(n=len(Hm), mean_p_over=round(float(mp.mean()), 4), hit_over=round(float(my.mean()), 4), brier=round(float(((mp - my) ** 2).mean()), 5),
    bins=[dict(bin=f'{lo}-{hi}', n=int(((mp >= lo) & (mp < hi)).sum()), mean_p=round(float(mp[(mp >= lo) & (mp < hi)].mean()), 4), hit=round(float(my[(mp >= lo) & (mp < hi)].mean()), 4)) for lo, hi in ((0, .3), (.3, .45), (.45, .55), (.55, .7), (.7, 1.01)) if ((mp >= lo) & (mp < hi)).sum()])
# Holm family
fam = {}
for key in ('LIVE_shipped|own>=0.8', 'LIVE_shipped|own>=0.9', 'LIVE_shipped|own>=0.8|hiT', 'LIVE_shipped|own>=0.9|hiT'): fam['pts_' + key] = own[key]
fam['pts_matched_LIVE_shipped_KA>=.80'] = matched['LIVE_shipped|KA_raw>=0.8']; fam['pts_matched_LIVE_shipped_KA>=.90'] = matched['LIVE_shipped|KA_raw>=0.9']
for market in ('player_rebounds', 'player_assists', 'player_threes'): fam[market + '_LIVE_shipped_own>=.80'] = sec[market]['LIVE_shipped|own>=0.8']
ps = {k: v.get('p_two_sided') for k, v in fam.items() if v.get('n', 0) > 0}; order = sorted(ps, key=lambda k: ps[k]); holm = {}; prev = 0; mfam = len(order)
for i, k in enumerate(order): prev = max(prev, min(1, (mfam - i) * ps[k])); holm[k] = dict(p_raw=round(ps[k], 5), p_holm=round(prev, 5), gap_pp=fam[k]['gap_pp'], n=fam[k]['n'])
res['holm_family'] = holm
# decision rule
pr = own['LIVE_shipped|own>=0.8']; g = pr['gap_pp']; lo, hi = pr['gap_game_CI95']
verdict = 'OVERCONFIDENT (candidate haircut for forward test)' if (g > 1.5 and lo > 0) else ('ABSORBED' + (' (weakly: CI upper > 1.5)' if hi > 1.5 else '') if g <= .7 else 'INDETERMINATE')
pc = own['LIVE_clean|own>=0.8']; gc_, (loc, hic) = pc['gap_pp'], pc['gap_game_CI95']
vclean = 'OVERCONFIDENT' if (gc_ > 1.5 and loc > 0) else ('ABSORBED' if gc_ <= .7 else 'INDETERMINATE')
mt = matched['LIVE_shipped|KA_raw>=0.8']; gm, (lom, him) = mt['gap_pp'], mt['gap_game_CI95']
vmatched = 'OVERCONFIDENT' if (gm > 1.5 and lom > 0) else ('ABSORBED' if gm <= .7 else 'INDETERMINATE')
res['verdict'] = dict(primary_LIVE_shipped_own_ge80=verdict, LIVE_clean_own_ge80=vclean, LIVE_shipped_matched_S182=vmatched)
res['runtime_s'] = round(time.time() - T0)
json.dump(res, open(f'{OUT}/results.json', 'w'), indent=1, default=str)
dfp.to_pickle('/tmp/floor_rescore_points_legs.pkl')
print(json.dumps(dict(repro=res['repro_exp182'], verdict=res['verdict'], universe=res['universe'], holm=holm), indent=1, default=str)); print('DONE', res['runtime_s'], 's')
