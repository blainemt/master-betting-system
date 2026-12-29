"""Unique pregame graded contracts from pick_log (earliest pregame sighting per contract). Read-only."""
import sqlite3, json
from datetime import datetime, timezone, timedelta
PT = timezone(timedelta(hours=-7))
DB = '/workspace/master-betting/data/master.db'

def slate(st):
    return datetime.fromisoformat(st).astimezone(PT).date().isoformat()

def load(venue_any=True):
    c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True); c.row_factory = sqlite3.Row
    seen = {}; 
    q = """SELECT p.*, e.start_utc AS est FROM pick_log p JOIN events e USING(event_id)
           WHERE p.result IN ('win','loss') AND p.model_prob IS NOT NULL AND p.shown_at < e.start_utc
           AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%' AND p.selection IN ('over','under')
           ORDER BY p.shown_at, p.id"""
    for r in c.execute(q):
        k = (r['event_id'], r['player'] or '', r['market'], r['selection'], r['line'])
        if k in seen: continue
        mnv = r['market_nv'] if r['market_nv'] is not None else r['fair_prob']
        seen[k] = dict(id=r['id'], league=r['league'], event_id=r['event_id'], player=r['player'], market=r['market'], side=r['selection'],
                       line=r['line'], venue=r['venue'], p=r['model_prob'], m=mnv, y=int(r['result'] == 'win'), actual=r['actual'],
                       slate=slate(r['est']), start=r['est'], shown=r['shown_at'], src=r['ranking_source'], proj=r['projected_stat'],
                       mins_to_tip=(datetime.fromisoformat(r['est']) - datetime.fromisoformat(r['shown_at'])).total_seconds() / 60)
    return list(seen.values())

if __name__ == '__main__':
    rs = load()
    from collections import Counter
    print(len(rs)); print(Counter((r['slate'], r['side']) for r in rs))
    print(Counter((r['league'], r['market']) for r in rs).most_common(20))
