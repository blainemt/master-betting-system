
#!/usr/bin/env python3
"""AFL-16 research/paper only."""
import os,sys,json,math,argparse,collections,warnings,time,gc,re,hashlib,itertools
from pathlib import Path
import numpy as np,pandas as pd
from scipy import stats
warnings.filterwarnings('ignore')
IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'))
OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'));OUT.mkdir(parents=True,exist_ok=True)
MAX='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
NONSHADOW=['NBA','NFL','NHL','NCAAF','MLB']
LEDGER=[];CACHE={};CHECKS={}
ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=int(os.environ.get('AGENT37_SHARD_INDEX','0')))
SHARD=ap.parse_args().shard

def find(n):
 h=sorted(IN.rglob(n))
 if not h:raise FileNotFoundError(n)
 return h[0]
def clean(o):
 if isinstance(o,dict):return {str(k):clean(v) for k,v in o.items()}
 if isinstance(o,(list,tuple)):return [clean(v) for v in o]
 if isinstance(o,np.ndarray):return clean(o.tolist())
 if isinstance(o,np.integer):return int(o)
 if isinstance(o,np.bool_):return bool(o)
 if isinstance(o,(float,np.floating)):return float(o) if np.isfinite(o) else None
 if o is pd.NA or o is pd.NaT:return None
 return o
def dump(p,o):Path(p).write_text(json.dumps(clean(o),indent=2,allow_nan=False))
PREPATH=find('preregistration.json');PRE=json.load(open(PREPATH))
assert len(PRE['primary_hypotheses'])<=12

def data(n):
 if n not in CACHE:
  d=pd.read_parquet(find(n))
  for c in ['game_date','slate_date_ticket','date_min','date_max']:
   if c in d:
    v=d[c].dropna().astype(str).str[:10]
    bad=int((v>='2026-12-27').sum());assert bad==0,(n,c,bad)
    CHECKS[n+':'+c]=dict(rows=len(d),max=str(v.max()) if len(v) else None,rows_ge_2026_12_27=bad)
  if 'game_date' in d:d['game_date']=d.game_date.astype(str).str[:10]
  if 'sport' in d:assert set(d.sport.dropna().astype(str))<=set(CORE+['CORE5']),(n,set(d.sport.dropna()))
  CACHE[n]=d.reset_index(drop=True)
 return CACHE[n]

def cluster(effect,inf,labels):
 codes,uni=pd.factorize(pd.Series(labels).astype(str),sort=False)
 g=len(uni)
 if len(inf)<3 or g<2:return None,None
 sums=np.bincount(codes,weights=np.asarray(inf,float),minlength=g)
 se=math.sqrt(float((sums**2).sum())*g/(g-1))
 if se<=1e-14:return None,None
 t=float(effect/se)
 return t,float(2*stats.t.sf(abs(t),g-1))

def ratio_stats(D,num,den):
 y=np.asarray(num,float);w=np.asarray(den,float)
 total=w.sum()
 if len(y)==0 or total<=0:return dict(effect=None,t_game=None,t_date=None,p_game=None,p_date=None,p_conservative=None)
 m=float(y.sum()/total);inf=(y-m*w)/total
 tg,pg=cluster(m,inf,D.cluster_game if 'cluster_game' in D else D.game_key)
 td,pdate=cluster(m,inf,D.game_date)
 return dict(effect=m,t_game=tg,t_date=td,p_game=pg,p_date=pdate,
   p_conservative=max(pg,pdate) if pg is not None and pdate is not None else None)

def avg(D,c,scale=1):
 if c not in D or not len(D):return None
 v=pd.to_numeric(D[c],errors='coerce').to_numpy(float);v=v[np.isfinite(v)]
 return float(v.mean()*scale) if len(v) else None

def add(row):
 if row.get('primary'):
  row['hypothesis']='PRIMARY|'+row['primary_id']
  row['testing_family']='primary_preregistered'
 else:row['testing_family']='exploratory_diagnostic'
 LEDGER.append(clean(row))
 return row

def base_row(D,track,label,sport,market='All',kind='strategy',primary=None):
 if D is not None and len(D):
  assert int((D.game_date.astype(str)>='2026-12-27').sum())==0
 return dict(version='AFL-16',track=track,shard=SHARD,hypothesis=f'{track}|{label}',primary=bool(primary),
  primary_id=primary,description=label,sport=sport,market=market,kind=kind,
  shadow=bool(sport=='NCAAB' or (D is not None and len(D) and 'sport' in D and (D.sport=='NCAAB').any())),
  n=0 if D is None else int(len(D)),games=0,dates=0,roi=None,effect=None,t_game=None,t_date=None,
  p_game=None,p_date=None,p_conservative=None,ex_top=None,lodo_min=None,lodo_max=None,
  profit=None,stake=None,max_game_date=None)
def scope(D,sp):
 if sp=='CORE5':return D[D.sport.isin(NONSHADOW)].copy().reset_index(drop=True)
 return D[D.sport==sp].copy().reset_index(drop=True)

