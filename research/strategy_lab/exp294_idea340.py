#!/usr/bin/env python3
"""Exp 294 (IDEA-340 CBB total night shock) + Exp 295 (V-340a NBA props / V-340b NHL points). Spec exp294_SPEC_idea340.md (hash exp294_SHA256.txt). PAPER; read-only.
Repo root: python3 research/bugs/settle_status.py prewarm; python3 research/strategy_lab/exp294_idea340.py all   (A: game-level, B: Kalshi CBB legs, C: eff legs, D: NBA/NHL legs)"""
import os, sys, json, math, datetime, collections, warnings
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
from scipy.stats import norm
import exp278_veto as V
import exp288_three_arm as E288
M, X, E65, F = V.M, V.X, V.E65, V.F; ROOT = E65.ROOT; PT = E65.PT
B = 2000; SEED = 20261210; LAST = '2026-12-09'
def rs(): return np.random.default_rng(SEED)
def night_arrays(vals, nights):
    """returns per-night sum, sum of squares, count (ordered by night label)"""
    labs = sorted(set(nights)); ix = {l: i for i, l in enumerate(labs)}; S = np.zeros(len(labs)); Q = np.zeros(len(labs)); N = np.zeros(len(labs))
    for v, n in zip(vals, nights): i = ix[n]; S[i] += v; Q[i] += v * v; N[i] += 1
    return labs, S, Q, N
def R_stat(S, Q): return float((S ** 2).sum() / Q.sum())
def rho_from_R(R, N): return (R - 1) / (float((N ** 2).sum() / N.sum()) - 1)
def night_boot(S, Q, N, extra=None, B=B):
    g = rs(); k = len(S); idx = g.integers(0, k, (B, k)); Rb = (S[idx].sum(1) * 0)  # placeholder
    Rb = ((S[idx] ** 2).sum(1)) / Q[idx].sum(1); return Rb, idx
def perm_null(vals, nights, B=B):
    """shuffle game residuals across nights (night sizes kept)"""
    vals = np.asarray(vals, float); labs = sorted(set(nights)); ix = {l: i for i, l in enumerate(labs)}; ni = np.array([ix[n] for n in nights]); cnt = np.bincount(ni); starts = np.concatenate([[0], np.cumsum(cnt)[:-1]]); g = rs(); out = np.empty(B); Qt = (vals ** 2).sum()
    # assign: sorted-by-night array of positions
    order = np.argsort(ni, kind='stable')
    for b in range(B):
        p = g.permutation(len(vals)); v = vals[p]; S = np.add.reduceat(v, starts); out[b] = (S ** 2).sum() / Qt
    return out
def summarize_R(vals, nights, label, minn=1, extra_dates=None):
    vals = np.asarray(vals, float); labs, S, Q, N = night_arrays(vals, nights); keep = N >= minn; S, Q, N = S[keep], Q[keep], N[keep]; labs = [l for l, k in zip(labs, keep) if k]
    R = R_stat(S, Q); Rb, idx = night_boot(S, Q, N); lo, hi = np.percentile(Rb, [2.5, 97.5])
    rho = rho_from_R(R, N); rhob = np.array([rho_from_R(r, N[i]) for r, i in zip(Rb, idx)]) if False else (Rb - 1) / ((N[idx] ** 2).sum(1) / N[idx].sum(1) - 1)
    keepmask = np.isin(np.array(nights), labs); pn = perm_null(vals[keepmask], [n for n, k in zip(nights, keepmask) if k])
    o = dict(label=label, date_min=labs[0], date_max=labs[-1], n_days=len(labs), n_games=int(N.sum()), mean_games_per_night=round(float(N.mean()), 1), R=round(R, 3), CI95_night=[round(float(lo), 3), round(float(hi), 3)],
             perm_null_mean=round(float(pn.mean()), 3), perm_null_95=[round(float(np.percentile(pn, 2.5)), 3), round(float(np.percentile(pn, 97.5)), 3)], perm_p_one_sided=round(float((pn >= R).mean()), 4),
             rho_hat=round(rho, 4), rho_CI95=[round(float(np.percentile(rhob, 2.5)), 4), round(float(np.percentile(rhob, 97.5)), 4)], flag='ok' if len(labs) >= 14 else 'TOO SHORT (n_days<14)', CI_lower_gt_1=bool(lo > 1))
    return o, dict(R=R, rho=rho, rhob=rhob, N=N)
