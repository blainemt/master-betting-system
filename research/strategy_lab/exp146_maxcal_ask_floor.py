#!/usr/bin/env python3
"""Exp 146: independently reproduce Blindspots pass 42 (9e365d99b) on the 80% floor when ask < .80, and compare
calibrated-only vs max(cal, ask) >= .80 vs the intended min(cal, ask) >= .80 (cal AND ask).
PAPER / READ-ONLY / OFFLINE.  k_legs.parquet only.  No RFQ, no order, no DB write.  Blindspots folder not written."""
import os, sys, json, math, zlib, collections, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import exp144_model_floor_75_vs_80 as E
B = 2000; B1 = 1000
def boot(x, col, cid, B=B):
    if len(x) == 0: return dict(mean=None, ci=[None, None])
    g = x.groupby('game'); s = g[col].sum().values; n = g.size().values.astype(float)
    k = np.random.default_rng(zlib.crc32(cid.encode())).integers(0, len(s), (B, len(s))); v = s[k].sum(1) / n[k].sum(1)
    return dict(mean=float(s.sum() / n.sum()), ci=[float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))])
def arm(x, pcol, cid, B=B):
    if len(x) < 1: return dict(n=0)
    x = x.assign(ha=(x.y - x.a), hm=(x.y - x[pcol]), r=(x.y - x.a - 0.07 * x.a * (1 - x.a)) * 100)
    days = sorted(x.day.unique())
    o = dict(n=len(x), n_games=int(x.game.nunique()), n_days=len(days), date_min=days[0] if days else None, date_max=days[-1] if days else None, TOO_SHORT=len(days) < 14,
             mean_model=float(x[pcol].mean()), mean_ask=float(x.a.mean()), hit=float(x.y.mean()))
    ha, hm, rr = boot(x, 'ha', cid + '|ha', B), boot(x, 'hm', cid + '|hm', B), boot(x, 'r', cid + '|r', B)
    o.update(hit_minus_ask=ha['mean'], hit_minus_ask_ci=ha['ci'], hit_minus_model=hm['mean'], hit_minus_model_ci=hm['ci'], r=rr['mean'], r_ci=rr['ci'])
    return o
def windows(x, pcol, cid, B=B):
    o = {'primary': arm(x[x.win.isin(['early', 'late'])], pcol, cid + '|p', B)}
    for w in ('early', 'late', 'barred'):
        o[w] = arm(x[x.win == w], pcol, cid + '|' + w, B)
    return o
