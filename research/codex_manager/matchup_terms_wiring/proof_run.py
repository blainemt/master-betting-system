"""Byte-identical proof harness for the matchup_terms promotion + ctx wiring.
Usage: python3 proof_run.py <before|after> <outdir>
Runs the pick/prediction paths on a READ-ONLY copy-free handle of master.db (mode=ro), with frozen timestamps,
and writes canonical JSON outputs. Any write attempt raises (sqlite readonly)."""
import sys, os, json, sqlite3, hashlib, socket
from datetime import datetime, timezone
ROOT = '/workspace/master-betting'
mode, outdir = sys.argv[1], sys.argv[2]
B = os.path.join(ROOT, 'research/codex_manager/matchup_terms_wiring')
sys.path.insert(0, ROOT); sys.path.insert(1, os.path.join(ROOT, 'scripts'))

# block network
def _no_net(*a, **k): raise RuntimeError('network disabled in proof harness')
socket.socket.connect = _no_net; socket.create_connection = _no_net

import engine
import engine.cal_blend as cb
if mode == 'before':
    src = open(os.path.join(B, 'before/cal_blend.py')).read()
    cb.__dict__.pop('_cache', None)
    exec(compile(src, 'before/cal_blend.py', 'exec'), cb.__dict__)
    cb._cache = {}
else:
    import engine.matchup_terms  # noqa
print('cal_blend loaded from mode', mode, 'has ctx param:', 'ctx' in cb.cal_prob.__code__.co_varnames, file=sys.stderr)

def ro():
    c = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    return c

def canon(o):
    return json.dumps(o, sort_keys=True, indent=1, default=str)

os.makedirs(outdir, exist_ok=True)
results = {}
import unders_list, best20
from models import capture_probabilities as cp

SLATES = [('2026-12-07', '2026-12-07T20:00:00+00:00'), ('2026-12-08', '2026-12-08T22:00:00+00:00')]
for date, now_s in SLATES:
    now = datetime.fromisoformat(now_s)
    c = ro()
    try:
        d = unders_list.build(c, date, now, diagnostic=True)
        results[f'unders_list.build.{date}'] = d
    except Exception as e:
        results[f'unders_list.build.{date}'] = {'ERROR': repr(e)}
    c.close()
    c = ro()
    try:
        d = best20.build(c, date, now, board_check=False)
        results[f'best20.build.{date}'] = d
    except Exception as e:
        results[f'best20.build.{date}'] = {'ERROR': repr(e)}
    c.close()

# capture-time probability freeze on every pregame pick_log row shown Dec 6-8 (pure function, in memory)
c = ro()
rows = [dict(r) for r in c.execute("SELECT p.*, e.home, e.away FROM pick_log p LEFT JOIN events e ON e.event_id=p.event_id WHERE p.shown_at >= '2026-12-06' AND p.shown_at < p.start_utc ORDER BY p.id")]
c.close()
frozen = []
for r in rows:
    now = datetime.fromisoformat(r['shown_at'])
    rr = dict(r); rr.pop('cal_p', None); rr.pop('capture_probabilities', None)  # force recompute through cal_blend
    o = cp.freeze(rr, now)
    frozen.append({k: o.get(k) for k in ('id', 'league', 'event_id', 'player', 'market', 'selection', 'line', 'raw_model_prob', 'market_nv', 'cal_p')})
results['capture_probabilities.freeze.pick_log_dec6_8'] = frozen
print('capture rows', len(frozen), file=sys.stderr)

# direct cal_prob grid over the same rows
grid = []
for r in rows:
    p = r.get('model_prob'); m = r.get('market_nv') if r.get('market_nv') is not None else r.get('fair_prob')
    grid.append([r['id'], cb.cal_prob(p, m, r.get('selection'), r.get('league'))])
results['cal_blend.cal_prob_grid'] = grid


import importlib
dp = importlib.import_module('daily_plan')
dls = importlib.import_module('engine.dabble_less_slips')
for date, now_s in SLATES:
    now = datetime.fromisoformat(now_s)
    try: results[f'daily_plan.list_b.{date}'] = dp.list_b(date, now)
    except Exception as e: results[f'daily_plan.list_b.{date}'] = {'ERROR': repr(e)}
    try: results[f'dabble_less_slips.recommend.{date}'] = dls.recommend(date, now)
    except Exception as e: results[f'dabble_less_slips.recommend.{date}'] = {'ERROR': repr(e)}

for k, v in results.items():
    s = canon(v)
    with open(os.path.join(outdir, k + '.json'), 'w') as f: f.write(s)
    n = len(v.get('rows', [])) if isinstance(v, dict) else len(v)
    print(k, 'rows=', n, 'sha256=', hashlib.sha256(s.encode()).hexdigest(), ('ERROR ' + v['ERROR']) if isinstance(v, dict) and 'ERROR' in v else '')
