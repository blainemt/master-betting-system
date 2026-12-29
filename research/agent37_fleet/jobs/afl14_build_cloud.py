
import os,json,re,unicodedata,collections,bisect,warnings
from pathlib import Path
import numpy as np,pandas as pd,pyarrow as pa,pyarrow.parquet as pq
warnings.filterwarnings('ignore')
IN=Path(os.environ['AGENT37_INPUT_DIR']);OUT=Path(os.environ['AGENT37_OUTPUT_DIR']);OUT.mkdir(parents=True,exist_ok=True)
B=IN/'build'
MAX='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
SHARP=['pinnacle','circasports','circa','bookmaker','bookmakereu','betonlineag','lowvig']
SOFT=['draftkings','fanduel','betmgm','williamhill_us','caesars','fanatics','betrivers','espnbet']

def norm(x):
 x=unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode().lower()
 x=x.replace('&',' and ').replace("'",'')
 return re.sub(r'[^a-z0-9]+',' ',x).strip()

def save(d,n):
 d=d.copy().reset_index(drop=True)
 for c in d:
  if isinstance(d[c].dtype,pd.CategoricalDtype):d[c]=d[c].astype(str)
 if 'game_date' in d:
  d['game_date']=d.game_date.astype(str).str[:10]
  d=d[d.game_date<=MAX].copy()
  assert int((d.game_date>='2026-12-27').sum())==0
 if 'sport' in d:assert set(d.sport.dropna())<=set(CORE)
 d.to_parquet(OUT/n,index=False,compression='zstd')
 print(n,len(d),(OUT/n).stat().st_size,flush=True)

G=pd.read_parquet(B/'games.parquet')
G=G[G.game_date<=MAX].copy()
A=json.load(open(B/'team_aliases.json'))
alias=A['alias'];abbr=A['abbr']

def team(sp,x):
 return alias.get(sp,{}).get(norm(x))

parts=[]
for p in sorted(B.glob('pairs_*.parquet')):
 d=pd.read_parquet(p)
 d=d[d.game_date.astype(str)<=MAX]
 for c in ['sport','game_date','home_team','away_team','bookmaker','market','source']:
  d[c]=d[c].astype('category')
 parts.append(d)
D=pd.concat(parts,ignore_index=True);del parts
for c in ['sport','game_date','home_team','away_team','bookmaker','market','source']:
 D[c]=D[c].astype(str).astype('category')
D=D.drop_duplicates(['sport','event_id','t','bookmaker','market','line'])
D['lead']=(D.start-D.t)/3600
D=D[D.lead>0].copy()
print('pairs',len(D),flush=True)

# Event-level inventory before restricting to opening and closing snapshots.
E=D.sort_values('t').drop_duplicates(['sport','event_id'])[['sport','event_id','game_date','start','home_team','away_team']].copy()
for c in E:
 if isinstance(E[c].dtype,pd.CategoricalDtype):E[c]=E[c].astype(str)
D=D.drop(columns=['game_date','home_team','away_team'])
import gc;gc.collect()

idx=collections.defaultdict(list)
bydate=collections.defaultdict(list)
gr=G.to_dict('records')
for i,g in enumerate(gr):
 idx[(g['sport'],g['game_date'],g['home'],g['away'])].append(i)
 bydate[(g['sport'],g['game_date'])].append(i)

rev=collections.defaultdict(list)
for sp,m in alias.items():
 for name,c in m.items():rev[(sp,c)].append(name)

def similar(sp,name,c):
 n=norm(name)
 if not n:return False
 for v in rev.get((sp,c),[]):
  if len(v)>=4 and (n==v or n.startswith(v+' ') or v.startswith(n+' ')):return True
 return False

