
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

def trade(D,track,label,sport='CORE5',market='All',primary=None,extra=None,kind='strategy'):
 D=pd.DataFrame() if D is None else D
 if len(D):D=D[np.isfinite(pd.to_numeric(D.profit,errors='coerce'))].reset_index(drop=True)
 row=base_row(D,track,label,sport,market,kind,primary)
 if len(D):
  y=D.profit.to_numpy(float);n=len(y);w=np.ones(n)
  row.update(ratio_stats(D,y,w));row['roi']=row['effect']
  payout=D.payout.to_numpy(float)
  top=int(np.nanargmax(payout));keep=np.ones(n,bool);keep[top]=False
  agg=pd.DataFrame({'d':D.game_date.to_numpy(),'y':y}).groupby('d').y.agg(['sum','size'])
  lo=((y.sum()-agg['sum'])/(n-agg['size'])).replace([np.inf,-np.inf],np.nan).dropna()
  row.update(games=int(D.game_key.nunique()),dates=int(D.game_date.nunique()),profit=float(y.sum()),stake=float(n),
   ex_top=float(y[keep].mean()) if n>1 else None,lodo_min=float(lo.min()) if len(lo) else None,
   lodo_max=float(lo.max()) if len(lo) else None,max_game_date=str(D.game_date.max()),
   hit_rate=float((D.result==1).mean()) if 'result' in D else None,
   clv_n=int(pd.to_numeric(D.clv,errors='coerce').notna().sum()) if 'clv' in D else 0,
   clv_pp=avg(D,'clv',100),exec_clv_pp=avg(D,'exec_clv',100),close_ev=avg(D,'close_ev'),
   line_clv=avg(D,'line_clv'),mean_ask=avg(D,'ask'))
  if 't' in D and 'signal_t' in D:row['median_delay_min']=float(np.median((D.t-D.signal_t)/60))
 if extra:row.update(extra)
 return add(row)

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

def leg_eval(D,mask,label,sport='CORE5',primary=None,extra=None):
 D=D.reset_index(drop=True);mask=np.asarray(mask,bool)
 ok=D.hit.isin([0,1]).to_numpy()&np.isfinite(pd.to_numeric(D.profit,errors='coerce').to_numpy(float))
 D=D.loc[ok].reset_index(drop=True);mask=mask[ok]
 row=base_row(D,'T1',label,sport,'Legs','veto',primary)
 if not len(D):return add(row)
 ex=D.excess_bust.to_numpy(float);pr=D.profit.to_numpy(float)
 gain=np.where(mask,-pr,0.)
 row.update(ratio_stats(D,gain,np.ones(len(D))))
 kept=~mask
 # Reduction in retained excess-bust rate relative to the original board.
 reduction=float(ex.mean()-ex[kept].mean()) if kept.any() else None
 # Influence function for the reduction.
 red_t=(None,None,None,None)
 if kept.sum()>1:
  n=len(D);nk=int(kept.sum());mk=float(ex[kept].mean());ma=float(ex.mean())
  inf=(ex-ma)/n-np.where(kept,(ex-mk)/nk,0.)
  tg,pg=cluster(reduction,inf,D.game_key);td,pdate=cluster(reduction,inf,D.game_date)
  red_t=(tg,td,pg,pdate)
 payout=D.payout.to_numpy(float)
 top=int(np.nanargmax(payout));keep=np.ones(len(D),bool);keep[top]=False
 agg=pd.DataFrame({'d':D.game_date,'g':gain}).groupby('d').g.agg(['sum','size'])
 lo=((gain.sum()-agg['sum'])/(len(D)-agg['size'])).replace([np.inf,-np.inf],np.nan).dropna()
 row.update(games=int(D.game_key.nunique()),dates=int(D.game_date.nunique()),max_game_date=str(D.game_date.max()),
  flagged=int(mask.sum()),flagged_games=int(D.loc[mask,'game_key'].nunique()),
  baseline_excess_bust_pp=float(100*ex.mean()),
  flagged_excess_bust_pp=float(100*ex[mask].mean()) if mask.any() else None,
  retained_excess_bust_pp=float(100*ex[kept].mean()) if kept.any() else None,
  excess_bust_reduction_pp=None if reduction is None else 100*reduction,
  reduction_t_game=red_t[0],reduction_t_date=red_t[1],
  flagged_bust_rate=float((1-D.loc[mask,'hit']).mean()) if mask.any() else None,
  retained_bust_rate=float((1-D.loc[kept,'hit']).mean()) if kept.any() else None,
  baseline_roi=float(pr.mean()),roi=float(pr[kept].mean()) if kept.any() else None,
  flagged_roi=float(pr[mask].mean()) if mask.any() else None,
  profit=float(gain.sum()),stake=float(len(D)),
  ex_top=float(gain[keep].mean()) if len(D)>1 else None,
  lodo_min=float(lo.min()) if len(lo) else None,lodo_max=float(lo.max()) if len(lo) else None,
  retained_roi=float(pr[kept].mean()) if kept.any() else None)
 if extra:row.update(extra)
 return add(row)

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

