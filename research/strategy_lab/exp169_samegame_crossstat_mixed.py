"""Exp 169: same-player cross-stat pairs, mixed-side k-subsets, grid concentration. Prereg exp169_PREREG_samegame_crossstat_mixed.md (SHA in exp169_PREREG_SHA256.txt)."""
import json, glob, hashlib, itertools, numpy as np, pandas as pd
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'
SEED, CAP, B = 169, 300, 4000
EDGES = [0, .70, .80, .85, .90, 1.01]
K = pd.read_parquet(f'{R}/research/mass_search/data/k_legs.parquet')
WIN = {'primary': ('2026-11-06', '2026-11-27'), 'early': ('2026-11-06', '2026-11-16'), 'late': ('2026-11-17', '2026-11-27'), 'barred': ('2026-11-28', '2026-11-29')}
def inwin(d, w): lo, hi = WIN[w]; return d[(d.day >= lo) & (d.day <= hi)]
def universe(sd):
    k = K[(K.league == 'nba') & (K.side == sd) & (K.model_p >= .80) & K.y.isin([0, 1])].copy().reset_index(drop=True)
    k['pl'] = k.ticker.str.split('-').str[2]; k['ser'] = k.ticker.str.split('-').str[0]
    k['b'] = np.digitize(k.ask, EDGES) - 1
    prim = inwin(k, 'primary'); N = prim.groupby('b').size(); S = prim.groupby('b').y.sum()
    Ng = prim.groupby(['game', 'b']).size(); Sg = prim.groupby(['game', 'b']).y.sum(); hh = []
    for g, b in zip(k.game, k.b):
        n = N.get(b, 0) - Ng.get((g, b), 0); s = S.get(b, 0) - Sg.get((g, b), 0); hh.append(s / n if n > 0 else np.nan)
    k['hh'] = hh
    return k.sort_values(['game', 'pl']).reset_index(drop=True), {int(b): [int(N[b]), round(float(S[b] / N[b]), 4)] for b in N.index}
def boot(J, A, H, rng):
    G = len(J); i = rng.integers(0, G, (B, G)); sj = J[i].sum(1); rh = sj / H[i].sum(1); ra = sj / A[i].sum(1)
    ci = lambda x: [round(float(np.percentile(x, 2.5)), 4), round(float(np.percentile(x, 97.5)), 4)]
    return dict(R_h=round(float(J.sum() / H.sum()), 4), R_h_ci=ci(rh), R_a=round(float(J.sum() / A.sum()), 4), R_a_ci=ci(ra),
                joint=round(float(J.mean()), 5), prod_h=round(float(H.mean()), 5), prod_ask=round(float(A.mean()), 5))
def finish(J, A, H, games, d, seed_key, extra=None):
    n = len(games)
    if n == 0: return dict(n_games=0, verdict='NO GAMES')
    r = boot(np.array(J), np.array(A), np.array(H), np.random.default_rng(seed_key)); r['n_games'] = n
    days = sorted(d[d.game.isin(games)].day.unique()); r.update(date_min=days[0], date_max=days[-1], n_days=len(days), too_short_idea56=len(days) < 14)
    lo, hi = r['R_h_ci']
    dirn = 'NEAR-INDEPENDENT' if (lo >= .75 and hi <= 1.25) else 'DEPENDENT-POS' if lo > 1 else 'DEPENDENT-NEG' if hi < 1 else 'CONTAINS-1'
    r['direction'] = dirn; r['too_thin_width'] = bool(lo < .75 or hi > 1.25); r['too_thin_games'] = n < 20
    r['verdict'] = dirn + (' | TOO THIN (CI wider than +-25%)' if r['too_thin_width'] else '') + (' | TOO THIN (n_games<20)' if n < 20 else '') + (' | TOO SHORT (n_days<14)' if len(days) < 14 else '')
    if extra: r.update(extra)
    return r
def pairs_cross(k, w, a, b, tag):
    d = inwin(k, w); Js, As, Hs, games = [], [], [], []; npairs = 0; pgs = set()
    for g, dg in d.groupby('game', sort=True):
        A_ = dg[dg.ser == a]; B_ = dg[dg.ser == b]; m = A_.merge(B_, on='pl', suffixes=('_a', '_b'))
        if len(m) == 0: continue
        Js.append((m.y_a * m.y_b).mean()); As.append((m.ask_a * m.ask_b).mean()); Hs.append((m.hh_a * m.hh_b).mean()); games.append(g); npairs += len(m); pgs |= {(g, p) for p in m.pl}
    return finish(Js, As, Hs, games, d, [SEED, 1, len(w), tag], dict(n_pairs=npairs, n_player_games=len(pgs)))
