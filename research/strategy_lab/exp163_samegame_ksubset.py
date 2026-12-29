"""Exp 163: do pair covariances ~0 (Exp 162) scale to k-leg same-game stacks? Prereg exp163_PREREG_samegame_ksubset.md (SHA in exp163_PREREG_SHA256.txt)."""
import json, glob, itertools, importlib.util, numpy as np, pandas as pd
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'
SEED, CAP, B = 163, 300, 4000
EDGES = [0, .70, .80, .85, .90, 1.01]
K = pd.read_parquet(f'{R}/research/mass_search/data/k_legs.parquet')
def side(t):
    p = t.split('-'); teams = p[1][7:]; code = p[2]
    for a in (3, 2, 4):
        aw, hm = teams[:a], teams[a:]
        if len(hm) < 2: continue
        if code.startswith(aw) and not code.startswith(hm): return 'away'
        if code.startswith(hm) and not code.startswith(aw): return 'home'
    return None
WIN = {'primary': ('2026-11-06', '2026-11-27'), 'early': ('2026-11-06', '2026-11-16'), 'late': ('2026-11-17', '2026-11-27'), 'barred': ('2026-11-28', '2026-11-29')}
def inwin(d, w): lo, hi = WIN[w]; return d[(d.day >= lo) & (d.day <= hi)]
def universe(lg, sd, fam=None):
    k = K[(K.league == lg) & (K.side == sd) & (K.model_p >= .80) & K.y.isin([0, 1])]
    if fam: k = k[k.family == fam]
    k = k.copy().reset_index(drop=True); k['pl'] = k.ticker.str.split('-').str[2]; k['ha'] = k.ticker.map(side)
    k['b'] = np.digitize(k.ask, EDGES) - 1
    prim = inwin(k, 'primary'); N = prim.groupby('b').size(); S = prim.groupby('b').y.sum()
    Ng = prim.groupby(['game', 'b']).size(); Sg = prim.groupby(['game', 'b']).y.sum()
    hh = []
    for g, b in zip(k.game, k.b):
        n = N.get(b, 0) - Ng.get((g, b), 0); s = S.get(b, 0) - Sg.get((g, b), 0)
        hh.append(s / n if n > 0 else np.nan)
    k['hh'] = hh
    return k.sort_values(['game', 'pl']).reset_index(drop=True), {int(b): [int(N[b]), round(float(S[b] / N[b]), 4)] for b in N.index}
def boot(J, A, H, rng):
    G = len(J); i = rng.integers(0, G, (B, G)); sj = J[i].sum(1)
    rh = sj / H[i].sum(1); ra = sj / A[i].sum(1)
    ci = lambda x: [round(float(np.percentile(x, 2.5)), 4), round(float(np.percentile(x, 97.5)), 4)]
    return dict(R_h=round(float(J.sum() / H.sum()), 4), R_h_ci=ci(rh), R_a=round(float(J.sum() / A.sum()), 4), R_a_ci=ci(ra),
                joint=round(float(J.mean()), 5), prod_h=round(float(H.mean()), 5), prod_ask=round(float(A.mean()), 5))
def label(r, n_games):
    if n_games < 20: return 'TOO THIN'
    lo, hi = r['R_h_ci']
    if lo >= .75 and hi <= 1.25: return 'NEAR-INDEPENDENT'
    if lo > 1: return 'DEPENDENT-POS (excl 1, outside band)'
    if hi < 1: return 'DEPENDENT-NEG (excl 1, outside band)'
    return 'WIDE (contains 1, exceeds +-25%)'
