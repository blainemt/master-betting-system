import os,sys,json,gzip,re,unicodedata,collections
from pathlib import Path
import numpy as np,pandas as pd

def norm(x):
 x=unicodedata.normalize('NFKD',str(x)).encode('ascii','ignore').decode().lower()
 x=x.replace('&',' and ').replace("'",'')
 return re.sub(r'[^a-z0-9]+',' ',x).strip()

def epoch(s):
 if not s:return np.nan
 return pd.Timestamp(s).timestamp()

def convert(find,slates=None):
 aliases=json.load(open(find('team_aliases18.json')))
 G=pd.read_parquet(find('scores18.parquet'))
 assert (G.game_date.astype(str)>='2026-12-27').sum()==0
 idx=collections.defaultdict(list)
 for r in G.itertuples(index=False):
  idx[(r.sport,r.home,r.away)].append(r)
 rows=[];audit=collections.Counter();matched={}
 cache={}
 def ep(s):
  if s is None:return np.nan
  if s not in cache:cache[s]=pd.Timestamp(s).timestamp()
  return cache[s]
 with gzip.open(find('snapshots18.jsonl.gz'),'rt') as f:
  for line in f:
   x=json.loads(line);sp=x['sport'];date=x['game_date']
   assert date<='2026-12-26'
   if slates is not None and (sp,date) not in slates:continue
   audit['snapshots']+=1
   if not x.get('timestamp'):continue
   t=ep(x['timestamp'])
   for e in x['events']:
    h=aliases[sp].get(norm(e['home_team']));a=aliases[sp].get(norm(e['away_team']))
    ct=ep(e['commence_time'])
    cands=[g for g in idx.get((sp,h,a),[]) if g.game_date==date]
    if not cands:
     audit['unmatched_or_other_date_events']+=1;continue
    g=min(cands,key=lambda g:abs(g.start-ct))
    if abs(g.start-ct)>6*3600:
     audit['time_mismatch_events']+=1;continue
    start=min(float(g.start),float(ct))
    if t>=start:
     audit['not_pregame_events']+=1;continue
    gid=str(g.gid)
    prev=matched.get((sp,gid))
    if prev is not None and prev!=e['id']:
     # Keep one Odds API event per graded game.
     audit['duplicate_event_mapping']+=1;continue
    matched[(sp,gid)]=e['id']
    for b in e['bookmakers']:
     for m in b['markets']:
      mk='Total' if m['key']=='totals' else 'Spread'
      names=('Over','Under') if mk=='Total' else (e['home_team'],e['away_team'])
      o={v[0]:v for v in m['outcomes']}
      if names[0] not in o or names[1] not in o:continue
      o1,o2=o[names[0]],o[names[1]]
      try:
       l1=float(o1[1]);l2=float(o2[1]);d1=float(o1[2]);d2=float(o2[2])
      except (TypeError,ValueError):continue
      if d1<=1 or d2<=1:continue
      if mk=='Total' and abs(l1-l2)>1e-8:continue
      if mk=='Spread' and abs(l1+l2)>1e-8:continue
      p1=1/d1;p2=1/d2
      if not(.001<=p1<=.999 and .001<=p2<=.999):continue
      u=ep(m.get('last_update') or b.get('last_update'))
      if not(np.isfinite(u) and u<=t):u=np.nan
      rows.append((sp,gid,g.game_date,mk,b['key'],l1,p1,p2,t,u,p1/(p1+p2),start,x['phase']))
 cols=['sport','gid','game_date','market','bookmaker','line','p1','p2','t','u','fair','canonical_start','phase']
 H=pd.DataFrame(rows,columns=cols)
 if len(H):
  # Use the earliest recorded start across snapshots for each game.
  H['canonical_start']=H.groupby(['sport','gid']).canonical_start.transform('min')
  H=H[H.t<H.canonical_start].copy()
  H['_bal']=(H.fair-.5).abs();H['_hasu']=H.u.notna()
  H=H.sort_values(['sport','gid','market','t','bookmaker','_hasu','_bal','line'],ascending=[True,True,True,True,True,False,True,True],kind='stable')
  H=H.drop_duplicates(['sport','gid','market','t','bookmaker']).drop(columns=['_bal','_hasu']).reset_index(drop=True)
 audit['quotes']=len(H);audit['matched_games']=len(matched)
 return H,G,dict(audit)

def build_bets(find,slates=None,save_name='sports17.parquet'):
 import afl18_frozen as Z
 H,G,audit=convert(find,slates)
 if not len(H):
  return pd.DataFrame(),audit
 B=H[H.phase.isin(['early','close'])].copy()
 B['phase']=B.phase.map({'early':'open','close':'close'})
 H=H.drop(columns='phase')
 H['source_kind']='afl18'
 E=G[['sport','gid','hs','away_score']].copy();E['gid']=E.gid.astype(str)
 orig_data=Z.data;orig_save=Z.save16
 captured={}
 def data(n,cols=None):
  if n=='events.parquet':return E.copy()
  return orig_data(n,cols)
 def save(d,n):
  captured[n]=d.copy()
 Z.data=data;Z.save16=save
 Z.load_all_sports=lambda:(H.copy(),B.copy(),dict(audit))
 try:
  Z.stage_sports()
 finally:
  Z.data=orig_data;Z.save16=orig_save
 D=captured.get('sports17.parquet',pd.DataFrame())
 if len(D):
  D['cohort']='unseen'
  D['signal_id']='afl18:'+D.signal_id.astype(str)
 return D,audit
