"""Read-only diagnostic build of the daily lists. Never freezes, never writes master.db/snapshots.db.
Usage: diag_build_ro.py <date> [now_iso_utc]   -> prints per-list row counts, exclusions, registry rejections
Opens master.db with mode=ro; app.db is monkeypatched so nothing in the builders can write."""
import os, sys, json, sqlite3, pathlib
os.environ['SCHEDULER'] = '0'
root = pathlib.Path(__file__).resolve().parents[3]
os.chdir(root); sys.path.insert(0, str(root))
import app
def ro():
    c = sqlite3.connect(f'file:{root}/data/master.db?mode=ro', uri=True, timeout=30, factory=app.AppConnection)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA query_only=1')
    return c
app.db = ro
from datetime import datetime, timezone
import daily_top50 as d, top_lists as t, alt50, unders_list
date = sys.argv[1]
now = datetime.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else None
out = {}
with ro() as c:
    for sport in t.SPORTS:
        for kind in t.LISTS:
            x = t.build(c, date, sport, kind, now=now)
            out[f'{kind}:{sport}'] = dict(rows=len(x['rows']), market_only=len(x.get('market_only') or []), considered=x['considered'],
                excluded=x['excluded'], readiness=x['readiness'], empty_reason=x['empty_reason'],
                registry_rejected=len(x.get('registry_rejected') or []),
                rr_sample=[{k: r.get(k) for k in ('reason', 'player', 'market', 'rejection', 'route', 'registry_reason') if k in r} for r in (x.get('registry_rejected') or [])[:3]])
    x = unders_list.build(c, date, now=now)
    out['unders'] = dict(rows=len(x['rows']), readiness=x['readiness'], empty_reason=x['empty_reason'])
    x = alt50.build(c, date, now=now, sport='all', fetch=lambda tk: {})
    out['alt50_pool'] = dict(considered=x['considered'])
print(json.dumps(out, indent=1, default=str))