def ksub(k, kk, w, seed=SEED, distinct=True, tag=0):
    d = inwin(k, w) if w in WIN else k
    rng = np.random.default_rng([seed, kk, list(WIN).index(w), tag])
    Js, As, Hs, games = [], [], [], []
    for g, dg in d.groupby('game', sort=True):
        y = dg.y.values.astype(float); a = dg.ask.values; h = dg.hh.values
        if distinct:
            pls, start, cnt = np.unique(dg.pl.values, return_index=True, return_counts=True)
            if len(pls) < kk: continue
            pm = np.argsort(rng.random((CAP, len(pls))), axis=1)[:, :kk]
            idx = start[pm] + np.floor(rng.random((CAP, kk)) * cnt[pm]).astype(int)
        else:
            if len(dg) < kk: continue
            idx = np.argsort(rng.random((CAP, len(dg))), axis=1)[:, :kk]
        Js.append(y[idx].prod(1).mean()); As.append(a[idx].prod(1).mean()); Hs.append(h[idx].prod(1).mean()); games.append(g)
    n = len(games)
    if n == 0: return dict(n_games=0, verdict='NO GAMES')
    J, A, H = map(np.array, (Js, As, Hs)); r = boot(J, A, H, np.random.default_rng([seed, 99, kk])); r['n_games'] = n
    days = sorted(d[d.game.isin(games)].day.unique()); r.update(date_min=days[0], date_max=days[-1], n_days=len(days), too_short_idea56=len(days) < 14)
    r['verdict'] = label(r, n); return r
def pairs(k, w, typ=None):
    d = inwin(k, w); Js, As, Hs, games = [], [], [], []
    for g, dg in d.groupby('game', sort=True):
        r = dg.to_dict('records'); j = a_ = h_ = 0.0; c = 0
        for p, q in itertools.combinations(r, 2):
            if p['pl'] == q['pl']: continue
            t = None if p['ha'] is None or q['ha'] is None else ('same_team' if p['ha'] == q['ha'] else 'opp_team')
            if typ and t != typ: continue
            j += p['y'] * q['y']; a_ += p['ask'] * q['ask']; h_ += p['hh'] * q['hh']; c += 1
        if c: Js.append(j / c); As.append(a_ / c); Hs.append(h_ / c); games.append(g)
    n = len(games)
    if n == 0: return dict(n_games=0)
    r = boot(np.array(Js), np.array(As), np.array(Hs), np.random.default_rng([SEED, 2, len(w), 1 if typ is None else 2 if typ == 'same_team' else 3])); r['n_games'] = n
    days = sorted(d[d.game.isin(games)].day.unique()); r.update(date_min=days[0], date_max=days[-1], n_days=len(days), too_short_idea56=len(days) < 14)
    r['verdict'] = label(r, n); return r
out = {'prereg_sha256': open(f'{SD}/exp163_PREREG_SHA256.txt').read().split()[0], 'seed': SEED, 'cap': CAP, 'B': B}
nba, nb_b = universe('nba', 'yes'); out['nba'] = dict(n_legs_all=len(nba), n_legs_primary=len(inwin(nba, 'primary')), n_games_primary=int(inwin(nba, 'primary').game.nunique()), bucket_n_hit=nb_b)
out['nba']['k2_exact'] = {w: pairs(nba, w) for w in WIN}
out['nba']['k'] = {str(kk): {w: ksub(nba, kk, w) for w in WIN} for kk in (4, 6, 8, 10)}
out['nba']['k_redraw_seed1163_primary'] = {str(kk): {x: ksub(nba, kk, 'primary', seed=1163)[x] for x in ('R_h', 'R_a', 'n_games')} for kk in (4, 6, 8, 10)}
out['nba']['k_same_player_allowed_primary'] = {str(kk): ksub(nba, kk, 'primary', distinct=False, tag=7) for kk in (4, 6, 8, 10)}
nhl, nh_b = universe('nhl', 'no', 'player_points'); out['nhl'] = dict(n_legs_all=len(nhl), n_legs_primary=len(inwin(nhl, 'primary')), n_games_primary=int(inwin(nhl, 'primary').game.nunique()), bucket_n_hit=nh_b)
out['nhl']['k2_exact'] = {w: pairs(nhl, w) for w in WIN}
out['nhl']['k2_same_team'] = {w: pairs(nhl, w, 'same_team') for w in WIN}; out['nhl']['k2_opp_team'] = {w: pairs(nhl, w, 'opp_team') for w in WIN}
out['nhl']['k'] = {str(kk): {w: ksub(nhl, kk, w) for w in WIN} for kk in (4, 6)}
out['nhl']['k_redraw_seed1163_primary'] = {str(kk): {x: ksub(nhl, kk, 'primary', seed=1163)[x] for x in ('R_h', 'R_a', 'n_games')} for kk in (4, 6)}
# Rule
def rule(k8, k10):
    t10 = k10['n_games'] < 20
    use = [k8] if t10 else [k8, k10]
    bad = [u for u in use if u.get('R_h_ci') and (u['R_h_ci'][0] < .75 or u['R_h_ci'][1] > 1.25)]
    return dict(k10_too_thin=t10, rule_applied_to=('k8' if t10 else 'k8+k10'), CANNOT_PRICE_OVER_8_LEGS=bool(bad))
