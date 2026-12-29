#!/usr/bin/env python3
"""AFL-19 research/paper only."""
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
assert len(PRE['primary_hypotheses'])<=8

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
 return dict(version='AFL-19',track=track,shard=SHARD,hypothesis=f'{track}|{label}',primary=bool(primary),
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



import os
os.environ.setdefault('OMP_NUM_THREADS','2')
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
os.environ.setdefault('MKL_NUM_THREADS','2')

def nv(D,c,default=np.nan):
 if c not in D:return np.full(len(D),default,float)
 return pd.to_numeric(D[c],errors='coerce').to_numpy(float)
def bv(D,c):
 if c not in D:return np.zeros(len(D),bool)
 return D[c].fillna(False).to_numpy(bool)

def canonical_games():
 if 'canon' in CACHE:return CACHE['canon']
 parent={}
 def root(x):
  parent.setdefault(x,x)
  while parent[x]!=x:
   parent[x]=parent[parent[x]];x=parent[x]
  return x
 for n in ['board19.parquet','ticket_legs19.parquet']:
  D=data(n)
  for sp,g,gid in D[['sport','game_key','gid']].drop_duplicates().itertuples(index=False):
   a=root('g:'+str(g))
   if pd.notna(gid):
    b=root(str(sp)+':gid:'+str(gid))
    if a!=b:parent[a]=b
 CACHE['canon']={k:root(k) for k in list(parent)}
 return CACHE['canon']

def risk_flags(D,board=False):
 D=D.reset_index(drop=True)
 base=flags(D,board)
 pre=bv(D,'pregame') if 'pregame' in D else np.ones(len(D),bool)
 ask=nv(D,'ask');high=ask>=.80-1e-12
 prop=D.leg_type.isin(['player_yes','player_no']).to_numpy()
 yes=D.leg_type.eq('player_yes').to_numpy()
 py=high&yes;pp=high&prop
 f={}
 f['bench']=py&(nv(D,'starter_rate_last_10')<.5)
 low=D.sport.map({'NBA':20.,'NHL':12.,'NFL':40.}).to_numpy(float)
 f['low_minutes_floor']=py&(nv(D,'min_minutes_last_5')<low)
 f['volatile_minutes']=py&(nv(D,'minutes_cv_last_10')>=.25)
 m10=nv(D,'minutes_mean_last_10');delta=nv(D,'minutes_delta_5_vs_20')
 scale=D.sport.map({'NBA':3.,'NHL':2.,'NFL':10.}).to_numpy(float)
 f['shrinking_minutes']=py&(delta<=-scale)
 f['repeated_low_minutes']=py&(nv(D,'low_minute_games_last_10')>=3)
 gs=nv(D,'games_since_missed_game')
 f['injury_return']=py&np.isin(gs,[1,2])
 f['injury_listed']=pp&(nv(D,'injury_listed')==1)
 f['back_to_back']=py&(nv(D,'back_to_back')==1)
 f['three_in_four']=py&(nv(D,'three_in_four')==1)
 f['four_in_six']=py&(nv(D,'four_in_six')==1)
 f['away_b2b']=py&(nv(D,'away_b2b')==1)
 f['foul_trouble']=py&D.sport.eq('NBA').to_numpy()&(nv(D,'pf_per_36_last_10')>=5)
 f['missed_>=2_of_last_10']=pp&(ask>=.85-1e-12)&(nv(D,'prior_10g_misses')>=2)
 f['floor_below_threshold']=py&(nv(D,'prop_threshold')>nv(D,'player_p10_last_10g'))
 f['adverse_steam']=high&(nv(D,'steam')<=-.02+1e-12)
 f['blowout']=py&(np.abs(nv(D,'pre_spread'))>=10)
 f['wide_bid_ask']=high&(nv(D,'bid_ask_spread')>.03+1e-9)
 # Stacking taxonomy includes every member of a stacked player group.
 stack=np.zeros(len(D),bool)
 if prop.any():
  groups=['sport','game_key','player'] if board else ['combo','sport','game_key','player']
  P=D.loc[prop&D.player.fillna('').astype(str).ne('').to_numpy(),groups]
  if len(P):
   cnt=P.groupby(groups,dropna=False)['player'].transform('size')
   stack[P.index.to_numpy()]=(cnt.to_numpy()>1)
 f['same_player_stacking']=high&stack
 # Board stacking is only causal if another leg for the same player was already quoted.
 if board and prop.any():
  stack[:]=False
  P=D.loc[prop&D.player.fillna('').astype(str).ne('').to_numpy(),['sport','game_key','player','t']].copy()
  P['_i']=P.index
  P=P.sort_values(['sport','game_key','player','t'],kind='stable')
  # Mark later legs only; the first quoted leg could not know about future legs.
  dup=P.duplicated(['sport','game_key','player'],keep='first')
  stack[P.loc[dup,'_i'].to_numpy(int)]=True
  f['same_player_stacking']=high&stack
 f={k:np.asarray(v,bool)&pre for k,v in f.items()}
 for k in ['A_2.0','B','C','D','ABCD_2.0']:f[k]=np.asarray(base[k],bool)
 return f

ROLE=['bench','low_minutes_floor','volatile_minutes','shrinking_minutes','repeated_low_minutes','injury_return',
 'injury_listed','back_to_back','three_in_four','four_in_six','away_b2b','foul_trouble','missed_>=2_of_last_10','floor_below_threshold']
GATE_CAND=['injury_return','shrinking_minutes','missed_>=2_of_last_10','volatile_minutes','low_minutes_floor',
 'repeated_low_minutes','foul_trouble','three_in_four','four_in_six','away_b2b','floor_below_threshold','injury_listed']

def setup():
 if 'setup' in CACHE:return CACHE['setup']
 B=data('board19.parquet').copy().reset_index(drop=True)
 L=data('ticket_legs19.parquet').copy().reset_index(drop=True)
 T=data('tickets19.parquet').copy().reset_index(drop=True)
 W=data('forward_tickets.parquet')
 L['combo']=L.combo.astype(str);T['combo']=T.combo.astype(str)
 cm=canonical_games()
 for D in [B,L]:
  D['cluster_game']=[cm['g:'+str(g)] for g in D.game_key]
  D['game_key']=D.game_key.astype(str)
 B['pregame']=True
 assert ((B.t<B.tipoff)|B.tipoff.isna()).all()
 BF=risk_flags(B,True);LF=risk_flags(L,False)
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
 for c in T.combo:
  root('ticket:'+c)
  for i in groups.get(c,[]):union('ticket:'+c,str(L.cluster_game.iloc[i]))
 T['cluster_game']=[root('ticket:'+c) for c in T.combo]
 T['stake']=num0(T.stake);T['pnl']=num0(T.pnl);T['payout']=T.pnl+T.stake
 T['sport']=np.where(T.sports.astype(str).str.contains('NCAAB'),'NCAAB','CORE5')
 T['all_pregame']=[bool(len(groups.get(c,[])) and bv(L,'pregame')[groups[c]].all()) for c in T.combo]
 T['eval_date']=[min(pd.Timestamp(t,unit='s',tz='UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d'),str(d)) if pd.notna(t) else str(d) for t,d in zip(T.placed_t,T.date_min)]
 T['game_date']=T.eval_date
 T['forward265']=T.combo.isin(set(W.combo.astype(str)))
 dec=set(L.loc[L.game_date==MAX,'combo'])
 T['dec26']=T.combo.isin(dec)
 assert len(T)==574 and int(T.forward265.sum())==265
 ds=sorted(B.loc[B.sport.isin(NONSHADOW),'game_date'].unique())
 cut=ds[int(math.floor(len(ds)*.20))]
 CACHE['setup']=dict(B=B,L=L,T=T,BF=BF,LF=LF,groups=groups,cut=cut)
 return CACHE['setup']
def num0(s):return pd.to_numeric(s,errors='coerce').astype(float)

def settled(D):
 return D.hit.isin([0,1]).to_numpy()&np.isfinite(nv(D,'ask'))&np.isfinite(nv(D,'profit'))

def stability(D,gain,den,payout):
 gain=np.asarray(gain,float);den=np.asarray(den,float)
 if not len(D):return {}
 out={}
 for name,idx in [('ex_top',int(np.nanargmax(np.nan_to_num(payout,nan=-np.inf)))),('ex_top_saving',int(np.nanargmax(gain)))]:
  k=np.ones(len(D),bool);k[idx]=False
  out[name]=float(gain[k].sum()/den[k].sum()) if k.any() and den[k].sum()>0 else None
 a=pd.DataFrame({'d':D.game_date.astype(str).to_numpy(),'g':gain,'w':den}).groupby('d').sum()
 lo=(gain.sum()-a.g)/(den.sum()-a.w)
 lo=lo.replace([np.inf,-np.inf],np.nan).dropna()
 out['lodo_min']=float(lo.min()) if len(lo) else None
 out['lodo_max']=float(lo.max()) if len(lo) else None
 return out

def record(track,label,D,sport='CORE5',primary=None,kind='diagnostic',forward=False):
 r=dict(version='AFL-19',track=track,shard=SHARD,hypothesis=f'{track}|{label}',primary=bool(primary),primary_id=primary,
  testing_family='primary_preregistered' if primary else 'exploratory_diagnostic',description=label,sport=sport,kind=kind,
  forward=bool(forward),shadow=bool(sport=='NCAAB' or (D is not None and len(D) and 'sport' in D and D.sport.eq('NCAAB').any())),
  n=0 if D is None else int(len(D)),games=0,dates=0,effect=None,t_game=None,t_date=None,p_game=None,p_date=None,
  p_conservative=None,roi=None,profit=None,ex_top=None,lodo_min=None,max_game_date=None)
 if primary:r['hypothesis']='PRIMARY|'+primary
 if D is not None and len(D):
  assert (D.game_date.astype(str)<=MAX).all()
  r.update(games=int(D.cluster_game.nunique()),dates=int(D.game_date.nunique()),max_game_date=str(D.game_date.max()))
 return r
def put(r):
 LEDGER.append(clean(r));return r

def flag_eval(D,mask,track,label,sport='CORE5',primary=None,forward=False):
 D=D.reset_index(drop=True);mask=np.asarray(mask,bool)
 ok=settled(D);Z=D.loc[ok&mask].reset_index(drop=True)
 r=record(track,label,Z,sport,primary,'flag',forward)
 r['eligible_n']=int(ok.sum())
 if len(Z):
  ex=nv(Z,'excess_bust');pr=nv(Z,'profit')
  r.update(ratio_stats(Z,ex,np.ones(len(Z))))
  cost=nv(Z,'cost');hit=nv(Z,'hit')
  U=D.loc[ok&~mask]
  r.update(bust_rate=float((1-hit).mean()),mean_ask=float(nv(Z,'ask').mean()),
   excess_bust_pp=float(100*ex.mean()),roi=float((hit-cost).sum()/cost.sum()),
   profit=float(((hit-cost)/cost).sum()),
   unflagged_excess_bust_pp=float(100*U.excess_bust.mean()) if len(U) else None,
   unflagged_bust_rate=float((1-U.hit).mean()) if len(U) else None)
  st=stability(Z,ex,np.ones(len(Z)),nv(Z,'payout'));r.update(st)
  # ROI excluding the highest-payout flagged leg.
  top=int(np.nanargmax(nv(Z,'payout')));k=np.ones(len(Z),bool);k[top]=False
  r['roi_ex_top']=float((hit[k]-cost[k]).sum()/cost[k].sum()) if k.any() else None
 return put(r)

def reduction(D,ex,kept):
 if len(D)==0 or kept.sum()<2:return dict(excess_bust_reduction_pp=None)
 n=len(D);nk=int(kept.sum());ma=float(ex.mean());mk=float(ex[kept].mean());red=ma-mk
 inf=(ex-ma)/n-np.where(kept,(ex-mk)/nk,0.)
 tg,pg=cluster(red,inf,D.cluster_game);td,pdt=cluster(red,inf,D.game_date)
 return dict(baseline_excess_bust_pp=100*ma,retained_excess_bust_pp=100*mk,excess_bust_reduction_pp=100*red,
  reduction_t_game=tg,reduction_t_date=pdt)

def board_eval(D,veto,track,label,sport='CORE5',primary=None,forward=False,extra=None):
 D=D.reset_index(drop=True);v=np.asarray(veto,bool)
 ok=settled(D);D=D.loc[ok].reset_index(drop=True);v=v[ok]
 r=record(track,label,D,sport,primary,'board_veto',forward)
 if not len(D):return put(r)
 pr=nv(D,'profit');cost=nv(D,'cost');hit=nv(D,'hit');ex=nv(D,'excess_bust')
 gain=np.where(v,-pr,0.);k=~v
 r.update(ratio_stats(D,gain,np.ones(len(D))))
 r.update(stability(D,gain,np.ones(len(D)),nv(D,'payout')))
 r.update(reduction(D,ex,k))
 r.update(flagged=int(v.sum()),flagged_games=int(D.loc[v,'cluster_game'].nunique()),
  retained=int(k.sum()),stake=float(len(D)),profit=float(gain.sum()),
  gross_losses_prevented_usd=float(np.sum(v&(pr<0))),
  foregone_profits_usd=float(pr[v&(pr>0)].sum()),
  baseline_pnl=float(pr.sum()),retained_pnl=float(pr[k].sum()),
  baseline_roi=float((hit-cost).sum()/cost.sum()),
  retained_roi=float((hit[k]-cost[k]).sum()/cost[k].sum()) if k.any() else None,
  flagged_bust_rate=float((1-hit[v]).mean()) if v.any() else None,
  retained_bust_rate=float((1-hit[k]).mean()) if k.any() else None,
  flagged_excess_bust_pp=float(100*ex[v].mean()) if v.any() else None)
 r['roi']=r['retained_roi']
 if extra:r.update(extra)
 return put(r)

def ticket_mask(f):
 S=setup();T=S['T'];g=S['groups']
 return np.array([bool(np.asarray(f,bool)[g.get(c,np.array([],int))].any()) for c in T.combo],bool)

def ticket_eval(tm,veto,track,label,sport='CORE5',primary=None,forward=False,extra=None):
 S=setup();T=S['T'];L=S['L']
 tm=np.asarray(tm,bool);Z=T.loc[tm].reset_index(drop=True);v=np.asarray(veto,bool)[tm]
 r=record(track,label,Z,sport,primary,'ticket_veto',forward)
 if not len(Z):return put(r)
 st=nv(Z,'stake');pn=nv(Z,'pnl');gain=np.where(v,-pn,0.);k=~v
 r.update(ratio_stats(Z,gain,st));r.update(stability(Z,gain,st,nv(Z,'payout')))
 kept=set(Z.loc[k,'combo']);allc=set(Z.combo)
 ix=[i for c in allc for i in S['groups'].get(c,[])]
 LL=L.iloc[ix] if ix else L.iloc[:0]
 r['game_clusters']=int(Z.cluster_game.nunique())
 r['games']=int(LL.cluster_game.nunique())
 r['max_game_date']=str(max(Z.date_max.astype(str).max(),Z.game_date.max()))
 r.update(flagged=int(v.sum()),retained=int(k.sum()),stake=float(st.sum()),profit=float(gain.sum()),
  gross_losses_prevented_usd=float(-pn[v&(pn<0)].sum()),foregone_profits_usd=float(pn[v&(pn>0)].sum()),
  baseline_pnl=float(pn.sum()),baseline_roi=float(pn.sum()/st.sum()),
  retained_pnl=float(pn[k].sum()),retained_stake=float(st[k].sum()),
  retained_roi=float(pn[k].sum()/st[k].sum()) if st[k].sum()>0 else None,
  avoided_losing_tickets=int((v&(pn<0)).sum()),missed_winning_tickets=int((v&(pn>0)).sum()))
 r['roi']=r['retained_roi']
 H=LL[(LL.ask>=.8-1e-12)&LL.hit.isin([0,1])]
 if len(H):
  kh=H.combo.isin(kept).to_numpy()
  r.update(reduction(H.reset_index(drop=True),nv(H,'excess_bust'),kh))
 if extra:r.update(extra)
 return put(r)

FEATURES=['ask_logit','is_no','is_nba','is_nfl','is_nhl','bid_ask_spread','pre_spread','steam',
 'minutes_floor_rel','minutes_mean_rel','minutes_cv_last_10','minutes_delta_rel','starter_rate_last_10',
 'low_minute_games_last_10','return_flag','back_to_back','three_in_four','four_in_six','away_b2b',
 'pf_per_36_last_10','stat_threshold_vs_p10_floor','prior_10g_hit_rate','floor_gap','missed_team_games_last_10',
 'usage_delta_5_vs_20','injury_listed','n_prior']

def matrix(D):
 X=pd.DataFrame(index=D.index)
 a=np.clip(nv(D,'ask'),.01,.99);X['ask_logit']=np.log(a/(1-a))
 X['is_no']=D.side.astype(str).eq('no').astype(float).to_numpy()
 for sp in ['NBA','NFL','NHL']:X['is_'+sp.lower()]=D.sport.eq(sp).astype(float).to_numpy()
 scale=D.sport.map({'NBA':36.,'NHL':20.,'NFL':100.}).to_numpy(float)
 X['minutes_floor_rel']=nv(D,'min_minutes_last_5')/scale
 X['minutes_mean_rel']=nv(D,'minutes_mean_last_10')/scale
 X['minutes_delta_rel']=nv(D,'minutes_delta_5_vs_20')/scale
 X['return_flag']=np.where(np.isfinite(nv(D,'games_since_missed_game')),np.isin(nv(D,'games_since_missed_game'),[1,2]).astype(float),np.nan)
 for c in FEATURES:
  if c not in X:X[c]=nv(D,c)
 X=X[FEATURES].astype(float).replace([np.inf,-np.inf],np.nan)
 X['stat_threshold_vs_p10_floor']=X['stat_threshold_vs_p10_floor'].clip(-5,20)
 return X

def fit_predict(model,Train,Tests,features=None):
 from sklearn.impute import SimpleImputer
 from sklearn.preprocessing import StandardScaler
 from sklearn.pipeline import make_pipeline
 from sklearn.linear_model import LogisticRegression,Ridge
 from sklearn.ensemble import HistGradientBoostingClassifier
 features=features or FEATURES
 def xx(D):return matrix(D)[features].to_numpy(float)
 X=xx(Train);y=nv(Train,'bust').astype(int)
 if model=='logistic':
  est=make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),StandardScaler(),
    LogisticRegression(C=.1,max_iter=300))
 elif model=='ridge':
  est=make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),StandardScaler(),Ridge(alpha=100.))
 elif model=='hgb':
  est=make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),
    HistGradientBoostingClassifier(max_iter=70,learning_rate=.06,max_leaf_nodes=15,min_samples_leaf=80,
    l2_regularization=5.,early_stopping=False,random_state=19))
 elif model=='market_logistic':
  est=make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),StandardScaler(),LogisticRegression(C=1.,max_iter=300))
 else:raise ValueError(model)
 cnt=Train.groupby('cluster_game').cluster_game.transform('size').to_numpy(float)
 w=1/np.sqrt(cnt);w=w/w.mean()
 if model=='ridge':
  est.fit(X,y-(1-nv(Train,'ask')),ridge__sample_weight=w)
 else:
  if model=='hgb':est.fit(X,y,histgradientboostingclassifier__sample_weight=w)
  else:est.fit(X,y,logisticregression__sample_weight=w)
 def pred(D):
  if not len(D):return np.array([],float)
  z=xx(D)
  if model=='ridge':p=(1-nv(D,'ask'))+est.predict(z)
  else:p=est.predict_proba(z)[:,1]
  return np.clip(p,1e-5,1-1e-5)
 return pred,est

