"""Direct proof for engine.dabble_less_slips.pool (recommend() fails on a pre-existing ROOT bug: parents[3] -> '/')."""
import sys, os, json, sqlite3, hashlib
from datetime import datetime
CODE = os.path.abspath(sys.argv[1]); out = sys.argv[2]
sys.path.insert(0, CODE); sys.path.insert(1, os.path.join(CODE, 'scripts'))
from engine import dabble_less_slips as dls, cal_blend as cb
print('code', CODE, 'ctx param', 'ctx' in cb.cal_prob.__code__.co_varnames, file=sys.stderr)
c = sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro', uri=True); c.row_factory = sqlite3.Row
res = {}
for date, now_s in (('2026-12-07', '2026-12-07T20:00:00+00:00'), ('2026-12-08', '2026-12-08T22:00:00+00:00')):
    rows = [dict(r) for r in c.execute("""SELECT p.*, e.start_utc AS event_start FROM pick_log p JOIN events e USING(event_id)
        WHERE p.selection='under' AND p.model_prob IS NOT NULL AND p.shown_at < p.start_utc AND date(p.start_utc) BETWEEN date(?, '-1 day') AND date(?, '+1 day')""", (date, date))]
    quals = {(r['league'], r['market']) for r in rows}
    pool, excl = dls.pool(rows, quals, datetime.fromisoformat(now_s))
    s = json.dumps(dict(pool=pool, excluded=excl), sort_keys=True, indent=1, default=str)
    open(f'{out}/dabble_less_slips.pool.{date}.json', 'w').write(s)
    print(f'dabble_less_slips.pool.{date} input_rows={len(rows)} pool={len(pool)} sha256={hashlib.sha256(s.encode()).hexdigest()}')