def board_ids(D):
 out=[]
 for sp,g,gid in zip(D.sport,D.game_key,D.gid):
  s={str(g)}
  if pd.notna(gid):s.add(str(sp)+':gid:'+str(gid))
  out.append(s)
 return out

def walkforward():
 if 'wf' in CACHE:return CACHE['wf']
 L,T,F,groups,ids,masks=ticket_setup()
 B=scope(data('board16.parquet'),'CORE5')
 BF=flags(B,True)
 bids=board_ids(B)
 # Fixed chronological test folds partition tickets by evaluation date.
 dates=sorted(T.eval_date.unique())
 # Group consecutive dates into up to 8 folds for a compact report, while still training daily.
 folds=[];daily=[];learned=np.zeros(len(T),bool);eligible=np.zeros(len(T),bool)
 for day in dates:
  ti=np.flatnonzero((T.eval_date==day).to_numpy())
  testids=set()
  for i in ti:testids|=ids[T.combo.iloc[i]]
  earlier=(B.game_date<day).to_numpy()
  overlap=np.array([bool(s&testids) if e else False for s,e in zip(bids,earlier)],bool)
  train=earlier&~overlap
  if train.sum()<200 or B.loc[train,'game_date'].nunique()<5:continue
  eligible[ti]=True
  scores={}
  for name in ['A_1.5','A_2.0','A_3.0','C','D','D_intersection']:
   m=train&BF[name]
   if m.sum()>=30 and B.loc[m,'game_key'].nunique()>=10:
    ex=float(B.loc[m,'excess_bust'].mean());roi=float(B.loc[m,'profit'].mean())
    scores[name]=dict(n=int(m.sum()),excess_bust=ex,roi=roi)
  chosen=[n for n,v in scores.items() if v['excess_bust']>.01 and v['roi']<0]
  chosen=sorted(chosen,key=lambda n:scores[n]['excess_bust'],reverse=True)
  selected=[]
  for n in chosen:
   if n.startswith('A_') and any(x.startswith('A_') for x in selected):continue
   if n.startswith('D') and any(x.startswith('D') for x in selected):continue
   selected.append(n)
   if len(selected)==2:break
  # Learn the same-player cap from earlier ticket legs only.
  tl=L[(L.game_date<day)&L.pregame&L.sport.isin(NONSHADOW)&L.hit.isin([0,1])]
  if len(tl):
   bi=F['B'][tl.index.to_numpy()]
   keep=np.array([str(g) not in testids for g in tl.game_key],bool)
   z=tl.loc[bi&keep]
   if len(z)>=20 and float(z.excess_bust.mean())>.01:
    scores['B']=dict(n=int(len(z)),excess_bust=float(z.excess_bust.mean()))
    if len(selected)<3:selected.append('B')
  for n in selected:learned[ti]|=masks[n][ti]
  trainids=set()
  for j in np.flatnonzero(train):trainids|=bids[j]
  assert not(trainids&testids)
  daily.append(dict(date=day,train_max=str(B.loc[train,'game_date'].max()),train_legs=int(train.sum()),
    test_tickets=int(len(ti)),removed_overlap=int(overlap.sum()),game_overlap=0,chosen=selected))
 # Verify no game occurs in multiple evaluation dates; purge later evaluation tickets if needed.
 seen=set();purged=[]
 for day in dates:
  ti=np.flatnonzero(((T.eval_date==day).to_numpy())&eligible)
  dayids=set()
  for i in ti:
   s=ids[T.combo.iloc[i]]
   if s&seen:
    eligible[i]=False;purged.append(str(T.combo.iloc[i]))
   else:dayids|=s
  seen|=dayids
 eval_dates=sorted(T.loc[eligible,'eval_date'].unique())
 chunks=np.array_split(np.array(eval_dates,dtype=object),min(6,len(eval_dates))) if eval_dates else []
 for j,ch in enumerate(chunks):
  m=eligible&T.eval_date.isin(list(ch)).to_numpy()
  z=T.loc[m];v=learned[m]
  folds.append(dict(fold=j+1,start=str(ch[0]),end=str(ch[-1]),tickets=int(m.sum()),
    vetoed=int(v.sum()),stake=float(z.stake.sum()),baseline_pnl=float(z.pnl.sum()),
    savings=float(-z.loc[v,'pnl'].sum()),retained_pnl=float(z.loc[~v,'pnl'].sum())))
 CACHE['wf']=(learned,eligible,dict(daily=daily,folds=folds,purged_cross_date_tickets=len(purged),game_overlap=0))
 return CACHE['wf']

