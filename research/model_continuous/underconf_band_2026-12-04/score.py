"""IDEA-239: raw LIVE p in [.75,.80) hit rates in Exp 183 underconfident buckets, plus TRAIN-only bucket maps.
PREREG.md committed first at 670232dca. Paper only, read-only."""
import os, sys, json, math, time, collections, copy
import numpy as np, pandas as pd
from sklearn.isotonic import IsotonicRegression
R = '/workspace/master-betting'; OUT = f'{R}/research/model_continuous/underconf_band_2026-12-04'
sys.path.insert(0, R); os.chdir(R)
T0 = time.time(); B = 2000; SEED = 20261203; rng = np.random.default_rng(SEED)

# ---- reuse replica prefix through live_pieces / feat / constants scaffolding ----
src = open(f'{R}/research/model_continuous/floor_path_rescore_2026-12-04/score.py').read()
# stop before HOLD = ... build; we need feat, live_pieces, SHIP, FCV, COEF, KA, M, FIT, PF helpers, floor_cal
cut = src.index('HOLD = [m for m in M if m')
ns = {'__name__': 'mr_prefix'}
exec(compile(src[:cut], 'mr_prefix', 'exec'), ns)
# The prefix already fitted CLEAN on <=2025-06-30 and printed it. Pull what we need.
KA, M, FIT, DS, feat, live_pieces, SHIP, CLEAN, FCV, COEF, floor_cal, nb_sf, PF, STAT, MK = (
    ns[k] for k in ('KA', 'M', 'FIT', 'DS', 'feat', 'live_pieces', 'SHIP', 'CLEAN', 'FCV', 'COEF', 'floor_cal', 'nb_sf', 'PF', 'STAT', 'MK'))
print('prefix done', round(time.time() - T0), flush=True)

def fit_consts(cutoff):
    fitrows = {k: [] for k in ('pts', 'reb', 'ast', 'tpm')}
    sub = PF[PF.date <= cutoff]
    for r in sub.itertuples():
        f = feat(r.pid, r.date)
        if f is None: continue
        for k in fitrows: fitrows[k].append((r.date, max(f[k], .05), float(getattr(r, k)), f[k + '_b']))
    fc, coef, size = {}, {}, {}
    CFC = copy.deepcopy(FCV)
    for st, k in (('points', 'pts'), ('rebounds', 'reb'), ('assists', 'ast'), ('threes', 'tpm')):
        rows = [(d, mu, y) for d, mu, y, b in fitrows[k]]
        fc[st] = floor_cal.fit_r(rows[::2])
        fit = fitrows[k][::3]
        def ll(r_, fit=fit):
            s = 0
            for d, mu, y, b in fit:
                line = math.floor(b) + .5; p = min(max(nb_sf(line, mu, r_), 1e-6), 1 - 1e-6); s -= math.log(p if y > line else 1 - p)
            return s
        coef[st] = min([2, 4, 8, 15, 30, 60, 1000], key=ll)
        CFC[f'nba:{st}']['r'] = fc[st]
        sel = [m for m in M if m['date'] <= cutoff and STAT.get(m['market']) == st and m['line'] % 1 == .5 and 0 < m['p'] < 1]
        size[st] = float(KA.fit_dispersion([m['actual'] for m in sel], [m['line'] for m in sel], [m['p'] for m in sel]))
    return dict(fc=CFC, coef=coef, size=size, floor_r=fc, coef_r=coef, book_size=size, cutoff=cutoff, n_mains={st: sum(1 for m in M if m['date'] <= cutoff and STAT.get(m['market']) == st and m['line'] % 1 == .5) for st in ('points', 'rebounds', 'assists', 'threes')})

PRE24 = fit_consts('2024-06-30')
print('PRE24', PRE24['floor_r'], PRE24['coef_r'], PRE24['book_size'], 'n_mains', PRE24['n_mains'], round(time.time() - T0), flush=True)

CONSTS = {
    'LIVE_shipped': SHIP,
    'LIVE_clean': CLEAN,
    'LIVE_pre24': dict(fc=PRE24['fc'], coef=PRE24['coef'], size=PRE24['size']),
}

def build(sel, market):
    rows = []
    for m in sel:
        if m['market'] != market or m['line'] % 1 != .5: continue
        for d in DS:
            al = m['line'] - d
            if al < .5: continue
            rows.append(dict(y=int(m['actual'] > al), d=d, gid=str(m['gid']), pid=str(m['pid']), date=m['date'], main=m['line'], pmain=m['p'], al=al, k=int(al + .5)))
    return pd.DataFrame(rows)

