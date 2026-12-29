#!/usr/bin/env python3
"""Exp 278 (IDEA-332 spread NO veto cell) + Exp 279 (IDEA-333 model-vs-ladder gap veto). Spec exp278_SPEC_idea332_333.md (hash exp278_SHA256.txt). PAPER, read-only.
  python3 research/strategy_lab/exp278_veto.py insample   IN-SAMPLE cells (recorder Dec 1-9, tracker, placed) -> exp278_results.json
  python3 research/strategy_lab/exp278_veto.py freeze     events/tracker legs with tip date >= 2026-12-10 and game over -> exp278_forward/frozen_legs.jsonl, exp279_forward/frozen.jsonl (write-once); re-extracts the recorder (about 3-4 min)
  python3 research/strategy_lab/exp278_veto.py score      forward cells + gates (run settle_status prewarm first) -> exp278_forward/score_log.jsonl, exp279_forward/score_log.jsonl, LOOK.json (once)"""
import os, sys, json, math, datetime, collections, warnings
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True; warnings.filterwarnings('ignore')
import numpy as np
import exp276_v324c as M
import exp267_book_agree as B67
E65, E51, S7, X, F = M.E65, M.E51, M.S7, M.X, M.F; PT = E65.PT; ROOT = E65.ROOT; SEED = 20261209
D = os.path.join(H, 'exp278_data'); F278 = os.path.join(H, 'exp278_forward'); F279 = os.path.join(H, 'exp279_forward'); FWD0 = '2026-12-10'
for d in (D, F278, F279): os.makedirs(d, exist_ok=True)
CUT = 15.0; BAND = (0.85, 0.95); GAP = 0.03
# ---------- extraction (no outcomes) ----------
def extract(since):
    tip, gid = E65.tipmap(); runs = collections.defaultdict(lambda: {'SPREAD': collections.defaultdict(dict), 'TOTAL': collections.defaultdict(dict)}); lead = {}
    for l in open(E65.REC):
        if 'KXNCAAMBSPREAD' not in l and 'KXNCAAMBTOTAL' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        se = r.get('series')
        if se not in ('KXNCAAMBSPREAD', 'KXNCAAMBTOTAL') or r.get('floor_strike') is None: continue
        code = r['event_ticker'].split('-')[1]
        if code not in tip: continue
        ld = (tip[code] - X.ep(r['observed_at'])) / 3600.0
        if not (0 < ld <= 3): continue
        yb, ya = r.get('yb'), r.get('ya')
        if yb is None or ya is None or not (0 < yb < ya < 1): continue
        k = se[len('KXNCAAMB'):]; runs[code][k][r['run_id']][r['ticker']] = (float(yb), float(ya), float(r['floor_strike'])); lead[(code, k, r['run_id'])] = ld
    out = {}
    for code, rr in runs.items():
        d = datetime.datetime.fromtimestamp(tip[code], PT).strftime('%Y-%m-%d')
        if d < since: continue
        ev = dict(date=d, tip=tip[code], game_id=gid.get(code))
        for k in ('SPREAD', 'TOTAL'):
            ok = [(lead[(code, k, rid)], rid) for rid, q in rr[k].items() if len(q) >= 3]
            if ok: ld, rid = min(ok); ev[k] = dict(run_id=rid, lead=ld, q={t: list(v) for t, v in rr[k][rid].items()})
        out[code] = ev
    return out
def fit_events(ev):
    for code, e in ev.items():
        if 'SPREAD' in e:
            f = M.fit_any(M.pts_of(e['SPREAD']['q']), 'normal'); e['sfit'] = None if f is None else dict(S=f['S'], sd=f['scale'], fav=f['fav'], A=f['A'], loc=f['loc'], p_fav=f['p_fav'])
        if 'TOTAL' in e:
            f = B67.fit_total([(x, (b + a) / 2) for b, a, x in e['TOTAL']['q'].values()]); e['tfit'] = f
    return ev
