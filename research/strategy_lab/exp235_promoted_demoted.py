#!/usr/bin/env python3
"""Exp 235 (IDEA-307 + V-307b): PROMOTED (model_p<.80, cal_p>=.80) and DEMOTED (model_p>=.80, cal_p<.80) legs vs band-matched OTHER legs. Spec exp235_SPEC_promoted_demoted.md (hash in exp235_SHA256.txt).
PAPER, read-only. Reuses exp233 collect()/grade() (frozen, not edited). Writes only exp235_promoted_demoted_results.json/.md.   python3 exp235_promoted_demoted.py score"""
import os, sys, json, glob, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp228_band_control as B
import exp233_placed_veto as P
L, M, F = X.L, X.M, X.F
ROOT = X.ROOT; M_START = 3912
PBANDS = [('<.80', 0.0, 0.80), ('.80-.86', 0.80, 0.86), ('.86-.92', 0.86, 0.92), ('.92-.99', 0.92, 0.99)]
TBANDS = PBANDS[1:]; TBANDS = [('.70-.80', 0.70, 0.80)] + TBANDS
class Reg: n = 0; labels = []
def cnt(l): Reg.n += 1; Reg.labels.append(l)
def reset(): Reg.n = 0; Reg.labels = []
def sha(x): return hashlib.sha1(f"{x['ticker']}|{x['side']}".encode()).hexdigest()
def opg(S):
    best = {}
    for x in sorted(S, key=lambda x: (sha(x), x['ticker'])): best.setdefault(x['game'], x)
    return list(best.values())
def band(a, bands):
    for nm, lo, hi in bands:
        if lo - 1e-9 <= a < hi - 1e-9 or (hi >= 0.99 and lo <= a <= hi + 1e-9): return nm
    return None
def tag(x):
    m, c = x['model_p'], x['cal_p']
    if m is None or c is None: return None
    if m < 0.80 - 1e-9 and c >= 0.80 - 1e-9: return 'PROMOTED'
    if m >= 0.80 - 1e-9 and c < 0.80 - 1e-9: return 'DEMOTED'
    return 'OTHER'
def C(label, S):
    cnt(label)
    if not S: return dict(label=label, n=0)
    c = X.cell(S); c['label'] = label; return c
def Dplain(label, A, Bv):
    cnt(label)
    if len(A) < 10 or len(Bv) < 10: return dict(label=label, n_a=len(A), n_b=len(Bv), diff_c=None, note='arm < 10 legs')
    dd, dc = X.boot_diff([x['e'] for x in A], [x['game'] for x in A], [x['e'] for x in Bv], [x['game'] for x in Bv])
    return dict(label=label, n_a=len(A), n_b=len(Bv), games_a=len({x['game'] for x in A}), games_b=len({x['game'] for x in Bv}), diff_c=X.pp(dd), CI95_game_c=[X.pp(dc[0]), X.pp(dc[1])])
