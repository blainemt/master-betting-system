#!/usr/bin/env python3
import os,sys,json,re,collections,unicodedata,warnings
from pathlib import Path
import numpy as np,pandas as pd,pyarrow.parquet as pq
warnings.filterwarnings('ignore')
IN=Path(os.environ['AGENT37_INPUT_DIR']);B=IN/'timing';OUT=Path(os.environ['AGENT37_OUTPUT_DIR']);OUT.mkdir(exist_ok=True,parents=True)
MAX='2026-12-26';CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
CUT=pd.Timestamp('2026-12-27',tz='America/Los_Angeles').timestamp()
MON={m:i+1 for i,m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}
def code_date(s):
 m=re.search(r'(?:^|-)(\d\d)([A-Z]{3})(\d\d)',str(s))
 if not m or m.group(2) not in MON:return None
 return f'20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}'
def sport_of(t):
 t=str(t or '').upper()
 for pre,sp in [('KXNBA','NBA'),('KXNHL','NHL'),('KXNFL','NFL'),('KXNCAAMB','NCAAB'),('KXNCAAB','NCAAB'),('KXNCAAF','NCAAF'),('KXMLB','MLB')]:
  if t.startswith(pre):return sp
 return None
def epoch(s):
 s=pd.Series(s).reset_index(drop=True)
 if pd.api.types.is_numeric_dtype(s):
  v=pd.to_numeric(s,errors='coerce').astype(float)
  return np.where(v>1e12,v/1000,v)
 t=pd.to_datetime(s,utc=True,errors='coerce',format='mixed')
 return (t-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds().to_numpy(float)
def tn(s):
 s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
 s=re.sub(r'\bst\.?\b','state',s)
 return ' '.join(re.sub('[^a-z0-9 ]',' ',s).split())
def jl(n):
 with open(B/n) as f:return [json.loads(l) for l in f if l.strip()]
def et(v):
 return pd.to_datetime(pd.Series(v),unit='s',utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')

C=pd.read_parquet(B/'contracts.parquet')
C=C[C.game_date.astype(str)<=MAX].copy()
assert (C.game_date>='2026-12-27').sum()==0
G=C.groupby(['sport','game_key','game_date'],as_index=False).agg(afl12_tip=('tip','min'),afl12_tip_max=('tip','max'),contracts=('cid','size'))
tick=C[['ticker','game_key','sport','game_date']].drop_duplicates('ticker')
tmap=tick.set_index('ticker').game_key.to_dict()
obs=[]
audit=collections.defaultdict(dict)

def add_ticker(d,source,tip='tip'):
 d=d.copy()
 d['ticker']=d.ticker.astype(str)
 d['game_key']=d.ticker.map(tmap)
 d=d[d.game_key.notna()].copy()
 d['start']=np.asarray(epoch(d[tip]),float)
 d=d[np.isfinite(d.start)].copy()
 d['start']=np.round(d.start/60)*60
 z=d[['game_key','start']].drop_duplicates()
 z['source']=source
 obs.append(z)
 audit[source]=dict(rows=int(len(d)),games=int(z.game_key.nunique()))
 print(source,audit[source],flush=True)

z=C[['game_key','tip']].drop_duplicates().rename(columns={'tip':'start'});z['source']='afl12_contracts';obs.append(z)
audit['afl12_contracts']=dict(rows=len(C),games=int(C.game_key.nunique()))

def read_original(name,cols):
 p=B/name
 parts=[]
 for b in pq.ParquetFile(p).iter_batches(batch_size=100000,columns=cols):
  d=b.to_pandas()
  d=d[d.ticker.astype(str).isin(tmap)]
  if len(d):parts.append(d)
 return pd.concat(parts,ignore_index=True)

d=read_original('original_panel.parquet',['ticker','ts','minutes_to_tip','slate_et','model_source'])
d=d[(d.slate_et.astype(str).str[:10]<=MAX)&~d.model_source.astype(str).str.lower().str.contains('translated')].copy()
d['tip']=epoch(d.ts)+pd.to_numeric(d.minutes_to_tip,errors='coerce').to_numpy()*60
add_ticker(d,'xres037_panel_settled')
d=read_original('original_nfl_candles.parquet',['ticker','kick','date'])
d=d[d.date.astype(str).str[:10]<=MAX]
add_ticker(d,'nfl_pregame_candles','kick')
d=read_original('original_college.parquet',['ticker','scheduled_start_utc','yes_sub_title'])
add_ticker(d,'college_pregame_candles','scheduled_start_utc')
college=collections.defaultdict(set)
for r in d[['ticker','yes_sub_title']].drop_duplicates('ticker').itertuples():
 pp=str(r.ticker).split('-')
 if len(pp)>=3 and isinstance(r.yes_sub_title,str) and (pp[0].endswith('SPREAD') or pp[0].endswith('GAME')):
  code=re.sub(r'\d+(\.\d+)?$','',pp[2]);name=r.yes_sub_title.split(' wins by')[0].strip()
  if code and name:college[(sport_of(r.ticker),tn(name))].add(code)
d=read_original('original_nightly.parquet',['ticker','start_utc','date','fetched_at'])
d=d[d.date.astype(str).str[:10]<=MAX].copy()
ft=epoch(d.fetched_at);st=epoch(d.start_utc)
d=d[np.isfinite(ft)&np.isfinite(st)&(ft<st)&(ft<CUT)]
add_ticker(d,'nightly_game_lines','start_utc')
d=pd.read_parquet(B/'quote_metadata.parquet',columns=['ticker','tip','game_date'])
add_ticker(d[d.game_date.astype(str)<=MAX],'quote_time_log')

mp=json.load(open(B/'team_mapping.json'))
TM=mp['afl4_team_map'];AL=mp['aliases']
def canon(sp,c):return AL.get(sp,{}).get(str(c),str(c))
cache={}
def codes(sp,name):
 key=(sp,str(name))
 if key in cache:return cache[key]
 out=set()
 if sp in TM:
  c=TM[sp].get(name)
  if c is None:
   for k,v in TM[sp].items():
    if tn(k)==tn(name):c=v;break
  if c is None:
   known=set(TM[sp].values())|set(AL.get(sp,{}))|set(AL.get(sp,{}).values())
   if str(name) in known:c=str(name)
  if c is not None:
   cc=canon(sp,c);out={c,cc}|{k for k,v in AL.get(sp,{}).items() if v==cc}
 else:
  nn=tn(name);out=set(college.get((sp,nn),set()))
  if not out:
   opts=[(len(k),v) for (s,k),v in college.items() if s==sp and len(k)>=3 and nn.startswith(k+' ')]
   if opts:
    mx=max(l for l,v in opts)
    for l,v in opts:
     if l==mx:out|=v
 cache[key]=out
 return out

# Build schedule records from pregame sportsbook observations only.
S=[]
def add_sb(d,source):
 if not len(d):return
 d=d.copy()
 d['sport']=d.sport.astype(str).str.upper()
 d['start']=epoch(d['commence'])
 d['snapshot']=epoch(d['snap']) if 'snap' in d else np.nan
 d['game_date']=et(d.start).to_numpy()
 d=d[d.sport.isin(CORE)&np.isfinite(d.start)&d.game_date.notna()&(d.game_date<=MAX)].copy()
 if 'snap' in d:
  d=d[np.isfinite(d.snapshot)&(d.snapshot<d.start)&(d.snapshot<CUT)].copy()
 d['source']=source
 S.append(d[['sport','event_id','game_date','home_team','away_team','start','snapshot','source']])

for n,src in [('event_consensus.parquet','event_odds_consensus'),('snapshot_consensus.parquet','game_snapshots')]:
 d=pd.read_parquet(B/n,columns=['sport','event_id','commence','home_team','away_team','snap'])
 add_sb(d.drop_duplicates(),src)

raw=[];rawcounts=collections.Counter()
for p in sorted((B/'event_odds').rglob('*.parquet')):
 sp=p.parts[-3].upper();kind=p.parts[-2]
 f=pq.ParquetFile(p)
 ct=f.read(columns=['commence_time']).to_pandas()
 if not len(ct):continue
 cv=epoch(ct.commence_time.iloc[:1])[0]
 if not np.isfinite(cv) or et([cv]).iloc[0]>MAX:
  rawcounts['future_or_undated']+=1;continue
 d=f.read(columns=['snapshot_ts','event_id','commence_time','home_team','away_team','bookmaker','market','outcome','point','price']).to_pandas()
 for c in ['bookmaker','market','outcome','point','price']:
  if c not in d:d[c]=np.nan
 # Every event file records a scheduled commence time, including prop-only files.
 meta_rows=d[['snapshot_ts','event_id','commence_time','home_team','away_team']].drop_duplicates().copy()
 meta_rows['sport']=sp;meta_rows['kind']=kind
 meta_rows['bookmaker']=None;meta_rows['market']='schedule_metadata'
 meta_rows['outcome']=None;meta_rows['point']=np.nan;meta_rows['price']=np.nan
 d=d[d.market.isin(['h2h','spreads','totals','alternate_spreads','alternate_totals'])].copy()
 if sp!='NFL':d=d.iloc[:0].copy()
 d['sport']=sp;d['kind']=kind
 raw.extend([meta_rows,d]);rawcounts['used']+=1
RAW=pd.concat(raw,ignore_index=True)
# Prefer main markets; use alternate markets only for NFL games/phases lacking a main market.
for main,alt in [('spreads','alternate_spreads'),('totals','alternate_totals')]:
 have=set(zip(RAW.loc[RAW.market==main,'event_id'],RAW.loc[RAW.market==main,'kind']))
 m=RAW.market==alt
 use=np.array([(e,k) not in have for e,k in zip(RAW.event_id,RAW.kind)],bool)
 RAW=RAW.loc[~m|use].copy()
 RAW.loc[RAW.market==alt,'market']=main
RAW=RAW.reset_index(drop=True)
RAW['commence']=RAW.commence_time;RAW['snap']=RAW.snapshot_ts
add_sb(RAW[['sport','event_id','commence','home_team','away_team','snap']].drop_duplicates(),'event_odds')
for sp in ['nba','nfl','nhl','ncaab','ncaaf']:
 d=pd.read_parquet(B/f'events_{sp}.parquet')
 d['commence']=d.commence_time
 add_sb(d,'odds_api_events')

X=pd.read_parquet(B/'sportsbook_sequences.parquet',columns=['game_key','game_date','sb_ts','commence','sb_source'])
X=X[X.game_date.astype(str)<=MAX].copy()
X['start']=epoch(X.commence);X['snapshot']=epoch(X.sb_ts)
X=X[(X.snapshot<X.start)&(X.snapshot<CUT)]
for src,d in X.groupby('sb_source'):
 z=d[['game_key','start']].drop_duplicates();z['source']='afl12_'+str(src);obs.append(z)
 audit['afl12_'+str(src)]=dict(rows=len(d),games=int(z.game_key.nunique()))

SB=pd.concat(S,ignore_index=True)
for (src),d in SB.groupby('source'):
 audit[src]=dict(rows=len(d),events=int(d[['sport','event_id']].drop_duplicates().shape[0]))

# Official/feature schedules.
sched=[]
def add_sched(sp,d,h,a,start,source):
 if not d or str(d)[:10]>MAX:return
 sched.append(dict(sport=sp,game_date=str(d)[:10],home_team=h,away_team=a,start=start,source=source))
for x in jl('nba_feat.jsonl'):
 add_sched('NBA',x['d'],x['h'],x['a'],float(x['ts']) if x.get('ts') is not None else np.nan,'nba_feat')
for n,src in [('nhl_feat_starts.jsonl','nhl_feat'),('nhl_schedule.jsonl','nhl_official_schedule')]:
 xs=jl(n);v=epoch([x['start'] for x in xs])
 for x,t in zip(xs,v):add_sched('NHL',x['d'],x['h'],x['a'],t,src)
for x in jl('nfl_schedule.jsonl'):
 if x.get('time'):
  t=pd.Timestamp(x['d']+' '+x['time'],tz='America/New_York').timestamp()
  add_sched('NFL',x['d'],x['h'],x['a'],t,'nfl_games_schedule')
cf=jl('cfb_schedule.jsonl')
for x in cf:
 hh=[t for t in x['teams'] if t.get('home')];aa=[t for t in x['teams'] if not t.get('home')]
 if len(hh)==1 and len(aa)==1 and x.get('kickoff'):
  t=pd.Timestamp(x['kickoff'])
  if t.tzinfo is None:t=t.tz_localize('UTC')
  add_sched('NCAAF',x['date'],hh[0]['abbr'],aa[0]['abbr'],t.timestamp(),'cfb_schedule')
SC=pd.DataFrame(sched)
SC=SC[np.isfinite(SC.start)&(SC.game_date<=MAX)].copy()

# Previous identity-only mappings help college matching.
prior=collections.defaultdict(set)
cx=pd.read_parquet(B/'crossbook.parquet',columns=['game_key','game_date','sport','event_id']).drop_duplicates()
cx=cx[cx.game_date.astype(str)<=MAX]
for r in cx.itertuples():
 if pd.notna(r.event_id):prior[r.game_key].add(str(r.event_id))
gc=pd.read_parquet(B/'game_context.parquet',columns=['game_key','game_date','event_id'])
for r in gc[gc.game_date.astype(str)<=MAX].itertuples():
 if pd.notna(r.event_id):prior[r.game_key].add(str(r.event_id))

def suffix(gk):
 s=gk.split(':',1)[1]
 s=re.sub(r'^\d\d[A-Z]{3}\d\d','',s)
 return s

# Index games by sport/date.
gi=collections.defaultdict(list)
for r in G.itertuples():gi[(r.sport,r.game_date)].append(r.game_key)

def match_records(D,kind):
 U=D[['sport','game_date','home_team','away_team']+(['event_id'] if 'event_id' in D else [])].drop_duplicates()
 out=[]
 event_games=collections.defaultdict(set)
 if 'event_id' in D:
  for gk,es in prior.items():
   for e in es:event_games[e].add(gk)
 gdate=G.set_index('game_key').game_date.to_dict()
 gsport=G.set_index('game_key').sport.to_dict()
 for r in U.to_dict('records'):
  sp=r['sport'];found=set()
  if kind=='sb':
   for gk in event_games.get(str(r.get('event_id')),[]):
    if gsport.get(gk)==sp and abs((pd.Timestamp(gdate[gk])-pd.Timestamp(r['game_date'])).days)<=1:found.add(gk)
  if not found:
   hs=codes(sp,r['home_team']);aws=codes(sp,r['away_team'])
   if sp=='NCAAF':
    hs=hs|{str(r['home_team'])};aws=aws|{str(r['away_team'])}
   pairs={a+h for a in aws for h in hs}
   for off in [0,-1,1]:
    dd=(pd.Timestamp(r['game_date'])+pd.Timedelta(days=off)).strftime('%Y-%m-%d')
    if dd>MAX:continue
    cand=[]
    for gk in gi.get((sp,dd),[]):
     sf=suffix(gk)
     if sf in pairs or re.sub(r'^\d{4}','',sf) in pairs:cand.append(gk)
    if len(cand)==1:
     found.add(cand[0]);break
    if len(cand)>1:break
  for gk in found:
   rr=dict(r);rr['game_key']=gk;out.append(rr)
 return pd.DataFrame(out)

M=match_records(SB,'sb')
keys=['sport','game_date','home_team','away_team','event_id']
J=SB.merge(M,on=keys,how='inner')
for src,d in J.groupby('source'):
 z=d[['game_key','start']].drop_duplicates();z['source']=src;obs.append(z)
 audit[src]['matched_games']=int(z.game_key.nunique())
M2=match_records(SC,'schedule')
J2=SC.merge(M2,on=['sport','game_date','home_team','away_team'],how='inner')
for src,d in J2.groupby('source'):
 z=d[['game_key','start']].drop_duplicates();z['source']=src;obs.append(z)
 audit[src]=dict(rows=int((SC.source==src).sum()),matched_games=int(z.game_key.nunique()))

# NHL feature files without timestamps: record date/team coverage only.
nhl=jl('nhl_feat.jsonl')+jl('nhl_g_2026.jsonl')
audit['nhl_feat_game_jsonl']=dict(rows=len(nhl),note='Date and teams only; no start timestamp. NHL start timestamps taken from ppa004_cache/nhl_features.parquet start_dt.')

O=pd.concat(obs,ignore_index=True).drop_duplicates()
O=O.merge(G[['game_key','sport','game_date']],on='game_key',how='inner')
O=O[O.game_date<=MAX].copy()
assert (O.game_date>='2026-12-27').sum()==0

independent={'event_odds','event_odds_consensus','game_snapshots','odds_api_events','afl12_event_odds','afl12_game_snapshots','nba_feat','nhl_feat','nhl_official_schedule','nfl_games_schedule','cfb_schedule'}
sportsbooks={'event_odds','event_odds_consensus','game_snapshots','odds_api_events','afl12_event_odds','afl12_game_snapshots'}
rows=[]
groups={k:d for k,d in O.groupby('game_key')}
for g in G.itertuples():
 d=groups[g.game_key]
 # Discard only grossly implausible timestamps (more than 2 days from the game date).
 base=pd.Timestamp(g.game_date,tz='America/New_York').timestamp()
 plausible=(d.start>=base-86400)&(d.start<=base+2*86400)
 dd=d[plausible]
 if not len(dd):dd=d
 ind=dd[dd.source.isin(independent)]
 sb=dd[dd.source.isin(sportsbooks)]
 vals=dd.start.to_numpy(float)
 # Conservative canonical cutoff: earliest plausible recorded scheduled start.
 canonical=float(vals.min())
 rounded=np.round(dd.start/60)*60
 counts=dd.assign(v=rounded).groupby('v').source.nunique().sort_index()
 consensus=float(counts[counts==counts.max()].index.min())
 rows.append(dict(sport=g.sport,game_key=g.game_key,game_date=g.game_date,
   canonical_tipoff_utc=pd.to_datetime(canonical,unit='s',utc=True),
   canonical_tip=canonical,afl12_tip=float(g.afl12_tip),
   independent_tip=float(ind.start.min()) if len(ind) else np.nan,
   sportsbook_tip=float(sb.start.min()) if len(sb) else np.nan,
   consensus_tip=consensus,latest_recorded_tip=float(vals.max()),
   spread_minutes=float((vals.max()-vals.min())/60),
   conflict=bool(vals.max()-vals.min()>60),
   n_sources=int(dd.source.nunique()),n_independent_sources=int(ind.source.nunique()),
   implausible_source_values=int((~plausible).sum()),
   resolution='earliest_plausible_scheduled_start',
   sources=','.join(sorted(dd.source.unique()))))
K=pd.DataFrame(rows)
assert K.game_key.is_unique and len(K)==len(G)
assert (K.game_date<='2026-12-26').all()
K.to_parquet(OUT/'canonical_tipoff_utc.parquet',index=False,compression='zstd')
O.to_parquet(OUT/'tipoff_sources.parquet',index=False,compression='zstd')

# Preserve actual NFL sportsbook prices for track 2.
N=RAW[RAW.sport=='NFL'].copy()
N['commence_epoch']=epoch(N.commence_time);N['snapshot_epoch']=epoch(N.snapshot_ts)
N['game_date']=et(N.commence_epoch).to_numpy()
N=N[(N.game_date<=MAX)&(N.snapshot_epoch<N.commence_epoch)&(N.snapshot_epoch<CUT)].copy()
N=N[['sport','kind','game_date','event_id','commence_epoch','snapshot_epoch','home_team','away_team','bookmaker','market','outcome','point','price']]
N.to_parquet(OUT/'nfl_event_odds.parquet',index=False,compression='zstd')

# Compact sportsbook event table for other staging/model joins.
E=SB.groupby(['sport','event_id','game_date','home_team','away_team'],as_index=False).start.min()
E.to_parquet(OUT/'sportsbook_events.parquet',index=False,compression='zstd')

summary=dict(games=len(K),contracts=len(C),conflicts=int(K.conflict.sum()),
 by_sport={sp:dict(games=len(d),conflicts=int(d.conflict.sum()),independent=int((d.n_independent_sources>0).sum()),
   changed_from_afl12=int((d.canonical_tip<d.afl12_tip-1).sum())) for sp,d in K.groupby('sport')},
 sources=dict(audit),raw_event_files=dict(rawcounts),max_date=str(K.game_date.max()),
 player_feature_audit=json.load(open(B/'ext007_schema_audit.json')))
json.dump(summary,open(OUT/'timing_staging.json','w'),indent=2,default=str)
print(json.dumps(summary,default=str),flush=True)
