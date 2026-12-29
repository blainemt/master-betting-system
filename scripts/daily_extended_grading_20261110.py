"""Settle supported extra app prop stats from explicit final evidence only."""
import json
import os
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
os.environ['SCHEDULER']='0'
from scripts.daily_dabble_20261105 import Evidence, SPECS, grade_pick
from scripts.daily_settlements_20261105 import retry


def main():
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True,timeout=120)
    c.row_factory=sqlite3.Row
    rows=[dict(r) for r in c.execute("SELECT p.* FROM pick_log p JOIN events e USING(event_id) WHERE p.result IS NULL AND e.completed=1")]
    real=set()
    for t in c.execute("SELECT legs_ids_json FROM ticket_log WHERE mode IN ('real:hedge','real:kalshi_combo')"):
        real.update(json.loads(t[0] or '[]'))
    evidence=Evidence(True);changes=[];unresolved=[]
    for r in rows:
        market=r['market'].removeprefix('PROP:').removeprefix('player_')
        flags=json.loads(r.get('flags') or '[]')
        if r['id'] in real or any(f in flags for f in ('paper:kalshi_alt','paper:kalshi_alt_parlay','paper:nfl_alt_dist')):
            continue
        if not r['market'].startswith('PROP:') or market not in SPECS.get(r['league'],{}) or r['selection'] not in ('over','under'):
            unresolved.append(dict(id=r['id'],reason='unsupported sport/stat or contract'));continue
        box=evidence.get(r['league'],r['event_id'])
        result=grade_pick(dict(r,market=market,side='more' if r['selection']=='over' else 'less'),box)
        if result['result']=='void' and r['venue']!='Dabble':
            unresolved.append(dict(id=r['id'],reason='DNP requires venue contract settlement'));continue
        if result['result'] in ('win','loss','push','void'):
            changes.append(dict(id=r['id'],event_id=r['event_id'],league=r['league'],player=r['player'],market=r['market'],selection=r['selection'],line=r['line'],**result))
        else:unresolved.append(dict(id=r['id'],reason=result['reason']))
    def write():
        with sqlite3.connect(ROOT/'data/master.db',timeout=120) as target:
            stamp=datetime.now(timezone.utc).isoformat()
            target.executemany('UPDATE pick_log SET result=?,actual=?,graded_at=? WHERE id=? AND result IS NULL',[(r['result'],r['actual'],stamp,r['id']) for r in changes])
    retry(write)
    doc=dict(date='2026-11-10',eligible_pending=len(rows),changes=changes,unresolved=unresolved,
             results=dict(Counter(r['result'] for r in changes)),source='Exact final ESPN box statistics via the strict Dabble grading adapter. No reconstructed zero, model forecast, or real-bet source update.')
    (ROOT/'data/iteration/extended_grading_2026-11-10.json').write_text(json.dumps(doc,indent=2)+'\n')
    print('Extra supported app grades',len(changes),doc['results'],'unresolved reviewed',len(unresolved))


if __name__=='__main__':main()
