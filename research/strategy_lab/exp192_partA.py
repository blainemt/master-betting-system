"""Exp 192 Part A (IDEA-250). Spec exp192_SPEC_exploratory.md (hash-locked before this ran). Read-only: k_legs, quotes_nfl.pkl, snapshots.db (ro), receipts, candidates."""
import sys, os, re, json, glob, gzip, math, sqlite3, collections, datetime as dt, numpy as np, pandas as pd
from scipy.stats import nbinom
from scipy.optimize import minimize_scalar
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; B = 2000; SEED = 250; os.chdir(R); sys.path.insert(0, SD)
import exp188_lib_join as J
OUT = dict(spec_sha256=open(f'{SD}/exp192_SHA256_spec.txt').read().split()[0])
def sf(k, mu, r): return nbinom.sf(np.asarray(k, float) - 1, r, r / (r + np.asarray(mu)))
def solve_mu_v(line, p, r):
    k = np.floor(np.asarray(line, float)) + 1; p = np.asarray(p, float); lo = np.full(len(k), 0.01); hi = np.full(len(k), 600.0)
    for _ in range(50):
        m = (lo + hi) / 2; up = sf(k, m, r) < p; lo = np.where(up, m, lo); hi = np.where(up, hi, m)
    m = (lo + hi) / 2; return np.where(np.abs(sf(k, m, r) - p) < 1e-3, m, np.nan)
EDGES = [0, 30, 45, 60, 80, 999]
# ---- r fit on 2023-25 ----
q = pd.read_pickle('data/engine/quotes_nfl.pkl'); q = q[q.modal]; RFIT = {}
for mk in ('player_receptions', 'player_reception_yds', 'player_rush_yds'):
    d = q[q.market == mk].groupby(['gid', 'pid']).agg(season=('season', 'first'), line=('line', 'first'), actual=('actual', 'first'), p=('p_over_nv', 'mean')).reset_index()
    d = d[d.actual.notna() & (d.p > 0.02) & (d.p < 0.98) & (d.actual >= 0) & (d.season <= 2025)].copy()
    def fit(g):
        def nll(lr):
            r = np.exp(lr); mu = solve_mu_v(g.line.values, g.p.values, r); ok = ~np.isnan(mu)
            return -nbinom.logpmf(g.actual.values[ok].astype(int), r, r / (r + mu[ok])).mean()
        return float(np.exp(minimize_scalar(nll, bounds=(np.log(0.2), np.log(500)), method='bounded').x))
    if mk == 'player_receptions': RFIT[mk] = fit(d)
    else:
        d['b'] = pd.cut(d.line, EDGES, right=False); RFIT[mk] = {int(b.left): fit(g) for b, g in d.groupby('b', observed=True)}
OUT['r_fit_2023_25'] = {k: (round(v, 3) if not isinstance(v, dict) else {a: round(b, 3) for a, b in v.items()}) for k, v in RFIT.items()}
def r_for(mk, line):
    mk = mk.replace('PROP:', '')
    if mk == 'player_receptions': return RFIT[mk]
    t = RFIT[mk]; ks = sorted(t); b = max([x for x in ks if x <= line], default=ks[0]); return t[b]
# ---- legs ----
K = pd.read_parquet('research/mass_search/data/k_legs.parquet'); K = K[(K.league == 'nfl') & K.family.isin(['player_receptions', 'player_reception_yds', 'player_rush_yds', 'player_pass_yds'])].copy()
K['event_id'] = K.event_id.astype(str); eids = sorted(K.event_id.unique())
c = sqlite3.connect(f'file:{R}/data/snapshots.db?mode=ro', uri=True, timeout=60)
EV = {}
for r in c.execute(f"select event_id,start_utc,home_abbr,away_abbr from event_snapshot where league='nfl' and event_id in ({','.join('?'*len(eids))}) group by event_id", eids): EV[r[0]] = dict(start=dt.datetime.fromisoformat(r[1].replace('Z', '+00:00')), home=r[2], away=r[3])
K['start'] = K.event_id.map(lambda e: EV.get(e, {}).get('start')); K['freeze'] = [s - dt.timedelta(hours=h) if s is not None else None for s, h in zip(K.start, K.tts_h)]
MK = {'player_receptions': 'PROP:player_receptions', 'player_reception_yds': 'PROP:player_reception_yds', 'player_rush_yds': 'PROP:player_rush_yds'}
rows = []
for chunk in [eids[i:i + 6] for i in range(0, len(eids), 6)]:
    rows += c.execute(f"select source,event_id,market,player,selection,line,price,fetched_at from line_snapshot where league='nfl' and event_id in ({','.join('?'*len(chunk))}) and market in ({','.join('?'*3)}) and source in ('Pinnacle','Bovada','FanDuel')", chunk + list(MK.values())).fetchall()
