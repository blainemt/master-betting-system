#!/usr/bin/env python3
"""AFL-20 research/paper only."""
import os,sys,json,math,argparse,collections,warnings,re,gzip,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from scipy import stats
warnings.filterwarnings('ignore')
IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'))
OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'));OUT.mkdir(parents=True,exist_ok=True)
MAX='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB'];CORE5=['NBA','NFL','NHL','NCAAF','MLB']
ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=int(os.environ.get('AGENT37_SHARD_INDEX','0')))
SHARD=ap.parse_args().shard
LEDGER=[];CHECKS={};DETAILS={}
def find(n):
 h=sorted(IN.rglob(n))
 if not h:raise FileNotFoundError(n)
 return h[0]
def clean(o):
 if isinstance(o,dict):return {str(k):clean(v) for k,v in o.items()}
 if isinstance(o,(list,tuple,set)):return [clean(v) for v in o]
 if isinstance(o,np.ndarray):return clean(o.tolist())
 if isinstance(o,np.integer):return int(o)
 if isinstance(o,np.bool_):return bool(o)
 if isinstance(o,(float,np.floating)):return float(o) if np.isfinite(o) else None
 if o is pd.NA or o is pd.NaT:return None
 return o
def dump(p,d):Path(p).write_text(json.dumps(clean(d),indent=2,allow_nan=False))
PREPATH=find('preregistration.json');PRE=json.load(open(PREPATH))
assert len(PRE['primary_hypotheses'])<=6
def data(n):
 d=pd.read_parquet(find(n))
 for c in ['game_date','date_min','date_max','placed_date','eval_date']:
  if c in d:
   v=d[c].dropna().astype(str).str[:10];bad=int((v>='2026-12-27').sum());assert bad==0,(n,c,bad)
   CHECKS[n+':'+c]=dict(rows=len(d),max=str(v.max()) if len(v) else None,rows_ge_2026_12_27=bad)
 if 'sport' in d:assert set(d.sport.dropna().astype(str))<=set(CORE+['CORE5'])
 return d.reset_index(drop=True)

def cluster(effect,inf,labels):
 codes,uni=pd.factorize(pd.Series(labels).astype(str),sort=False);g=len(uni)
 if len(inf)<3 or g<2:return None,None
 sums=np.bincount(codes,weights=np.asarray(inf,float),minlength=g)
 se=math.sqrt(float((sums**2).sum())*g/(g-1))
 if se<=1e-14:return None,None
 t=float(effect/se)
 return t,float(2*stats.t.sf(abs(t),g-1))
def infer(D,effect,inf):
 tg,pg=cluster(effect,inf,D.cluster_game);td,pdt=cluster(effect,inf,D.game_date)
 return dict(effect=float(effect),t_game=tg,t_date=td,p_game=pg,p_date=pdt,
  p_conservative=max(pg,pdt) if pg is not None and pdt is not None else None)
def ratio(D,y,w):
 y=np.asarray(y,float);w=np.asarray(w,float);tot=w.sum()
 if not len(y) or tot<=0:return dict(effect=None,t_game=None,t_date=None,p_game=None,p_date=None,p_conservative=None)
 m=float(y.sum()/tot)
 return infer(D,m,(y-m*w)/tot)
def stability(D,y,w,payout):
 y=np.asarray(y,float);w=np.asarray(w,float)
 if not len(y):return dict(ex_top=None,ex_top_saving=None,lodo_min=None,lodo_max=None)
 out={}
 for name,idx in [('ex_top',int(np.argmax(np.nan_to_num(payout,nan=-np.inf)))),('ex_top_saving',int(np.argmax(y)))]:
  k=np.ones(len(y),bool);k[idx]=False
  out[name]=float(y[k].sum()/w[k].sum()) if w[k].sum()>0 else None
 a=pd.DataFrame({'d':D.game_date.astype(str).to_numpy(),'y':y,'w':w}).groupby('d').sum()
 den=w.sum()-a.w
 lo=((y.sum()-a.y)/den)[den>0]
 out.update(lodo_min=float(lo.min()) if len(lo) else None,lodo_max=float(lo.max()) if len(lo) else None)
 return out
