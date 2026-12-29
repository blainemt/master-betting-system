import csv,datetime,hashlib,json,math,time,urllib.request
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
src=P.parent/'round_30'/'nhl_team_games.csv'
with src.open(newline='') as f: rows=list(csv.DictReader(f))
by={}
for x in rows:
 y=int(x['season']); gid=x['gid']
 if 2021<=y<=2025 and len(gid)==10 and gid.startswith(str(y)+'02'):
  by.setdefault((y,gid),[]).append(x)
seasons={y:[] for y in range(2021,2026)}
for (y,gid),g in by.items():
 away=[x for x in g if x['side']=='away'];home=[x for x in g if x['side']=='home']
 if len(away)!=1 or len(home)!=1 or len(g)!=2:continue
 a,h=away[0],home[0]
 if not a['game_date'] or not a['team'] or not h['team'] or not a['sog'].isdigit() or a['game_date']!=h['game_date']:continue
 seasons[y].append((a['game_date'],gid,a,h))
selected=[]
for y,gg in seasons.items():
 gg.sort(key=lambda a:(a[0],a[1]))
 if len(gg)<20:continue
 for i in range(20):selected.append((y,)+gg[math.floor(i*(len(gg)-1)/19)])
assert len({x[2] for x in selected})==len(selected)
(P/'selected_ids.json').write_text(json.dumps([{'season':y,'date':d,'gid':gid} for y,d,gid,a,h in selected],indent=2)+'\n')
records=[]
for y,d,gid,a,h in selected:
 rec={'season':y,'date':d,'gid':gid,'source_away_sog':int(a['sog']),'source_away_team':a['team'],'source_home_team':h['team']}
 try:
  req=urllib.request.Request(f'https://api-web.nhle.com/v1/gamecenter/{gid}/play-by-play',headers={'User-Agent':'offfeed-paper-research/1.0'})
  with urllib.request.urlopen(req,timeout=8) as response: raw=response.read()
  rec['receipt_sha256']=hashlib.sha256(raw).hexdigest(); rec['received_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
  z=json.loads(raw)
  assert str(z['id'])==gid and z['gameType']==2 and z['season']==int(f'{y}{y+1}') and z['gameDate']==d and z['gameState'] in ('FINAL','OFF'), 'game identity or state'
  assert z['awayTeam']['abbrev']==a['team'] and z['homeTeam']['abbrev']==h['team'], 'team identity'
  val=z['awayTeam']['sog']; assert isinstance(val,int) and not isinstance(val,bool) and val>=0, 'invalid official SOG'
  rec['official_away_sog']=val;rec['difference']=int(a['sog'])-val;rec['status']='accepted'
 except Exception as e:
  rec['status']='excluded';rec['reason']=type(e).__name__+': '+str(e)[:180]
 records.append(rec);time.sleep(.06)
(P/'audit_receipts.json').write_text(json.dumps(records,indent=2)+'\n')
rng=np.random.default_rng(670067);results=[]
for y in seasons:
 rr=[r for r in records if r['season']==y]; ok=[r for r in rr if r['status']=='accepted']; x=np.array([r['difference'] for r in ok],dtype=float)
 z={'season':y,'requested':len(rr),'accepted':len(ok),'excluded':len(rr)-len(ok),'p_for_correction':1.}
 if len(x):
  z.update(mean_difference=float(x.mean()),mean_absolute_error=float(abs(x).mean()),exact_match_fraction=float((x==0).mean()),official_mean=float(np.mean([r['official_away_sog'] for r in ok])),source_mean=float(np.mean([r['source_away_sog'] for r in ok])))
 if len(x)>=10:
  b=x[rng.integers(0,len(x),size=(10000,len(x)))].mean(axis=1);m=x.mean()
  z['ci95']=[float(t) for t in np.quantile(b,[.025,.975])]
  z['p_two_sided']=float((1+np.count_nonzero(np.abs(b-m)>=abs(m)))/10001)
  z['p_for_correction']=z['p_two_sided']
 results.append(z)
def adjust(ps,factor):
 m=len(ps);order=np.argsort(ps);out=[1.]*m;v=1.
 for j in range(m-1,-1,-1):
  i=order[j];v=min(v,ps[i]*m*factor/(j+1));out[i]=min(v,1.)
 return out
ps=[r['p_for_correction'] for r in results]
for z,bh,by in zip(results,adjust(ps,1),adjust(ps,sum(1/k for k in range(1,6)))):z.update(bh_q=bh,by_q=by)
out={'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'planned_tests':5,'completed_tests':sum(r['accepted']>=10 for r in results),'results':results,'note':'Developmental audit of historical source; no current season; official endpoint and original both originate with NHL.'}
(P/'audit_results.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
