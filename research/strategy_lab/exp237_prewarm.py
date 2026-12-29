#!/usr/bin/env python3
"""Exp 237 helper (added 9:22 AM PT after the first score run, revised 9:25 AM to shard): exp225 settle() -> exp221 F.settle_public() has a hidden max_get=400 cap per call, so the first score run settled only 394 of 3,611 priced legs and mislabelled the rest as dropped.
This helper calls the SAME public-GET cache function with a high cap, in disjoint shards, to warm the shared results_public_cache.jsonl (append-only, finalized yes/no only); exp237_backfill.py score is then re-run UNCHANGED. Public unauthenticated GETs only.
  python3 exp237_prewarm.py SHARD NSHARDS"""
import os, sys, json
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import exp225_drift_dose as X
F = X.F
sh, ns = int(sys.argv[1]), int(sys.argv[2])
c = json.load(open(os.path.join(H, 'exp237_backfill', 'raw', 'combo_legs.json')))
tk = sorted({l['market_ticker'] for v in c.values() for l in v['legs']}); res, cp = F.results(); need = [t for i, t in enumerate(tk) if t not in res and i % ns == sh]
print('shard', sh, 'leg markets', len(tk), 'to fetch', len(need), flush=True); n = F.settle_public(need, res, cp, max_get=20000); print('shard', sh, 'GETs', n, flush=True)