def score_market(df, market, Cname, C):
    st = STAT[market]; f = [feat(p, d) for p, d in zip(df.pid, df.date)]
    ok = np.array([x is not None for x in f]); mu = np.array([x[MK[market][1]] if x else np.nan for x in f])
    p = np.full(len(df), np.nan)
    if ok.any():
        p[ok] = live_pieces(C, st, df.k.values[ok], mu[ok], df.main.values[ok], df.pmain.values[ok])[2]
    return ok, mu, p

TRAIN_SEL = [m for m in M if '2024-07-01' <= m['date'] <= '2025-06-30']
TEST_SEL = [m for m in M if m['date'] >= '2025-07-01']
print('mains train/test', len(TRAIN_SEL), len(TEST_SEL), flush=True)

frames = {}
for split, sel in (('train', TRAIN_SEL), ('test', TEST_SEL)):
    parts = []
    for market, mkt in (('player_points', 'points'), ('player_rebounds', 'rebounds'), ('player_assists', 'assists'), ('player_threes', 'threes')):
        df = build(sel, market); df['mkt'] = mkt
        ok, mu, _ = None, None, None
        for cname, C in CONSTS.items():
            ok, mu, p = score_market(df, market, cname, C); df[cname] = p
        df['has_mu'] = ok; df['mu'] = mu
        parts.append(df)
        print(split, market, len(df), 'mu', int(ok.sum()), round(time.time() - T0), flush=True)
    frames[split] = pd.concat(parts, ignore_index=True)

# quotes_nba agreement
Q = pd.read_pickle(f'{R}/data/engine/quotes_nba.pkl')
Qm = Q[Q.modal].copy(); Qm['gid'] = Qm.gid.astype(str); Qm['pid'] = Qm.pid.astype(str)
# one modal line per (gid,pid,market)
ql = Qm.groupby(['gid', 'pid', 'market'], sort=False).line.first()
cp_keys = set((str(m['gid']), str(m['pid']), m['market'], m['line']) for m in M if m['line'] % 1 == .5)
q_keys = set((g, p, mk, float(ln)) for (g, p, mk), ln in ql.items())
agree = dict(n_contracts_half=len(cp_keys), n_quotes_modal=len(q_keys), n_exact_overlap=len(cp_keys & q_keys), n_contracts_only=len(cp_keys - q_keys), n_quotes_only=len(q_keys - cp_keys))
print('quotes agreement', agree, flush=True)

def bucket_of(mkt, main):
    if mkt == 'points':
        if main < 10: return 'pts_lt10'
        if main < 15: return 'pts_10_15'
        if main < 20: return 'pts_15_20'
        return 'pts_ge20'
    return {'rebounds': 'reb', 'assists': 'ast', 'threes': 'threes'}[mkt]

for sp, df in frames.items():
    df['bucket'] = [bucket_of(m, mn) for m, mn in zip(df.mkt, df.main)]
    df['rung'] = (
        ((df.mkt == 'points') & df.k.isin([5, 10, 15, 20, 25, 30, 35, 40]))
        | ((df.mkt == 'rebounds') & df.k.isin([2, 4, 6, 8, 10, 12, 14, 16]))
        | ((df.mkt == 'assists') & df.k.isin([2, 4, 6, 8, 10, 12]))
        | ((df.mkt == 'threes') & df.k.isin([1, 2, 3, 4, 5]))
    )

UCONF = ['pts_10_15', 'pts_15_20', 'pts_ge20', 'reb', 'ast', 'threes']
CTRL = ['pts_lt10']
ALLB = UCONF + CTRL
RUNGS = {'points': [5, 10, 15, 20, 25, 30, 35, 40], 'rebounds': [2, 4, 6, 8, 10, 12, 14, 16], 'assists': [2, 4, 6, 8, 10, 12], 'threes': [1, 2, 3, 4, 5]}