def ticket_eval(T,veto,label,sport='CORE5',primary=None,extra=None):
 T=T.reset_index(drop=True);v=np.asarray(veto,bool)
 row=base_row(T,'T1',label,sport,'Tickets','veto',primary)
 if not len(T):return add(row)
 st=T.stake.to_numpy(float);pn=T.pnl.to_numpy(float);gain=np.where(v,-pn,0.)
 row.update(ratio_stats(T,gain,st))
 pay=T.payout.to_numpy(float);top=int(np.nanargmax(pay))
 keep=np.ones(len(T),bool);keep[top]=False
 agg=pd.DataFrame({'d':T.game_date,'g':gain,'s':st}).groupby('d').sum()
 lo=((gain.sum()-agg.g)/(st.sum()-agg.s)).replace([np.inf,-np.inf],np.nan).dropna()
 L=data('ticket_legs16.parquet')
 games=set(L.loc[L.combo.astype(str).isin(set(T.combo)),'game_key'].astype(str))
 keptst=float(st[~v].sum());keptpn=float(pn[~v].sum())
 base_roi=float(pn.sum()/st.sum());ret=keptpn/keptst if keptst else None
 row.update(games=len(games),game_clusters=int(T.game_key.nunique()),dates=int(T.game_date.nunique()),
  max_game_date=str(max(T.date_max.astype(str).max(),T.game_date.max())),
  flagged=int(v.sum()),stake=float(st.sum()),profit=float(gain.sum()),
  baseline_pnl=float(pn.sum()),baseline_roi=base_roi,retained_pnl=keptpn,retained_stake=keptst,
  retained_roi=ret,roi=ret,roi_improvement=None if ret is None else ret-base_roi,
  vetoed_pnl=float(pn[v].sum()),vetoed_stake=float(st[v].sum()),
  avoided_losing_tickets=int((v&(pn<0)).sum()),missed_winning_tickets=int((v&(pn>0)).sum()),
  ex_top=float(gain[keep].sum()/st[keep].sum()) if keep.sum() and st[keep].sum()>0 else None,
  lodo_min=float(lo.min()) if len(lo) else None,lodo_max=float(lo.max()) if len(lo) else None)
 if extra:row.update(extra)
 return add(row)

def coverage(D):
 p=D.leg_type.eq('player_yes')
 return dict(legs=int(len(D)),games=int(D.game_key.nunique()),dates=int(D.game_date.nunique()),
  steam=int(D.steam.notna().sum()),game_line_steam=int((D.steam.notna()&~D.leg_type.isin(['player_yes','player_no'])).sum()),
  sharp_prop_steam=int((D.steam.notna()&D.leg_type.isin(['player_yes','player_no'])).sum()),
  broad_prop_steam=int(D.broad_prop_move.notna().sum()),player_yes=int(p.sum()),
  player_yes_spread=int((p&D.pre_spread.notna()).sum()),player_yes_starter=int((p&D.starter_rate10.notna()).sum()),
  player_yes_b2b=int((p&D.is_b2b.notna()).sum()),
  tipoff_sources={str(k):int(v) for k,v in D.tipoff_source.value_counts(dropna=False).items()})