# ---------- Exp 278 ----------
def legs278(ev, side, smax=None, smin=None, dmin=None, dmax=None):
    L = []
    for code, e in ev.items():
        f = e.get('sfit')
        if not f or (smax is not None and f['S'] >= smax) or (smin is not None and f['S'] < smin): continue
        if dmin and e['date'] < dmin or dmax and e['date'] > dmax: continue
        for tk, (b, a, x) in e['SPREAD']['q'].items():
            ask, bid = (1 - b, 1 - a) if side == 'no' else (a, b)
            if not (0 < bid < ask < 1 and BAND[0] - 1e-9 <= ask <= BAND[1] + 1e-9 and 0.03 < (ask + bid) / 2 < 0.97): continue
            team = S7.team(tk); role = 'fav' if team == f['fav'] else 'dog'; m = f['S'] if role == 'fav' else -f['S']; dist = x - m
            L.append(dict(ticker=tk, side=side, ask=ask, bid=bid, x=x, role=role, dist=dist, near=dist < CUT, S=f['S'], game=code, legdate=e['date']))
    return L
def settle_legs(L, res, voids, label):
    import settle_status as SS
    need = sorted({x['ticker'] for x in L if x['ticker'] not in res and x['ticker'] not in voids})
    if need: SS.settle_status(need, res=res, voids=voids, label=label)
    out = []; unsettled = 0
    for x in L:
        r = res.get(x['ticker'])
        if r not in ('yes', 'no'): unsettled += 1; continue
        y = 1.0 if r == x['side'] else 0.0; out.append(dict(x, y=y, e=X.e_leg(y, x['ask'])))
    return out, unsettled
def cells278(ev, res, voids, forward):
    cov = collections.Counter(); NO, u1 = settle_legs(legs278(ev, 'no', smax=30), res, voids, 'exp278'); YES, u2 = settle_legs(legs278(ev, 'yes', smax=30), res, voids, 'exp278'); HI, u3 = settle_legs(legs278(ev, 'no', smin=30), res, voids, 'exp278')
    cov.update(unsettled_NO=u1, unsettled_YES=u2, unsettled_S_ge_30=u3, events=len(ev), events_with_fit=sum(1 for e in ev.values() if e.get('sfit')))
    out = dict(coverage=dict(cov)); out['C1_PRIMARY_NO_S_lt_30'] = M.mean_cell(NO)
    sp = lambda f_: [x for x in NO if f_(x)]
    out['C2_fav'] = M.mean_cell(sp(lambda x: x['role'] == 'fav')); out['C3_dog'] = M.mean_cell(sp(lambda x: x['role'] == 'dog')); out['C4_near'] = M.mean_cell(sp(lambda x: x['near'])); out['C5_far'] = M.mean_cell(sp(lambda x: not x['near']))
    for r_ in ('fav', 'dog'):
        for nm, nr in (('near', True), ('far', False)): out[f'C_{r_}_{nm}'] = M.mean_cell(sp(lambda x: x['role'] == r_ and x['near'] == nr))
    out['C10_YES_control_S_lt_30'] = M.mean_cell(YES); out['C11_NO_S_ge_30'] = M.mean_cell(HI)
    if not forward: out['C12_C1_dates_before_Dec9'] = M.mean_cell([x for x in NO if x['legdate'] <= '2026-12-08'])
    out['sub_band_desc'] = {k: M.mean_cell([x for x in NO if lo <= x['ask'] < hi]) for k, lo, hi in (('ask_.85-.90', .85, .90), ('ask_.90-.95', .90, .951))}
    out['cells'] = 11 if forward else 12; return out, NO