def joint_ratio(rho, p, k_same, k_opp=0):
    """P(all hit)/p^k for equicorrelated latent z; k_same legs hit iff z<c, k_opp legs hit iff z>-c (opposite direction)"""
    rho = max(rho, 0.0); c = norm.ppf(p); u, w = np.polynomial.hermite_e.hermegauss(80); w = w / w.sum(); s = math.sqrt(rho); t = math.sqrt(1 - rho)
    f = norm.cdf((c - s * u) / t) ** k_same * norm.cdf((c + s * u) / t) ** k_opp; return float((w * f).sum() / p ** (k_same + k_opp))
def part_C(rho, rhob):
    out = {}
    for p in (0.80, 0.90):
        d = {}
        for nm, (ks, ko) in (('7_same_direction', (7, 0)), ('4_vs_3_split', (4, 3))):
            J = joint_ratio(rho, p, ks, ko); Jb = np.array([joint_ratio(r, p, ks, ko) for r in rhob[:400]]); d[nm] = dict(joint_P_independent=round(p ** 7, 4), joint_P_with_rho=round(J * p ** 7, 4), ratio=round(J, 3), ratio_CI95=[round(float(np.percentile(Jb, 2.5)), 3), round(float(np.percentile(Jb, 97.5)), 3)])
        out[f'p{p}'] = d
    r = max(rho, 0); rb = np.maximum(rhob, 0); out['n_eff_7'] = round(7 / (1 + 6 * r), 2); out['n_eff_7_CI95'] = [round(float(np.percentile(7 / (1 + 6 * rb), 2.5)), 2), round(float(np.percentile(7 / (1 + 6 * rb), 97.5)), 2)]
    return out

def drift_stat(vals, nights, label, Bn=1000):
    """Addendum 1: drift-adjusted R with MATCHED permutation null (the same neighbour-subtraction is applied to every permuted draw). Neighbours = other nights within +-3 calendar days, own night excluded. No bootstrap CI (resampling nights breaks adjacency)."""
    vals = np.asarray(vals, float); labs = sorted(set(nights)); ix = {l: i for i, l in enumerate(labs)}; ni = np.array([ix[n] for n in nights]); cnt = np.bincount(ni); starts = np.concatenate([[0], np.cumsum(cnt)[:-1]]); dts = np.array([(pd.Timestamp(l) - pd.Timestamp(labs[0])).days for l in labs])
    A = (np.abs(dts[:, None] - dts[None, :]) <= 3) & ~np.eye(len(labs), dtype=bool)
    def Radj(v, order):
        vv = v[order]; S = np.add.reduceat(vv, starts); Q = np.add.reduceat(vv ** 2, starts); N = cnt.astype(float); m = np.where(A.sum(1) > 0, (A @ S) / np.maximum(A @ N, 1), 0.0); S2 = S - N * m; Q2 = Q - 2 * m * S + N * m ** 2; return float((S2 ** 2).sum() / Q2.sum())
    order = np.argsort(ni, kind='stable'); R0 = Radj(vals, order); g = rs(); null = np.array([Radj(vals[g.permutation(len(vals))], np.arange(len(vals))) for _ in range(Bn)]); Rraw = float((np.add.reduceat(vals[order], starts) ** 2).sum() / (vals ** 2).sum())
    return dict(label=label, date_min=labs[0], date_max=labs[-1], n_days=len(labs), n_games=len(vals), R_unadjusted=round(Rraw, 3), R_drift_adj=round(R0, 3), matched_perm_null_mean=round(float(null.mean()), 3), matched_perm_null_95=[round(float(np.percentile(null, 2.5)), 3), round(float(np.percentile(null, 97.5)), 3)], perm_p_one_sided=round(float((null >= R0).mean()), 4), flag='ok' if len(labs) >= 14 else 'TOO SHORT (n_days<14)')