def track1(s):
 B=data('board16.parquet')
 if s in [0,1,2]:
  sp='NCAAB' if s==2 else 'CORE5'
  D=scope(B,sp);F=flags(D,True);cut=forward_cut(B)
  fw=(D.game_date>=cut).to_numpy()
  rules=RULES if s!=1 else RULES
  for name in rules:
   if s==0:leg_eval(D,F[name],f'board|{sp}|all|{name}',sp)
   elif s==1:
    leg_eval(D.loc[fw],F[name][fw],f'board|{sp}|forward|{name}',sp,primary='P04' if name=='A_2.0' else None)
   else:leg_eval(D,F[name],f'board|{sp}|all|{name}',sp)
  if s==0:
   # Broader player-prop sportsbook benchmark, exploratory and separate from sharp props.
   for th in [.015,.02,.03]:
    m=D.leg_type.eq('player_yes')|D.leg_type.eq('player_no')
    mask=(m&(D.broad_prop_move<=-th+1e-12)).to_numpy()
    leg_eval(D,mask,f'board|CORE5|all|broad_prop_{th:.3f}')
   liquid=((D.ask-D.bid)<=.05+1e-12).to_numpy()
   for name in ['A_2.0','C','D','ABCD_2.0']:
    leg_eval(D.loc[liquid],F[name][liquid],f'board|CORE5|spread<=0.05|{name}')
  return dict(coverage=coverage(D),forward_start=cut)
 if s==3:
  out={}
  for sp in ['NBA','NFL','NHL','NCAAF','MLB']:
   D=scope(B,sp);F=flags(D,True);out[sp]=coverage(D)
   for name in ['A_1.5','A_2.0','A_3.0','B','C','D','ABCD_2.0']:
    leg_eval(D,F[name],f'board|{sp}|all|{name}',sp)
  return dict(coverage=out)
 L,T,F,groups,ids,masks=ticket_setup()
 learned,eligible,wf=walkforward()
 core=(T.sport!='NCAAB').to_numpy()
 if s==4:
  for name in RULES:
   ticket_eval(T.loc[core],masks[name][core],f'tickets|CORE5|all574scope|{name}')
   m=core&T.all_pregame.to_numpy()
   ticket_eval(T.loc[m],masks[name][m],f'tickets|CORE5|confirmed_pregame|{name}')
  return dict(all_tickets=len(T),core_tickets=int(core.sum()),shadow_tickets=int((~core).sum()),
    confirmed_pregame=int(T.all_pregame.sum()),baseline=dict(stake=float(T.stake.sum()),pnl=float(T.pnl.sum())))
 if s==5:
  m=core&eligible
  for name in RULES:
   pid={'A_2.0':'P02','ABCD_2.0':'P03'}.get(name)
   ticket_eval(T.loc[m],masks[name][m],f'tickets|CORE5|forward|{name}',primary=pid)
  ticket_eval(T.loc[m],learned[m],'tickets|CORE5|forward|walkforward',primary='P01')
  W=T.loc[m].copy();W['learned_veto']=learned[m]
  for name in RULES:W[name]=masks[name][m]
  W.to_parquet(OUT/'walkforward_tickets.parquet',index=False,compression='zstd')
  return dict(walkforward=wf)
 if s==6:
  dec=set(L.loc[L.game_date=='2026-12-26','combo'])
  m=T.combo.isin(dec).to_numpy()
  for name in RULES:
   ticket_eval(T.loc[m],masks[name][m],f'tickets|Dec26|{name}',
      sport='CORE5' if not (T.loc[m,'sport']=='NCAAB').any() else 'NCAAB')
  ticket_eval(T.loc[m],learned[m],'tickets|Dec26|walkforward',
      sport='CORE5' if not (T.loc[m,'sport']=='NCAAB').any() else 'NCAAB')
  D=L[(L.game_date=='2026-12-26')&L.pregame&(L.ask>=.8)].copy()
  ix=D.index.to_numpy()
  for name in ['A_1.5','A_2.0','A_3.0','B','C','D','ABCD_2.0']:
   leg_eval(D,F[name][ix],f'ticket_legs|Dec26|{name}',
      sport='CORE5' if not (D.sport=='NCAAB').any() else 'NCAAB')
  return dict(dec26_tickets=int(m.sum()),coverage=coverage(L[L.game_date=='2026-12-26']),
    baseline=dict(stake=float(T.loc[m,'stake'].sum()),pnl=float(T.loc[m,'pnl'].sum())))
 if s==7:
  m=(L.pregame&L.sport.isin(NONSHADOW)&(L.ask>=.8)).to_numpy()
  D=L.loc[m].reset_index(drop=True);ix=np.flatnonzero(m)
  for name in RULES:leg_eval(D,F[name][ix],f'ticket_legs|CORE5|highprob|{name}')
  # B is defined over all player legs; report all ticket legs as well.
  m2=(L.pregame&L.sport.isin(NONSHADOW)).to_numpy()
  for name in ['B','ABCD_2.0']:
   leg_eval(L.loc[m2],F[name][m2],f'ticket_legs|CORE5|all_legs|{name}')
  for th in [.015,.02,.03]:
   mask=(D.broad_prop_move<=-th+1e-12).to_numpy()
   leg_eval(D,mask,f'ticket_legs|CORE5|broad_prop_{th:.3f}')
  return dict(coverage=coverage(L[L.pregame]))
 if s==8:
  m=~core
  for name in RULES:ticket_eval(T.loc[m],masks[name][m],f'tickets|NCAAB|all|{name}',sport='NCAAB')
  ticket_eval(T.loc[m&eligible],learned[m&eligible],'tickets|NCAAB|forward|walkforward',sport='NCAAB')
  for name in RULES:ticket_eval(T,masks[name],f'tickets|ALL574_including_shadow|{name}',sport='NCAAB')
  return dict(shadow_tickets=int(m.sum()),all_tickets=len(T))
 if s==9:
  # Chronological fold diagnostics for fixed and learned rules.
  m=core&eligible
  for fold in wf['folds']:
   z=m&(T.eval_date>=fold['start']).to_numpy()&(T.eval_date<=fold['end']).to_numpy()
   for name in ['A_2.0','B','C','D','ABCD_2.0','walkforward']:
    v=learned if name=='walkforward' else masks[name]
    ticket_eval(T.loc[z],v[z],f'tickets|CORE5|fold{fold["fold"]}|{name}')
  return dict(folds=wf['folds'])
 if s==10:
  # Board walk-forward: apply each day's learned rules to later board legs.
  D=scope(B,'CORE5');BF=flags(D,True)
  daily={x['date']:x['chosen'] for x in wf['daily']}
  known=sorted(daily)
  veto=np.zeros(len(D),bool);use=np.zeros(len(D),bool)
  for day in sorted(D.game_date.unique()):
   j=int(np.searchsorted(known,day,side='right')-1)
   if j<0:continue
   # Use only a selection made on or before this day; if same day, its training is earlier.
   ix=(D.game_date==day).to_numpy();use|=ix
   for name in daily[known[j]]:
    if name in BF:veto[ix]|=BF[name][ix]
  leg_eval(D.loc[use],veto[use],'board|CORE5|forward|walkforward')
  for name in ['A_2.0','C','D','ABCD_2.0']:
   for typ in ['player_yes','player_no','game_team','game_total']:
    m=D.leg_type.eq(typ).to_numpy()
    leg_eval(D.loc[m],BF[name][m],f'board|CORE5|{typ}|{name}')
  return dict(board_forward_legs=int(use.sum()))
 if s==11:
  # Incremental contribution and overlap among components.
  m=core&eligible
  out={}
  for name in ['A_2.0','B','C','D']:
   others=np.zeros(len(T),bool)
   for o in ['A_2.0','B','C','D']:
    if o!=name:others|=masks[o]
   ticket_eval(T.loc[m],others[m],f'tickets|CORE5|forward|combined_without_{name}')
   only=masks[name]&~others
   ticket_eval(T.loc[m],only[m],f'tickets|CORE5|forward|only_{name}')
  # Count tickets by number of triggered components.
  count=sum(masks[n].astype(int) for n in ['A_2.0','B','C','D'])
  for k in [1,2,3]:
   ticket_eval(T.loc[m],(count>=k)[m],f'tickets|CORE5|forward|at_least_{k}_components')
  return dict(component_ticket_counts={n:int((masks[n]&m).sum()) for n in RULES})
 raise ValueError(s)