def model_walk(model,include_tickets=False,features=None):
 key=('model',model,include_tickets,tuple(features or []))
 if key in CACHE:return CACHE[key]
 S=setup();B=S['B'];L=S['L'];T=S['T']
 core=B.sport.isin(NONSHADOW).to_numpy()
 prop=B.leg_type.isin(['player_yes','player_no']).to_numpy()
 eligible=core&prop&settled(B)&(nv(B,'ask')>=.8-1e-12)
 pb=np.full(len(B),np.nan);pl=np.full(len(L),np.nan)
 b10=np.zeros(len(B),bool);b20=np.zeros(len(B),bool)
 l10=np.zeros(len(L),bool);l20=np.zeros(len(L),bool)
 # Ticket legs are evaluated on the ticket's placement/evaluation date.
 lday=np.array(['']*len(L),dtype=object)
 tmap=dict(zip(T.combo,T.eval_date))
 if include_tickets:lday=np.array([tmap.get(c,d) for c,d in zip(L.combo,L.game_date)],dtype=object)
 dates=sorted(set(B.loc[eligible,'game_date']) | (set(lday) if include_tickets else set()))
 folds=[];prev_scores=[]
 bd=B.game_date.to_numpy(str);bg=B.cluster_game.to_numpy(str)
 for day in dates:
  if day<S['cut'] and not (include_tickets and day in set(T.loc[T.forward265,'eval_date'])):continue
  ti=np.flatnonzero(eligible&(bd==day)) if day>=S['cut'] else np.array([],int)
  li=np.flatnonzero((lday==day)&L.sport.isin(NONSHADOW).to_numpy()&L.leg_type.isin(['player_yes','player_no']).to_numpy()) if include_tickets else np.array([],int)
  if not len(ti) and not len(li):continue
  testgames=set(bg[ti])|set(L.cluster_game.to_numpy(str)[li])
  tr=eligible&(bd<day)&~np.isin(bg,list(testgames))
  if tr.sum()<300 or len(set(bd[tr]))<5:continue
  Train=B.loc[tr].reset_index(drop=True)
  if Train.bust.nunique()<2:continue
  assert not(set(Train.cluster_game)&testgames)
  assert Train.game_date.max()<day
  pred,est=fit_predict(model,Train,[],features)
  # Thresholds use only earlier out-of-sample scores when available, otherwise training scores.
  if sum(len(x) for x in prev_scores)>=500:
   ref=np.concatenate(prev_scores)
  else:
   ref=pred(Train)
  q90=float(np.quantile(ref,.90));q80=float(np.quantile(ref,.80))
  if len(ti):
   p=pred(B.iloc[ti]);pb[ti]=p
   score=p-(1-nv(B.iloc[ti],'ask'))
   b10[ti]=score>=q90;b20[ti]=score>=q80
   prev_scores.append(score)
  if len(li):
   p=pred(L.iloc[li]);pl[li]=p
   score=p-(1-nv(L.iloc[li],'ask'))
   ok=bv(L.iloc[li],'pregame')&(nv(L.iloc[li],'ask')>=.8-1e-12)
   l10[li]=(score>=q90)&ok;l20[li]=(score>=q80)&ok
  folds.append(dict(date=str(day),train_n=int(tr.sum()),train_max=str(Train.game_date.max()),test_board=int(len(ti)),
    test_ticket_legs=int(len(li)),game_overlap=0,q90=q90,q80=q80))
 # Cross-date game overlap among evaluated board games: purge later appearances from model evaluation.
 seen={};cross=0
 for i in np.flatnonzero(np.isfinite(pb)):
  g=bg[i]
  if g not in seen:seen[g]=bd[i]
 first={}
 for i in np.flatnonzero(np.isfinite(pb)):
  g=bg[i];d=bd[i]
  if g not in first or d<first[g]:first[g]=d
 for i in np.flatnonzero(np.isfinite(pb)):
  if bd[i]!=first[bg[i]]:
   pb[i]=np.nan;b10[i]=b20[i]=False;cross+=1
 res=dict(pb=pb,pl=pl,b10=b10,b20=b20,l10=l10,l20=l20,folds=folds,cross_date_board_rows_excluded=cross)
 CACHE[key]=res
 return res

