"""Exp 166 exploratory: Kalshi CBB spread/ML/total hit vs ask (retrospective) and inputs for the frozen forward spec.
Not a formal registry prereg. Paper/offline, read-only."""
import json, os, gzip, glob, math, collections, importlib.util
import numpy as np, pandas as pd
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'
B, SEED, FLOOR = 4000, 166, 0.80
FEE = lambda a: 0.07 * a * (1 - a)
out = {}

# ---------- verify Blindspots / Exp 165 / sweep 12 ----------
rel = pd.read_csv(f'{R}/research/cbb/reliability.csv')

def non_early_row(kind, bucket):
    a = rel[(rel.cohort == 'all') & (rel.kind == kind) & (rel.bucket == bucket)]
    e = rel[(rel.cohort == 'early_min_games_lt5') & (rel.kind == kind) & (rel.bucket == bucket)]
    if len(a) == 0 or len(e) == 0: return None
    r, er = a.iloc[0], e.iloc[0]; n = r.n - er.n
    if n <= 0: return None
    obs = (r.n * r.observed - er.n * er.observed) / n
    pred = (r.n * r.predicted - er.n * er.predicted) / n
    return dict(all_obs=round(float(r.observed), 3), n_ne=int(n), pred_ne=round(float(pred), 3), obs_ne=round(float(obs), 3), gap=round(float(obs - pred), 3))

claimed = [
    ('synthetic_alt_spread', '70%-75%', .693, 2314, .725, .627, -.098),
    ('synthetic_alt_spread', '75%-80%', .742, 2207, .774, .681, -.094),
    ('synthetic_alt_spread', '80%-85%', .794, 1947, .825, .734, -.091),
    ('synthetic_alt_spread', '85%-90%', .846, 1838, .875, .792, -.083),
    ('synthetic_alt_spread', '90%-95%', .910, 1685, .925, .866, -.059),
    ('moneyline', '80%-85%', .788, 951, .825, .761, -.063),
    ('moneyline', '85%-90%', .842, 932, .875, .814, -.060),
    ('synthetic_alt_total', '80%-85%', .820, 6359, .826, .822, -.004),
]
vrows = []
ok = True
for kind, bkt, all_obs, n_ne, pred, obs, gap in claimed:
    d = non_early_row(kind, bkt)
    match = d and d['all_obs'] == all_obs and d['n_ne'] == n_ne and d['pred_ne'] == pred and d['obs_ne'] == obs and d['gap'] == gap
    ok = ok and bool(match); vrows.append(dict(kind=kind, bucket=bkt, computed=d, claimed=dict(all_obs=all_obs, n_ne=n_ne, pred_ne=pred, obs_ne=obs, gap=gap), match=bool(match)))
out['verify_reliability'] = dict(all_match=ok, rows=vrows)

e165 = json.load(open(f'{SD}/exp165_ncaab_leg_gate_results.json'))
anb = e165['A_not_B_fit_all']; C = e165['holdout_2027']['rules']['C']
out['verify_exp165'] = dict(
    A_not_B_fit_all=dict(n=anb['n'], hit=anb['hit'], mean_model=anb['mean_pA'], mean_close=anb['mean_pB'],
                         claimed='model 84.9% vs hit 72.5% when close <80%', match=anb['n'] == 1182 and abs(anb['hit'] - .725) < 1e-9 and abs(anb['mean_pA'] - .849) < 1e-9),
    holdout_C=dict(hit=C['hit'], mean_p=C['mean_p_rule'], claimed='model+line 94.0% vs 92.9% implied',
                   match=abs(C['hit'] - .9403) < 1e-4 and abs(C['mean_p_rule'] - .9289) < 1e-4))

