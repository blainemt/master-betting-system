"""Independently audit today's auto-promoted calibration against real-line eval games."""
import json,sqlite3,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from models.iterate import promotion_gate
OUT=ROOT/'data/iteration'
def main():
 reg=json.loads((OUT/'registry.json').read_text());old=next(v for v in reg['versions'] if v['version']=='v1');new=next(v for v in reg['versions'] if v['version']==reg['current'])
 c=sqlite3.connect('file:'+str(ROOT/'data/master.db')+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
 rows=[dict(r) for r in c.execute("SELECT p.*,e.start_utc AS event_start_utc FROM pick_log p LEFT JOIN events e USING(event_id) WHERE p.result IN ('win','loss') AND (e.start_utc IS NULL OR p.shown_at<e.start_utc) AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%' ORDER BY p.shown_at,p.id")]
 unique={}
 for r in rows:unique.setdefault((r['shown_at'][:10],r['leg_key']),r)
 rows=list(unique.values());rows.sort(key=lambda r:r['shown_at'])
 events=sorted({(r.get('event_start_utc') or '',r['event_id']) for r in rows});train={e for _,e in events[:int(.75*len(events))]}
 ev=[r for r in rows if r['event_id'] not in train]
 for r in ev:
  shrink=next((float(f.split('=',1)[1]) for f in json.loads(r['flags'] or '[]') if f.startswith('calibration_shrink=')),.85)
  r['raw_fair']=.5+(r['fair_prob']-.5)/shrink if r['fair_prob'] is not None and shrink else r['fair_prob']
 gate=promotion_gate(ev,old,new)
 doc=dict(previous='v1',candidate=new['version'],n=len(rows),eval_n=len(ev),gate=gate,rollback=False)
 if new['version']!='v1' and not gate['pass']:
  reg['current']='v1';doc['rollback']=True
  (OUT/'registry.json').write_text(json.dumps(reg,indent=2)+'\n')
  with (OUT/'CHANGELOG.md').open('a') as f:f.write(f"\n- 2026-11-01: rolled back auto-promoted {new['version']} to v1; independent real-line gate failed: {gate['reason']}. Frozen forecasts unchanged.\n")
 (OUT/'promotion_audit_2026-11-01.json').write_text(json.dumps(doc,indent=2)+'\n');print(json.dumps(doc,indent=2))
if __name__=='__main__':main()
