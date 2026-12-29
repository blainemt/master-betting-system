import os,sys,json,gc,collections,math,re,unicodedata
from pathlib import Path
from datetime import datetime,date,timedelta
from zoneinfo import ZoneInfo
import numpy as np,pandas as pd,pyarrow as pa
pa.set_cpu_count(2)
IN=Path(os.environ['AGENT37_INPUT_DIR']);OUT=Path(os.environ['AGENT37_OUTPUT_DIR']);OUT.mkdir(parents=True,exist_ok=True)
MAX='2026-12-26'
SPORTS=['NBA','NFL','NHL','MLB']
CORE=set(SPORTS+['NCAAB','NCAAF'])
SHARP=['pinnacle','circasports','circa','bookmaker','bookmakereu','betonlineag','lowvig']
SOFT=['draftkings','fanduel','betmgm','williamhill_us','caesars','fanatics','betrivers','espnbet']
CHECKS={};AUDIT=collections.Counter()
def find(n):
 h=sorted(IN.rglob(n))
 if not h:raise FileNotFoundError(n)
 return h[0]
def read(n,cols=None):
 d=pd.read_parquet(find(n),columns=cols)
 for c in d:
  if isinstance(d[c].dtype,pd.CategoricalDtype):d[c]=d[c].astype(object)
 for c in ['game_date','date_min','date_max','placed_date','eval_date','history_date']:
  if c in d:
   v=d[c].dropna().astype(str).str[:10]
   bad=int((v>='2026-12-27').sum());assert bad==0,(n,c,bad)
   CHECKS[n+':'+c]=dict(rows=len(d),max=str(v.max()) if len(v) else None,rows_ge_2026_12_27=bad)
 if 'game_date' in d:d['game_date']=d.game_date.astype(str).str[:10]
 if 'sport' in d:assert set(d.sport.dropna().astype(str))<=CORE|{'CORE5'},n
 return d
def norm(x):
 x=unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode().lower()
 return re.sub(r'[^a-z0-9]+',' ',x.replace('&',' and ').replace("'",'')).strip()
AL=json.load(open(find('team_aliases.json')))['alias']
A18=json.load(open(find('team_aliases18.json')))
for sp,m in A18.items():AL.setdefault(sp,{}).update(m)
FIX={
 'NFL':{'LA':'LAR','STL':'LAR','OAK':'LV','SD':'LAC','WSH':'WAS','JAC':'JAX'},
 'NBA':{'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','WSH':'WAS','PHO':'PHX','UTAH':'UTA'},
 'NHL':{'LAK':'LA','NJD':'NJ','SJS':'SJ','TBL':'TB','WAS':'WSH','UTAH':'UTA'},
 'MLB':{'OAK':'ATH','ARI':'AZ','CHW':'CWS','WAS':'WSH'}}
cache={}
def team(sp,x):
 k=(sp,str(x))
 if k not in cache:
  s=str(x);v=AL.get(sp,{}).get(norm(s))
  if v is None:v=s
  cache[k]=FIX.get(sp,{}).get(v,v)
 return cache[k]
def season(sp,d):
 y=int(d[:4]);m=int(d[5:7])
 return y if sp=='MLB' or m>=8 else y-1
def save(d,n):
 d=d.copy().reset_index(drop=True)
 if 'game_date' in d:assert int((d.game_date.astype(str)>='2026-12-27').sum())==0
 for c in d:
  if d[c].dtype==object:d[c]=d[c].astype('category')
 d.to_parquet(OUT/n,index=False,compression='zstd')
 print('saved',n,len(d),(OUT/n).stat().st_size,flush=True)