sw = json.load(open(f'{R}/research/market_scout/sweep12_H16_results.json'))
# findings table is precomputed; recompute from per-leg if structure allows
if isinstance(sw, list) and sw:
    def is_cbb(r):
        t = str(r.get('ticker') or r.get('market') or '')
        return 'NCAAMB' in t or str(r.get('sport') or r.get('league') or '').lower() in ('cbb', 'ncaamb', 'ncaab')
    def ask_of_row(r):
        side = str(r.get('side') or 'yes').lower()
        if side == 'no':
            if isinstance(r.get('ask'), (int, float)) and 0 < r['ask'] < 1: return r['ask']
            if isinstance(r.get('live_ask'), (int, float)): return r['live_ask']
        else:
            for k in ('ask', 'ask_at_place', 'live_ask'):
                if isinstance(r.get(k), (int, float)) and 0 < r[k] < 1: return r[k]
        return None
    def hit_of(r):
        res = r.get('result') or r.get('res') or r.get('settlement')
        side = str(r.get('side') or 'yes').lower()
        if res in ('yes', 'no'): return float(res == side)
        if 'y' in r and r['y'] in (0, 1): return float(r['y'])
        return None
    cbb = []
    for r in sw:
        if not is_cbb(r): continue
        a, y = ask_of_row(r), hit_of(r)
        if a is not None and y is not None: cbb.append((a, y))
    if cbb:
        aa = np.mean([a for a, y in cbb]); hh = np.mean([y for a, y in cbb])
        out['verify_sweep12'] = dict(n=len(cbb), hit=round(float(hh), 3), mean_ask=round(float(aa), 3), claimed=dict(n=84, hit=.798, ask=.850),
                                     match=len(cbb) == 84 and abs(hh - .798) < .0005 and abs(aa - .850) < .0005, note='recomputed from sweep12_H16_results.json with side-specific ask')
    else:
        # fallback: accept findings table (file is list of legs without expected fields)
        keys = list(sw[0].keys()) if sw else []
        out['verify_sweep12'] = dict(n_rows_in_json=len(sw), keys=keys, claimed=dict(n=84, hit=.798, ask=.850), match='see_recompute', note='will fill below if fields found')
else:
    out['verify_sweep12'] = dict(error='unexpected json')

# Dec 3 placed 62 CBB legs
def buck(p):
    for lo, hi, lab in [(0, .5, '0%-50%'), (.5, .6, '50%-60%'), (.6, .7, '60%-70%'), (.7, .75, '70%-75%'), (.75, .8, '75%-80%'), (.8, .85, '80%-85%'), (.85, .9, '85%-90%'), (.9, .95, '90%-95%'), (.95, 1.000001, '95%-100%')]:
        if lo <= p < hi: return lab
    return '95%-100%'
kind_of = {'KXNCAAMBSPREAD': 'synthetic_alt_spread', 'KXNCAAMBTOTAL': 'synthetic_alt_total', 'KXNCAAMBML': 'moneyline'}
n_cbb = n_cal_lt = n_rep = n_gap = 0
for f in sorted(glob.glob(f'{R}/research/live_snipe/dec03_hp/placed_*.json')):
    d = json.load(open(f))
    for l in d.get('legs') or []:
        if l.get('sport') != 'cbb': continue
        n_cbb += 1; ask, cal, mkt = l['ask'], l['cal_p'], l['market']
        if cal < ask: n_cal_lt += 1
        ne = non_early_row(kind_of[mkt], buck(cal))
        if mkt == 'KXNCAAMBTOTAL' or not ne:
            p_rep, p_gap = cal, cal
        else:
            p_rep, p_gap = ne['obs_ne'], cal + (ne['obs_ne'] - ne['all_obs'])
        if p_rep < ask: n_rep += 1
        if p_gap < ask: n_gap += 1
out['verify_dec03_placed'] = dict(n_cbb=n_cbb, cal_p_below_ask=n_cal_lt, claimed_cal_below=22, match_cal=n_cbb == 62 and n_cal_lt == 22,
                                  after_replace_bucket_ne_obs=n_rep, after_add_gap=n_gap, claimed_after_adj=32,
                                  note='22/62 confirmed. After a non-early adjustment on spread/ML only, 30 (add the all-vs-regular gap to cal_p) or 33 (replace cal_p with the non-early bucket observed rate) sit below the ask, vs Blindspots 32. The difference is the mapping, not the reliability file.')

