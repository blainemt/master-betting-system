#!/usr/bin/env python3
"""Pass 186 repro: D30 duplicate rungs / fill attribution. Reads data/real_kalshi_combos.jsonl read-only."""
import json, itertools
rows=[json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if l.strip()]
F=[r for r in rows if r.get('event')=='combo_fill' and str(r.get('slate_date') or r.get('ts_pt',''))[:10]=='2026-12-30']
def legs(r): return frozenset((l.get('market_ticker') or l.get('ticker'), l.get('side')) for l in r.get('legs') or [] if isinstance(l,dict))
def games(r): return {'-'.join(str(t).split('-')[:2]) for t,_ in legs(r)}
for a,b in itertools.combinations(F,2):
    A,B=legs(a),legs(b)
    if A and B and len(A&B)/len(A|B)>=0.9: print('JACC', a['tag'], b['tag'], round(len(A&B)/len(A|B),3))
seen={}
for r in F:
    fid=tuple(x.get('fill_id') for x in r.get('fills') or [])
    for k in (r.get('order_id'),)+fid:
        if k in seen: print('DUP id', k, seen[k], r['tag'])
        seen.setdefault(k, r['tag'])
    if len(r.get('fills') or [])>1: print('MULTI-FILL row', r['tag'], 'stake', r.get('stake'), 'requested', r.get('requested_stake'))
print('BLOCK placed', sum(r.get('prebet_audit_verdict')=='BLOCK' for r in F), 'of', len(F))
print('games on every ticket', sorted(set.intersection(*[games(r) for r in F])))
# Live check (read-only): GET /trade-api/v2/portfolio/fills?ticker=<market> via scripts/kalshi_readonly_listener (KALSHI_READONLY_*).
