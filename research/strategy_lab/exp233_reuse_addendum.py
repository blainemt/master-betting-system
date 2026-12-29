#!/usr/bin/env python3
"""Exp 249 addendum (IDEA-316): reuse count column for the frozen exp233 forward ledger, written to a SEPARATE file (exp249_forward/exp233_reuse_addendum.jsonl); exp233 files untouched. Append-only; rerun after each exp233 freeze.
  python3 exp233_reuse_addendum.py"""
import os, sys, json, hashlib
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import exp249_reuse_noLG as R   # 12:18 PM PT: switched from exp249_reuse (which did not skip leg_grades rows)
import exp221_forward as F
SRC = os.path.join(H, 'exp233_forward', 'frozen.jsonl'); OUTD = os.path.join(H, 'exp249_forward'); OUT = os.path.join(OUTD, 'exp233_reuse_addendum.jsonl')
def main():
    os.makedirs(OUTD, exist_ok=True); rows = [json.loads(l) for l in open(SRC) if l.strip()] if os.path.exists(SRC) else []; U, info = R.unique_legs(); ru = {(u['ticker'], u['side']): u['reuse'] for u in U}
    done = set()
    if os.path.exists(OUT):
        for l in open(OUT):
            if l.strip(): j = json.loads(l); done.add((j['key'], j['reuse']))
    new = []
    for r in rows:
        k = f"{r['ticker']}|{r['side']}"; n = ru.get((r['ticker'], r['side']), 0)
        if (k, n) in done: continue
        e = dict(key=k, exp233_row_sha256=hashlib.sha256(json.dumps(r, sort_keys=True, default=float).encode()).hexdigest(), legdate=r.get('legdate'), reuse=n, computed_at=F.now_pt()); new.append(e); done.add((k, n))
    with open(OUT, 'a') as fh:
        for e in new: fh.write(json.dumps(e) + '\n')
    print(json.dumps(dict(exp233_rows=len(rows), new_addendum_rows=len(new), tickets=info)))
if __name__ == '__main__': main()
