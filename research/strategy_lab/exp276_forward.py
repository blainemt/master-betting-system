#!/usr/bin/env python3
"""Exp 276 forward companion (V-324c SURVIVES verdict -> spec: tip dates >= 2026-12-10 scored retroactively from the immutable recorder at the Exp 265 look). PAPER, read-only. Reads exp265_data/events.json (live, routine-owned) READ-ONLY; writes only exp276_forward/.
  python3 research/strategy_lab/exp276_forward.py freeze   once: per-family quintile cutoffs of r_k from the PRIMARY in-sample universe -> exp276_forward/frozen_cutoffs.json
  python3 research/strategy_lab/exp276_forward.py score [--dry]   extract Dec 10+ ladders, fit 6 families, FULL/SMALL slopes + TOP-minus-rest e per family, gate: >= 14 leg dates AND >= 150 events AND >= 300 TOP legs (normal family), one look -> LOOK.json. --dry = labelled IN-SAMPLE smoke test on the in-sample dates (no LOOK)."""
import os, sys, json, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True
import numpy as np
import exp276_v324c as M
E65, X, lg = M.E65, M.X, M.lg
FD = os.path.join(H, 'exp276_forward'); os.makedirs(FD, exist_ok=True); FC = os.path.join(FD, 'frozen_cutoffs.json'); FWD0 = '2026-12-10'
def famrows(evs, R):
    out = {f: [] for f in M.FAMS}
    for e in evs:
        rr = R['events'].get(e['code'], {}).get('runs', {}).get(e['run_id'])
        if rr is None: continue
        pts = M.pts_of(rr['q'])
        for fam in M.FAMS:
            f = M.fit_any(pts, fam)
            if f is None: continue
            pfav = e['p_win_fav'] if f['fav'] == e['fav'] else 1 - e['p_win_fav']; mf = e.get('margin_fav'); mfk = None if mf is None else (mf if f['fav'] == e['fav'] else -mf)
            out[fam].append(dict(code=e['code'], date=e['date'], r=lg(pfav) - lg(f['p_fav']), S=f['S'], mf=mfk, same_fav=(f['fav'] == e['fav'])))
    return out
def freeze():
    if os.path.exists(FC): print('already frozen'); return
    R = json.load(open(M.RF)); live = E65.EVF; E65.EVF = os.path.join(M.DD, 'exp265_events_orig_12c444222.json'); evs, legs, c, ag = E65.rows(dmax='2026-12-09'); E65.EVF = live
    tip, _ = E65.tipmap(); late = lambda c_: (lambda d: d.strftime('%Y-%m-%d') == '2026-12-09' and d.hour >= 13)(datetime.datetime.fromtimestamp(tip[c_], E65.PT)); evs = [e for e in evs if not late(e['code'])]
    fr = famrows(evs, R); cuts = {f: [float(v) for v in np.percentile([x['r'] for x in rows if x['same_fav']], [20, 40, 60, 80])] for f, rows in fr.items()}
    json.dump(dict(frozen_at=M.F.now_pt(), universe='orig 337 events (see exp276_ADDENDUM_A.md)', cutoffs=cuts), open(FC, 'w'), indent=1); print(cuts)
def score(dry):
    import settle_status as SS
    cuts = json.load(open(FC))['cutoffs']; out = dict(ts=M.F.now_pt(), mode='DRY smoke test on in-sample dates (IN-SAMPLE)' if dry else 'FORWARD')
    M.RF = os.path.join(FD, 'spread_runs_fwd.json'); M.DD = FD
    if not dry or not os.path.exists(M.RF): M.extract()
    R = json.load(open(M.RF)); today = datetime.datetime.now(E65.PT).strftime('%Y-%m-%d')
    dmin, dmax = ('2026-12-01', '2026-12-09') if dry else (FWD0, None)
    evs, legs, c, ag = E65.rows(dmin=dmin, dmax=dmax)
    if not dry: evs = [e for e in evs if e['date'] < today]; legs = [x for x in legs if x['legdate'] < today]
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    need = sorted({l['ticker'] for e in evs for l in e['legs'] if l['ticker'] not in res and l['ticker'] not in voids})
    if need and not dry: SS.settle_status(need, res=res, voids=voids, label='exp276_fwd'); evs, legs, c, ag = E65.rows(dmin=dmin, dmax=dmax); evs = [e for e in evs if e['date'] < today]; legs = [x for x in legs if x['legdate'] < today]
    fr = famrows(evs, R); out['coverage'] = dict(c); fam_out = {}; sign = collections.defaultdict(list)
    for fam, rows in fr.items():
        Z = [(x['r'], x['mf'] - x['S']) for x in rows if x['mf'] is not None]; full = M.slope(Z, {x['date'] for x in rows if x['mf'] is not None}) if Z else dict(n=0)
        Zs = [(x['r'], x['mf'] - x['S']) for x in rows if x['mf'] is not None and x['S'] < 15]; small = M.slope(Zs, {x['date'] for x in rows if x['mf'] is not None and x['S'] < 15}) if Zs else dict(n=0)
        qd = {x['code']: int(np.searchsorted(cuts[fam], x['r'], side='right')) for x in rows if x['same_fav']}; L = [dict(l, q=qd[l['event']]) for l in legs if l['event'] in qd]
        T = [x for x in L if x['q'] == 4]; Rr = [x for x in L if x['q'] < 4]; top = M.diff_cell(T, Rr); fam_out[fam] = dict(n_events=len(rows), FULL_slope=full, SMALL_S_slope=small, TOP_minus_rest_e=top, n_TOP_legs=len(T))
        sign['FULL'].append((fam, full.get('slope_pts_per_logit'), (full.get('CI95_event') or [None])[0])); sign['SMALL'].append((fam, small.get('slope_pts_per_logit'), None)); sign['TOP'].append((fam, top.get('diff_c'), (top.get('CI95_game') or [None])[0]))
    out['families'] = fam_out; nd = len({x['legdate'] for x in legs}); ne = len([1 for x in fr['normal'] if x['mf'] is not None]); nT = fam_out['normal']['n_TOP_legs']
    out['gate'] = dict(n_leg_dates=nd, n_events=ne, n_TOP_legs_normal=nT, gate_met=bool((not dry) and nd >= 14 and ne >= 150 and nT >= 300))
    sh = {k: dict(positive_point=sum(1 for _, p, _ in v if p is not None and p > 0), CI_lower_gt0=sum(1 for _, _, lo in v if lo is not None and lo > 0), of=len(v)) for k, v in sign.items()}; out['sign_share'] = sh
    if out['gate']['gate_met'] and not os.path.exists(os.path.join(FD, 'LOOK.json')):
        nn = [x for x in sign['FULL'] if x[0] != 'normal']; surv = sh['FULL']['positive_point'] == 6 and sh['FULL']['CI_lower_gt0'] >= 4 and sh['SMALL']['positive_point'] >= 5
        dns = sum(1 for _, p, lo in nn if lo is None or lo <= 0) >= 3 or sum(1 for _, p, lo in nn if p is None or p <= 0) >= 2; out['verdict'] = 'SURVIVES' if surv else ('DOES NOT SURVIVE' if dns else 'MIXED'); json.dump(out, open(os.path.join(FD, 'LOOK.json'), 'w'), indent=1, default=float)
    open(os.path.join(FD, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float, indent=0)[:2500])
if __name__ == '__main__':
    dict(freeze=freeze, score=lambda: score('--dry' in sys.argv))[sys.argv[1]]()