def record(track,label,D,sport='CORE5',kind='diagnostic',forward=False,**kw):
 primary=next((p['id'] for p in PRE['primary_hypotheses'] if p['label']==f'{track}|{label}'),None)
 r=dict(version='AFL-20',track=track,shard=SHARD,hypothesis=f'{track}|{label}',primary=bool(primary),primary_id=primary,
  testing_family='primary_preregistered' if primary else 'exploratory_diagnostic',description=label,sport=sport,kind=kind,
  forward=bool(forward),shadow=bool(sport=='NCAAB'),n=int(len(D)),
  games=int(D.cluster_game.nunique()) if len(D) else 0,dates=int(D.game_date.nunique()) if len(D) else 0,
  effect=None,t_game=None,t_date=None,p_game=None,p_date=None,p_conservative=None,roi=None,profit=None,
  ex_top=None,ex_top_saving=None,lodo_min=None,lodo_max=None,max_game_date=str(D.game_date.max()) if len(D) else None)
 r.update(kw);LEDGER.append(clean(r));return r

def policies():
 P=[dict(name='baseline'),dict(name='gate',gate=True)]
 caps=[]
 for k in [1,2]:caps.append((f'leg{k}',dict(leg=k)))
 for k in [2,3]:caps.append((f'game{k}',dict(game=k)))
 for k in [4,6,8]:caps.append((f'legs{k}',dict(legs=k)))
 for k in [10,25,50]:caps.append((f'mult{k}',dict(mult=k)))
 for name,c in caps:P.append(dict(name=name,**c))
 for name,c in caps:P.append(dict(name='gate+'+name,gate=True,**c))
 for k in [1,2]:
  for name,c in caps[4:]:P.append(dict(name=f'gate+leg{k}+{name}',gate=True,leg=k,**c))
 return P

