"""Exp 188 Part B: IDEA-244 Kalshi as outlier (V-244a/b). Spec exp188_SPEC_exploratory.md (hash-locked before this script ran). Read-only sqlite on data/snapshots.db line_snapshot, no network, no Odds API."""
import os, sys, re, json, math, time, sqlite3, datetime as dt, collections
import numpy as np, pandas as pd
SD = '/workspace/master-betting/research/strategy_lab'; sys.path.insert(0, SD)
import exp188_lib_join as J
SEED = 244; B = 2000
t0 = time.time(); OUT = dict(spec_sha256=open(f'{SD}/exp188_SHA256_spec.txt').read().split()[0], seed=SEED, B=B)
D = pd.read_pickle('/workspace/exp188_work/u1_D.pkl')   # load_u1() output (exec of leg_selection_grid prefix), Nov 6-Dec 3
D = D[(D.blk == 'props')].copy(); D['stat'] = [J.STATMAP.get((lg, f)) for lg, f in zip(D.lg, D.fam)]
OUT['u1_rows_props'] = int(len(D)); OUT['u1_rows_no_priced_book_stat'] = int(D.stat.isna().sum()); D = D[D.stat.notna()].copy()
TK = J.load_ticks(); D['T'] = [TK[t][0] for t in D.ticker]; D['S'] = [TK[t][1] for t in D.ticker]; D['cts'] = [TK[t][2] for t in D.ticker]
ev = J.load_events(); codes = {'nba': set(), 'nhl': set()}; byk = collections.defaultdict(list)
for (lg, eid), v in ev.items(): codes[lg] |= {v['home'], v['away']}; byk[(lg, frozenset([v['home'], v['away']]))].append((v['start'], eid))
# game -> event id (nearest start to S)
gm2ev = {}; gm_raw = {}
for (lg, gm), g in D.groupby(['lg', 'gm']):
    s = gm.split(':')[1][7:]; pr = J.split_pair(lg, s, codes[lg]); S = float(g.S.iloc[0])
    if not pr: continue
    cand = [e for e in byk.get((lg, frozenset(pr)), []) if e[0] and abs(e[0] - S) < 3 * 3600]
    if not cand: continue
    gm2ev[gm] = min(cand, key=lambda e: abs(e[0] - S))[1]
    for i in (2, 3, 4):
        if J.canon(lg, s[:i]) == pr[0] and J.canon(lg, s[i:]) == pr[1]: gm_raw[gm] = (s[:i], s[i:]); break
D['eid'] = D.gm.map(gm2ev); OUT['games_total'] = int(D.gm.nunique()); OUT['games_matched_event'] = int(D[D.eid.notna()].gm.nunique())
D = D[D.eid.notna()].copy()
# per-event book quotes
c = sqlite3.connect(J.DB, uri=True, timeout=60); mk = tuple(sorted(set(J.STATMAP.values())))
def epoch(s): return dt.datetime.fromisoformat(s).timestamp()
q_rows = []
for (lg, eid), g in D.groupby(['lg', 'eid']):
    qs = ",".join("'%s'" % m for m in mk)
    rr = c.execute(f"select source,market,player,selection,line,price,fetched_at,slot from line_snapshot where league=? and event_id=? and source in ('Pinnacle','Bovada','FanDuel') and market in ({qs})", (lg, eid)).fetchall()
    for r in rr: q_rows.append((lg, eid) + r)