BK = pd.DataFrame(rows, columns=['source', 'event_id', 'market', 'player', 'selection', 'line', 'price', 'fetched_at']); BK['t'] = pd.to_datetime(BK.fetched_at, utc=True)
OUT['book_rows_read'] = int(len(BK)); OUT['book_rows_by_market'] = BK.market.value_counts().to_dict()
# consensus per (event, market, player): latest pre-freeze per source/line, power devig, modal line
frz = K.drop_duplicates('event_id').set_index('event_id').freeze.to_dict(); cons = {}
for (eid, mk), g in BK.groupby(['event_id', 'market']):
    fz = frz.get(eid)
    if fz is None: continue
    g = g[g.t <= pd.Timestamp(fz)]
    if g.empty: continue
    g = g.sort_values('t').groupby(['source', 'player', 'line', 'selection'], as_index=False).last()
    ov = g[g.selection == 'over'].set_index(['source', 'player', 'line']).price; un = g[g.selection == 'under'].set_index(['source', 'player', 'line']).price; idx = ov.index.intersection(un.index)
    P = pd.DataFrame(dict(po=[J.amer_to_p(ov[i]) for i in idx], pu=[J.amer_to_p(un[i]) for i in idx]), index=idx).reset_index()
    if P.empty: continue
    P['p'] = [J.pw(a / (a + b), b / (a + b)) if False else (a / (a + b)) for a, b in zip(P.po, P.pu)]
    # power devig as Exp 188: pw(a,b) with a,b implied probs; use pw(po, pu)
    P['p'] = [J.pw(a, b) for a, b in zip(P.po, P.pu)]
    for pl, gp in P.groupby('player'):
        cnt = gp.groupby('line').source.nunique(); gp = gp.assign(n=gp.line.map(cnt)); top = gp[gp.n == gp.n.max()]
        ln = top.assign(dist=(top.groupby('line').p.transform('mean') - .5).abs()).sort_values('dist').line.iloc[0]; sel = gp[gp.line == ln]
        cons[(eid, mk, pl)] = (float(ln), float(sel.p.mean()), int(sel.source.nunique()))
keymap = collections.defaultdict(lambda: collections.defaultdict(list))
for (eid, mk, pl), v in cons.items():
    for kk in J.name_keys(pl): keymap[(eid, mk)][kk].append(pl)
def match(eid, mk, name):
    cand = set()
    for kk in J.name_keys(name): cand |= set(keymap[(eid, mk)].get(kk, []))
    return list(cand)[0] if len(cand) == 1 else (None if not cand else 'AMBIG')
res = []
for r in K.itertuples():
    if r.family == 'player_pass_yds' or r.freeze is None: res.append((np.nan, 'nobook')); continue
    mk = MK[r.family]; pl = match(r.event_id, mk, r.player)
    if pl is None or pl == 'AMBIG': res.append((np.nan, 'ambig' if pl == 'AMBIG' else 'nomatch')); continue
    ln, po, ns = cons[(r.event_id, mk, pl)]; rr = r_for(mk, ln); mu = solve_mu_v([ln], [po], rr)[0]
    if np.isnan(mu): res.append((np.nan, 'musolve')); continue
    kk = r.threshold if float(r.threshold).is_integer() else math.floor(r.threshold) + 1; py = float(sf([kk], [mu], rr)[0]); res.append((py if r.side == 'yes' else 1 - py, 'ok'))
K['scout_p'] = [x[0] for x in res]; K['scout_status'] = [x[1] for x in res]
OUT['scout_join_status_all_days'] = K.scout_status.value_counts().to_dict()
cand_legs = K[K.family.isin(MK)]; OUT['scout_join_rate_receptions_yards'] = round(float((cand_legs.scout_status == 'ok').mean()), 4)
K['grp'] = np.where(K.family == 'player_receptions', 'REC', np.where(K.family == 'player_pass_yds', 'PASS', 'YARD'))
# ---- evaluation ----
def gapci(x, pcol, seed=SEED):
    if len(x) == 0: return dict(n_legs=0)
    e = (x.y - x[pcol]); g = e.groupby(x.game); S_ = g.sum().values; N_ = g.size().values; n = len(S_); m = S_.sum() / N_.sum(); ci = None
    if n >= 2: rng = np.random.default_rng(seed); ix = rng.integers(n, size=(B, n)); o = S_[ix].sum(1) / N_[ix].sum(1); ci = [round(float(np.percentile(o, 2.5)) * 100, 2), round(float(np.percentile(o, 97.5)) * 100, 2)]
    return dict(n_legs=int(len(x)), n_games=int(n), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max(), mean_p=round(float(x[pcol].mean()), 4), hit=round(float(x.y.mean()), 4), gap_pp=round(float(m) * 100, 2), CI95=ci, flag='TOO SHORT (n_days<14)' if x.day.nunique() < 14 else 'ok')
