#!/usr/bin/env python3
"""Exp 273: Scout #265 CBB total sigma vs total level on Kalshi ladders. Spec exp273_SPEC_scout265_sigma_total.md (hash exp273_SHA256.txt).
  python3 exp273_scout265_sigma.py settle   public GETs (settle_status, no 400 cap) for far NO-rung tickets Dec 1-8
  python3 exp273_scout265_sigma.py score    -> exp273_scout265_sigma_results.{json,md}"""
import os, sys, json, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp267_book_agree as B
ROOT = os.path.abspath(os.path.join(H, '..', '..')); SEED = 20261209; NB = 4000
def events():
    E = json.load(open(B.LF))['events']
    return {c: e for c, e in E.items() if 'total' in e and '2026-12-01' <= e['date'] <= '2026-12-08'}
def legs(E):
    out = []
    for code, e in E.items():
        f = e['total']
        for tk, (yb, ya, x) in f['quotes'].items():
            d = x - f['T']
            if abs(d) >= 8: out.append(dict(game=code, date=e['date'], tk=tk, x=x, dist=d, tail='above' if d > 0 else 'below', ask=1 - yb, T=f['T'], sd=f['sd']))
    return out
def settle():
    import settle_status as SS
    L = legs(events()); res, voids, _ = B.results(); need = sorted({l['tk'] for l in L if l['tk'] not in res})
    print('legs', len(L), 'need', len(need)); r = SS.settle_status(need, res=res, voids=voids, label='exp273'); print(json.dumps(dict(counts=r['counts'], status_gets=r['status_gets'], cap_hit=r['cap_hit'], warnings=r['warnings'][:5])))
def boot_diff(df, col, grp_col, a, b, rng):
    g = df.groupby('game'); games = list(g.groups); gi = {k: df.loc[v] for k, v in g.groups.items()}
    A = [k for k in games if gi[k][grp_col].iloc[0] == a]; Bq = [k for k in games if gi[k][grp_col].iloc[0] == b]
    def stat(ga, gb):
        xa = pd.concat([gi[k] for k in ga])[col]; xb = pd.concat([gi[k] for k in gb])[col]; return xa.mean() - xb.mean()
    pt = stat(A, Bq); sa = [(gi[k][col].sum(), len(gi[k])) for k in A]; sb = [(gi[k][col].sum(), len(gi[k])) for k in Bq]
    sa, sb = np.array(sa), np.array(sb); bs = []
    for _ in range(NB):
        ia = rng.integers(0, len(sa), len(sa)); ib = rng.integers(0, len(sb), len(sb))
        bs.append(sa[ia, 0].sum() / sa[ia, 1].sum() - sb[ib, 0].sum() / sb[ib, 1].sum())
    return dict(n_legs_a=int(sum(len(gi[k]) for k in A)), n_games_a=len(A), n_legs_b=int(sum(len(gi[k]) for k in Bq)), n_games_b=len(Bq),
                mean_a_c=round(100 * float(pd.concat([gi[k] for k in A])[col].mean()), 2), mean_b_c=round(100 * float(pd.concat([gi[k] for k in Bq])[col].mean()), 2),
                diff_c=round(100 * float(pt), 2), CI95_c=[round(100 * float(np.percentile(bs, 2.5)), 2), round(100 * float(np.percentile(bs, 97.5)), 2)])
def sd_diff(a, b, rng):
    a, b = np.asarray(a), np.asarray(b); bs = [rng.choice(a, len(a)).std() - rng.choice(b, len(b)).std() for _ in range(NB)]
    return dict(n_a=len(a), n_b=len(b), sd_a=round(float(a.std()), 2), sd_b=round(float(b.std()), 2), diff=round(float(a.std() - b.std()), 2), CI95=[round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2)])
