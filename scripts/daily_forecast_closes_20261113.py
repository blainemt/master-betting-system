"""Fill missing forecast closing fields from real paired pregame captures only."""
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from models.pick_tracking import compact_tracking_quotes, close_for
from scripts.daily_settlements_20261105 import retry


def main():
    c=sqlite3.connect('file:'+str(ROOT/'data/master.db')+'?mode=ro',uri=True,timeout=120);c.row_factory=sqlite3.Row
    s=sqlite3.connect('file:'+str(ROOT/'data/snapshots.db')+'?mode=ro',uri=True,timeout=120);s.row_factory=sqlite3.Row
    forecasts=[dict(r) for r in c.execute("SELECT * FROM forecasts WHERE status='graded' AND close_nv IS NULL AND start_utc>='2026-11-11T08:00:00+00:00' AND start_utc<'2026-11-13T08:00:00+00:00'")]
    rows=[dict(r,market='PROP:'+r['market'],selection='over',market_nv=None) for r in forecasts]
    quotes=compact_tracking_quotes(rows,[c.execute('SELECT * FROM quotes WHERE pregame=1'),s.execute('SELECT * FROM line_snapshot')])
    by=defaultdict(list)
    for q in quotes:by[(q['event_id'],q['market'],q.get('player') or '')].append(q)
    updates=[]
    for r in rows:
        close=close_for(r,by[(r['event_id'],r['market'],r.get('player') or '')])
        if close['close_nv'] is not None:updates.append(dict(id=r['id'],**close))
    def write():
        with sqlite3.connect(ROOT/'data/master.db',timeout=120) as target:
            target.executemany("UPDATE forecasts SET close_nv=? WHERE id=? AND close_nv IS NULL AND status='graded'",
                               [(r['close_nv'],r['id']) for r in updates])
    retry(write)
    doc=dict(source='Last paired pregame capture per real book, exact event/player/market/strike; no extrapolation or paid pull',
             eligible_missing=len(rows),filled=len(updates),remaining_missing=len(rows)-len(updates),updates=updates)
    (ROOT/'data/iteration/forecast_closes_2026-11-13.json').write_text(json.dumps(doc,indent=1)+'\n')
    print('forecast captured closes',doc['filled'],'of',doc['eligible_missing'])


if __name__=='__main__':main()