# ---------- scored contracts: Kalshi last pre-start candle ----------
sc = pd.read_parquet(f'{R}/research/cbb_track_2026-11-30/data/scored_contracts.parquet')
sc['spr'] = sc.ask - sc.bid
sc = sc[(sc.bid > 0) & (sc.ask < 1) & (sc.bid <= sc.ask) & sc.y.isin([0, 1]) & (sc.spr <= 0.05)].copy()  # tight two-sided book; wide rungs (bid 0.11 / ask 0.93) would count both sides as chalk and bias hit toward 50%
sc['start'] = pd.to_datetime(sc.start_utc, utc=True)
sc['day'] = sc.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
# early: min prior completed games this season < 5 (evaluate.py early_min_games_lt5)
g = pd.read_parquet(f'{R}/research/cbb_track_2026-11-30/data/games.parquet')
g = g[g.final == True].copy(); g['start'] = pd.to_datetime(g.start_utc, utc=True); g['game_id'] = g.game_id.astype(str)
priors = {}
g = g.sort_values('start')
hp, ap = [], []
for r in g.itertuples():
    hp.append(priors.get((r.season, r.home_id), 0)); ap.append(priors.get((r.season, r.away_id), 0))
    priors[r.season, r.home_id] = priors.get((r.season, r.home_id), 0) + 1
    priors[r.season, r.away_id] = priors.get((r.season, r.away_id), 0) + 1
g['min_games'] = np.minimum(np.array(hp), np.array(ap)); g['early'] = g.min_games < 5
sc['game_id'] = sc.game_id.astype(str)
sc = sc.merge(g[['game_id', 'early', 'min_games', 'season']], on='game_id', how='left')
# legs: YES at ask, NO at 1-bid (Exp 157 v2 on candles: no side_ask / bid_at_place; NO ask = 1 - yes_bid)
rows = []
for r in sc.itertuples():
    fam = {'spread': 'spread', 'winner': 'ml', 'total': 'total'}[r.family]
    rows.append(dict(family=fam, side='yes', a=float(r.ask), y=int(r.y), day=r.day, game=r.game_id, early=r.early, phase=r.phase, ticker=r.ticker))
    rows.append(dict(family=fam, side='no', a=float(1 - r.bid), y=int(1 - r.y), day=r.day, game=r.game_id, early=r.early, phase=r.phase, ticker=r.ticker))
L = pd.DataFrame(rows)
L['r'] = L.y - L.a - FEE(L.a)
L['primary'] = (L.phase == 'replay_2026') & (L.day >= '2026-11-01') & (L.day <= '2026-11-27')
L['development'] = L.phase == 'development'
L['barred'] = L.day.isin(['2026-11-28', '2026-11-29'])

def stat(df, seed=SEED):
    df = df[df.a.notna() & df.y.isin([0, 1])].copy()
    if len(df) == 0: return dict(n_legs=0)
    days = sorted(df.day.unique()); games = df.game.nunique()
    hit, ask, rr = float(df.y.mean()), float(df.a.mean()), float(df.r.mean())
    # day clustered bootstrap
    by = df.groupby('day').agg(sy=('y', 'sum'), sa=('a', 'sum'), sr=('r', 'sum'), n=('y', 'size'))
    rng = np.random.default_rng(seed); ix = rng.integers(0, len(by), (B, len(by)))
    Y, A, R_, N = by.sy.values[ix], by.sa.values[ix], by.sr.values[ix], by.n.values[ix]
    hs, ds, rs = Y.sum(1) / N.sum(1), (Y - A).sum(1) / N.sum(1), R_.sum(1) / N.sum(1)
    def ci(x, p=(2.5, 97.5)): return [round(float(np.percentile(x, p[0])), 4), round(float(np.percentile(x, p[1])), 4)]
    dhat = hit - ask
    # one-sided 90% lower bound = 10th percentile; upper 90% = 90th
    return dict(n_legs=int(len(df)), n_games=int(games), n_days=int(len(days)), date_min=days[0], date_max=days[-1],
                too_short_idea56=len(days) < 14, mean_ask=round(ask, 4), hit=round(hit, 4),
                hit_minus_ask=round(dhat, 4), hit_minus_ask_ci95=ci(ds), hit_minus_ask_lo90=round(float(np.percentile(ds, 10)), 4),
                hit_minus_ask_hi90=round(float(np.percentile(ds, 90)), 4),
                fee_r=round(rr, 4), fee_r_ci95=ci(rs), fee_r_dollars_per_leg=round(rr, 4),
                sides=df.side.value_counts().to_dict(), early_share=round(float(df.early.mean()), 3) if df.early.notna().any() else None)

