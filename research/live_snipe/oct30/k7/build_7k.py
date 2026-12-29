# Oct 30 ~4:15 PM PT Dabble ~7000x slip. READ-ONLY. Reuses slip3 gates (Dabble line+side on latest capture, injury, ESPN team, hedge list).
import json,math,sys,sqlite3
ROOT='/workspace/master-betting'
src=open(ROOT+'/research/live_snipe/oct30/slip3/build_slip3.py').read().split("pool.sort(")[0]
src=src.replace("if r['league']=='nhl' and r['side']=='under': return False","if r['league']=='nhl' and r['side']=='under': return False\n    if r['league']=='nhl': return False")
exec(src)
from models.harness import norm_name as nn
price={}
for r in c.execute("SELECT event_id,market,player,selection,line,price,fetched_at FROM quotes WHERE book='Dabble' AND fetched_at>'2026-10-30T12'"):
    if r['fetched_at']==lat[r['event_id']] and r['player']: price[(nn(r['player']),r['market'],r['line'],r['selection'])]=r['price']
def tier(p):
    if p is None or abs(p)<=115: return 1.0
    if p<0: return 0.9 if p>=-125 else None   # -116..-125 shield tier 0.9x; deeper shields skipped
    return 1.1 if p<=135 else (1.2 if p<260 else 1.5)
HEDGE={('Jamal Murray','threes','under'),('Bam Adebayo','threes','under'),('Bam Adebayo','assists','under'),('Darius Garland','threes','under'),
 ('Jalen Brunson','assists','under'),('Aaron Gordon','assists','under'),('Kevin Durant','assists','under'),('Mikal Bridges','assists','under'),
 ('Michael Porter Jr.','assists','under'),('Aaron Gordon','threes','under'),('Devin Booker','threes','under'),('Davion Mitchell','threes','under'),('LaMelo Ball','threes','under'),('Josh Hart','threes','under'),('Kevin Durant','threes','under'),('Bam Adebayo','threes','under'),('Tyrese Maxey','assists','under'),('Jaden McDaniels','assists','under'),('Christian Braun','rebounds','under')}
for r in pool:
    r['price']=price.get((nn(r['player']),r['market'],r['line'],r['selection'])); r['mult']=tier(r['price'])
P=[r for r in pool if r['mult'] and (r['player'],r['stat'],r['side']) not in HEDGE]
P.sort(key=lambda r:-r['calibrated'])
json.dump([dict(player=r['player'],team=r['team'],game=r['game'],start=r['start_pt'],side=r['side'],line=r['line'],stat=r['stat'],cal=r['calibrated'],price=r['price'],mult=r['mult'],event=r['event_id'],nv=r.get('book_no_vig')) for r in P],open(ROOT+'/research/live_snipe/oct30/k7/pool.json','w'),indent=1)
import collections; print(len(P),collections.Counter(r['mult'] for r in P))
for r in [x for x in P if x['mult']<1][:25]: print(r['game'],r['start_pt'],r['player'],r['team'],r['side'],r['line'],r['stat'],'%.1f'%(r['calibrated']*100),r['price'],r['mult'],'nv',r.get('book_no_vig'))
