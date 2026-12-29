"""Exp 221 B: IDEA-290 winner's-curse terciles on the Exp 220 R12 matched set (spec exp221_SPEC.md, hash in exp221_SHA256.txt). PAPER, read-only.
usage: python3 exp221_idea290_retro.py  -> exp221_idea290_results.json"""
import os, sys, json, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp217_lib as L, exp217_retro as R, exp218_lib as M, exp220_idea289_matched as X, exp221_lib as Z
LIFT_BAR = -0.022; MIN_PICKED = 100
def cell_lift(x, cut, label):
    """matched lift inside one tercile subset x (strata re-checked for eligibility); returns dict"""
    xe = Z.eligible(x)
    if len(xe) == 0 or xe.picked.sum() == 0: return dict(n_picked_matched=0, note='no eligible strata in cell')
    strata = sorted(xe.stratum.unique()); st = Z.cell_lift_stat(strata)
    cell = [f'{s}|{"P" if p else "S"}' for s, p in zip(xe.stratum, xe.picked)]
    pt, ci, bs = R.cellboot(xe, cell, st); bs = bs[~np.isnan(bs)]; p = xe[xe.picked]; s = xe[~xe.picked]
    return dict(n_picked_matched=int(len(p)), n_skipped_matched=int(len(s)), n_strata=len(strata), dates_picked=int(p.legdate.nunique()), games_picked=int(p.game.nunique()),
                picked_e_pp=L.pp(p.e.mean()), skipped_e_pp=L.pp(s.e.mean()), lift_pp=L.pp(pt), CI95_pp=[L.pp(ci[0]), L.pp(ci[1])], p_one_sided_gt0=round(float(max(np.mean(bs <= 0), 1 / (L.B + 1))), 4))
def contrast(E, lab, hi='H', lo='L'):
    """lift(hi) - lift(lo), two-sided game-clustered bootstrap p, over eligible-within-tercile strata"""
    parts = {}
    for t in (hi, lo):
        xt = E[lab == t]; xe = Z.eligible(xt)
        if len(xe) == 0 or xe.picked.sum() == 0: return dict(testable=False, note=f'{t} tercile has no eligible strata')
        parts[t] = (xe, sorted(xe.stratum.unique()))
    both = pd.concat([parts[hi][0].assign(_t=hi), parts[lo][0].assign(_t=lo)])
    cell = [f'{s}|{t}|{"P" if p else "S"}' for s, t, p in zip(both.stratum, both._t, both.picked)]
    f = {t: Z.cell_lift_stat([f'{s}|{t}' for s in parts[t][1]]) for t in (hi, lo)}
    def stat(S):
        a = {k.replace(f'|{hi}|', f'|{hi}|'): v for k, v in S.items()}
        def lf(t):
            num = den = 0.0
            for s in parts[t][1]:
                P, Q = S.get(f'{s}|{t}|P'), S.get(f'{s}|{t}|S')
                if P is None or Q is None or P[2] == 0 or Q[2] == 0: continue
                num += P[2] * (P[0] / P[2] - Q[0] / Q[2]); den += P[2]
            return num / den if den else np.nan
        return lf(hi) - lf(lo)
    pt, ci, bs = R.cellboot(both, cell, stat); bs = bs[~np.isnan(bs)]
    p2 = float(max(2 * min(np.mean(bs <= 0), np.mean(bs >= 0)), 1 / (L.B + 1)))
    return dict(testable=True, contrast_pp=L.pp(pt), CI95_pp=[L.pp(ci[0]), L.pp(ci[1])], p_two_sided=round(p2, 4))
