#!/usr/bin/env python3
"""Exp 282 (V-332a): NO at ask .85-.95 on Kalshi CBB total ladders. Spec exp282_SPEC_v332a_total_no.md (hash exp282_SHA256.txt). PAPER, read-only.
  python3 research/strategy_lab/exp282_v332a.py insample   (reads exp281_data/extract_since_dec1.json)
  python3 research/strategy_lab/exp282_v332a.py score      (reads exp281_forward/frozen.jsonl; run after exp281 freeze + settle_status prewarm) -> exp282_forward/score_log.jsonl, LOOK.json once"""
import os, sys, json, datetime, collections, warnings
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True; warnings.filterwarnings('ignore')
import exp276_v324c as M
import exp267_book_agree as B67
E65, X, F = M.E65, M.X, M.F; PT = E65.PT; BAND = (0.85, 0.95); FW = os.path.join(H, 'exp282_forward')
def legs(ev):
    L = []
    for code, e in ev.items():
        t = e.get('TOTAL')
        if not t: continue
        f = B67.fit_total([(x, (b + a) / 2) for b, a, x in t['q'].values()])
        if not f: continue
        for tk, (b, a, x) in t['q'].items():
            for side, ask, bid in (('no', 1 - b, 1 - a), ('yes', a, b)):
                if not (0 < bid < ask < 1 and BAND[0] - 1e-9 <= ask <= BAND[1] + 1e-9 and 0.03 < (ask + bid) / 2 < 0.97): continue
                L.append(dict(ticker=tk, side=side, ask=ask, bid=bid, x=x, dist=x - f['T'], game=code, legdate=e['date']))
    return L
def cells(ev, res, voids):
    import exp278_veto as V
    S, un = V.settle_legs(legs(ev), res, voids, 'exp282'); NO = [x for x in S if x['side'] == 'no']; YES = [x for x in S if x['side'] == 'yes']
    out = dict(coverage=dict(events=len(ev), settled_legs=len(S), unsettled=un, no_dist_mean=round(sum(x['dist'] for x in NO) / max(1, len(NO)), 2)))
    out['C1_PRIMARY_NO_.85-.95'] = M.mean_cell(NO); out['C2_NO_dist_lt20'] = M.mean_cell([x for x in NO if x['dist'] < 20]); out['C3_NO_dist_ge20'] = M.mean_cell([x for x in NO if x['dist'] >= 20])
    out['C4_YES_control'] = M.mean_cell(YES); out['C5_NO_ask_.85-.90'] = M.mean_cell([x for x in NO if x['ask'] < .90]); out['C6_NO_ask_.90-.95'] = M.mean_cell([x for x in NO if x['ask'] >= .90]); out['cells'] = 6
    return out, NO
def rk():
    import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    return res, voids
def insample():
    ev = json.load(open(os.path.join(H, 'exp281_data', 'extract_since_dec1.json'))); ev = {k: v for k, v in ev.items() if v['date'] <= '2026-12-09'}; res, voids = rk()
    out, NO = cells(ev, res, voids); out = dict(run_at=F.now_pt(), label='IN-SAMPLE Dec 1-9 (recorder starts Dec 1; Nov 28-29 none), TOO SHORT', **out)
    dd = collections.defaultdict(list)
    for x in NO: dd[x['legdate']].append(x['e'])
    out['C1_by_date_desc'] = {d: dict(n=len(v), e_c=round(100 * sum(v) / len(v), 2)) for d, v in sorted(dd.items())}
    json.dump(out, open(os.path.join(H, 'exp282_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
def score():
    os.makedirs(FW, exist_ok=True); fp = os.path.join(H, 'exp281_forward', 'frozen.jsonl'); today = datetime.datetime.now(PT).strftime('%Y-%m-%d'); out = dict(ts=F.now_pt())
    ev = {}
    if os.path.exists(fp):
        for l in open(fp):
            if not l.strip(): continue
            j = json.loads(l)
            if j['date'] >= today or j['date'] < '2026-12-10' or not j.get('TOTAL'): continue
            ev[j['code']] = dict(date=j['date'], TOTAL=j['TOTAL'])
    if not ev: out['note'] = 'no frozen finished TOTAL ladders yet (needs exp281_idea334.py freeze)'
    else:
        res, voids = rk(); a, NO = cells(ev, res, voids); nd = len({x['legdate'] for x in NO}); ng = len({x['game'] for x in NO}); a['gate'] = dict(n_dates=nd, n_games=ng, gate_met=bool(nd >= 14 and ng >= 300)); p = a['C1_PRIMARY_NO_.85-.95']
        if a['gate']['gate_met'] and not os.path.exists(os.path.join(FW, 'LOOK.json')) and p.get('CI95_game'):
            a['verdict'] = 'CONFIRM VETO' if p['CI95_game'][1] < 0 else ('DROP' if p['mean_c'] >= 0 else 'CONTINUE'); json.dump(a, open(os.path.join(FW, 'LOOK.json'), 'w'), indent=1, default=float)
        out.update(a)
    open(os.path.join(FW, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float)[:3000])
if __name__ == '__main__': dict(insample=insample, score=score)[sys.argv[1]]()