print('matching events',len(E),flush=True)
mapping={};matchstats=collections.defaultdict(collections.Counter);unmatched=collections.defaultdict(list)
for r in E.itertuples():
 sp=r.sport;h=team(sp,r.home_team);a=team(sp,r.away_team)
 ts=pd.Timestamp(r.start,unit='s',tz='UTC')
 dates=[]
 for tz in ['America/New_York','America/Los_Angeles']:
  dd=ts.tz_convert(tz).strftime('%Y-%m-%d')
  if dd not in dates:dates.append(dd)
 found=None
 for dd in dates:
  cand=idx.get((sp,dd,h,a),[]) if h is not None and a is not None else []
  if len(cand)==1:
   found=cand[0];break
 if found is None and sp in ['NCAAB','NCAAF']:
  for dd in dates:
   cand=[]
   for i in bydate.get((sp,dd),[]):
    g=gr[i]
    hm=(h==g['home']) if h is not None else similar(sp,r.home_team,g['home'])
    am=(a==g['away']) if a is not None else similar(sp,r.away_team,g['away'])
    if hm and am:cand.append(i)
   if len(cand)==1:
    found=cand[0];break
 matchstats[sp]['events']+=1
 if found is not None:
  mapping[(sp,r.event_id)]=found;matchstats[sp]['matched']+=1
 elif len(unmatched[sp])<15:
  unmatched[sp].append([r.game_date,r.home_team,r.away_team])

E['gi']=[mapping.get((s,e),-1) for s,e in zip(E.sport,E.event_id)]
E=E[E.gi>=0].copy()
E['gid']=[str(gr[i]['gid']) for i in E.gi]
E['game_date']=[str(gr[i]['game_date']) for i in E.gi]
E['home']=[gr[i]['home'] for i in E.gi];E['away']=[gr[i]['away'] for i in E.gi]
E['hs']=[gr[i]['hs'] for i in E.gi];E['away_score']=[gr[i]['away_score'] for i in E.gi]
E['neutral']=[bool(gr[i].get('neutral',False)) for i in E.gi]

# Canonical tipoff: earliest recorded start when the Kalshi canonical table can be matched.
K=pd.read_parquet(B/'canonical_tipoff_utc.parquet')
K=K[K.game_date.astype(str)<=MAX].copy()

from functools import lru_cache
@lru_cache(maxsize=None)
def kalshi_codes(sp,c):
 out=set()
 if sp in ['NBA','NHL','NFL']:
  out.add(str(c))
  for name,v in alias.get(sp,{}).items():
   if v==c and len(name)<=4 and ' ' not in name:out.add(name.upper())
 elif sp in abbr:
  v=abbr[sp].get(c)
  if v:out.add(str(v).upper())
 return {x for x in out if x}

# Build lookup from Kalshi game key to sportsbook event.
E['game_key']=E.sport+':'+E.gid
kindex=collections.defaultdict(list)
for i,r in E.iterrows():
 for tz in ['America/New_York','America/Los_Angeles']:
  dd=pd.Timestamp(r.start,unit='s',tz='UTC').tz_convert(tz).strftime('%Y-%m-%d')
  kindex[(r.sport,dd)].append(i)

kmap={}
EIDX={i:r for i,r in E.iterrows()}
for r in K.itertuples():
 key=str(r.game_key)
 if ':' not in key:continue
 suffix=key.split(':',1)[1]
 m=re.match(r'^(\d{2}[A-Z]{3}\d{2})(\d{4})?(.+)$',suffix)
 if not m:continue
 try:dd=pd.to_datetime(m.group(1),format='%y%b%d').strftime('%Y-%m-%d')
 except Exception:continue
 teams=m.group(3)
 dates=list(dict.fromkeys([dd,str(r.game_date)]))
 hits=set()
 for day in dates:
  for i in kindex.get((r.sport,day),[]):
   e=EIDX[i]
   for a in kalshi_codes(r.sport,e.away):
    for h in kalshi_codes(r.sport,e.home):
     if teams==a+h:hits.add((e.sport,e.gid))
 if len(hits)==1:kmap[key]=next(iter(hits))