def ksub_same(k, kk, w, seed=SEED, tag=0):
    d = inwin(k, w); rng = np.random.default_rng([seed, 5, kk, list(WIN).index(w), tag]); Js, As, Hs, games = [], [], [], []
    for g, dg in d.groupby('game', sort=True):
        y = dg.y.values.astype(float); a = dg.ask.values; h = dg.hh.values
        pls, start, cnt = np.unique(dg.pl.values, return_index=True, return_counts=True)
        if len(pls) < kk: continue
        pm = np.argsort(rng.random((CAP, len(pls))), axis=1)[:, :kk]; idx = start[pm] + np.floor(rng.random((CAP, kk)) * cnt[pm]).astype(int)
        Js.append(y[idx].prod(1).mean()); As.append(a[idx].prod(1).mean()); Hs.append(h[idx].prod(1).mean()); games.append(g)
    return finish(Js, As, Hs, games, d, [seed, 99, kk, tag])
def ksub_mixed(Y, N, kk, w, seed=SEED):
    h2 = kk // 2; dY = inwin(Y, w); dN = inwin(N, w); rng = np.random.default_rng([seed, 7, kk, list(WIN).index(w)])
    Js, As, Hs, games, nvalid = [], [], [], [], []
    for g in sorted(set(dY.game) & set(dN.game)):
        gy = dY[dY.game == g]; gn = dN[dN.game == g]
        py, sy, cy = np.unique(gy.pl.values, return_index=True, return_counts=True); pn, sn, cn = np.unique(gn.pl.values, return_index=True, return_counts=True)
        if len(py) < h2 or len(pn) < h2: continue
        pmy = np.argsort(rng.random((CAP, len(py))), axis=1)[:, :h2]; chosen = py[pmy]
        rn = rng.random((CAP, len(pn))); clash = (pn[None, :, None] == chosen[:, None, :]).any(2); rn[clash] = 2.0
        pmn = np.argsort(rn, axis=1)[:, :h2]; valid = np.take_along_axis(rn, pmn, 1).max(1) < 2.0
        if valid.sum() < 20: continue
        iy = sy[pmy] + np.floor(rng.random((CAP, h2)) * cy[pmy]).astype(int); inn = sn[pmn] + np.floor(rng.random((CAP, h2)) * cn[pmn]).astype(int)
        y = np.concatenate([gy.y.values[iy], gn.y.values[inn]], 1).astype(float)[valid]; a = np.concatenate([gy.ask.values[iy], gn.ask.values[inn]], 1)[valid]; h = np.concatenate([gy.hh.values[iy], gn.hh.values[inn]], 1)[valid]
        Js.append(y.prod(1).mean()); As.append(a.prod(1).mean()); Hs.append(h.prod(1).mean()); games.append(g); nvalid.append(int(valid.sum()))
    r = finish(Js, As, Hs, games, pd.concat([dY, dN]), [seed, 98, kk], dict(median_valid_draws=float(np.median(nvalid)) if nvalid else None))
    return r
out = {'prereg_sha256': open(f'{SD}/exp169_PREREG_SHA256.txt').read().split()[0], 'seed': SEED, 'cap': CAP, 'B': B}
Y, yb = universe('yes'); N, nb = universe('no')
for nm, U, bk in (('yes', Y, yb), ('no', N, nb)):
    p = inwin(U, 'primary'); out[f'universe_{nm}'] = dict(n_legs_primary=len(p), n_games_primary=int(p.game.nunique()), n_legs_all=len(U), hh_nan_primary=int(p.hh.isna().sum()), bucket_n_hit=bk,
        date_min=p.day.min(), date_max=p.day.max(), n_days=int(p.day.nunique()))
A_ = {}
for sd, U in (('yes', Y), ('no', N)):
    for nm, b in (('PTS_3PT', 'KXNBA3PT'), ('PTS_REB', 'KXNBAREB')):
        A_[f'{sd}_{nm}'] = {w: pairs_cross(U, w, 'KXNBAPTS', b, 1 if nm == 'PTS_3PT' else 2) for w in WIN}
