"""Audit any daily/scheduler promotion against the preloop incumbent and real lines."""
import json
import sqlite3
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from models.iterate import promotion_gate
OUT=ROOT/'data/iteration'


def main():
    before=json.loads(Path('/workspace/backups/master-betting/daily-20261103/registry.json').read_text())
    registry=json.loads((OUT/'registry.json').read_text())
    old=next(v for v in before['versions'] if v['version']==before['current'])
    new=next(v for v in registry['versions'] if v['version']==registry['current'])
    latest=json.loads((OUT/'latest.json').read_text())
    doc=dict(previous=old['version'],candidate=new['version'],rollback=False,
             iteration_status=latest['status'],gate=None)
    if new['version']!=old['version']:
        c=sqlite3.connect('file:'+str(ROOT/'data/master.db')+'?mode=ro',uri=True,timeout=120)
        c.row_factory=sqlite3.Row
        rows=[dict(r) for r in c.execute("SELECT p.*,e.start_utc AS event_start_utc FROM pick_log p LEFT JOIN events e USING(event_id) WHERE p.result IN ('win','loss') AND (e.start_utc IS NULL OR p.shown_at<e.start_utc) AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%' ORDER BY p.shown_at,p.id")]
        unique={}
        for r in rows:unique.setdefault((r['shown_at'][:10],r['leg_key']),r)
        rows=list(unique.values());rows.sort(key=lambda r:r['shown_at'])
        events=sorted({(r.get('event_start_utc') or '',r['event_id']) for r in rows})
        train={e for _,e in events[:int(.75*len(events))]}
        ev=[r for r in rows if r['event_id'] not in train]
        for r in ev:
            shrink=next((float(f.split('=',1)[1]) for f in json.loads(r['flags'] or '[]') if f.startswith('calibration_shrink=')),.85)
            r['raw_fair']=.5+(r['fair_prob']-.5)/shrink if r['fair_prob'] is not None and shrink else r['fair_prob']
        doc['gate']=promotion_gate(ev,old,new)
        if not doc['gate']['pass']:
            registry['current']=old['version'];doc['rollback']=True
            (OUT/'registry.json').write_text(json.dumps(registry,indent=2)+'\n')
            with (OUT/'CHANGELOG.md').open('a') as f:f.write(f"\n- 2026-11-03: rolled back {new['version']} to preloop incumbent {old['version']}; real-line game-clustered gate failed: {doc['gate']['reason']}. Frozen forecasts unchanged.\n")
    else:
        doc['reason']='No version changed; iterate rejected candidate at the game-clustered significance gate.'
    (OUT/'promotion_audit_2026-11-03.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(json.dumps(doc,indent=2))


if __name__=='__main__':main()