# ---------------- Part A ----------------
def tip_pt(s): return s.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
def part_A():
    g = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'games.parquet')); g = g[(g.final == True) & g.home_score.notna() & g.away_score.notna()].copy(); g['game_id'] = g.game_id.astype(str)
    c = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'closing_lines.parquet')).dropna(subset=['total']).sort_values('priority').drop_duplicates('game_id'); c['game_id'] = c.game_id.astype(str)
    g = g.merge(c[['game_id', 'total']], on='game_id'); g['night'] = tip_pt(g.start_utc); g = g[g.night <= LAST]; g['T'] = g.home_score + g.away_score; g['r'] = g['T'] - g['total']
    g = g[g.season.isin([2024, 2025, 2026, 2027])]
    mo = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'oos_predictions.parquet'), columns=['game_id', 'mean_total']); mo['game_id'] = mo.game_id.astype(str); g = g.merge(mo.drop_duplicates('game_id'), on='game_id', how='left')
    fc = E288.forecasts(); g['mean_total'] = [m if not pd.isna(m) else (float(fc[i]['mean_total']) if i in fc else np.nan) for m, i in zip(g.mean_total, g.game_id)]
    out = {}; keep = {}; meta = {}
    def run(d, label, demean=True, col='r', minn=5, drift=False):
        d = d.copy(); v = d[col].astype(float).values
        if demean: v = v - v.mean()
        # drop nights with < minn games
        cnt = d.groupby('night').size(); ok = d.night.map(cnt) >= minn; v = v[ok.values]; nights = list(d.night[ok])
        if drift: return drift_stat(v, nights, label), None
        o, st = summarize_R(v, nights, label); o['n_games_dropped_small_nights'] = int((~ok).sum()); o['mean_resid_pts'] = round(float(d[col].mean()), 3); o['sd_resid_pts'] = round(float(d[col].std()), 3); return o, st
    for lab, d in (('A1_2027_all_nights', g[g.season == 2027]), ('A2_2026_full', g[g.season == 2026]), ('A3_2025_full', g[g.season == 2025]), ('A4_2024_full', g[g.season == 2024]), ('A5_2027_Nov3_Dec2', g[(g.season == 2027) & (g.night <= '2026-12-02')]), ('S_2027_Dec3_9_desc', g[(g.season == 2027) & (g.night >= '2026-12-03')])):
        o, st = run(d, lab); out[lab] = o; keep[lab] = st
        out[lab + '|raw'] = run(d, lab + '|raw', demean=False)[0]
        out[lab + '|ge10'] = run(d, lab + '|ge10', minn=10)[0]
        out[lab + '|drift_adj'] = run(d, lab + '|drift_adj', drift=True)[0]
        dm = d.dropna(subset=['mean_total']).assign(rm=lambda x: x['T'] - x['mean_total'])
        if len(dm) > 200: out[lab + '|model_resid'] = run(dm, lab + '|model_resid', col='rm')[0]
    for yr in (2024, 2025, 2026):
        d = g[(g.season == yr) & (g.night >= f'{yr-1}-11-01') & (g.night <= f'{yr-1}-12-09')]
        if len(d) > 50: out[f'SW_{yr}_Nov1_Dec9'] = run(d, f'SW_{yr}_Nov1_Dec9')[0]
    out['C_effective_legs'] = {k: part_C(keep[k]['rho'], keep[k]['rhob']) for k in ('A1_2027_all_nights', 'A5_2027_Nov3_Dec2', 'A2_2026_full', 'A3_2025_full', 'A4_2024_full')}
    p = {k: out[k] for k in ('A1_2027_all_nights', 'A2_2026_full', 'A3_2025_full', 'A4_2024_full')}
    out['VERDICT'] = dict(A1_pass=p['A1_2027_all_nights']['CI_lower_gt_1'], past_pass={k: p[k]['CI_lower_gt_1'] for k in ('A2_2026_full', 'A3_2025_full', 'A4_2024_full')}, REAL=bool(p['A1_2027_all_nights']['CI_lower_gt_1'] and p['A1_2027_all_nights']['n_days'] >= 14 and any(p[k]['CI_lower_gt_1'] for k in ('A2_2026_full', 'A3_2025_full', 'A4_2024_full'))))
    return out
