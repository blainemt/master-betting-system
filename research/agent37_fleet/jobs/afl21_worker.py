#!/usr/bin/env python3
"""AFL-21 research/paper-only worker."""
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
assert len(PRE['primary_hypotheses'])<=8
PMAP={h['label']:h['id'] for h in PRE['primary_hypotheses']}
def read(n):
 d=pd.read_parquet(find(n))
 for c in d:
  if isinstance(d[c].dtype,pd.CategoricalDtype):d[c]=d[c].astype(object)
 for c in ['game_date','date_min','date_max','placed_date','eval_date','history_date','feature_cutoff']:
  if c in d:
   v=d[c].dropna().astype(str).str[:10];bad=int((v>='2026-12-27').sum())
   assert bad==0,(n,c,bad)
   CHECKS[n+':'+c]=dict(rows=len(d),max=str(v.max()) if len(v) else None,rows_ge_2026_12_27=bad)
 if 'sport' in d:assert set(d.sport.dropna().astype(str))<=set(SPORTS+['NCAAB','NCAAF','CORE5'])
 return d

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

def choose(qs,first,ref,sp,mk,mode):
 opts=[]
 for q in qs:
  b=q['bookmaker']
  if b not in SOFT:continue
  if mode=='non_draftkings' and b=='draftkings':continue
  if abs(q['line']-ref['line'])/SIG[sp][mk]>.35:continue
  p=shift(ref['fair'],sp,mk,ref['line'],q['line'])
  if not first:p=1-p
  price=float(q['p1'] if first else q['p2'])
  opts.append((p/price-1,b,q,price,p))
 if not opts:return None
 opts.sort(key=lambda x:(-x[0],x[1]))
 if mode=='median':
  return opts[(len(opts)-1)//2] if len(opts)%2 else opts[len(opts)//2]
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
 r=dict(version='AFL-21',track=track,shard=SHARD,hypothesis=key,primary=bool(pid),primary_id=pid,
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
 r.update(extra);LEDGER.append(clean(r));return r

def load_market():
 Q=read('quotes21.parquet');G=read('games21.parquet')
 assert (Q.t<Q.canonical_start).all()
 assert ((Q.u.isna())|(Q.u<=Q.t)).all()
 games={g['uid']:g for g in G.to_dict('records')}
 data=collections.defaultdict(lambda:collections.defaultdict(list))
 cols=['uid','market','phase','bookmaker','line','p1','p2','t','u','fair']
 for row in Q[cols].itertuples(index=False,name=None):
  uid,mk,ph,b,line,p1,p2,t,u,fair=row
  data[(uid,mk)][ph].append(dict(bookmaker=b,line=float(line),p1=float(p1),p2=float(p2),
                                t=float(t),u=float(u) if u is not None else np.nan,fair=float(fair)))
 return games,data

SIGNALS={'prob2':('prob',.02),'prob3':('prob',.03),'prob4':('prob',.04),'line05':('line',.5),'line10':('line',1.)}
MODES=['best','median','non_draftkings']

def frame(rows):
 if rows:return pd.DataFrame(rows)
 return pd.DataFrame(columns=['uid','sport','game_date','season','market','first','book','line','price','t','result','payout','profit','clv','close_ev','line_clv'])

def build_track1(games,data,needed):
 out={k:[] for k in needed};audit=collections.Counter()
 for (uid,mk),ph in data.items():
  if not all(p in ph for p in ['early','delayed','close']):continue
  g=games[uid];sp=g['sport'];e=ph['early'];d=ph['delayed'];c=ph['close']
  et=e[0]['t'];dt=d[0]['t'];ct=c[0]['t']
  assert et<dt<ct
  # Use only sharp information strictly before the delayed execution timestamp.
  # The delayed snapshot is the execution snapshot; its constituent updates must
  # have been published before that timestamp.
  e2=[q for q in e if not np.isfinite(q['u']) or q['u']<dt]
  d2=[q for q in d if not np.isfinite(q['u']) or q['u']<dt]
  a,b,source=sharp_pair(e2,d2,sp,mk)
  if a is None:
   audit['missing_comparable_sharp']+=1;continue
  close=sharp(c,sp,mk,fallback=True)
  if close is None:continue
  audit['eligible_game_markets']+=1;audit[source]+=1
  dp=shift(b['fair'],sp,mk,b['line'],a['line'])-a['fair']
  dl=(b['line']-a['line']) if mk=='Total' else (a['line']-b['line'])
  fresh=all(np.isfinite(x['u']) and 0<=x['t']-x['u']<=600 for x in [a,b])
  for key in needed:
   sig,mode=key.split('/')
   typ,th=SIGNALS[sig]
   val=dp if typ=='prob' else dl
   if abs(val)+1e-12<th:continue
   first=val>0
   opt=choose(d,first,b,sp,mk,mode)
   if opt is None:continue
   r=settle(g,mk,first,opt,b,close,dt)
   r.update(delta_prob=float(dp if first else -dp),delta_line=float(dl if first else -dl),
            sharp_source=source,fresh=bool(fresh and np.isfinite(opt[2]['u']) and 0<=dt-opt[2]['u']<=600),
            residual_edge=float(opt[4]-opt[3]))
   out[key].append(r)
 DETAILS['track1_coverage']=dict(audit)
 return {k:frame(v) for k,v in out.items()}

def track1():
 # Build a deterministic list of tests and distribute it across shards 0-15.
 tests=[]
 def add(sig,mode,mk='Total+Spread',scope='forward',sport='ALL',season=None,extra=None):
  label=f'{scope}|{sport}|{mk}|{sig}|{mode}'
  if season is not None:label+=f'|season={season}'
  if extra:label+='|'+extra
  tests.append(dict(label=label,sig=sig,mode=mode,mk=mk,scope=scope,sport=sport,season=season,extra=extra))
 for sig in SIGNALS:
  for mode in MODES:
   for mk in ['Total','Spread']:
    for scope in ['train','forward']:add(sig,mode,mk,scope)
   add(sig,mode,'Total+Spread','forward')
 for sp in SPORTS:
  for mk in ['Total','Spread']:
   for sig in ['prob2','line05']:
    for mode in MODES:add(sig,mode,mk,'forward',sp)
   add('prob3','best',mk,'train',sp)
 for se in range(2020,2027):
  for sig in ['prob2','line05']:
   add(sig,'best','Total+Spread','all',season=se)
 for sp in SPORTS:
  for se in range(2020,2027):
   if (sp=='NFL') or (sp in ['NBA','NHL'] and se>=2021) or (sp=='MLB' and se>=2022):
    add('prob2','best','Total+Spread','all',sp,se)
 for extra in ['fresh10m','pinnacle','sharp_fallback']:
  for mk in ['Total','Spread']:add('prob2','best',mk,'forward',extra=extra)
 # Remove duplicate labels while preserving order.
 tests=list({t['label']:t for t in tests}.values())
 primary=[t for t in tests if 'T1|'+t['label'] in PMAP]
 rest=[t for t in tests if 'T1|'+t['label'] not in PMAP]
 assigned=primary if SHARD==0 else []
 if SHARD>0:
  assigned=[t for i,t in enumerate(rest) if i%15==SHARD-1]
 needed=sorted({t['sig']+'/'+t['mode'] for t in assigned})
 if SHARD==0:
  needed=sorted(set(needed)|{s+'/best' for s in SIGNALS})
 games,data=load_market()
 B=build_track1(games,data,needed)
 for t in assigned:
  d=subset(B[t['sig']+'/'+t['mode']],t['scope'],t['sport'],t['season'])
  if t['mk']!='Total+Spread' and len(d):d=d[d.market==t['mk']].reset_index(drop=True)
  if len(d) and t['extra']:
   if t['extra']=='fresh10m':d=d[d.fresh].reset_index(drop=True)
   else:d=d[d.sharp_source==t['extra']].reset_index(drop=True)
  if not len(d) and 'T1|'+t['label'] not in PMAP and t['season'] is not None:continue
  record('T1',t['label'],d,t['scope'],t['sport'],t['mk'])
 if SHARD==0:
  # Expanding seasonal walk-forward: choose threshold using only earlier seasons.
  for mk in ['Total','Spread']:
   chosen_rows=[];folds=[]
   for se in [2024,2025,2026]:
    candidates=[]
    for sig in SIGNALS:
     d=B[sig+'/best'];tr=d[(d.market==mk)&(d.season<se)]
     if len(tr)>=30:candidates.append((float(tr.profit.mean()),sig,len(tr)))
    if not candidates:continue
    _,sig,_=max(candidates)
    d=B[sig+'/best'];te=d[(d.market==mk)&(d.season==se)]
    tr=d[(d.market==mk)&(d.season<se)]
    assert not(set(tr.uid)&set(te.uid))
    chosen_rows.extend(te.to_dict('records'))
    folds.append(dict(season=se,signal=sig,train_max=str(tr.game_date.max()) if len(tr) else None,
                      test_n=len(te),game_overlap=0))
   record('T1',f'forward|ALL|{mk}|expanding_selected|best',frame(chosen_rows),'forward','ALL',mk)
   DETAILS['walk_forward_'+mk]=folds

FEATURES={
 'NBA_NHL':['road_b2b','three_in_four','four_in_six','rest_diff_2','rest_diff_3','altitude_fatigue'],
 'MLB':['series_game_3_or_4','day_game_after_night_game','day_after_night_calendar','road_trip_day','doubleheader_or_no_offday_10plus'],
 'NFL':['bye_week_rest_advantage','short_week_thursday_road']}
COMPOSITES={
 'nba_nhl_fatigue':['road_b2b','three_in_four','four_in_six','altitude_fatigue'],
 'mlb_short_rest':['day_game_after_night_game','road_trip_day','doubleheader_or_no_offday_10plus'],
 'nfl_schedule':['bye_week_rest_advantage','short_week_thursday_road']}

def track2():
 tests=[]
 def add(feature,action,scope='forward',sport='ALL',phase='early',mode='best'):
  label=f'{scope}|{sport}|{feature}|{action}|{phase}|{mode}'
  tests.append(dict(label=label,feature=feature,action=action,scope=scope,sport=sport,phase=phase,mode=mode))
 for group,fs in FEATURES.items():
  for f in fs:
   for action in ['fade_spread','under','over']:
    if f=='series_game_3_or_4' and action=='fade_spread':continue
    add(f,action,'train');add(f,action,'forward')
    add(f,action,'forward',phase='close')
 for f in COMPOSITES:
  for action in ['fade_spread','under','over']:
   add(f,action,'train');add(f,action,'forward')
   add(f,action,'forward',mode='median')
 for sp in ['NBA','NHL']:
  for f in FEATURES['NBA_NHL']:
   add(f,'fade_spread','forward',sp)
  for action in ['under','over']:add('nba_nhl_fatigue',action,'forward',sp)
 k=SHARD-16
 primary=[t for t in tests if 'T2|'+t['label'] in PMAP]
 rest=[t for t in tests if 'T2|'+t['label'] not in PMAP]
 assigned=(primary if k==0 else [])+[t for i,t in enumerate(rest) if i%14==k]
 games,data=load_market();F=read('schedule21.parquet')
 assert ((F.feature_cutoff.isna())|(F.feature_cutoff<F.game_date)).all()
 fmap=collections.defaultdict(dict)
 for r in F.itertuples():fmap[r.feature][r.uid]=int(r.direction)
 # Supplemental MLB definition: next-day afternoon game after a previous-evening game.
 # Uses only the published schedule from strictly earlier dates.
 P=read('public_scores.parquet')
 P=P[P.sport=='MLB'].copy()
 P['ts']=pd.to_datetime(P.start_utc,utc=True,format='mixed')
 aliases=json.load(open(find('team_aliases18.json')))['MLB']
 import re,unicodedata
 def nm(x):
  x=unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode().lower()
  return re.sub(r'[^a-z0-9]+',' ',x.replace('&',' and ').replace("'",'')).strip()
 hist=collections.defaultdict(list)
 for r in P.sort_values('ts').itertuples():
  for tm in [r.home,r.away]:
   code=aliases.get(nm(tm),tm)
   hist[code].append((r.game_date,r.ts))
 import bisect
 for uid,g in games.items():
  if g['sport']!='MLB':continue
  flags=[]
  for side in ['home','away']:
   h=hist.get(g[side],[])
   dates=[x[0] for x in h]
   i=bisect.bisect_left(dates,g['game_date'])-1
   flag=False
   if i>=0 and np.isfinite(g['start']):
    pdte,pts=h[i]
    cur=pd.Timestamp(g['start'],unit='s',tz='UTC')
    hours=(cur-pts).total_seconds()/3600
    # Eastern time is a common reference; afternoon starts are before 17:00 ET,
    # evening starts are at or after 18:00 ET.
    flag=bool(0<hours<24 and pts.tz_convert('America/New_York').hour>=18 and cur.tz_convert('America/New_York').hour<17)
   flags.append(flag)
  if any(flags):
   direction=(1 if flags[1] else -1) if flags[0]!=flags[1] else 0
   fmap['day_after_night_calendar'][uid]=direction
 for name,parts in COMPOSITES.items():
  ids=set().union(*(set(fmap[p]) for p in parts))
  for uid in ids:
   dirs={fmap[p][uid] for p in parts if uid in fmap[p] and fmap[p][uid]!=0}
   fmap[name][uid]=next(iter(dirs)) if len(dirs)==1 else 0

 cache={}
 def bets(f,action,phase='early',mode='best'):
  key=(f,action,phase,mode)
  if key in cache:return cache[key]
  rows=[];mk='Spread' if action=='fade_spread' else 'Total'
  for uid,direction in fmap[f].items():
   if action=='fade_spread' and direction==0:continue
   ph=data.get((uid,mk))
   if not ph or 'early' not in ph:continue
   g=games[uid];sp=g['sport']
   e=ph['early'];c=ph.get('close')
   er=sharp(e,sp,mk,fallback=True)
   cr=sharp(c,sp,mk,fallback=True) if c else None
   if er is None:continue
   first=(direction==1) if action=='fade_spread' else (action=='over')
   if phase=='early':
    opt=choose(e,first,er,sp,mk,mode)
    if opt is None:continue
    r=settle(g,mk,first,opt,er,cr,e[0]['t'])
   else:
    if not c or cr is None:continue
    # Closing benchmark on the same games that had an executable early quote.
    if choose(e,first,er,sp,mk,mode) is None:continue
    opt=choose(c,first,cr,sp,mk,mode)
    if opt is None:continue
    r=settle(g,mk,first,opt,cr,None,c[0]['t'])
   rows.append(r)
  cache[key]=frame(rows);return cache[key]

 for t in assigned:
  d=subset(bets(t['feature'],t['action'],t['phase'],t['mode']),t['scope'],t['sport'])
  record('T2',t['label'],d,t['scope'],t['sport'],'Spread' if t['action']=='fade_spread' else 'Total')

 # Seasonal breakdowns and expanding walk-forward selection, distributed by group.
 groups=list(FEATURES)
 if k<3:
  group=groups[k];fs=FEATURES[group]
  for se in range(2020,2027):
   for action in ['fade_spread','under','over']:
    parts=[]
    for f in fs:
     d=bets(f,action)
     if len(d):parts.append(d[d.season==se])
    if not parts:continue
    d=pd.concat(parts,ignore_index=True)
    if not len(d):continue
    # One deterministic bet per game; drop games with conflicting sides.
    sides=d.groupby('uid')['first'].nunique()
    d=d[d.uid.isin(set(sides[sides==1].index))].drop_duplicates(['uid','market']).reset_index(drop=True)
    record('T2',f'all|ALL|{group}_union|{action}|early|best|season={se}',d,'all','ALL',
           'Spread' if action=='fade_spread' else 'Total')
  rows=[];folds=[]
  for se in [2024,2025,2026]:
   candidates=[]
   for f in fs:
    for action in ['fade_spread','under','over']:
     if f=='series_game_3_or_4' and action=='fade_spread':continue
     d=bets(f,action);tr=d[d.season<se]
     if len(tr)>=30:candidates.append((float(tr.profit.mean()),f,action))
   if not candidates:continue
   score,f,action=max(candidates)
   d=bets(f,action);te=d[d.season==se];tr=d[d.season<se]
   assert not(set(tr.uid)&set(te.uid))
   # Only deploy a rule if its prior-season ROI was positive.
   if score>0:rows.extend(te.to_dict('records'))
   folds.append(dict(season=se,feature=f,action=action,train_roi=score,deployed=bool(score>0),
                     train_max=str(tr.game_date.max()) if len(tr) else None,test_n=len(te),game_overlap=0))
  record('T2',f'forward|ALL|{group}|expanding_selected|early|best',frame(rows),'forward')
  DETAILS['walk_forward_'+group]=folds

def track3():
 sys.path.insert(0,str(find('paper_risk_gate.py').parent))
 import paper_risk_gate as R
 T=read('tickets20.parquet');L=read('ticket_legs19.parquet');L20=read('ticket_legs20.parquet')
 keys=['combo','leg_idx']
 assert not L.duplicated(keys).any() and not L20.duplicated(keys).any()
 L=L.merge(L20[keys+['cluster_game']],on=keys,how='left',validate='one_to_one')
 assert len(L)==len(L20) and L.cluster_game.notna().all()
 daily=json.load(open(find('daily_flags21.json')))
 ref=pd.read_csv(find('ticket_decisions20.csv'))
 assert len(T)==574 and T.combo.nunique()==574 and len(ref)==574
 tickets=T.to_dict('records');legs=L.to_dict('records')
 compat=R.compatibility_configs()
 combined={
  'combined_10x':R.Config(name='combined_10x',max_multiplier=10.),
  'combined_25x':R.Config(name='combined_25x',max_multiplier=25.),
  'combined_25x_strict_liquidity':R.Config(name='combined_25x_strict_liquidity',max_multiplier=25.,reject_unknown_liquidity=True)}
 k=SHARD-30
 names=list(compat)
 if k<3:
  selected=[names[i] for i in range(len(names)) if i%3==k]
  configs={n:compat[n] for n in selected}
 else:
  n=list(combined)[k-3];configs={n:combined[n]}
 results={}
 refmap=ref.set_index(ref.combo.astype(str))
 tmap=T.set_index(T.combo.astype(str))
 for name,cfg in configs.items():
  a=R.replay(tickets,legs,daily,cfg)
  b=R.replay(tickets,legs,daily,cfg)
  assert a['sha256']==b['sha256']
  # Changing settlement outcomes must not change decisions.
  poisoned_t=[dict(t,pnl=999999.,payout=999999.,ticket_won=not truth(t.get('ticket_won'))) for t in tickets]
  poisoned_l=[dict(l,hit=1.) for l in legs]
  c=R.replay(poisoned_t,poisoned_l,daily,cfg)
  assert a['sha256']==c['sha256']
  dec={d['combo']:d['keep'] for d in a['decisions']}
  discrepancy=None
  if name in compat:
   discrepancy=sum(bool(dec[x])!=bool(refmap.loc[x,'keep_'+name]) for x in dec)
  cohorts={}
  for co,mask in [('all574',np.ones(len(T),bool)),('forward265',T.forward265.to_numpy(bool)),('dec26',T.dec26.to_numpy(bool))]:
   z=T.loc[mask];keep=np.array([dec[str(x)] for x in z.combo],bool)
   pn=z.pnl.to_numpy(float);st=z.stake.to_numpy(float)
   cohorts[co]=dict(tickets=int(len(z)),retained=int(keep.sum()),skipped=int((~keep).sum()),
      retained_winners=int((keep&(pn>0)).sum()),baseline_pnl=float(pn.sum()),
      retained_stake=float(st[keep].sum()),retained_pnl=float(pn[keep].sum()),
      retained_roi=float(pn[keep].sum()/st[keep].sum()) if st[keep].sum() else None,
      net_savings=float(-pn[~keep].sum()))
  res={x:v for x,v in a.items() if x!='decisions'}
  res.update(discrepancies=discrepancy,deterministic=True,outcome_independent=True,cohorts=cohorts)
  results[name]=res
  if name in combined or name in ['gate','gate+game2','gate+mult10','gate+mult25']:
   pd.DataFrame([dict(combo=d['combo'],keep=d['keep'],triggers='|'.join(d['triggers']),
                      placed_date=d['placed_date'],shadow=d['shadow']) for d in a['decisions']]).to_csv(
       OUT/('decisions_'+name.replace('+','__')+'.csv'),index=False)
  if name in combined:
   # Log combined paper policies as diagnostics; never eligible for promotion.
   for co,mask in [('all574',np.ones(len(T),bool)),('forward265',T.forward265.to_numpy(bool))]:
    z=T.loc[mask].reset_index(drop=True)
    keep=np.array([dec[str(x)] for x in z.combo],bool)
    y=np.where(keep,0.,-z.pnl.to_numpy(float));w=z.stake.to_numpy(float)
    effect=float(y.sum()/w.sum());inf=(y-effect*w)/w.sum()
    def cl(labels):
     codes,uni=pd.factorize(pd.Series(labels).astype(str));g=len(uni)
     if g<2:return None,None
     sums=np.bincount(codes,weights=inf,minlength=g)
     se=math.sqrt(float((sums**2).sum())*g/(g-1))
     if se<=0:return None,None
     t=effect/se;return float(t),float(2*stats.t.sf(abs(t),g-1))
    tg,pg=cl(z.cluster_game);td,pdt=cl(z.game_date)
    LEDGER.append(clean(dict(version='AFL-21',track='T3',shard=SHARD,hypothesis=f'T3|{co}|{name}',
      primary=False,primary_id=None,testing_family='exploratory_diagnostic',description=f'{co}|{name}',
      scope=co,sport='CORE5',market='Ticket',kind='ticket_veto',shadow=False,forward=co=='forward265',
      n=len(z),games=int(z.cluster_game.nunique()),dates=int(z.game_date.nunique()),
      roi=cohorts[co]['retained_roi'],effect=effect,t_game=tg,t_date=td,p_game=pg,p_date=pdt,
      p_conservative=max(pg,pdt) if pg is not None and pdt is not None else None,
      profit=float(y.sum()),stake=float(w.sum()),ex_top=None,max_game_date=str(max(z.date_max.astype(str).max(),z.game_date.astype(str).max())))))
 DETAILS['replay']=results
 DETAILS['liquidity_coverage']=dict(legs=len(L),known_bid_ask=int(L.bid_ask_spread.notna().sum()),
   pregame_legs=int(L.pregame.fillna(False).astype(bool).sum()))

def truth(v):
 return False if v is None or (isinstance(v,float) and math.isnan(v)) else bool(v)

if __name__=='__main__':
 if 0<=SHARD<=15:track1()
 elif 16<=SHARD<=29:track2()
 elif 30<=SHARD<=35:track3()
 else:raise ValueError(SHARD)
 dump('ledger.json',LEDGER);dump('details.json',DETAILS)
 dump('verification.json',dict(shard=SHARD,checks=CHECKS,
   preregistration_sha256=hashlib.sha256(PREPATH.read_bytes()).hexdigest(),
   max_game_date=max([v['max'] for v in CHECKS.values() if v['max']],default=None),
   rows_ge_2026_12_27=sum(v['rows_ge_2026_12_27'] for v in CHECKS.values()),
   odds_api_credits=0,research_only=True))
 print('done',SHARD,len(LEDGER),flush=True)
