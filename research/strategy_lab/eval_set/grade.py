#!/usr/bin/env python3
"""CoS-024 standalone binary grader for the eval set. Standard library only; imports no model or builder code.
Usage: python3 grade.py DECISIONS.json [--cases cases.json] [--outcomes outcomes.json] [--json]
DECISIONS.json: {"E01": "keep", "E02": "drop", ...}  (every case_id of cases.json must be present; values keep|drop).
Scoring per case: correct keep = leg hit and kept; correct drop = leg missed and dropped.
Reports: kept-leg hit rate, misses dropped / total misses, hits wrongly dropped, correct cases, PASS/FAIL line.
PASS = kept >= 60% of the hits AND kept-leg hit rate > keep-all baseline hit rate AND misses dropped >= misses dropped by no-gap8.
Baselines are computed here from the case features (keep-all; no-gap8 = drop when gap8 true; not from any outcome-fitted rule)."""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
def load(p): return json.load(open(p))
def score(dec, cases, out):
    ids = [c['case_id'] for c in cases]
    miss = [i for i in ids if out[i] == 'miss']; hit = [i for i in ids if out[i] == 'hit']
    kept = [i for i in ids if dec[i] == 'keep']
    kept_hits = sum(out[i] == 'hit' for i in kept)
    md = sum(dec[i] == 'drop' for i in miss); hd = sum(dec[i] == 'drop' for i in hit)
    correct = sum((dec[i] == 'keep') == (out[i] == 'hit') for i in ids)
    return dict(n_cases=len(ids), n_hits=len(hit), n_misses=len(miss), kept=len(kept), kept_hits=kept_hits, kept_leg_hit_rate=(kept_hits / len(kept)) if kept else None,
                misses_dropped=md, total_misses=len(miss), hits_wrongly_dropped=hd, total_hits=len(hit), hits_kept=len(hit) - hd, correct_cases=correct)
def verdict(s, base_all, base_nogap8):
    c1 = s['hits_kept'] >= 0.6 * s['total_hits']
    c2 = s['kept_leg_hit_rate'] is not None and s['kept_leg_hit_rate'] > base_all['kept_leg_hit_rate']
    c3 = s['misses_dropped'] >= base_nogap8['misses_dropped']
    return dict(keep_60pct_of_hits=c1, kept_hit_rate_above_keep_all=c2, misses_dropped_ge_no_gap8=c3, PASS=bool(c1 and c2 and c3))
def main():
    a = sys.argv[1:]; js = '--json' in a; a = [x for x in a if x != '--json']
    cases_p = HERE / 'cases.json'; out_p = HERE / 'outcomes.json'; dec_p = None; i = 0
    while i < len(a):
        if a[i] == '--cases': cases_p = Path(a[i + 1]); i += 2
        elif a[i] == '--outcomes': out_p = Path(a[i + 1]); i += 2
        else: dec_p = Path(a[i]); i += 1
    if dec_p is None: print(__doc__); sys.exit(2)
    cases = load(cases_p)['cases']; out = load(out_p)['outcomes']; dec = load(dec_p)
    if isinstance(dec, dict) and 'decisions' in dec: dec = dec['decisions']
    ids = [c['case_id'] for c in cases]
    missing = [i for i in ids if i not in dec]; bad = [i for i in ids if i in dec and dec[i] not in ('keep', 'drop')]
    if missing or bad: print(json.dumps(dict(error='decisions incomplete or invalid', missing=missing, invalid=bad))); sys.exit(3)
    s = score(dec, cases, out)
    b_all = score({i: 'keep' for i in ids}, cases, out)
    b_ng = score({c['case_id']: ('drop' if c['gap8'] else 'keep') for c in cases}, cases, out)
    v = verdict(s, b_all, b_ng)
    res = dict(decisions_file=str(dec_p), score=s, baseline_keep_all=dict(kept_leg_hit_rate=b_all['kept_leg_hit_rate']), baseline_no_gap8=dict(misses_dropped=b_ng['misses_dropped']), verdict=v)
    if js: print(json.dumps(res, indent=1)); return
    f = lambda x: 'n/a' if x is None else f'{x:.4f}'
    print(f"cases {s['n_cases']} (hits {s['n_hits']}, misses {s['n_misses']}); kept {s['kept']}")
    print(f"kept-leg hit rate: {f(s['kept_leg_hit_rate'])}   (keep-all baseline {f(b_all['kept_leg_hit_rate'])})")
    print(f"misses dropped: {s['misses_dropped']} of {s['total_misses']}   (no-gap8 baseline {b_ng['misses_dropped']})")
    print(f"hits wrongly dropped: {s['hits_wrongly_dropped']} of {s['total_hits']}")
    print(f"correct cases: {s['correct_cases']} of {s['n_cases']}")
    print(f"{'PASS' if v['PASS'] else 'FAIL'}: keep>=60% of hits {'ok' if v['keep_60pct_of_hits'] else 'no'}; kept hit rate > keep-all {'ok' if v['kept_hit_rate_above_keep_all'] else 'no'}; misses dropped >= no-gap8 {'ok' if v['misses_dropped_ge_no_gap8'] else 'no'}")
if __name__ == '__main__': main()