def clus_stat(gids, pids, y, p=None, kind='hit'):
    """kind='hit' -> CI on mean(y); kind='gap' -> CI on 100*(mean(p)-mean(y)). Returns dict. Consumes rng."""
    n = len(y)
    if n == 0: return dict(n=0)
    y = np.asarray(y, float); out = dict(n=int(n), n_games=0, n_players=int(pd.Series(pids).nunique()), hit=round(float(y.mean()), 4))
    if p is not None:
        p = np.asarray(p, float); out['mean_p'] = round(float(p.mean()), 4); out['gap_pp'] = round(float((p.mean() - y.mean()) * 100), 2)
    for key, arr, nmk in (('gid', gids, 'game'), ('pid', pids, 'player')):
        ids = {}; idx = np.array([ids.setdefault(x, len(ids)) for x in arr]); nC = len(ids)
        cn = np.bincount(idx, minlength=nC).astype(float)
        if kind == 'hit':
            cy = np.bincount(idx, weights=y, minlength=nC); vals = np.empty(B)
            for b in range(B):
                w = np.bincount(rng.integers(nC, size=nC), minlength=nC); den = (w * cn).sum(); vals[b] = (w * cy).sum() / den if den else np.nan
            out[f'n_{nmk}s' if nmk != 'game' else 'n_games'] = int(nC)
            out[f'hit_{nmk}_CI95'] = [round(float(np.nanpercentile(vals, 2.5)), 4), round(float(np.nanpercentile(vals, 97.5)), 4)]
            if key == 'gid':
                out['p_one_sided_hit_lt_80'] = float((np.sum(vals < .80) + 1) / (B + 1))
                out['p_two_sided_hit_eq_80'] = float((min(np.sum(vals <= .80), np.sum(vals >= .80)) * 2 + 1) / (B + 1))
        else:
            cg = np.bincount(idx, weights=p - y, minlength=nC); vals = np.empty(B)
            for b in range(B):
                w = np.bincount(rng.integers(nC, size=nC), minlength=nC); den = (w * cn).sum(); vals[b] = (w * cg).sum() / den * 100 if den else np.nan
            out[f'n_{nmk}s' if nmk != 'game' else 'n_games'] = int(nC)
            out[f'gap_{nmk}_CI95'] = [round(float(np.nanpercentile(vals, 2.5)), 2), round(float(np.nanpercentile(vals, 97.5)), 2)]
            if key == 'gid':
                out['p_two_sided_gap0'] = float((min(np.sum(vals <= 0), np.sum(vals >= 0)) * 2 + 1) / (B + 1))
    return out

def holm(ps):
    order = sorted(ps, key=lambda k: ps[k]); out = {}; prev = 0; m = len(order)
    for i, k in enumerate(order):
        prev = max(prev, min(1.0, (m - i) * ps[k])); out[k] = dict(p_raw=round(ps[k], 5), p_holm=round(prev, 5))
    return out

def raw_cell(df, col, bucket, rung_only):
    d = df[(df.bucket == bucket) & df.has_mu & df[col].notna() & (df[col] >= .75) & (df[col] < .80)]
    if rung_only: d = d[d.rung]
    too = bool(len(d) < 100 or d.gid.nunique() < 50)
    st = clus_stat(d.gid.values, d.pid.values, d.y.values, d[col].values, kind='hit')
    st.update(label=f'{col} {bucket} raw[.75,.80)' + (' rung' if rung_only else ''), bucket=bucket, col=col, too_thin=too, n_dates=int(d.date.nunique()) if len(d) else 0)
    if st.get('n', 0) and not too and st['hit_game_CI95'][0] >= .78: st['pass_cell'] = True
    else: st['pass_cell'] = False
    return st

# ---- primary raw-hit, fixed order: LIVE_shipped all-alts, then LIVE_pre24 all-alts, then LIVE_clean; then rung cuts ----
res = dict(prereg_commit='670232dca', B=B, seed=SEED, quotes_nba_vs_contracts=agree,
           constants=dict(LIVE_pre24=dict(floor_r=PRE24['floor_r'], coef_r=PRE24['coef_r'], book_size={k: round(v, 4) for k, v in PRE24['book_size'].items()}, cutoff='2024-06-30', n_mains=PRE24['n_mains']),
                          LIVE_clean=dict(floor_r=ns['clean_fc'], coef_r=ns['clean_coef'], book_size={k: round(float(v), 4) for k, v in ns['clean_size'].items()}, cutoff='2025-06-30'),
                          LIVE_shipped=dict(floor_r={k: v.get('r') for k, v in FCV.items() if k.startswith('nba')}, coef_r=COEF, book_size=SHIP['size'])),
           n_legs=dict(train=int(len(frames['train'])), test=int(len(frames['test'])),
                       train_with_mu=int(frames['train'].has_mu.sum()), test_with_mu=int(frames['test'].has_mu.sum()),
                       train_dates=int(frames['train'].date.nunique()), test_dates=int(frames['test'].date.nunique()),
                       train_games=int(frames['train'].gid.nunique()), test_games=int(frames['test'].gid.nunique())))
TEST = frames['test']; TRAIN = frames['train']

