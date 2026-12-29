#!/usr/bin/env python3
"""Exp 51 = Ideas Bot IDEA-82 (NBA alt ladder shape vs Gaussian around the main number) + IDEA-83 (75%+ rungs: juice or far-tail misshape?).
PAPER / READ-ONLY. Sources opened read-only (sqlite mode=ro, query_only): data/master.db pick_log + events (Kalshi NBA SPREAD/TOTAL asks shown
pre-start; event start/teams), data/game_lines.db game_results (finals). No network. Overlap: MR research/alt_factors_2026-11-30 tests factor
families (F1-F4) and a Q-B market step; it has no ladder-shape / distance-from-main test. This does not rerun F1-F4.

Lead counterargument (from the ideas): Kalshi alts = main line + a distribution assumption, so the question is tail/shape, not a mean shift.

PREREG (declared before computing; ONE look):
 Legs: pick_log venue='Kalshi', league='nba', market in {SPREAD, TOTAL}; per leg_key keep the LAST row with shown_at <= start - 15 min
   (start = events.start_utc, else pick_log.start_utc); ask a = venue_price (dollar format, < 1) in (0.03, 0.97).
   Event semantics (verified on a full ladder, MIA-DET 2026-11-14, and by line/ask monotonicity on every dollar-format snapshot):
   SPREAD home L = home handicap: M + L > 0, i.e. M > -L; SPREAD away L: -M + L > 0, i.e. M < L; TOTAL over x: T > x; under x: T < x.
 CORRECTION NOTE (2026-11-30 ~21:25 PT, disclosed): a first run used venue_implied (= ask + unrounded fee) as the ask and the wrong spread
   sign convention ('wins by over'); its SPREAD cells were nonsense and its TOTAL cells were seen. 328 American-odds-format rows
   (shown 10-21..10-28) use a different convention and are dropped. Nothing else (cuts, buckets, window, metrics) was changed after that run.
 Outcome: game_results (event_key nba:<ET date>:<away>@<home>, names lowercased, non-alphanumerics removed; ET date of start, +-1 day);
   fallback events home/away score; disagreements counted. Pushes (equality) dropped.
 Window (primary): Pacific game date (start - 8h) 2026-10-21..2026-11-27. Nov 28-30 excluded from everything.
 Fee (per IDEA): ceil(7a(1-a)) cents + 1 cent. r = (y - a - fee)*100 pts.
 Main number m and ladder SD s, per game x market: least-squares fit of P(M > x) [or P(T > x)] = Phi((m - x)/s) to the HOME/OVER legs with
   0.05 <= a <= 0.95 using a as the probability (needs >= 3 such rungs and s in [3, 40]); games failing this are excluded from shape metrics
   and distance cells (counted). Signed distance of a leg: dist = x - m for '>' events, m - x for '<' events (x = threshold on the M or T
   scale). dist > 0 = tail (harder than the main), dist < 0 = easier.
 IDEA-82 (shape): (i) vs actual results: z = (outcome - m)/s per game x market; report mean z, var z (Gaussian = 1), share |z| > 1.5
   (Gaussian 0.1336) and > 2 (0.0455), game bootstrap B=2000 seed 82 95% CI; plus realized hit rate vs Gaussian-ladder probability
   Phi(-dist/s) by dist bucket. (ii) vs price: fee-adjusted r by signed-distance bucket in points
   (<=-10, (-10,-5], (-5,-2], (-2,2), [2,5), [5,10), >=10), separately SPREAD/TOTAL, game-cluster 95% CI and 90% LCB (10th pct).
 IDEA-83: legs with 0.75 <= a < 0.97. Distance classes on |dist| points, declared now: SPREAD near < 9, mid 9-15, far >= 15;
   TOTAL near < 12, mid 12-20, far >= 20. r by class x market; PRIMARY contrast far - near (pooled markets) with game-cluster 95% CI.
   'Worse on far tails' SUPPORTED if CI upper < 0; 'better' if CI lower > 0; else NOT CONFIRMED. Descriptive baseline (not the look):
   rungs_scored TEST ask>=0.75 cell (n=559, hit .8068 vs ask .8689, 9 days, TOO SHORT).
 IDEA-56 labels on every cell; 'reported positive' only if LCB90 > 0 and n_days >= 14 (report-only).
"""
import os, json, math, re, sqlite3, numpy as np, pandas as pd
from scipy.stats import norm
from scipy.optimize import least_squares
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
def ro(p):
    c = sqlite3.connect(f'file:{p}?mode=ro', uri=True); c.execute('PRAGMA query_only=ON'); return c
