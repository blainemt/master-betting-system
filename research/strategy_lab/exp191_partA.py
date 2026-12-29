"""Exp 191 Part A (IDEA-248). Spec exp191_SPEC_exploratory.md (hash-locked before this ran). Scout 191/192 method re-run (read-only)."""
import json, glob, os, collections, numpy as np, pandas as pd
from scipy.stats import nbinom
from scipy.optimize import minimize_scalar
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; B = 2000; SEED = 248; os.chdir(R)
OUT = dict(spec_sha256=open(f'{SD}/exp191_SHA256_spec.txt').read().split()[0])
def sf(k, mu, r): return nbinom.sf(np.asarray(k) - 1, r, r / (r + np.asarray(mu)))
def solve_mu_v(line, p, r):
    k = np.floor(np.asarray(line, float)) + 1; p = np.asarray(p, float); lo = np.full(len(k), 0.01); hi = np.full(len(k), 600.0)
    for _ in range(50):
        m = (lo + hi) / 2; up = sf(k, m, r) < p; lo = np.where(up, m, lo); hi = np.where(up, hi, m)
    m = (lo + hi) / 2; return np.where(np.abs(sf(k, m, r) - p) < 1e-3, m, np.nan)
def gapci(x, ecol='e', gcol='gid', seed=SEED):
    """mean of ecol (fraction) with game-clustered bootstrap, returns pp."""
    if len(x) == 0: return dict(n_legs=0)
    g = x.groupby(gcol)[ecol]; S = g.sum().values; N = g.size().values; n = len(S); gap = S.sum() / N.sum()
    if n < 2: return dict(n_legs=int(len(x)), n_games=n, gap_pp=round(float(gap) * 100, 3), CI95=None)
    rng = np.random.default_rng(seed); idx = rng.integers(n, size=(B, n)); o = S[idx].sum(1) / N[idx].sum(1)
    return dict(n_legs=int(len(x)), n_games=int(n), gap_pp=round(float(gap) * 100, 3), CI95=[round(float(np.percentile(o, 2.5)) * 100, 3), round(float(np.percentile(o, 97.5)) * 100, 3)])
# ---------------- A1: 2025 test, scout 191/192 method ----------------
q = pd.read_pickle('data/engine/quotes_nfl.pkl'); q = q[q.modal]
frames = []; RFIT = {}
EDGES = [0, 30, 45, 60, 80, 999]
for mk, grp, offs in (('player_receptions', 'receptions', range(1, 5)), ('player_reception_yds', 'yardage', range(5, 41, 5)), ('player_rush_yds', 'yardage', range(5, 41, 5))):
    d = q[q.market == mk].groupby(['gid', 'pid']).agg(season=('season', 'first'), date=('date', 'first'), line=('line', 'first'), actual=('actual', 'first'), p=('p_over_nv', 'mean')).reset_index()
    d = d[d.actual.notna() & (d.p > 0.02) & (d.p < 0.98) & (d.actual >= 0)].copy()
    tr = d[d.season <= 2024]; te = d[d.season == 2025].copy()
    if mk == 'player_receptions':
        def nll(lr):
            r = np.exp(lr); mu = solve_mu_v(tr.line.values, tr.p.values, r); ok = ~np.isnan(mu)
            return -nbinom.logpmf(tr.actual.values[ok].astype(int), r, r / (r + mu[ok])).mean()
        r0 = float(np.exp(minimize_scalar(nll, bounds=(np.log(0.3), np.log(500)), method='bounded').x)); RFIT[mk] = r0
        te['r'] = r0; te['b'] = 'single'
    else:
        d['b'] = pd.cut(d.line, EDGES, right=False); tr = d[d.season <= 2024]; te = d[d.season == 2025].copy(); R_ = {}
        for b, g in tr.groupby('b', observed=True):
            def nll(lr):
                r = np.exp(lr); mu = solve_mu_v(g.line.values, g.p.values, r); ok = ~np.isnan(mu)
                return -nbinom.logpmf(g.actual.values[ok].astype(int), r, r / (r + mu[ok])).mean()
            R_[b] = float(np.exp(minimize_scalar(nll, bounds=(np.log(0.2), np.log(500)), method='bounded').x))
        RFIT[mk] = {str(k): round(v, 3) for k, v in R_.items()}
        te['b'] = pd.cut(te.line, EDGES, right=False); te = te[te.b.isin(list(R_))].copy(); te['r'] = te.b.map(R_).astype(float)
    te['mu'] = solve_mu_v(te.line.values, te.p.values, te.r.values); te = te[te.mu.notna()]
    for off in offs:
        t = te.copy(); t['thr'] = np.floor(t.line) + 1 - off; t = t[t.thr >= 1]; t['pm'] = sf(t.thr.values, t.mu.values, t.r.values); t['y'] = (t.actual >= t.thr).astype(int); t['off'] = off; t['market'] = mk; t['grp'] = grp; frames.append(t)
