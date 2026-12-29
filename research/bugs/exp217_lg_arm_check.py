#!/usr/bin/env python3
"""BUG-023 check (Bugs, Dec 9 2026): is the exp217 forward ledger's LG arm still fed only by the Dec 8 leg_grades batch?

Read-only. Reads data/real_kalshi_combos.jsonl once (no recursion) and uses the frozen exp217_lib loaders unchanged.
Reports:
  - leg_grades rows, their graded_at range, and how many unique graded LG legs are dated >= 2026-12-09 (the forward window)
  - TR arm: settled Dec 9+ tracker legs using FT results only (what the frozen ledger sees) vs also using the shared
    results_public_cache.jsonl (what exp221-family scorers see)
Exit code 2 if any LG leg dated >= 2026-12-09 exists (then Strategy Lab should decide on the LG addendum before a look).
"""
import os, sys, json, collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
SL = os.path.join(ROOT, 'research', 'strategy_lab')
START = '2026-12-09'
sys.path.insert(0, SL); sys.dont_write_bytecode = True
import exp217_lib as L  # noqa: E402


def main():
    rows = L.combos()
    lg_rows = [r for r in rows if r.get('row_type') == 'leg_grades']
    ga = sorted(r.get('graded_at') or '' for r in lg_rows)
    lg = L.lg_unique(L.lg_latest(rows))
    fwd = lg[lg.legdate >= START] if len(lg) else lg
    fwd_ask = fwd[fwd.ask.notna()] if len(fwd) else fwd
    tr = L.tracker(START, '2099-12-31')
    # TR with shared public cache added
    ft = {}
    for l in open(os.path.join(L.FT, 'results.jsonl')):
        try:
            t = json.loads(l)
            if t.get('status') == 'finalized' and t.get('result') in ('yes', 'no'):
                ft[t['ticker']] = t['result']
        except Exception:
            pass
    cache = {}
    cp = os.path.join(SL, 'pools', 'results_public_cache.jsonl')
    if os.path.exists(cp):
        for l in open(cp):
            t = json.loads(l)
            if t.get('result') in ('yes', 'no'):
                cache.setdefault(t['ticker'], t['result'])
    last = {}
    for l in open(os.path.join(L.FT, 'log.jsonl')):
        r = json.loads(l)
        if r.get('src') != 'live':
            continue
        d = L.tkdate(r['ticker'])
        if not d or d < START:
            continue
        if r.get('tip') and r.get('logged_at') and r['logged_at'] >= r['tip']:
            continue
        k = (r['ticker'], r['side'])
        if k not in last or r['logged_at'] >= last[k]['logged_at']:
            last[k] = r
    tr_cache = sum(1 for (tk, side), r in last.items() if r.get('ask') is not None and (tk in ft or tk in cache))
    out = dict(leg_grades_rows=len(lg_rows), leg_grades_graded_at_min=ga[0] if ga else None, leg_grades_graded_at_max=ga[-1] if ga else None,
               lg_unique_graded_legs=int(len(lg)), lg_forward_legs_dated_ge_start=int(len(fwd)), lg_forward_legs_with_ask=int(len(fwd_ask)),
               tr_forward_settled_legs_ft_results_only=int(len(tr)), tr_forward_settled_legs_with_public_cache=int(tr_cache),
               tr_forward_pretip_legs=len(last))
    print(json.dumps(out, indent=1))
    return 2 if len(fwd) else 0


if __name__ == '__main__':
    sys.exit(main())