def BM(label, T, O, bands, reg=True):
    """band-matched diff target - other, weights = target share per band, game-clustered bootstrap"""
    if reg: cnt(label)
    names = [b[0] for b in bands]; bi = {n: i for i, n in enumerate(names)}; nb = len(names)
    T = [x for x in T if band(x['ask'], bands)]; O = [x for x in O if band(x['ask'], bands)]
    if len(T) < 10 or len(O) < 10: return dict(label=label, n_a=len(T), n_b=len(O), diff_c=None, note='arm < 10 legs in bands')
    games = sorted({x['game'] for x in T} | {x['game'] for x in O}); gi = {g: i for i, g in enumerate(games)}; G = len(games)
    ST = np.zeros((G, nb)); NT = np.zeros((G, nb)); SO = np.zeros((G, nb)); NO = np.zeros((G, nb))
    for x in T: i = gi[x['game']]; j = bi[band(x['ask'], bands)]; ST[i, j] += x['e']; NT[i, j] += 1
    for x in O: i = gi[x['game']]; j = bi[band(x['ask'], bands)]; SO[i, j] += x['e']; NO[i, j] += 1
    def stat(st, nt, so, no):
        ok = (nt > 0) & (no > 0); w = np.where(ok, nt, 0.0); d = np.where(ok, st / np.where(nt > 0, nt, 1) - so / np.where(no > 0, no, 1), 0.0)
        tot = w.sum(-1); return np.where(tot > 0, (w * d).sum(-1) / np.where(tot > 0, tot, 1), np.nan)
    pt = float(stat(ST.sum(0), NT.sum(0), SO.sum(0), NO.sum(0)))
    rng = np.random.default_rng(X.SEED); ii = rng.integers(0, G, (X.BOOT, G))
    bs = stat(ST[ii].sum(1), NT[ii].sum(1), SO[ii].sum(1), NO[ii].sum(1))
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    per = {}
    for n in names:
        j = bi[n]; nt, no = NT[:, j].sum(), NO[:, j].sum()
        per[n] = dict(n_target=int(nt), n_other=int(no), target_e_c=X.pp(ST[:, j].sum() / nt) if nt else None, other_e_c=X.pp(SO[:, j].sum() / no) if no else None)
    return dict(label=label, n_a=len(T), n_b=len(O), games=G, diff_c=X.pp(pt), CI95_game_c=[X.pp(lo), X.pp(hi)], per_band=per)
def cl(c):
    if not c or not c.get('n'): return 'n=0'
    return f"n {c['n']} games {c['n_games']} dates {c['date_min']}..{c['date_max']} n_days {c['n_days']} {'TOO SHORT' if c['n_days']<14 else ''} hit {c['hit']*100:.1f}% ask {c['late_ask']*100:.1f}c e {c['e_ask_c']:+.2f}c [{c['e_ask_CI95_game_c'][0]:+.2f}, {c['e_ask_CI95_game_c'][1]:+.2f}]"
def dl(d):
    if not d or d.get('diff_c') is None: return 'n/a ' + (d or {}).get('note', '')
    return f"n {d['n_a']}/{d['n_b']} diff {d['diff_c']:+.2f}c CI {d['CI95_game_c']}"
def extras():
    """(ticker, side) -> dict(shrink_cell, p_method) from the same placement files (read-only)"""
    out = {}
    fs = sorted(glob.glob(os.path.join(ROOT, 'data', 'real_bets', '*.json'))) + sorted(glob.glob(os.path.join(ROOT, 'research', 'live_snipe', '*', 'placed*.json')))
    for f in fs:
        try: d = json.load(open(f))
        except Exception: continue
        for g in P.legs_of(d):
            t = g.get('ticker') or g.get('market_ticker')
            if not t: continue
            k = (t, g.get('side') or 'yes'); e = out.setdefault(k, {})
            for fld in ('shrink_cell', 'p_method', 'cal_use'):
                if fld not in e and g.get(fld) is not None: e[fld] = g.get(fld)
    return out
def placed_set():
    legs, diag = P.collect(); S = [x for x in legs if x['legdate'] and P.IN[0] <= x['legdate'] <= P.IN[1]]; G, nget = P.grade(S); ex = extras()
    for x in G:
        x['tag'] = tag(x); x['vB'] = None if x['cal_p'] is None else bool(x['cal_p'] - x['ask'] >= 0.03 - 1e-9); e = ex.get((x['ticker'], x['side']), {}); x['shrink_cell'] = e.get('shrink_cell') or 'none'; x['cal_method'] = x['shrink_cell']
    return G, diag, nget