# Unified schedule. Scores are retained only for settlement.
P=read('public_scores.parquet');PL=read('planned_scores.parquet');E=read('events.parquet');S18=read('scores18.parquet')
def sched(d,src):
 d=d[d.sport.isin(SPORTS)].copy()
 if 'start_utc' in d:
  st=pd.to_datetime(d.start_utc,utc=True,errors='coerce',format='mixed')
  d['start']=(st-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds()
 d=d[['sport','gid','game_date','start','home','away','hs','away_score']].copy()
 d['home']=[team(s,h) for s,h in zip(d.sport,d.home)]
 d['away']=[team(s,a) for s,a in zip(d.sport,d.away)]
 d['gid']=d.gid.astype(str);d['src']=src
 return d
sources=[sched(P,'public'),sched(PL,'planned'),sched(E,'events')]
groups=collections.defaultdict(list);G=[]
unmapped=collections.Counter()
for src in sources:
 used=set()
 src=src.sort_values(['sport','game_date','start','gid'],kind='stable')
 for r in src.to_dict('records'):
  sp=r['sport']
  if r['home'] not in set(AL.get(sp,{}).values()) and r['home'] not in FIX.get(sp,{}).values():
   unmapped[(sp,r['src'],r['home'])]+=1
  if r['away'] not in set(AL.get(sp,{}).values()) and r['away'] not in FIX.get(sp,{}).values():
   unmapped[(sp,r['src'],r['away'])]+=1
  key=(sp,r['game_date'],r['home'],r['away'])
  cand=[i for i in groups[key] if i not in used and r['src'] not in G[i]['sources']]
  exact=[i for i in cand if r['gid'] in G[i]['ids']]
  if exact:cand=exact
  elif cand:
   cand=[i for i in cand if not np.isfinite(r['start']) or not np.isfinite(G[i]['start']) or abs(r['start']-G[i]['start'])<=3*3600]
  if cand:
   i=min(cand,key=lambda i:abs(r['start']-G[i]['start']) if np.isfinite(r['start']) and np.isfinite(G[i]['start']) else 0)
   used.add(i);g=G[i];g['sources'].add(r['src']);g['map'][r['src']+':'+r['gid']]=1
   if not np.isfinite(g['start']) and np.isfinite(r['start']):g['start']=r['start']
   if (not np.isfinite(g['hs']) or not np.isfinite(g['away_score'])) and np.isfinite(r['hs']):
    g['hs']=r['hs'];g['away_score']=r['away_score']
  else:
   g=dict(sport=sp,gid=r['gid'],game_date=r['game_date'],start=float(r['start']),home=r['home'],away=r['away'],
          hs=float(r['hs']) if r['hs'] is not None else np.nan,away_score=float(r['away_score']) if r['away_score'] is not None else np.nan,
          sources={r['src']},ids={r['gid']},map={r['src']+':'+r['gid']:1})
   i=len(G);G.append(g);groups[key].append(i);used.add(i)
   continue
  G[i]['ids'].add(r['gid'])

G.sort(key=lambda g:(g['sport'],g['game_date'],g['start'] if np.isfinite(g['start']) else 0,g['gid']))
mapping={}
seen=collections.Counter()
for i,g in enumerate(G):
 k=(g['sport'],g['game_date'],g['home'],g['away']);seen[k]+=1
 g['uid']=f"{g['sport']}:{g['game_date']}:{g['away']}:{g['home']}:{seen[k]}"
 g['season']=season(g['sport'],g['game_date'])
 for m in g['map']:mapping[(g['sport'],m)]=g['uid']

# Schedule features use only prior calendar dates, except the current day's published doubleheader schedule.
byday=collections.defaultdict(list)
for g in G:byday[(g['sport'],g['game_date'])].append(g)
hist=collections.defaultdict(list)
features={}
ET=ZoneInfo('America/New_York')
for (sp,ds),games in sorted(byday.items()):
 day=date.fromisoformat(ds)
 match_counts=collections.Counter((g['home'],g['away']) for g in games)
 for g in games:
  tf={}
  for side,other in [('home','away'),('away','home')]:
   tm=g[side];h=[x for x in hist[(sp,g['season'],tm)]]
   assert all(x['date']<ds for x in h)
   prev=h[-1] if h else None
   gap=(day-date.fromisoformat(prev['date'])).days if prev else None
   f=dict(gap=gap,prev=prev['date'] if prev else None)
   f['b2b']=gap==1
   f['road_b2b']=bool(side=='away' and gap==1 and prev and prev['side']=='away')
   f['three_in_four']=1+sum((day-date.fromisoformat(x['date'])).days<=3 for x in h[-10:])>=3
   f['four_in_six']=1+sum((day-date.fromisoformat(x['date'])).days<=5 for x in h[-12:])>=4
   if sp=='MLB':
    hours=(g['start']-prev['start'])/3600 if prev and np.isfinite(g['start']) and np.isfinite(prev['start']) else np.nan
    f['day_game_after_night_game']=bool(np.isfinite(hours) and 0<hours<16)
    # Road trip: consecutive away games, allowing a single travel/off day.
    trip=0
    if side=='away':
     first=day;last=day
     for x in reversed(h):
      xd=date.fromisoformat(x['date'])
      if x['side']!='away' or (last-xd).days>2:break
      first=xd;last=xd
     trip=(day-first).days+1
    f['road_trip_day']=trip>=7
    played={x['date'] for x in h[-30:]}
    streak=1
    while (day-timedelta(days=streak)).isoformat() in played:streak+=1
    f['doubleheader_or_no_offday_10plus']=bool(match_counts[(g['home'],g['away'])]>=2 or streak>=10)
   if sp=='NFL':
    f['short_week_thursday_road']=bool(side=='away' and day.weekday()==3 and gap is not None and gap<=5)
   tf[side]=f
  H=tf['home'];A=tf['away'];flags={}
  def asym(name,key=None):
   key=key or name
   a=bool(H.get(key,False));b=bool(A.get(key,False))
   # +1 favors home (away is fatigued); -1 favors away.
   return (1 if b else -1 if a else 0) if a!=b else 0,bool(a or b)
  if sp in ['NBA','NHL']:
   road=0
   if A['road_b2b'] and H['gap'] is not None and H['gap']>=2:road=1
   flags['road_b2b']=(road,bool(road))
   flags['three_in_four']=asym('three_in_four')
   flags['four_in_six']=asym('four_in_six')
   for k in [2,3]:
    v=0
    if H['gap'] is not None and A['gap'] is not None:
     diff=min(H['gap'],7)-min(A['gap'],7)
     if abs(diff)>=k:v=1 if diff>0 else -1
    flags[f'rest_diff_{k}']=(v,bool(v))
   alt=int(A['road_b2b'] and ((sp=='NBA' and g['home'] in ['DEN','UTA']) or (sp=='NHL' and g['home'] in ['COL','UTA'])))
   flags['altitude_fatigue']=(alt,bool(alt))
  elif sp=='MLB':
   series=1;last=day
   for x in reversed(hist[(sp,g['season'],g['home'])][-10:]):
    xd=date.fromisoformat(x['date'])
    if x['side']=='home' and x['opp']==g['away'] and (last-xd).days<=2:
     series+=1;last=xd
    else:break
   flags['series_game_3_or_4']=(0,series in [3,4])
   for name in ['day_game_after_night_game','road_trip_day','doubleheader_or_no_offday_10plus']:
    flags[name]=asym(name)
  elif sp=='NFL':
   v=0
   if H['gap'] is not None and A['gap'] is not None:
    if 13<=H['gap']<=16 and H['gap']-A['gap']>=5:v=1
    elif 13<=A['gap']<=16 and A['gap']-H['gap']>=5:v=-1
   flags['bye_week_rest_advantage']=(v,bool(v))
   flags['short_week_thursday_road']=(int(A['short_week_thursday_road']),bool(A['short_week_thursday_road']))
  prevs=[x for x in [H['prev'],A['prev']] if x]
  features[g['uid']]=(flags,max(prevs) if prevs else None)
 for g in games:
  for side,other in [('home','away'),('away','home')]:
   hist[(sp,g['season'],g[side])].append(dict(date=ds,start=g['start'],side=side,opp=g[other]))

GD=pd.DataFrame([{k:g[k] for k in ['uid','sport','gid','game_date','start','home','away','hs','away_score','season']} for g in G])
assert GD.uid.is_unique
print('schedule',len(GD),'unmapped',unmapped.most_common(20),flush=True)

# Quotes from AFL-18.
sys.path.insert(0,str(find('afl18_convert.py').parent))
from afl18_convert import convert
H18,S,a18=convert(find)
print('afl18',a18,flush=True)
s18map={}
for r in S18.itertuples():
 u=mapping.get((r.sport,'planned:'+str(r.gid))) or mapping.get((r.sport,'public:'+str(r.gid)))
 if u:s18map[(r.sport,str(r.gid))]=u
H18['uid']=[s18map.get((s,str(g))) for s,g in zip(H18.sport,H18.gid)]
H18['archive']='afl18'
AUDIT['afl18_unmapped_quotes']=int(H18.uid.isna().sum())

B=read('books.parquet')
B=B[B.sport.isin(SPORTS)&B.market.isin(['Total','Spread'])&B.bookmaker.isin(SHARP+SOFT)].copy()
U=read('updates.parquet')
uk=['sport','event_id','t','bookmaker','market']
U=U[uk+['u']].drop_duplicates(uk)
B=B.merge(U,on=uk,how='left')
HH=read('history.parquet')
HH=HH[HH.sport.isin(SPORTS)&HH.market.isin(['Total','Spread'])&HH.bookmaker.isin(SHARP+SOFT)].copy()
cols=['sport','gid','game_date','market','bookmaker','line','p1','p2','t','u','fair','canonical_start']
B['phase']=B.phase.replace({'open':'early','open_multi':'early'})
# Prefer first multi-book early snapshot, falling back to the first early snapshot.
multi=B[B.phase.eq('early')][['sport','gid','market','t']].drop_duplicates()
# Reconstruct original phase choice below.
B0=read('books.parquet',['sport','gid','market','phase','t','bookmaker'])
B0=B0[B0.sport.isin(SPORTS)&B0.market.isin(['Total','Spread'])]
mt=B0[B0.phase=='open_multi'].groupby(['sport','gid','market'],as_index=False).t.min().rename(columns={'t':'multi_t'})
B=B.merge(mt,on=['sport','gid','market'],how='left')
early=B.phase.eq('early')
B=B[~early|B.multi_t.isna()|(B.t==B.multi_t)].copy()
del B0,multi,mt,U
gc.collect()

# Build AFL-14 delayed snapshots: first archived snapshot >=60 minutes after early.
K=['sport','gid','market']
op=B[B.phase=='early'].groupby(K,as_index=False).t.min().rename(columns={'t':'early_t'})
cl=B[B.phase=='close'].groupby(K,as_index=False).t.max().rename(columns={'t':'close_t'})
times=HH[K+['t']].drop_duplicates().merge(op,on=K).merge(cl,on=K,how='left')
times=times[(times.t>=times.early_t+3600)&(times.close_t.isna()|(times.t<times.close_t))]
dt=times.sort_values(K+['t']).drop_duplicates(K)[K+['t']]
D=HH.merge(dt,on=K+['t'],how='inner');D['phase']='delayed'
# Include later archived quotes as alternative closing observations only if no recorded close exists.
Q14=pd.concat([B[cols+['phase']],D[cols+['phase']]],ignore_index=True)
del B,D,HH,times;gc.collect()
e14={}
for r in E.itertuples():
 u=mapping.get((r.sport,'events:'+str(r.gid)))
 if u:e14[(r.sport,str(r.gid))]=u
Q14['uid']=[e14.get((s,str(g))) for s,g in zip(Q14.sport,Q14.gid)]
Q14['archive']='afl14'
AUDIT['afl14_unmapped_quotes']=int(Q14.uid.isna().sum())
qc=['uid','sport','market','bookmaker','line','p1','p2','t','u','fair','canonical_start','phase','archive']
Q=pd.concat([H18[qc],Q14[qc]],ignore_index=True)
del H18,Q14;gc.collect()
Q=Q[Q.uid.notna()&Q.bookmaker.isin(SHARP+SOFT)].copy()
Q=Q.merge(GD[['uid','game_date','start','season']],on='uid',how='inner')
Q=Q[((Q.sport.isin(['NBA','NHL']))&(Q.season>=2021))|((Q.sport=='MLB')&(Q.season>=2022))|((Q.sport=='NFL')&(Q.season>=2020))].copy()
# Canonical start is the earliest plausible recorded start.
dayts=pd.to_datetime(Q.game_date,utc=True)
dayep=(dayts-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds()
for c in ['canonical_start','start']:
 bad=~np.isfinite(Q[c])|(Q[c]<dayep-12*3600)|(Q[c]>dayep+48*3600)
 Q.loc[bad,c]=np.nan
Q['canonical_start']=np.fmin(Q.canonical_start,Q.start)
Q['canonical_start']=Q.groupby('uid').canonical_start.transform('min')
pre=np.isfinite(Q.t)&np.isfinite(Q.canonical_start)&(Q.t<Q.canonical_start)
AUDIT['not_pregame_or_missing_time']=int((~pre).sum());Q=Q[pre].copy()
valid=np.isfinite(Q.line)&Q.p1.between(.001,.999)&Q.p2.between(.001,.999)&(Q.p1+Q.p2).between(.95,1.25)
AUDIT['invalid_two_sided_quotes']=int((~valid).sum());Q=Q[valid].copy()
# Quotes with an update after the snapshot are not usable.
future=Q.u.notna()&(Q.u>Q.t)
AUDIT['future_update_quotes']=int(future.sum());Q=Q[~future].copy()
Q['fair']=Q.p1/(Q.p1+Q.p2)
Q['bookmaker']=Q.bookmaker.replace({'caesars':'williamhill_us'})
Q['_bal']=(Q.fair-.5).abs()
Q=Q.sort_values(['uid','market','archive','phase','bookmaker','_bal','line'],kind='stable')
Q=Q.drop_duplicates(['uid','market','archive','phase','bookmaker']).drop(columns=['_bal','start'])

# Choose one archive per game-market, preferring the archive with all three phases.
ph=Q.groupby(['uid','market','archive']).phase.nunique().rename('nph').reset_index()
ph['pref']=np.where(ph.archive=='afl18',0,1)
ph=ph.sort_values(['uid','market','nph','pref'],ascending=[True,True,False,True])
AUDIT['overlap_game_markets']=int(ph.duplicated(['uid','market']).sum())
ch=ph.drop_duplicates(['uid','market'])[['uid','market','archive']]
Q=Q.merge(ch,on=['uid','market','archive'],how='inner')

# Enforce chronological phase ordering.
pt=Q.pivot_table(index=['uid','market'],columns='phase',values='t',aggfunc='min').reset_index()
for c in ['early','delayed','close']:
 if c not in pt:pt[c]=np.nan
bad_d=pt.delayed.notna()&pt.early.notna()&(pt.delayed<=pt.early)
bad_c=pt.close.notna()&((pt.early.notna()&(pt.close<=pt.early))|(pt.delayed.notna()&(pt.close<=pt.delayed)))
AUDIT['bad_delayed_order']=int(bad_d.sum());AUDIT['bad_close_order']=int(bad_c.sum())
pt['bad_d']=bad_d;pt['bad_c']=bad_c
Q=Q.merge(pt[['uid','market','bad_d','bad_c']],on=['uid','market'])
Q=Q[~((Q.phase=='delayed')&Q.bad_d)&~((Q.phase=='close')&Q.bad_c)].drop(columns=['bad_d','bad_c'])

used=set(Q.uid)
GM=GD[GD.uid.isin(used)].copy()
GM=GM[np.isfinite(GM.hs)&np.isfinite(GM.away_score)].copy()
Q=Q[Q.uid.isin(set(GM.uid))].copy()
fr=[]
for g in GM.itertuples():
 flags,prev=features[g.uid]
 for name,(direction,active) in flags.items():
  if active:fr.append(dict(uid=g.uid,game_date=g.game_date,feature=name,direction=int(direction),feature_cutoff=prev))
FR=pd.DataFrame(fr)
assert ((FR.feature_cutoff.isna())|(FR.feature_cutoff<FR.game_date)).all()
save(Q,'quotes21.parquet');save(GM,'games21.parquet');save(FR,'schedule21.parquet')

cov=Q.groupby(['sport','season','archive']).uid.nunique().reset_index(name='games')
full=Q.groupby(['uid','market']).phase.nunique()
full=full[full==3].reset_index()[['uid','market']].merge(GM[['uid','sport','season']],on='uid')
sc=GD.groupby(['sport','season']).size().reset_index(name='games')
audit=dict(checks=CHECKS,audit=dict(AUDIT),afl18=a18,coverage=cov.to_dict('records'),
 three_phase=full.groupby(['sport','season','market']).size().reset_index(name='n').to_dict('records'),
 schedule_coverage=sc.to_dict('records'),features=FR.feature.value_counts().to_dict(),
 unmapped_teams=[dict(sport=k[0],source=k[1],team=k[2],n=v) for k,v in unmapped.most_common(40)],
 max_game_date=str(Q.game_date.max()),rows_ge_2026_12_27=int((Q.game_date>='2026-12-27').sum()),
 missing_update_quotes=int(Q.u.isna().sum()))
(OUT/'stage21_audit.json').write_text(json.dumps(audit,indent=2,default=str))
