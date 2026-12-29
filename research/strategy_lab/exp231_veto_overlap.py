#!/usr/bin/env python3
"""Exp 231 (IDEA-304, V-304a, cal_p source check, V-283d). Spec exp231_SPEC_veto_overlap.md (hash in exp231_SHA256.txt). PAPER, read-only.
Reads research/forward_tracker/log.jsonl + results.jsonl read-only (via exp228 near_tip_rows, same source as scout240_mid70s_near_tip.py); data/real_kalshi_combos.jsonl read-only via exp217_lib (leg_grades = pick_log p_cal); public GET settlement via exp225 settle.
Imports exp225/exp227/exp228/exp217 code unchanged. Writes only exp231_veto_overlap_* files.
  python3 exp231_veto_overlap.py score -> exp231_veto_overlap_results.json / .md"""
import os, sys, json, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np, pandas as pd
import exp225_drift_dose as X
import exp228_band_control as B
import exp217_lib as L217, exp217_retro as R217
M = X.M; L = X.L; F = X.F
M_START = 3773; SEED = '20261209'; FWD0 = '2026-12-09'; PT = datetime.timezone(datetime.timedelta(hours=-8))
class Reg: n = 0; labels = []
def cnt(label): Reg.n += 1; Reg.labels.append(label)
def pickkey(x): return hashlib.sha1(f"{SEED}|{x['ticker']}|{x['side']}".encode()).hexdigest()
def opg(S):
    best = {}
    for x in sorted(S, key=pickkey): best.setdefault(x['game'], x)
    return list(best.values())
def C(label, S):
    cnt(label)
    if not S: return dict(n=0, label=label)
    c = X.cell(S); c['label'] = label; return c
def D(label, a, b):
    cnt(label)
    if not a or not b: return dict(label=label, n_a=len(a), n_b=len(b), diff_c=None)
    dd, dc = X.boot_diff([x['e'] for x in a], [x['game'] for x in a], [x['e'] for x in b], [x['game'] for x in b])
    return dict(label=label, n_a=len(a), n_b=len(b), games_a=len({x['game'] for x in a}), games_b=len({x['game'] for x in b}), diff_c=X.pp(dd), CI95_game_c=[X.pp(dc[0]), X.pp(dc[1])])
def mk(item_base): return item_base
def tracker_items():
    nt = B.near_tip_rows(); legs = []
    for k, (lead, r) in nt.items():
        a, b = float(r['ask']), float(r['bid']); cp = r.get('cal_p'); mp = r.get('model_p')
        if cp is None or not (0 < b < a < 0.99): continue
        legs.append(dict(ticker=k[0], side=k[1], tip=r['tip'], sport=r.get('sport'), market=r.get('market'), ask=a, bid=b, mid=(a + b) / 2, cal_p=float(cp), model_p=(None if mp is None else float(mp)), mkt_p=B.mkt_p(a, b), game=M.gk(k[0]), legdate=L.tkdate(k[0]), lead=lead))
    ym, nget = X.settle(legs); out = []
    for x in legs:
        if X.ep(x['tip']) >= datetime.datetime.now(F.PT).timestamp(): continue
        y = ym(x['ticker'], x['side'])
        if y is None: continue
        x['y'] = y; x['e'] = X.e_leg(y, x['ask']); out.append(x)
    return out, len(legs), nget
def flags(x, p='cal_p'):
    pv = x[p]; x['vA'] = (pv - x['ask']) >= 0.03 - 1e-9; x['vB'] = x['mkt_p'] < 0.80 - 1e-9; x['vB2'] = x['ask'] < 0.80 - 1e-9; return x