def model_report(model,subset='all',primary10=None,primary20=None,features=None,suffix=''):
 S=setup();B=S['B'];M=model_walk(model,features=features)
 m=np.isfinite(M['pb'])
 if subset in ['yes','no']:m&=B.side.eq(subset).to_numpy()
 elif subset in CORE:m&=B.sport.eq(subset).to_numpy()
 elif subset=='one_per_player':
  z=B.loc[m].sort_values(['t','ticker','side'],kind='stable').drop_duplicates(['sport','game_key','player'])
  mm=np.zeros(len(B),bool);mm[z.index]=True;m=mm
 D=B.loc[m].reset_index(drop=True)
 name=model+suffix
 sp=subset if subset in CORE else 'CORE5'
 y=nv(D,'bust');p=M['pb'][m];raw=1-nv(D,'ask')
 r=record('T1',f'model|{name}|{subset}|brier',D,sp,None,'brier',True)
 if len(D):
  diff=(raw-y)**2-(p-y)**2
  r.update(ratio_stats(D,diff,np.ones(len(D))))
  bm=float(np.mean((p-y)**2));br=float(np.mean((raw-y)**2))
  r.update(brier_model=bm,brier_raw=br,brier_skill=1-bm/br if br>0 else None,
   logloss_model=float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p))),
   logloss_raw=float(-np.mean(y*np.log(np.clip(raw,1e-5,1))+(1-y)*np.log(np.clip(1-raw,1e-5,1)))))
 put(r)
 board_eval(D,M['b10'][m],'T1',f'model|{name}|{subset}|top_decile',sp,primary10,True)
 board_eval(D,M['b20'][m],'T1',f'model|{name}|{subset}|top_quintile',sp,primary20,True)
 return dict(model=name,folds=M['folds'],cross_date_board_rows_excluded=M['cross_date_board_rows_excluded'])

