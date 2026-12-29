"""Exp 198 analysis (IDEA-260 miss clustering by game + per-game-cap what-if, TEST ONLY). Spec exp198_SPEC_exploratory.md. Read-only; builder untouched."""
import sys, os, json, math
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, pandas as pd
import exp197_lib as L
SEED = 20261204; B = 2000
OUT = {}
df, audit, unmatched, nrg = L.load()
OUT['join_audit'] = dict(audit, regrade_rows=nrg, unmatched=unmatched, ticket_leg_rows=int(len(df)))
df['series'] = df.ticker.str.split('-').str[0]; df['gk'] = df.ticker.str.split('-').str[1]
def sport_of(s): return 'NBA' if s.startswith('KXNBA') else 'NHL' if s.startswith('KXNHL') else 'CBB' if s.startswith('KXNCAAMB') else 'OTHER'
def type_of(s): return 'LINE' if any(s.endswith(x) for x in ('TOTAL', 'SPREAD', 'GAME')) else 'PROP'
df['sport'] = df.series.map(sport_of); df['mtype'] = df.series.map(type_of)
# ---- unique legs
u = df.groupby(['ticker', 'side']).agg(y=('y', 'first'), cal=('cal', 'mean'), ask=('ask', 'mean'), gk=('gk', 'first'), series=('series', 'first'), sport=('sport', 'first'), mtype=('mtype', 'first'), legdate=('legdate', 'first')).reset_index()
u['m'] = 1 - u.y; u['q'] = 1 - u.cal; u['game'] = u.gk
OUT['unique_leg_audit'] = dict(n_unique=int(len(u)), y_conflicts=int((df.groupby(['ticker', 'side']).y.nunique() > 1).sum()), cal_varies_across_tickets=int((df.groupby(['ticker', 'side']).cal.nunique() > 1).sum()), missing_cal=int(u.cal.isna().sum()))

def idea56(d, datecol='legdate'):
    ds = sorted(d[datecol].dropna().unique()); return dict(n_unique_legs=int(len(d)), n_games=int(d.game.nunique()), n_days=len(ds), date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None)
def gtab(d):
    t = d.assign(e=d.m - d.q, v=d.q * (1 - d.q), one=1.0).groupby('game').agg(K=('m', 'sum'), E=('q', 'sum'), V=('v', 'sum'), n=('one', 'sum'))
    return t
def Rstat(K, E, V, n, center=False):
    if center:
        delta = (K.sum() - E.sum()) / n.sum(); E = E + delta * n
    return float(((K - E) ** 2).sum() / V.sum())
def overdisp(d, min_games=10, min_legs=30, labels=True):
    o = idea56(d)
    if o['n_games'] < min_games or o['n_unique_legs'] < min_legs: o['note'] = 'pending (<%d games or <%d legs)' % (min_games, min_legs); return o
    t = gtab(d); K, E, V, n = (t[c].values for c in ('K', 'E', 'V', 'n'))
    o.update(misses=int(K.sum()), expected_misses=round(float(E.sum()), 2), mean_miss=round(float(K.sum() / n.sum()), 4), mean_q=round(float(E.sum() / n.sum()), 4), R=round(Rstat(K, E, V, n), 3), R_centered=round(Rstat(K, E, V, n, True), 3), mean_legs_per_game=round(float(n.mean()), 2))
    rng = np.random.default_rng(SEED); ix = rng.integers(0, len(t), size=(B, len(t))); r = []; rc = []
    for i in range(B):
        a = ix[i]; r.append(Rstat(K[a], E[a], V[a], n[a])); rc.append(Rstat(K[a], E[a], V[a], n[a], True))
    o['R_CI95'] = [round(float(np.percentile(r, 2.5)), 3), round(float(np.percentile(r, 97.5)), 3)]; o['R_centered_CI95'] = [round(float(np.percentile(rc, 2.5)), 3), round(float(np.percentile(rc, 97.5)), 3)]
    # contribution
    c = (K - E) ** 2; ordr = np.argsort(-c); tot = c.sum()
    o['top3_share_of_sumsq'] = round(float(c[ordr[:3]].sum() / tot), 3) if tot > 0 else None
    o['top_games'] = [dict(game=t.index[i], K=float(K[i]), E=round(float(E[i]), 2), n=int(n[i])) for i in ordr[:3]]
    for k in (1, 3):
        keep = np.ones(len(t), bool); keep[ordr[:k]] = False
        o[f'R_without_top{k}'] = round(Rstat(K[keep], E[keep], V[keep], n[keep]), 3); o[f'R_centered_without_top{k}'] = round(Rstat(K[keep], E[keep], V[keep], n[keep], True), 3)
    fl = []
    if o['n_days'] < 14: fl.append('TOO SHORT (n_days<14)')
    if o['n_games'] < 100: fl.append('TOO FEW GAMES (<100)')
    if o['R_CI95'][1] - o['R_CI95'][0] > 1.0: fl.append('TOO THIN (R CI width>1)')
    o['flag'] = '; '.join(fl) or 'ok'
    return o
R1 = {}
R1['ALL'] = overdisp(u)
for s in ('NBA', 'NHL', 'CBB'): R1['sport:' + s] = overdisp(u[u.sport == s])
for t_ in ('PROP', 'LINE'): R1['type:' + t_] = overdisp(u[u.mtype == t_])
for s in ('NBA', 'NHL', 'CBB'):
    for t_ in ('PROP', 'LINE'):
        d = u[(u.sport == s) & (u.mtype == t_)]
        if len(d): R1[f'{s}x{t_}'] = overdisp(d)