def veto_block(U, key, tag, label):
    V = [x for x in U if x[key]]; K = [x for x in U if not x[key]]; Vo, Ko = opg(V), opg(K)
    return dict(VETOED_opg=C(f'{tag} {label} VETOED opg', Vo), KEPT_opg=C(f'{tag} {label} KEPT opg', Ko), KEPT_minus_VETOED_opg=D(f'{tag} {label} KEPT-VETOED opg', Ko, Vo),
                VETOED_all=C(f'{tag} {label} VETOED all legs', V), KEPT_all=C(f'{tag} {label} KEPT all legs', K), KEPT_minus_VETOED_all=D(f'{tag} {label} KEPT-VETOED all legs', K, V))
def overlap(U, k1, k2, tag, n1, n2):
    cells = {f'{n1}_only': [x for x in U if x[k1] and not x[k2]], f'{n2}_only': [x for x in U if x[k2] and not x[k1]], 'both': [x for x in U if x[k1] and x[k2]], 'neither': [x for x in U if not x[k1] and not x[k2]]}
    return {nm: dict(n_legs=len(S), n_games=len({x['game'] for x in S}), opg=C(f'{tag} overlap {nm} opg', opg(S)), all_legs=(C(f'{tag} overlap {nm} all legs', S) if tag == 'A-vs-B' else None)) for nm, S in cells.items()}
def cl(c):
    if not c or not c.get('n'): return 'n=0'
    return f"n {c['n']} games {c['n_games']} date_min {c['date_min']} date_max {c['date_max']} n_days {c['n_days']} {'TOO SHORT' if c['n_days']<14 else ''} hit {c['hit']*100:.1f}% ask {c['late_ask']*100:.1f}c e {c['e_ask_c']:+.2f}c [{c['e_ask_CI95_game_c'][0]:+.2f}, {c['e_ask_CI95_game_c'][1]:+.2f}]"