# ---------------- legs (B, D) ----------------
def align(S, pk):
    return [dict(x, y=(x['y'] if x['side'] == 'yes' else 1 - x['y']), **{pk: (x[pk] if x['side'] == 'yes' else 1 - x[pk])}) for x in S]
def leg_stats(S, pk, label):
    """S: settled legs with y, p (pk), game, legdate. Q (night ratio on game-aggregated residuals), R_leg_game, R_leg_night"""
    e = np.array([x['y'] - x[pk] for x in S]); v = np.array([x[pk] * (1 - x[pk]) for x in S]); gm = [x['game'] for x in S]; nt = [x['legdate'] for x in S]
    # game-aggregated residuals s_g with the night of the game
    gs = collections.defaultdict(float); gn = {}; gv = collections.defaultdict(float)
    for ei, vi, g_, n_ in zip(e, v, gm, nt): gs[g_] += ei; gn[g_] = n_; gv[g_] += vi
    gl = sorted(gs); s = np.array([gs[k] for k in gl]); gnights = [gn[k] for k in gl]; vg = np.array([gv[k] for k in gl])
    labs, Sn, Qn, Nn = night_arrays(s, gnights); keep = Nn >= 3; labs = [l for l, k in zip(labs, keep) if k]; Sn, Qn, Nn = Sn[keep], Qn[keep], Nn[keep]
    Qs = R_stat(Sn, Qn); Rb, idx = night_boot(Sn, Qn, Nn); sm = np.isin(np.array(gnights), labs); pn = perm_null(s[sm], [n for n, k in zip(gnights, sm) if k])
    Rgame = float((s ** 2).sum() / v.sum()); Rnight = float(sum(Sn ** 2) / v.sum())
    # night bootstrap for the leg-level R_night and R_game (denominator from legs of resampled nights)
    nvar = collections.defaultdict(float)
    for g_, vv in gv.items(): nvar[gn[g_]] += vv
    Vn = np.array([nvar[l] for l in labs]); Sg = np.array([sum(si ** 2 for si, gg in zip(s, gnights) if gg == l) for l in labs])
    Rn_b = (Sn[idx] ** 2).sum(1) / Vn[idx].sum(1); Rg_b = Sg[idx].sum(1) / Vn[idx].sum(1)
    mean_n = [(l, int(sum(1 for x in S if x['legdate'] == l)), int(Nn[i]), round(float(np.mean([x['y'] - x[pk] for x in S if x['legdate'] == l])), 4), round(float(sum(x['y'] - x[pk] for x in S if x['legdate'] == l) / math.sqrt(sum(x[pk] * (1 - x[pk]) for x in S if x['legdate'] == l))), 2)) for i, l in enumerate(labs)]
    dd = sorted({x['legdate'] for x in S}); rho = rho_from_R(Qs, Nn)
    return dict(label=label, p_arm=pk, date_min=dd[0], date_max=dd[-1], n_days=len(dd), n_legs=len(S), n_games=len(gl), flag='ok' if len(dd) >= 14 else 'TOO SHORT (n_days<14)',
                Q_night_on_game_residuals=round(Qs, 3), Q_CI95_night=[round(float(np.percentile(Rb, 2.5)), 3), round(float(np.percentile(Rb, 97.5)), 3)], Q_perm_null_mean=round(float(pn.mean()), 3), Q_perm_null_95=[round(float(np.percentile(pn, 2.5)), 3), round(float(np.percentile(pn, 97.5)), 3)], Q_perm_p=round(float((pn >= Qs).mean()), 4), rho_hat=round(rho, 4),
                R_leg_game_Exp198=round(Rgame, 3), R_leg_game_CI95_night=[round(float(np.percentile(Rg_b, 2.5)), 3), round(float(np.percentile(Rg_b, 97.5)), 3)], R_leg_night=round(Rnight, 3), R_leg_night_CI95_night=[round(float(np.percentile(Rn_b, 2.5)), 3), round(float(np.percentile(Rn_b, 97.5)), 3)],
                mean_y_minus_p=round(float(e.mean()), 4), per_night_date_nlegs_ngames_meanres_z=mean_n)
