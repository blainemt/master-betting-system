#!/usr/bin/env python3
"""AFL-22 research/paper-only worker."""
import os,sys,json,math,argparse,collections,hashlib,warnings
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import ndtr,ndtri
from scipy import stats
warnings.filterwarnings('ignore')
IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'));OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'))
OUT.mkdir(parents=True,exist_ok=True)
ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=int(os.environ.get('AGENT37_SHARD_INDEX','0')))
SHARD=ap.parse_args().shard
MAX='2026-12-26'
SPORTS=['NBA','NFL','NHL','MLB']
SHARP=['pinnacle','circasports','circa','bookmaker','bookmakereu','betonlineag','lowvig']
SOFT=['draftkings','fanduel','betmgm','williamhill_us','fanatics','betrivers','espnbet']
SIG={'NFL':{'Total':13.5,'Spread':13.5},'NBA':{'Total':18.,'Spread':12.},
     'NHL':{'Total':2.3,'Spread':2.3},'MLB':{'Total':4.5,'Spread':4.4}}
CHECKS={};LEDGER=[];DETAILS={}
def find(n):
 h=sorted(IN.rglob(n))
 if not h:raise FileNotFoundError(n)
 return h[0]
def clean(o):
 if isinstance(o,dict):return {str(k):clean(v) for k,v in o.items()}
 if isinstance(o,(list,tuple)):return [clean(v) for v in o]
 if isinstance(o,np.ndarray):return clean(o.tolist())
 if isinstance(o,(np.integer,)):return int(o)
 if isinstance(o,(np.bool_,)):return bool(o)
 if isinstance(o,(float,np.floating)):return float(o) if np.isfinite(o) else None
 if o is pd.NA or o is pd.NaT:return None
 return o
def dump(n,o):
 (OUT/n).write_text(json.dumps(clean(o),indent=2,allow_nan=False))
PREPATH=find('preregistration.json');PRE=json.load(open(PREPATH))
assert len(PRE['primary_hypotheses'])<=6
PMAP={h['label']:h['id'] for h in PRE['primary_hypotheses']}
def read(n,cols=None,filters=None):
 d=pd.read_parquet(find(n),columns=cols,filters=filters)
 for c in d:
  if isinstance(d[c].dtype,pd.CategoricalDtype):d[c]=d[c].astype(object)
 for c in ['game_date','date_min','date_max','placed_date','eval_date','history_date','feature_cutoff']:
  if c in d:
   v=d[c].dropna().astype(str).str[:10];bad=int((v>='2026-12-27').sum())
   assert bad==0,(n,c,bad)
   assert d[c].notna().all() or c!='game_date',(n,'missing game date')
   CHECKS[n+':'+c]=dict(rows=len(d),max=str(v.max()) if len(v) else None,rows_ge_2026_12_27=bad)
 if 'game_date' in d:d['game_date']=d.game_date.astype(str).str[:10]
 if 'sport' in d:assert set(d.sport.dropna().astype(str))<=set(SPORTS+['NCAAB','NCAAF'])
 return d

import functools
@functools.lru_cache(maxsize=200000)
def shift(p,sp,mk,a,b):
 if abs(a-b)<1e-10:return float(p)
 adv=(a-b) if mk=='Total' else (b-a)
 p=min(max(float(p),1e-5),1-1e-5)
 return float(ndtr(ndtri(p)+adv/SIG[sp][mk]))

def consensus(qs,sp,mk):
 if not qs:return None
 # Anchor on the most common line; translate every quote to that line.
 cnt=collections.Counter(q['line'] for q in qs)
 med=float(np.median([q['line'] for q in qs]))
 line=min(cnt,key=lambda l:(-cnt[l],abs(l-med),l))
 vals=[shift(q['fair'],sp,mk,q['line'],line) for q in qs]
 return dict(line=float(line),fair=float(np.median(vals)),t=float(qs[0]['t']),
             u=min([q['u'] for q in qs if np.isfinite(q['u'])],default=np.nan))