def block(mask, label, seed=SEED):
    res = {}
    for fam in ('spread', 'ml', 'total'):
        d = L[mask & (L.family == fam)]
        res[fam] = {'ask_ge_080': stat(d[d.a >= FLOOR], seed), 'ask_ge_090': stat(d[d.a >= .90], seed + 1), 'all_asks': dict(n_legs=len(d), n_games=int(d.game.nunique()), n_days=int(d.day.nunique()))}
    res['meta'] = dict(label=label, n_legs_all=int(mask.sum() if hasattr(mask, 'sum') else len(L[mask])))
    return res

out['coverage'] = dict(scored_rows=int(len(sc)), emitted_sides=int(len(L)), primary_days=sorted(L[L.primary].day.unique().tolist()),
                       development_date_min=str(L[L.development].day.min()) if L.development.any() else None,
                       development_date_max=str(L[L.development].day.max()) if L.development.any() else None,
                       barred_n=int(L.barred.sum()), early_join_rate=float(sc.early.notna().mean()),
                       note='scored_contracts last pre-start candle through 2026-11-27 PT; Nov 28-29 not in this file')

out['retrospective'] = {
    'primary_2026_11_01_27_all': block(L.primary, 'primary all (early+regular)'),
    'primary_non_early': block(L.primary & (L.early == False), 'primary regular (min_games>=5)'),
    'primary_early': block(L.primary & (L.early == True), 'primary early (min_games<5)'),
    'development_2025_26_all': block(L.development, '2025-26 development all'),
    'development_non_early': block(L.development & (L.early == False), '2025-26 regular'),
    'development_early': block(L.development & (L.early == True), '2025-26 early'),
}

# power from observed day-level variance on primary non-early ask>=.80
def power_needed(df, delta=.04):
    d = df[df.a >= FLOOR]
    if d.day.nunique() < 2: return dict(note='too few days')
    by = d.groupby('day').agg(sy=('y', 'sum'), sa=('a', 'sum'), n=('y', 'size'))
    # weighted sd of day (hit-ask)
    dh = (by.sy - by.sa) / by.n
    # effective: bootstrap SE
    rng = np.random.default_rng(SEED); ix = rng.integers(0, len(by), (B, len(by)))
    ds = ((by.sy.values - by.sa.values)[ix].sum(1)) / by.n.values[ix].sum(1)
    se = float(ds.std())
    # SE scales ~ 1/sqrt(n_days) if days are similar; observed se at current n_days
    n0 = len(by); se1 = se * math.sqrt(n0)
    # one-sided 90% test (z_a=1.2816) + 80% power (z_b=0.8416)
    z = 1.28155156554 + 0.84162123357
    n_days_04 = int(math.ceil((z * se1 / 0.04) ** 2))
    n_days_03 = int(math.ceil((z * se1 / 0.03) ** 2))
    n_days_05 = int(math.ceil((z * se1 / 0.05) ** 2))
    legs_per_day = float(by.n.mean())
    return dict(n_days_obs=n0, n_legs_obs=int(len(d)), se_hit_minus_ask=round(se, 4),
                sigma_day=round(se1, 4), legs_per_day=round(legs_per_day, 1),
                n_days_80pct_power_3pt=n_days_03, n_days_80pct_power_4pt=n_days_04, n_days_80pct_power_5pt=n_days_05,
                n_legs_80pct_power_3pt=int(round(n_days_03 * legs_per_day)),
                n_legs_80pct_power_4pt=int(round(n_days_04 * legs_per_day)),
                n_legs_80pct_power_5pt=int(round(n_days_05 * legs_per_day)),
                rule_floor_days=14, rule_floor_legs=100)

out['power'] = {fam: power_needed(L[L.primary & (L.early == False) & (L.family == fam)]) for fam in ('spread', 'ml', 'total')}
# also power on primary all (more days early in November)
out['power_primary_all'] = {fam: power_needed(L[L.primary & (L.family == fam)]) for fam in ('spread', 'ml', 'total')}