out['nba']['rule_over_8_legs'] = rule(out['nba']['k']['8']['primary'], out['nba']['k']['10']['primary'])
# Realized Dec 2 check
spec = importlib.util.spec_from_file_location('v2', f'{SD}/exp157_floor_tier_score_v2.py'); v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
res = json.load(open(f'{SD}/exp152_data/dec02_leg_results.json'))['markets']
seen, cells, tix = set(), [], []
for f in sorted(glob.glob(f'{R}/research/live_snipe/dec02_hp/placed_*.json')):
    d = json.load(open(f)); legs = d['legs']; key = frozenset((l['ticker'], l['side']) for l in legs)
    if key in seen: continue
    seen.add(key); tag = d.get('tag') or f.split('placed_')[1][:-5]; byg = {}
    for l in legs:
        rr = (res.get(l['ticker']) or {}).get('result'); a = v2.ask_of(l)
        byg.setdefault(l['game'], []).append(dict(sport=l['sport'], side=l['side'], ask=a, res=rr, hit=(rr == l['side']), binary=rr in ('yes', 'no')))
    tix.append(dict(tag=tag, n_legs=len(legs)))
    for g, ls in byg.items():
        bl = [x for x in ls if x['binary']]
        cells.append(dict(tag=tag, game=g, sport=ls[0]['sport'], n=len(ls), n_binary=len(bl), n_scalar=len(ls) - len(bl), hits=sum(x['hit'] for x in bl), misses=sum(not x['hit'] for x in bl), unresolved=sum(x['res'] is None for x in ls),
                          all_hit=int(len(bl) > 0 and all(x['hit'] for x in bl)), prod_ask=float(np.prod([x['ask'] for x in bl])) if bl else None, mean_ask=float(np.mean([x['ask'] for x in ls])), sum_miss_exp=float(sum(1 - x['ask'] for x in bl))))
cd = pd.DataFrame(cells); c4 = cd[(cd.n_binary >= 4) & (cd.unresolved == 0)]
out['dec02_realized'] = dict(n_tickets_deduped=len(tix), n_cells_ge4=len(c4), by_sport={sp: dict(cells=len(x), actual_all_hit=int(x.all_hit.sum()), expected_all_hit=round(float(x.prod_ask.sum()), 3), actual_misses=int(x.misses.sum()), expected_misses=round(float(x.sum_miss_exp.sum()), 2), legs=int(x.n_binary.sum())) for sp, x in c4.groupby('sport')},
                             LLa_cells=cd[cd.tag == 'LLa'].round(4).to_dict('records'), cells_ge4=c4.round(4).to_dict('records'), idea56=dict(date_min='2026-12-02', date_max='2026-12-02', n_days=1, too_short=True, n_games=int(c4.game.nunique())))
json.dump(out, open(f'{SD}/exp163_samegame_ksubset_results.json', 'w'), indent=1, default=str)
print('done')