def sports_subset(D,selection,execution,th=None):
 z=D[(D.selection==selection)]
 if execution in ['next_conditional','delay30_conditional']:
  base=execution.replace('_conditional','')
  z=z[z.execution==base]
  if th is None:th=float(selection.split('|')[1])
  z=z[(z.delayed_edge>=th-1e-12)&(z.delayed_edge<=.15)]
 else:z=z[z.execution==execution]
 return z.copy().reset_index(drop=True)

def sports_record(D,selection,execution,label,sp='CORE5',market='All',primary=None,cut=None,forward=False):
 z=sports_subset(D,selection,execution)
 sig=sports_subset(D,selection,'contemporaneous')
 if forward:
  z=z[z.game_date>=cut].reset_index(drop=True);sig=sig[sig.game_date>=cut]
 if len(z):assert not z.duplicated(['sport','gid','market']).any(),label
 return trade(z,'T2',label,sp,market,primary,extra=dict(signals=int(len(sig)),
   fill_rate=float(len(z)/len(sig)) if len(sig) else None))

def track2(s):
 D=data('sports_bets.parquet')
 cut=forward_cut(D)
 C=scope(D,'CORE5')
 executions=['contemporaneous','next','delay30','next_conditional','delay30_conditional']
 if s in [12,13]:
  markets=['Total','Spread'] if s==12 else ['Total+Spread']
  for mk in markets:
   z=C if mk=='Total+Spread' else C[C.market==mk]
   for th in [.02,.03,.04]:
    for mode in ['clean','all']:
     sel=f'{mode}|{th:.2f}|overall'
     for ex in executions:
      sports_record(z,sel,ex,f'CORE5|{mk}|all|{mode}|edge>={th:.2f}|{ex}',market=mk)
      pid=None
      for h in PRE['primary_hypotheses']:
       if h['track']=='T2' and mode=='clean' and h['market']==mk and abs(h['edge']-th)<1e-9 and h['execution']==ex:pid=h['id']
      sports_record(z,sel,ex,f'CORE5|{mk}|forward|{mode}|edge>={th:.2f}|{ex}',market=mk,primary=pid,cut=cut,forward=True)
  return dict(forward_start=cut)
 if s==14:
  for mk in ['Total','Spread','Total+Spread']:
   z=C if mk=='Total+Spread' else C[C.market==mk]
   for th in [.02,.03]:
    for lag in ['same_line','half_point','full_point_or_more','other_fraction']:
     zz=z[z.lag_type==lag]
     for ex in ['contemporaneous','next','delay30']:
      sports_record(zz,f'clean|{th:.2f}|overall',ex,f'CORE5|{mk}|lag_partition|{lag}|edge>={th:.2f}|{ex}',market=mk)
      sports_record(z,f'clean|{th:.2f}|first_lag_{lag}',ex,f'CORE5|{mk}|first_within_lag|{lag}|edge>={th:.2f}|{ex}',market=mk)
     for direction,m in [('favorable',zz.line_lag>0),('unfavorable',zz.line_lag<0)]:
      if lag!='same_line':
       sports_record(zz[m],f'clean|{th:.2f}|overall','contemporaneous',f'CORE5|{mk}|lag_direction|{direction}_{lag}|edge>={th:.2f}|contemporaneous',market=mk)
  return dict(forward_start=cut)
 if s in [15,16]:
  mk='Total' if s==15 else 'Spread';z=C[C.market==mk]
  books=['draftkings','fanduel','betmgm','williamhill_us','caesars','fanatics','betrivers','espnbet','bovada']
  for book in books:
   for th in [.02,.03]:
    for ex in ['contemporaneous','next','delay30']:
     if book!='bovada':
      sports_record(z[z.book==book],f'clean|{th:.2f}|overall',ex,f'CORE5|{mk}|book_partition|{book}|edge>={th:.2f}|{ex}',market=mk)
     sports_record(z,f'clean|{th:.2f}|first_book_{book}',ex,f'CORE5|{mk}|first_within_book|{book}|edge>={th:.2f}|{ex}',market=mk)
  return {}
 if s in [17,18]:
  mk='Total' if s==17 else 'Spread'
  for sp in NONSHADOW:
   z=scope(D,sp);z=z[z.market==mk]
   for th in [.02,.03]:
    for ex in ['contemporaneous','next','delay30']:
     sports_record(z,f'clean|{th:.2f}|overall',ex,f'{sp}|{mk}|edge>={th:.2f}|{ex}',sp=sp,market=mk)
  return {}
 if s==19:
  for mk in ['Total','Spread']:
   z=C[C.market==mk]
   for season in sorted(set(range(2020,2027))|set(z.season.dropna().astype(int))):
    for th in [.02,.03]:
     for ex in ['contemporaneous','next','delay30']:
      sports_record(z[z.season==season],f'clean|{th:.2f}|overall',ex,f'CORE5|{mk}|season={season}|edge>={th:.2f}|{ex}',market=mk)
  return {}
 if s==20:
  z=scope(D,'NCAAB')
  for mk in ['Total','Spread','Total+Spread']:
   zz=z if mk=='Total+Spread' else z[z.market==mk]
   for th in [.02,.03,.04]:
    for ex in ['contemporaneous','next','delay30']:
     sports_record(zz,f'clean|{th:.2f}|overall',ex,f'NCAAB|{mk}|edge>={th:.2f}|{ex}',sp='NCAAB',market=mk)
  return {}
 if s==21:
  for mk in ['Total','Spread','Total+Spread']:
   z=C if mk=='Total+Spread' else C[C.market==mk]
   for th in [.02,.03]:
    for variant in ['after_first_snapshot','fresh5']:
     for ex in ['contemporaneous','next','delay30']:
      sports_record(z,f'clean|{th:.2f}|{variant}',ex,f'CORE5|{mk}|{variant}|edge>={th:.2f}|{ex}',market=mk)
  return {}
 if s==22:
  for mk in ['Total','Spread']:
   for anchor in sorted(C.ref_book.dropna().astype(str).unique()):
    z=C[(C.market==mk)&(C.ref_book==anchor)]
    for ex in ['contemporaneous','next','delay30']:
     sports_record(z,'clean|0.03|overall',ex,f'CORE5|{mk}|anchor={anchor}|edge>=0.03|{ex}',market=mk)
   # Delayed fills excluding the recorded closing snapshot.
   z=C[C.market==mk]
   for ex in ['next','delay30']:
    zz=z[(z.execution!='contemporaneous')&(z.close_t.isna()|(z.t<z.close_t))].copy()
    zz=zz[(zz.selection=='clean|0.03|overall')&(zz.execution==ex)]
    trade(zz,'T2',f'CORE5|{mk}|exclude_closing_fill|edge>=0.03|{ex}',market=mk)
  return {}
 if s==23:
  for sp in NONSHADOW:
   for mk in ['Total','Spread']:
    z=C[(C.sport==sp)&(C.market==mk)]
    for lag in ['same_line','half_point','full_point_or_more']:
     sports_record(z[z.lag_type==lag],'clean|0.03|overall','contemporaneous',f'{sp}|{mk}|lag_partition|{lag}|edge>=0.03|contemporaneous',sp=sp,market=mk)
  return {}
 raise ValueError(s)