A = pd.concat(frames); A = A[(A.pm >= 0.80) & (A.pm < 0.999)].copy(); A['e'] = A.y - A.pm; A['b'] = A.b.astype(str)
A['pb'] = pd.cut(A.pm, [0.80, 0.85, 0.90, 0.95, 1.0], right=False).astype(str)
def info(x): return dict(date_min=str(x.date.min())[:10], date_max=str(x.date.max())[:10], n_days=int(x.date.nunique()), n_games=int(x.gid.nunique()), n_legs=int(len(x)))
Y = A[A.grp == 'yardage']; O = A[A.grp == 'receptions']
prim = dict(**info(Y), mean_p=round(float(Y.pm.mean()), 4), hit=round(float(Y.y.mean()), 4), **{k: v for k, v in gapci(Y).items() if k not in ('n_legs', 'n_games')})
prim['PASS'] = bool(prim['gap_pp'] <= -2.0 and prim['CI95'] and prim['CI95'][1] < 0 and prim['n_legs'] >= 300)
OUT['r_fit_2023_24'] = RFIT; OUT['A1_primary_pooled_yardage_p80'] = prim
OUT['A1_by_market'] = {mk: dict(**info(g), mean_p=round(float(g.pm.mean()), 4), hit=round(float(g.y.mean()), 4), **{k: v for k, v in gapci(g).items() if k not in ('n_legs', 'n_games')}) for mk, g in A.groupby('market')}
OUT['A1_by_market_band'] = {f'{mk}|{pb}': dict(**{k: v for k, v in gapci(g).items()}, mean_p=round(float(g.pm.mean()), 4)) for (mk, pb), g in A.groupby(['market', 'pb'])}
OUT['A1_by_group_band'] = {f'{gr}|{pb}': gapci(g) for (gr, pb), g in A.groupby(['grp', 'pb'])}
# matched-band difference yardage - receptions (weights = yardage legs per band), bootstrap over games
games = np.array(sorted(A.gid.unique())); gi = {g: i for i, g in enumerate(games)}; bands = sorted(A.pb.unique())
S = np.zeros((len(games), 2, len(bands))); N = np.zeros_like(S)
for (g, gr, pb), z in A.groupby(['gid', 'grp', 'pb']): S[gi[g], 0 if gr == 'yardage' else 1, bands.index(pb)] = z.e.sum(); N[gi[g], 0 if gr == 'yardage' else 1, bands.index(pb)] = len(z)
W = N[:, 0, :].sum(0); W = W / W.sum()
def diff(idx):
    s = S[idx].sum(0); n = N[idx].sum(0); return ((s[0] / np.maximum(n[0], 1) - s[1] / np.maximum(n[1], 1)) * W).sum() * 100
rng = np.random.default_rng(SEED); o = np.array([diff(rng.integers(len(games), size=len(games))) for _ in range(B)])
OUT['A1_diff_yardage_minus_receptions_matched_bands'] = dict(diff_pp=round(float(diff(np.arange(len(games)))), 3), CI95=[round(float(np.percentile(o, 2.5)), 3), round(float(np.percentile(o, 97.5)), 3)], bands=bands, yard_weights=[round(float(w), 3) for w in W], **{k: v for k, v in info(A).items()})
OUT['A1_scout192_mainline_bucket'] = {f'{mk}|{b}': dict(**{k: v for k, v in gapci(g).items()}, mean_p=round(float(g.pm.mean()), 4)) for (mk, b), g in Y.groupby(['market', 'b'])}
V = Y[(Y.market == 'player_rush_yds') & (Y.b == '[80, 999)')]
v = dict(**info(V), mean_p=round(float(V.pm.mean()), 4), hit=round(float(V.y.mean()), 4), **{k: x for k, x in gapci(V).items() if k not in ('n_legs', 'n_games')}); ci = v['CI95']
v['flag'] = 'TOO THIN' if (v['n_legs'] < 300 or (ci and ci[1] - ci[0] > 10)) else 'ok'; OUT['V248a_rush_main_80plus_p80'] = v
# ---------------- A2: 2026 k_legs ----------------
K = pd.read_parquet('research/mass_search/data/k_legs.parquet'); K = K[(K.league == 'nfl') & K.model_p.notna()].copy(); K['e'] = K.y - K.model_p
K['grp'] = K.family.map({'player_reception_yds': 'yardage', 'player_rush_yds': 'yardage', 'player_receptions': 'receptions', 'player_pass_yds': 'pass_yds'}).fillna('game_lines')
K['gcl'] = K.game
def kinfo(x): return dict(date_min=x.day.min(), date_max=x.day.max(), n_days=int(x.day.nunique()), n_games=int(x.game.nunique()))
A2 = {}
for wn, m in (('primary_Nov15_27', K.day <= '2026-11-27'), ('barred_Nov29', (K.day >= '2026-11-28') & (K.day <= '2026-11-29'))):
    for gp in ('yardage', 'receptions', 'pass_yds', 'game_lines'):
        x = K[m & (K.grp == gp) & (K.model_p >= .80)]
        if len(x): A2[f'{wn}|{gp}'] = dict(**kinfo(x), mean_p=round(float(x.model_p.mean()), 4), hit=round(float(x.y.mean()), 4), **{k: v for k, v in gapci(x, gcol='gcl').items() if k not in ('n_games',)}, flag='TOO SHORT (n_days<14)' if x.day.nunique() < 14 else 'ok')
    for fam in ('player_reception_yds', 'player_rush_yds'):
        x = K[m & (K.family == fam) & (K.model_p >= .80)]
        if len(x): A2[f'{wn}|{fam}'] = dict(**kinfo(x), mean_p=round(float(x.model_p.mean()), 4), hit=round(float(x.y.mean()), 4), **{k: v for k, v in gapci(x, gcol='gcl').items() if k not in ('n_games',)})
