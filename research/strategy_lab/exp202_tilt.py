"""Exp 202 (IDEA-261): game tilt (mean cal p - mid) vs miss minus cal-implied; overdispersion R with q=cal vs q=mid. Spec exp202_SPEC_exploratory.md + ADDENDUM_1. Paper only, read-only, TEST ONLY."""
import json, sys, itertools, collections, datetime
from pathlib import Path
import numpy as np
FT = Path('/workspace/master-betting/research/forward_tracker'); OUT = Path(__file__).resolve().parent
B = 2000; SEED = 20261207
def jl(p): return [json.loads(l) for l in open(p) if l.strip()]
def ts(s): return datetime.datetime.fromisoformat(s)
def build(report_file):
    rep = json.load(open(FT / report_file)); gen = ts(rep['generated_at']); nlog = rep['rows_logged']; seed = jl(FT / 'seed_2026-12-02.jsonl')
    main_rows = []
    with open(FT / 'log.jsonl') as fh:
        for i, l in enumerate(fh):
            if i >= nlog - len(seed): break
            main_rows.append(json.loads(l))
    logs = main_rows + seed
    assert len(logs) == nlog, (len(logs), nlog)
    pre = [r for r in logs if ts(r['logged_at']) < ts(r['tip'])]
    legs = {}
    for r in sorted(pre, key=lambda r: r['logged_at']): legs[r['leg']] = r      # stable sort: last snapshot per leg
    cutoff = max(gen, datetime.datetime.fromtimestamp((FT / report_file).stat().st_mtime).astimezone())   # ADDENDUM_2
    cache = {}
    for r in jl(FT / 'results.jsonl'):
        if ts(r['fetched_at']) <= cutoff: cache[r['ticker']] = r
    G = []
    for leg, r in legs.items():
        res = cache.get(r['ticker'])
        if not res: continue
        r = dict(r); r['y'] = int(res['result'] == r['side']); r['gkey'] = f"{r['sport']}:{r['game_id']}"; r['seed'] = str(r.get('src', '')).startswith('import'); G.append(r)
    return rep, G, len(legs)
def pick_rungs(G, seed):
    grp = collections.defaultdict(list)
    for r in G: grp[(r['sport'], r['game_id'], r['market'], str(r.get('player')), str(r.get('team')), r['side'])].append(r)
    rng = np.random.default_rng(seed); out = []
    for k in sorted(grp):
        L = sorted(grp[k], key=lambda r: r['leg']); out.append(L[int(rng.integers(len(L)))])
    return out
def prep(legs, min_legs=3):
    by = collections.defaultdict(list)
    for r in legs: by[r['gkey']].append(r)
    gk = sorted(g for g in by if len(by[g]) >= min_legs); a = dict(g=gk)
    a['n'] = np.array([len(by[g]) for g in gk], float); a['tilt'] = np.array([np.mean([r['cal_p'] - (r['ask'] + r['bid']) / 2 for r in by[g]]) for g in gk])
    a['gap'] = np.array([sum(r['cal_p'] - r['y'] for r in by[g]) for g in gk]); a['miss'] = np.array([sum(1 - r['y'] for r in by[g]) for g in gk], float)
    a['cal'] = np.array([sum(1 - r['cal_p'] for r in by[g]) for g in gk]); a['maa'] = np.array([sum(bool(r.get('gap8')) for r in by[g]) for g in gk], float)
    a['sport'] = [by[g][0]['sport'] for g in gk]; a['days'] = {g: {ts(r['tip']).astimezone(datetime.timezone(datetime.timedelta(hours=-8))).date().isoformat() for r in by[g]} for g in gk}
    return a
def terc_idx(tilt, gk=None):
    order = np.lexsort((np.arange(len(tilt)), tilt)); t = np.empty(len(tilt), int); t[order] = (3 * np.arange(len(tilt))) // len(tilt); return t
def terc_stats(a, idx=None):
    idx = np.arange(len(a['n'])) if idx is None else idx; t = terc_idx(a['tilt'][idx]); o = []
    for k in range(3):
        m = idx[t == k]; o.append(a['gap'][m].sum() / a['n'][m].sum() * 100 if len(m) else np.nan)
    return o
def boot_terc(a, rng):
    G = len(a['n']); res = np.full((B, 3), np.nan)
    for b in range(B): res[b] = terc_stats(a, rng.integers(0, G, G))
    return res