def track1():
 T=data('tickets20.parquet');L=data('ticket_legs20.parquet')
 assert len(T)==574 and int(T.forward265.sum())==265
 T['order_idx']=np.arange(len(T))
 # Unknown placement times cannot establish chronology; process known tickets first within their date
 # and skip unknown-time tickets only for exposure-cap policies.
 T['missing_time']=T.placed_t.isna()
 T=T.sort_values(['placed_date','missing_time','placed_t','order_idx'],kind='stable').reset_index(drop=True)
 legs={};games={}
 for c,g in L.groupby('combo',sort=False):
  legs[str(c)]=set(g.ticker.astype(str)+'|'+g.side.astype(str).str.lower())
  games[str(c)]=set(g.cluster_game.astype(str))
 T['payout']=T.pnl+T.stake
 P=policies()
 # Primary shard 0 contains the three primary ticket policies; remaining policies are distributed.
 primary_names={p['policy'] for p in PRE['primary_hypotheses'] if p['track']=='T1'}
 assigned=[]
 rest=[p for p in P if p['name'] not in primary_names]
 for p in P:
  if p['name'] in primary_names:
   if SHARD==0:assigned.append(p)
  elif rest.index(p)%14==SHARD:assigned.append(p)

 def simulate(p,historical=False):
  lc=collections.Counter();gc=collections.Counter();keep=np.zeros(len(T),bool)
  for i,r in enumerate(T.itertuples()):
   c=str(r.combo);day=str(r.placed_date);ls=legs.get(c,set());gs=games.get(c,set())
   ok=not(p.get('gate') and bool(r.enhanced_skip))
   if ok and 'legs' in p:ok=pd.notna(r.n_legs) and r.n_legs<=p['legs']
   if ok and 'mult' in p:ok=pd.notna(r.posted_mult) and np.isfinite(r.posted_mult) and r.posted_mult<=p['mult']
   if ok and ('leg' in p or 'game' in p):
    if bool(r.missing_time) or not ls:ok=False
    if ok and 'leg' in p:ok=all(lc[(day,l)]<p['leg'] for l in ls)
    if ok and 'game' in p:ok=all(gc[(day,g)]<p['game'] for g in gs)
   keep[i]=bool(ok)
   if ok or historical:
    for l in ls:lc[(day,l)]+=1
    for g in gs:gc[(day,g)]+=1
  return keep

 cohorts={'all574':np.ones(len(T),bool),'forward265':T.forward265.to_numpy(bool),'dec26':T.dec26.to_numpy(bool)}
 gatekeep=~T.enhanced_skip.to_numpy(bool)
 decisions={}
 def evaluate(p,keep,cohort,suffix='',primary_allowed=True):
  m=cohorts[cohort];Z=T.loc[m].reset_index(drop=True);k=keep[m];g=gatekeep[m]
  st=Z.stake.to_numpy(float);pn=Z.pnl.to_numpy(float);v=~k
  gain=np.where(v,-pn,0.)
  inc=np.where(k,pn,0.)-np.where(g,pn,0.)
  name=p['name']+suffix
  label=f'{cohort}|{name}'
  primary=next((q for q in PRE['primary_hypotheses'] if q['label']=='T1|'+label),None)
  y=inc if primary else gain
  daily=pd.DataFrame({'d':Z.placed_date.astype(str),'base':pn,'kept':np.where(k,pn,0.)}).groupby('d').sum()
  worst=float(daily.base.min()) if len(daily) else 0.;wk=float(daily.kept.min()) if len(daily) else 0.
  def drawdown(a):
   c=np.r_[0.,np.cumsum(np.asarray(a,float))]
   return float((np.maximum.accumulate(c)-c).max())
  ids=set(Z.combo.astype(str));LL=L[L.combo.astype(str).isin(ids)]
  keptids=set(Z.loc[k,'combo'].astype(str))
  KL=LL[LL.combo.astype(str).isin(keptids)]
  reuse=KL[['combo','ticker','side']].drop_duplicates().groupby(['ticker','side']).size()
  extra=dict(policy=name,cohort=cohort,retained=int(k.sum()),skipped=int(v.sum()),
   retained_winners=int((k&(pn>0)).sum()),retained_losers=int((k&(pn<0)).sum()),
   stake=float(st.sum()),baseline_pnl=float(pn.sum()),baseline_roi=float(pn.sum()/st.sum()) if st.sum() else None,
   profit=float(gain.sum()),gross_losses_prevented_usd=float(-pn[v&(pn<0)].sum()),
   foregone_profits_usd=float(pn[v&(pn>0)].sum()),
   retained_stake=float(st[k].sum()),retained_pnl=float(pn[k].sum()),
   retained_roi=float(pn[k].sum()/st[k].sum()) if st[k].sum()>0 else None,
   worst_day_baseline_usd=worst,worst_day_retained_usd=wk,
   worst_day_reduction_usd=float(wk-worst),
   max_drawdown_baseline_usd=drawdown(daily.base),max_drawdown_retained_usd=drawdown(daily.kept),
   incremental_savings_usd=float(inc.sum()),
   max_retained_leg_occurrences=int(reuse.max()) if len(reuse) else 0,
   effect_basis='incremental savings versus frozen AFL-19 gate, per baseline dollar' if primary else 'savings versus baseline, per baseline dollar')
  extra['roi']=extra['retained_roi']
  extra.update(ratio(Z,y,st));extra.update(stability(Z,y,st,Z.payout.to_numpy(float)))
  total=ratio(Z,gain,st)
  extra.update(total_t_game=total['t_game'],total_t_date=total['t_date'])
  ir=ratio(Z,inc,st);extra.update(incremental_t_game=ir['t_game'],incremental_t_date=ir['t_date'])
  extra['max_game_date']=str(max(Z.date_max.astype(str).max(),Z.game_date.astype(str).max())) if len(Z) else None
  r=record('T1',label,Z,kind='ticket_veto',forward=cohort=='forward265',**extra)
  r['games']=int(LL.cluster_game.nunique());r['game_clusters']=int(Z.cluster_game.nunique())
  LEDGER[-1]=clean(r)
  return r

 for p in assigned:
  keep=simulate(p);decisions[p['name']]=keep
  for co in cohorts:evaluate(p,keep,co)
  if p['name']=='gate':
   m=cohorts['forward265']
   saved=float(-T.loc[m&~keep,'pnl'].sum())
   assert abs(saved-270.58)<.02,saved
 if SHARD==13:
  # Sensitivity: count every earlier historical ticket, including those the policy would skip.
  for p in P:
   if p['name'] in ['gate+leg1','gate+leg2','gate+game2','gate+game3']:
    keep=simulate(p,historical=True)
    evaluate(p,keep,'forward265',suffix='|count_all_historical')
  for co,mask in [('all_core5',T.sport.ne('NCAAB').to_numpy()),('ncaab',T.sport.eq('NCAAB').to_numpy())]:
   cohorts[co]=mask
   for p in P:
    if p['name'] in ['gate','gate+leg1','gate+leg2','gate+leg2+legs8']:
     r=evaluate(p,simulate(p),co)
     if co=='ncaab':r['shadow']=True;r['sport']='NCAAB';LEDGER[-1]=clean(r)
  D=T[T.dec26]
  DL=L[L.combo.astype(str).isin(set(D.combo.astype(str)))]
  H=DL[(DL.ask>=.8-1e-12)&(DL.hit==0)]
  counts=H[['combo','ticker','side']].drop_duplicates().groupby(['ticker','side']).size()
  DETAILS['dec26_reuse']=dict(unique_busted_high_prob_legs=int(len(counts)),ticket_occurrences=int(counts.sum()),
    mean_occurrences=float(counts.mean()) if len(counts) else None,max_occurrences=int(counts.max()) if len(counts) else None)
  DETAILS['ticket_coverage']=dict(tickets=len(T),missing_placement=int(T.placed_t.isna().sum()),
    missing_multiplier=int(T.posted_mult.isna().sum()),multiplier_sources=T.posted_source.value_counts().to_dict(),
    tied_timestamp_tickets=int(T[T.placed_t.notna()].duplicated(['placed_date','placed_t'],keep=False).sum()))
  out=T[['combo','placed_date','placed_t','game_date','date_max','sports','stake','pnl','n_legs','posted_mult','posted_source','forward265','dec26']].copy()
  for p in P:out['keep_'+p['name']]=simulate(p)
  out.to_csv(OUT/'ticket_decisions20.csv',index=False)