K['p_a'] = K.model_p; K['p_b'] = K.scout_p; K['p_c'] = K.scout_p - 0.02; K['p_d'] = np.minimum(K.p_a, K.p_c); K['p_e'] = K.p_a - 0.02; K['p_ep'] = np.where(K.grp == 'REC', K.p_a - 0.02, K.p_a)
VAR = ['a', 'b', 'c', 'd', 'e', 'ep']; W = {'primary_Nov15_27': K.day <= '2026-11-27', 'barred_Nov29': K.day >= '2026-11-28'}
base = K[K.p_a.notna() & K.grp.isin(['REC', 'YARD'])].copy(); OUT['served_p_notna_legs_by_group'] = base.groupby('grp').size().to_dict()
Aout = {}
for wn, m in W.items():
    X = base[m.reindex(base.index)]; sc = X[X.scout_p.notna()]
    o = dict(legs_with_served=int(len(X)), legs_with_served_and_scout=int(len(sc)))
    M = sc[sc.p_a >= .80]; o['matched_view'] = {v: gapci(M, f'p_{v}') for v in VAR}; o['matched_view_by_group'] = {gr: {v: gapci(M[M.grp == gr], f'p_{v}') for v in VAR} for gr in ('REC', 'YARD')}
    o['own_selection_view'] = {v: gapci(sc[sc[f'p_{v}'] >= .80], f'p_{v}') for v in VAR}; o['own_selection_by_group'] = {gr: {v: gapci(sc[(sc.grp == gr) & (sc[f'p_{v}'] >= .80)], f'p_{v}') for v in VAR} for gr in ('REC', 'YARD')}
    o['served_only_p80_all_with_served'] = {gr: gapci(X[(X.grp == gr) & (X.p_a >= .80)], 'p_a') for gr in ('REC', 'YARD')}
    o['pass_gaps'] = {v: None for v in ()}
    Aout[wn] = o
OUT['A'] = Aout
d_own = Aout['primary_Nov15_27']['own_selection_view']['d']
if OUT['scout_join_rate_receptions_yards'] < .5: OUT['PASS_IDEA250'] = dict(verdict='UNTESTABLE (scout join < 50%)')
else: OUT['PASS_IDEA250'] = dict(variant='d own-selection Nov 15-27', gap_pp=d_own.get('gap_pp'), CI95=d_own.get('CI95'), n_legs=d_own.get('n_legs'), n_games=d_own.get('n_games'), n_days=d_own.get('n_days'), date_min=d_own.get('date_min'), date_max=d_own.get('date_max'),
                                  PASS=bool(d_own.get('n_legs', 0) > 0 and abs(d_own['gap_pp']) <= 3.0 and d_own['CI95'] and d_own['CI95'][0] <= 0 <= d_own['CI95'][1]), flag=d_own.get('flag'))
# ---- V-250a / V-250b ----
K['pt'] = K.start.map(lambda s: s.astimezone(dt.timezone(dt.timedelta(hours=-8))) if s is not None else None)
K['sun_late'] = K.pt.map(lambda t: bool(t is not None and t.weekday() == 6 and t.hour >= 13)); K['sunday'] = K.pt.map(lambda t: bool(t is not None and t.weekday() == 6))
R80 = K[(K.grp == 'REC') & (K.p_a >= .80) & K.p_a.notna()]
OUT['V250a_receptions_p80_served'] = {f'{wn}|{nm}': gapci(R80[m.reindex(R80.index) & msk], 'p_a') for wn, m in W.items() for nm, msk in (('sunday_late', R80.sun_late), ('sunday_early_or_other', ~R80.sun_late))}
# fav/dog
mlrows = []
for chunk in [eids[i:i + 6] for i in range(0, len(eids), 6)]:
    mlrows += c.execute(f"select source,event_id,selection,price,fetched_at from line_snapshot where league='nfl' and market='ML' and source='Pinnacle' and event_id in ({','.join('?'*len(chunk))})", chunk).fetchall()
