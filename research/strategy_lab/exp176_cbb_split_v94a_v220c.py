"""Exp 176 parts 2-4. Prereg exp176_PREREG_cbb_split_v94a_v220c.md (SHA in exp176_PREREG_SHA256.txt)."""
import sys, json, itertools, collections, datetime, importlib.util
sys.path.insert(0, '/workspace/master-betting/research/strategy_lab')
import numpy as np, pandas as pd
import exp176_cbb_common as cc
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'; B = 4000
EDGES = [0, 14, 18, 22, 1e9]; BL = ['[0,14)', '[14,18)', '[18,22)', '[22,inf)']
def ci(x, p=(2.5, 97.5)): return [round(float(np.percentile(x, p[0])), 4), round(float(np.percentile(x, p[1])), 4)]
L, main, fav = cc.build()
L['bucket'] = pd.cut(L.dist, EDGES, right=False, labels=BL).astype(object); L.loc[L.dist.isna(), 'bucket'] = None
out = dict(prereg_sha256=open(f'{SD}/exp176_PREREG_SHA256.txt').read().split('\n')[[i for i, l in enumerate(open(f'{SD}/exp176_PREREG_SHA256.txt').read().split('\n')) if 'cbb_split' in l][0]].split()[0])
out['coverage'] = dict(n_legs=int(len(L)), by_family=L.family.value_counts().to_dict(), expected_exp166=dict(spread=6017, total=6507, ml=910), match=(L.family.value_counts().to_dict() == dict(total=6507, spread=6017, ml=910)),
    spread_no_main_line=int(L[(L.family == 'spread')].dist.isna().sum()), spread_fav_unclassified=int(L[(L.family == 'spread') & L.is_fav.isna()].shape[0]),
    spread_fav_from_ml=int((L[(L.family == 'spread')].get('fav_src') == 'ml').sum()), total_no_main_line=int(L[L.family == 'total'].dist.isna().sum()))
def cell(df, seed, label=None):
    n = len(df)
    if n == 0: return dict(n_legs=0)
    g = df.groupby('game').agg(sy=('y', 'sum'), sa=('a', 'sum'), sr=('r', 'sum'), n=('y', 'size')); G = len(g)
    days = sorted(df.day.unique()); rng = np.random.default_rng(seed); ix = rng.integers(0, G, (B, G)); N = g.n.values[ix].sum(1)
    ds = (g.sy.values[ix].sum(1) - g.sa.values[ix].sum(1)) / N; rs = g.sr.values[ix].sum(1) / N
    d = float(df.y.mean() - df.a.mean()); lo, hi = ci(ds)
    lab = 'SHORTFALL-IN-SAMPLE' if hi < 0 else 'ABOVE-ASK-IN-SAMPLE' if lo > 0 else 'CONTAINS-0'
    thin = []
    if G < 20: thin.append('n_games<20')
    if n < 100: thin.append('n_legs<100')
    if (hi - lo) / 2 > .03: thin.append('CI half-width>3pp')
    if len(days) < 14: thin.append('TOO SHORT n_days<14')
    return dict(date_min=days[0], date_max=days[-1], n_days=len(days), n_games=int(G), n_legs=int(n), mean_ask=round(float(df.a.mean()), 4), hit=round(float(df.y.mean()), 4), d=round(d, 4), ci95=[lo, hi], fee_r=round(float(df.r.mean()), 4), fee_r_ci95=ci(rs), label=lab, flags=thin)
def contrast(d1, d2, seed):
    games = sorted(set(d1.game) | set(d2.game))
    if len(d1) == 0 or len(d2) == 0: return None
    f = lambda d: d.groupby('game').agg(sy=('y', 'sum'), sa=('a', 'sum'), n=('y', 'size')).reindex(games).fillna(0)
    a, b = f(d1), f(d2); G = len(games); rng = np.random.default_rng(seed); ix = rng.integers(0, G, (B, G))
    da = (a.sy.values[ix].sum(1) - a.sa.values[ix].sum(1)) / np.maximum(a.n.values[ix].sum(1), 1); db = (b.sy.values[ix].sum(1) - b.sa.values[ix].sum(1)) / np.maximum(b.n.values[ix].sum(1), 1)
    pt = (d1.y.mean() - d1.a.mean()) - (d2.y.mean() - d2.a.mean())
    return dict(diff=round(float(pt), 4), ci95=ci(da - db), n1=len(d1), n2=len(d2), n_games_union=G)
# ---------- Part 2
P2 = {}
S, T = L[L.family == 'spread'], L[L.family == 'total']
groups = {'total_over_YES': T[T.side == 'yes'], 'total_under_NO': T[T.side == 'no'], 'spread_fav_NO': S[(S.side == 'no') & (S.is_fav == True)], 'spread_dog_NO': S[(S.side == 'no') & (S.is_fav == False)],
          'spread_fav_YES': S[(S.side == 'yes') & (S.is_fav == True)], 'spread_dog_YES': S[(S.side == 'yes') & (S.is_fav == False)], 'spread_unclassified': S[S.is_fav.isna()]}