FAIRS=['sb_consensus_fair','sharpest_available_fair','min_vig_book_fair']
BANDS={'0.15-0.85':(.15,.85),'0.20-0.80':(.20,.80),'0.80-0.95':(.80,.95)}

def prop_data():
 X=data('props20.parquet')
 assert ((X.sb_t_min<=X.sb_t)&(X.sb_t<=X.t)&(X.t<X.tipoff)).all()
 X=X[X.hit.isin([0,1])].copy()
 X['cluster_game']=X.sport.astype(str)+':gid:'+X.gid.astype(str)
 X['player_game']=X.cluster_game+'|'+X.player.astype(str)
 X['cost']=X.ask+.07*X.ask*(1-X.ask)
 X['profit']=X.hit/X.cost-1
 X['payout']=X.hit/X.cost
 X=X.sort_values(['t','bid_ask_spread','ticker','side'],kind='stable').reset_index(drop=True)
 ds=sorted(X.loc[X.sport.isin(CORE5),'game_date'].unique())
 cut=ds[int(math.floor(len(ds)*.20))]
 warm=set(X.loc[X.game_date<cut,'cluster_game'])
 X['forward']=(X.game_date>=cut)&~X.cluster_game.isin(warm)
 DETAILS['prop_coverage']=dict(forward_start=str(cut),rows=len(X),contract_sides=int(X[['ticker','side']].drop_duplicates().shape[0]),
   player_games=int(X.player_game.nunique()),games=int(X.cluster_game.nunique()),dates=int(X.game_date.nunique()))
 return X

def select(X,fair,th,band,spread,dedup=True,max_age=None):
 lo,hi=BANDS[band]
 m=X.ask.between(lo-1e-12,hi+1e-12)&(X.bid_ask_spread<=spread+1e-12)&((X[fair]-X.cost)>=th-1e-12)
 if max_age is not None:m&=(X.t-X.sb_t)<=max_age*60
 Z=X.loc[m]
 return Z.drop_duplicates(['player_game'] if dedup else ['ticker','side'],keep='first').reset_index(drop=True)