ML = pd.DataFrame(mlrows, columns=['source', 'event_id', 'selection', 'price', 'fetched_at']); ML['t'] = pd.to_datetime(ML.fetched_at, utc=True); fav = {}
for eid, g in ML.groupby('event_id'):
    fz = frz.get(eid)
    if fz is None: continue
    g = g[g.t <= pd.Timestamp(fz)]
    if g.empty: continue
    g = g.sort_values('t').groupby('selection').last()
    if 'home' in g.index and 'away' in g.index:
        ph, pa = J.amer_to_p(g.loc['home', 'price']), J.amer_to_p(g.loc['away', 'price']); fav[eid] = ph / (ph + pa)
def team_of(r):
    e = EV.get(r.event_id); seg = r.ticker.split('-')[2] if len(r.ticker.split('-')) > 2 else ''
    if not e: return None
    for ab in (e['home'], e['away']):
        if seg.startswith(ab) or seg.startswith(J.canon('nba', ab)): return 'home' if ab == e['home'] else 'away'
    return None
K['team_side'] = [team_of(r) for r in K.itertuples()]; K['phome'] = K.event_id.map(fav)
K['fav'] = [None if (ts is None or ph != ph) else (ts == 'home') == (ph > .5) for ts, ph in zip(K.team_side, K.phome)]
F80 = K[(K.grp.isin(['REC', 'YARD'])) & (K.p_a >= .80) & K.p_a.notna() & K.fav.notna()]
OUT['V250b_fav_vs_dog_served_p80'] = {f'{wn}|{gr}|{"fav" if f else "dog"}': gapci(F80[m.reindex(F80.index) & (F80.grp == gr) & (F80.fav == f)], 'p_a') for wn, m in W.items() for gr in ('REC', 'YARD') for f in (True, False)}
OUT['V250b_fav_coverage'] = dict(legs_p80=int(((K.grp.isin(['REC', 'YARD'])) & (K.p_a >= .80)).sum()), with_fav=int(len(F80)))
# ---- receipts step ----
rowsj = [json.loads(l) for l in open('data/real_kalshi_combos.jsonl')]; oid_known = {r.get('order_id') for r in rowsj if r.get('order_id')}
tick = {}
for f in sorted(glob.glob('data/real_bets/*.json')):
    try: x = json.load(open(f))
    except Exception: continue
    if not isinstance(x, dict) or not isinstance(x.get('legs'), list) or not x.get('order_id') or x['order_id'] in tick: continue
    if any('KXNFL' in str(g.get('ticker', '')) and any(dd in g['ticker'] for dd in ('26NOV29', '26NOV30')) for g in x['legs'] if isinstance(g, dict)): tick[x['order_id']] = x
legs = {}
for oid, x in tick.items():
    for g in x['legs']:
        tk = g.get('ticker', '')
        if 'KXNFL' in tk and any(dd in tk for dd in ('26NOV29', '26NOV30')):
            key = (tk, g.get('side')); p = g.get('model_p'); ask = g.get('live_ask') if g.get('live_ask') is not None else g.get('market_ask')
            legs.setdefault(key, dict(ticker=tk, side=g.get('side'), served=None if p is None else float(p), ask=None if ask is None else float(ask), tickets=set()))['tickets'].add(oid)
# candidates map for scout p
cm = {}
for f in sorted(glob.glob('data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-2[0-9]/candidates.json.gz')):
    for r in json.load(gzip.open(f, 'rt'))['candidates_included']:
        if r.get('league') == 'nfl': cm[r['ticker']] = r
fam2 = {'KXNFLRECYDS': 'player_reception_yds', 'KXNFLRSHYDS': 'player_rush_yds', 'KXNFLREC': 'player_receptions', 'KXNFLPASSYDS': 'player_pass_yds'}
L = pd.DataFrame(legs.values()); L['n_tickets'] = L.tickets.map(len); L['series'] = L.ticker.str.split('-').str[0]
def leg_scout(row):
    r = cm.get(row.ticker)
    if r is None or fam2.get(row.series) in (None, 'player_pass_yds'): return np.nan
    mk = MK[fam2[row.series]]; eid = str(r.get('event_id')); fz = frz.get(eid)
    if fz is None: return np.nan
    pl = match(eid, mk, r.get('player_norm') or r.get('player') or '')
    if pl in (None, 'AMBIG'): return np.nan
    ln, po, ns = cons[(eid, mk, pl)]; rr = r_for(mk, ln); mu = solve_mu_v([ln], [po], rr)[0]
    if np.isnan(mu): return np.nan
    thr = r.get('threshold'); thr = float(thr) if thr is not None else float(row.ticker.split('-')[-1]); kk = thr if float(thr).is_integer() else math.floor(thr) + 1; py = float(sf([kk], [mu], rr)[0]); return py if row.side == 'yes' else 1 - py