def track1(s):
 S=setup();B=S['B'];L=S['L'];BF=S['BF'];LF=S['LF']
 core=B.sport.isin(NONSHADOW).to_numpy()
 prop=B.leg_type.isin(['player_yes','player_no']).to_numpy()&(nv(B,'ask')>=.8-1e-12)
 fw=(B.game_date>=S['cut']).to_numpy()
 allflags=ROLE+['adverse_steam','blowout','wide_bid_ask','same_player_stacking']
 if s in [0,1,2,3,4]:
  if s==0:m=core&prop&fw;label='forward';sp='CORE5'
  elif s==1:m=core&prop;label='all';sp='CORE5'
  elif s==2:m=core&prop&fw&B.side.eq('yes').to_numpy();label='forward_yes';sp='CORE5'
  elif s==3:m=core&prop&fw&B.side.eq('no').to_numpy();label='forward_no';sp='CORE5'
  else:
   z=B.loc[core&prop&fw].sort_values(['t','ticker','side'],kind='stable').drop_duplicates(['sport','game_key','player'])
   m=np.zeros(len(B),bool);m[z.index]=True;label='forward_one_per_player';sp='CORE5'
  D=B.loc[m].reset_index(drop=True)
  for f in allflags:
   pr='P01' if s==0 and f=='missed_>=2_of_last_10' else None
   flag_eval(D,BF[f][m],'T1',f'flag|board|{label}|{f}',sp,pr,s!=1)
  cov={sp0:dict(legs=int(len(g)),history=int(g.history_date.notna().sum()),stat_history=int(g.prior_10g_hit_rate.notna().sum()),
     fouls=int(g.pf_per_36_last_10.notna().sum())) for sp0,g in D.groupby('sport')}
  return dict(forward_cut=S['cut'],coverage=cov)
 if s in [5,6,7]:
  sp=['NBA','NFL','NHL'][s-5];m=B.sport.eq(sp).to_numpy()&prop&fw
  D=B.loc[m].reset_index(drop=True)
  for f in allflags:flag_eval(D,BF[f][m],'T1',f'flag|board|forward|{sp}|{f}',sp,None,True)
  return {}
 if s in [8,9]:
  T=S['T']
  cs=set(T.loc[T.forward265,'combo']) if s==8 else set(T.loc[T.dec26,'combo'])
  m=L.combo.isin(cs).to_numpy()&L.sport.isin(NONSHADOW).to_numpy()&bv(L,'pregame')&L.leg_type.isin(['player_yes','player_no']).to_numpy()&(nv(L,'ask')>=.8-1e-12)
  D=L.loc[m].reset_index(drop=True)
  for f in allflags:flag_eval(D,LF[f][m],'T1',f'flag|tickets|{"forward265" if s==8 else "dec26"}|{f}','CORE5',None,s==8)
  return {}
 if s==10:return model_report('logistic','all',primary20='P02')
 if s==11:return model_report('ridge','all')
 if s==12:return model_report('hgb','all',primary10='P03')
 if s==13:
  d={}
  for sub in ['yes','no']:d[sub]=model_report('logistic',sub)
  return d
 if s==14:
  d={'market':model_report('market_logistic','all',features=['ask_logit'],suffix='')}
  for sub in ['NBA','NFL','NHL']:d[sub]=model_report('hgb',sub)
  return d
 if s==15:
  d={'one_per_player':model_report('hgb','one_per_player')}
  d['logistic_one_per_player']=model_report('logistic','one_per_player')
  return d
 raise ValueError(s)