raw = {}
for col in ('LIVE_shipped', 'LIVE_pre24', 'LIVE_clean'):
    for rung in (False, True):
        tag = col + ('_rung' if rung else '')
        raw[tag] = {b: raw_cell(TEST, col, b, rung) for b in ALLB}
        print('raw', tag, {b: (raw[tag][b]['n'], raw[tag][b].get('hit'), raw[tag][b].get('hit_game_CI95'), raw[tag][b]['too_thin']) for b in ALLB}, round(time.time() - T0), flush=True)
res['raw_hit'] = raw

def family_pass(cells):
    passed = [b for b in UCONF if cells[b]['pass_cell']]
    return dict(pass_=bool(passed), passed_buckets=passed, rule='PASS if any underconfident non-thin bucket has hit CI lower bound >=.78')

res['verdict'] = dict(LIVE_shipped=family_pass(raw['LIVE_shipped']), LIVE_pre24=family_pass(raw['LIVE_pre24']),
                      LIVE_shipped_rung=family_pass(raw['LIVE_shipped_rung']), LIVE_pre24_rung=family_pass(raw['LIVE_pre24_rung']),
                      LIVE_clean=family_pass(raw['LIVE_clean']))
# Holm families
for tag in ('LIVE_shipped', 'LIVE_pre24', 'LIVE_shipped_rung', 'LIVE_pre24_rung'):
    ps = {b: raw[tag][b]['p_one_sided_hit_lt_80'] for b in UCONF if raw[tag][b].get('n', 0) > 0}
    res.setdefault('holm', {})[tag] = holm(ps)

# ---- maps: isotonic + Platt on TRAIN LIVE_pre24, apply to TEST ----
from engine.floor_cal import fit_posthoc, correct

def fit_iso(p, y):
    iso = IsotonicRegression(increasing=True, out_of_bounds='clip', y_min=1e-6, y_max=1 - 1e-6)
    iso.fit(p, y)
    return iso

def apply_iso(iso, p):
    return np.clip(iso.predict(p), 1e-6, 1 - 1e-6)

def map_one(train, test, col, bucket, rung_only, kind):
    tr = train[(train.bucket == bucket) & train.has_mu & train[col].notna()]
    te = test[(test.bucket == bucket) & test.has_mu & test[col].notna()]
    if rung_only:
        tr = tr[tr.rung]; te = te[te.rung]
    win = tr[(tr[col] >= .60) & (tr[col] <= .95)]
    info = dict(bucket=bucket, col=col, kind=kind, rung=rung_only, n_train_window=int(len(win)), n_train_bucket=int(len(tr)), n_test_bucket=int(len(te)))
    if len(win) < 200:
        info['too_thin_train'] = True; return info
    info['too_thin_train'] = False
    p_tr, y_tr = win[col].values, win.y.values.astype(float)
    if kind == 'isotonic':
        model = fit_iso(p_tr, y_tr)
        def fmap(p): return apply_iso(model, np.asarray(p, float))
        # record a few knots for audit
        xs = np.linspace(.60, .95, 8); info['map_at'] = {str(round(x, 2)): round(float(fmap([x])[0]), 4) for x in xs}
    else:
        rows = list(zip(np.zeros(len(win)), p_tr, y_tr))  # (dummy, p, y) for fit_posthoc
        # fit_posthoc expects rows with [1]=p [2]=y; but we fit directly:
        params = fit_posthoc([(0, float(p), int(y)) for p, y in zip(p_tr, y_tr)])
        def fmap(p, params=params): return np.array([correct(float(x), params) for x in np.asarray(p, float)])
        info['platt'] = {k: (round(v, 5) if isinstance(v, float) else v) for k, v in params.items() if k in ('slope', 'intercept', 'ridge')}
    p_te = fmap(te[col].values); te = te.copy(); te['p_map'] = p_te
    # (a) mapped p>=.80
    sel = te[te.p_map >= .80]
    st = clus_stat(sel.gid.values, sel.pid.values, sel.y.values, sel.p_map.values, kind='gap') if len(sel) else dict(n=0)
    if st.get('n', 0):
        lo, hi = st.get('gap_game_CI95', [None, None])
        hold = (abs(st['gap_pp']) <= 1.5) or (lo is not None and lo <= 0 <= hi)
        st['holds'] = bool(hold)
    info['mapped_p_ge_80'] = st
    # (b) promotions: raw in [.75,.80) and mapped >=.80
    promo = te[(te[col] >= .75) & (te[col] < .80) & (te.p_map >= .80)]
    info['promoted'] = clus_stat(promo.gid.values, promo.pid.values, promo.y.values, promo.p_map.values, kind='hit') if len(promo) else dict(n=0)
    if info['promoted'].get('n', 0):
        info['promoted']['mean_mapped_p'] = round(float(promo.p_map.mean()), 4)
    # demotions: raw >=.80 and mapped <.80
    demo = te[(te[col] >= .80) & (te.p_map < .80)]
    info['demoted'] = clus_stat(demo.gid.values, demo.pid.values, demo.y.values, demo[col].values, kind='hit') if len(demo) else dict(n=0)
    # raw pool size
    rawp = te[(te[col] >= .75) & (te[col] < .80)]
    info['raw_075_080_n'] = int(len(rawp)); info['raw_075_080_games'] = int(rawp.gid.nunique()) if len(rawp) else 0
    # slate equivalents on TEST universe for this cut
    n_dates = int(test.date.nunique()); n_games = int(test.gid.nunique())
    info['slate'] = dict(test_dates=n_dates, test_games=n_games,
                         raw_candidates_per_date=round(len(rawp) / n_dates, 3) if n_dates else None,
                         raw_candidates_per_10game_slate=round(10 * len(rawp) / n_games, 3) if n_games else None,
                         promoted_per_date=round(len(promo) / n_dates, 3) if n_dates else None,
                         promoted_per_10game_slate=round(10 * len(promo) / n_games, 3) if n_games else None,
                         mapped_ge80_per_date=round(len(sel) / n_dates, 3) if n_dates else None,
                         mapped_ge80_per_10game_slate=round(10 * len(sel) / n_games, 3) if n_games else None)
    return info