def bet(label,Z,sport='CORE5',forward=True,kind='prop_buy'):
 w=np.ones(len(Z));y=Z.profit.to_numpy(float)
 e=dict(profit=float(y.sum()),roi=float(y.mean()) if len(y) else None,
   hit_rate=float(Z.hit.mean()) if len(y) else None,mean_ask=float(Z.ask.mean()) if len(y) else None,
   mean_cost=float(Z.cost.mean()) if len(y) else None,
   median_sb_age_minutes=float(((Z.t-Z.sb_t)/60).median()) if len(y) else None)
 e.update(ratio(Z,y,w));e.update(stability(Z,y,w,Z.payout.to_numpy(float)))
 return record('T2',label,Z,sport,kind,forward,**e)

def inverse(label,Z,fair,th,sport='CORE5',forward=True):
 Z=Z.reset_index(drop=True)
 f=(Z.ask-Z[fair]).to_numpy(float)>=th-1e-12;u=~f
 b=1-Z.hit.to_numpy(float);nf=int(f.sum());nu=int(u.sum())
 e=dict(flagged=nf,unflagged=nu,flagged_bust_rate=float(b[f].mean()) if nf else None,
  unflagged_bust_rate=float(b[u].mean()) if nu else None,
  flagged_mean_ask=float(Z.ask.to_numpy()[f].mean()) if nf else None,
  flagged_excess_bust=float((b[f]-(1-Z.ask.to_numpy()[f])).mean()) if nf else None,
  flagged_roi=float(Z.profit.to_numpy()[f].mean()) if nf else None,
  unflagged_roi=float(Z.profit.to_numpy()[u].mean()) if nu else None,
  profit=float(-Z.profit.to_numpy()[f].sum()))
 if nf and nu:
  d=float(b[f].mean()-b[u].mean())
  inf=np.where(f,(b-b[f].mean())/nf,0.)-np.where(u,(b-b[u].mean())/nu,0.)
  e.update(infer(Z,d,inf))
  # Stability: exclude the flagged contract with the largest influence on the difference.
  idx=int(np.argmax(np.where(f,inf,-np.inf)))
  k=np.ones(len(Z),bool);k[idx]=False
  def diff(mask):
   a=mask&f;c=mask&u
   return float(b[a].mean()-b[c].mean()) if a.any() and c.any() else None
  e['ex_top']=diff(k);e['ex_top_saving']=e['ex_top']
  dates=Z.game_date.astype(str).to_numpy()
  lo=[diff(dates!=day) for day in sorted(set(dates))]
  lo=[v for v in lo if v is not None]
  e['lodo_min']=min(lo) if lo else None;e['lodo_max']=max(lo) if lo else None
 return record('T2',label,Z,sport,'inverse_veto',forward,**e)