def dl(d): return 'n/a' if not d or d.get('diff_c') is None else f"n {d['n_a']}/{d['n_b']} games {d['games_a']}/{d['games_b']} diff {d['diff_c']:+.2f}c {d['CI95_game_c']}"
def score():
    Reg.n = 0; Reg.labels = []; t0 = datetime.datetime.now(PT).isoformat(timespec='seconds'); T, nleg, nget = tracker_items(); out = dict(spec='exp231_SPEC_veto_overlap.md', run_at=t0, n_near_tip_legs_with_calp=nleg, n_settled=len(T), public_GET_needed=nget)
    U = [flags(dict(x)) for x in T if x['cal_p'] >= 0.80]; out['universe_cal_p_ge_80'] = dict(n_legs=len(U), n_games=len({x['game'] for x in U}), date_min=min(x['legdate'] for x in U), date_max=max(x['legdate'] for x in U), n_days=len({x['legdate'] for x in U}), flag='TOO SHORT (n_days<14)')
    out['flag_counts'] = dict(vA=sum(x['vA'] for x in U), vB=sum(x['vB'] for x in U), vB2=sum(x['vB2'] for x in U), vA_and_vB=sum(x['vA'] and x['vB'] for x in U))
    out['VetoA_285'] = veto_block(U, 'vA', 'IDEA-304', 'VetoA(cal_p-ask>=3pp)'); out['VetoB_240'] = veto_block(U, 'vB', 'IDEA-304', 'VetoB(market_p<.80)'); out['V304a_VetoB_ask'] = veto_block(U, 'vB2', 'V-304a', 'VetoB-ask(ask<.80)')
    out['overlap_A_vs_B'] = overlap(U, 'vA', 'vB', 'A-vs-B', 'A', 'B'); out['overlap_A_vs_Bask'] = overlap(U, 'vA', 'vB2', 'A-vs-Bask', 'A', 'Bask')
    # windows: in-sample (<= Dec 8, the scouts' window) vs forward (>= Dec 9)
    out['by_window_kept_minus_vetoed_opg'] = {}
    for nm, f in (('IN_dec2_8', lambda x: x['legdate'] < FWD0), ('FWD_dec9plus', lambda x: x['legdate'] >= FWD0)):
        S = [x for x in U if f(x)]; w = {}
        for key, lab in (('vA', 'A'), ('vB', 'B'), ('vB2', 'Bask')):
            V = opg([x for x in S if x[key]]); K = opg([x for x in S if not x[key]]); w[lab] = dict(n_vetoed=len(V), n_kept=len(K), KEPT_minus_VETOED=D(f'window {nm} {lab} KEPT-VETOED opg', K, V))
        out['by_window_kept_minus_vetoed_opg'][nm] = w
    # sensitivity: exp217 IDEA-285 universe (p>=.80 and ask .80-.95), Veto A
    U285 = [x for x in U if 0.80 <= x['ask'] < 0.95]; out['VetoA_exp217_universe_ask_80_95'] = veto_block(U285, 'vA', 'sens285', 'VetoA ask.80-.95')
    # ---- cal_p source check ----
    # (1) tracker legs: calibrated cal_p vs raw model_p, Veto A on each (own universe p>=.80)
    src = {}
    for p in ('cal_p', 'model_p'):
        S = [flags(dict(x), p) for x in T if x[p] is not None and x[p] >= 0.80]; src[p] = dict(universe_n=len(S), n_flagged=sum(x['vA'] for x in S), block=veto_block(S, 'vA', 'src', f'TR VetoA p={p}'))
    same = [x for x in T if x['model_p'] is not None]; d_ = np.array([x['cal_p'] - x['model_p'] for x in same])
    src['tracker_cal_minus_model_p'] = dict(n=len(same), mean=round(float(d_.mean()), 4), mean_abs=round(float(np.abs(d_).mean()), 4), share_abs_gt_3pp=round(float((np.abs(d_) > 0.03).mean()), 3), share_equal=round(float((np.abs(d_) < 1e-9).mean()), 3))
    out['cal_p_source_tracker'] = src
    # (2) LG placed legs (pick_log p_cal): Veto A before vs from Nov 30; is p_cal == model_p?
    lg = L217.lg_unique(L217.lg_latest()); lg = lg[lg.ask.notna() & lg.p.notna() & (lg.ask < 0.99)].copy(); lgs = {}
    lg['peq'] = (lg.p_cal.notna() & lg.model_p.notna() & ((lg.p_cal - lg.model_p).abs() < 1e-9))
    for nm, f in (('pre_Nov30', lg.legdate < '2026-11-30'), ('from_Nov30', lg.legdate >= '2026-11-30')):
        d = lg[f]; sub = d[d.p >= 0.80]; items = [dict(ticker=r.ticker, side=r.side, game=r.game, legdate=r.legdate, y=r.y, ask=r.ask, mid=r.ask, e=r.y - r.ask - 0.07 * r.ask * (1 - r.ask), vA=(r.p - r.ask) >= 0.03 - 1e-9) for r in sub.itertuples()]
        lgs[nm] = dict(n_all=int(len(d)), n_p_ge_80=len(items), share_p_cal_equals_model_p=round(float(d.peq.mean()), 3) if len(d) else None, share_p_cal_missing=round(float(d.p_cal.isna().mean()), 3) if len(d) else None, n_flagged=sum(x['vA'] for x in items),
                       block=veto_block(items, 'vA', 'LG', f'LG VetoA {nm}') if items else None)
    out['cal_p_source_LG_pick_log'] = lgs
    # (3) overlap: same legs in LG and tracker near-tip: pick_log p vs tracker cal_p, Veto A flags at the tracker ask
    tk = {(x['ticker'], x['side']): x for x in T}; J = []
    for r in lg.itertuples():
        x = tk.get((r.ticker, r.side))
        if x is not None: J.append(dict(x, p_pick=float(r.p)))
    if J:
        dp = np.array([x['p_pick'] - x['cal_p'] for x in J]); out['join_LG_tracker'] = dict(n=len(J), n_games=len({x['game'] for x in J}), mean_pick_minus_tracker_calp=round(float(dp.mean()), 4), mean_abs=round(float(np.abs(dp).mean()), 4), corr=round(float(np.corrcoef([x['p_pick'] for x in J], [x['cal_p'] for x in J])[0, 1]), 3) if len(J) > 2 else None)
        for x in J: x['fA_pick'] = (x['p_pick'] - x['ask']) >= 0.03 - 1e-9; x['fA_trk'] = (x['cal_p'] - x['ask']) >= 0.03 - 1e-9
        out['join_LG_tracker']['flag_cells_at_tracker_ask'] = {nm: dict(n=len(S), opg=C(f'join {nm} opg', opg(S))) for nm, S in (('pick_only', [x for x in J if x['fA_pick'] and not x['fA_trk']]), ('tracker_only', [x for x in J if x['fA_trk'] and not x['fA_pick']]), ('both', [x for x in J if x['fA_pick'] and x['fA_trk']]), ('neither', [x for x in J if not x['fA_pick'] and not x['fA_trk']]))}
    else: out['join_LG_tracker'] = dict(n=0)
    # ---- V-283d: 283 CBB totals ledger (exp217 forward definition, read-only, no writes) with scout #241 under lean ----
    tr = L217.tracker(FWD0, '2099-12-31'); x = tr[(tr.sport == 'ncaab') & (tr.fam == 'total') & (tr.cal_p >= 0.80)] if len(tr) else tr; v = {}
    if len(x):
        x = x.loc[R217.cap_deepest(x, ['game', 'side'])]; v['ledger_283_forward_contrast_NO_minus_YES'] = R217.contrast(x, (x.side == 'no').values, (x.side == 'yes').values, 'IDEA283 forward (read-only recompute)')
    else: v['ledger_283_forward_contrast_NO_minus_YES'] = dict(n_legs=0)
    cb = [y for y in T if y['sport'] == 'ncaab' and y['market'] == 'total' and y['mid'] >= 0.70]
    for nm, f in (('IN_dec2_8_scout241_own_window', lambda z: z['legdate'] < FWD0), ('FWD_dec9plus', lambda z: z['legdate'] >= FWD0)):
        S = [z for z in cb if f(z)]; No = [z for z in S if z['side'] == 'no']; Ye = [z for z in S if z['side'] == 'yes']
        def hm(A):
            if not A: return dict(n=0)
            c = X.cell(A); m, ci = X.boot_mean([z['y'] - z['mid'] for z in A], [z['game'] for z in A]); c['hit_minus_mid_pp'] = X.pp(m); c['hit_minus_mid_CI95_game_pp'] = [X.pp(ci[0]), X.pp(ci[1])]; return c
        if No and Ye:
            dd, dc = X.boot_diff([z['y'] - z['mid'] for z in No], [z['game'] for z in No], [z['y'] - z['mid'] for z in Ye], [z['game'] for z in Ye]); diff = dict(NO_minus_YES_hit_minus_mid_pp=X.pp(dd), CI95_game_pp=[X.pp(dc[0]), X.pp(dc[1])])
        else: diff = None
        trig = len(No) >= 300 and len(Ye) >= 300 and len({z['legdate'] for z in S}) >= 10
        v[f'under_lean_241_{nm}'] = dict(NO=hm(No), YES=hm(Ye), diff=diff, supported=(None if not trig else bool(diff and diff['CI95_game_pp'][0] > 0)), rule='under lean supported iff NO-YES hit-mid CI lower >0 at >=300 legs per side and >=10 dates; else not enough', evaluated=trig)
    v['note'] = 'V-283d adds 0 cells (counted once with IDEA-283 in Exp 217). Definition of #241: research/web_scout/scout241_yes_no_side.py (near-tip YES vs NO hit-mid at mid>=0.70; CBB totals under lean NO>YES). The IN window is scout #241 own sample (in-sample).'
    out['V283d'] = v
    out['m_accounting'] = dict(m_start=M_START, cells_added=Reg.n, V283d_cells=0, m_new=M_START + Reg.n, labels=Reg.labels)
    json.dump(out, open(os.path.join(H, 'exp231_veto_overlap_results.json'), 'w'), indent=1, default=float); write_md(out); print(json.dumps({k: out[k] for k in ('universe_cal_p_ge_80', 'flag_counts', 'm_accounting')}, default=float)[:1200])