def placed_count(ev, res, voids):
    import exp233_placed_veto as P233, settle_status as SS
    legs, diag = P233.collect(); cl = [g for g in legs if g['ticker'].startswith('KXNCAAMBSPREAD') and (g['side'] or '').lower() == 'no' and (g['legdate'] or '') >= '2026-12-03']
    out = dict(n_placed_cbb_spread_no_since_dec3=len(cl), date_min=min([g['legdate'] for g in cl], default=None), date_max=max([g['legdate'] for g in cl], default=None)); cell = []; bylad = 0
    for g in cl:
        code = g['ticker'].split('-')[1]; e = ev.get(code); f = e and e.get('sfit')
        if not f: continue
        team = S7.team(g['ticker']); role = 'fav' if team == f['fav'] else 'dog'
        q = e['SPREAD']['q'].get(g['ticker']); lad = None if q is None else 1 - q[1]
        if lad is not None and BAND[0] - 1e-9 <= lad <= BAND[1] + 1e-9 and f['S'] < 30: bylad += 1
        if f['S'] < 30 and BAND[0] - 1e-9 <= g['ask'] <= BAND[1] + 1e-9: cell.append(dict(ticker=g['ticker'], side='no', ask=g['ask'], game=g['game'], legdate=g['legdate'], role=role, n_tickets=g['n_tickets']))
    done, un = settle_legs(cell, res, voids, 'exp278_placed')
    out.update(in_cell_by_placement_ask=len(cell), in_cell_by_ladder_ask=bylad, tickets_touching_cell=int(sum(x['n_tickets'] for x in cell)), roles=dict(collections.Counter(x['role'] for x in cell)), settled=len(done), unsettled=un)
    if done: out['placed_cell_e'] = M.mean_cell(done)
    return out
# ---------- Exp 279 ----------
def tracker_rows(since, until=None):
    res = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'results.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): res[r['ticker']] = r['result']
    last = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
        if '"ncaab"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != 'ncaab' or not r.get('tip') or not r.get('logged_at'): continue
        tk = r.get('ticker'); a, b = r.get('ask'), r.get('bid')
        if a is None or b is None or a <= b or not (0.70 <= a <= 0.97) or not (0.03 < (a + b) / 2 < 0.97): continue
        if r.get('model_p') is None: continue
        tipt = datetime.datetime.fromisoformat(r['tip'].replace('Z', '+00:00')); lead = (X.ep(r['tip'].replace('Z', '+00:00')) - X.ep(r['logged_at'].replace('Z', '+00:00'))) / 3600
        if lead <= 0 or lead > 3: continue
        d = tipt.astimezone(PT).strftime('%Y-%m-%d')
        if d < since or (until and d > until): continue
        k = (tk, r.get('side'))
        if k not in last or lead < last[k]['lead']: last[k] = dict(ticker=tk, side=r.get('side'), lead=lead, ask=float(a), bid=float(b), model_p=float(r['model_p']), cal_p=None if r.get('cal_p') is None else float(r['cal_p']), mkt=tk.split('-')[0][len('KXNCAAMB'):], code=tk.split('-')[1], game=tk.split('-')[1], legdate=d, tip=X.ep(r['tip'].replace('Z', '+00:00')))
    return list(last.values()), res
def ladder_py(ev, tk, mkt, code):
    e = ev.get(code)
    if not e: return None
    if mkt == 'SPREAD':
        f = e.get('sfit'); q = e.get('SPREAD', {}).get('q', {}).get(tk)
        if not f or q is None: return None
        return M.rung_p(dict(fam='normal', A=f['A'], loc=f['loc'], scale=f['sd'], shape=0.0), S7.team(tk), q[2])
    if mkt == 'TOTAL':
        f = e.get('tfit'); q = e.get('TOTAL', {}).get('q', {}).get(tk)
        if not f or q is None: return None
        return E51.Phi((f['T'] - q[2]) / f['sd'])
    if mkt == 'GAME':
        f = e.get('sfit')
        if not f: return None
        teams = sorted({S7.team(t) for t in e['SPREAD']['q']}); tm = tk.split('-')[-1]
        if tm not in teams: return None
        return f['p_fav'] if tm == f['fav'] else 1 - f['p_fav']
    return None
def attach(rows, ev):
    out = []; c = collections.Counter()
    for r in rows:
        py = ladder_py(ev, r['ticker'], r['mkt'], r['code'])
        if py is None: c['no_ladder_' + r['mkt']] += 1; continue
        pl = py if r['side'] == 'yes' else 1 - py; out.append(dict(r, p_ladder=pl, gap=r['model_p'] - pl, gap_cal=None if r['cal_p'] is None else r['cal_p'] - pl, g305=r['model_p'] - r['ask'])); c['ok_' + r['mkt']] += 1
    return out, c