def tracker_set():
    nt = B.near_tip_rows(); legs = []; now = datetime.datetime.now(F.PT).timestamp()
    for k, (lead, r) in nt.items():
        a, b = float(r['ask']), float(r['bid']); cp, mp = r.get('cal_p'), r.get('model_p')
        if cp is None or mp is None or not (0 < b < a < 0.99) or a < 0.70 or X.ep(r['tip']) >= now: continue
        legs.append(dict(ticker=k[0], side=k[1], tip=r['tip'], sport=r.get('sport'), ask=a, bid=b, mid=(a + b) / 2, cal_p=float(cp), model_p=float(mp), cal_method=r.get('cal_method') or '?', game=M.gk(k[0]), legdate=L.tkdate(k[0])))
    ym, nget = X.settle(legs); out = []
    for x in legs:
        y = ym(x['ticker'], x['side'])
        if y is None: continue
        x['y'] = y; x['e'] = X.e_leg(y, x['ask']); x['tag'] = tag(x); x['vB'] = bool(x['cal_p'] - x['ask'] >= 0.03 - 1e-9); out.append(x)
    return out, len(legs), nget
def arms_block(U, bands, name):
    """PROMOTED/OTHER/DEMOTED cells (opg + all) and band-matched diffs"""
    pr = [x for x in U if x['tag'] == 'PROMOTED']; ot = [x for x in U if x['tag'] == 'OTHER']; de = [x for x in U if x['tag'] == 'DEMOTED']
    o = dict(counts=dict(usable=len(U), PROMOTED=len(pr), DEMOTED=len(de), OTHER=len(ot), ask_gt_99_excluded_from_BM=sum(1 for x in U if band(x['ask'], bands) is None)))
    for nm, S in (('PROMOTED', pr), ('OTHER', ot), ('DEMOTED', de)):
        o[f'{nm}_opg'] = C(f'{name} {nm} opg', opg(S)); o[f'{nm}_all'] = C(f'{name} {nm} all legs', S)
    o['BM_PROMOTED_minus_OTHER_opg'] = BM(f'{name} BM PROMOTED-OTHER opg', opg(pr), opg(ot), bands); o['BM_PROMOTED_minus_OTHER_all'] = BM(f'{name} BM PROMOTED-OTHER all', pr, ot, bands)
    o['BM_DEMOTED_minus_OTHER_opg'] = BM(f'{name} BM DEMOTED-OTHER opg', opg(de), opg(ot), bands); o['BM_DEMOTED_minus_OTHER_all'] = BM(f'{name} BM DEMOTED-OTHER all', de, ot, bands)
    return o