Q = pd.DataFrame(q_rows, columns=['lg', 'eid', 'source', 'market', 'player', 'selection', 'line', 'price', 'fetched_at', 'slot'])
OUT['book_rows_read'] = int(len(Q)); OUT['book_rows_by_source'] = Q.source.value_counts().to_dict()
Q['t'] = [epoch(x) for x in Q.fetched_at]; Q['sel'] = Q.selection.str.lower()
Q = Q[Q.sel.isin(['over', 'under'])].copy(); Q['pk'] = [J.name_keys(n) for n in Q.player]
# index: (lg,eid,market,source,line) -> rows
Q['kk'] = list(zip(Q.lg, Q.eid, Q.market, Q.source, Q.line.round(3))); idx = {k: g for k, g in Q.groupby('kk')}
Qk = collections.defaultdict(set)   # (lg,eid,market) -> set of lines etc
res = []; unmatched_player = collections.Counter(); seen_tick = {}
for tk, g in D.groupby('ticker'):
    r0 = g.iloc[0]; lg, gm = r0.lg, r0.gm
    seg = r0.player.split('-')[1]; core = re.sub(r'\d+$', '', seg); a_raw, h_raw = gm_raw[gm]
    key = core[len(a_raw):] if core.startswith(a_raw) else (core[len(h_raw):] if core.startswith(h_raw) else core[3:])
    line = float(r0.thr); cts = float(r0.cts); per = {}
    for src in J.BOOKS:
        gq = idx.get((lg, r0.eid, r0.stat, src, round(line, 3)))
        if gq is None: continue
        gq = gq[[key in pk or any(key == k for k in pk) for pk in gq.pk]]
        gq = gq[(gq.t >= cts - 3600) & (gq.t <= cts + 600)]
        if gq.empty: continue
        tmax = gq.t.max(); gl = gq[gq.t == tmax]; ov = gl[gl.sel == 'over']; un = gl[gl.sel == 'under']
        if ov.empty or un.empty: continue
        a = J.amer_to_p(ov.price.iloc[0]); b = J.amer_to_p(un.price.iloc[0])
        if not (0 < a < 1 and 0 < b < 1): continue
        per[src] = dict(p=J.pw(a, b), age_min=(cts - tmax) / 60.0, slot=str(ov.slot.iloc[0]), vig=a + b - 1)
    if not per: seen_tick[tk] = None; continue
    seen_tick[tk] = dict(nb=len(per), p=float(np.mean([v['p'] for v in per.values()])), pin=per.get('Pinnacle', {}).get('p'), age=float(np.mean([v['age_min'] for v in per.values()])),
                         age_min=float(min(v['age_min'] for v in per.values())), slots=sorted({v['slot'] for v in per.values()}), books=sorted(per))
OUT['tickers_total'] = len(seen_tick); OUT['tickers_with_book'] = sum(v is not None for v in seen_tick.values())
D['m'] = D.ticker.map(lambda t: seen_tick.get(t)); D['has'] = D.m.notna()
M = D[D.has].copy()
M['nb'] = [m['nb'] for m in M.m]; M['pc_yes'] = [m['p'] for m in M.m]; M['pin_yes'] = [m['pin'] if m['pin'] is not None else np.nan for m in M.m]; M['age'] = [m['age'] for m in M.m]; M['slot'] = [','.join(m['slots']) for m in M.m]
M['pc'] = np.where(M.side == 'yes', M.pc_yes, 1 - M.pc_yes); M['pin'] = np.where(M.side == 'yes', M.pin_yes, 1 - M.pin_yes)
M['diff'] = (M.pc - M.a) * 100; M['gross'] = (M.y - M.a) * 100
M = M.drop(columns=['m']); M.to_pickle('/workspace/exp188_work/partB_matched.pkl')
mr = {}
for (lg, fam), g in D.groupby(['lg', 'fam']): mr[f'{lg}|{fam}'] = dict(rows=int(len(g)), matched_rows=int(g.has.sum()), rate=round(float(g.has.mean()), 3), games=int(g.gm.nunique()), thin=bool(g.has.mean() < 0.40))
OUT['match_rates'] = mr; OUT['matched_rows'] = int(len(M)); OUT['matched_games'] = int(M.gm.nunique())
def boot(df, col, B=B, seed=SEED):
    g = df.groupby('gm'); S = g[col].sum().values; N = g[col].size().values; rng = np.random.default_rng(seed); n = len(S)
    if n < 2: return None
    out = np.empty(B)
    for i in range(B):
        k = rng.integers(n, size=n); out[i] = S[k].sum() / N[k].sum()
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]
def stats(df):
    if len(df) == 0: return dict(n=0)
    ci_r = boot(df, 'r'); ci_g = boot(df, 'gross'); cal = (df.y - df.pc).mean() * 100
    return dict(n=int(len(df)), n_games=int(df.gm.nunique()), n_days=int(df.day.nunique()), date_min=df.day.min(), date_max=df.day.max(), mean_ask=round(float(df.a.mean()), 4), mean_cons=round(float(df.pc.mean()), 4), hit=round(float(df.y.mean()), 4),
                gross_pp=round(float(df.gross.mean()), 3), gross_CI95=[round(x, 3) for x in ci_g] if ci_g else None, r_after_fee_pp=round(float(df.r.mean()), 3), r_CI95=[round(x, 3) for x in ci_r] if ci_r else None,
                cons_calib_hit_minus_pcons_pp=round(float(cal), 3), flag='TOO SHORT (n_days<14)' if df.day.nunique() < 14 else 'ok')