BINS = (('lt0', -9, 0), ('0to3', 0, .03), ('3to6', .03, .06), ('ge6', .06, 9))
def bin_cells(L, gapkey, pkey, label):
    out = {}; 
    for nm, lo, hi in BINS:
        S = [x for x in L if x.get(gapkey) is not None and lo <= x[gapkey] < hi]
        c = M.mean_cell(S)
        if S: c.update(hit_minus_model_p_pp=round(100 * float(np.mean([x['y'] - x[pkey] for x in S])), 2), hit_minus_P_ladder_pp=round(100 * float(np.mean([x['y'] - x['p_ladder'] for x in S])), 2), mean_gap_pp=round(100 * float(np.mean([x[gapkey] for x in S])), 2))
        out[f'{label}_{nm}'] = c
    K = [x for x in L if x.get(gapkey) is not None and x[gapkey] < GAP]; V = [x for x in L if x.get(gapkey) is not None and x[gapkey] >= GAP]; out[f'{label}_KEPT_minus_VETOED'] = dict(M.diff_cell(K, V), n_kept=len(K), n_vetoed=len(V)); return out
def overlap(L, label):
    A = [x for x in L if x.get('gap') is not None]; f1 = np.array([x['g305'] >= GAP - 1e-9 for x in A], dtype=bool); f2 = np.array([x['gap'] >= GAP - 1e-9 for x in A], dtype=bool); n11 = int((f1 & f2).sum()); n10 = int((f1 & ~f2).sum()); n01 = int((~f1 & f2).sum()); n00 = int((~f1 & ~f2).sum())
    phi = (n11 * n00 - n10 * n01) / math.sqrt(max(1, (n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00)))
    return dict(label=label, n=len(A), both=n11, only305=n10, only_gap=n01, neither=n00, phi=round(float(phi), 3), jaccard=round(n11 / max(1, n11 + n10 + n01), 3), P_gap_given_305=round(n11 / max(1, n11 + n10), 3), P_305_given_gap=round(n11 / max(1, n11 + n01), 3), corr_continuous=round(float(np.corrcoef([x['g305'] for x in A], [x['gap'] for x in A])[0, 1]), 3) if len(A) > 2 else None, share_flag305=round(float(f1.mean()), 3), share_flag_gap=round(float(f2.mean()), 3))
def settle_tracker(rows, trk_res, res, voids, label):
    import settle_status as SS
    for k, v in trk_res.items(): res.setdefault(k, v)
    need = sorted({x['ticker'] for x in rows if x['ticker'] not in res and x['ticker'] not in voids})
    if need: SS.settle_status(need, res=res, voids=voids, label=label)
    out = []; un = 0
    for x in rows:
        r = res.get(x['ticker'])
        if r not in ('yes', 'no'): un += 1; continue
        y = 1.0 if r == x['side'] else 0.0; out.append(dict(x, y=y, e=X.e_leg(y, x['ask'])))
    return out, un
def cells279(L, label_prefix=''):
    out = {}; out.update(bin_cells(L, 'gap', 'model_p', 'S1_tracker_model_p')); Lc = [dict(x, gc=x['gap_cal']) for x in L if x['gap_cal'] is not None]
    for x in Lc: x['gap_cal_'] = x['gc']
    out.update(bin_cells([dict(x, cal_gap=x['gap_cal']) for x in Lc], 'cal_gap', 'cal_p', 'S2_tracker_cal_p'))
    K = [x for x in L if x['g305'] < GAP]; V = [x for x in L if x['g305'] >= GAP]; out['IDEA305_comparator_KEPT_minus_VETOED'] = dict(M.diff_cell(K, V), n_kept=len(K), n_vetoed=len(V)); return out
