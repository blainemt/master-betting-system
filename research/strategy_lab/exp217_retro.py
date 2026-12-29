"""Exp 217 retrospective analyses (spec exp217_SPEC.md, SHA 06b097a9...d3b0 locked 10:10 PM PT before this ran). PAPER, read-only. Writes exp217_retro_results.json + exp217_eval_decisions/*.json."""
import sys, os, json, subprocess, collections, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, pandas as pd
import exp217_lib as L
rng0 = lambda: np.random.default_rng(L.SEED)
def cellboot(d, cell, stat, B=L.B):
    """cell: array of labels per row (None = unused). stat(S, N) with dict label->(sum e, sum y, n). Game-clustered."""
    labs = sorted({c for c in cell if c is not None}); li = {c: i for i, c in enumerate(labs)}
    ug, gi = np.unique(d.game.values, return_inverse=True); G = len(ug); M = np.zeros((G, len(labs), 3))
    for g, c, e, y in zip(gi, cell, d.e.values, d.y.values):
        if c is None: continue
        M[g, li[c], 0] += e; M[g, li[c], 1] += y; M[g, li[c], 2] += 1
    def f(A):
        S = A.sum(0); return stat({c: S[li[c]] for c in labs})
    pt = f(M); rng = rng0(); bs = []
    for _ in range(B):
        v = f(M[rng.integers(0, G, G)])
        if v is not None and v == v: bs.append(v)
    bs = np.array(bs)
    return pt, ([float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))] if len(bs) else [None, None]), bs
def mE(S, c): return S[c][0] / S[c][2] if c in S and S[c][2] > 0 else np.nan
BANDS = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95)]
def idea285(d, label):
    d = d[(d.p >= 0.80) & (d.ask >= 0.80) & (d.ask < 0.95) & d.p.notna()].copy(); d['dd'] = d.p - d.ask
    d['arm'] = np.where(d.dd < 0, 'BELOW', np.where(d.dd >= 0.03, 'ABOVE', None)); d['band'] = pd.cut(d.ask, [0.80, 0.85, 0.90, 0.95], right=False, labels=['.80-.85', '.85-.90', '.90-.95']).astype(str)
    cell = [f'{b}|{a}' if a is not None else None for b, a in zip(d.band, d.arm)]
    bands = ['.80-.85', '.85-.90', '.90-.95']
    def stat(S):
        tot = 0; acc = 0
        for b in bands:
            kb, ka = f'{b}|BELOW', f'{b}|ABOVE'
            if kb in S and ka in S and S[kb][2] > 0 and S[ka][2] > 0:
                w = S[kb][2] + S[ka][2]; acc += w * (mE(S, kb) - mE(S, ka)); tot += w
        return acc / tot if tot else np.nan
    if len(d) == 0 or d.arm.notna().sum() == 0: return dict(label=label, **L.idea56(d), note='empty')
    pt, ci, bs = cellboot(d, cell, stat); p1 = max(float(np.mean(bs <= 0)), 1 / (L.B + 1)) if len(bs) else 1.0
    bt = {}
    for b in bands:
        x = d[d.band == b]; bt[b] = dict(n_all=int(len(x)), e_all_pp=L.pp(x.e.mean()) if len(x) else None)
        for a in ('BELOW', 'ABOVE'):
            z = x[x.arm == a]; bt[b][a] = dict(n=int(len(z)), hit=round(float(z.y.mean()), 4) if len(z) else None, mean_ask=round(float(z.ask.mean()), 4) if len(z) else None, mean_p=round(float(z.p.mean()), 4) if len(z) else None, e_pp=L.pp(z.e.mean()) if len(z) else None)
    a_b = d[d.arm == 'BELOW']; a_a = d[d.arm == 'ABOVE']
    out = dict(label=label, **L.idea56(d), n_BELOW=int(len(a_b)), n_ABOVE=int(len(a_a)), n_mid_excluded=int(d.arm.isna().sum()), dates_BELOW=int(a_b.legdate.nunique()), dates_ABOVE=int(a_a.legdate.nunique()),
               e_BELOW_pp=L.pp(a_b.e.mean()), e_ABOVE_pp=L.pp(a_a.e.mean()), raw_contrast_pp=L.pp(a_b.e.mean() - a_a.e.mean()), within_band_contrast_pp=L.pp(pt), CI95_pp=[L.pp(ci[0]), L.pp(ci[1])], p_one_sided=round(p1, 4), bands=bt)
    out['pass_rule'] = dict(contrast_ge_3pp=bool(pt >= 0.03), ci_lower_gt_0=bool(ci[0] is not None and ci[0] > 0), n_ge_400_per_arm=bool(len(a_b) >= 400 and len(a_a) >= 400), dates_ge_10=bool(d.legdate.nunique() >= 10), below_e_ge_0=bool(a_b.e.mean() >= 0))
    out['PASS'] = all(out['pass_rule'].values()); return out