print('kalshi mapping done',len(kmap),flush=True)
# Attach matched game identifiers.
M=E[['sport','event_id','gid','game_key','game_date','home','away','hs','away_score','neutral','home_team','away_team']].rename(columns={'game_date':'matched_date'})
D['sport']=D.sport.astype(str)
D=D.merge(M[['sport','event_id','gid','matched_date']],on=['sport','event_id'],how='inner')
D['game_date']=D.matched_date.astype(str);D=D.drop(columns=['matched_date'])
D['game_key']=D.sport+':'+D.gid

# Use canonical tipoff to reject any sportsbook quote at or after the canonical start.
kt={}
for r in K.itertuples():
 if r.game_key in kmap:
  g=kmap[r.game_key];v=float(r.canonical_tip)
  kt[g]=min(v,kt.get(g,v))
canon_series=pd.Series([kt.get((s,g),np.nan) for s,g in zip(D.sport,D.gid)],index=D.index)
D['canonical_start']=np.fmin(D.start.to_numpy(float),canon_series.fillna(np.inf).to_numpy(float))
D=D[D.t<D.canonical_start].copy()
D['lead']=(D.canonical_start-D.t)/3600

keys=['sport','gid','market']
early=D[D.lead>=6]
op=early.groupby(keys,observed=True).t.min().rename('open_t').reset_index()
cl=D[D.lead<=6].groupby(keys,observed=True).t.max().rename('close_t').reset_index()

# First multi-book early snapshot, used only by the cross-book track.
nb=early.groupby(keys+['t'],observed=True).bookmaker.nunique().rename('nb').reset_index()
multi=nb[nb.nb>=2].groupby(keys,observed=True).t.min().rename('multi_t').reset_index()

O=D.merge(op,on=keys,how='inner');O=O[O.t==O.open_t].drop(columns='open_t');O['phase']='open'
C=D.merge(cl,on=keys,how='inner');C=C[C.t==C.close_t].drop(columns='close_t');C['phase']='close'
U=D.merge(multi,on=keys,how='inner');U=U[U.t==U.multi_t].drop(columns='multi_t');U['phase']='open_multi'

# Keep all pregame snapshots for games that have Kalshi contracts, so Track 4 can use
# the latest sportsbook quote available at the Kalshi time only as a separate diagnostic.
# Primary Track 4 uses the opening snapshot.
kalshi_games=set(kmap.values())
mask=np.fromiter(((s,g) in kalshi_games for s,g in zip(D.sport,D.gid)),bool,len(D))
KD=D.loc[mask,['sport','gid','game_key','game_date','market','bookmaker','line','p1','p2','t','canonical_start']].iloc[:0].copy()

cols=['sport','gid','game_key','game_date','event_id','market','phase','bookmaker','line','p1','p2','t','start','canonical_start','source']
Q=pd.concat([O[cols],C[cols],U[cols]],ignore_index=True)
for c in ['market','phase','bookmaker','source']:Q[c]=Q[c].astype(str)
Q['p1']=Q.p1.astype(float);Q['p2']=Q.p2.astype(float)
Q['fair']=Q.p1/(Q.p1+Q.p2)

# If duplicate event IDs map to one game, retain one exact timestamp per game/market/phase.
agg=Q.groupby(keys+['phase'],as_index=False).t.agg(['min','max']).reset_index()
agg['chosen']=np.where(agg.phase=='close',agg['max'],agg['min'])
Q=Q.merge(agg[keys+['phase','chosen']],on=keys+['phase'])
Q=Q[Q.t==Q.chosen].drop(columns='chosen')
Q=Q.drop_duplicates(keys+['phase','bookmaker','line'])

