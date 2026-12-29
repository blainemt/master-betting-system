"""Exp 197 analysis (IDEA-259). Spec exp197_SPEC_exploratory.md. Read-only."""
import sys, os, json, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import exp197_lib as L
OUT = {}; df, audit, unmatched, nrg = L.load(); OUT['join_audit'] = dict(audit, regrade_rows=nrg, unmatched=unmatched, legs=int(len(df)), ask_missing=int(df.ask.isna().sum()), cal_missing=int(df.cal.isna().sum()))
OUT['pool_rank_logged'] = dict(legs_with_a_rank_field=int(df.has_rank_field.sum()), receipts_with_rank_field=sorted(df[df.has_rank_field].receipt.unique().tolist())[:12], floor_tier_legs_with_rank_field=int(df[(df.tier != 'none')].has_rank_field.sum()),
                               note='rank_p on Dec 2 receipts is a probability value (descending within the ticket), not a pool-rank column; no rank field on any floor-tier (Dec 3) receipt; proxy used = within-ticket cal tercile')
def strip(o):
    if isinstance(o, dict): return {k: strip(v) for k, v in o.items() if k not in ('_calc', '_pt')}
    return o
def setrun(d, nm):
    R = {}; d = d.copy()
    G = {}
    for g, m in (('SHORT', d.group == 'SHORT'), ('MID', d.group == 'MID'), ('LONG60', d.group == 'LONG60'), ('LONGER', d.longer)):
        s = d[m]; o = dict(n_legs=int(len(s)))
        if len(s):
            o.update(gap_cal=L.gap(s, 'cal'), gap_ask=L.gap(s, 'ask')); o['tier_mix_legs'] = s.tier.value_counts().to_dict(); o['n_tickets'] = int(s.ref.nunique())
        G[g] = o
    sh = set(map(tuple, d[~d.longer][['ticker', 'side']].values)); lg = d[d.longer]; G['LONGER']['share_of_longer_legs_also_in_a_SHORT_ticket'] = round(float(np.mean([(a, b) in sh for a, b in lg[['ticker', 'side']].values])), 4) if len(lg) else None
    R['groups'] = G
    C = {}
    for nm2, mask in (('MID_vs_SHORT', d.group == 'MID'), ('LONG60_vs_SHORT', d.group == 'LONG60'), ('LONGER_vs_SHORT', d.longer)):
        C[nm2] = {col: L.contrast_plain(d, col, mask) for col in ('cal', 'ask')}
    R['contrast_unadjusted'] = C
    A = {}; keep = {}
    for nm2, mask in (('LONGER_vs_SHORT', None), ('MID_vs_SHORT', d.group == 'MID'), ('LONG60_vs_SHORT', d.group == 'LONG60')):
        for col in ('cal', 'ask'):
            r = L.dadj(d, col, mask); keep[(nm2, col)] = r; A[f'{nm2}|{col}'] = strip(r)
    R['contrast_tier_adjusted'] = A
    r = keep[('LONGER_vs_SHORT', 'cal')]
    if 'D_adj_pp' in r:
        n_l = int(d[d.longer & d.cal.notna()].shape[0]); ndays = int(d[d.longer].legdate.nunique()); slate_days = int(d[d.longer].slate_date.dropna().nunique())
        R['BAR'] = dict(D_adj_pp=r['D_adj_pp'], CI95=r['CI95'], n_longer_legs_in_tiers=r['n_longer'], n_longer_legs_all=n_l, n_leg_days=ndays, n_slate_days=slate_days, tiers=r['tiers'],
                        D_le_minus4=bool(r['D_adj_pp'] <= -4), CI_upper_lt_0=bool(r['CI95'][1] < 0), n_ge_300=bool(r['n_longer'] >= 300), days_ge_3=bool(ndays >= 3),
                        verdict=('PASS' if (r['D_adj_pp'] <= -4 and r['CI95'][1] < 0 and r['n_longer'] >= 300 and ndays >= 3) else ('PENDING (<3 days)' if ndays < 3 else 'FAIL')) + '; TOO SHORT (n_days<14)')
    if 'D_adj_pp' in r and r.get('_calc'):
        calc, games = r['_calc']; n = len(games); allidx = np.arange(n); logo = {games[i]: calc(np.delete(allidx, i)) * 100 for i in range(n)}
        miss = d[d.longer & (d.y == 0)].groupby('game').size().sort_values(ascending=False); sm = d[~d.longer & (d.y == 0)].groupby('game').size()
        gi = {g: i for i, g in enumerate(games)}; top = [g for g in miss.index if g in gi]
        R['LOGO_D_adj_cal'] = dict(full=r['D_adj_pp'], min=round(float(min(logo.values())), 2), max=round(float(max(logo.values())), 2), game_min=min(logo, key=logo.get), game_max=max(logo, key=logo.get), n_games=n)
        R['blown_games'] = dict(top5=[dict(game=g, missed_longer_ticket_legs=int(miss[g]), missed_short_ticket_legs=int(sm.get(g, 0))) for g in top[:5]],
                                drop_top1=round(float(calc(np.array([i for i in allidx if i not in {gi[x] for x in top[:1]}])) * 100), 2), drop_top3=round(float(calc(np.array([i for i in allidx if i not in {gi[x] for x in top[:3]}])) * 100), 2),
                                share_of_longer_misses_in_top3=round(float(miss.iloc[:3].sum() / miss.sum()), 4) if len(miss) else None, n_longer_misses=int(miss.sum()))
    T = {}
    for tr in (1.0, 2.0, 3.0):
        for g, m in (('SHORT', ~d.longer), ('LONGER', d.longer)):
            s = d[m & (d.cter == tr)]; gg = L.gap(s, 'cal') if len(s) >= 30 else {}; T[f'tercile{int(tr)}|{g}'] = dict(n_legs=int(len(s)), gap_cal_pp=gg.get('gap_pp'), CI95=gg.get('CI95'), hit=round(float(s.y.mean()), 4) if len(s) else None, mean_cal=round(float(s.cal.mean()), 4) if len(s) else None)
    R['within_ticket_cal_tercile_proxy'] = T
    R['tier_level'] = {f'{t}|{g}': dict(n_legs=int(((d.tier == t) & m).sum()), **({k: v for k, v in L.gap(d[(d.tier == t) & m], 'cal').items() if k in ('gap_pp', 'CI95', 'hit', 'mean_ref')} if ((d.tier == t) & m).sum() >= 30 else {})) for t in sorted(d.tier.unique()) for g, m in (('SHORT', ~d.longer), ('LONGER', d.longer))}
    return R
prim = df[df.tier != 'none']; OUT['PRIMARY_floor_tier_tickets'] = setrun(prim, 'primary')
OUT['SECONDARY_all_graded_tickets_Dec1_3_descriptive'] = setrun(df, 'secondary')
OUT['SECONDARY_non_floor_only'] = {g: dict(n_legs=int(((df.tier == 'none') & (df.group == g)).sum()), gap_cal=L.gap(df[(df.tier == 'none') & (df.group == g)], 'cal'), gap_ask=L.gap(df[(df.tier == 'none') & (df.group == g)], 'ask')) for g in ('SHORT', 'MID', 'LONG60')}
json.dump(OUT, open('exp197_analysis_results.json', 'w'), indent=1, default=str)
for k, v in OUT.items(): print('=====', k); print(json.dumps(v, default=str)[:3800])