OUT['A2_k_legs_2026'] = A2
yx = A2.get('primary_Nov15_27|yardage'); OUT['A2_confirmation'] = ('CONFIRMED' if yx and yx['gap_pp'] <= -2 and yx['CI95'] and yx['CI95'][1] < 0 else 'NOT CONFIRMED') + ('; TOO SHORT' if yx and yx['n_days'] < 14 else '')
OUT['k_legs_nfl_families_seen'] = sorted(K.family.unique().tolist())
# ---------------- A3: receipts what-if ----------------
rows = [json.loads(l) for l in open('data/real_kalshi_combos.jsonl')]
o2t = {}
for r in rows:
    oid = r.get('order_id'); t = r.get('ticker') or r.get('market_ticker') or r.get('mve')
    if oid and t and str(t).startswith('KXMVE'): o2t.setdefault(oid, t)
gr = {}  # mve ticker -> (missed set, voided set, complete)
for r in rows:
    if r.get('event') == 'missed_legs_final_regrade' and r.get('graded_complete'):
        gr[r['ticker']] = ({(m['ticker'], m['side']) for m in r.get('missed_legs_final', [])}, {(m['ticker'], m['side']) for m in r.get('voided_legs', [])})
tick = {}
for f in sorted(glob.glob('data/real_bets/*.json')):
    try: x = json.load(open(f))
    except Exception: continue
    if not isinstance(x, dict) or not isinstance(x.get('legs'), list): continue
    oid = x.get('order_id')
    if not oid or oid in tick: continue
    t = x.get('ticker') or x.get('market_ticker') or o2t.get(oid)
    nf = [g for g in x['legs'] if isinstance(g, dict) and 'KXNFL' in str(g.get('ticker', ''))]
    if nf: tick[oid] = dict(file=os.path.basename(f), mve=t, legs=x['legs'], placed=x.get('placed', True))
KY = {}
_kall = pd.read_parquet('research/mass_search/data/k_legs.parquet')
for r in _kall[_kall.league == 'nfl'].itertuples(): KY[(r.ticker, r.side)] = r.y
LEG = []; unresolved = 0; tickets_used = 0; stats = collections.Counter()
for oid, t in tick.items():
    nfl = [g for g in t['legs'] if 'KXNFL' in str(g.get('ticker', '')) and any(d in g['ticker'] for d in ('26NOV29', '26NOV30'))]
    if not nfl: continue
    tickets_used += 1
    for g in t['legs']:
        tk = g.get('ticker', ''); side = g.get('side'); p = g.get('model_p') if g.get('model_p') is not None else g.get('est')
        if p is None: continue
        yy = KY.get((tk, side))
        isn = ('KXNFL' in tk and any(d in tk for d in ('26NOV29', '26NOV30')))
        if isn and yy is None: unresolved += 1
        LEG.append(dict(oid=oid, ticker=tk, side=side, p=float(p), nfl=isn, y=(np.nan if yy is None else int(yy)), market=tk.split('-')[0]))
