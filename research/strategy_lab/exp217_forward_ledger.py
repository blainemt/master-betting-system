"""Exp 217 forward ledger (spec exp217_SPEC.md section C1 + exp217_ADDENDUM_1_V2_forward.md). PAPER, read-only. Legs dated >= 2026-12-09 only; no refits.
Tests: F1-F4 (Exp 214 definitions) + V2 removal tests on TR CBB; IDEA-285 within-band contrast on TR (all sports) and LG; IDEA-283 totals NO-YES on TR CBB.
Appends a state row to exp217_forward_ledger_log.jsonl per run; writes exp217_LOOK_<test>.json once per test when its trigger is met; refuses a second look."""
import sys, os, json, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, pandas as pd
import exp217_lib as L, exp217_retro as R
START = '2026-12-09'; END = '2099-12-31'; LOG = os.path.join(H, 'exp217_forward_ledger_log.jsonl')
FILT = {'F1_LOWLINE_OVER': lambda d: (d.fam == 'total') & (d.side == 'yes') & (d.line <= 122.5), 'F2_ALL_OVER': lambda d: (d.fam == 'total') & (d.side == 'yes'),
        'F3_CBB_GAP8': lambda d: d.gap8.astype(bool), 'F4_SMALL_MARGIN_NO': lambda d: (d.fam == 'spread') & (d.side == 'no') & (d.line <= 12.5),
        'V2_MODELP_ASK_GT_05': lambda d: (d.model_p - d.ask) > 0.05}
def look(name, payload):
    p = os.path.join(H, f'exp217_LOOK_{name}.json')
    if os.path.exists(p): return 'LOOK ALREADY TAKEN'
    json.dump(payload, open(p, 'w'), indent=1, default=float); return 'LOOK WRITTEN'
def main():
    st = dict(ts=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), forward_from=START)
    tr = L.tracker(START, END); lg = L.lg_unique(L.lg_latest()); lg = lg[(lg.legdate >= START) & lg.ask.notna()]
    st['TR'] = L.idea56(tr); st['LG'] = L.idea56(lg)
    trc = tr[(tr.sport == 'ncaab') & tr.fam.isin(['spread', 'total']) & (tr.ask >= 0.70) & (tr.ask <= 0.95) & (tr.cal_p >= 0.75)].copy() if len(tr) else tr
    res = {}; ps = {}
    for nm, f in FILT.items():
        if len(trc) == 0: res[nm] = dict(n_legs=0); continue
        d = trc[trc.model_p.notna()] if nm.startswith('V2') else trc
        r = R.removal(d, f(d).values, nm); res[nm] = r; ps[nm] = r.get('p_one_sided', 1.0)
    if ps:
        hb = L.holm(ps)
        for nm in ps:
            r = res[nm]; r['holm_p'] = hb[nm]
            trig = r.get('n_days', 0) >= 10 and r.get('n_removed', 0) >= 300
            r['trigger_met'] = bool(trig)
            if trig:
                ok = r['removed_e_pp'] <= -3 and r['removed_e_CI95_pp'][1] < 0 and hb[nm] < 0.05 and r['kept_hit'] > r['all_hit'] and (not nm.startswith('V2') or r['precision'] > r['base_miss'])
                r['PASS'] = bool(ok); r['look'] = look(nm, r)
    st['removal_tests'] = res
    for lab, d in (('IDEA285_TR', tr), ('IDEA285_LG', lg)):
        if len(d) == 0: st[lab] = dict(n_legs=0); continue
        r = R.idea285(d, lab); trig = r.get('n_days', 0) >= 10 and r.get('n_BELOW', 0) >= 400 and r.get('n_ABOVE', 0) >= 400
        r['trigger_met'] = bool(trig)
        if trig: r['look'] = look(lab, r)
        st[lab] = r
    x = tr[(tr.sport == 'ncaab') & (tr.fam == 'total') & (tr.cal_p >= 0.80)] if len(tr) else tr
    if len(x):
        x = x.loc[R.cap_deepest(x, ['game', 'side'])]; r = R.contrast(x, (x.side == 'no').values, (x.side == 'yes').values, 'IDEA283 forward')
        trig = r.get('dates', 0) >= 10 and r.get('n_A', 0) >= 300 and r.get('n_B', 0) >= 300 and r.get('n_games', 0) >= 80
        r['trigger_met'] = bool(trig)
        if trig:
            r['PASS'] = bool(r['contrast_pp'] >= 3 and r['CI95_pp'][0] > 0 and r['e_A_pp'] >= 0); r['look'] = look('IDEA283', r)
        st['IDEA283'] = r
    else: st['IDEA283'] = dict(n_legs=0)
    open(LOG, 'a').write(json.dumps(st, default=float) + '\n'); print(json.dumps(st, default=float)[:3000])
if __name__ == '__main__': main()