seed = 225
for fam, df in (('spread_all', S), ('total_all', T)): P2[fam] = cell(df, seed); seed += 1
for k, df in groups.items():
    P2[k] = cell(df, seed); seed += 1
    P2[k]['by_bucket'] = {b: cell(df[df.bucket == b], seed + i) for i, b in enumerate(BL)}; P2[k]['no_main_line'] = int(df.dist.isna().sum()); seed += 10
for fam, df in (('spread', S), ('total', T)):
    P2[fam + '_by_bucket_pooled'] = {b: cell(df[df.bucket == b], seed + i) for i, b in enumerate(BL)}; seed += 10
    P2[fam + '_by_half'] = {nm: cell(df[(df.day >= lo) & (df.day <= hi)], seed + i) for i, (nm, (lo, hi)) in enumerate({'Nov1-13': ('2026-11-01', '2026-11-13'), 'Nov14-27': ('2026-11-14', '2026-11-27')}.items())}; seed += 5
P2['contrasts_descriptive'] = dict(
    spread_NO_fav_minus_NO_dog=contrast(groups['spread_fav_NO'], groups['spread_dog_NO'], 301), total_under_minus_over=contrast(groups['total_under_NO'], groups['total_over_YES'], 302),
    spread_far_ge18_minus_near_lt18=contrast(S[S.dist >= 18], S[S.dist < 18], 303), total_far_ge18_minus_near_lt18=contrast(T[T.dist >= 18], T[T.dist < 18], 304),
    spread_fav_YES_minus_fav_NO=contrast(groups['spread_fav_YES'], groups['spread_fav_NO'], 305))
out['part2_idea225'] = P2
# ---------- Part 3: V-94a
EDG = [.80, .85, .90, .95, 1.01]
L['b'] = np.digitize(L.a, EDG); L['ser'] = L.ticker.str.split('-').str[0]
cell_ = L.groupby(['ser', 'side', 'b']); N_ = cell_.y.size(); S_ = cell_.y.sum(); Ng = L.groupby(['ser', 'side', 'b', 'game']).y.size(); Sg = L.groupby(['ser', 'side', 'b', 'game']).y.sum()
hh = []
for s_, sd_, b_, g_ in zip(L.ser, L.side, L.b, L.game):
    n = N_[(s_, sd_, b_)] - Ng[(s_, sd_, b_, g_)]; s = S_[(s_, sd_, b_)] - Sg[(s_, sd_, b_, g_)]; hh.append(s / n if n > 0 else np.nan)
L['h'] = hh
def pairs(La, Lb):
    rows = []
    for g, da in La.groupby('game'):
        db = Lb[Lb.game == g]
        for a, b in itertools.product(da.itertuples(), db.itertuples()):
            if a.ticker == b.ticker: continue
            rows.append(dict(g=g, J=a.y * b.y, A=a.a * b.a, H=a.h * b.h, day=a.day))
    return pd.DataFrame(rows)
def ratio(d, seed, lo='2026-11-01', hi='2026-11-27'):
    d = d[(d.day >= lo) & (d.day <= hi)]
    if len(d) == 0: return dict(n_pairs=0)
    gm = d.groupby('g').agg(J=('J', 'mean'), A=('A', 'mean'), H=('H', 'mean'), n=('J', 'size')).dropna(subset=['H']); n = len(gm); days = sorted(d.day.unique())
    rng = np.random.default_rng(seed); i = rng.integers(0, n, (B, n)); sj = gm.J.values[i].sum(1)
    r = dict(date_min=days[0], date_max=days[-1], n_days=len(days), n_games=int(n), n_pairs=int(len(d)), R_a=round(float(gm.J.sum() / gm.A.sum()), 3), R_a_ci=[round(float(np.percentile(sj / gm.A.values[i].sum(1), p)), 3) for p in (2.5, 97.5)],
             R_h=round(float(gm.J.sum() / gm.H.sum()), 3), R_h_ci=[round(float(np.percentile(sj / gm.H.values[i].sum(1), p)), 3) for p in (2.5, 97.5)], joint=round(float(gm.J.mean()), 4), prod_ask=round(float(gm.A.mean()), 4), prod_hit=round(float(gm.H.mean()), 4), pairs_per_game_median=float(gm.n.median()))
    lo_, hi_ = r['R_h_ci']; lab = 'NEAR-INDEPENDENT' if (lo_ >= .75 and hi_ <= 1.25) else 'DEPENDENT-POS' if lo_ > 1 else 'DEPENDENT-NEG' if hi_ < 1 else 'CONTAINS-1'
    if lo_ < .75 or hi_ > 1.25: lab += ' | TOO THIN (CI wider than +-25%)'
    if n < 20: lab += ' | TOO THIN (n_games<20)'
    if len(days) < 14: lab += ' | TOO SHORT (n_days<14)'
    r['label'] = lab; return r