def part_B():
    rows, trk = E288.tracker_total('2026-12-03', '2026-12-09'); cov = collections.Counter(); R = E288.arms(rows, E288.forecasts(), E288.closes(), cov); res, voids = E288.rk()
    S, un = V.settle_tracker(R, trk, res, voids, 'exp294'); out = dict(coverage=dict(cov, tracker_total_legs=len(rows), settled=len(S), unsettled=un))
    out['B1_p_model'] = leg_stats(S, 'p_model', 'B1 CBB total legs Dec 3-9, p_model (pooled YES+NO, pre-registered)'); out['B2_p_close'] = leg_stats(S, 'p_close', 'B2 CBB total legs Dec 3-9, p_close (pooled, pre-registered)')
    out['B1s_p_model_aligned_POSTHOC'] = leg_stats(align(S, 'p_model'), 'p_model', 'B1s sign-aligned p_model (post-hoc, Addendum 2)'); out['B2s_p_close_aligned_POSTHOC'] = leg_stats(align(S, 'p_close'), 'p_close', 'B2s sign-aligned p_close (post-hoc)')
    for side in ('yes', 'no'): out['desc_' + side + '_p_model'] = leg_stats([x for x in S if x['side'] == side], 'p_model', 'desc side ' + side)
    return out
def tracker_player(sport, markets, lo, hi):
    last = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
        if f'"{sport}"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != sport or r.get('market') not in markets or not r.get('tip') or not r.get('logged_at'): continue
        a, b = r.get('ask'), r.get('bid')
        if a is None or b is None or a <= b or not (0.70 <= a <= 0.97) or not (0.03 < (a + b) / 2 < 0.97) or r.get('model_p') is None: continue
        lead = (X.ep(r['tip'].replace('Z', '+00:00')) - X.ep(r['logged_at'].replace('Z', '+00:00'))) / 3600
        if lead <= 0 or lead > 3: continue
        d = datetime.datetime.fromisoformat(r['tip'].replace('Z', '+00:00')).astimezone(PT).strftime('%Y-%m-%d')
        if not (lo <= d <= hi): continue
        k = (r['ticker'], r['side'].lower())
        if k not in last or lead < last[k]['lead']: last[k] = dict(ticker=r['ticker'], side=r['side'].lower(), lead=lead, ask=float(a), bid=float(b), p_model=float(r['model_p']), game=str(r['game_id']), legdate=d)
    return list(last.values())
def part_D():
    out = {}; res, voids = E288.rk(); trk = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'results.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): trk[r['ticker']] = r['result']
    for cell, sport, mk in (('D1_V340a_NBA_props', 'nba', {'player_points', 'player_rebounds', 'player_assists', 'player_threes'}), ('D2_V340b_NHL_points', 'nhl', {'player_points'})):
        rows = tracker_player(sport, mk, '2026-12-03', LAST); S, un = V.settle_tracker(rows, dict(trk), res, voids, 'exp295'); o = dict(coverage=dict(rows=len(rows), settled=len(S), unsettled=un))
        if len(S) >= 30: o['all_pooled_preregistered'] = leg_stats(S, 'p_model', cell + ' all legs pooled'); o['all_aligned_POSTHOC'] = leg_stats(align(S, 'p_model'), 'p_model', cell + ' sign-aligned (post-hoc)'); [o.__setitem__(sd, leg_stats([x for x in S if x['side'] == sd], 'p_model', cell + ' ' + sd)) for sd in ('yes', 'no') if sum(1 for x in S if x['side'] == sd) >= 30]
        out[cell] = o
    return out
if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if what in ('A', 'all'):
        a = part_A(); json.dump(dict(run_at=F.now_pt(), **a), open(os.path.join(H, 'exp294_results_A.json'), 'w'), indent=1, default=float); print(json.dumps({k: v for k, v in a.items() if k.startswith(('A', 'VERDICT'))}, default=float)[:6000])
    if what in ('B', 'all'):
        b = part_B(); json.dump(dict(run_at=F.now_pt(), **b), open(os.path.join(H, 'exp294_results_B.json'), 'w'), indent=1, default=float); print(json.dumps(b, default=float)[:5000])
    if what in ('D', 'all'):
        d = part_D(); json.dump(dict(run_at=F.now_pt(), **d), open(os.path.join(H, 'exp295_results.json'), 'w'), indent=1, default=float); print(json.dumps(d, default=float)[:5000])
