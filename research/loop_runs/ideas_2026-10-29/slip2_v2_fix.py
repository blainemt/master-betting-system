"""Slip 2 correction (2026-10-29): live Dabble board showed 4 slip-2 picks unplayable
(Zion ast off board; Rantanen pts 0.5, Watson rec yds 72.5, S. Williams rec yds 27.5 at different lines).
Keep the other 16 (re-verified on a fresh board), add the next-best ON-board picks excluding slip-1 and slip-2 players."""
import sys, json
from pathlib import Path
ROOT=Path('/workspace/master-betting'); sys.path.insert(0,str(ROOT)); sys.path.insert(0,str(ROOT/'scripts'))
import best20 as b, app, daily_top50 as d
from feeds import dabble_board as dbd
DRY='--freeze' not in sys.argv
board=dbd.fetch(); dbd.save(board); ix=dbd.index(board)
old=json.loads((ROOT/'data/lists/dabble_top20_v2_2026-10-29.json').read_text())
SLIP1=json.loads((ROOT/'data/lists/best20_2026-10-29.json').read_text())['rows']
FIRST={'Emmitt Finnie','Joel Eriksson Ek','Jonathan Marchessault','Miro Heiskanen','Moritz Seider','Erik Karlsson',"Ryan O'Reilly",'Teuvo Teravainen','Cole Perfetti','Sidney Crosby','Roope Hintz','Cole Caufield','Zach LaVine','David Pastrnak'}
REPLACED={'Zion Williamson','Mikko Rantanen','Christian Watson','Savion Williams'}
keep=[r for r in old['rows'] if r['player'] not in REPLACED]
print('board',board['fetched_at'],len(board['rows']),board['errors'])
for r in keep:
    st,why=dbd.check(r,board,ix)
    if st!='on': print('NEWLY OFF:',r['player'],r['market'],r['line'],st,why)
keep=[r for r in keep if dbd.check(r,board,ix)[0]=='on']
used={r['player'] for r in keep}|FIRST
b.LIMIT=200
with app.db() as c:
    data=b.build(c,'2026-10-29',board=board)
# recompute candidates for replaced players at Dabble's line, if the pool has them
for r in data['rows']:
    if r['player'] in REPLACED: print('pool has replaced player:',r['player'],r['market'],r['line'],round(r['honest_prob']*100,1))
per_game={}
for r in keep: per_game[r['event_id']]=per_game.get(r['event_id'],0)+1
adds=[]
for r in data['rows']:
    if len(adds)==20-len(keep): break
    if r['player'] in used or per_game.get(r['event_id'],0)>=4: continue
    if r['player'] in REPLACED and r['player'] in {x['player'] for x in adds}: continue
    used.add(r['player']); per_game[r['event_id']]=per_game.get(r['event_id'],0)+1
    adds.append(dict(r,notes=r.get('notes',[])+['replacement (slip-2 fix: live board)']))
fresh={(r['player'],r['market'],r['line']):r for r in data['rows']}
rows=[]
for r in keep:
    f=fresh.get((r['player'],r['market'],r['line']))
    rows.append(dict(f or r, notes=(f or r).get('notes',[])+(['same player as slip-1 Pastrnak Less 1.5 pts (correlated)'] if r['player']=='David Pastrnak' else [])))
rows+=adds
rows.sort(key=lambda r:r['honest_prob'],reverse=True)
rows=[dict(r,rank=i+1) for i,r in enumerate(rows)]
for r in adds: print('ADD',r['player'],r['selection'],r['line'],b.stat_of(r['market']),round(r['model_prob']*100,1),round(r['honest_prob']*100,1),round(r['market_nv']*100,1),r['game_label'],r['start_pt'],r['dabble_board']['status'])
why='v1 (snapshot 408) superseded 2026-10-29 ~1:00 PM PT: live Dabble board (api.dabble.com) showed Zion ast off board; Rantanen pts 0.5, Watson rec yds 72.5, S. Williams rec yds 27.5 at different lines. 16 kept (re-verified on board), 4 replaced with next-best on-board picks excluding slip-1 and slip-2 players.'
data.update(tag='list:dabble_slip2',rows=rows,excluded=dict(data['excluded'],replaced=sorted(REPLACED)),rules=dict(data['rules'],slip2='excludes slip-1 players; corrected for live board',correction=why))
if DRY: sys.exit()
with app.db() as c:
    n=c.execute("UPDATE list_snapshots SET tag='superseded:list:dabble_slip2' WHERE id=408 AND tag='list:dabble_slip2' AND version=1").rowcount
    print('retagged',n)
    sid,v,created=d.freeze(c,data); data.update(snapshot_id=sid,version=v,created=created)
(ROOT/'data/lists/dabble_top20_v2_2026-10-29.md').write_text(b.render(data)+'\n> '+why+'\n')
(ROOT/'data/lists/dabble_top20_v2_2026-10-29.json').write_text(json.dumps(data,indent=2,default=str)+'\n')
print(sid,v,created,len(rows))
for r in rows: print(r['rank'],r['player'],r['selection'],r['line'],b.stat_of(r['market']),round(r['model_prob']*100,1),round(r['honest_prob']*100,1),r['game_label'])