def track2():
 X=prop_data()
 C=X[X.sport.isin(CORE5)].reset_index(drop=True)
 F=C[C.forward].reset_index(drop=True)
 tasks=[]
 for fair in FAIRS:
  for band in BANDS:
   for sp in [.03,.05]:
    for th in [.02,.03,.05,.07]:
     tasks.append(('main',fair,band,sp,th))
 # Put primary tasks on shard 14 by deterministic assignment below.
 def run(task):
  typ=task[0]
  if typ=='main':
   _,fair,band,sp,th=task
   lab=f'forward|{fair}|{band}|spread<={sp:.2f}|edge>={th:.2f}|one_per_player_game'
   bet(lab,select(F,fair,th,band,sp))
  elif typ=='allcontracts':
   _,fair,band,sp,th=task
   bet(f'forward|{fair}|{band}|spread<={sp:.2f}|edge>={th:.2f}|all_contracts',select(F,fair,th,band,sp,False),kind='diagnostic')
  elif typ=='breakdown':
   _,sport,fam=task
   Z=select(F[F.sport==sport], 'sb_consensus_fair',.03,'0.15-0.85',.05)
   if fam!='All':
    # Deduplicate within the requested sport/stat universe.
    Z=select(F[(F.sport==sport)&(F.family==fam)],'sb_consensus_fair',.03,'0.15-0.85',.05)
   bet(f'forward|breakdown|{sport}|{fam}|sb_consensus_fair|0.15-0.85|spread<=0.05|edge>=0.03',Z,sport=sport)
  elif typ=='inverse':
   _,period,fair,th,dedup,sport=task
   D=F if period=='forward' else C
   if sport!='CORE5':D=D[D.sport==sport]
   D=D[(D.ask>=.8-1e-12)&(D.bid_ask_spread<=.05+1e-12)]
   D=D.drop_duplicates(['player_game'] if dedup else ['ticker','side'],keep='first')
   inverse(f'{period}|inverse|{sport}|{fair}|gap>={th:.2f}|'+('one_per_player_game' if dedup else 'all_contracts'),D,fair,th,sport,period=='forward')
  elif typ=='sensitivity':
   _,name=task
   if name=='all_history':
    bet('all_history|sb_consensus_fair|0.15-0.85|spread<=0.03|edge>=0.03|one_per_player_game',select(C,'sb_consensus_fair',.03,'0.15-0.85',.03),forward=False)
   elif name=='ncaab':
    N=X[(X.sport=='NCAAB')&X.forward]
    bet('forward|NCAAB|sb_consensus_fair|0.15-0.85|spread<=0.05|edge>=0.03|one_per_player_game',select(N,'sb_consensus_fair',.03,'0.15-0.85',.05),sport='NCAAB')
   elif name=='baseline':
    for band,(lo,hi) in BANDS.items():
     D=F[F.ask.between(lo-1e-12,hi+1e-12)&(F.bid_ask_spread<=.05+1e-12)].drop_duplicates('player_game')
     bet(f'forward|unconditional|{band}|spread<=0.05|one_per_player_game',D.reset_index(drop=True),kind='diagnostic')
   else:
    age=int(name)
    bet(f'forward|fresh{age}m|sb_consensus_fair|0.15-0.85|spread<=0.03|edge>=0.03|one_per_player_game',select(F,'sb_consensus_fair',.03,'0.15-0.85',.03,max_age=age))

 for fair in FAIRS:
  for band in BANDS:
   tasks.append(('allcontracts',fair,band,.05,.03))
 for sport in ['NBA','NFL','NHL']:
  tasks.append(('breakdown',sport,'All'))
  for fam in sorted(C.loc[C.sport==sport,'family'].unique()):tasks.append(('breakdown',sport,fam))
 for fair in FAIRS:
  for th in [.03,.05]:
   tasks.append(('inverse','forward',fair,th,True,'CORE5'))
 for th in [.03,.05]:
  tasks.append(('inverse','forward','sb_consensus_fair',th,False,'CORE5'))
  tasks.append(('inverse','all_history','sb_consensus_fair',th,True,'CORE5'))
  for sport in ['NBA','NFL','NHL']:tasks.append(('inverse','forward','sb_consensus_fair',th,True,sport))
 for name in ['all_history','ncaab','baseline','60','360']:tasks.append(('sensitivity',name))
 for i,t in enumerate(tasks):
  if i%14==SHARD-14:run(t)

def track3():
 from importlib.util import spec_from_file_location,module_from_spec
 p=find('afl20_registry.py')
 spec=spec_from_file_location('afl20_registry',p);m=module_from_spec(spec);spec.loader.exec_module(m)
 m.run(SHARD,IN,OUT,DETAILS,find)

if __name__=='__main__':
 if SHARD<14:track1()
 elif SHARD<28:track2()
 elif SHARD<36:track3()
 else:raise ValueError(SHARD)
 dump(OUT/'ledger.json',LEDGER);dump(OUT/'details.json',DETAILS)
 dates=[v['max'] for v in CHECKS.values() if v['max']]
 dump(OUT/'verification.json',dict(shard=SHARD,checks=CHECKS,max_game_date=max(dates) if dates else None,
  rows_ge_2026_12_27=sum(v['rows_ge_2026_12_27'] for v in CHECKS.values()),
  preregistration_sha256=hashlib.sha256(PREPATH.read_bytes()).hexdigest(),tests=len(LEDGER)))
 print('completed shard',SHARD,'tests',len(LEDGER),flush=True)