out['a_same_player_cross_stat'] = A_
out['b_mixed'] = {str(kk): {w: ksub_mixed(Y, N, kk, w) for w in WIN} for kk in (2, 4, 6)}
out['b_mixed_redraw_seed1169_primary'] = {str(kk): {x: ksub_mixed(Y, N, kk, 'primary', seed=1169)[x] for x in ('R_h', 'R_a', 'n_games')} for kk in (2, 4, 6)}
out['b_contrast_NO_only_distinct'] = {str(kk): {w: ksub_same(N, kk, w) for w in ('primary', 'early', 'late')} for kk in (2, 4, 6)}
out['b_contrast_YES_only_distinct'] = {str(kk): {w: ksub_same(Y, kk, w) for w in ('primary',)} for kk in (2, 4, 6)}
# ---- (c) grid concentration
def load(pat):
    T = {}; files = []
    for f in sorted(glob.glob(pat)):
        j = json.load(open(f)); files.append(f.split('/')[-1])
        L = {(l['ticker'], l['side']): (l['sport'], l['game']) for l in j['legs']}
        T[j['tag'] + ('|' + f.split('/')[-2] if 0 else '')] = dict(tag=j['tag'], legs=L, stake=j.get('stake_allin') or j.get('cost') or 0, key=hashlib.md5(str(sorted(L)).encode()).hexdigest())
    seen, U = set(), {}
    for t, v in T.items():
        if v['key'] in seen: continue
        seen.add(v['key']); U[t] = v
    return U, files
def conc(U, label, nba_only=False):
    names = list(U); games = sorted({g for v in U.values() for g in v['legs'].values() if (not nba_only or g[0] == 'nba')})
    if not names or not games: return dict(label=label, n_tickets=len(names))
    gi = {g: i for i, g in enumerate(games)}; V = np.zeros((len(names), len(games)))
    for i, t in enumerate(names):
        for lg, g in U[t]['legs'].items():
            if g in gi: V[i, gi[g]] += 1
    nt = V.sum(1); keep = nt > 0; V = V[keep]; names = [n for n, kp in zip(names, keep) if kp]; nt = nt[keep]
    top = []; share = []
    for i, n in enumerate(names):
        m = V[i].max(); tg = [games[j] for j in np.where(V[i] == m)[0]]; top.append(tg); share.append(float(m / nt[i]))
    from collections import Counter
    c = Counter(g[1] for tg in top for g in tg[:1]); W = V.sum(0) / V.sum(); neg = 1 / (W ** 2).sum()
    Vn = V / np.linalg.norm(V, axis=1, keepdims=True); C = Vn @ Vn.T; ev = np.clip(np.linalg.eigvalsh(C), 0, None); neig = float(ev.sum() ** 2 / (ev ** 2).sum())
    st = np.array([U[n]['stake'] for n in names], float); Ws = (V / nt[:, None] * st[:, None]).sum(0); Ws = Ws / Ws.sum()
    mc = c.most_common(1)[0]
    return dict(label=label, n_tickets=len(names), tickets=names, top_game={n: [g[1] for g in tg] for n, tg in zip(names, top)}, share_top={n: round(s, 3) for n, s in zip(names, share)},
        tickets_per_top_game=dict(c), most_common_top_game=mc[0], n_sharing_most_common_top_game=mc[1], n_with_share_top_ge_half=int(sum(s >= .5 for s in share)),
        leg_share_in_top_pooled_game=round(float(W.max()), 3), top_pooled_game=games[int(W.argmax())][1], N_eff_game=round(float(neg), 2), N_eff_eig=round(neig, 2),
        N_eff_game_stake_weighted=round(float(1 / (Ws ** 2).sum()), 2), mean_pairwise_cosine=round(float((C.sum() - len(names)) / (len(names) * (len(names) - 1))), 3) if len(names) > 1 else None,
        eigenvalues=[round(float(x), 3) for x in sorted(ev, reverse=True)])
U3, f3 = load(f'{R}/research/live_snipe/dec03_hp/placed_*.json'); U2, f2 = load(f'{R}/research/live_snipe/dec02_hp/placed_*.json')
grid = {t: v for t, v in U3.items() if v['tag'][0] in 'GHIJ'}
out['c_grid'] = dict(dec03_files=f3, dec02_files=f2, grid_all_games=conc(grid, 'Dec3 grid G/H/I/J all sports'), grid_nba_games_only=conc(grid, 'Dec3 grid NBA games only', True),
    dec03_all=conc(U3, 'Dec3 all placed'), dec02_forced=conc(U2, 'Dec2 forced'), dec02_nba_only=conc(U2, 'Dec2 forced NBA only', True))
json.dump(out, open(f'{SD}/exp169_samegame_crossstat_mixed_results.json', 'w'), indent=1, default=str)
print('done')