R1['by_series_counts'] = u.groupby('series').size().to_dict()
a = R1['ALL']
R1['BAR'] = dict(R=a['R'], R_CI95=a['R_CI95'], n_games=a['n_games'], R_gt_1_5=bool(a['R'] > 1.5), CI_lower_gt_1=bool(a['R_CI95'][0] > 1), games_ge_100=bool(a['n_games'] >= 100),
                 verdict=('PASS' if (a['R'] > 1.5 and a['R_CI95'][0] > 1 and a['n_games'] >= 100) else 'NOT PASSED') + '; ' + a['flag'] + (' (cannot pass with <100 games)' if a['n_games'] < 100 else ''))
OUT['PRIMARY_unique_legs_cal_p'] = R1

# ---- SECONDARY chalk (market mid q, not cal p)
try:
    import exp194_lib as CH
    cl = CH.load_legs(); comp = CH.settled_complete_dates(); okd = [d for d, v in comp.items() if v['unsettled'] == 0]
    cl = cl[cl.gdate.isin(okd) & cl.binary].copy(); cl['mid'] = (cl.ask + cl.bid) / 2
    c2 = cl.assign(m=1 - cl.y, q=1 - cl.mid, legdate=cl.gdate, mtype=np.where(cl.mtype == 'PROP', 'PROP', 'LINE'))
    S = {'q_is': 'market mid (NOT cal p); chalk legs ask>=.90, binary, settled-complete dates', 'dates': okd, 'ALL': overdisp(c2)}
    for s in ('NBA', 'NHL', 'CBB'):
        S['sport:' + s] = overdisp(c2[c2.sport == s])
        for t_ in ('PROP', 'LINE'):
            d = c2[(c2.sport == s) & (c2.mtype == t_)]
            if len(d): S[f'{s}x{t_}'] = overdisp(d)
    for t_ in ('PROP', 'LINE'): S['type:' + t_] = overdisp(c2[c2.mtype == t_])
    OUT['SECONDARY_chalk_market_mid_q_descriptive'] = S
except Exception as e:
    OUT['SECONDARY_chalk_market_mid_q_descriptive'] = dict(error=repr(e))

# ---- WHAT-IF cap
rows = [json.loads(l) for l in open(os.path.join(L.ROOT, 'data', 'real_kalshi_combos.jsonl')) if l.strip()]
won = {r['corrects_ref_id']: str(r.get('won')) == 'True' for r in rows if r.get('event') == 'missed_legs_final_regrade' and str(r.get('graded_complete')) == 'True'}
def cap_ticket(t, cap):
    keep = []
    for g, s in t.groupby('game'):
        keep.append(s.sort_values(['cal', 'leg_pos'], ascending=[False, True]).head(cap))
    return pd.concat(keep)
def pbin_ge(ps, k):  # P(wins >= k), Poisson-binomial
    dist = np.array([1.0])
    for p in ps: dist = np.convolve(dist, [1 - p, p])
    return float(dist[k:].sum())
def whatif(d_all, label):
    refs = sorted(d_all.ref.unique()); res = {}
    for name, cap in (('original', None), ('cap3', 3), ('cap2', 2)):
        P = []; allhit = []; mult = []; ev = []; kept = []; changed = 0; w_orig = []
        for r in refs:
            t = d_all[d_all.ref == r]
            tt = t if cap is None else cap_ticket(t, cap)
            if cap is not None and len(tt) < len(t): changed += 1
            P.append(float(tt.cal.prod())); allhit.append(bool((tt.y == 1).all())); mult.append(float((1 / tt.ask).prod())); ev.append(float((tt.cal / tt.ask).prod())); kept.append(len(tt)); w_orig.append(won.get(r))
        P = np.array(P); mult = np.array(mult)
        o = dict(n_tickets=len(refs), tickets_changed=changed, mean_legs_kept=round(float(np.mean(kept)), 2), sum_modelled_P_allhit_expected_wins=round(float(P.sum()), 4), realized_wins_by_kept_legs=int(sum(allhit)), geo_mean_multiplier_proxy=round(float(np.exp(np.log(mult).mean())), 1), median_multiplier_proxy=round(float(np.median(mult)), 1), mean_modelled_EV_per_dollar_at_ask=round(float(np.mean(ev)), 4),
                 P_wins_ge_realized_indep_tickets=round(pbin_ge(P, int(sum(allhit))), 4), realized_wins_regrade_won_flag=int(sum(1 for x in w_orig if x)) if name == 'original' else None)
        res[name] = o
        res.setdefault('_mult', {})[name] = mult
    for nm in ('cap3', 'cap2'):
        ratio = res['_mult'][nm] / res['_mult']['original']; res[nm]['multiplier_ratio_vs_original_geo'] = round(float(np.exp(np.log(ratio).mean())), 4); res[nm]['multiplier_ratio_median'] = round(float(np.median(ratio)), 4); res[nm]['P_ratio_vs_original'] = round(res[nm]['sum_modelled_P_allhit_expected_wins'] / res['original']['sum_modelled_P_allhit_expected_wins'], 3)
    res.pop('_mult'); res['idea56'] = L.idea56(d_all); res['games_per_ticket_max_legs_in_one_game_mean'] = round(float(d_all.groupby(['ref', 'game']).size().groupby('ref').max().mean()), 2)
    return res
W = {'ALL_54_tickets': whatif(df, 'all'), 'FLOOR_TIER_30': whatif(df[df.tier != 'none'], 'floor'), 'NON_FLOOR_24': whatif(df[df.tier == 'none'], 'nofloor')}
# audit proxy vs receipt multiplier
OUT['WHATIF_cap_TEST_ONLY_conflicts_with_standing_no_cap_order'] = W
json.dump(OUT, open(os.path.join(H, 'exp198_analysis_results.json'), 'w'), indent=1, default=str)
print(json.dumps(OUT, default=str)[:200000])