def score():
    reset(); out = dict(spec='exp235_SPEC_promoted_demoted.md', run_at=F.now_pt(), m_start=M_START)
    G, diag, nget = placed_set(); out['placed'] = dict(window=P.IN, diagnostics=diag, n_settled=len(G), public_GET_needed=nget)
    U = [x for x in G if x['tag'] is not None]; out['placed']['n_usable'] = len(U); out['placed']['n_p_missing'] = len(G) - len(U); out['placed']['date_counts'] = dict(collections.Counter(x['legdate'] for x in U))
    pa = arms_block(U, PBANDS, 'PLACED'); out['placed'].update(pa)
    pr = [x for x in U if x['tag'] == 'PROMOTED']; ot = [x for x in U if x['tag'] == 'OTHER']
    pb = {}
    for nm, lo, hi in PBANDS:
        pb[nm] = Dplain(f'PLACED band {nm} PROMOTED-OTHER opg', [x for x in opg(pr) if band(x['ask'], PBANDS) == nm], [x for x in opg(ot) if band(x['ask'], PBANDS) == nm])
    out['placed']['per_band_PROMOTED_minus_OTHER_opg'] = pb
    # overlap with V-305b (vB)
    ov = {}
    for nm, S in (('PROMOTED&vetoed', [x for x in U if x['tag'] == 'PROMOTED' and x['vB']]), ('PROMOTED&kept', [x for x in U if x['tag'] == 'PROMOTED' and not x['vB']]), ('nonPROMOTED&vetoed', [x for x in U if x['tag'] != 'PROMOTED' and x['vB']]), ('nonPROMOTED&kept', [x for x in U if x['tag'] != 'PROMOTED' and not x['vB']])):
        ov[nm] = C(f'PLACED overlap {nm}', S)
    V = [x for x in U if x['vB']]; K = [x for x in U if not x['vB']]; Vx = [x for x in V if x['tag'] != 'PROMOTED']; Kx = [x for x in K if x['tag'] != 'PROMOTED']
    ov['V305b_KEPT_minus_VETOED_full'] = Dplain('PLACED V-305b KEPT-VETOED full', K, V); ov['V305b_KEPT_minus_VETOED_exPROMOTED'] = Dplain('PLACED V-305b KEPT-VETOED excl PROMOTED', Kx, Vx)
    ov['BM_PROMOTED_minus_OTHER_among_notvetoed'] = BM('PLACED BM PROMOTED-OTHER among V-305b-kept', [x for x in pr if not x['vB']], [x for x in ot if not x['vB']], PBANDS)
    ov['counts'] = dict(vetoed=len(V), promoted_in_vetoed=sum(1 for x in V if x['tag'] == 'PROMOTED'), promoted_share_of_vetoed=round(sum(1 for x in V if x['tag'] == 'PROMOTED') / len(V), 4) if V else None, promoted_total=len(pr), promoted_vetoed_share_of_promoted=round(sum(1 for x in pr if x['vB']) / len(pr), 4) if pr else None)
    out['placed']['overlap_V305b'] = ov
    sp = {}
    for t in ('PROMOTED', 'DEMOTED'):
        for g in sorted({x['shrink_cell'] for x in U if x['tag'] == t}): sp[f'{t}|{g}'] = C(f'PLACED {t} by shrink_cell={g}', [x for x in U if x['tag'] == t and x['shrink_cell'] == g])
    out['placed']['by_shrink_cell'] = sp
    # tracker
    T, nleg, tget = tracker_set(); out['tracker'] = dict(n_near_tip_ask_ge_70_with_both_p=nleg, n_settled=len(T), public_GET_needed=tget, date_min=min(x['legdate'] for x in T), date_max=max(x['legdate'] for x in T), n_days=len({x['legdate'] for x in T}))
    out['tracker'].update(arms_block(T, TBANDS, 'TRACKER'))
    sp = {}
    for t in ('PROMOTED', 'DEMOTED'):
        for g in sorted({x['cal_method'] for x in T if x['tag'] == t}): sp[f'{t}|{g}'] = C(f'TRACKER {t} by cal_method={g}', [x for x in T if x['tag'] == t and x['cal_method'] == g])
    out['tracker']['by_cal_method'] = sp
    raised = [x for x in T if x['cal_p'] - x['model_p'] > 0.03]
    out['tracker']['scout245_composition_counts_uncounted'] = dict(raised_gt3pp=len(raised), by_cal_method=dict(collections.Counter(x['cal_method'] for x in raised)), alt_ladder_v1_share=round(sum(1 for x in raised if x['cal_method'] == 'alt_ladder_v1.leg_prob') / len(raised), 4) if raised else None, PROMOTED_share_of_raised=round(sum(1 for x in raised if x['tag'] == 'PROMOTED') / len(raised), 4) if raised else None, games_raised=len({x['game'] for x in raised}))
    # verdicts (locked rule)
    pa_, ta_ = out['placed'], out['tracker']
    bm = pa_['BM_PROMOTED_minus_OTHER_opg']; bma = pa_['BM_PROMOTED_minus_OTHER_all']; ngp = len({x['game'] for x in pr})
    if bm.get('diff_c') is None or ngp < 30: v307 = 'UNDERPOWERED (PROMOTED < 30 games or BM undefined)'
    else: v307 = 'SUPPORTED' if (bm['CI95_game_c'][1] < 0 and bma.get('diff_c') is not None and bma['diff_c'] < 0) else 'NOT SUPPORTED'
    tb = ta_['BM_PROMOTED_minus_OTHER_opg']; rep = bool(tb.get('diff_c') is not None and tb['CI95_game_c'][1] < 0)
    full = ov['V305b_KEPT_minus_VETOED_full']; ex = ov['V305b_KEPT_minus_VETOED_exPROMOTED']; share = ov['counts']['promoted_share_of_vetoed']
    shrink_ok = bool(full.get('diff_c') is not None and ex.get('diff_c') is not None and (ex['diff_c'] <= 0 or ex['diff_c'] < 0.5 * full['diff_c']))
    driver = bool(v307 == 'SUPPORTED' and share is not None and share >= 0.25 and shrink_ok)
    def beats(blk):
        d = blk['DEMOTED_opg']; b = blk['BM_DEMOTED_minus_OTHER_opg']
        return bool(d.get('n') and d['e_ask_CI95_game_c'][0] > 0 and b.get('diff_c') is not None and b['CI95_game_c'][0] > 0)
    out['verdicts'] = dict(IDEA307=v307, tracker_replicates=rep, PROMOTED_is_driver_of_V305b=driver, driver_parts=dict(promoted_share_of_vetoed=share, kept_minus_vetoed_full=full.get('diff_c'), kept_minus_vetoed_exPROMOTED=ex.get('diff_c'), shrink_ge_50pct_or_nonpositive=shrink_ok),
                           V307b_DEMOTED_beat_ask=dict(placed=beats(pa_), tracker=beats(ta_)))
    out['m'] = dict(m_start=M_START, cells=Reg.n, m_new=M_START + Reg.n)
    json.dump(out, open(os.path.join(H, 'exp235_promoted_demoted_results.json'), 'w'), indent=1, default=float); write_md(out)
    print(json.dumps(out['verdicts'], indent=1), out['m'])