# ---------- chalk_capture Dec 2-3 (already examined; TOO SHORT; show only) ----------
S = {}
for line in open(f'{SD}/chalk_capture/data/settled.jsonl'):
    if line.strip():
        r = json.loads(line); S[r['ticker']] = r

def readgz(p):
    with gzip.open(p, 'rt') as f:
        for line in f:
            if line.strip(): yield json.loads(line)

best = {}
horizon = 5.0
for fp in sorted(glob.glob(f'{SD}/chalk_capture/data/snap_*.jsonl.gz')):
    for r in readgz(fp):
        if r.get('sport') != 'CBB' or r['ticker'] not in S: continue
        k = (r['ticker'], r['side'])
        if k not in best or abs(r['hours_to_occ'] - horizon) < abs(best[k]['hours_to_occ'] - horizon):
            best[k] = r
ch = []
for (t, side), r in best.items():
    s = S[t]; v = 1.0 if s['result'] == 'yes' else 0.0 if s['result'] == 'no' else None
    if v is None: continue
    y = v if side == 'yes' else 1 - v
    # ask on the snap is already the side's ask (capture writes side-specific ask)
    ev = r.get('event') or t.rsplit('-', 1)[0]
    ch.append(dict(family={'SPREAD': 'spread', 'GAME': 'ml', 'TOTAL': 'total'}.get(r['mtype']), side=side, a=float(r['ask']), y=float(y),
                   day=r['occ'][:10], game='CBB:' + ev, early=False, phase='chalk', ticker=t))