# Supplemental recorded NCAAF DraftKings open/close prices, only for games absent from Odds API.
X=pd.read_parquet(B/'ncaaf_extra.parquet')
if len(X):
 have=set(zip(Q.sport,Q.gid,Q.market))
 X=X[[('NCAAF',str(g),m) not in have for g,m in zip(X.gid,X.market)]].copy()
 X['gid']=X.gid.astype(str);X['game_key']='NCAAF:'+X.gid
 X['event_id']='espn_'+X.gid
 X['t']=np.nan;X['start']=np.nan;X['canonical_start']=np.nan
 X['source']='espn_recorded_untimestamped'
 X['fair']=X.p1/(X.p1+X.p2)
 XM=X[X.phase=='open'].copy();XM['phase']='open_multi'
 # Single-book supplemental data are not multi-book; do not add XM.
 Q=pd.concat([Q,X[Q.columns]],ignore_index=True)

# Deduplicate multiple lines from one book at one timestamp by choosing the most balanced line.
Q['_bal']=(Q.fair-.5).abs()
Q=Q.sort_values(['sport','game_date','gid','market','phase','bookmaker','_bal','line']).drop_duplicates(keys+['phase','bookmaker'])
Q=Q.drop(columns='_bal')
save(Q,'books.parquet')

EM=E.sort_values('start').drop_duplicates(['sport','gid']).drop(columns='gi')
# Add supplemental NCAAF games.
extra_ids=set(Q.loc[Q.source=='espn_recorded_untimestamped','gid'].astype(str))-set(EM.loc[EM.sport=='NCAAF','gid'])
add=[]
for g in gr:
 if g['sport']=='NCAAF' and str(g['gid']) in extra_ids:
  add.append(dict(sport='NCAAF',event_id='espn_'+str(g['gid']),game_date=g['game_date'],start=np.nan,
   home_team=g['home'],away_team=g['away'],gid=str(g['gid']),home=g['home'],away=g['away'],
   hs=g['hs'],away_score=g['away_score'],neutral=bool(g.get('neutral',False)),game_key='NCAAF:'+str(g['gid'])))
if add:EM=pd.concat([EM,pd.DataFrame(add)],ignore_index=True)
save(EM,'events.parquet')

# ---------------- Multi-sport features strictly before opening ----------------
SCALE={'NFL':(13.5,13.5),'NBA':(12.,18.),'NHL':(2.3,2.3),'NCAAF':(16.,16.),'NCAAB':(11.,16.),'MLB':(4.4,4.5)}
# Approximate home-city longitude and latitude for travel features.
LOC={}
def locs(sp,s):
 for item in s.split(';'):
  c,la,lo=item.split(',')
  LOC[(sp,c)]=(float(la),float(lo))