m_ = ro(os.path.join(R, 'data/master.db'))
L = pd.read_sql("SELECT leg_key, shown_at, event_id, market, selection, line, venue_price AS a, start_utc AS pl_start FROM pick_log "
                "WHERE venue='Kalshi' AND league='nba' AND market IN ('SPREAD','TOTAL') AND venue_price < 1", m_)
EV = pd.read_sql("SELECT event_id, start_utc, home, away, home_score, away_score FROM events WHERE league='nba'", m_)
GR = pd.read_sql("SELECT event_key, home_score, away_score FROM game_results WHERE sport='NBA'", ro(os.path.join(R, 'data/game_lines.db')))
L = L.merge(EV, on='event_id', how='left'); L['start'] = pd.to_datetime(L.start_utc.fillna(L.pl_start), utc=True, format='ISO8601')
L['shown'] = pd.to_datetime(L.shown_at, utc=True, format='ISO8601')
L = L[L.start.notna() & (L.shown <= L.start - pd.Timedelta(minutes=15))]
L = L.sort_values('shown').groupby('leg_key').tail(1)
L = L[(L.a > 0.03) & (L.a < 0.97)].copy()
L['ptday'] = (L.start - pd.Timedelta(hours=8)).dt.date.astype(str)
L = L[(L.ptday >= '2026-10-21') & (L.ptday <= '2026-11-27')]
nz = lambda s: re.sub(r'[^a-z0-9]', '', str(s).lower())
gr = {r.event_key: (r.home_score, r.away_score) for r in GR.itertuples(index=False)}
def outcome(r):
    et = (r.start - pd.Timedelta(hours=5)).date()
    for dd in (0, -1, 1):
        k = f'nba:{et + pd.Timedelta(days=dd)}:{nz(r.away)}@{nz(r.home)}'
        if k in gr: return gr[k][0], gr[k][1], 'game_results'
    if r.home_score == r.home_score and r.home_score is not None: return r.home_score, r.away_score, 'events'
    return None, None, None
gk = L.drop_duplicates('event_id').set_index('event_id'); sc = {}; dis = 0
for eid, r in gk.iterrows():
    hs, as_, src = outcome(r); sc[eid] = (hs, as_, src)
    if src == 'game_results' and r.home_score == r.home_score and r.home_score is not None and (float(r.home_score) != float(hs) or float(r.away_score) != float(as_)): dis += 1
L['hs'] = L.event_id.map(lambda e: sc[e][0]); L['as_'] = L.event_id.map(lambda e: sc[e][1]); L['src'] = L.event_id.map(lambda e: sc[e][2])
L = L[L.hs.notna()].copy(); L['M'] = L.hs.astype(float) - L.as_.astype(float); L['TT'] = L.hs.astype(float) + L.as_.astype(float)
sp = L.market == 'SPREAD'
L['x'] = np.where(sp & (L.selection == 'home'), -L.line, L.line).astype(float)
L['isgt'] = np.where(sp, L.selection == 'home', L.selection == 'over')
L['out'] = np.where(sp, L.M, L.TT)
L = L[L.out != L.x]
L['y'] = np.where(L.isgt, L.out > L.x, L.out < L.x).astype(float)
L['fee'] = [math.ceil(round(7 * a * (1 - a), 6)) / 100 + 0.01 for a in L.a]; L['r'] = (L.y - L.a - L.fee) * 100
fits = {}
for (eid, mk), g in L.groupby(['event_id', 'market']):
    q = g[g.isgt.astype(bool) & (g.a >= 0.05) & (g.a <= 0.95)]
    if len(q) < 3: continue
    xs, ps = q.x.values, q.a.values
    f = least_squares(lambda w: norm.cdf((w[0] - xs) / w[1]) - ps, x0=[float(np.median(xs)), 12.0], bounds=([-80, 3], [400, 40]))
    if 3 <= f.x[1] <= 40: fits[(eid, mk)] = (float(f.x[0]), float(f.x[1]), float(g.out.iloc[0]))
L['m'] = [fits.get((e, k), (np.nan,))[0] for e, k in zip(L.event_id, L.market)]; L['s'] = [fits.get((e, k), (np.nan, np.nan))[1] for e, k in zip(L.event_id, L.market)]
L['dist'] = np.where(L.isgt, L.x - L.m, L.m - L.x)
def cell(x):
    if len(x) < 2: return dict(n=len(x))
    g = x.groupby('event_id').r.agg(['sum', 'count']); S, N = g['sum'].values, g['count'].values; rng = np.random.default_rng(82)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)]); dd = pd.to_datetime(x.ptday); nd = int(dd.dt.date.nunique())
    gauss = norm.sf(x.dist / x.s).mean() if x.s.notna().all() else float('nan')
    return dict(n=len(x), n_games=int(x.event_id.nunique()), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4), gauss_p=round(float(gauss), 4),
                fee_adj_pts=round(float(x.r.mean()), 2), ci95=[round(float(o[50]), 2), round(float(o[1949]), 2)], lcb90=round(float(o[200]), 2),
                date_min=str(dd.min().date()), date_max=str(dd.max().date()), n_days=nd, flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok', reported_positive=bool(o[200] > 0 and nd >= 14))