OV = L[(L.family == 'total') & (L.side == 'yes')]; UN = L[(L.family == 'total') & (L.side == 'no')]
FN = L[(L.family == 'spread') & (L.side == 'no') & (L.is_fav == True)]; DN = L[(L.family == 'spread') & (L.side == 'no') & (L.is_fav == False)]
P3 = {}
for k, (a_, b_) in {'PRIMARY_over_YES__fav_spread_NO': (OV, FN), 'desc_over_YES__dog_spread_NO': (OV, DN), 'desc_under_NO__fav_spread_NO': (UN, FN), 'desc_under_NO__dog_spread_NO': (UN, DN)}.items():
    pr = pairs(a_, b_); P3[k] = dict(primary_window=ratio(pr, 94), early_Nov1_13=ratio(pr, 95, '2026-11-01', '2026-11-13'), late_Nov14_27=ratio(pr, 96, '2026-11-14', '2026-11-27'))
out['part3_v94a'] = P3
# ---------- Part 4: V-220c
spec = importlib.util.spec_from_file_location('v2', f'{SD}/exp157_floor_tier_score_v2.py'); v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
rows = [json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]
tk = lambda r: r.get('ticker') or r.get('market_ticker')
TK = {}
for r in rows:
    if r.get('legs') and str(r.get('ts_pt') or r.get('placed_at') or '')[:10] in ('2026-12-01', '2026-12-02', '2026-12-03'): TK[tk(r)] = r
res = json.load(open(f'{SD}/exp176_leg_results.json')); out['part4_results_fetched_pt'] = res['fetched_pt']; res = res['markets']
side_of = {l['ticker']: l['side'] for r in TK.values() for l in r['legs']}
def won(t):
    r = res.get(t, {})
    if r.get('status') in ('finalized', 'settled', 'determined') and r.get('result') in ('yes', 'no'): return 1 if r['result'] == side_of[t] else 0
    return None
game_of = lambda t: t.split('-')[1]
Hs = [dict(key=k, tag=r.get('tag'), night=str(r.get('ts_pt'))[:10], legs=[l['ticker'] for l in r['legs'] if l.get('ticker')]) for k, r in TK.items() if 'high-payout' in str(r.get('label')) and len(r['legs']) >= 3]
P4 = {}
rng = np.random.default_rng(220)
for night in ('2026-12-01', '2026-12-02', '2026-12-03'):
    S_ = [x for x in Hs if x['night'] == night]; dead = []; alive = pend = 0
    for x in S_:
        w = [won(t) for t in x['legs']]
        if any(v == 0 for v in w): x['lost_games'] = collections.Counter(game_of(t) for t, v in zip(x['legs'], w) if v == 0); x['lost_n'] = sum(1 for v in w if v == 0); dead.append(x)
        elif all(v == 1 for v in w): alive += 1
        else: pend += 1
    games = sorted({game_of(t) for x in S_ for t in x['legs']}); gd = sorted({datetime.datetime.strptime(g[:7], '%y%b%d').strftime('%Y-%m-%d') for g in games})
    K = collections.Counter(); LL = collections.Counter()
    for x in dead:
        for g, c in x['lost_games'].items(): K[g] += 1; LL[g] += c
    top = sorted(K, key=lambda g: (-K[g], -LL[g], g))[:3]
    union = sum(1 for x in dead if set(x['lost_games']) & set(top)); only = sum(1 for x in dead if set(x['lost_games']) <= set(top))
    base = []
    for _ in range(5000):
        pick = set(rng.choice(games, 3, replace=False)); base.append(sum(1 for x in dead if set(x['lost_games']) & pick) / max(len(dead), 1))
    P4[night] = dict(date_min=gd[0], date_max=gd[-1], n_days=1, n_games=len(games), n_tickets=len(S_), dead=len(dead), alive=alive, pending=pend, top3=[dict(game=g, tickets_killed=K[g], legs_lost=LL[g]) for g in top],
        share_dead_with_lost_leg_in_top3=round(union / len(dead), 3) if dead else None, share_dead_only_top3=round(only / len(dead), 3) if dead else None,
        share_of_all_tickets_killed_by_top3=round(union / len(S_), 3), share_of_all_tickets_only_top3_would_survive_without=round(only / len(S_), 3),
        random3_baseline_share_dead_with_lost_leg=dict(mean=round(float(np.mean(base)), 3), range95=[round(float(np.percentile(base, 2.5)), 3), round(float(np.percentile(base, 97.5)), 3)]), top_game_table=[(g, K[g], LL[g]) for g in sorted(K, key=lambda g: -K[g])[:8]])
out['part4_v220c'] = P4
json.dump(out, open(f'{SD}/exp176_cbb_split_v94a_v220c_results.json', 'w'), indent=1, default=str); print('done')