def ci(x): x = x[~np.isnan(x)]; return [round(float(np.percentile(x, 2.5)), 2), round(float(np.percentile(x, 97.5)), 2)] if len(x) > 100 else None
def terc_report(a, label, rng):
    pt = terc_stats(a); bs = boot_terc(a, rng); t = terc_idx(a['tilt']); o = dict(label=label, n_games=len(a['n']), n_legs=int(a['n'].sum()))
    names = ['bottom', 'middle', 'top']
    for k in range(3):
        m = t == k
        o[names[k]] = dict(n_games=int(m.sum()), n_legs=int(a['n'][m].sum()), mean_tilt_pp=round(float(np.average(a['tilt'][m], weights=a['n'][m]) * 100), 2), observed_miss=round(float(a['miss'][m].sum() / a['n'][m].sum()), 4), cal_implied_miss=round(float(a['cal'][m].sum() / a['n'][m].sum()), 4), gap_pp=round(float(pt[k]), 2), CI95_pp=ci(bs[:, k]), maa_share=round(float(a['maa'][m].sum() / a['n'][m].sum()), 4))
    d = bs[:, 2] - bs[:, 0]; o['top_minus_bottom_pp'] = dict(point=round(float(pt[2] - pt[0]), 2), CI95_pp=ci(d))
    days = set().union(*a['days'].values()); o['IDEA56'] = dict(n_legs=o['n_legs'], n_games=o['n_games'], n_days=len(days), date_min=min(days), date_max=max(days))
    top = o['top']; w = (top['CI95_pp'][1] - top['CI95_pp'][0]) if top['CI95_pp'] else 999
    o['flags'] = ('TOO SHORT (n_days<14)' + ('; TOO THIN (top CI > 12pp)' if w > 12 else '')); o['bar_top_ge_5pp_CIlo_gt0_games_ge_100'] = bool(top['gap_pp'] >= 5 and top['CI95_pp'] and top['CI95_pp'][0] > 0 and o['n_games'] >= 100)
    return o
def Rstat(K, E, V, n, center):
    if center: d = (K.sum() - E.sum()) / n.sum(); E = E + d * n
    return float(((K - E) ** 2).sum() / V.sum())
def R_report(legs, rng):
    by = collections.defaultdict(list)
    for r in legs: by[r['gkey']].append(r)
    gk = sorted(by); o = {}
    def arr(gs, qf):
        K = np.array([sum(1 - r['y'] for r in by[g]) for g in gs], float); E = np.array([sum(qf(r) for r in by[g]) for g in gs]); V = np.array([sum(qf(r) * (1 - qf(r)) for r in by[g]) for g in gs]); n = np.array([len(by[g]) for g in gs], float); return K, E, V, n
    for sp in ['pooled'] + sorted({r['sport'] for r in legs}):
        gs = gk if sp == 'pooled' else [g for g in gk if by[g][0]['sport'] == sp]
        if len(gs) < 10: continue
        row = dict(n_games=len(gs), n_legs=int(sum(len(by[g]) for g in gs)))
        picks = [rng.integers(0, len(gs), len(gs)) for _ in range(B)]
        for nm, qf in (('cal', lambda r: 1 - r['cal_p']), ('mid', lambda r: 1 - (r['ask'] + r['bid']) / 2)):
            K, E, V, n = arr(gs, qf)
            for c, cn in ((False, 'R'), (True, 'R_c')):
                pt = Rstat(K, E, V, n, c); bs = np.array([Rstat(K[p], E[p], V[p], n[p], c) for p in picks])
                row[f'{cn}_q{nm}'] = dict(point=round(pt, 3), CI95=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)])
            row[f'mean_q_{nm}'] = round(float(E.sum() / n.sum()), 4)
        row['observed_miss'] = round(float(K.sum() / n.sum()), 4); o[sp] = row
    return o
def maa_checks(legs, a, rng):
    o = {}
    flag = {'gap8': lambda r: bool(r.get('gap8')), 'maa2_model_gt_ask': lambda r: r['model_p'] > r['ask']}
    gk = a['g']; t = terc_idx(a['tilt']); share = a['maa'] / a['n']
    from scipy.stats import spearmanr, pearsonr
    o['game_corr_tilt_vs_gap8_share'] = dict(pearson=round(float(pearsonr(a['tilt'], share)[0]), 3), spearman=round(float(spearmanr(a['tilt'], share)[0]), 3))
    byg = collections.defaultdict(list)
    for r in legs: byg[r['gkey']].append(r)
    for nm, f in flag.items():
        sub = [r for r in legs if not f(r)]; a2 = prep(sub)
        row = dict(share_legs_flagged=round(float(np.mean([f(r) for r in legs])), 4), by_tercile_share=[round(float(np.mean([f(r) for g, tk in zip(gk, t) if tk == k for r in byg[g]])), 4) for k in range(3)])
        if len(a2['n']) >= 30: row['nonflagged_only'] = terc_report(a2, 'tilt from non-flagged legs only, gap on non-flagged legs', rng)
        # flagged vs not: leg-level gap, game bootstrap
        gs = sorted(byg); 
        def gapfor(sel, picks):
            S = np.array([sum((r['cal_p'] - r['y']) for r in byg[g] if f(r) == sel) for g in gs]); N = np.array([sum(1 for r in byg[g] if f(r) == sel) for g in gs], float); return S, N
        Sf, Nf = gapfor(True, None); Sn, Nn = gapfor(False, None); P = [rng.integers(0, len(gs), len(gs)) for _ in range(B)]
        d = np.array([(Sf[p].sum() / max(Nf[p].sum(), 1) - Sn[p].sum() / Nn[p].sum()) * 100 for p in P]); fb = np.array([Sf[p].sum() / max(Nf[p].sum(), 1) * 100 for p in P]); nb = np.array([Sn[p].sum() / Nn[p].sum() * 100 for p in P])
        row['gap_flagged_pp'] = dict(point=round(float(Sf.sum() / Nf.sum() * 100), 2), CI95=ci(fb), n_legs=int(Nf.sum())); row['gap_nonflagged_pp'] = dict(point=round(float(Sn.sum() / Nn.sum() * 100), 2), CI95=ci(nb), n_legs=int(Nn.sum()))
        row['flagged_minus_nonflagged_pp'] = dict(point=round(float(Sf.sum() / Nf.sum() * 100 - Sn.sum() / Nn.sum() * 100), 2), CI95=ci(d)); o[nm] = row
    return o