def vb(t, b):
    return [f"### {t}", '- VETOED opg: ' + cl(b['VETOED_opg']), '- KEPT opg: ' + cl(b['KEPT_opg']), '- KEPT minus VETOED opg: ' + dl(b['KEPT_minus_VETOED_opg']), '- VETOED all legs: ' + cl(b['VETOED_all']), '- KEPT all legs: ' + cl(b['KEPT_all']), '- KEPT minus VETOED all legs: ' + dl(b['KEPT_minus_VETOED_all'])]
def write_md(o):
    t = [f"# Exp 231 results (IDEA-304, V-304a, cal_p source, V-283d), run {o['run_at']}", f"Spec exp231_SPEC_veto_overlap.md (hash in exp231_SHA256.txt). m: {o['m_accounting']['m_start']} + {o['m_accounting']['cells_added']} = {o['m_accounting']['m_new']} (V-283d adds 0)", f"Universe cal_p>=.80, ask<.99, settled near-tip<=3h: {o['universe_cal_p_ge_80']}", f"Flag counts: {o['flag_counts']}", '']
    t += vb('Veto A (285: cal_p - ask >= 3pp)', o['VetoA_285']) + vb('Veto B (#240: cal_p>=.80 and market_p<.80)', o['VetoB_240']) + vb('V-304a: Veto B with ask in place of market p (ask<.80)', o['V304a_VetoB_ask'])
    for nm, ov in (('A vs B', o['overlap_A_vs_B']), ('A vs B-ask (V-304a)', o['overlap_A_vs_Bask'])):
        t += ['', f'### Overlap {nm} (cells partition the universe)']
        for k, c in ov.items(): t += [f"- {k}: legs {c['n_legs']}, games {c['n_games']}; opg {cl(c['opg'])}" + (f"; all legs {cl(c['all_legs'])}" if c.get('all_legs') else '')]
    t += ['', '### By window, KEPT minus VETOED (opg)']
    for w, d in o['by_window_kept_minus_vetoed_opg'].items():
        for lab, r in d.items(): t.append(f"- {w} veto {lab}: vetoed {r['n_vetoed']}, kept {r['n_kept']}: {dl(r['KEPT_minus_VETOED'])}")
    t += [''] + vb('Sensitivity: exp217 285 universe (ask .80-.95), Veto A', o['VetoA_exp217_universe_ask_80_95'])
    s = o['cal_p_source_tracker']; t += ['', '## cal_p source check', f"Tracker cal_p minus raw model_p: {s['tracker_cal_minus_model_p']}"]
    for p in ('cal_p', 'model_p'): t += vb(f"Tracker Veto A with p={p} (universe n {s[p]['universe_n']}, flagged {s[p]['n_flagged']})", s[p]['block'])
    for nm, r in o['cal_p_source_LG_pick_log'].items():
        t += [f"### LG pick_log p, {nm}: n {r['n_all']}, p>=.80 n {r['n_p_ge_80']}, share p_cal==model_p {r['share_p_cal_equals_model_p']}, p_cal missing {r['share_p_cal_missing']}, flagged {r['n_flagged']}"]
        if r['block']: t += vb(f'LG Veto A {nm}', r['block'])[1:]
    t += ['', '### Join LG x tracker', json.dumps(o['join_LG_tracker'], indent=1, default=float)[:3000], '', '## V-283d', json.dumps(o['V283d'], indent=1, default=float)[:6000]]
    open(os.path.join(H, 'exp231_veto_overlap_results.md'), 'w').write('\n'.join(t) + '\n')
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'score': score()
    else: print(__doc__)