locs('NBA','ATL,33.8,-84.4;BOS,42.4,-71.1;BKN,40.7,-74;CHA,35.2,-80.8;CHI,41.9,-87.6;CLE,41.5,-81.7;DAL,32.8,-96.8;DEN,39.7,-105;DET,42.3,-83;GSW,37.8,-122.4;HOU,29.8,-95.4;IND,39.8,-86.2;LAC,34,-118.3;LAL,34,-118.3;MEM,35.1,-90;MIA,25.8,-80.2;MIL,43,-87.9;MIN,45,-93.3;NOP,30,-90.1;NYK,40.8,-74;OKC,35.5,-97.5;ORL,28.5,-81.4;PHI,39.9,-75.2;PHX,33.4,-112.1;POR,45.5,-122.7;SAC,38.6,-121.5;SAS,29.4,-98.5;TOR,43.6,-79.4;UTA,40.8,-111.9;WAS,38.9,-77;WSH,38.9,-77')
locs('NHL','ANA,33.8,-117.9;ARI,33.5,-112;BOS,42.4,-71.1;BUF,42.9,-78.9;CGY,51,-114.1;CAR,35.8,-78.7;CHI,41.9,-87.7;COL,39.7,-105;CBJ,40,-83;DAL,32.8,-96.8;DET,42.3,-83;EDM,53.5,-113.5;FLA,26.2,-80.3;LA,34,-118.3;MIN,44.9,-93.1;MTL,45.5,-73.6;NSH,36.2,-86.8;NJ,40.7,-74.2;NYI,40.7,-73.7;NYR,40.8,-74;OTT,45.3,-75.9;PHI,39.9,-75.2;PIT,40.4,-80;SJ,37.3,-121.9;SEA,47.6,-122.4;STL,38.6,-90.2;TB,27.9,-82.5;TOR,43.6,-79.4;UTA,40.8,-111.9;VAN,49.3,-123.1;VGK,36.1,-115.2;WSH,38.9,-77;WPG,49.9,-97.1')
locs('NFL','ARI,33.5,-112.3;ATL,33.8,-84.4;BAL,39.3,-76.6;BUF,42.8,-78.8;CAR,35.2,-80.9;CHI,41.9,-87.6;CIN,39.1,-84.5;CLE,41.5,-81.7;DAL,32.7,-97.1;DEN,39.7,-105;DET,42.3,-83;GB,44.5,-88.1;HOU,29.7,-95.4;IND,39.8,-86.2;JAX,30.3,-81.6;KC,39.1,-94.5;LV,36.1,-115.3;LAC,33.9,-118.3;LAR,33.9,-118.3;MIA,25.9,-80.2;MIN,45,-93.3;NE,42.1,-71.3;NO,30,-90.1;NYG,40.8,-74.1;NYJ,40.8,-74.1;PHI,39.9,-75.2;PIT,40.4,-80;SF,37.4,-122;SEA,47.6,-122.3;TB,28,-82.5;TEN,36.2,-86.8;WAS,38.9,-76.9')
locs('MLB','ARI,33.4,-112.1;ATL,33.9,-84.5;BAL,39.3,-76.6;BOS,42.3,-71.1;CHC,41.9,-87.7;CWS,41.8,-87.6;CIN,39.1,-84.5;CLE,41.5,-81.7;COL,39.8,-105;DET,42.3,-83;HOU,29.8,-95.4;KC,39.1,-94.5;LAA,33.8,-117.9;LAD,34.1,-118.2;MIA,25.8,-80.2;MIL,43,-88;MIN,45,-93.3;NYM,40.8,-73.8;NYY,40.8,-73.9;OAK,37.8,-122.2;ATH,38.6,-121.5;PHI,39.9,-75.2;PIT,40.4,-80;SD,32.7,-117.2;SF,37.8,-122.4;SEA,47.6,-122.3;STL,38.6,-90.2;TB,27.8,-82.7;TEX,32.7,-97.1;TOR,43.6,-79.4;WSH,38.9,-77')

def dist(a,b):
 if a is None or b is None:return np.nan
 la1,lo1=map(np.radians,a);la2,lo2=map(np.radians,b)
 h=np.sin((la2-la1)/2)**2+np.cos(la1)*np.cos(la2)*np.sin((lo2-lo1)/2)**2
 return float(6371*2*np.arcsin(np.sqrt(h)))

hist=collections.defaultdict(list)
for g in sorted(gr,key=lambda x:(x['game_date'],x['gid'])):
 day=pd.Timestamp(g['game_date']).toordinal()
 sp=g['sport']
 hist[(sp,g['home'])].append((day,g['hs'],g['away_score'],g['home'],True))
 hist[(sp,g['away'])].append((day,g['away_score'],g['hs'],g['home'],False))
hdays={k:[x[0] for x in v] for k,v in hist.items()}

def prior(sp,c,cutoff):
 k=(sp,c);j=bisect.bisect_left(hdays.get(k,[]),cutoff)
 return hist[k][:j] if j else []

def avg(v):
 v=np.asarray(v,float)
 return float(np.average(v,weights=np.exp(-np.arange(len(v))[::-1]/8))) if len(v) else np.nan

