"""Exp 192 Part B (IDEA-252 mechanism check for 246) + V-252a NHL. Spec exp192_SPEC_exploratory.md."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, '/workspace/master-betting/research/strategy_lab')
import exp188_lib_join as J
SD = '/workspace/master-betting/research/strategy_lab'; B = 2000; SEED = 252
OUT = dict(spec_sha256=open(f'{SD}/exp192_SHA256_spec.txt').read().split()[0])
U = pd.read_pickle('/workspace/exp189_work/u1_D.pkl'); U = U[U.blk == 'period']
def kalshi_lines(lg, fams):
    X = U[(U.lg == lg) & U.fam.isin(fams)]; Y = X[X.side == 'yes'][['gm', 'fam', 'ticker', 'thr', 'a', 'day']].rename(columns={'a': 'ay'}); N = X[X.side == 'no'][['ticker', 'a']].rename(columns={'a': 'an'})
    M = Y.merge(N, on='ticker'); M['mid'] = (M.ay + 1 - M.an) / 2; out = {}
    for (gm, fam), g in M.groupby(['gm', 'fam']):
        g = g.sort_values('thr'); th = g.thr.values; mid = g.mid.values; L = None
        for i in range(len(th) - 1):
            if mid[i] >= .5 > mid[i + 1]: L = th[i] + (mid[i] - .5) / (mid[i] - mid[i + 1]) * (th[i + 1] - th[i]); break
        if L is not None: out[(gm, fam)] = (L, g.day.iloc[0])
    return out
def hist(lg, nper, seasons):
    D = json.load(open(f'/workspace/exp192_work/linescores_{lg}.json'))['games']; rows = []
    for ds, gl in D.items():
        if not any(a <= ds <= b for a, b in seasons): continue
        for g in gl:
            if g.get('season_type') not in (2, None) or len(g['home_ls']) < nper or len(g['away_ls']) < nper: continue
            q = [g['home_ls'][i] + g['away_ls'][i] for i in range(nper)]; t = sum(q)
            if t > 0: rows.append([ds, g['home'], g['away'], *[x / t for x in q], *q])
    return pd.DataFrame(rows, columns=['day', 'home', 'away'] + [f's{i+1}' for i in range(nper)] + [f'q{i+1}' for i in range(nper)])
def bdiff(a, b, seed):
    rng = np.random.default_rng(seed); ia = rng.integers(len(a), size=(B, len(a))); ib = rng.integers(len(b), size=(B, len(b)))
    return a[ia].mean(1) - b[ib].mean(1)
def run(lg, nper, fams, seasons, tag):
    L = kalshi_lines(lg, fams); gms = sorted({g for g, _ in L}); rows = []
    for gm in gms:
        if all((gm, f) in L for f in fams):
            ls = [L[(gm, f)][0] for f in fams]; day = L[(gm, fams[0])][1]; tot = sum(ls); rows.append(dict(gm=gm, day=day, **{f'L{i+1}': ls[i] for i in range(nper)}, **{f'ls{i+1}': ls[i] / tot for i in range(nper)}, Ltot=tot))
    K = pd.DataFrame(rows); H = hist(lg, nper, seasons)
    OUT[f'{tag}_n_kalshi_games_all_windows'] = int(len(K)); OUT[f'{tag}_n_hist_games'] = int(len(H)); OUT[f'{tag}_hist_seasons'] = seasons
    OUT[f'{tag}_hist_share_mean'] = {f's{i+1}': round(float(H[f's{i+1}'].mean()) * 100, 3) for i in range(nper)}
    res = {}
    for wn, m in (('primary_Nov6_27', (K.day >= '2026-11-06') & (K.day <= '2026-11-27')), ('barred_Nov28_29', (K.day >= '2026-11-28') & (K.day <= '2026-11-29')), ('forward_Nov30_Dec3', K.day >= '2026-11-30')):
        k = K[m]
        if len(k) < 2: res[wn] = dict(n_games=int(len(k))); continue
        r = dict(n_games=int(len(k)), n_days=int(k.day.nunique()), date_min=k.day.min(), date_max=k.day.max(), n_hist_games=int(len(H)), flag='TOO SHORT (n_days<14)' if k.day.nunique() < 14 else 'ok', mean_total_line=round(float(k.Ltot.mean()), 2))
        for i in range(nper):
            d = bdiff(k[f'ls{i+1}'].values, H[f's{i+1}'].values, SEED + i); pt = (k[f'ls{i+1}'].mean() - H[f's{i+1}'].mean()) * 100
            r[f'q{i+1}'] = dict(line_share_pp=round(float(k[f'ls{i+1}'].mean()) * 100, 3), hist_share_pp=round(float(H[f's{i+1}'].mean()) * 100, 3), diff_pp=round(float(pt), 3), CI95=[round(float(np.percentile(d, 2.5)) * 100, 3), round(float(np.percentile(d, 97.5)) * 100, 3)], mean_line=round(float(k[f'L{i+1}'].mean()), 2))
        res[wn] = r
    OUT[f'{tag}_shares'] = res; return K, H
# NBA
K, H = run('nba', 4, ['1Q_TOTAL', '2Q_TOTAL', '3Q_TOTAL', '4Q_TOTAL'], [('2024-10-22', '2025-04-13'), ('2025-10-21', '2026-04-12')], 'NBA')
p = OUT['NBA_shares']['primary_Nov6_27']
if 'q1' in p:
    q1, q2, q3 = p['q1'], p['q2'], p['q3']
    sup = q1['CI95'][0] > 0 and q2['CI95'][1] < 0 and q3['CI95'][1] < 0; allcov = all(p[f'q{i}']['CI95'][0] <= 0 <= p[f'q{i}']['CI95'][1] for i in range(1, 5))
    OUT['MECHANISM_VERDICT'] = dict(SUPPORTED=bool(sup), all_four_CIs_cover_0=bool(allcov), verdict='SUPPORTED' if sup else ('NOISE (line shares match history)' if allcov else 'PARTIAL / NOT SUPPORTED'),
                                    q1=q1, q2=q2, q3=q3, q4=p['q4'], n_games=p['n_games'], n_days=p['n_days'], date_min=p['date_min'], date_max=p['date_max'], n_hist_games=p['n_hist_games'])
# realized vs line (descriptive): ESPN 2026 linescores, match by date +-1 and teams
D26 = json.load(open('/workspace/exp192_work/linescores_nba.json'))['games']; byd = {}
for ds, gl in D26.items():
    if ds >= '2026-11-01':
        for g in gl: byd.setdefault(ds, []).append(g)
import datetime as dt
def espn_match(gm, day):
    s = gm.split(':')[1][7:]; d0 = dt.date.fromisoformat(day); cand = []
    for off in (0, 1, -1):
        cand += byd.get((d0 + dt.timedelta(days=off)).isoformat(), [])
    codes = {g['home'] for g in cand} | {g['away'] for g in cand}; pr = J.split_pair('nba', s, codes)
    if not pr: return None
    for g in cand:
        if g['away'] == pr[0] and g['home'] == pr[1]: return g
rr = []
for r in K.itertuples():
    g = espn_match(r.gm, r.day)
    if g and len(g['home_ls']) >= 4: rr.append(dict(gm=r.gm, day=r.day, **{f'e{i+1}': g['home_ls'][i] + g['away_ls'][i] - getattr(r, f'L{i+1}') for i in range(4)}))
R = pd.DataFrame(rr, columns=['gm','day','e1','e2','e3','e4']) if not rr else pd.DataFrame(rr); OUT['NBA_realized_matched_games'] = int(len(R)); RES = {}
for wn, m in (('primary_Nov6_27', (R.day >= '2026-11-06') & (R.day <= '2026-11-27')), ('barred_Nov28_29', (R.day >= '2026-11-28') & (R.day <= '2026-11-29')), ('forward_Nov30_Dec3', R.day >= '2026-11-30')):
    r = R[m]
    if len(r) < 2: RES[wn] = dict(n_games=int(len(r))); continue
    o = dict(n_games=int(len(r)), n_days=int(r.day.nunique()), date_min=r.day.min(), date_max=r.day.max())
    for i in range(1, 5):
        v = r[f'e{i}'].values; rng = np.random.default_rng(SEED + 10 + i); ix = rng.integers(len(v), size=(B, len(v))); bs = v[ix].mean(1)
        o[f'q{i}_actual_minus_line'] = dict(mean=round(float(v.mean()), 3), CI95=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)])
    RES[wn] = o
OUT['NBA_realized_minus_line'] = RES
# NHL V-252a
K2, H2 = run('nhl', 3, ['1P_TOTAL', '2P_TOTAL', '3P_TOTAL'], [('2024-10-08', '2025-04-17'), ('2025-10-07', '2026-04-16')], 'NHL')
if OUT['NHL_n_kalshi_games_all_windows'] < 30: OUT['V252a_verdict'] = f"UNTESTABLE (only {OUT['NHL_n_kalshi_games_all_windows']} games bracket all three period lines)"
else: OUT['V252a_verdict'] = 'see NHL_shares (descriptive)'
json.dump(OUT, open(f'{SD}/exp192_partB_results.json', 'w'), indent=1, default=str)
print(json.dumps({k: v for k, v in OUT.items() if k.startswith('NBA_n') or k.startswith('NBA_hist') or k == 'NBA_realized_matched_games'}, default=str))
for wn, v in OUT['NBA_shares'].items(): print('NBA', wn, json.dumps(v, default=str))
print('VERDICT', json.dumps(OUT.get('MECHANISM_VERDICT'), default=str)); print('REALIZED', json.dumps(OUT['NBA_realized_minus_line'], default=str)[:1800])
print('NHL', OUT['NHL_n_kalshi_games_all_windows'], OUT['NHL_n_hist_games'], OUT['NHL_hist_share_mean'], OUT['V252a_verdict'])
for wn, v in OUT['NHL_shares'].items(): print('NHL', wn, json.dumps(v, default=str)[:1200])