def run_set(tag, report_file, expect_graded):
    rep, G, nlegs = build(report_file)
    chk = dict(report=report_file, report_graded=rep['graded'], rebuilt_graded=len(G), report_legs=rep['legs'], rebuilt_legs=nlegs, match=len(G) == rep['graded'] == expect_graded and nlegs == rep['legs'])
    print(tag, chk, flush=True)
    if not chk['match']: return dict(set=tag, reconstruction=chk, STOP='graded count mismatch; no result')
    ns = [r for r in G if not r['seed']]; n_seed = len(G) - len(ns)
    ok = [r for r in ns if r.get('cal_p') is not None and r.get('ask') is not None and r.get('bid') is not None]
    dropped = dict(nonseed_graded=len(ns), seed_excluded=n_seed, dropped_missing_cal_ask_bid=len(ns) - len(ok))
    one = pick_rungs(ok, SEED); a = prep(one); allr = prep(ok)
    out = dict(set=tag, reconstruction=chk, population=dict(dropped, rungs_in_pool=len(ok), one_rung_legs=len(one), one_rung_games_all=len({r['gkey'] for r in one}), games_with_ge3_legs=len(a['n']), legs_in_those=int(a['n'].sum())))
    rng = np.random.default_rng(SEED)
    out['sports'] = {sp: dict(games=len({r['gkey'] for r in one if r['sport'] == sp}), legs=sum(r['sport'] == sp for r in one)) for sp in sorted({r['sport'] for r in one})}
    out['TERCILES_PRIMARY_one_rung'] = terc_report(a, 'one rung per player-market, game tilt terciles pooled', rng)
    out['TERCILES_all_rungs_sensitivity'] = terc_report(allr, 'all rungs (sensitivity)', np.random.default_rng(SEED + 1))
    seedlegs = [r for r in G if r['seed'] and r.get('cal_p') is not None and r.get('bid') is not None]
    if seedlegs:
        ao = prep(pick_rungs(ok + seedlegs, SEED)); out['TERCILES_incl_seed_sensitivity'] = terc_report(ao, 'one rung incl. seed', np.random.default_rng(SEED + 2))
    out['TERCILES_within_sport'] = {sp: terc_report(prep([r for r in one if r['sport'] == sp]), 'within-sport terciles ' + sp, np.random.default_rng(SEED + 3)) for sp in sorted({r['sport'] for r in one}) if len(prep([r for r in one if r['sport'] == sp])['n']) >= 30}
    tops = []
    for s in range(1, 201):
        a_s = prep(pick_rungs(ok, s)); tops.append(terc_stats(a_s)[2])
    out['ROBUST_top_gap_200_rung_draws_pp'] = dict(median=round(float(np.median(tops)), 2), p2_5=round(float(np.percentile(tops, 2.5)), 2), p97_5=round(float(np.percentile(tops, 97.5)), 2))
    out['OVERDISPERSION_R_same_legs_one_rung'] = R_report(one, np.random.default_rng(SEED + 4))
    out['MAA_exp58_check'] = maa_checks(one, a, np.random.default_rng(SEED + 5))
    return out
if __name__ == '__main__':
    res = dict(spec='exp202_SPEC_exploratory.md + exp202_ADDENDUM_1.md', run_at=datetime.datetime.now().isoformat(timespec='seconds'), B=B, seed=SEED)
    res['SET_D7'] = run_set('D7', 'report_2026-12-07.json', 6373)
    res['SET_D8'] = run_set('D8', 'report_2026-12-08.json', 7280)
    json.dump(res, open(OUT / 'exp202_tilt_results.json', 'w'), indent=1, default=str)
    print('wrote exp202_tilt_results.json')
