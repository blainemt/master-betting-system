#!/usr/bin/env python3
"""Dry run: Nov 29 NFL slate (latest slate with full inputs) before/after the unified haircut.
Read-only. Run from the sandbox (or repo root once applied):  python3 dry_run.py > DRYRUN.md"""
import json, os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get('NFL_DRY_ROOT') or os.path.join(HERE, 'sandbox')
sys.path.insert(0, ROOT)
from scripts import nfl_pool
from engine.alt_ladder import fee
SL = '/workspace/master-betting/research/live_snipe/nov29_live500x'
mk = json.load(open(f'{SL}/mkts.json')); pred = json.load(open('/workspace/master-betting/data/predictions/nfl_2026-11-29_v4.json'))
games = json.load(open('/workspace/master-betting/data/predictions/games_2026-11-29.json'))['games']
before = {r['t']: r for r in nfl_pool.build_pool(mk, pred, games, h=0.0)}
after = {r['t']: r for r in nfl_pool.build_pool(mk, pred, games, h=0.02)}
assert set(before) == set(after)
legacy_ok = lambda r: 0.5 <= r['ask'] <= 0.93 and r['model_p'] >= 0.6
print('# Dry run: unified NFL served-p haircut on the Nov 29 NFL slate (before = h 0, after = h 0.02)\n')
print(f'Inputs: research/live_snipe/nov29_live500x/mkts.json (Kalshi asks snapshot), data/predictions/nfl_2026-11-29_v4.json, games_2026-11-29.json. {len(before)} YES legs priced by scripts/nfl_pool.py (yards+passing via forecast quantiles, receptions via PMF, ML via games file). Latest NFL slate with full inputs; there is no Dec 6 forecast file yet.\n')
print('## 1. Pool: how many legs clear each model-p floor\n')
print('| floor | before | after | dropped |\n|---:|---:|---:|---:|')
for f in (.70, .75, .80, .85):
    b = sum(r['model_p_exact'] >= f for r in before.values()); a = sum(r['model_p_exact'] >= f for r in after.values())
    print(f'| {f:.2f} | {b} | {a} | {b-a} |')
print('\n## 2. Pool: legs where model p beats ask + fee (the builder EV rule)\n')
ev = lambda d: {t for t, r in d.items() if r['model_p_exact'] > r['ask'] + fee(r['ask'])}
eb, ea = ev(before), ev(after)
print(f'before {len(eb)} legs, after {len(ea)} legs, dropped {len(eb-ea)}, added 0. (Also with p>=.80: before {sum(before[t]["model_p_exact"]>=.8 for t in eb)}, after {sum(after[t]["model_p_exact"]>=.8 for t in ea)}.)\n')
print('## 3. Legacy pick rule (nov29_live500x/build.py: 0.5<=ask<=0.93, p>=.60, rank by p-ask, top 70)\n')
def top(d):
    c = [r for r in d.values() if legacy_ok(r) and r['ser'] in ('KXNFLRECYDS', 'KXNFLRSHYDS', 'KXNFLPASSYDS', 'KXNFLGAME')]
    c.sort(key=lambda r: -(r['model_p'] - r['ask'])); return c[:70]
tb, ta = top(before), top(after)
sb, sa = [r['t'] for r in tb], [r['t'] for r in ta]
print(f'eligible before {sum(legacy_ok(r) for r in before.values())}, after {sum(legacy_ok(r) for r in after.values())}; top-70 set changes: out {len(set(sb)-set(sa))}, in {len(set(sa)-set(sb))}; rank order of the common legs unchanged: {[t for t in sb if t in sa]==[t for t in sa if t in sb]}\n')
for t in sorted(set(sb) ^ set(sa)):
    r = before[t]; print(f'- {"OUT" if t in sb else "IN "} {r["player"]} {r["ser"][4:]} {r["line"]} ask {r["ask"]} p {before[t]["model_p"]} -> {after[t]["model_p"]}')
print('\n## 4. The 13-leg Nov 29 live ticket (FHQDTPEJR), recomputed\n')
L = json.load(open('/workspace/master-betting/data/real_bets/kalshi_nov29_live500x_13leg_FHQDTPEJR.json'))['legs']
print('| leg | line | ask | p before | p after | clears .80 before/after | beats ask+fee before/after |\n|---|---:|---:|---:|---:|:--:|:--:|')
jb = ja = 1.0; n80b = n80a = nevb = neva = 0
for l in L:
    b, a = before.get(l['ticker']), after.get(l['ticker'])
    if not b: print(f'| {l["leg"]} | {l["line"]} | {l["live_ask"]} | (not priced here) | | | |'); continue
    jb *= b['model_p_exact']; ja *= a['model_p_exact']
    c80 = (b['model_p_exact'] >= .8, a['model_p_exact'] >= .8); cev = (b['t'] in eb, a['t'] in ea)
    n80b += c80[0]; n80a += c80[1]; nevb += cev[0]; neva += cev[1]
    print(f'| {l["leg"]} | {l["line"]} | {l["live_ask"]} | {b["model_p_exact"]:.3f} | {a["model_p_exact"]:.3f} | {"Y" if c80[0] else "n"}/{"Y" if c80[1] else "n"} | {"Y" if cev[0] else "n"}/{"Y" if cev[1] else "n"} |')
print(f'\nJoint model p (product, independence): before {jb:.4f}, after {ja:.4f} (x{ja/jb:.3f}). Legs >=.80: {n80b} -> {n80a}. Legs beating ask+fee: {nevb} -> {neva}. Ticket legs priced by the pool: {sum(1 for l in L if l["ticker"] in before)}/{len(L)}.')
print('\n## 5. Informational: p capped at ask (Blindspots rule), NOT applied\n')
cb = [r['model_p_exact'] - r['ask'] for r in before.values() if r['model_p_exact'] > r['ask']]
ca = [r['model_p_exact'] - r['ask'] for r in after.values() if r['model_p_exact'] > r['ask']]
print(f'Legs with p above ask: before {len(cb)}, after {len(ca)} of {len(after)}; mean claimed edge on those legs {sum(cb)/len(cb):+.3f} -> {sum(ca)/len(ca):+.3f}. Under min(p, ask) every leg would claim zero edge; the flat 2pp cut leaves most of the claimed edge in place.')