CATS=['in_game_placement','wide_bid_ask','adverse_sharp_steam','same_player_stacking','blowout_script','role_minutes_fatigue_floor']
CATLABEL={
 'in_game_placement':'In-game placement','wide_bid_ask':'Wide Kalshi bid-ask spread','adverse_sharp_steam':'Adverse sharp-book steam',
 'same_player_stacking':'Same-player multi-stat stacking','blowout_script':'Blowout script','role_minutes_fatigue_floor':'Role/minutes/injury-return/fatigue/floor',
 'unflagged':'Unflagged / unexplained tail variance'}

def taxonomy_matrix(D,F):
 role=np.zeros(len(D),bool)
 for f in ['bench','back_to_back','injury_return','shrinking_minutes','missed_>=2_of_last_10']:role|=F[f]
 M=np.column_stack([bv(D,'in_game'),F['wide_bid_ask'],F['adverse_steam'],F['same_player_stacking'],F['blowout'],role])
 return M.astype(bool)

def cohorts():
 S=setup();T=S['T'];L=S['L']
 return {
 'all574':np.ones(len(T),bool),
 'confirmed_pregame404':(T.all_pregame&T.sport.ne('NCAAB')).to_numpy(),
 'dec26':T.dec26.to_numpy(bool),
 'forward265':T.forward265.to_numpy(bool),
 'all_core5':T.sport.ne('NCAAB').to_numpy(),
 'ncaab':T.sport.eq('NCAAB').to_numpy()}

def decompose(D,M):
 n=len(D);out=dict(n=int(n),factors=[],waterfall=[],venn=[],subflags={})
 assigned=np.zeros(n,bool)
 for j,c in enumerate(CATS):
  m=M[:,j];new=m&~assigned;assigned|=m
  out['factors'].append(dict(factor=c,label=CATLABEL[c],count=int(m.sum()),pct=float(100*m.sum()/n) if n else None,
    exclusive_count=int((m&(M.sum(axis=1)==1)).sum())))
  out['waterfall'].append(dict(factor=c,label=CATLABEL[c],count=int(new.sum()),pct=float(100*new.sum()/n) if n else None,
    remaining=int((~assigned).sum())))
 out['waterfall'].append(dict(factor='unflagged',label=CATLABEL['unflagged'],count=int((~assigned).sum()),
   pct=float(100*(~assigned).sum()/n) if n else None,remaining=0))
 out['flagged']=int(assigned.sum());out['flagged_pct']=float(100*assigned.mean()) if n else None
 out['unflagged']=int((~assigned).sum());out['unflagged_pct']=float(100*(~assigned).mean()) if n else None
 cnt=collections.Counter('+'.join(CATS[j] for j in range(len(CATS)) if row[j]) or 'unflagged' for row in M)
 out['venn']=[dict(combination=k,count=int(v),pct=float(100*v/n)) for k,v in cnt.most_common()]
 assert sum(x['count'] for x in out['waterfall'])==n
 return out

def autopsy(name,save=False):
 S=setup();T=S['T'];L=S['L'];LF=S['LF'];tm=cohorts()[name]
 cs=set(T.loc[tm,'combo'])
 m=L.combo.isin(cs).to_numpy()
 if name=='dec26':
  # Keep all legs of the 40 December 26 tickets; verify dates below.
  pass
 high=m&(nv(L,'ask')>=.8-1e-12)
 bust=high&(nv(L,'hit')==0)
 ix=np.flatnonzero(bust)
 D=L.iloc[ix].reset_index(drop=True)
 fullM=taxonomy_matrix(L,LF);M=fullM[ix]
 # Unique ticker-side: union of pre-placement factors observed across its ticket occurrences.
 uniq=collections.OrderedDict()
 for j,r in D.iterrows():
  k=(str(r.ticker),str(r.side))
  if k not in uniq:uniq[k]=[j,M[j].copy()]
  else:uniq[k][1]|=M[j]
 ui=[v[0] for v in uniq.values()]
 UM=np.array([v[1] for v in uniq.values()],bool).reshape(-1,len(CATS))
 U=D.iloc[ui].reset_index(drop=True) if len(D) else D.copy()
 occ=decompose(D,M);un=decompose(U,UM)
 for f in ROLE+['A_2.0','B','C','D','ABCD_2.0']:
  vals=LF[f][ix]
  uc=sum(bool(vals[np.array([j for j in range(len(D)) if (str(D.ticker.iloc[j]),str(D.side.iloc[j]))==k],int)].any()) for k in []) if False else None
  keys=set((str(D.ticker.iloc[j]),str(D.side.iloc[j])) for j in np.flatnonzero(vals))
  un['subflags'][f]=dict(count=len(keys),pct=float(100*len(keys)/len(U)) if len(U) else None)
  occ['subflags'][f]=dict(count=int(vals.sum()),pct=float(100*vals.mean()) if len(D) else None)

 Z=T.loc[tm].reset_index(drop=True)
 ticket_rows=[]
 for r in Z.itertuples():
  gi=S['groups'].get(r.combo,np.array([],int))
  legs=L.iloc[gi]
  hb=gi[(nv(legs,'ask')>=.8-1e-12)&(nv(legs,'hit')==0)] if len(gi) else np.array([],int)
  anyf=fullM[hb].any(axis=0) if len(hb) else np.zeros(len(CATS),bool)
  first=next((CATS[j] for j in range(len(CATS)) if anyf[j]),'unflagged' if len(hb) else 'no_high_prob_bust')
  # Any observable warning on the ticket before placement, including legs that ultimately hit.
  ticket_any=fullM[gi].any(axis=0) if len(gi) else np.zeros(len(CATS),bool)
  ticket_rows.append(dict(combo=r.combo,tag=str(getattr(r,'tag','')),date=str(r.date_max),sports=str(r.sports),
   stake=float(r.stake),pnl=float(r.pnl),payout=float(r.payout),legs=int(len(gi)),
   busted_legs=int((legs.hit==0).sum()),busted_high_prob_legs=int(len(hb)),
   first_busted_leg_factor=first,factors=[CATS[j] for j in range(len(CATS)) if anyf[j]],
   any_ticket_factor=bool(ticket_any.any()),
   ticket_factors=[CATS[j] for j in range(len(CATS)) if ticket_any[j]],
   abcd_2_0=bool(LF['ABCD_2.0'][gi].any()) if len(gi) else False))
 TR=pd.DataFrame(ticket_rows)
 waterfall=[]
 if len(TR):
  for c in CATS+['unflagged','no_high_prob_bust']:
   z=TR[TR.first_busted_leg_factor==c]
   waterfall.append(dict(factor=c,label=CATLABEL.get(c,'No busted high-probability leg'),tickets=int(len(z)),
     loss_usd=float(-z.loc[z.pnl<0,'pnl'].sum()),pnl=float(z.pnl.sum())))
  anywarn=TR.any_ticket_factor.to_numpy(bool)
 else:anywarn=np.array([],bool)
 H=L.loc[high]
 result=dict(cohort=name,tickets=int(len(Z)),stake=float(Z.stake.sum()),pnl=float(Z.pnl.sum()),
  roi=float(Z.pnl.sum()/Z.stake.sum()) if len(Z) else None,
  high_prob_leg_occurrences=int(high.sum()),high_prob_graded=int((high&L.hit.isin([0,1]).to_numpy()).sum()),
  high_prob_ungraded=int((high&~L.hit.isin([0,1]).to_numpy()).sum()),
  expected_high_prob_busts=float((1-L.loc[high&L.hit.isin([0,1]).to_numpy(),'ask']).sum()),
  unique=un,occurrences=occ,ticket_waterfall=waterfall,
  coverage=dict(busted_occurrences=int(len(D)),
    player_history=int(D.history_date.notna().sum()) if len(D) else 0,
    player_props=int(D.leg_type.isin(['player_yes','player_no']).sum()) if len(D) else 0,
    bid_ask=int(D.bid_ask_spread.notna().sum()) if len(D) else 0,
    steam=int(D.steam.notna().sum()) if len(D) else 0,
    pregame_spread=int(D.pre_spread.notna().sum()) if len(D) else 0,
    timing_unknown=int(bv(D,'timing_unknown').sum()) if len(D) else 0),
  tickets_with_any_warning=int(anywarn.sum()),
  loss_on_tickets_with_any_warning=float(-TR.loc[anywarn&(TR.pnl<0),'pnl'].sum()) if len(TR) else 0.,
  pnl_on_tickets_with_any_warning=float(TR.loc[anywarn,'pnl'].sum()) if len(TR) else 0.)
 if save:
  U2=U.copy()
  for j,c in enumerate(CATS):U2['tax_'+c]=UM[:,j]
  U2['tax_first']=[next((CATS[j] for j in range(len(CATS)) if row[j]),'unflagged') for row in UM]
  cols=['ticker','side','sport','game_key','game_date','ask','leg_type','player','hist_player','history_date','bid_ask_spread','spread_source','steam','pre_spread']+[
   'tax_'+c for c in CATS]+['tax_first']
  U2[[c for c in cols if c in U2]].to_csv(OUT/f'autopsy_{name}_unique_busted_legs.csv',index=False)
  TR.to_json(OUT/f'autopsy_{name}_tickets.jsonl',orient='records',lines=True)
 return result