def main():
    K = E.load(); Ks = E.load(include_sat=True)
    # production aliases already: cal, raw, a, y, r, win, sat
    K['maxca'] = np.where(K.cal.notna(), np.fmax(K.cal, K.a), K.a); K['minca'] = np.where(K.cal.notna(), np.fmin(K.cal, K.a), np.nan)
    Ks['maxca'] = np.where(Ks.cal.notna(), np.fmax(Ks.cal, Ks.a), Ks.a); Ks['minca'] = np.where(Ks.cal.notna(), np.fmin(Ks.cal, Ks.a), np.nan)
    prim = lambda d: d[d.win.isin(['early', 'late'])]
    R = dict(note='Independent reproduction of Blindspots 9e365d99b plus rule comparison. cal = production cal_prob (YES) / served model (NO).')
    # ---- (1) reproduce Blindspots universe: NBA+NHL, served model_p >= .80, sat dropped, Nov 6-27
    U = prim(K[K.league.isin(['nba', 'nhl']) & K.raw.notna() & (K.raw >= .80)])
    gaps = [('<=-0.05', U[U.raw - U.a <= -.05]), ('-0.05 to 0', U[(U.raw - U.a > -.05) & (U.raw - U.a <= 0)]),
            ('0 to 0.03', U[(U.raw - U.a > 0) & (U.raw - U.a <= .03)]), ('0.03 to 0.05', U[(U.raw - U.a > .03) & (U.raw - U.a <= .05)]),
            ('0.05 to 0.10', U[(U.raw - U.a > .05) & (U.raw - U.a <= .10)]), ('>0.10', U[U.raw - U.a > .10])]
    R['gap_bins_B1000'] = {n: arm(x, 'raw', 'E146|gap1|' + n, B1) for n, x in gaps}
    R['gap_bins_B2000'] = {n: arm(x, 'raw', 'E146|gap2|' + n, B) for n, x in gaps}
    RC = U[U.a < .80]  # the rule case: served model >= .80, ask < .80
    R['rule_case'] = dict(windows(K[K.league.isin(['nba', 'nhl']) & K.raw.notna() & (K.raw >= .80) & (K.a < .80)], 'raw', 'E146|rc', B),
                          B1000=arm(RC, 'raw', 'E146|rc1', B1),
                          sat_included=arm(prim(Ks[Ks.league.isin(['nba', 'nhl']) & Ks.raw.notna() & (Ks.raw >= .80) & (Ks.a < .80)]), 'raw', 'E146|rcsat', B),
                          with_NFL=arm(prim(K[K.raw.notna() & (K.raw >= .80) & (K.a < .80)]), 'raw', 'E146|rcnfl', B))
    fams = {}
    for (lg, fam, sd), g in RC.groupby(['league', 'family', 'side']):
        fams[f'{lg}|{fam}|{sd}'] = arm(g, 'raw', f'E146|fam|{lg}|{fam}|{sd}', B)
    R['rule_case_by_family'] = fams
    # 2.4x claim
    hit, ask, model = float(RC.y.mean()), float(RC.a.mean()), float(RC.raw.mean())
    def j(p, n): return float(p ** n)
    R['joint_claim'] = dict(n_legs_rule_case=len(RC), hit=hit, mean_ask=ask, mean_model=model,
                            n10=dict(p80=j(.80, 10), p_hit=j(hit, 10), p_hit_rounded_734=j(.734, 10), p_ask=j(ask, 10), p_model=j(model, 10),
                                     ratio_80_over_hit=j(.80, 10) / j(hit, 10), ratio_80_over_734=j(.80, 10) / j(.734, 10), ratio_80_over_ask=j(.80, 10) / j(ask, 10)),
                            n20=dict(p80=j(.80, 20), p_hit=j(hit, 20), p_hit_rounded_734=j(.734, 20), p_ask=j(ask, 20),
                                     ratio_80_over_hit=j(.80, 20) / j(hit, 20), ratio_80_over_734=j(.80, 20) / j(.734, 20)))
    # night-level 10-leg all-subsets (esym) on the rule-case pool, NBA+NHL, one-per-player already? use all rule-case legs that night
    def esym_one(vals, n):
        V = np.asarray(vals, float); N = len(V); e = np.zeros(n + 1); e[0] = 1.0
        for v in V: e[1:] = e[1:] + e[:-1] * v
        return float(e[n] / math.comb(N, n))
    nights = []
    for d, g in RC.groupby('day'):
        if len(g) < 10: continue
        nights.append(dict(day=d, N=len(g), J=esym_one(g.y, 10), Pm=esym_one(g.raw, 10), Pa=esym_one(g.a, 10), P80=0.80 ** 10))
    if nights:
        D = pd.DataFrame(nights)
        R['joint_claim']['esym_10_per_night'] = dict(nights=len(D), mean_J=float(D.J.mean()), mean_Pm=float(D.Pm.mean()), mean_Pa=float(D.Pa.mean()),
                                                     P80=0.80 ** 10, ratio_80_over_J=float((0.80 ** 10) / D.J.mean()) if D.J.mean() > 0 else None,
                                                     ratio_Pm_over_J=float(D.Pm.mean() / D.J.mean()) if D.J.mean() > 0 else None,
                                                     nights_detail=[{k: (v if not isinstance(v, float) else round(v, 6)) for k, v in r.items()} for r in D.to_dict('records')])
    # ---- (2) rule comparison on the same k_legs primary window, all leagues (and NBA+NHL)
    sets = {
        'cal>=.80 (standing, Exp 144)': lambda d: d[d.cal >= .80],
        'max(cal,ask)>=.80 (literal Blindspots wording)': lambda d: d[d.maxca >= .80],
        'min(cal,ask)>=.80 (intended: cal AND ask; do not count 0.75-ask legs)': lambda d: d[d.minca >= .80],
        'ask>=.80 only': lambda d: d[d.a >= .80],
        'cal>=.80 and ask<.80 (legs the intended rule drops)': lambda d: d[(d.cal >= .80) & (d.a < .80)],
        'served model>=.80 and ask<.80 (Blindspots rule case; raw, not cal)': lambda d: d[d.raw.notna() & (d.raw >= .80) & (d.a < .80)],
    }
    R['rule_sets'] = {}
    for scope, df in (('ALL', K), ('NBA+NHL', K[K.league.isin(['nba', 'nhl'])])):
        R['rule_sets'][scope] = {}
        for name, fn in sets.items():
            x = fn(df)
            R['rule_sets'][scope][name] = windows(x, 'cal' if 'raw' not in name.lower() or 'served' not in name.lower() else 'raw', 'E146|set|' + scope + '|' + name[:20], B)
        # overlaps
        A = prim(sets['cal>=.80 (standing, Exp 144)'](df)); C = prim(sets['min(cal,ask)>=.80 (intended: cal AND ask; do not count 0.75-ask legs)'](df))
        D = prim(sets['ask>=.80 only'](df)); Mx = prim(sets['max(cal,ask)>=.80 (literal Blindspots wording)'](df))
        def key(z): return set(zip(z.ticker, z.side, z.day))
        ka, kc, kd, km = map(key, (A, C, D, Mx))
        R['rule_sets'][scope]['overlaps_primary'] = dict(
            n_cal=len(ka), n_min=len(kc), n_ask=len(kd), n_max=len(km),
            cal_only_not_min=len(ka - kc), min_only_not_cal=len(kc - ka),
            cal_equals_min=ka == kc, min_equals_ask=kc == kd, max_equals_union_cal_or_ask=km == (ka | kd),
            share_of_ask80_that_clear_cal=len(kc) / len(kd) if kd else None,
            share_of_cal80_that_clear_ask80=len(kc) / len(ka) if ka else None,
        )
    # by league x side for intended drop set and the three floors
    R['rule_sets_by_group'] = {}
    for gn, gf in [('ALL', lambda d: d), ('NBA yes', lambda d: d[(d.league == 'nba') & (d.side == 'yes')]),
                   ('NBA no', lambda d: d[(d.league == 'nba') & (d.side == 'no')]),
                   ('NHL yes', lambda d: d[(d.league == 'nhl') & (d.side == 'yes')]),
                   ('NHL no', lambda d: d[(d.league == 'nhl') & (d.side == 'no')]),
                   ('NFL yes', lambda d: d[(d.league == 'nfl') & (d.side == 'yes')]),
                   ('NFL no', lambda d: d[(d.league == 'nfl') & (d.side == 'no')])]:
        R['rule_sets_by_group'][gn] = {nm: windows(fn(gf(K)), 'cal', 'E146|g|' + gn + '|' + nm[:12], B)
                                       for nm, fn in [('cal>=.80', sets['cal>=.80 (standing, Exp 144)']),
                                                      ('max(cal,ask)>=.80', sets['max(cal,ask)>=.80 (literal Blindspots wording)']),
                                                      ('min(cal,ask)>=.80', sets['min(cal,ask)>=.80 (intended: cal AND ask; do not count 0.75-ask legs)']),
                                                      ('ask>=.80', sets['ask>=.80 only']),
                                                      ('cal>=.80 & ask<.80', sets['cal>=.80 and ask<.80 (legs the intended rule drops)'])]}
    # is min(cal,ask)>=.80 just ask>=.80?  For NBA YES almost; overall no.
    R['plain_reading'] = dict(
        literal_max_includes_ask80_or_cal80='max(cal, ask) >= .80 INCLUDES every ask>=.80 leg (even with model << .80) AND every cal>=.80 leg with ask < .80. It is the opposite of "don\'t count 0.75-ask legs as 80% legs".',
        intended_min_is_cal_and_ask='min(cal, ask) >= .80 is cal >= .80 AND ask >= .80. That is the rule that drops the 0.75-ask / 0.80-model legs.',
        is_it_just_ask80='For NBA YES, cal >= .80 already forces ask >= ~.80 (Exp 144: 99.9%), so min(cal, ask) >= .80 is almost the same as ask >= .80 and also almost the same as cal >= .80. For NO legs (cal = raw model), min is a real extra constraint: it drops model>=.80 / ask<.80 and also drops ask>=.80 / model<.80 relative to ask-only. So the intended rule is NOT "just ask >= .80" on the full book: it is (calibrated p >= .80) AND (ask >= .80). On NBA YES only, yes, it collapses to ask >= .80.',
    )
    json.dump(R, open(os.path.join(H, 'exp146_maxcal_ask_floor_results.json'), 'w'), indent=1, default=str)
    return R
if __name__ == '__main__':
    main(); print('done')