def blk_lines(name, b):
    s = [f'### {name}', f"counts {b['counts']}"]
    for k in ('PROMOTED_opg', 'OTHER_opg', 'DEMOTED_opg', 'PROMOTED_all', 'OTHER_all', 'DEMOTED_all'): s.append(f'- {k}: ' + cl(b[k]))
    for k in ('BM_PROMOTED_minus_OTHER_opg', 'BM_PROMOTED_minus_OTHER_all', 'BM_DEMOTED_minus_OTHER_opg', 'BM_DEMOTED_minus_OTHER_all'):
        s.append(f'- {k}: ' + dl(b[k]) + (f" per-band {b[k].get('per_band')}" if b[k].get('per_band') else ''))
    return s
def write_md(o):
    t = [f"# Exp 235 results ({o['run_at']}), m {o['m']}", '## VERDICTS', json.dumps(o['verdicts'], indent=1), '']
    p = o['placed']; t += [f"## PLACED (Nov 30-Dec 8; settled {p['n_settled']}, usable both-p {p['n_usable']}, p missing {p['n_p_missing']}; dates {p['date_counts']})"] + blk_lines('placed arms', p)
    t += ['- per-band PROMOTED-OTHER opg: ' + '; '.join(f"{k}: {dl(v)}" for k, v in p['per_band_PROMOTED_minus_OTHER_opg'].items())]
    t += ['### overlap with V-305b (vB = cal_p-ask>=3pp)'] + [f'- {k}: ' + (cl(v) if k in ('PROMOTED&vetoed', 'PROMOTED&kept', 'nonPROMOTED&vetoed', 'nonPROMOTED&kept') else (dl(v) if isinstance(v, dict) and 'n_a' in v else str(v))) for k, v in p['overlap_V305b'].items()]
    t += ['### by shrink_cell'] + [f'- {k}: ' + cl(v) for k, v in p['by_shrink_cell'].items()]
    tr = o['tracker']; t += ['', f"## TRACKER (near-tip, ask>=.70; settled {tr['n_settled']}; dates {tr['date_min']}..{tr['date_max']} n_days {tr['n_days']})"] + blk_lines('tracker arms', tr)
    t += ['### by cal_method'] + [f'- {k}: ' + cl(v) for k, v in tr['by_cal_method'].items()] + ['### scout #245 composition (counts)', str(tr['scout245_composition_counts_uncounted'])]
    open(os.path.join(H, 'exp235_promoted_demoted_results.md'), 'w').write('\n'.join(t) + '\n')
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'score': score()
    else: print(__doc__)