maps = {}
for col, kind, rung in (
    ('LIVE_pre24', 'isotonic', False),  # secondary primary
    ('LIVE_pre24', 'platt', False),
    ('LIVE_pre24', 'isotonic', True),
    ('LIVE_shipped', 'isotonic', False),  # leaky sensitivity
):
    tag = f'{col}_{kind}' + ('_rung' if rung else '')
    maps[tag] = {}
    for b in ALLB:
        maps[tag][b] = map_one(TRAIN, TEST, col, b, rung, kind)
        m = maps[tag][b]
        print('map', tag, b, 'train_win', m.get('n_train_window'), 'mapped>=.80', m.get('mapped_p_ge_80', {}).get('n'), m.get('mapped_p_ge_80', {}).get('gap_pp'), m.get('mapped_p_ge_80', {}).get('gap_game_CI95'), 'promo', m.get('promoted', {}).get('n'), m.get('promoted', {}).get('hit'), round(time.time() - T0), flush=True)
res['maps'] = maps

# Exp 183 reproduction gate on TEST LIVE_shipped p>=.80 buckets (descriptive check)
gate = {}
for b in ALLB:
    d = TEST[(TEST.bucket == b) & TEST.has_mu & TEST.LIVE_shipped.notna() & (TEST.LIVE_shipped >= .80)]
    gate[b] = dict(n=int(len(d)), n_games=int(d.gid.nunique()) if len(d) else 0, hit=round(float(d.y.mean()), 4) if len(d) else None,
                   mean_p=round(float(d.LIVE_shipped.mean()), 4) if len(d) else None,
                   gap_pp=round(float((d.LIVE_shipped.mean() - d.y.mean()) * 100), 2) if len(d) else None)
res['exp183_repro_p80_LIVE_shipped'] = gate
res['exp183_expected'] = {'pts_lt10': dict(n=8878, gap=2.66), 'pts_10_15': dict(n=4538, gap=-3.17), 'pts_15_20': dict(n=1012, gap=-6.11), 'reb': dict(n=14635, gap=-2.67), 'ast': dict(n=7345, gap=-3.94)}
# threes in Exp 183 included extra main=1.5 d=1 legs (n=2078 gap -3.16); our threes are d=2..8 only, will differ — noted.
res['v239a_nhl'] = dict(replica_exists=False, reason='No historical LIVE-path replica for NHL skater legs (no contracts/quotes holdout of 2023-26 NHL mains with pregame mu + book anchor and a 2024-25/2025-26 split). floor_cal has nhl:shots_on_goal and nhl:points artifacts, but no alt-holdout replica analogous to floor_path_rescore_2026-12-04. Skipped; no half-replica invented.')
res['runtime_s'] = round(time.time() - T0)
json.dump(res, open(f'{OUT}/results.json', 'w'), indent=1, default=str)
# keep frames for any labelled post-hoc (not used for pass/fail)
for sp, df in frames.items():
    df.to_pickle(f'/tmp/underconf_{sp}_legs.pkl')
print('VERDICT', json.dumps(res['verdict'], default=str)); print('DONE', res['runtime_s'], 's')
