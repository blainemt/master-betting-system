
import os,sys,json,glob,re,unicodedata,collections
from pathlib import Path
import numpy as np,pandas as pd
sys.path.insert(0,'/workspace/master-betting/research/agent37_fleet/jobs')
from afl14_fetch_nfl import TEAMS,code
R=Path('/workspace/master-betting');F=R/'research/agent37_fleet';S=F/'jobs/afl14_stage'
MAX='2026-12-26'

def norm(x):
 x=unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode().lower()
 x=x.replace('&',' and ').replace("'",'')
 x=re.sub(r'[^a-z0-9]+',' ',x).strip()
 return x

TM=json.load(open(F/'jobs/afl13_inputs/team_mapping.json'))
alias=collections.defaultdict(dict)
def add(sp,name,c):
 if name is None or (isinstance(name,float) and np.isnan(name)):return
 alias[sp][norm(name)]=str(c)

for sp in ['NBA','NHL','NFL']:
 for full,c in TM['afl4_team_map'][sp].items():
  cc=code(c) if sp=='NFL' else TM['aliases'][sp].get(c,c)
  add(sp,full,cc);add(sp,c,cc);add(sp,cc,cc)
 for a,c in TM['aliases'][sp].items():
  add(sp,a,code(c) if sp=='NFL' else c)
for full,c in TEAMS.items():add('NFL',full,c)
for a,c in {'LA':'LAR','JAC':'JAX','WSH':'WAS','LVR':'LV','OAK':'LV','SD':'LAC','STL':'LAR'}.items():add('NFL',a,c)
for a,c in {'LA Clippers':'LAC','Los Angeles Clippers':'LAC'}.items():add('NBA',a,c)
for a,c in {'Utah':'UTA','UTAH':'UTA','Utah Mammoth':'UTA','Arizona Coyotes':'ARI'}.items():add('NHL',a,c)

def canon(sp,x):
 return alias[sp].get(norm(x),str(x))

rows=[]
def append(sp,gid,date,h,a,hs,aws,**kw):
 date=str(date)[:10]
 if not re.match(r'^\d{4}-\d{2}-\d{2}$',date) or date>MAX:return
 try:hs=float(hs);aws=float(aws)
 except:return
 if not np.isfinite(hs+aws):return
 rows.append(dict(sport=sp,gid=str(gid),game_date=date,home=str(h),away=str(a),hs=hs,away_score=aws,**kw))


N=pd.read_csv(F/'jobs/afl13_stage/market/nfl_games.csv',usecols=['game_id','season','gameday','gametime','away_team','home_team','away_score','home_score','location','stadium','stadium_id'])
N=N[N.gameday.astype(str)<=MAX]
for r in N.itertuples():
 append('NFL',r.game_id,r.gameday,code(r.home_team),code(r.away_team),r.home_score,r.away_score,neutral=r.location=='Neutral')

for sp in ['NBA','NHL']:
 d=pd.read_parquet(R/f'research/runpod_gpu/batch16_build/data/{sp.lower()}_games.parquet')
 d=d[d.date.astype(str)<=MAX]
 for r in d.itertuples():
  append(sp,r.gid,r.date,canon(sp,r.home),canon(sp,r.away),r.home_score,r.away_score,neutral=False)

c=pd.read_parquet(R/'data/cbb/games.parquet',columns=['game_id','game_day','home_id','away_id','home_name','home_display','away_name','away_display','home_score','away_score','final','neutral','home_abbr','away_abbr'])
c=c[(c.game_day.astype(str)<=MAX)&(c.final==True)]
for side in ['home','away']:
 for r in c[[side+'_id',side+'_name',side+'_display']].drop_duplicates().itertuples(index=False):
  cid='C'+str(r[0])
  add('NCAAB',r[1],cid);add('NCAAB',r[2],cid)
for r in c.itertuples():
 append('NCAAB',r.game_id,r.game_day,'C'+str(r.home_id),'C'+str(r.away_id),r.home_score,r.away_score,neutral=bool(r.neutral))

# College football team names from dated scoreboard exports.
cfb_names={}
for p in sorted((R/'data/raw/cfb/scoreboard').glob('*.json')):
 if p.name.endswith('.receipt.json'):continue
 if p.stem>'20261226':continue
 try:x=json.load(open(p))
 except Exception:continue
 for e in x.get('events',[]):
  if str(e.get('date',''))[:10]>MAX:continue
  for comp in e.get('competitions',[]):
   for t in comp.get('competitors',[]):
    team=t.get('team',{})
    if team.get('id'):
     cfb_names[str(team['id'])]=team

for tid,t in cfb_names.items():
 for k in ['displayName','location','shortDisplayName']:
  if t.get(k):add('NCAAF',t[k],'F'+tid)
for tid,t in cfb_names.items():
 ab=t.get('abbreviation')
 if ab and norm(ab) not in alias['NCAAF']:add('NCAAF',ab,'F'+tid)