# One feature row per game, using the earliest opening time across its markets.
opens=Q[Q.phase=='open'].groupby(['sport','gid']).t.min()
feat=[]
viol=0
for e in EM.itertuples():
 sp=e.sport;gid=str(e.gid)
 ot=opens.get((sp,gid),np.nan)
 gday=pd.Timestamp(e.game_date).toordinal()
 if np.isfinite(ot):
  od=pd.Timestamp(ot,unit='s',tz='UTC').tz_convert('America/New_York').strftime('%Y-%m-%d')
  cutoff=min(gday,pd.Timestamp(od).toordinal())
 else:
  # Untimestamped supplemental opener: conservatively lag by four days.
  cutoff=gday-4
 H=prior(sp,e.home,cutoff);W=prior(sp,e.away,cutoff)
 for z in [H,W]:
  if z and z[-1][0]>=cutoff:viol+=1
 h=H[-10:];w=W[-10:]
 sm,st=SCALE[sp]
 hr=min(gday-H[-1][0],14) if H else np.nan
 ar=min(gday-W[-1][0],14) if W else np.nan
 hpf=avg([x[1] for x in h]);hpa=avg([x[2] for x in h])
 wpf=avg([x[1] for x in w]);wpa=avg([x[2] for x in w])
 # Travel from the venue of the away team's most recent known game.
 prevvenue=LOC.get((sp,W[-1][3])) if W else LOC.get((sp,e.away))
 travel=dist(prevvenue,LOC.get((sp,e.home)))
 tzshift=(LOC[(sp,e.home)][1]-prevvenue[1])/15 if prevvenue is not None and (sp,e.home) in LOC else np.nan
 feat.append(dict(sport=sp,gid=gid,game_key=sp+':'+gid,game_date=e.game_date,
   f_rest_diff=hr-ar,f_home_b2b=float(hr<=1) if np.isfinite(hr) else np.nan,
   f_away_b2b=float(ar<=1) if np.isfinite(ar) else np.nan,
   f_home=0. if e.neutral else 1.,f_travel=travel/1000 if np.isfinite(travel) else np.nan,
   f_tz=tzshift,f_prior_total=(hpf+hpa+wpf+wpa)/2,
   f_prior_margin=((hpf-hpa)-(wpf-wpa))/sm,
   f_prior_offense=(hpf-wpf)/sm,f_prior_defense=(wpa-hpa)/sm,
   f_home_away_form=(avg([x[1]-x[2] for x in H[-20:] if x[4]])-avg([x[1]-x[2] for x in W[-20:] if not x[4]]))/sm,
   f_prior_games=min(len(h),len(w)),feature_cutoff=str(pd.Timestamp.fromordinal(cutoff).date())))
assert viol==0
FT=pd.DataFrame(feat)
save(FT,'features.parquet')

# ---------------- Kalshi early quotes ----------------
C0=pd.read_parquet(B/'contracts.parquet')
C0=C0[(C0.game_date.astype(str)<=MAX)&C0.family.isin(['ML','Spread','Total'])].copy()
XB=pd.read_parquet(B/'crossbook.parquet')
XB=XB[XB.game_date.astype(str)<=MAX].copy()

# Add crossbook contracts not present in the AFL-13 contract stream as separate observations.
QK=pd.read_parquet(B/'quote_events.parquet')
C0=C0.merge(K[['sport','game_key','canonical_tip']],on=['sport','game_key'],how='inner')
QK=QK.merge(C0,on='cid',how='inner')
QK['ask']=QK.ask.astype(float)/10000;QK['bid']=QK.bid.astype(float)/10000