def removal(d, rem, label):
    rem = np.asarray(rem, bool); cell = np.where(rem, 'R', 'K'); cell = list(cell)
    def stat(S): return mE(S, 'R')
    r = d[rem]; k = d[~rem]
    if len(r) == 0: return dict(label=label, **L.idea56(d), n_removed=0)
    pt, ci, bs = cellboot(d, cell, stat); p1 = max(float(np.mean(bs >= 0)), 1 / (L.B + 1)) if len(bs) else 1.0
    return dict(label=label, **L.idea56(d), n_removed=int(len(r)), removed_games=int(r.game.nunique()), removed_hit=round(float(r.y.mean()), 4), removed_mean_ask=round(float(r.ask.mean()), 4),
                kept_hit=round(float(k.y.mean()), 4) if len(k) else None, all_hit=round(float(d.y.mean()), 4), removed_e_pp=L.pp(pt), removed_e_CI95_pp=[L.pp(ci[0]), L.pp(ci[1])], p_one_sided=round(p1, 4),
                misses_dropped=int((r.y == 0).sum()), total_misses=int((d.y == 0).sum()), hits_dropped=int((r.y == 1).sum()), total_hits=int((d.y == 1).sum()),
                share_misses_dropped=round(float((r.y == 0).sum() / max(1, (d.y == 0).sum())), 4), share_hits_dropped=round(float((r.y == 1).sum() / max(1, (d.y == 1).sum())), 4),
                precision=round(float((r.y == 0).mean()), 4), base_miss=round(float((d.y == 0).mean()), 4))
def cap_safest(d, keys):
    d = d.sort_values(['p', 'ask'], ascending=[False, False]); return d.drop_duplicates(keys).index
def cap_deepest(d, keys):
    d = d.sort_values(['p', 'ask'], ascending=[True, True]); return d.drop_duplicates(keys).index
def legsum(d, label):
    if len(d) == 0: return dict(label=label, n_legs=0)
    pt, ci, _ = cellboot(d, ['A'] * len(d), lambda S: mE(S, 'A'))
    return dict(label=label, **L.idea56(d), hit=round(float(d.y.mean()), 4), mean_ask=round(float(d.ask.mean()), 4), e_pp=L.pp(pt), e_CI95_pp=[L.pp(ci[0]), L.pp(ci[1])], misses=int((d.y == 0).sum()))
def contrast(d, a_mask, b_mask, label):
    cell = list(np.where(a_mask, 'A', np.where(b_mask, 'B', None)))
    if not np.any(a_mask) or not np.any(b_mask): return dict(label=label, n_A=int(np.sum(a_mask)), n_B=int(np.sum(b_mask)), note='one arm empty')
    pt, ci, bs = cellboot(d, cell, lambda S: mE(S, 'A') - mE(S, 'B')); p1 = max(float(np.mean(bs <= 0)), 1 / (L.B + 1))
    A = d[a_mask]; Bd = d[b_mask]
    return dict(label=label, **L.idea56(d[a_mask | b_mask]), n_A=int(len(A)), n_B=int(len(Bd)), games_A=int(A.game.nunique()), games_B=int(Bd.game.nunique()), dates=int(d[a_mask | b_mask].legdate.nunique()),
                hit_A=round(float(A.y.mean()), 4), ask_A=round(float(A.ask.mean()), 4), e_A_pp=L.pp(A.e.mean()), hit_B=round(float(Bd.y.mean()), 4), ask_B=round(float(Bd.ask.mean()), 4), e_B_pp=L.pp(Bd.e.mean()),
                contrast_pp=L.pp(pt), CI95_pp=[L.pp(ci[0]), L.pp(ci[1])], p_one_sided=round(p1, 4))