L['scout'] = [leg_scout(r) for r in L.itertuples()]; L['c'] = L.scout - .02; L['d'] = np.minimum(L.served, L.c)
rc = dict(unique_legs=int(len(L)), by_series=L.series.value_counts().to_dict(), legs_with_served=int(L.served.notna().sum()), legs_served_ge80=int((L.served >= .80).sum()), legs_with_scout=int(L.scout.notna().sum()))
rc['clear_d_ge80_strict'] = int((L.d >= .80).sum()); rc['clear_d_ge80_lenient_no_scout_keeps_served'] = int(((np.where(L.d.isna(), L.served, L.d)) >= .80).sum())
rc['served_ge80_but_fail_d_strict'] = int(((L.served >= .80) & ~(L.d >= .80)).sum()); rc['served_ge80_with_scout'] = int(((L.served >= .80) & L.scout.notna()).sum())
rc['daily_plan_p_at_all'] = dict(KXNFLREC_legs=int((L.series == 'KXNFLREC').sum()), of=int(len(L)), note='daily_plan prices only PROP:player_receptions (KXNFLREC); yardage, pass yards and game lines have no daily_plan p')
rc['scout_vs_served_ge80_with_scout'] = dict(mean_served=round(float(L[(L.served >= .8) & L.scout.notna()].served.mean()), 4), mean_scout=round(float(L[(L.served >= .8) & L.scout.notna()].scout.mean()), 4)) if ((L.served >= .8) & L.scout.notna()).any() else None
def build(pool, label):
    pool = pool[pool.ask.notna() & (pool.ask > 0)]; asks = np.sort(pool.ask.values)[::-1]; out = dict(n_legs=int(len(pool)), pool_multiple=None if len(pool) == 0 else round(float(1 / np.prod(asks)), 1))
    for tgt in (50, 100, 250):
        cum = np.cumprod(asks) if len(asks) else np.array([]); need = next((i + 1 for i, v in enumerate(cum) if 1 / v >= tgt), None); out[f'{tgt}x_min_legs_highest_ask_first'] = need; out[f'{tgt}x_buildable'] = bool(need is not None)
    return out
rc['buildability_clear_d_strict'] = build(L[L.d >= .80], 'strict'); rc['buildability_served_ge80_all'] = build(L[L.served >= .80], 'served')
rc['buildability_lenient'] = build(L[np.where(L.d.isna(), L.served, L.d) >= .80], 'lenient')
rc['date_min'] = '2026-11-28'; rc['date_max'] = '2026-11-30'; rc['n_tickets'] = len(tick); rc['n_games'] = len({r.split('-')[1][-6:] for r in L.ticker}); rc['note'] = 'Nov 29/30 NFL ticker dates (barred window), descriptive; served p is the receipt model_p (UNCALIBRATED ranking only); independence assumed in buildability.'
OUT['receipts_step'] = rc
json.dump(OUT, open(f'{SD}/exp192_partA_results.json', 'w'), indent=1, default=str)
def sh(k, v): print(k, json.dumps(v, default=str)[:2300])
sh('R', OUT['r_fit_2023_25']); sh('JOIN', dict(status=OUT['scout_join_status_all_days'], rate=OUT['scout_join_rate_receptions_yards'], books=OUT['book_rows_read'])); sh('PASS', OUT['PASS_IDEA250'])
for wn in W:
    o = Aout[wn]; print('=====', wn, o['legs_with_served'], o['legs_with_served_and_scout']); sh('matched', {v: (x.get('n_legs'), x.get('gap_pp'), x.get('CI95')) for v, x in o['matched_view'].items()}); sh('own', {v: (x.get('n_legs'), x.get('gap_pp'), x.get('CI95')) for v, x in o['own_selection_view'].items()})
    sh('matched_grp', {gr: {v: (x.get('n_legs'), x.get('gap_pp'), x.get('CI95')) for v, x in d.items()} for gr, d in o['matched_view_by_group'].items()}); sh('own_grp', {gr: {v: (x.get('n_legs'), x.get('gap_pp'), x.get('CI95')) for v, x in d.items()} for gr, d in o['own_selection_by_group'].items()}); sh('served_only', o['served_only_p80_all_with_served'])
sh('V250a', {k: (v.get('n_legs'), v.get('gap_pp'), v.get('CI95')) for k, v in OUT['V250a_receptions_p80_served'].items()}); sh('V250b', {k: (v.get('n_legs'), v.get('gap_pp'), v.get('CI95')) for k, v in OUT['V250b_fav_vs_dog_served_p80'].items()}); sh('V250b cov', OUT['V250b_fav_coverage']); sh('RECEIPTS', rc)