L = pd.DataFrame(LEG); N = L[L.nfl].copy(); N['yard'] = N.market.isin(['KXNFLRECYDS', 'KXNFLRSHYDS'])
res = dict(tickets_with_NFL_Nov29_30_legs=tickets_used, nfl_legs_without_k_legs_outcome=unresolved, nfl_leg_rows=int(len(N)), unique_nfl_legs=int(N.drop_duplicates(['ticker', 'side']).shape[0]), markets=N.market.value_counts().to_dict())
Y3 = N[N.yard]; res.update(yardage_leg_rows=int(len(Y3)), yardage_unique=int(Y3.drop_duplicates(['ticker', 'side']).shape[0]), yardage_leg_rows_with_outcome=int(Y3.y.notna().sum()), yardage_actual_misses=int((Y3.y == 0).sum()), yardage_E_miss_model_p=round(float((1 - Y3.p).sum()), 3),
                                    delta_E_miss_leg_sum_at_minus2pp=round(0.02 * len(Y3), 3), delta_E_miss_p_clip=round(float((np.minimum(Y3.p, .02 + 0) * 0).sum()), 3))
Y3u = Y3.drop_duplicates(['ticker', 'side']); Y3o = Y3u[Y3u.y.notna()]; res['yardage_unique_with_outcome'] = int(len(Y3o)); res['yardage_unique_hit_minus_model_p_pp'] = round(float((Y3o.y - Y3o.p).mean() * 100), 2); res['yardage_unique_p80_n'] = int((Y3o.p >= .8).sum()); res['yardage_unique_p80_hit_minus_p_pp'] = round(float((Y3o[Y3o.p >= .8].y - Y3o[Y3o.p >= .8].p).mean() * 100), 2) if (Y3o.p >= .8).any() else None
# ticket-level approx under independence
tl = []
for oid, z in L.groupby('oid'):
    p0 = z.p.values; p1 = np.where(z.nfl & z.market.isin(['KXNFLRECYDS', 'KXNFLRSHYDS']), p0 - 0.02, p0)
    tl.append((np.prod(p0), np.prod(p1), int((z.nfl & z.market.isin(['KXNFLRECYDS', 'KXNFLRSHYDS'])).sum()), len(z)))
tl = np.array(tl); res['tickets_modeled'] = int(len(tl)); res['sum_P_all_hit_model'] = round(float(tl[:, 0].sum()), 6); res['sum_P_all_hit_haircut'] = round(float(tl[:, 1].sum()), 6)
res['ticket_level_delta_expected_missed_tickets_independence'] = round(float(tl[:, 0].sum() - tl[:, 1].sum()), 6)
res['mean_joint_P_drop_pct'] = round(float(((tl[:, 0] - tl[:, 1]) / np.maximum(tl[:, 0], 1e-12)).mean() * 100), 2)
res['date_min'] = '2026-11-28'; res['date_max'] = '2026-11-30'; res['note'] = 'ALL NFL ticker dates here are 26NOV29/26NOV30 = barred Nov 28-29 window; shown separately only. model_p on these legs is UNCALIBRATED (receipt text). Nov 28 receipts pre-date the Nov 29 tickets.'
OUT['A3_receipts_whatif'] = res
# V-248b
OUT['V248b'] = dict(series_in_receipt_nfl_legs=sorted({g['ticker'].split('-')[0] for t in tick.values() for g in t['legs'] if 'KXNFL' in str(g.get('ticker', ''))}), k_legs_families=OUT['k_legs_nfl_families_seen'],
                    longest_reception='NOT LISTED in receipts or k_legs (no KXNFL*LONG* series seen)' if not any('LONG' in g['ticker'] for t in tick.values() for g in t['legs'] if 'KXNFL' in str(g.get('ticker', ''))) else 'seen',
                    TD_p80=dict(n=int(((N.market == 'KXNFLTD') & (N.p >= .8)).sum()), note='anytime-TD legs at p>=.80; not testable if n<50'))
json.dump(OUT, open(f'{SD}/exp191_partA_results.json', 'w'), indent=1, default=str)
print('R fit', RFIT); print('PRIMARY', json.dumps(prim)); print('BY MARKET', json.dumps(OUT['A1_by_market'])[:1500]); print('GROUP BAND', json.dumps(OUT['A1_by_group_band'])[:2500]); print('DIFF', json.dumps(OUT['A1_diff_yardage_minus_receptions_matched_bands']))
print('V248a', json.dumps(OUT['V248a_rush_main_80plus_p80'])); print('MAINLINE', json.dumps(OUT['A1_scout192_mainline_bucket'])[:2500]); print('A2', json.dumps(A2)[:3500]); print('A2 conf', OUT['A2_confirmation']); print('A3', json.dumps(res)); print('V248b', json.dumps(OUT['V248b']))