def kselect(D,th,sf,bucket,ex):
 return D[(np.isclose(D.threshold,th))&(np.isclose(D.spread_filter,sf))&(D.bucket==bucket)&(D.execution==ex)].copy().reset_index(drop=True)

def krecord(D,th,sf,bucket,ex,label,sp='CORE5',primary=None):
 z=kselect(D,th,sf,bucket,ex);sig=kselect(D,th,sf,bucket,'contemporaneous')
 if len(z):assert not z.duplicated(['ticker','side']).any(),label
 return trade(z,'T3',label,sp,bucket,primary,extra=dict(signals=int(len(sig)),fill_rate=float(len(z)/len(sig)) if len(sig) else None))

def track3(s):
 D=data('kalshi_trades16.parquet');cut=forward_cut(D);C=scope(D,'CORE5')
 buckets=['all','0.05-0.25','0.25-0.50','0.50-0.80','0.80-0.95']
 def lab(sp,period,b,th,sf,ex):return f'{sp}|{period}|ask={b}|steam>={th:.2f}|spread<={sf:.2f}|{ex}'
 if s in [24,25,26]:
  bs=buckets[:1] if s==24 else (buckets[1:3] if s==25 else buckets[3:])
  for b in bs:
   for th in [.02,.03,.04,.05]:
    for sf in [.03,.05]:
     for ex in ['contemporaneous','next','delay5','delay15']:
      krecord(C,th,sf,b,ex,lab('CORE5','all',b,th,sf,ex))
      pid=None
      for h in PRE['primary_hypotheses']:
       if h['track']=='T3' and h['bucket']==b and abs(h['steam']-th)<1e-9 and abs(h['spread']-sf)<1e-9 and h['execution']==ex:pid=h['id']
      krecord(C[C.game_date>=cut],th,sf,b,ex,lab('CORE5','forward',b,th,sf,ex),primary=pid)
  return dict(forward_start=cut)
 if 27<=s<=32:
  sp=['NBA','NFL','NHL','NCAAF','MLB','NCAAB'][s-27]
  z=scope(D,sp)
  for b in buckets:
   for th in [.02,.03,.04,.05]:
    for sf in [.03,.05]:
     for ex in ['contemporaneous','next']:
      krecord(z,th,sf,b,ex,lab(sp,'all',b,th,sf,ex),sp=sp)
   for ex in ['delay5','delay15']:
    krecord(z,.02,.05,b,ex,lab(sp,'all',b,.02,.05,ex),sp=sp)
  return dict(sport=sp,rows=len(z))
 if s==33:
  for family in sorted(C.family.dropna().unique()):
   z=C[C.family==family]
   for th in [.02,.03,.04,.05]:
    for ex in ['contemporaneous','next']:
     krecord(z,th,.05,'all',ex,lab('CORE5','family='+str(family),'all',th,.05,ex))
  return {}
 if s==34:
  # One earliest qualifying contract per game, chosen without outcomes.
  for b in buckets:
   for th in [.02,.03,.04,.05]:
    sig=kselect(C,th,.05,b,'contemporaneous').sort_values(['t','ticker','side'],kind='stable').drop_duplicates(['sport','game_key'])
    keys=sig[['ticker','side']]
    z=C.merge(keys,on=['ticker','side'],how='inner')
    for ex in ['contemporaneous','next','delay5','delay15']:
     krecord(z,th,.05,b,ex,lab('CORE5','one_per_game',b,th,.05,ex))
  return {}
 if s==35:
  for side in ['yes','no']:
   z=C[C.side==side]
   for b in buckets:
    for th in [.02,.03]:
     krecord(z,th,.05,b,'contemporaneous',lab('CORE5','side='+side,b,th,.05,'contemporaneous'))
  for month in sorted(C.game_date.str[:7].unique()):
   z=C[C.game_date.str[:7]==month]
   krecord(z,.02,.05,'all','contemporaneous',lab('CORE5','month='+month,'all',.02,.05,'contemporaneous'))
  return {}
 raise ValueError(s)

if __name__=='__main__':
 start=time.time()
 if 0<=SHARD<12:details=track1(SHARD)
 elif 12<=SHARD<24:details=track2(SHARD)
 elif 24<=SHARD<36:details=track3(SHARD)
 else:raise ValueError(SHARD)
 names=[r['hypothesis'] for r in LEDGER]
 assert len(names)==len(set(names)),[n for n,c in collections.Counter(names).items() if c>1][:10]
 dump(OUT/'ledger.json',LEDGER);dump(OUT/'details.json',details)
 dump(OUT/'verification.json',dict(shard=SHARD,version='AFL-16',seconds=time.time()-start,
  preregistration_sha256=hashlib.sha256(PREPATH.read_bytes()).hexdigest(),checks=CHECKS,
  max_game_date=max([v['max'] for v in CHECKS.values() if v.get('max')] or [None]) if CHECKS else None,
  rows_ge_2026_12_27=sum(v['rows_ge_2026_12_27'] for v in CHECKS.values()),tests=len(LEDGER)))
 print('AFL-16 shard',SHARD,'tests',len(LEDGER),'seconds',round(time.time()-start,1),flush=True)