def score():
    import settle_status as SS
    E = events(); L = legs(E); res, voids, _ = B.results()
    st = collections.Counter(); rows = []
    for l in L:
        r = res.get(l['tk'])
        if r is None: st['unsettled_or_unfinalized_or_scalar_excluded'] += 1; continue
        st['settled'] += 1; y = 1.0 if r == 'no' else 0.0; a = l['ask']
        rows.append(dict(l, y=y, e=y - a - 0.07 * a * (1 - a)))
    df = pd.DataFrame(rows); games = df.groupby('game').T.first()
    q = games.quantile([1 / 3, 2 / 3]).values; terc = games.map(lambda t: 'LOW' if t <= q[0] else ('HIGH' if t > q[1] else 'MID'))
    df['terc'] = df.game.map(terc); rng = np.random.default_rng(SEED); out = dict(coverage=dict(st, n_events_fit=len(E), n_games_analysis=int(len(games)), n_days=int(df.date.nunique()), date_min=df.date.min(), date_max=df.date.max(), T_tercile_cuts=[round(float(x), 2) for x in q]))
    out['P1_all_legs_HIGH_minus_LOW'] = boot_diff(df, 'e', 'terc', 'HIGH', 'LOW', rng)
    d1 = df.assign(ad=df.dist.abs()).sort_values(['game', 'ad', 'dist'], ascending=[True, True, False]).groupby('game').head(1)
    out['P2_one_leg_per_game'] = boot_diff(d1, 'e', 'terc', 'HIGH', 'LOW', rng)
    out['P3_above_tail'] = boot_diff(df[df['tail'] == 'above'], 'e', 'terc', 'HIGH', 'LOW', rng)
    out['P4_below_tail'] = boot_diff(df[df['tail'] == 'below'], 'e', 'terc', 'HIGH', 'LOW', rng)
    out['descriptive_e_by_tercile_c'] = {k: dict(n=int((df.terc == k).sum()), e_c=round(100 * float(df[df.terc == k].e.mean()), 2), mean_ask=round(float(df[df.terc == k].ask.mean()), 3)) for k in ('LOW', 'MID', 'HIGH')}
    # D1 Kalshi fitted sd slope on T
    gE = pd.DataFrame([dict(game=c, T=e['total']['T'], sd=e['total']['sd'], gid=str(e.get('game_id'))) for c, e in E.items()])
    def slope(x, y): x = np.asarray(x); y = np.asarray(y); return float(np.polyfit(x, y, 1)[0])
    bs = []
    for _ in range(NB):
        i = rng.integers(0, len(gE), len(gE)); bs.append(slope(gE['T'].values[i], gE.sd.values[i]))
    out['D1_kalshi_fitted_sd_slope_per_pt'] = dict(n=len(gE), slope=round(slope(gE['T'], gE.sd), 4), CI95=[round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)], sd_mean=round(float(gE.sd.mean()), 2),
        sd_by_T_tercile={k: round(float(v), 2) for k, v in gE.assign(t=pd.qcut(gE['T'], 3, labels=['LOW', 'MID', 'HIGH'])).groupby('t', observed=True).sd.mean().items()})
    # D2 realized resid sd by tercile (all fitted games with finals)
    g = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'games.parquet'), columns=['game_id', 'final', 'home_score', 'away_score']); g = g[g.final == True]
    fin = {str(int(r.game_id)): r.home_score + r.away_score for r in g.itertuples()}
    gE['final'] = gE.gid.map(fin); gF = gE.dropna(subset=['final']).copy(); gF['resid'] = gF.final - gF['T']; gF['t'] = pd.qcut(gF['T'], 3, labels=['LOW', 'MID', 'HIGH'])
    out['D2_realized_resid_sd_HIGH_minus_LOW'] = dict(sd_diff(gF[gF.t == 'HIGH'].resid, gF[gF.t == 'LOW'].resid, rng), n_games_with_final=int(len(gF)),
        mean_fitted_sd_HIGH=round(float(gF[gF.t == 'HIGH'].sd.mean()), 2), mean_fitted_sd_LOW=round(float(gF[gF.t == 'LOW'].sd.mean()), 2), resid_mean=round(float(gF.resid.mean()), 2))
    # B1 books 2027
    c = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'closing_lines.parquet'), columns=['game_id', 'season', 'book', 'phase', 'total', 'priority'])
    c = c[(c.season == 2027) & (c.phase == 'explicit_close') & c.total.notna()].copy(); c['dk'] = (c.book != 'DraftKings').astype(int)
    c = c.sort_values(['game_id', 'priority', 'dk']).groupby('game_id').head(1); c['gid'] = c.game_id.astype(str); c['final'] = c.gid.map(fin); c = c.dropna(subset=['final'])
    c['resid'] = c.final - c.total; c['qn'] = pd.qcut(c.total, 5, labels=False, duplicates='drop')
    out['B1_books_2027_resid_sd_Q5_minus_Q1'] = dict(sd_diff(c[c.qn == c.qn.max()].resid, c[c.qn == 0].resid, rng), n_games=int(len(c)), sd_by_quintile={int(k): round(float(v), 2) for k, v in c.groupby('qn').resid.std(ddof=0).items()})
    p1, p2 = out['P1_all_legs_HIGH_minus_LOW'], out['P2_one_leg_per_game']
    if p1['diff_c'] <= 0: v = 'KILL (P1 point <= 0)'
    elif p1['CI95_c'][0] > 0 and p2['diff_c'] > 0: v = 'LEAD (P1 CI lower > 0, P2 same sign; TOO SHORT n_days < 14, not a winner)'
    else: v = 'INCONCLUSIVE (P1 > 0 but CI includes 0 or P2 sign differs)'
    out['verdict'] = v; out['m_cells'] = 6
    json.dump(out, open(os.path.join(H, 'exp273_scout265_sigma_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
if __name__ == '__main__':
    {'settle': settle, 'score': score}.get(sys.argv[1] if len(sys.argv) > 1 else '', lambda: print(__doc__))()