C = pd.DataFrame(ch)
# occ is UTC; convert to PT date of occurrence? capture report uses occ[:10] which is UTC date. Use PT from occ.
if len(C):
    C['day'] = pd.to_datetime(C.day, utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
    # temporarily park chalk rows stats without mixing into L
    def stat_ch(df, seed=SEED + 9):
        if len(df) == 0: return dict(n_legs=0)
        days = sorted(df.day.unique()); hit, ask = float(df.y.mean()), float(df.a.mean()); rr = float((df.y - df.a - FEE(df.a)).mean())
        by = df.groupby('day').agg(sy=('y', 'sum'), sa=('a', 'sum'), sr=('r', 'sum'), n=('y', 'size')) if 'r' in df else df.assign(r=df.y - df.a - FEE(df.a)).groupby('day').agg(sy=('y', 'sum'), sa=('a', 'sum'), sr=('r', 'sum'), n=('y', 'size'))
        rng = np.random.default_rng(seed)
        if len(by) == 1:
            return dict(n_legs=int(len(df)), n_games=int(df.game.nunique()), n_days=1, date_min=days[0], date_max=days[-1], too_short_idea56=True,
                        mean_ask=round(ask, 4), hit=round(hit, 4), hit_minus_ask=round(hit - ask, 4), hit_minus_ask_ci95=None, fee_r=round(rr, 4), note='1 day: no day-cluster CI')
        ix = rng.integers(0, len(by), (B, len(by))); Y, A, R_, N = by.sy.values[ix], by.sa.values[ix], by.sr.values[ix], by.n.values[ix]
        ds, rs = (Y - A).sum(1) / N.sum(1), R_.sum(1) / N.sum(1)
        return dict(n_legs=int(len(df)), n_games=int(df.game.nunique()), n_days=int(len(days)), date_min=days[0], date_max=days[-1], too_short_idea56=len(days) < 14,
                    mean_ask=round(ask, 4), hit=round(hit, 4), hit_minus_ask=round(hit - ask, 4),
                    hit_minus_ask_ci95=[round(float(np.percentile(ds, 2.5)), 4), round(float(np.percentile(ds, 97.5)), 4)],
                    fee_r=round(rr, 4), fee_r_ci95=[round(float(np.percentile(rs, 2.5)), 4), round(float(np.percentile(rs, 97.5)), 4)])
    chalk = {}
    for fam in ('spread', 'ml', 'total'):
        d = C[C.family == fam]
        chalk[fam] = {'ask_ge_080': stat_ch(d[d.a >= FLOOR]), 'ask_ge_090': stat_ch(d[d.a >= .90])}
    out['chalk_dec02_03'] = chalk
else:
    out['chalk_dec02_03'] = dict(n=0)

# ---------- exp147 placed ticket CBB mbb (selection-biased) ----------
tix = json.load(open(f'{SD}/exp147_ticket_legs.json'))
el = []
for t in tix:
    for l in t['legs']:
        tk = l['leg']
        if not tk.startswith(('KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL')): continue
        if l.get('ask') is None or l.get('res') not in ('yes', 'no'): continue
        fam = 'ml' if 'GAME' in tk.split('-')[0] else 'spread' if 'SPREAD' in tk.split('-')[0] else 'total'
        y = 1.0 if l['res'] == l['side'] else 0.0
        el.append(dict(family=fam, a=float(l['ask']), y=y, day=t['night'], game=l.get('event') or tk.rsplit('-', 1)[0], barred=t.get('barred', False), side=l['side']))
E = pd.DataFrame(el)
eout = {}
if len(E):
    E['r'] = E.y - E.a - FEE(E.a)
    for fam in ('spread', 'ml', 'total'):
        d = E[(E.family == fam) & (~E.barred) & (E.a >= FLOOR)]
        # reuse stat by renaming
        tmp = d.rename(columns={'game': 'game'}).assign(early=np.nan, phase='ticket')
        # days may be few
        if len(tmp) == 0:
            eout[fam] = dict(n_legs=0); continue
        days = sorted(tmp.day.unique())
        hit, ask, rr = float(tmp.y.mean()), float(tmp.a.mean()), float(tmp.r.mean())
        by = tmp.groupby('day').agg(sy=('y', 'sum'), sa=('a', 'sum'), sr=('r', 'sum'), n=('y', 'size'))
        rec = dict(n_legs=int(len(tmp)), n_games=int(tmp.game.nunique()), n_days=int(len(days)), date_min=days[0], date_max=days[-1],
                   too_short_idea56=len(days) < 14, mean_ask=round(ask, 4), hit=round(hit, 4), hit_minus_ask=round(hit - ask, 4), fee_r=round(rr, 4), note='selection-biased placed tickets; stored ask used as-is')
        if len(by) >= 2:
            rng = np.random.default_rng(SEED + 11); ix = rng.integers(0, len(by), (B, len(by)))
            ds = (by.sy.values[ix] - by.sa.values[ix]).sum(1) / by.n.values[ix].sum(1)
            rec['hit_minus_ask_ci95'] = [round(float(np.percentile(ds, 2.5)), 4), round(float(np.percentile(ds, 97.5)), 4)]
        eout[fam] = rec
out['exp147_placed_cbb'] = eout

# fill sweep12 if needed
if out.get('verify_sweep12', {}).get('match') == 'see_recompute':
    # inspect first row more carefully
    r0 = sw[0]
    out['verify_sweep12']['sample_keys'] = list(r0.keys())
    # try common patterns
    nca = [r for r in sw if 'NCAAMB' in str(r) or str(r.get('sport','')).lower() in ('cbb','ncaamb')]
    out['verify_sweep12']['n_ncaamb_rows'] = len(nca)
    if nca:
        # compute
        hs, aas = [], []
        for r in nca:
            side = str(r.get('side') or 'yes').lower()
            a = r.get('ask') if isinstance(r.get('ask'), (int, float)) else r.get('live_ask')
            y = r.get('y') if r.get('y') in (0, 1) else (1.0 if r.get('result') == side else 0.0 if r.get('result') in ('yes', 'no') else None)
            if a and y is not None:
                aas.append(a); hs.append(y)
        if aas:
            out['verify_sweep12'].update(dict(n=len(aas), hit=round(float(np.mean(hs)), 3), mean_ask=round(float(np.mean(aas)), 3),
                                              match=len(aas) == 84 and abs(np.mean(hs) - .798) < .0005 and abs(np.mean(aas) - .850) < .0005))

json.dump(out, open(f'{SD}/exp166_cbb_ask_check_results.json', 'w'), indent=1, default=str)
print('done')