def delta(a_, b_):
    A = a_.groupby('event_id').r.agg(['sum', 'count']); B = b_.groupby('event_id').r.agg(['sum', 'count']); ids = sorted(set(A.index) | set(B.index))
    Am = A.reindex(ids).fillna(0).values; Bm = B.reindex(ids).fillna(0).values; rng = np.random.default_rng(83); o = []
    for _ in range(2000):
        i = rng.integers(0, len(ids), len(ids)); sa, sb = Am[i].sum(0), Bm[i].sum(0)
        if sa[1] and sb[1]: o.append(sa[0] / sa[1] - sb[0] / sb[1])
    lo, hi = np.percentile(o, [2.5, 97.5]); return dict(delta_pts=round(float(a_.r.mean() - b_.r.mean()), 2), ci95=[round(float(lo), 2), round(float(hi), 2)],
                                                        verdict='SUPPORTED (far worse)' if hi < 0 else 'far better' if lo > 0 else 'NOT CONFIRMED')
OUT = dict(n_legs=len(L), n_games=int(L.event_id.nunique()), outcome_src=L.drop_duplicates('event_id').src.value_counts().to_dict(), score_disagreements=dis,
           n_ladder_fits=len(fits), legs_with_fit=int(L.m.notna().sum()), window=dict(date_min=L.ptday.min(), date_max=L.ptday.max(), n_days=int(L.ptday.nunique())))
Z = pd.DataFrame([dict(eid=e, mk=k, m=v[0], s=v[1], z=(v[2] - v[0]) / v[1]) for (e, k), v in fits.items()])
for mk in ('SPREAD', 'TOTAL'):
    z = Z[Z.mk == mk].z.values; rng = np.random.default_rng(82); bs = [z[rng.integers(0, len(z), len(z))] for _ in range(2000)]
    f = lambda fn: [round(float(fn(z)), 4), round(float(np.percentile([fn(b) for b in bs], 2.5)), 4), round(float(np.percentile([fn(b) for b in bs], 97.5)), 4)]
    OUT[f'shape_{mk}'] = dict(n_games=len(z), median_ladder_sd=round(float(Z[Z.mk == mk].s.median()), 2), mean_z=f(np.mean), var_z=f(np.var),
                              share_abs_z_gt_1_5=f(lambda v: np.mean(np.abs(v) > 1.5)), share_abs_z_gt_2=f(lambda v: np.mean(np.abs(v) > 2)), gaussian_ref=[0.1336, 0.0455])
F = L[L.m.notna()]
cuts = [-1e9, -10, -5, -2, 2, 5, 10, 1e9]; labs = ['<=-10', '(-10,-5]', '(-5,-2]', '(-2,2)', '[2,5)', '[5,10)', '>=10']
F = F.assign(db=pd.cut(F.dist, cuts, labels=labs, right=False).astype(str))
OUT['idea82_by_dist'] = {f'{mk}|{b}': cell(F[(F.market == mk) & (F.db == b)]) for mk in ('SPREAD', 'TOTAL') for b in labs}
OUT['idea82_all'] = {mk: cell(L[L.market == mk]) for mk in ('SPREAD', 'TOTAL')}
H75 = F[(F.a >= 0.75) & (F.a < 0.97)].copy(); ad = H75.dist.abs()
H75['cls'] = np.where(H75.market == 'SPREAD', np.where(ad < 9, 'near', np.where(ad < 15, 'mid', 'far')), np.where(ad < 12, 'near', np.where(ad < 20, 'mid', 'far')))
OUT['idea83_by_class'] = {f'{mk}|{c}': cell(H75[(H75.market == mk) & (H75.cls == c)]) for mk in ('SPREAD', 'TOTAL') for c in ('near', 'mid', 'far')}
OUT['idea83_all75'] = cell(H75); OUT['idea83_primary_far_minus_near'] = delta(H75[H75.cls == 'far'], H75[H75.cls == 'near'])
OUT['reported_positive'] = [k for kk in ('idea82_by_dist', 'idea83_by_class') for k, v in OUT[kk].items() if v.get('reported_positive')]
json.dump(OUT, open(os.path.join(H, 'exp51_idea82_83_results.json'), 'w'), indent=1, default=str); print(json.dumps(OUT, indent=1, default=str))