# Extend with crossbook observations, including NFL and moneyline contracts.
extra=pd.DataFrame(dict(cid=-1,t=(pd.to_datetime(XB.quote_ts,utc=True,errors='coerce',format='mixed')-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds(),
 bid=XB.bid,ask=XB.ask,ticker=XB.ticker,side=XB.side,tip=np.nan,hit=XB.hit,game_date=XB.game_date,
 sport=XB.sport,game_key=XB.game_key,family=XB.family,is_forward=True,src=9))
extra=extra.drop(columns=['canonical_tip'],errors='ignore').merge(K[['sport','game_key','canonical_tip']],on=['sport','game_key'],how='inner')
QK=pd.concat([QK,extra],ignore_index=True)
cut=pd.Timestamp('2026-12-27',tz='America/Los_Angeles').timestamp()
QK=QK[(QK.t<QK.canonical_tip)&(QK.t<cut)&QK.ask.between(.02,.98)&QK.bid.between(0,.98)&(QK.bid<=QK.ask)&QK.hit.isin([0,1])].copy()
QK=QK.drop_duplicates(['ticker','side','t'])

# Parse contract orientation.
evmap={(r.sport,str(r.gid)):r for r in EM.itertuples()}
parsed=[]
for r in QK[['sport','game_key','ticker','side','family']].drop_duplicates().itertuples(index=False):
 g=kmap.get(r.game_key)
 if g is None or g not in evmap:continue
 e=evmap[g]
 bits=str(r.ticker).split('-')
 if len(bits)<3:continue
 suf=bits[-1]
 line=np.nan;first=None
 if r.family=='Total':
  try:line=float(suf)-.5;first=True
  except:continue
 elif r.family=='ML':
  line=0.
  if suf in kalshi_codes(r.sport,e.home):first=True
  elif suf in kalshi_codes(r.sport,e.away):first=False
 elif r.family=='Spread':
  m=re.match(r'^([A-Z]+?)(\d+(?:\.\d+)?)$',suf)
  if not m:continue
  c=m.group(1);v=float(m.group(2))-.5
  if c in kalshi_codes(r.sport,e.home):line=-v;first=True
  elif c in kalshi_codes(r.sport,e.away):line=v;first=False
 if first is None:continue
 if str(r.side).lower()=='no':first=not first
 parsed.append(dict(sport=r.sport,game_key=r.game_key,ticker=r.ticker,side=r.side,family=r.family,
   gid=str(g[1]),line=line,first=bool(first)))
P=pd.DataFrame(parsed)
print('kalshi parsed contracts',len(P),'mapped games',len(kmap),flush=True)

# Save Kalshi observations and all relevant sportsbook snapshots for the worker.
KQ=QK.merge(P,on=['sport','game_key','ticker','side','family'],how='inner')
KQ=KQ.rename(columns={'family':'market','canonical_tip':'tipoff'})
KQ=KQ[['sport','gid','game_key','game_date','ticker','side','market','line','first','t','bid','ask','hit','tipoff','src']]
save(KQ,'kalshi.parquet')

kcols=['sport','gid','game_key','game_date','market','bookmaker','line','p1','p2','t','canonical_start']
KD=KD[kcols].copy()
for c in ['market','bookmaker']:KD[c]=KD[c].astype(str)
KD['p1']=KD.p1.astype(float);KD['p2']=KD.p2.astype(float);KD['fair']=KD.p1/(KD.p1+KD.p2)
save(KD,'kalshi_sportsbook.parquet')

inv=pd.concat([pd.read_parquet(p) for p in sorted(B.glob('inventory_*.parquet'))],ignore_index=True)
save(inv,'inventory.parquet')
meta=dict(matching={k:dict(v) for k,v in matchstats.items()},unmatched_examples=dict(unmatched),
 kalshi=dict(canonical_games=len(K),mapped_games=len(kmap),parsed_contracts=len(P),quotes=len(KQ)),
 feature_time_violations=viol,max_game_date=str(Q.game_date.max()))
json.dump(meta,open(OUT/'build_meta.json','w'),indent=1,default=str)
print(json.dumps(meta,default=str)[:5000],flush=True)
