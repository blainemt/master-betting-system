"""Exp 219 forward ledger, IDEA-289 selection lift from Dec 9 (spec exp219_SPEC.md). PAPER, read-only. Appends a state row to exp219_forward_ledger_log.jsonl per run;
writes exp219_LOOK_289.json once when the trigger is met; refuses a second look."""
import sys, os, json, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import exp217_lib as L, exp219_lib as X, exp219_retro as RT
START = '2026-12-09'; LOG = os.path.join(H, 'exp219_forward_ledger_log.jsonl')
def main():
    st = dict(ts=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), forward_from=START)
    P = X.picked(); P = P[P.legdate >= START]; K = X.pool(START, '2099-12-31'); K = K[K.legdate >= START] if len(K) else K
    Kx = RT.pool_ex(P, K) if len(K) else K
    st['picked_forward'] = L.idea56(P); st['tracker_forward'] = L.idea56(K) if len(K) else dict(n_legs=0)
    r = X.lift(P, Kx, 'IDEA-289 forward', with_date=True) if len(P) and len(Kx) else dict(note='no data yet', picked_matched=0)
    trig = r.get('picked_matched', 0) >= 300 and r.get('picked', {}).get('n_days', 0) >= 10
    r['trigger_met'] = bool(trig)
    if trig:
        r['PASS'] = bool(r['lift_pp'] >= 2 and r['CI95_pp'][0] > 0); p = os.path.join(H, 'exp219_LOOK_289.json')
        if os.path.exists(p): r['look'] = 'LOOK ALREADY TAKEN'
        else: json.dump(r, open(p, 'w'), indent=1, default=float); r['look'] = 'LOOK WRITTEN'
    st['lift'] = r
    open(LOG, 'a').write(json.dumps(st, default=float) + '\n'); print(json.dumps(st, default=float)[:2500])
if __name__ == '__main__': main()