def track2(s):
 S=setup();T=S['T'];L=S['L'];LF=S['LF'];k=s-16
 if k in [0,1,2]:
  name=['all574','confirmed_pregame404','dec26'][k]
  return dict(autopsy=autopsy(name,True))
 if k==3:
  return dict(autopsies={n:autopsy(n,False) for n in ['forward265','all_core5','ncaab']})
 if k==4:
  # Forward real-ticket legs: taxonomy union and individual factors.
  cs=set(T.loc[T.forward265,'combo'])
  m=L.combo.isin(cs).to_numpy()&L.sport.isin(NONSHADOW).to_numpy()&(nv(L,'ask')>=.8-1e-12)&bv(L,'pregame')
  D=L.loc[m].reset_index(drop=True);M=taxonomy_matrix(L,LF)[m]
  flag_eval(D,M[:,1:].any(axis=1),'T2','taxonomy|forward265|any_pregame_factor','CORE5','P04',True)
  for j,c in enumerate(CATS[1:],1):
   flag_eval(D,M[:,j],'T2',f'taxonomy|forward265|{c}','CORE5',None,True)
  return {}
 if k==5:
  for name in ['all574','confirmed_pregame404','dec26']:
   cs=set(T.loc[cohorts()[name],'combo'])
   m=L.combo.isin(cs).to_numpy()&(nv(L,'ask')>=.8-1e-12)
   M=taxonomy_matrix(L,LF)
   for sp in CORE:
    mm=m&L.sport.eq(sp).to_numpy()
    if not mm.any():continue
    D=L.loc[mm].reset_index(drop=True)
    flag_eval(D,M[mm].any(axis=1),'T2',f'taxonomy|{name}|{sp}|any_factor',sp,None,False)
  return {}
 if k==6:
  # Correlated busts within tickets and games.
  out={}
  for name in ['all574','confirmed_pregame404','dec26']:
   cs=set(T.loc[cohorts()[name],'combo'])
   H=L[L.combo.isin(cs)&(L.ask>=.8-1e-12)&L.hit.isin([0,1])].copy()
   counts=collections.defaultdict(lambda:dict(pairs=0,co_busts=0,expected_co_busts=0.))
   for c,g in H.groupby('combo',sort=False):
    rec=g[['sport','game_key','player','leg_type','hit','ask']].to_dict('records')
    for a,b in itertools.combinations(rec,2):
     sameg=(a['sport'],a['game_key'])==(b['sport'],b['game_key'])
     samep=sameg and a['player'] and a['player']==b['player']
     typ='same_player' if samep else ('same_game_different_player' if sameg else 'different_game')
     z=counts[typ];z['pairs']+=1;z['co_busts']+=int(a['hit']==0 and b['hit']==0)
     z['expected_co_busts']+=float((1-a['ask'])*(1-b['ask']))
   out[name]=dict(counts)
   for typ,z in counts.items():
    z['co_bust_rate']=z['co_busts']/z['pairs'] if z['pairs'] else None
    z['independent_expected_rate']=z['expected_co_busts']/z['pairs'] if z['pairs'] else None
   # Ticket-level concentration.
   per=H.assign(b=(H.hit==0).astype(int)).groupby('combo').b.sum()
   out[name]['ticket_bust_count_distribution']={str(int(a)):int(b) for a,b in per.value_counts().sort_index().items()}
  # Record descriptive factor tests on Dec 26 unique legs.
  cs=set(T.loc[T.dec26,'combo'])
  m=L.combo.isin(cs).to_numpy()&(nv(L,'ask')>=.8-1e-12)
  D=L.loc[m].copy();M=taxonomy_matrix(L,LF)[m]
  D['_any']=M.any(axis=1)
  D=D.sort_values(['t','combo'],kind='stable').drop_duplicates(['ticker','side']).reset_index(drop=True)
  sp='NCAAB' if D.sport.eq('NCAAB').any() else 'CORE5'
  flag_eval(D,D._any.to_numpy(bool),'T2','taxonomy|dec26|unique|any_factor',sp,None,False)
  return dict(correlations=out)
 if k==7:
  # Compare hit and bust rates by taxonomy factor; check alternative Dec 26 definitions.
  out={}
  for name in ['all574','confirmed_pregame404','dec26']:
   cs=set(T.loc[cohorts()[name],'combo'])
   m=L.combo.isin(cs).to_numpy()&(nv(L,'ask')>=.8-1e-12)&L.hit.isin([0,1]).to_numpy()
   D=L.loc[m].reset_index(drop=True);M=taxonomy_matrix(L,LF)[m]
   rows=[]
   for j,c in enumerate(CATS+['unflagged']):
    f=M[:,j] if j<len(CATS) else ~M.any(axis=1)
    z=D.loc[f]
    rows.append(dict(factor=c,graded_legs=int(len(z)),busts=int((z.hit==0).sum()),hits=int((z.hit==1).sum()),
      bust_rate=float((z.hit==0).mean()) if len(z) else None,mean_ask=float(z.ask.mean()) if len(z) else None))
   out[name]=rows
  cs=set(T.loc[T.dec26,'combo'])
  D=L[L.combo.isin(cs)&(L.ask>=.8-1e-12)&(L.hit==0)]
  out['dec26_count_checks']=dict(occurrences=int(len(D)),unique_ticker_side=int(D[['ticker','side']].drop_duplicates().shape[0]),
    unique_ticker=int(D.ticker.nunique()),
    unique_ticker_side_game_date_dec26=int(D.loc[D.game_date==MAX,['ticker','side']].drop_duplicates().shape[0]),
    unique_core5=int(D.loc[D.sport.isin(NONSHADOW),['ticker','side']].drop_duplicates().shape[0]))
  # Log timing diagnostics on all tickets.
  m=L.combo.isin(set(T.combo)).to_numpy()&(nv(L,'ask')>=.8-1e-12)
  D=L.loc[m].reset_index(drop=True)
  for f in ['in_game','timing_unknown']:
   flag_eval(D,bv(D,f),'T2',f'taxonomy|all574|{f}', 'NCAAB' if D.sport.eq('NCAAB').any() else 'CORE5')
  return dict(hit_vs_bust=out)
 raise ValueError(s)