BK = [('<=-3', -1e9, -3), ('(-3,-1]', -3, -1), ('(-1,+1]', -1, 1), ('(+1,+3)', 1, 3), ('>=+3', 3, 1e9)]
def buckets(df): return {lab: stats(df[(df['diff'] > lo) & (df['diff'] <= hi)] if lab != '>=+3' else df[df['diff'] >= 3]) if lab != '<=-3' else stats(df[df['diff'] <= -3]) for lab, lo, hi in BK}
PRIM = M[(M.day >= '2026-11-06') & (M.day <= '2026-11-27')]; FWD = M[M.day >= '2026-11-30']; BAR = M[(M.day >= '2026-11-28') & (M.day <= '2026-11-29')]
OUT['windows'] = dict(primary=[PRIM.day.min(), PRIM.day.max(), int(PRIM.day.nunique())], forward=[FWD.day.min() if len(FWD) else None, FWD.day.max() if len(FWD) else None, int(FWD.day.nunique())], barred_rows=int(len(BAR)))
OUT['B_primary_pooled'] = buckets(PRIM)
OUT['B_primary_yes'] = buckets(PRIM[PRIM.side == 'yes']); OUT['B_primary_no'] = buckets(PRIM[PRIM.side == 'no'])
OUT['B_forward_pooled'] = buckets(FWD); OUT['B_barred_pooled'] = buckets(BAR); OUT['B_all_days_pooled'] = buckets(M)
OUT['B_primary_ge2books'] = buckets(PRIM[PRIM.nb >= 2]); OUT['B_primary_binary_only'] = buckets(PRIM[PRIM.binary])
pp = PRIM.dropna(subset=['pin']).copy(); pp['diff'] = (pp.pin - pp.a) * 100; pp['pc'] = pp.pin; OUT['B_primary_pinnacle_only'] = buckets(pp)
OUT['V244a'] = {lg: buckets(PRIM[PRIM.lg == lg]) for lg in ('nba', 'nhl')}
OUT['V244a_by_fam_ge3'] = {f'{lg}|{fam}': stats(g[g['diff'] >= 3]) for (lg, fam), g in PRIM.groupby(['lg', 'fam'])}
ab = {'age<=15m': (0, 15), '15-30m': (15, 30), '30-60m': (30, 60)}
OUT['V244b_by_book_age'] = {k: buckets(PRIM[(PRIM.age > lo) & (PRIM.age <= hi)] if lo else PRIM[PRIM.age <= hi]) for k, (lo, hi) in ab.items()}
OUT['V244b_slots'] = PRIM.slot.value_counts().head(10).to_dict()
OUT['V244b_min_to_tip'] = {k: buckets(g) for k, g in PRIM.assign(mtt=(PRIM.S - PRIM.cts) / 60).groupby(pd.cut((PRIM.S - PRIM.cts) / 60, [-1e9, 60, 100, 140, 1e9]).astype(str))}
# pass test
b = OUT['B_primary_pooled']['>=+3']; ok = b.get('n', 0) >= 300 and b.get('r_after_fee_pp', -9) >= 2.0 and b.get('r_CI95') and b['r_CI95'][0] > 0
OUT['PASS_IDEA244'] = bool(ok); OUT['pass_inputs'] = b
OUT['frac_primary_legs_ge3'] = round(float((PRIM['diff'] >= 3).mean()), 4); OUT['runtime_s'] = round(time.time() - t0)
json.dump(OUT, open(f'{SD}/exp188_partB_outlier_results.json', 'w'), indent=1, default=str)
print('B done', OUT['runtime_s'], 's'); print('match', OUT['tickers_with_book'], '/', OUT['tickers_total'], 'matched rows', OUT['matched_rows'], 'games', OUT['matched_games']); print(json.dumps(OUT['B_primary_pooled'], default=str)); print('PASS', OUT['PASS_IDEA244'])