def main():
    out = dict(ts=datetime.datetime.now().astimezone().isoformat(timespec='seconds'))
    rows = L.combos(); latest = L.lg_latest(rows)
    # A
    out['A_counts'] = L.lg_counts(latest)
    lg = L.lg_unique(latest)
    out['A_counts']['unique_used'] = L.idea56(lg); out['A_counts']['unique_used_with_ask'] = L.idea56(lg[lg.ask.notna()])
    out['A_counts']['by_sport'] = lg.groupby('sport').agg(n=('y', 'size'), games=('game', 'nunique'), hit=('y', 'mean')).round(4).reset_index().to_dict('records')
    out['A_counts']['caveat'] = 'Cb 3GY223V46 Kalshi leg list differs from placed file (Results & Grading); kept'
    lga = lg[lg.ask.notna()].copy()
    tr = L.tracker('2026-12-03', '2026-12-07'); tr8 = L.tracker('2026-12-08', '2026-12-08', sports={'ncaab'}, include_scout_dec8=True)
    out['data'] = dict(LG_with_ask=L.idea56(lga), TR_dec3_7=L.idea56(tr), TR_dec8_cbb_scoutcache=L.idea56(tr8), TR_dec8_src=tr8.src.value_counts().to_dict() if len(tr8) else {})
    # B
    B = {}
    B['IDEA285_LG_all'] = idea285(lga, 'LG all dates'); B['IDEA285_LG_exDec8'] = idea285(lga[lga.legdate != '2026-12-08'], 'LG excluding Dec 8')
    B['IDEA285_LG_Dec8'] = idea285(lga[lga.legdate == '2026-12-08'], 'LG Dec 8 only'); B['IDEA285_TR_dec3_7'] = idea285(tr, 'TR Dec 3-7 all sports')
    B['IDEA285_TR_dec3_7_cbb'] = idea285(tr[tr.sport == 'ncaab'], 'TR Dec 3-7 CBB'); B['IDEA285_TR_dec8_cbb'] = idea285(tr8, 'TR Dec 8 CBB (scout cache)')
    trc = tr[(tr.sport == 'ncaab') & tr.fam.isin(['spread', 'total']) & (tr.ask >= 0.70) & (tr.ask <= 0.95) & (tr.cal_p >= 0.75)].copy()
    lgx = lga[lga.legdate != '2026-12-08'].copy()
    B['V1p_TR'] = removal(trc, (trc.p < trc.ask - 0.02).values, 'V1p proxy p<ask-.02, TR CBB Dec 3-7')
    l1 = lgx[lgx.p.notna()]; B['V1p_LG'] = removal(l1, (l1.p < l1.ask - 0.02).values, 'V1p proxy, LG ex Dec 8')
    t2 = trc[trc.model_p.notna()]; B['V2_TR'] = removal(t2, (t2.model_p - t2.ask > 0.05).values, 'V2 model_p-ask>.05, TR CBB Dec 3-7')
    l2 = lgx[lgx.model_p.notna()]; B['V2_LG'] = removal(l2, (l2.model_p - l2.ask > 0.05).values, 'V2, LG ex Dec 8')
    l8 = lga[(lga.legdate == '2026-12-08') & lga.model_p.notna()]; B['V2_LG_Dec8_insample'] = removal(l8, (l8.model_p - l8.ask > 0.05).values, 'V2 Dec 8 LG (in-sample, MR discovery night)')
    ps = {k: B[k].get('p_one_sided', 1.0) for k in ('IDEA285_LG_exDec8', 'IDEA285_TR_dec3_7', 'V1p_TR', 'V1p_LG', 'V2_TR', 'V2_LG')}
    B['holm'] = L.holm(ps); out['B'] = B
    # C2 cap
    C2 = {}
    t = trc[trc.fam == 'total']; keep = cap_safest(t, ['game', 'fam', 'side'])
    C2['TR_cbb_totals_all'] = legsum(t, 'TR CBB totals Dec 3-7, all rungs'); C2['TR_cbb_totals_cap'] = legsum(t.loc[keep], 'TR CBB totals, safest rung per game-side')
    C2['TR_cbb_totals_removed'] = removal(t, ~t.index.isin(keep), 'rungs removed by cap (TR CBB totals)')
    keep2 = cap_safest(trc, ['game', 'fam', 'side']); C2['TR_cbb_gamemkts_cap'] = legsum(trc.loc[keep2], 'TR CBB spread+total, safest rung per game-market-side'); C2['TR_cbb_gamemkts_all'] = legsum(trc, 'TR CBB spread+total all')
    C2['TR_cbb_gamemkts_removed'] = removal(trc, ~trc.index.isin(keep2), 'rungs removed by cap (TR CBB spread+total)')
    l8c = lga[(lga.legdate == '2026-12-08') & (lga.sport == 'cbb') & lga.fam.isin(['spread', 'total'])]
    if len(l8c):
        k8 = cap_safest(l8c.assign(p=l8c.p.fillna(l8c.ask)), ['game', 'fam', 'side']); C2['LG_dec8_cbb_all'] = legsum(l8c, 'LG Dec 8 CBB spread+total unique legs')
        C2['LG_dec8_cbb_cap'] = legsum(l8c.loc[k8], 'LG Dec 8 CBB, safest rung per game-market-side'); C2['LG_dec8_cbb_removed'] = removal(l8c, ~l8c.index.isin(k8), 'Dec 8 rungs removed by cap')
    # ticket level on LG
    tk = []
    for tkr, r in latest.items():
        legs = [l for l in r['legs'] if l['outcome'] in ('hit', 'miss')]
        if not legs or r['ticket_type'] != 'combo': continue
        grp = collections.defaultdict(list)
        for l in legs:
            ser = l['market_ticker'].split('-')[0]; parts = l['market_ticker'].split('-')
            grp[(parts[1] if len(parts) > 1 else '', ser, l['side'])].append(l)
        kept = []
        for g, v in grp.items():
            v = sorted(v, key=lambda x: (-(x.get('p_cal') or x.get('model_p') or x.get('side_ask') or 0), -(x.get('side_ask') or 0))); kept.append(v[0])
        dt = L.tkdate(legs[0]['market_ticker'])
        tk.append(dict(ticker=tkr, tag=r.get('tag'), date=dt, n=len(legs), n_cap=len(kept), won=all(l['outcome'] == 'hit' for l in legs), won_cap=all(l['outcome'] == 'hit' for l in kept),
                       miss=sum(l['outcome'] == 'miss' for l in legs), miss_cap=sum(l['outcome'] == 'miss' for l in kept)))
    T = pd.DataFrame(tk)
    def tsum(x): return dict(tickets=int(len(x)), won_actual=int(x.won.sum()), won_with_cap=int(x.won_cap.sum()), mean_legs=round(float(x.n.mean()), 1), mean_legs_cap=round(float(x.n_cap.mean()), 1), misses=int(x.miss.sum()), misses_after_cap=int(x.miss_cap.sum()),
                             tickets_with_rung_stack=int((x.n_cap < x.n).sum()))
    C2['ticket_level_all'] = tsum(T); C2['ticket_level_dec8'] = tsum(T[T.date == '2026-12-08']); C2['ticket_level_ex_dec8'] = tsum(T[T.date != '2026-12-08'])
    C2['ticket_level_dec8_detail'] = T[T.date == '2026-12-08'][['tag', 'n', 'n_cap', 'miss', 'miss_cap', 'won_cap']].to_dict('records')
    out['C2'] = C2
    # C3 IDEA-283
    C3 = {}
    def tot283(d, lab):
        x = d[(d.sport == 'ncaab') & (d.fam == 'total') & (d.cal_p >= 0.80)]
        if len(x) == 0: return {lab: dict(n_legs=0)}
        x = x.loc[cap_deepest(x, ['game', 'side'])]; res = {}
        res[lab] = contrast(x, (x.side == 'no').values, (x.side == 'yes').values, lab + ': NO minus YES, one rung per game-side (deepest >= .80)')
        for tn, m in (('tight', x.tight.values), ('wide', ~x.tight.values)):
            xx = x[m]; res[lab + '_' + tn] = contrast(xx, (xx.side == 'no').values, (xx.side == 'yes').values, f'{lab} {tn} books (spread {"<=" if tn == "tight" else ">"} .03)')
        res[lab + '_all_rungs_no_cap'] = contrast(d[(d.sport == 'ncaab') & (d.fam == 'total') & (d.cal_p >= 0.80)], ((d.sport == 'ncaab') & (d.fam == 'total') & (d.cal_p >= 0.80) & (d.side == 'no'))[(d.sport == 'ncaab') & (d.fam == 'total') & (d.cal_p >= 0.80)].values,
                                                ((d.sport == 'ncaab') & (d.fam == 'total') & (d.cal_p >= 0.80) & (d.side == 'yes'))[(d.sport == 'ncaab') & (d.fam == 'total') & (d.cal_p >= 0.80)].values, lab + ' all rungs (no cap), descriptive')
        return res
    C3.update(tot283(tr, 'TR_dec3_7')); C3.update(tot283(tr8, 'TR_dec8_scoutcache'))
    v = lga[lga.series.str.contains('TOTAL') & lga.sport.isin(['nba', 'nhl'])]
    C3['V283a_NBA_NHL_totals_LG'] = dict(series=v.series.value_counts().to_dict(), n=int(len(v)), note='tracker logs no NBA/NHL total markets; LG only' if len(v) else 'NOT TESTABLE: no NBA/NHL game/team total legs in tracker or leg_grades')
    if len(v) >= 2 and v.side.nunique() == 2: C3['V283a_NBA_NHL_totals_LG']['contrast'] = contrast(v, (v.side == 'no').values, (v.side == 'yes').values, 'LG NBA/NHL totals NO minus YES, all dates, no cap')
    out['C3'] = C3
    # eval gate
    cases = json.load(open(os.path.join(H, 'eval_set', 'cases.json')))['cases']; os.makedirs(os.path.join(H, 'exp217_eval_decisions'), exist_ok=True); EV = {}
    rules = {'R285_drop_calp_above_ask_3pp': lambda c: c['cal_p'] - c['ask'] >= 0.03, 'V1p_drop_calp_below_ask_2pp': lambda c: c['cal_p'] < c['ask'] - 0.02, 'V2_drop_modelp_above_ask_5pp': lambda c: c['model_p'] - c['ask'] > 0.05}
    for nm, f in rules.items():
        dec = {c['case_id']: ('drop' if f(c) else 'keep') for c in cases}; p = os.path.join(H, 'exp217_eval_decisions', nm + '.json'); json.dump(dec, open(p, 'w'), indent=0)
        r = json.loads(subprocess.run([sys.executable, os.path.join(H, 'eval_set', 'grade.py'), p, '--json'], capture_output=True, text=True).stdout)
        EV[nm] = dict(dropped=[k for k, v in dec.items() if v == 'drop'], kept_hit=r['score']['kept_leg_hit_rate'], misses_dropped=r['score']['misses_dropped'], hits_wrongly_dropped=r['score']['hits_wrongly_dropped'], correct=r['score']['correct_cases'], verdict=r['verdict'])
    out['eval_gate'] = EV
    json.dump(out, open(os.path.join(H, 'exp217_retro_results.json'), 'w'), indent=1, default=float); print('done', out['ts'])
if __name__ == '__main__': main()