def main():
    lg = M.load_lg(); now = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
    tr1, v1 = Z.load_feat_tr('2026-12-03', '2026-12-07'); tr2, v2 = Z.load_feat_tr('2026-12-08', '2026-12-08', scout_dec8=True)
    pbg = lg.groupby('game').size().to_dict()  # unique picked (ticker, side) legs per game
    p1 = X.prep(lg, Z.add_features(tr1, pbg)); p2 = X.prep(lg, Z.add_features(tr2, pbg))
    R12 = pd.concat([p1, p2], ignore_index=True)
    base = X.lift(R12); E = Z.eligible(R12)
    out = dict(exp=221, part='B_IDEA290', generated_at=now, spec_sha=open(os.path.join(H, 'exp221_SHA256.txt')).read().split('\n')[0].split()[0] if False else None,
               loader_validation=dict(dec3_7=v1, dec8=v2), exp220_R12_lift_reproduced=base, eligible_legs=int(len(E)), eligible_picked=int(E.picked.sum()),
               idea56_picked=L.idea56(E[E.picked]), gap_to_beat_pp=-2.2, feature_nonnull={f: int(E[f].notna().sum()) for f in Z.FEATS}, features={})
    pvals = {}
    for f in Z.FEATS:
        x = E[E[f].notna()].copy(); fo = dict(n_nonnull=int(len(x)), n_picked=int(x.picked.sum()))
        if len(x) < 60 or x.picked.sum() < 30: fo['note'] = 'untestable (too few non-null legs)'; out['features'][f] = fo; continue
        q1, q2 = float(np.quantile(x[f], 1 / 3)), float(np.quantile(x[f], 2 / 3)); fo['cuts'] = [round(q1, 4), round(q2, 4)]
        lab = np.where(x[f] <= q1, 'L', np.where(x[f] > q2, 'H', 'M')); fo['terciles'] = {}
        for t in ('L', 'M', 'H'):
            xt = x[lab == t]; pk = xt[xt.picked]; sk = xt[~xt.picked]
            cell = dict(n_legs=int(len(xt)), n_picked=int(len(pk)), n_skipped=int(len(sk)), feature_mean=round(float(xt[f].mean()), 4) if len(xt) else None)
            if len(pk) >= 5: cell['picked_e'] = M.stat_cell(pk, 'e')
            if len(sk) >= 5: cell['skipped_e'] = M.stat_cell(sk, 'e')
            cell['lift'] = cell_lift(xt, None, f'{f}:{t}') if len(pk) >= 5 else dict(n_picked_matched=0, note='too few picked')
            lf = cell['lift']; cell['passes_retro_cell'] = bool(lf.get('n_picked_matched', 0) >= MIN_PICKED and lf.get('lift_pp') is not None and lf['lift_pp'] / 100 >= LIFT_BAR)
            fo['terciles'][t] = cell
        fo['contrast_H_minus_L'] = contrast(x, lab); 
        if fo['contrast_H_minus_L'].get('testable'): pvals[f] = fo['contrast_H_minus_L']['p_two_sided']
        fo['passes_retro_feature'] = any(c['passes_retro_cell'] for c in fo['terciles'].values()); out['features'][f] = fo
    m = len(Z.FEATS); srt = sorted(pvals.items(), key=lambda kv: kv[1]); adj = {}; prev = 0.0
    for i, (k, p) in enumerate(srt): a = min(1.0, max(prev, (m - i) * p)); adj[k] = round(a, 4); prev = a
    out['holm_adj_p_contrast'] = adj; out['holm_family_size'] = m; out['cells_examined'] = int(sum(1 for fo in out['features'].values() for _ in fo.get('terciles', {})))
    out['passing_cells'] = [dict(feature=f, tercile=t, cuts=fo['cuts'], lift=c['lift']) for f, fo in out['features'].items() for t, c in fo.get('terciles', {}).items() if c['passes_retro_cell']]
    out['V290a_shadow_twins'] = twins(lg, E)
    json.dump(out, open(os.path.join(H, 'exp221_idea290_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
def twins(lg, E, draws=1000, seed=20261209):
    rows = L.lg_latest(); rng = np.random.default_rng(seed)
    pk = E[E.picked]; sk = E[~E.picked]
    pool = {s: g.y.values for s, g in sk.groupby('stratum')}; pk_key = {(r.legdate, r.ticker, r.side): (r.stratum, r.y, r.e) for r in pk.itertuples()}
    tick = []
    for t, r in rows.items():
        legs = [l for l in r['legs']]
        if any(l['outcome'] == 'unfinalized' for l in legs): continue
        g = [l for l in legs if l['outcome'] in ('hit', 'miss')]
        if not g: continue
        sw = []; fx = []
        for l in g:
            k = (L.tkdate(l['market_ticker']), l['market_ticker'], l['side'])
            if k in pk_key and len(pool.get(pk_key[k][0], [])) >= 3: sw.append(pk_key[k][0])
            else: fx.append(1.0 if l['outcome'] == 'hit' else 0.0)
        if sw: tick.append(dict(ticket=t, n=len(g), real_hit=all(l['outcome'] == 'hit' for l in g), n_sw=len(sw), sw=sw, fx_all=all(v == 1.0 for v in fx)))
    th = np.zeros(draws); legy = []
    for d in range(draws):
        hits = 0
        for tk in tick:
            ys = [rng.choice(pool[s]) for s in tk['sw']]; legy += ys
            hits += (tk['fx_all'] and all(y == 1.0 for y in ys))
        th[d] = hits / max(len(tick), 1)
    real_hit = sum(tk['real_hit'] for tk in tick)
    # real fixed-leg-only baseline: probability all swapped legs hit in the real tickets (for scale)
    return dict(n_tickets_with_swapped_legs=len(tick), mean_legs_per_ticket=round(float(np.mean([tk['n'] for tk in tick])), 1) if tick else None, mean_swapped_legs=round(float(np.mean([tk['n_sw'] for tk in tick])), 1) if tick else None,
                real_tickets_hit=int(real_hit), twin_ticket_hit_rate_mean=round(float(th.mean()), 5), twin_ticket_hit_rate_p95=round(float(np.percentile(th, 95)), 5), twin_mean_leg_hit=round(float(np.mean(legy)), 4) if legy else None,
                real_mean_leg_hit_on_swapped=round(float(pk.y.mean()), 4), note='descriptive; 0 real tickets hit in every window, so the twin rate is only a scale check')
if __name__ == '__main__': main()