def forward_cut(D):
 ds=sorted(D.loc[D.sport.isin(NONSHADOW),'game_date'].unique())
 return ds[int(math.floor(len(ds)*.20))] if ds else '9999-12-31'

RULES=['A_1.5','A_2.0','A_3.0','A_game_2.0','A_prop_2.0','B','C','D','D_intersection',
 'AB_2.0','AC_2.0','CD','ABCD_1.5','ABCD_2.0','ABCD_3.0','ABCD_3.0_intersection']

def flags(D,board=False):
 D=D.reset_index(drop=True);n=len(D)
 pre=D.pregame.fillna(False).to_numpy(bool) if 'pregame' in D else np.ones(n,bool)
 high=pre&(pd.to_numeric(D.ask,errors='coerce').to_numpy(float)>=.80-1e-12)
 py=high&D.leg_type.eq('player_yes').to_numpy()
 steam=pd.to_numeric(D.steam,errors='coerce').to_numpy(float)
 isprop=D.leg_type.isin(['player_yes','player_no']).to_numpy()
 f={}
 for th,s in [(.015,'1.5'),(.02,'2.0'),(.03,'3.0')]:f['A_'+s]=high&(steam<=-th+1e-12)
 f['A_game_2.0']=f['A_2.0']&~isprop
 f['A_prop_2.0']=f['A_2.0']&isprop
 b=np.zeros(n,bool)
 groups=['sport','game_key','player'] if board else ['combo','sport','game_key','player']
 P=D.loc[pre&isprop&D.player.fillna('').astype(str).ne('').to_numpy()].copy()
 if len(P):
  P['_i']=P.index
  P['_ask']=pd.to_numeric(P.ask,errors='coerce').fillna(-1)
  if board:P=P.sort_values(groups+['t','ticker','side'],kind='stable')
  else:P=P.sort_values(groups+['_ask','leg_idx'],ascending=[True]*len(groups)+[False,True],kind='stable')
  dup=P.duplicated(groups,keep='first')
  b[P.loc[dup,'_i'].to_numpy(int)]=True
 f['B']=b
 f['C']=py&(pd.to_numeric(D.pre_spread,errors='coerce').to_numpy(float)>=10)
 bench=pd.to_numeric(D.starter_rate10,errors='coerce').to_numpy(float)<.5
 b2b=pd.to_numeric(D.is_b2b,errors='coerce').to_numpy(float)==1
 f['D']=py&(bench|b2b)
 f['D_intersection']=py&bench&b2b
 f['AB_2.0']=f['A_2.0']|b
 f['AC_2.0']=f['A_2.0']|f['C']
 f['CD']=f['C']|f['D']
 for s in ['1.5','2.0','3.0']:f['ABCD_'+s]=f['A_'+s]|b|f['C']|f['D']
 f['ABCD_3.0_intersection']=f['A_3.0']|b|f['C']|f['D_intersection']
 return f
def ticket_setup():
 if 'ticket_setup' in CACHE:return CACHE['ticket_setup']
 L=data('ticket_legs16.parquet').copy();T=data('tickets16.parquet').copy()
 assert len(T)==574
 L['combo']=L.combo.astype(str);T['combo']=T.combo.astype(str)
 F=flags(L,False)
 groups={c:np.asarray(ix,int) for c,ix in L.groupby('combo',sort=False).indices.items()}
 parent={}
 def root(x):
  parent.setdefault(x,x)
  while parent[x]!=x:
   parent[x]=parent[parent[x]];x=parent[x]
  return x
 def union(a,b):
  a=root(a);b=root(b)
  if a!=b:parent[b]=a
 ids={}
 for c in T.combo:
  root('ticket:'+c);s=set()
  for i in groups.get(c,[]):
   r=L.iloc[i];s.add(str(r.game_key))
   if pd.notna(r.gid):s.add(str(r.sport)+':gid:'+str(r.gid))
   union('ticket:'+c,'game:'+str(r.game_key))
  ids[c]=s
 T['game_key']=[root('ticket:'+c) for c in T.combo]
 T['stake']=pd.to_numeric(T.stake,errors='coerce');T['pnl']=pd.to_numeric(T.pnl,errors='coerce')
 assert T.stake.gt(0).all() and T.pnl.notna().all()
 T['sport']=np.where(T.sports.astype(str).str.contains('NCAAB'),'NCAAB','CORE5')
 T['all_pregame']=[bool(len(groups.get(c,[])) and L.pregame.to_numpy(bool)[groups[c]].all()) for c in T.combo]
 T['placed_date']=[pd.Timestamp(t,unit='s',tz='UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d') if pd.notna(t) else str(d) for t,d in zip(T.placed_t,T.date_min)]
 T['eval_date']=[min(a,str(b)) for a,b in zip(T.placed_date,T.date_min)]
 T['game_date']=T.eval_date
 assert (T.game_date<=MAX).all()
 T['payout']=T.pnl+T.stake
 masks={}
 for name,f in F.items():
  masks[name]=np.array([bool(f[groups.get(c,[])].any()) for c in T.combo],bool)
 CACHE['ticket_setup']=(L,T,F,groups,ids,masks)
 return CACHE['ticket_setup']