def sharp_pair(e,d,sp,mk):
 es={q['bookmaker']:q for q in e if q['bookmaker'] in SHARP}
 ds={q['bookmaker']:q for q in d if q['bookmaker'] in SHARP}
 if 'pinnacle' in es and 'pinnacle' in ds:
  return consensus([es['pinnacle']],sp,mk),consensus([ds['pinnacle']],sp,mk),'pinnacle'
 common=sorted(set(es)&set(ds))
 if common:
  return consensus([es[b] for b in common],sp,mk),consensus([ds[b] for b in common],sp,mk),'sharp_fallback'
 return None,None,None

def sharp(qs,sp,mk,fallback=False):
 p=[q for q in qs if q['bookmaker']=='pinnacle']
 if p:return consensus(p,sp,mk)
 s=[q for q in qs if q['bookmaker'] in SHARP]
 if s:return consensus(s,sp,mk)
 if fallback:
  s=[q for q in qs if q['bookmaker'] in SOFT]
  if s:return consensus(s,sp,mk)
 return None

def choose(qs,first,ref,sp,mk,mode,exact=None):
 opts=[]
 for q in qs:
  b=q['bookmaker']
  if mode in ('soft_best','soft_median') and b not in SOFT:continue
  if mode=='pinnacle_lowvig' and b not in SHARP:continue
  if exact is not None:
   side_line=q['line'] if first or mk=='Total' else -q['line']
   if abs(side_line-exact)>1e-9:continue
  if abs(q['line']-ref['line'])/SIG[sp][mk]>.35:continue
  p=shift(ref['fair'],sp,mk,ref['line'],q['line'])
  if not first:p=1-p
  price=float(q['p1'] if first else q['p2'])
  opts.append((p/price-1,b,q,price,p))
 if not opts:return None
 opts.sort(key=lambda x:(-x[0],x[1]))
 if mode=='soft_median':return opts[(len(opts)-1)//2]
 if mode=='pinnacle_lowvig':
  pin=[o for o in opts if o[1]=='pinnacle']
  if pin:return pin[0]
  return min(opts,key=lambda o:(o[2]['p1']+o[2]['p2'],-o[0],o[1]))
 return opts[0]

def settle(g,mk,first,opt,ref,close,entry_t):
 _,b,q,price,p=opt
 line=float(q['line'])
 v=(g['hs']+g['away_score']-line) if mk=='Total' else (g['hs']-g['away_score']+line)
 if not first:v=-v
 result=0 if abs(v)<1e-9 else (1 if v>0 else -1)
 payout=1/price if result==1 else (1. if result==0 else 0.)
 clv=close_ev=line_clv=np.nan
 if close is not None and close['t']>entry_t:
  cp=shift(close['fair'],mk=mk,sp=g['sport'],a=close['line'],b=line)
  if not first:cp=1-cp
  clv=cp-p;close_ev=cp/price-1
  diff=close['line']-line
  line_clv=diff if mk=='Total' else -diff
  if not first:line_clv=-line_clv
 return dict(uid=g['uid'],sport=g['sport'],game_date=g['game_date'],season=int(g['season']),market=mk,
             first=bool(first),book=b,line=line,price=price,t=float(entry_t),result=result,payout=float(payout),
             profit=float(payout-1),clv=float(clv),close_ev=float(close_ev),line_clv=float(line_clv))

def cluster(y,labels):
 y=np.asarray(y,float);n=len(y)
 if n<3:return None,None
 codes,uni=pd.factorize(pd.Series(labels).astype(str),sort=False);g=len(uni)
 if g<2:return None,None
 m=float(y.mean());sums=np.bincount(codes,weights=(y-m)/n,minlength=g)
 se=math.sqrt(float((sums**2).sum())*g/(g-1))
 if se<=1e-14:return None,None
 t=m/se
 return float(t),float(2*stats.t.sf(abs(t),g-1))

def avg(d,c,scale=1.):
 if not len(d) or c not in d:return None
 v=pd.to_numeric(d[c],errors='coerce').to_numpy(float);v=v[np.isfinite(v)]
 return float(v.mean()*scale) if len(v) else None

def subset(d,scope='forward',sport='ALL',season=None):
 if not len(d):return d
 m=np.ones(len(d),bool)
 if scope=='forward':m&=d.season.to_numpy()>=2024
 elif scope=='train':m&=d.season.to_numpy()<=2023
 elif scope!='all':raise ValueError(scope)
 if sport!='ALL':m&=d.sport.to_numpy()==sport
 if season is not None:m&=d.season.to_numpy()==season
 return d.loc[m].reset_index(drop=True)

def record(track,label,d,scope='forward',sport='ALL',market='All',kind='strategy',**extra):
 key=f'{track}|{label}'
 pid=PMAP.get(key)
 if len(d):
  assert not d.duplicated(['uid','market']).any(),key
  assert int((d.game_date.astype(str)>='2026-12-27').sum())==0
 r=dict(version='AFL-22',track=track,shard=SHARD,hypothesis=key,primary=bool(pid),primary_id=pid,
        testing_family='primary_preregistered' if pid else 'exploratory_diagnostic',description=label,
        scope=scope,sport=sport,market=market,kind=kind,shadow=bool(sport=='NCAAB'),forward=scope=='forward',
        n=int(len(d)),games=int(d.uid.nunique()) if len(d) else 0,dates=int(d.game_date.nunique()) if len(d) else 0,
        roi=None,effect=None,t_game=None,t_date=None,p_game=None,p_date=None,p_conservative=None,
        ex_top=None,lodo_min=None,lodo_max=None,profit=None,stake=None,max_game_date=None,
        clv_pp=None,clv_t_game=None,clv_t_date=None,close_ev=None)
 if len(d):
  y=d.profit.to_numpy(float);tg,pg=cluster(y,d.uid);td,pdt=cluster(y,d.game_date)
  top=int(np.argmax(d.payout.to_numpy(float)));keep=np.ones(len(d),bool);keep[top]=False
  a=pd.DataFrame({'d':d.game_date,'y':y}).groupby('d').y.agg(['sum','count'])
  lo=((y.sum()-a['sum'])/(len(y)-a['count']).replace(0,np.nan)).dropna()
  c=d[np.isfinite(d.clv.to_numpy(float))]
  cg,_=cluster(c.clv.to_numpy(float),c.uid);cd,_=cluster(c.clv.to_numpy(float),c.game_date)
  cv=c.clv.to_numpy(float)
  wins=int((d.result==1).sum());loss=int((d.result==-1).sum());push=int((d.result==0).sum())
  r.update(roi=float(y.mean()),effect=float(y.mean()),t_game=tg,t_date=td,p_game=pg,p_date=pdt,
    p_conservative=max(pg,pdt) if pg is not None and pdt is not None else None,
    profit=float(y.sum()),stake=float(len(d)),ex_top=float(y[keep].mean()) if keep.any() else None,
    lodo_min=float(lo.min()) if len(lo) else None,lodo_max=float(lo.max()) if len(lo) else None,
    wins=wins,losses=loss,pushes=push,hit_rate=wins/(wins+loss) if wins+loss else None,
    mean_implied_probability=float(d.price.mean()),
    brier=float(np.mean((d.loc[d.result!=0,'price']-(d.loc[d.result!=0,'result']==1).astype(float))**2)) if wins+loss else None,
    clv_n=int(len(c)),clv_pp=avg(d,'clv',100),clv_t_game=cg,clv_t_date=cd,
    close_ev=avg(d,'close_ev'),line_clv=avg(d,'line_clv'),
    continuation_rate=float((cv>1e-9).mean()) if len(cv) else None,
    reversion_rate=float((cv< -1e-9).mean()) if len(cv) else None,
    unchanged_rate=float((np.abs(cv)<=1e-9).mean()) if len(cv) else None,
    max_game_date=str(d.game_date.max()),min_game_date=str(d.game_date.min()),
    positive_seasons=int(sum(v>0 for v in d.groupby('season').profit.mean())),
    seasons=int(d.season.nunique()))
 r.update(extra)
 if len(d) and scope=='all' and '|season=' not in label:
  r['seasonal']={str(int(se)):dict(n=int(len(z)),roi=float(z.profit.mean()),profit=float(z.profit.sum()),clv_pp=avg(z,'clv',100)) for se,z in d.groupby('season')}
 LEDGER.append(clean(r));return r


import re,unicodedata,gc
from datetime import date

def frame(rows):
 if rows:return pd.DataFrame(rows)
 return pd.DataFrame(columns=['uid','sport','game_date','season','market','first','book','line','price','t','result','payout','profit','clv','close_ev','line_clv'])

MODES=['all_best','pinnacle_lowvig','soft_median','soft_best']
T1_SPREAD=['rest_diff_2','rest_diff_3','home_rested','road_tired','road_rested_2','road_b2b','road_b2b_3in4','altitude_b2b']
T1_UNDER=['road_b2b','road_b2b_3in4','road_3in4','road_4in6','altitude_b2b','both_tired','any_road_tired','rest_diff_3']
MOVES={'line1':('line',1.),'line1.5':('line',1.5),'line2':('line',2.),'prob3':('prob',.03),'prob4':('prob',.04),'prob5':('prob',.05)}

def build_tests():
 tests=[]
 def add(track,scope,sport,mk,sig,phase,mode,season=None):
  label=f'{scope}|{sport}|{mk}|{sig}|{phase}|{mode}'
  if season is not None:label+=f'|season={season}'
  tests.append(dict(track=track,label=label,key=track+'|'+label,scope=scope,sport=sport,mk=mk,sig=sig,phase=phase,mode=mode,season=season))
 for scope in ['forward','all']:
  for sp in ['NBA','NHL']:
   for mk,fs in [('Spread',T1_SPREAD),('Total',T1_UNDER)]:
    for f in fs:
     for mode in MODES:add('T1',scope,sp,mk,f,'early',mode)
  for mk,fs in [('Spread',['rest_diff_2','rest_diff_3','home_rested','road_tired','road_b2b','road_b2b_3in4','altitude_b2b']),('Total',['road_b2b','both_tired','any_road_tired'])]:
   for f in fs:
    for mode in (MODES if f in ['rest_diff_2','rest_diff_3','road_b2b'] else ['all_best']):
     add('T1',scope,'ALL',mk,f,'early',mode)
 for se in range(2021,2027):
  for sp in ['NBA','NHL']:
   for mk,f in [('Spread','rest_diff_2'),('Spread','rest_diff_3'),('Spread','road_b2b'),('Total','road_b2b'),('Total','both_tired')]:
    add('T1','all',sp,mk,f,'early','all_best',se)
 for scope in ['forward','all']:
  for source in ['sharp','consensus']:
   for move in MOVES:
    for mk in ['Total','Spread']:
     for mode in ['all_best','soft_median']:
      add('T2',scope,'ALL',mk,source+':'+move,'delayed',mode)
     for sp in SPORTS:
      if scope=='forward' or move in ['line1','prob3']:
       add('T2',scope,sp,mk,source+':'+move,'delayed','all_best')
 # Median soft-book execution by sport for representative thresholds.
 for source in ['sharp','consensus']:
  for move in ['line1','prob3']:
   for mk in ['Total','Spread']:
    for sp in SPORTS:
     add('T2','forward',sp,mk,source+':'+move,'delayed','soft_median')
 for se in range(2020,2027):
  for mk in ['Total','Spread']:
   for source,move in [('sharp','prob3'),('sharp','line1'),('consensus','prob3')]:
    add('T2','all','ALL',mk,source+':'+move,'delayed','all_best',se)
 for scope in ['forward','all']:
  for phase in ['early','close']:
   for sp in ['ALL']+SPORTS:
    for f in ['home_dog','home_dog_1_4.5','home_dog_5plus']:
     add('T3',scope,sp,'Spread',f,phase,'all_best')
   for sp,ks in [('NBA',[10,12]),('NFL',[7,10])]:
    for k in ks:add('T3',scope,sp,'Spread',f'favorite_{k}',phase,'all_best')
   for sp in ['ALL']+SPORTS:
    for dec in ['top','bottom']:
     for side in ['over','under']:
      add('T3',scope,sp,'Total',f'{dec}_decile_{side}',phase,'all_best')
   for k in [3,7]:
    for x in [-(k-.5),-(k+.5),(k+.5),(k-.5)]:
     add('T3',scope,'NFL','Spread',f'key_{x:+.1f}',phase,'all_best')
 # Lower-cost median benchmark for structural baselines.
 for phase in ['early','close']:
  for mk,f in [('Spread','home_dog'),('Spread','home_dog_1_4.5'),('Spread','home_dog_5plus'),
               ('Total','top_decile_over'),('Total','top_decile_under'),('Total','bottom_decile_over'),('Total','bottom_decile_under')]:
   add('T3','forward','ALL',mk,f,phase,'soft_median')
  for sp,ks in [('NBA',[10,12]),('NFL',[7,10])]:
   for k in ks:add('T3','forward',sp,'Spread',f'favorite_{k}',phase,'soft_median')
 for se in range(2020,2027):
  for mk,f in [('Spread','home_dog'),('Total','top_decile_under'),('Total','bottom_decile_over')]:
   for phase in ['early','close']:add('T3','all','ALL',mk,f,phase,'all_best',se)
 keys=[t['key'] for t in tests]
 assert len(keys)==len(set(keys))
 return tests

def assignments(tests):
 out={i:[] for i in range(36)}
 for tr,lo,hi in [('T1',0,15),('T2',16,27),('T3',28,35)]:
  ts=[t for t in tests if t['track']==tr]
  # Group identical betting rules so shards reuse cached bets.
  groups=collections.defaultdict(list)
  for t in ts:groups[(t['mk'],t['sig'],t['phase'],t['mode'])].append(t)
  load={i:0 for i in range(lo,hi+1)}
  for key,g in sorted(groups.items(),key=lambda kv:(-len(kv[1]),str(kv[0]))):
   i=min(load,key=lambda j:(load[j],j));out[i].extend(g);load[i]+=len(g)
 return out

def norm(x):
 x=unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode().lower()
 return re.sub(r'[^a-z0-9]+',' ',x.replace('&',' and ').replace("'",'')).strip()

def fatigue(games):
 AL=json.load(open(find('team_aliases.json')))['alias']
 for sp,m in json.load(open(find('team_aliases18.json'))).items():AL.setdefault(sp,{}).update(m)
 FIX={'NBA':{'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','WSH':'WAS','PHO':'PHX','UTAH':'UTA'},
      'NHL':{'LAK':'LA','NJD':'NJ','SJS':'SJ','TBL':'TB','WAS':'WSH','UTAH':'UTA'}}
 cache={}
 def team(sp,x):
  k=(sp,str(x))
  if k not in cache:
   v=AL.get(sp,{}).get(norm(x),str(x));cache[k]=FIX.get(sp,{}).get(v,v)
  return cache[k]
 def season(d):
  y=int(d[:4]);m=int(d[5:7]);return y if m>=8 else y-1
 schedule=set()
 for n in ['public_scores.parquet','planned_scores.parquet','events.parquet']:
  d=read(n,cols=['sport','game_date','home','away'],filters=[('sport','in',['NBA','NHL'])])
  for r in d.itertuples(index=False):
   schedule.add((r.sport,r.game_date,team(r.sport,r.home),team(r.sport,r.away)))
 for g in games.values():
  schedule.add((g['sport'],g['game_date'],g['home'],g['away']))
 appearances=collections.defaultdict(set)
 for sp,ds,h,a in schedule:
  se=season(ds);day=date.fromisoformat(ds).toordinal()
  appearances[(sp,se,h)].add(day);appearances[(sp,se,a)].add(day)
 import bisect
 appearances={k:sorted(v) for k,v in appearances.items()}
 out={}
 for uid,g in games.items():
  sp=g['sport'];day=date.fromisoformat(g['game_date']).toordinal();tf={}
  for side in ['home','away']:
   h=appearances.get((sp,int(g['season']),g[side]),[])
   i=bisect.bisect_left(h,day)
   prev=h[i-1] if i else None
   assert prev is None or prev<day
   gap=day-prev if prev is not None else None
   n4=1+i-bisect.bisect_left(h,day-3)
   n6=1+i-bisect.bisect_left(h,day-5)
   tf[side]=dict(gap=gap,b2b=gap==1,three=n4>=3,four=n6>=4,prev=prev)
   tf[side]['tired']=bool(tf[side]['b2b'] or tf[side]['three'] or tf[side]['four'])
  H=tf['home'];A=tf['away'];f={}
  diff=None
  if H['gap'] is not None and A['gap'] is not None:
   diff=min(H['gap'],7)-min(A['gap'],7)
  # Spread direction: 1 home, -1 away, 0 no spread bet. Presence means active for totals.
  if diff is not None:
   direction=1 if diff>0 else -1 if diff<0 else 0
   for k in [2,3]:
    if abs(diff)>=k:f[f'rest_diff_{k}']=direction
   if diff>0 and H['gap']>=3:f['home_rested']=1
   if diff<=-2:f['road_rested_2']=-1
  if A['tired'] and not H['tired']:f['road_tired']=1
  # Spread bets on road fatigue require the home team not to be on a back-to-back.
  road_dir=1 if not H['b2b'] else 0
  if A['b2b']:
   f['road_b2b']=road_dir
   if A['three']:f['road_b2b_3in4']=road_dir
   if (sp=='NBA' and g['home'] in ['DEN','UTA']) or (sp=='NHL' and g['home'] in ['COL','UTA']):
    f['altitude_b2b']=road_dir
  if A['three']:f['road_3in4']=0
  if A['four']:f['road_4in6']=0
  if A['tired'] and H['tired']:f['both_tired']=0
  if A['tired']:f['any_road_tired']=0
  out[uid]=f
 DETAILS['schedule']=dict(unique_schedule_games=len(schedule),feature_counts=dict(collections.Counter(k for f in out.values() for k in f)))
 # Verify overlap with AFL-21 rest-difference definitions.
 old=read('schedule21.parquet')
 old=old[old.feature.isin(['rest_diff_2','rest_diff_3'])]
 mism=0;checked=0
 oldmap={(r.uid,r.feature):int(r.direction) for r in old.itertuples(index=False) if r.uid in games}
 for uid,f in out.items():
  for k in ['rest_diff_2','rest_diff_3']:
   checked+=1
   if oldmap.get((uid,k),0)!=f.get(k,0):mism+=1
 DETAILS['schedule']['afl21_rest_comparison']=dict(checked=checked,mismatches=mism)
 return out

def reference(qs,sp,mk):
 s=sharp(qs,sp,mk,fallback=True)
 return s if s is not None else consensus(qs,sp,mk)

def movement(e,d,sp,mk,source):
 if source=='sharp':
  a,b,_=sharp_pair(e,d,sp,mk)
 else:
  es={q['bookmaker']:q for q in e};ds={q['bookmaker']:q for q in d}
  common=sorted(set(es)&set(ds))
  if not common:return None
  a=consensus([es[b] for b in common],sp,mk);b=consensus([ds[b] for b in common],sp,mk)
 if a is None or b is None:return None
 dp=shift(b['fair'],sp,mk,b['line'],a['line'])-a['fair']
 dl=(b['line']-a['line']) if mk=='Total' else (a['line']-b['line'])
 return dp,dl

def main():
 for n,h in PRE['input_sha256'].items():
  hits=sorted(IN.rglob(n))
  if hits:assert hashlib.sha256(hits[0].read_bytes()).hexdigest()==h,n
 tests=build_tests()
 assert len(tests)==PRE['planned_betting_tests']
 assigned=assignments(tests)[SHARD]
 assert assigned
 track='T1' if SHARD<16 else 'T2' if SHARD<28 else 'T3'
 sports=['NBA','NHL'] if track=='T1' else SPORTS
 import pyarrow.parquet as pq
 FULL_CHECKS={}
 for f in sorted(IN.rglob('*.parquet')):
  pf=pq.ParquetFile(f)
  if 'game_date' in pf.schema_arrow.names:
   v=pf.read(columns=['game_date']).column('game_date').to_pandas().astype(str).str[:10]
   bad=int((v>='2026-12-27').sum());assert bad==0,(f.name,bad)
   FULL_CHECKS[f.name]=dict(rows=int(len(v)),max=str(v.max()),rows_ge_2026_12_27=bad)
   del v
 DETAILS['full_file_date_checks']=FULL_CHECKS
 G=read('games21.parquet',filters=[('sport','in',sports)])
 assert G.uid.is_unique
 games={g['uid']:g for g in G.to_dict('records')}
 cols=['uid','sport','market','phase','bookmaker','line','p1','p2','t','u','fair','canonical_start','game_date']
 Q=read('quotes21.parquet',cols=cols,filters=[('sport','in',sports)])
 assert (Q.t<Q.canonical_start).all()
 assert ((Q.u.isna())|(Q.u<=Q.t)).all()
 assert Q.p1.between(.001,.999).all() and Q.p2.between(.001,.999).all()
 assert Q.uid.isin(set(games)).all()
 data=collections.defaultdict(dict)
 for uid,mk,ph,b,line,p1,p2,t,u,fair in Q[['uid','market','phase','bookmaker','line','p1','p2','t','u','fair']].itertuples(index=False,name=None):
  data[(uid,mk)].setdefault(ph,[]).append(dict(bookmaker=sys.intern(b),line=float(line),p1=float(p1),p2=float(p2),t=float(t),u=float(u),fair=float(fair)))
 del Q;gc.collect()
 for ph in data.values():
  ts=[ph[p][0]['t'] for p in ['early','delayed','close'] if p in ph]
  assert all(a<b for a,b in zip(ts,ts[1:]))
  for qs in ph.values():assert all(q['t']==qs[0]['t'] for q in qs)

 refs={}
 def ref(uid,mk,phase):
  k=(uid,mk,phase)
  if k not in refs:
   qs=data.get((uid,mk),{}).get(phase)
   refs[k]=reference(qs,games[uid]['sport'],mk) if qs else None
  return refs[k]

 F=fatigue(games) if track=='T1' else {}
 moves={};deciles={}
 if track=='T2':
  audit=collections.Counter()
  for (uid,mk),ph in data.items():
   if 'early' not in ph or 'delayed' not in ph:continue
   g=games[uid];dt=ph['delayed'][0]['t']
   e=[q for q in ph['early'] if np.isfinite(q['u']) and q['u']<dt]
   d=[q for q in ph['delayed'] if np.isfinite(q['u']) and q['u']<dt]
   for source in ['sharp','consensus']:
    m=movement(e,d,g['sport'],mk,source)
    if m is not None:moves[(uid,mk,source)]=m;audit[source]+=1
  DETAILS['movement_coverage']=dict(audit)
 if track=='T3':
  for sp in SPORTS:
   vals=[ref(uid,'Total','early')['line'] for uid,g in games.items()
         if g['sport']==sp and g['season']<=2023 and ref(uid,'Total','early') is not None]
   assert len(vals)>=30
   deciles[sp]=dict(low=float(np.quantile(vals,.1)),high=float(np.quantile(vals,.9)),train_n=len(vals))
  DETAILS['deciles']=deciles

 cache={}
 def build(t):
  mk=t['mk'];sig=t['sig'];phase=t['phase'];mode=t['mode']
  key=(mk,sig,phase,mode)
  if key in cache:return cache[key]
  rows=[]
  for (uid,m),ph in data.items():
   if m!=mk or phase not in ph:continue
   g=games[uid];sp=g['sport'];qs=ph[phase];exact=None
   first=None
   if track=='T1':
    f=F[uid]
    if sig not in f:continue
    if mk=='Spread':
     if f[sig]==0:continue
     first=f[sig]==1
    else:first=False
   elif track=='T2':
    source,move=sig.split(':');mv=moves.get((uid,mk,source))
    if mv is None:continue
    typ,th=MOVES[move];val=mv[1] if typ=='line' else mv[0]
    if abs(val)+1e-12<th:continue
    first=not(val>0)
   else:
    rr=ref(uid,mk,phase)
    if rr is None:continue
    line=rr['line']
    if sig=='home_dog':
     if line>0:first=True
    elif sig=='home_dog_1_4.5':
     if 1<=line<=4.5:first=True
    elif sig=='home_dog_5plus':
     if line>=5:first=True
    elif sig.startswith('favorite_'):
     k=float(sig.split('_')[1])
     if sp=='NBA' and k in [10,12] or sp=='NFL' and k in [7,10]:
      if line<=-k:first=True
      elif line>=k:first=False
    elif '_decile_' in sig:
     dec,_,side=sig.split('_')
     hit=line>=deciles[sp]['high'] if dec=='top' else line<=deciles[sp]['low']
     if hit:first=side=='over'
    elif sig.startswith('key_'):
     if sp=='NFL':
      exact=float(sig[4:])
      if abs(line-exact)<1e-9:first=True
      elif abs(-line-exact)<1e-9:first=False
    if first is None:continue
   rr=ref(uid,mk,phase)
   if rr is None:continue
   opt=choose(qs,first,rr,sp,mk,mode,exact=exact)
   if opt is None:continue
   close=ref(uid,mk,'close') if phase!='close' else None
   r=settle(g,mk,first,opt,rr,close,qs[0]['t'])
   r['vig']=float(opt[2]['p1']+opt[2]['p2']-1)
   rows.append(r)
  cache[key]=frame(rows)
  return cache[key]

 saved=[]
 for t in assigned:
  d=subset(build(t),t['scope'],t['sport'],t['season'])
  extra={}
  if len(d):
   extra=dict(mean_vig=avg(d,'vig'),books={str(k):int(v) for k,v in d.book.value_counts().items()})
   c=d[np.isfinite(d.clv.to_numpy(float))]
   if len(c):
    _,cg=cluster(c.clv.to_numpy(float),c.uid);_,cd=cluster(c.clv.to_numpy(float),c.game_date)
    extra['clv_p_conservative']=max(cg,cd) if cg is not None and cd is not None else None
  r=record(track,t['label'],d,t['scope'],t['sport'],mk=t['mk'],**extra) if False else record(track,t['label'],d,t['scope'],t['sport'],market=t['mk'],**extra)
  if t['key'] in PMAP:
   z=d.copy();z['primary_id']=PMAP[t['key']];saved.append(z)
   # Separate preregistered diagnostic tests of closing-line value for primary rules.
   c=d[np.isfinite(d.clv.to_numpy(float))] if len(d) else d
   y=c.clv.to_numpy(float) if len(c) else np.array([])
   tg,pg=cluster(y,c.uid) if len(c) else (None,None)
   td,pdt=cluster(y,c.game_date) if len(c) else (None,None)
   LEDGER.append(clean(dict(version='AFL-22',track=track,shard=SHARD,hypothesis=t['key']+'|CLV_diagnostic',
     primary=False,primary_id=None,testing_family='exploratory_diagnostic',description=t['label']+' CLV',
     scope=t['scope'],sport=t['sport'],market=t['mk'],kind='clv_diagnostic',shadow=False,forward=t['scope']=='forward',
     n=len(c),games=int(c.uid.nunique()) if len(c) else 0,dates=int(c.game_date.nunique()) if len(c) else 0,
     roi=None,effect=float(y.mean()) if len(y) else None,t_game=tg,t_date=td,p_game=pg,p_date=pdt,
     p_conservative=max(pg,pdt) if pg is not None and pdt is not None else None,
     ex_top=None,profit=None,stake=None,clv_pp=float(y.mean()*100) if len(y) else None,
     max_game_date=str(c.game_date.max()) if len(c) else None)))
 if saved:
  z=pd.concat(saved,ignore_index=True)
  assert int((z.game_date>='2026-12-27').sum())==0
  z.to_parquet(OUT/'primary_bets.parquet',index=False,compression='zstd')
 dump('ledger.json',LEDGER);dump('details.json',DETAILS)
 dump('verification.json',dict(shard=SHARD,track=track,checks=CHECKS,
   preregistration_sha256=hashlib.sha256(PREPATH.read_bytes()).hexdigest(),
   worker_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
   max_game_date=max([v['max'] for v in CHECKS.values() if v['max']],default=None),
   rows_ge_2026_12_27=sum(v['rows_ge_2026_12_27'] for v in CHECKS.values())+sum(v['rows_ge_2026_12_27'] for v in DETAILS['full_file_date_checks'].values()),full_file_date_checks=DETAILS['full_file_date_checks'],
   odds_api_credits=0,research_only=True))
 print('done',SHARD,len(LEDGER),flush=True)

if __name__=='__main__':
 if '--list-tests' in sys.argv:raise SystemExit('unsupported')
 main()
