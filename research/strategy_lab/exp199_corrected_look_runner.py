"""Exp 199 look runner: frozen scorer unchanged except outcomes() containment fix (see exp199_ADDENDUM_1_outcomes_fix.md). Paper only, read-only."""
import os, sys, json, collections, importlib.util
H = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('frozen199', os.path.join(H, 'exp199_pair_scorer.py')); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
def outcomes_fixed(F):
    legs = set()
    for p in F['pairs']:
        for k in ('total', 'spread'): legs.add((p[k]['ticker'], p[k]['side']))
    tags = {t['tag']: t['mve'] for t in F['tickets']}; carry = collections.defaultdict(set)   # leg -> mve set carrying it
    reg = {}; chalk = {}
    rows = [json.loads(l) for l in open(os.path.join(m.ROOT, 'data', 'real_kalshi_combos.jsonl')) if l.strip()]
    for r in rows:
        if r.get('event') == 'accept_fill' and r.get('tag') in tags:
            for l in r['legs']:
                k = (l['ticker'], str(l['side']).lower())
                if k in legs: carry[k].add(tags[r['tag']])
    for r in rows:
        if r.get('event') == 'missed_legs_final_regrade' and r.get('ticker') in tags.values() and str(r.get('graded_complete')) == 'True' and str(r.get('n_unfinalized')) in ('0', '0.0'):
            miss = {(x['ticker'], str(x['side']).lower()) for x in m._lst(r.get('missed_legs_final'))}; void = {(x['ticker'], str(x['side']).lower()) for x in m._lst(r.get('voided_legs'))}
            reg[r['ticker']] = (miss, void)
    cp = os.path.join(H, 'chalk_capture', 'data', 'settled.jsonl')
    if os.path.exists(cp):
        for l in open(cp):
            if l.strip():
                r = json.loads(l)
                if r.get('status') == 'finalized': chalk[r['ticker']] = r.get('result')
    out = {}
    for k in sorted(legs):
        cands = []; vals = {}
        for mv in carry.get(k, ()):
            if mv in reg: vals[mv] = 'void' if k in reg[mv][1] else (0 if k in reg[mv][0] else 1)
        if vals:
            s = set(vals.values()); cands.append(('regrade', list(s)[0] if len(s) == 1 else 'CONFLICT'))
        if k[0] in chalk:
            res = chalk[k[0]]; cands.append(('chalk', (1 if res == k[1] else 0) if res in ('yes', 'no') else 'void'))
        ys = {c[1] for c in cands}
        if not cands: out[k] = (None, 'none', 'unsettled')
        elif 'CONFLICT' in ys or len(ys) > 1: out[k] = (None, '+'.join(c[0] for c in cands), 'CONFLICT between sources')
        else: out[k] = (list(ys)[0], cands[0][0], 'ok')
    return out
if __name__ == '__main__':
    F = m.load_frozen(); oc = outcomes_fixed(F)
    for k, v in oc.items(): print(k, v)
    bad = [k for k, v in oc.items() if v[0] is None]
    if bad: print('REFUSING: unresolved/conflict legs', bad); sys.exit(3)
    m.outcomes = lambda F2: oc
    m.main(False)