def gates():
 if 'gates' in CACHE:return CACHE['gates']
 S=setup();B=S['B'];L=S['L'];T=S['T'];BF=S['BF'];LF=S['LF']
 core=B.sport.isin(NONSHADOW).to_numpy()&settled(B)&(nv(B,'ask')>=.8-1e-12)
 bd=B.game_date.to_numpy(str);bg=B.cluster_game.to_numpy(str)
 tmap=dict(zip(T.combo,T.eval_date))
 ld=np.array([tmap.get(c,d) for c,d in zip(L.combo,L.game_date)],dtype=str)
 lg=L.cluster_game.to_numpy(str)
 gb=BF['ABCD_2.0'].copy();gl=LF['ABCD_2.0'].copy()
 extra_b=np.zeros(len(B),bool);extra_l=np.zeros(len(L),bool)
 folds=[]
 for day in sorted(set(bd)|set(ld)):
  bi=np.flatnonzero(bd==day);li=np.flatnonzero(ld==day)
  tg=set(bg[bi])|set(lg[li])
  tr=core&(bd<day)&~np.isin(bg,list(tg))
  chosen=[];scores={}
  if tr.sum()>=300 and len(set(bd[tr]))>=5:
   for f in GATE_CAND:
    m=tr&BF[f]
    inc=m&~BF['ABCD_2.0']
    use=inc if inc.sum()>=30 else m
    if use.sum()>=30 and len(set(bg[use]))>=10:
     ex=float(nv(B,'excess_bust')[use].mean())
     cost=nv(B,'cost')[use];hit=nv(B,'hit')[use]
     roi=float((hit-cost).sum()/cost.sum())
     scores[f]=dict(n=int(use.sum()),excess_bust=ex,roi=roi)
   chosen=sorted([f for f,v in scores.items() if v['excess_bust']>.01 and v['roi']<0],
      key=lambda f:(-scores[f]['excess_bust'],f))[:2]
   for f in chosen:
    extra_b[bi]|=BF[f][bi];extra_l[li]|=LF[f][li]
   assert not(set(bg[tr])&tg)
  folds.append(dict(date=str(day),train_n=int(tr.sum()),train_max=str(max(bd[tr])) if tr.any() else None,
    chosen=chosen,scores=scores,game_overlap=0))
 gb|=extra_b;gl|=extra_l
 res=dict(gb=gb,gl=gl,extra_b=extra_b,extra_l=extra_l,folds=folds)
 CACHE['gates']=res
 return res

def board_forward():
 S=setup();B=S['B']
 m=B.sport.isin(NONSHADOW).to_numpy()&(B.game_date>=S['cut']).to_numpy()&settled(B)&(nv(B,'ask')>=.8-1e-12)
 # Exclude later appearances of a game already evaluated on an earlier date.
 first=B.groupby('cluster_game').game_date.transform('min')
 cross=m&(B.game_date!=first).to_numpy()
 return m&~cross,int(cross.sum())