def insample():
    import settle_status as SS
    ev = fit_events(extract('2026-12-01')); ev = {k: v for k, v in ev.items() if v['date'] <= '2026-12-09'}; res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    out = dict(run_at=F.now_pt(), label='IN-SAMPLE Dec 1-9, TOO SHORT; Nov 28-29: none (recorder starts Dec 1)'); a, NO = cells278(ev, res, voids, False); out['exp278'] = a; out['exp278_placed_legs'] = placed_count(ev, res, voids)
    rows, trk = tracker_rows('2026-12-01', '2026-12-09'); L0, un = settle_tracker(rows, trk, res, voids, 'exp279'); L, cov = attach(L0, ev)
    o = dict(coverage=dict(cov, tracker_rows=len(rows), settled=len(L0), unsettled=un, with_ladder=len(L), probs='S1 model_p = tracker model_p (pre-calibration, cbb_track_travel); S2 cal_p = tracker cbb_rel calibrated')); o.update(cells279(L)); o['overlap_tracker'] = overlap(L, 'tracker model_p flag(gap>=3pp) vs IDEA-305 flag(model_p-ask>=3pp)')
    byms = {}
    for mk in ('TOTAL', 'SPREAD', 'GAME'):
        for sd in ('yes', 'no'):
            S = [x for x in L if x['mkt'] == mk and x['side'] == sd]
            if S: byms[f'{mk}_{sd}'] = dict(n=len(S), games=len({x['game'] for x in S}), hit=round(float(np.mean([x['y'] for x in S])), 4), model_p=round(float(np.mean([x['model_p'] for x in S])), 4), cal_p=round(float(np.mean([x['cal_p'] for x in S if x['cal_p'] is not None])), 4), P_ladder=round(float(np.mean([x['p_ladder'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4))
    o['by_market_side_descriptive_NOT_independent_of_Scout271'] = byms
    import exp233_placed_veto as P233
    pl, diag = P233.collect(); PL = []; pc = collections.Counter()
    for g in pl:
        if not g['ticker'].startswith('KXNCAAMB') or (g['legdate'] or '') < '2026-12-03' or g['model_p'] is None: continue
        pc['placed_cbb_with_model_p'] += 1; mk = g['ticker'].split('-')[0][len('KXNCAAMB'):]; code = g['ticker'].split('-')[1]; py = ladder_py(ev, g['ticker'], mk, code)
        if py is None: pc['no_ladder'] += 1; continue
        pl_ = py if (g['side'] or '').lower() == 'yes' else 1 - py; PL.append(dict(ticker=g['ticker'], side=(g['side'] or '').lower(), ask=g['ask'], bid=g['ask'] - 0.01, model_p=g['model_p'], cal_p=g['cal_p'], p_ladder=pl_, gap=g['model_p'] - pl_, g305=g['model_p'] - g['ask'], game=code, legdate=g['legdate'], mkt=mk, model_eq_cal=bool(g['cal_p'] is not None and abs(g['model_p'] - g['cal_p']) < 1e-6)))
    PD, pun = settle_tracker(PL, {}, res, voids, 'exp279_placed'); o['placed'] = dict(coverage=dict(pc, settled=len(PD), unsettled=pun, model_p_equals_cal_p=sum(1 for x in PD if x['model_eq_cal']), probs='S3 placed model_p AS LOGGED = per BUG-026 the calibrated p_cal for CBB receipts (raw lost)')); o['placed'].update(bin_cells(PD, 'gap', 'model_p', 'S3_placed_model_p_as_logged')); o['placed']['overlap_placed'] = overlap(PD, 'placed: gap flag vs IDEA-305 flag')
    out['exp279'] = o; out['m_cells'] = 12 + 16; json.dump(out, open(os.path.join(H, 'exp278_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, indent=1, default=float)[:6000])
# ---------- forward ----------
def freeze():
    now = datetime.datetime.now(PT).timestamp(); ev = fit_events({k: v for k, v in extract(FWD0).items() if v['tip'] < now}); fp = os.path.join(F278, 'frozen_legs.jsonl'); have = set()
    if os.path.exists(fp): have = {json.loads(l)['code'] for l in open(fp)}
    n = 0
    with open(fp, 'a') as fh:
        for code, e in ev.items():
            if code in have or 'SPREAD' not in e or not e.get('sfit'): continue
            fh.write(json.dumps(dict(code=code, date=e['date'], tip=e['tip'], run_id=e['SPREAD']['run_id'], lead=e['SPREAD']['lead'], S=e['sfit']['S'], sd=e['sfit']['sd'], fav=e['sfit']['fav'], quotes=e['SPREAD']['q'], frozen_at=F.now_pt())) + '\n'); n += 1
    rows, trk = tracker_rows(FWD0); rows = [r for r in rows if r['tip'] < now]; L, cov = attach(rows, ev); fp2 = os.path.join(F279, 'frozen.jsonl'); h2 = set()
    if os.path.exists(fp2): h2 = {(json.loads(l)['ticker'], json.loads(l)['side']) for l in open(fp2)}
    m = 0
    with open(fp2, 'a') as fh:
        for x in L:
            if (x['ticker'], x['side']) in h2: continue
            fh.write(json.dumps(dict(x, frozen_at=F.now_pt())) + '\n'); m += 1
    log = dict(ts=F.now_pt(), cmd='freeze', new_events_278=n, new_legs_279=m, cov279=dict(cov)); open(os.path.join(F278, 'freeze_log.jsonl'), 'a').write(json.dumps(log) + '\n'); print(json.dumps(log))
def score():
    import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    today = datetime.datetime.now(PT).strftime('%Y-%m-%d'); out = dict(ts=F.now_pt())
    fp = os.path.join(F278, 'frozen_legs.jsonl'); ev = {}
    if os.path.exists(fp):
        for l in open(fp):
            j = json.loads(l)
            if j['date'] >= today: continue
            ev[j['code']] = dict(date=j['date'], sfit=dict(S=j['S'], sd=j['sd'], fav=j['fav']), SPREAD=dict(q=j['quotes']))
    if ev:
        a, NO = cells278(ev, res, voids, True); nd = len({x['legdate'] for x in NO}); ng = len({x['game'] for x in NO}); a['gate'] = dict(n_dates=nd, n_games=ng, gate_met=bool(nd >= 14 and ng >= 300)); p = a['C1_PRIMARY_NO_S_lt_30']
        if a['gate']['gate_met'] and not os.path.exists(os.path.join(F278, 'LOOK.json')) and p.get('CI95_game'):
            a['verdict'] = 'CONFIRM VETO' if p['CI95_game'][1] < 0 else ('DROP' if p['mean_c'] >= 0 else 'CONTINUE'); json.dump(a, open(os.path.join(F278, 'LOOK.json'), 'w'), indent=1, default=float)
        out['exp278'] = a
    else: out['exp278'] = dict(note='no frozen events yet')
    fp2 = os.path.join(F279, 'frozen.jsonl'); o2 = {}
    if os.path.exists(fp2):
        rows = [json.loads(l) for l in open(fp2)]; trk = {}
        for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'results.jsonl')):
            try: r = json.loads(l)
            except Exception: continue
            if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): trk[r['ticker']] = r['result']
        rows = [r for r in rows if r['legdate'] < today]; L, un = settle_tracker(rows, trk, res, voids, 'exp279_fwd'); o2 = cells279(L); K = lambda key: ([x for x in L if x[key] is not None and x[key] < GAP], [x for x in L if x[key] is not None and x[key] >= GAP])
        nd = len({x['legdate'] for x in L}); nv = len([x for x in L if x['gap'] >= GAP]); o2['gate'] = dict(n_dates=nd, n_vetoed=nv, gate_met=bool(nd >= 10 and nv >= 150), unsettled=un); o2['overlap'] = overlap(L, 'forward')
        p = o2['S1_tracker_model_p_KEPT_minus_VETOED']
        if o2['gate']['gate_met'] and not os.path.exists(os.path.join(F279, 'LOOK.json')) and p.get('CI95_game'):
            o2['verdict'] = 'KEEP' if p['CI95_game'][0] > 0 else ('KILL' if p['diff_c'] <= 0 else 'INCONCLUSIVE'); json.dump(o2, open(os.path.join(F279, 'LOOK.json'), 'w'), indent=1, default=float)
    else: o2 = dict(note='no frozen legs yet')
    out['exp279'] = o2
    open(os.path.join(F278, 'score_log.jsonl'), 'a').write(json.dumps(dict(ts=out['ts'], exp278=out['exp278']), default=float) + '\n'); open(os.path.join(F279, 'score_log.jsonl'), 'a').write(json.dumps(dict(ts=out['ts'], exp279=out['exp279']), default=float) + '\n'); print(json.dumps(out, default=float, indent=0)[:3500])
if __name__ == '__main__': dict(insample=insample, freeze=freeze, score=score)[sys.argv[1]]()
