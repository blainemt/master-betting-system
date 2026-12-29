"""Exp 197 forward ledger for IDEA-259 (do longer tickets pull weaker legs?). Read-only.
TEST = floor-tier tickets (model_floor not null) with slate_date >= 2026-12-04, graded via missed_legs_final join (exp197_lib).
Appends one state row per run to exp197_ledger_259_log.jsonl. ONE look when >=3 distinct test slate dates AND >=300 LONGER (>=30-leg) ticket-legs with cal.
Look statistic = tier-adjusted D_adj(hit-cal, LONGER vs SHORT), game-clustered B=2000. Bar: D_adj <= -4pp, CI upper < 0, in-tier n_longer >= 300, >=3 days. Writes exp197_LOOK_259.json once; refuses a second look."""
import sys, os, json, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, exp197_lib as L
LOG = os.path.join(H, 'exp197_ledger_259_log.jsonl'); LOOK = os.path.join(H, 'exp197_LOOK_259.json'); START = '2026-12-04'
def state():
    df = L.load()[0]; t = df[(df.tier != 'none') & (df.slate_date.fillna('') >= START)]
    st = dict(asof=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S %Z'), test_slate_dates=sorted(t.slate_date.dropna().unique().tolist()), n_tickets=int(t.ref.nunique()),
              legs_by_group={g: int((t.group == g).sum()) for g in ('SHORT', 'MID', 'LONG60')}, longer_legs=int(t.longer.sum()))
    st['trigger_met'] = bool(len(st['test_slate_dates']) >= 3 and st['longer_legs'] >= 300)
    return st, t
def main(selftest=False):
    st, t = state()
    if os.path.exists(LOOK): st['note'] = 'LOOK ALREADY TAKEN - refusing second look'; print(json.dumps(st)); open(LOG, 'a').write(json.dumps(st) + '\n'); return
    if st['trigger_met']:
        res = {}
        for col in ('cal', 'ask'):
            r = L.dadj(t, col); res[col] = {k: v for k, v in r.items() if k not in ('_calc', '_pt')}
        r = L.dadj(t, 'cal'); out = dict(st, look='ONE LOOK', D_adj=res, idea56=L.idea56(t))
        if 'D_adj_pp' in r:
            calc, games = r['_calc']; n = len(games); out['LOGO_D_adj_cal_range'] = [round(float(min(calc(np.delete(np.arange(n), i)) for i in range(n)) * 100), 2), round(float(max(calc(np.delete(np.arange(n), i)) for i in range(n)) * 100), 2)]
            ok = r['D_adj_pp'] <= -4 and r['CI95'][1] < 0 and r['n_longer'] >= 300 and r['n_days'] >= 3
            out['PASS'] = bool(ok); out['verdict'] = 'PASS (exploratory, m=333 structural; still needs confirmation)' if ok else 'FAIL'
        else: out['verdict'] = 'UNDETERMINED: no tier with >=30 legs in both groups'
        if not selftest:
            json.dump(out, open(LOOK, 'w'), indent=1, default=str); st['look_written'] = True
        print(json.dumps(out, default=str)[:2500])
    else: print(json.dumps(st))
    if not selftest: open(LOG, 'a').write(json.dumps(st) + '\n')
if __name__ == '__main__': main(selftest='--selftest' in sys.argv)