def american(v):
 try:
  if isinstance(v,dict):
   v=v.get('american',v.get('alternateDisplayValue'))
  if isinstance(v,str):
   v=v.strip().upper()
   if v in ['EVEN','EV','PK']:v='100'
  o=float(v)
  if o<=-100:return -o/(-o+100)
  if o>=100:return 100/(o+100)
 except Exception:pass
 return np.nan

def point(v):
 try:
  if isinstance(v,dict):v=v.get('alternateDisplayValue',v.get('american'))
  if isinstance(v,str) and v.upper() in ['PK','EVEN']:return 0.
  return float(v)
 except Exception:return np.nan

extra=[]
with open(R/'data/raw/cfb/games.jsonl') as f:
 for l in f:
  x=json.loads(l)
  date=str(x.get('date',''))[:10]
  if not date or date>MAX or not x.get('completed'):continue
  ts=x.get('teams',[])
  hs=[t for t in ts if t.get('home')];aws=[t for t in ts if not t.get('home')]
  if len(hs)!=1 or len(aws)!=1:continue
  h=hs[0];a=aws[0]
  hc='F'+str(h['id']);ac='F'+str(a['id'])
  for t,cid in [(h,hc),(a,ac)]:
   if t.get('abbr') and norm(t['abbr']) not in alias['NCAAF']:add('NCAAF',t['abbr'],cid)
  append('NCAAF',x['event'],date,hc,ac,h.get('score'),a.get('score'),neutral=bool(x.get('neutral')))
  # ESPN/DraftKings recorded opening and closing prices supplement sparse Odds API NCAAF data.
  for od in x.get('odds') or []:
   prov=(od.get('provider') or {}).get('name','')
   if prov.lower() not in ['draftkings','draft kings']:continue
   for phase in ['open','close']:
    ho=(od.get('homeTeamOdds') or {}).get(phase) or {}
    ao=(od.get('awayTeamOdds') or {}).get(phase) or {}
    base=dict(sport='NCAAF',gid=str(x['event']),game_date=date,phase=phase,bookmaker='draftkings')
    p1=american(ho.get('spread'));p2=american(ao.get('spread'))
    l1=point(ho.get('pointSpread'));l2=point(ao.get('pointSpread'))
    if np.isfinite(p1+p2+l1+l2) and abs(l1+l2)<1e-8:
     extra.append(dict(base,market='Spread',line=l1,p1=p1,p2=p2))
    p1=american(ho.get('moneyLine'));p2=american(ao.get('moneyLine'))
    if np.isfinite(p1+p2):
     extra.append(dict(base,market='ML',line=0.,p1=p1,p2=p2))
    ph=od.get(phase) or {}
    l=point(ph.get('total'))
    p1=american(ph.get('over'));p2=american(ph.get('under'))
    if np.isfinite(p1+p2+l):
     extra.append(dict(base,market='Total',line=l,p1=p1,p2=p2))
   break

m=pd.read_parquet(R/'research/freebuff_runs/fbq530_work/games_panel.parquet',
 columns=['game_pk','official_date','home_abbr','away_abbr','home_name','away_name','home_score','away_score','settled','double_header'])
m=m[(m.official_date.astype(str)<=MAX)&(m.settled==1)]
for side in ['home','away']:
 for r in m[[side+'_abbr',side+'_name']].drop_duplicates().itertuples(index=False):
  add('MLB',r[0],r[0]);add('MLB',r[1],r[0])
for r in m.itertuples():
 append('MLB',r.game_pk,r.official_date,r.home_abbr,r.away_abbr,r.home_score,r.away_score,neutral=False)

G=pd.DataFrame(rows).drop_duplicates(['sport','gid'])
G=G[G.game_date<=MAX].copy()
assert (G.game_date>='2026-12-27').sum()==0
G.to_parquet(S/'games.parquet',index=False,compression='zstd')
E=pd.DataFrame(extra)
if len(E):E=E[(E.p1+E.p2).between(.95,1.25)]
E.to_parquet(S/'ncaaf_extra.parquet',index=False,compression='zstd')

# College abbreviations are retained separately for Kalshi ticker matching.
abbr={}
abbr['NCAAB']={}
for side in ['home','away']:
 for r in c[[side+'_id',side+'_abbr']].drop_duplicates().itertuples(index=False):
  if r[1]:abbr['NCAAB']['C'+str(r[0])]=str(r[1])
abbr['NCAAF']={'F'+tid:str(t.get('abbreviation','')) for tid,t in cfb_names.items()}
json.dump(dict(alias={k:dict(v) for k,v in alias.items()},abbr=abbr),open(S/'team_aliases.json','w'))
print(G.groupby('sport').game_date.agg(['size','min','max']).to_string())
print('ncaaf extra',E.groupby(['phase','market']).size().to_dict() if len(E) else {})
