"""Exp 226 IDEA-295 forward shadow ledger (spec exp226_FORWARD_SPEC_idea295.md). PAPER, read-only on tracker files. Usage: python3 exp226_idea295_forward.py ledger"""
import json, os, sys, runpy, io, contextlib, datetime, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); LOG = os.path.join(H, 'exp226_idea295_forward_log.jsonl'); LOOK = os.path.join(H, 'exp226_idea295_LOOK_DONE.json')
src = open(os.path.join(H, 'exp226_idea295_drift_dose.py')).read()
src = src.replace("if not ('2026-12-03' <= l['d'] <= '2026-12-08'): continue", "if not (l['d'] >= '2026-12-09'): continue")
src = src[:src.index("P = [r for r in rows")]
g = {'__name__': 'e225fwd', '__file__': os.path.join(H, 'exp226_idea295_drift_dose.py')}
with contextlib.redirect_stdout(io.StringIO()): exec(compile(src, 'e225fwd', 'exec'), g)
P = [r for r in g['rows'] if 0.70 <= r['a'] < 0.99]; summ = g['summ']; slope = g['slope']; boot = g['boot']
arms = dict(FADED=[r for r in P if r['dc'] <= -4], F2=[r for r in P if r['bin'] == 'F2'], FLAT=[r for r in P if r['bin'] == 'FLAT'], STEAMED=[r for r in P if r['dc'] >= 4])
st = dict(ts=datetime.datetime.now().astimezone().isoformat(timespec='seconds'), forward_from='2026-12-09', n_primary=len(P), arms={k: dict(n=len(v), games=len({r['game'] for r in v}), dates=len({r['d'] for r in v}), e_pp=round(100 * float(np.mean([r['e'] for r in v])), 2) if v else None) for k, v in arms.items()})
F = arms['FADED']; trig = len(F) >= 300 and len({r['game'] for r in F}) >= 120 and len({r['d'] for r in F}) >= 14
if trig and not os.path.exists(LOOK):
    st['look'] = dict(FADED=summ(F), FLAT=summ(arms['FLAT']), slope_pp_per_c=round(100 * slope(P), 4), slope_ci_game=[round(100 * c, 4) for c in boot(P, slope, 'game')])
    json.dump(st, open(LOOK, 'w'), indent=1); st['verdict'] = 'LOOK WRITTEN (apply spec PASS rule to exp226_idea295_LOOK_DONE.json)'
else: st['verdict'] = 'LOOK ALREADY DONE' if os.path.exists(LOOK) else 'NO LOOK (trigger: FADED >= 300 legs, >= 120 games, >= 14 dates)'
open(LOG, 'a').write(json.dumps(st) + '\n'); print(json.dumps(st))
