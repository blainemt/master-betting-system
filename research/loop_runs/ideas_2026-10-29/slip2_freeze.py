"""Freeze Dabble slip 2 (2026-10-29): current Honest % ranking (no research change won OOS), main lines only,
excluding the 14 players already on Blaine's first slip; Kraft 46.5 rec yds skipped (same player as Kraft receptions)."""
import sys, json, pickle
from pathlib import Path
ROOT=Path('/workspace/master-betting'); sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/'scripts'))
import best20 as b, app, daily_top50 as d
FIRST={'Emmitt Finnie','Joel Eriksson Ek','Jonathan Marchessault','Miro Heiskanen','Moritz Seider','Erik Karlsson',"Ryan O'Reilly",'Teuvo Teravainen','Cole Perfetti','Sidney Crosby','Roope Hintz','Cole Caufield','Zach LaVine'}
b.LIMIT=80; b.TAG='list:dabble_slip2'
with app.db() as c:
    data=b.build(c,'2026-10-29')
    rows=[]; per_game={}
    for r in data['rows']:
        if r['player'] in FIRST: continue
        if r['player']=='David Pastrnak' and 'points' in r['market']: continue   # on slip 1
        if r['player']=='Tucker Kraft' and 'reception_yds' in r['market']: continue
        if per_game.get(r['event_id'],0)>=4: continue
        per_game[r['event_id']]=per_game.get(r['event_id'],0)+1
        if r['player']=='David Pastrnak': r['notes']=r.get('notes',[])+['same player as slip-1 Pastrnak Less 1.5 pts (correlated)']
        rows.append(dict(r,rank=len(rows)+1))
        if len(rows)==20: break
    data.update(tag='list:dabble_slip2',rows=rows,rules=dict(data['rules'],slip2='excludes players on slip 1 (Finnie, Eriksson Ek, Pastrnak 1.5 pts, Marchessault, Heiskanen, Seider, Karlsson, OReilly, Teravainen, Perfetti, Crosby, Hintz, Caufield, LaVine); Kraft rec yds skipped (same player)'))
    sid,v,created=d.freeze(c,data); data.update(snapshot_id=sid,version=v,created=created)
(ROOT/'data/lists/dabble_top20_v2_2026-10-29.md').write_text(b.render(data))
(ROOT/'data/lists/dabble_top20_v2_2026-10-29.json').write_text(json.dumps(data,indent=2,default=str)+'\n')
print(sid,v,created,len(rows))
for r in rows: print(r['rank'],r['player'],r['league'],r['selection'],r['line'],b.stat_of(r['market']),round(r['model_prob']*100,1),round(r['honest_prob']*100,1),round(r['market_nv']*100,1),r['game_label'],r['start_pt'],r.get('notes'))