def track3(s):
 S=setup();B=S['B'];L=S['L'];T=S['T'];BF=S['BF'];LF=S['LF'];G=gates();k=s-24
 bm,cross=board_forward()
 fw=T.forward265.to_numpy(bool);dec=T.dec26.to_numpy(bool)
 if k==0:
  D=B.loc[bm].reset_index(drop=True)
  board_eval(D,G['gb'][bm],'T3','gate|board|forward|enhanced','CORE5','P05',True)
  board_eval(D,BF['ABCD_2.0'][bm],'T3','gate|board|forward|ABCD_2.0','CORE5',None,True)
  board_eval(D,G['extra_b'][bm]&~BF['ABCD_2.0'][bm],'T3','gate|board|forward|incremental','CORE5',None,True)
  return dict(forward_cut=S['cut'],cross_date_board_rows_excluded=cross,gate_folds=G['folds'])
 if k==1:
  v=ticket_mask(G['gl']);a=ticket_mask(LF['ABCD_2.0'])
  ticket_eval(fw,v,'T3','gate|tickets|forward265|enhanced','CORE5','P06',True)
  ticket_eval(fw,a,'T3','gate|tickets|forward265|ABCD_2.0','CORE5',None,True)
  ticket_eval(fw,v&~a,'T3','gate|tickets|forward265|incremental','CORE5','P07',True)
  return dict(gate_folds=G['folds'])
 if k==2:
  M=model_walk('logistic',include_tickets=True)
  # Full board: model only scores player props; other legs retain rule-based gate.
  D=B.loc[bm].reset_index(drop=True)
  v=G['gb']|M['b20']
  board_eval(D,v[bm],'T3','gate|board|forward|enhanced_plus_logistic','CORE5','P08',True)
  ticket_eval(fw,ticket_mask(G['gl']|M['l20']),'T3','gate|tickets|forward265|enhanced_plus_logistic','CORE5',None,True)
  ticket_eval(dec,ticket_mask(G['gl']|M['l20']),'T3','gate|tickets|dec26|enhanced_plus_logistic',
    'NCAAB' if (T.loc[dec,'sport']=='NCAAB').any() else 'CORE5',None,False)
  return dict(model_folds=M['folds'])
 if k==3:
  sp='NCAAB' if (T.loc[dec,'sport']=='NCAAB').any() else 'CORE5'
  for name,f in [('enhanced',G['gl']),('ABCD_2.0',LF['ABCD_2.0']),('incremental',G['extra_l'])]:
   v=ticket_mask(f)
   if name=='incremental':v=v&~ticket_mask(LF['ABCD_2.0'])
   ticket_eval(dec,v,'T3',f'gate|tickets|dec26|{name}',sp,None,False)
   ticket_eval(dec&T.sport.ne('NCAAB').to_numpy(),v,'T3',f'gate|tickets|dec26_core5|{name}','CORE5',None,False)
  v=ticket_mask(G['gl']);a=ticket_mask(LF['ABCD_2.0'])
  out=T.loc[dec,['combo','tag','sports','stake','pnl','all_pregame']].copy()
  out['enhanced_skip']=v[dec];out['abcd_skip']=a[dec]
  out.to_csv(OUT/'dec26_ticket_gate_decisions.csv',index=False)
  return {}
 if k==4:
  # One contract per game, selected causally by earliest quote.
  z=B.loc[bm].sort_values(['t','ticker','side'],kind='stable').drop_duplicates('cluster_game')
  m=np.zeros(len(B),bool);m[z.index]=True
  D=B.loc[m].reset_index(drop=True)
  for name,f in [('enhanced',G['gb']),('ABCD_2.0',BF['ABCD_2.0'])]:
   board_eval(D,f[m],'T3',f'gate|board|forward_one_per_game|{name}','CORE5',None,True)
  return {}
 if k==5:
  for sp in CORE:
   m=B.sport.eq(sp).to_numpy()&(B.game_date>=S['cut']).to_numpy()&settled(B)
   D=B.loc[m].reset_index(drop=True)
   if len(D):board_eval(D,G['gb'][m],'T3',f'gate|board|forward|{sp}|enhanced',sp,None,True)
  return {}
 if k==6:
  co=cohorts()
  for name in ['all574','confirmed_pregame404','all_core5','ncaab']:
   tm=co[name];sp='NCAAB' if (T.loc[tm,'sport']=='NCAAB').any() else 'CORE5'
   for rule,f in [('enhanced',G['gl']),('ABCD_2.0',LF['ABCD_2.0'])]:
    ticket_eval(tm,ticket_mask(f),'T3',f'gate|tickets|{name}|{rule}',sp,None,False)
  return {}
 if k==7:
  # Monthly stability.
  months=sorted(set(B.loc[bm,'game_date'].str[:7]))
  for mo in months:
   m=bm&B.game_date.str[:7].eq(mo).to_numpy()
   board_eval(B.loc[m].reset_index(drop=True),G['gb'][m],'T3',f'gate|board|forward|month={mo}|enhanced','CORE5',None,True)
  for mo in sorted(set(T.loc[fw,'game_date'].str[:7])):
   m=fw&T.game_date.str[:7].eq(mo).to_numpy()
   ticket_eval(m,ticket_mask(G['gl']),'T3',f'gate|tickets|forward265|month={mo}|enhanced','CORE5',None,True)
  return {}
 if k==8:
  M=model_walk('hgb',include_tickets=True)
  D=B.loc[bm].reset_index(drop=True)
  board_eval(D,(G['gb']|M['b10'])[bm],'T3','gate|board|forward|enhanced_plus_hgb_decile','CORE5',None,True)
  ticket_eval(fw,ticket_mask(G['gl']|M['l10']),'T3','gate|tickets|forward265|enhanced_plus_hgb_decile','CORE5',None,True)
  ticket_eval(dec,ticket_mask(G['gl']|M['l10']),'T3','gate|tickets|dec26|enhanced_plus_hgb_decile',
    'NCAAB' if (T.loc[dec,'sport']=='NCAAB').any() else 'CORE5',None,False)
  return dict(model_folds=M['folds'])
 if k==9:
  # Fixed union diagnostic and market-quality extension.
  fixed=np.zeros(len(B),bool);fixedl=np.zeros(len(L),bool)
  for f in ['injury_return','shrinking_minutes','missed_>=2_of_last_10']:
   fixed|=BF[f];fixedl|=LF[f]
  D=B.loc[bm].reset_index(drop=True)
  board_eval(D,(BF['ABCD_2.0']|fixed)[bm],'T3','gate|board|forward|ABCD_plus_fixed_role','CORE5',None,True)
  board_eval(D,(G['gb']|BF['wide_bid_ask'])[bm],'T3','gate|board|forward|enhanced_plus_wide_spread','CORE5',None,True)
  ticket_eval(fw,ticket_mask(LF['ABCD_2.0']|fixedl),'T3','gate|tickets|forward265|ABCD_plus_fixed_role','CORE5',None,True)
  ticket_eval(fw,ticket_mask(G['gl']|LF['wide_bid_ask']),'T3','gate|tickets|forward265|enhanced_plus_wide_spread','CORE5',None,True)
  return {}
 if k==10:
  # Player props and game markets separately.
  prop=B.leg_type.isin(['player_yes','player_no']).to_numpy()
  for name,mm in [('player_props',prop),('game_markets',~prop),('liquid',nv(B,'bid_ask_spread')<=.03+1e-9)]:
   m=bm&mm
   board_eval(B.loc[m].reset_index(drop=True),G['gb'][m],'T3',f'gate|board|forward|{name}|enhanced','CORE5',None,True)
  return {}
 if k==11:
  # Ablations: enhanced gate without each original ABCD component.
  for rem in ['A_2.0','B','C','D']:
   f=G['extra_l'].copy();b=G['extra_b'].copy()
   for c in ['A_2.0','B','C','D']:
    if c!=rem:f|=LF[c];b|=BF[c]
   ticket_eval(fw,ticket_mask(f),'T3',f'gate|tickets|forward265|enhanced_without_{rem}','CORE5',None,True)
   board_eval(B.loc[bm].reset_index(drop=True),b[bm],'T3',f'gate|board|forward|enhanced_without_{rem}','CORE5',None,True)
  v=ticket_mask(G['gl'])
  out=T[['combo','tag','sports','game_date','date_max','stake','pnl','forward265','dec26']].copy()
  out['enhanced_skip']=v;out['abcd_skip']=ticket_mask(LF['ABCD_2.0'])
  out.to_csv(OUT/'all_ticket_gate_decisions.csv',index=False)
  return {}
 raise ValueError(s)

if __name__=='__main__':
 start=time.time()
 if 0<=SHARD<16:details=track1(SHARD)
 elif 16<=SHARD<24:details=track2(SHARD)
 elif 24<=SHARD<36:details=track3(SHARD)
 else:raise ValueError(SHARD)
 names=[r['hypothesis'] for r in LEDGER]
 assert len(names)==len(set(names)),[n for n,c in collections.Counter(names).items() if c>1][:10]
 dump(OUT/'ledger.json',LEDGER);dump(OUT/'details.json',details)
 dump(OUT/'verification.json',dict(shard=SHARD,version='AFL-19',seconds=time.time()-start,
  preregistration_sha256=hashlib.sha256(PREPATH.read_bytes()).hexdigest(),checks=CHECKS,
  max_game_date=max([v['max'] for v in CHECKS.values() if v.get('max')],default=None),
  rows_ge_2026_12_27=sum(v['rows_ge_2026_12_27'] for v in CHECKS.values()),tests=len(LEDGER)))
 print('AFL-19 shard',SHARD,'tests',len(LEDGER),'seconds',round(time.time()-start,1),flush=True)
