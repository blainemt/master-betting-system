"""Byte-identical proof harness v2. Usage: python3 proof_run2.py <code_root> <outdir>
<code_root> is either the live repo (wired) or a git worktree checked out at HEAD (before).
All data is read from the live repo's master.db through a mode=ro sqlite handle; network is disabled."""
import sys, os, json, sqlite3, hashlib, socket
from datetime import datetime
CODE = os.path.abspath(sys.argv[1]); outdir = sys.argv[2]
DATA_DB = '/workspace/master-betting/data/master.db'
sys.path.insert(0, CODE); sys.path.insert(1, os.path.join(CODE, 'scripts'))

def _no_net(*a, **k): raise RuntimeError('network disabled in proof harness')
socket.socket.connect = _no_net; socket.create_connection = _no_net

import engine.cal_blend as cb
print('code root', CODE, '| cal_blend file', cb.__file__, '| ctx param:', 'ctx' in cb.cal_prob.__code__.co_varnames,
      '| matchup_terms present:', os.path.exists(os.path.join(CODE, 'engine/matchup_terms.py')), file=sys.stderr)

def ro():
    c = sqlite3.connect(f'file:{DATA_DB}?mode=ro', uri=True); c.row_factory = sqlite3.Row; return c

def canon(o): return json.dumps(o, sort_keys=True, indent=1, default=str)
os.makedirs(outdir, exist_ok=True)
results = {}
import unders_list, best20, daily_plan
from models import capture_probabilities as cp
from engine import dabble_less_slips as dls

SLATES = [('2026-12-07', '2026-12-07T20:00:00+00:00'), ('2026-12-08', '2026-12-08T22:00:00+00:00')]
for date, now_s in SLATES:
    now = datetime.fromisoformat(now_s)
    for name, fn in (('unders_list.build', lambda c: unders_list.build(c, date, now, diagnostic=True)),
                     ('best20.build', lambda c: best20.build(c, date, now, board_check=False))):
        c = ro()
        try: results[f'{name}.{date}'] = fn(c)
        except Exception as e: results[f'{name}.{date}'] = {'ERROR': repr(e)}
        c.close()
    for name, fn in (('daily_plan.list_b', lambda: daily_plan.list_b(date, now)),
                     ('dabble_less_slips.recommend', lambda: dls.recommend(date, now))):
        try: results[f'{name}.{date}'] = fn()
        except Exception as e: results[f'{name}.{date}'] = {'ERROR': repr(e)}

c = ro()
rows = [dict(r) for r in c.execute("SELECT p.*, e.home, e.away FROM pick_log p LEFT JOIN events e ON e.event_id=p.event_id WHERE p.shown_at >= '2026-12-06' AND p.shown_at < p.start_utc ORDER BY p.id")]
c.close()
frozen = []
for r in rows:
    rr = dict(r); rr.pop('cal_p', None); rr.pop('capture_probabilities', None)  # force recompute through cal_blend
    o = cp.freeze(rr, datetime.fromisoformat(r['shown_at']))
    frozen.append({k: o.get(k) for k in ('id', 'league', 'event_id', 'player', 'market', 'selection', 'line', 'raw_model_prob', 'market_nv', 'cal_p', 'capture_probabilities')})
results['capture_probabilities.freeze.pick_log_dec6_8'] = frozen
results['cal_blend.cal_prob_grid'] = [[r['id'], cb.cal_prob(r.get('model_prob'), r.get('market_nv') if r.get('market_nv') is not None else r.get('fair_prob'), r.get('selection'), r.get('league'))] for r in rows]

summary = {}
for k, v in results.items():
    s = canon(v)
    with open(os.path.join(outdir, k + '.json'), 'w') as f: f.write(s)
    n = len(v.get('rows', [])) if isinstance(v, dict) and 'rows' in v else (len(v) if isinstance(v, list) else None)
    summary[k] = dict(n=n, sha256=hashlib.sha256(s.encode()).hexdigest(), error=v.get('ERROR') if isinstance(v, dict) else None)
    print(k, 'n=', n, 'sha256=', summary[k]['sha256'], summary[k]['error'] or '')
json.dump(summary, open(os.path.join(outdir, '_summary.json'), 'w'), indent=1)
