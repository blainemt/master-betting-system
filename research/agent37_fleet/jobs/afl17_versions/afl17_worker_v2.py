
#!/usr/bin/env python3
"""AFL-17 research/paper only."""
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
assert len(PRE['primary_hypotheses'])<=10
PMAP={(h['track'],h['description']):h['id'] for h in PRE['primary_hypotheses']}

def data(n):
 if n not in CACHE:
  d=pd.read_parquet(find(n))
  for c in ['game_date','slate_date_ticket','date_min','date_max','date','max_game_date','sb_date','history_date']:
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

def scope(D,sp):
 if sp=='CORE5':return D[D.sport.isin(NONSHADOW)].copy().reset_index(drop=True)
 return D[D.sport==sp].copy().reset_index(drop=True)

def forward_cut(D):
 ds=sorted(D.loc[D.sport.isin(NONSHADOW),'game_date'].unique())
 return ds[int(math.floor(len(ds)*.20))] if ds else '9999-12-31'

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


def metrics(D,track,label,sport='CORE5',market='All',extra=None,kind='strategy'):
 D=pd.DataFrame() if D is None else D.copy().reset_index(drop=True)
 if len(D):
  assert int((D.game_date.astype(str)>='2026-12-27').sum())==0
  D=D[np.isfinite(D.profit.astype(float))].reset_index(drop=True)
 pid=PMAP.get((track,label))
 row=dict(version='AFL-17',track=track,shard=SHARD,hypothesis=f'{track}|{label}',
  primary=bool(pid),primary_id=pid,testing_family='primary_preregistered' if pid else 'exploratory_diagnostic',
  description=label,sport=sport,market=market,kind=kind,
  shadow=bool(sport=='NCAAB' or (len(D) and 'sport' in D and D.sport.eq('NCAAB').any())),
  forward=bool('|forward|' in '|'+label+'|' or label.startswith('forward265|')),
  n=int(len(D)),games=0,dates=0,roi=None,effect=None,t_game=None,t_date=None,p_game=None,p_date=None,
  p_conservative=None,ex_top=None,lodo_min=None,lodo_max=None,profit=None,stake=None,max_game_date=None)
 if len(D):
  y=D.profit.to_numpy(float)
  w=D.stake.to_numpy(float) if 'stake' in D else np.ones(len(D))
  row.update(ratio_stats(D,y,w));row['roi']=row['effect']
  pay=D.payout.to_numpy(float);top=int(np.nanargmax(pay))
  keep=np.ones(len(D),bool);keep[top]=False
  agg=pd.DataFrame({'d':D.game_date.to_numpy(),'y':y,'w':w}).groupby('d').sum()
  den=w.sum()-agg.w
  lo=((y.sum()-agg.y)/den.where(den>0)).replace([np.inf,-np.inf],np.nan).dropna()
  if 'game_list' in D:
   games=set(g for x in D.game_list for g in x)
  else:games=set(D.game_key.astype(str))
  row.update(games=len(games),dates=int(D.game_date.nunique()),profit=float(y.sum()),stake=float(w.sum()),
   ex_top=float(y[keep].sum()/w[keep].sum()) if keep.any() and w[keep].sum()>0 else None,
   lodo_min=float(lo.min()) if len(lo) else None,lodo_max=float(lo.max()) if len(lo) else None,
   max_game_date=str(D.game_date.max()),hit_rate=float((D.result==1).mean()) if 'result' in D else None,
   clv_n=int(D.clv.notna().sum()) if 'clv' in D else 0,clv_pp=avg(D,'clv',100),
   exec_clv_pp=avg(D,'exec_clv',100),close_ev=avg(D,'close_ev'),line_clv=avg(D,'line_clv'),mean_ask=avg(D,'ask'))
  if 't' in D and 'signal_t' in D:row['median_delay_min']=float(np.median((D.t-D.signal_t)/60))
 if extra:row.update(extra)
 LEDGER.append(clean(row));return row

BASECFG='s0.02|e0.00|sp0.03|all'
CONFIGS=[f's{th:.2f}|e{et:.2f}|sp{sf:.2f}|{b}' for th in [.02,.03] for et in [0.,.02,.03,.04] for sf in [.03,.05] for b in ['all','mid','no']]

def kdata():
 if 'k17' not in CACHE:
  D=data('kalshi17.parquet').copy()
  assert ((D.steam_t<D.signal_t)&(D.sb_t<D.signal_t)&(D.signal_t<D.tipoff)&(D.t<D.tipoff)).all()
  assert not D.duplicated(['config','execution','game_key']).any()
  assert np.allclose(D.cost,D.ask+.07*D.ask*(1-D.ask))
  D['stake']=D.cost
  D['payout']=D.hit
  D['profit']=D.hit-D.cost
  CACHE['k17']=D
 return CACHE['k17']

def krec(cfg,ex,period='forward',sp='CORE5',suffix='',maskfun=None,conditional=False):
 D=kdata();cut=forward_cut(D)
 z=scope(D[D.config==cfg],sp)
 if period=='forward':z=z[z.game_date>=cut]
 sig=z[z.execution=='contemporaneous']
 x=z[z.execution==ex].copy()
 if maskfun is not None:
  sig=sig[maskfun(sig)];x=x[maskfun(x)].copy()
 exname=ex
 if conditional:
  th=float(cfg.split('|')[0][1:]);et=float(cfg.split('|')[1][1:])
  x=x[(x.exec_steam>=th-1e-12)&(x.exec_edge>=et-1e-12)].copy()
  spf=float(cfg.split('|')[2][2:]);bucket=cfg.split('|')[3]
  if bucket=='mid':x=x[x.ask.between(.25-1e-12,.85+1e-12)]
  if bucket=='no':x=x[x.ask.between(.50-1e-12,.80+1e-12)]
  exname='next_conditional'
 label=f'{cfg}|{period}|{exname}'
 if sp!='CORE5':label+=f'|sport={sp}'
 if suffix:label+='|'+suffix
 assert not x.game_key.duplicated().any()
 return metrics(x,'T1',label,sp,extra=dict(signals=int(len(sig)),fill_rate=float(len(x)/len(sig)) if len(sig) else None))

def make_combos(cfg,ex,k,ratio,period='forward',sp='CORE5'):
 D=kdata();cut=forward_cut(D)
 z=scope(D[D.config==cfg],sp)
 if period=='forward':z=z[z.game_date>=cut]
 sig=z[z.execution=='contemporaneous'].sort_values(['game_date','signal_t','game_key'],kind='stable')
 fills={r.game_key:r for r in z[z.execution==ex].itertuples(index=False)}
 rows=[];eligible_dates=0;attempted=0
 for day,g in sig.groupby('game_date',sort=True):
  # Form groups online in signal order. Do not use later games or outcomes.
  group=[]
  if g.game_key.nunique()>=k:eligible_dates+=1
  for r in g.itertuples(index=False):
   group.append(r)
   if len(group)<k:continue
   attempted+=1
   legs=[fills.get(a.game_key) for a in group];group=[]
   if any(a is None for a in legs):continue
   decision=max(float(a.t) for a in legs)
   if any(decision>=float(a.tipoff) for a in legs):continue
   games=[str(a.game_key) for a in legs]
   assert len(set(games))==k
   posted=float(np.prod([a.ask for a in legs]))
   mult=ratio/posted
   hit=float(all(a.hit==1 for a in legs))
   rows.append(dict(game_date=str(day),game_key='+'.join(games),game_list=games,sport=sp,
      profit=hit*mult-1,payout=hit*mult,stake=1.,result=1 if hit else -1,multiplier=mult,
      fair_prob=float(np.prod([a.signal_fair for a in legs]))))
 return pd.DataFrame(rows),dict(eligible_dates=eligible_dates,attempted_combos=attempted)

def crec(cfg,ex,k,ratio=.983,period='forward',sp='CORE5'):
 D,info=make_combos(cfg,ex,k,ratio,period,sp)
 label=f'combo{k}|{cfg}|{period}|{ex}|rfq{ratio:.3f}'
 if sp!='CORE5':label+=f'|sport={sp}'
 if len(D):info['mean_multiplier']=float(D.multiplier.mean())
 return metrics(D,'T1',label,sp,'Combo',extra=info)

def track1(s):
 D=kdata()
 if s<8:
  for cfg in CONFIGS[s::8]:
   for period in ['forward','all']:
    for ex in ['contemporaneous','next']:
     krec(cfg,ex,period)
  if s==0:
   D[D.config==BASECFG].to_parquet(OUT/'kalshi_base_trades.parquet',index=False,compression='zstd')
  return dict(forward_start=forward_cut(D))
 refs=[BASECFG,'s0.03|e0.02|sp0.05|mid','s0.02|e0.00|sp0.05|no']
 if s in [8,9,10]:
  cfg=refs[s-8]
  for sp in NONSHADOW:
   for period in ['forward','all']:
    for ex in ['contemporaneous','next']:
     krec(cfg,ex,period,sp)
  return {}
 if s==11:
  C=scope(D,'CORE5')
  for cfg in refs:
   for month in sorted(C.game_date.str[:7].unique()):
    for ex in ['contemporaneous','next']:
     krec(cfg,ex,'all',suffix='month='+month,maskfun=lambda x,m=month:x.game_date.str[:7]==m)
  return {}
 if s in [12,13]:
  k=2 if s==12 else 3
  for cfg in [BASECFG,'s0.02|e0.02|sp0.05|all','s0.03|e0.02|sp0.05|mid','s0.02|e0.00|sp0.05|no']:
   for period in ['forward','all']:
    for ex in ['contemporaneous','next']:
     for ratio in [.983,.97,.95]:
      crec(cfg,ex,k,ratio,period)
  return {}
 if s==14:
  for cfg in refs:
   for period in ['forward','all']:
    krec(cfg,'next',period,conditional=True)
    z=scope(D[(D.config==cfg)&(D.execution=='contemporaneous')],'CORE5')
    if period=='forward':z=z[z.game_date>=forward_cut(D)]
    # Equal-dollar sensitivity, preserving the same selected contracts.
    q=z.copy();q['stake']=1.;q['payout']=q.hit/q.cost;q['profit']=q.payout-1
    metrics(q,'T1',f'{cfg}|{period}|contemporaneous|equal_dollar')
  return {}
 if s==15:
  for cfg in refs:
   for ex in ['contemporaneous','next']:
    krec(cfg,ex,'forward',suffix='canonical_only',maskfun=lambda x:x.tipoff_source=='canonical')
  for cfg in CONFIGS:
   if cfg.endswith('|all') or cfg in refs:
    for ex in ['contemporaneous','next']:
     krec(cfg,ex,'forward','NCAAB')
  for k in [2,3]:crec(BASECFG,'contemporaneous',k,.983,'forward','NCAAB')
  return {}
 raise ValueError(s)


def sdata():
 if 's17' not in CACHE:
  D=data('sports17.parquet').copy()
  assert (D.t<D.canonical_start).all()
  assert (np.isfinite(D.u)&(D.u<=D.t)&((D.t-D.u)<=600)).all()
  c=D.execution=='contemporaneous'
  assert (np.isfinite(D.loc[c,'ref_u'])&(D.loc[c,'ref_u']<=D.loc[c,'t'])&((D.loc[c,'t']-D.loc[c,'ref_u'])<=600)).all()
  assert ((D.loc[c,'u']-D.loc[c,'ref_u']).abs()<=600).all()
  assert (D.loc[D.execution=='delay30','t']>=D.loc[D.execution=='delay30','signal_t']+1800).all()
  assert (D.loc[D.execution!='contemporaneous','t']>D.loc[D.execution!='contemporaneous','signal_t']).all()
  CACHE['s17']=D
 return CACHE['s17']

def srec(mk,window,book,ex,period='forward',sp='CORE5',mode='clean',suffix='',maskfun=None):
 D=sdata();cut=forward_cut(D)
 z=D[(D.selection==f'{window}|{book}|{mode}')]
 z=scope(z,sp)
 if mk!='Total+Spread':z=z[z.market==mk]
 if period=='forward':z=z[z.game_date>=cut]
 if maskfun is not None:z=z[maskfun(z)]
 sig=z[z.execution=='contemporaneous']
 base=ex.replace('_conditional','')
 x=z[z.execution==base].copy()
 if ex.endswith('_conditional'):
  lag=np.where(x.market=='Total',x.ref_line-x.line,x.line-x.ref_line)
  lag=np.where(x['first'].to_numpy(bool),lag,-lag)
  x=x[(x.delayed_edge>=.03-1e-12)&(x.delayed_edge<=.15)&(lag>=1-1e-8)].copy()
 assert not x.duplicated(['sport','gid','market']).any()
 if mode in ['clean','including_anomalies'] and len(sig):assert (sig.line_lag>=1-1e-8).all()
 label=f'{sp}|{mk}|{window}|{book}|{period}|{ex}'
 if mode!='clean':label+='|'+mode
 if suffix:label+='|'+suffix
 return metrics(x,'T2',label,sp,mk,extra=dict(signals=int(len(sig)),fill_rate=float(len(x)/len(sig)) if len(sig) else None))

def track2(s):
 D=sdata();books=['overall','draftkings','non_draftkings'];exs=['contemporaneous','next','delay30']
 if 16<=s<=20:
  mk,window={16:('Total','opening'),17:('Total','all_pregame'),18:('Spread','opening'),19:('Spread','all_pregame'),20:('Total+Spread',None)}[s]
  windows=[window] if window else ['opening','all_pregame']
  for w in windows:
   for b in books:
    for p in ['forward','all']:
     for ex in exs+['next_conditional','delay30_conditional']:
      srec(mk,w,b,ex,p)
  return dict(forward_start=forward_cut(D))
 if s in [21,22]:
  w='opening' if s==21 else 'all_pregame'
  for mk in ['Total','Spread']:
   for b in books:
    for season in sorted(D.season.dropna().astype(int).unique()):
     for ex in exs:
      srec(mk,w,b,ex,'all',suffix=f'season={season}',maskfun=lambda x,v=season:x.season==v)
  return {}
 if s==23:
  for sp in NONSHADOW:
   for mk in ['Total','Spread']:
    for w in ['opening','all_pregame']:
     for ex in exs:
      srec(mk,w,'overall',ex,'forward',sp)
  return {}
 if s==24:
  for mk in ['Total','Spread']:
   for w in ['opening','all_pregame','earliest_opening']:
    for b in books:
     modes=['clean'] if w=='earliest_opening' else ['including_anomalies','absolute']
     for mode in modes:
      for ex in exs:srec(mk,w,b,ex,'forward',mode=mode)
   for w in ['opening','all_pregame']:
    for ex in ['next','delay30']:
     srec(mk,w,'overall',ex,'forward',suffix='exclude_closing_fill',
       maskfun=lambda x:(x.execution=='contemporaneous')|x.close_t.isna()|(x.t<x.close_t))
  return {}
 if s==25:
  for mk in ['Total','Spread']:
   for w in ['opening','all_pregame']:
    for b in books:
     for ex in exs:srec(mk,w,b,ex,'forward','NCAAB')
  return {}
 raise ValueError(s)


FINE=np.array([b[0] for b in PRE['track3']['rfq_bands']],float)
FIXED=np.array([b[1] for b in PRE['track3']['rfq_bands']],float)
def band(m):return int(np.clip(np.searchsorted(FINE,m,side='right')-1,0,len(FINE)-1))

def tsetup():
 if 't17' in CACHE:return CACHE['t17']
 L,T,F,groups,ids,masks=ticket_setup()
 W=pd.read_parquet(find('forward_tickets.parquet'))
 assert len(W)==265 and W.combo.nunique()==265
 assert set(W.combo)<=set(T.combo)
 R=data('rfq_fills.parquet').copy()
 RF=data('rfq_features.parquet').copy()
 rfmap={}
 for r in RF.itertuples():
  gs=set()
  if isinstance(r.game_keys,str) and r.game_keys:
   try:
    v=json.loads(r.game_keys)
    gs=set(map(str,v)) if isinstance(v,list) else {str(v)}
   except Exception:gs=set(re.split(r'[,|;]',r.game_keys))
  rfmap[str(r.key)]=gs
 R['games']=[rfmap.get(str(k),set()) for k in R.key]
 R['band']=[band(float(m)) for m in R.posted_mult]
 CACHE['t17']=(L,T,F,groups,ids,masks,set(W.combo),R)
 return CACHE['t17']

def ratio17(m,ticket,pricing):
 b=band(m)
 if pricing=='fixed':return float(FIXED[b]),'fixed_band'
 if pricing=='rfq097':return .97,'fixed'
 if pricing=='rfq095':return .95,'fixed'
 L,T,F,groups,ids,masks,W,R=tsetup()
 day=str(ticket.game_date)
 prior=R[(R.date.astype(str)<day)&(R.max_game_date.astype(str)<day)&(R.key.astype(str)!=str(ticket.combo))]
 test=ids[str(ticket.combo)]
 prior=prior[[not bool(g&test) for g in prior.games]]
 if len(prior):
  z=prior[prior.band==b]
  if len(z)>=3:return float(z.ratio.median()),'prior_band'
  # Use the nearest earlier-observed band with at least three fills.
  counts=prior.band.value_counts()
  avail=[int(k) for k,v in counts.items() if v>=3]
  if avail:
   k=min(avail,key=lambda k:(abs(k-b),k))
   return float(prior.loc[prior.band==k,'ratio'].median()),'prior_nearest_band'
  return float(prior.ratio.median()),'prior_pooled'
 return np.nan,'no_prior_rfq'

def simulate(rule='ABCD',action='prune',pricing='fixed',missing='skip'):
 key=('sim',rule,action,pricing,missing)
 if key in CACHE:return CACHE[key]
 L,T,F,groups,ids,masks,W,R=tsetup()
 A=F['A_2.0'];BB=F['B'];C=F['C'];DD=F['D']
 rules={'ABCD':A|BB|C|DD,'A':A,'B':BB,'C':C,'D':DD,'BCD':BB|C|DD,'AB':A|BB,'AC':A|C,'CD':C|DD}
 rows=[]
 learned={}
 if rule=='walkforward':
  learned={d['date']:d['chosen'] for d in CACHE.get('wfinfo',{}).get('daily',[])}
 for ti,t in enumerate(T.itertuples(index=False)):
  ix=np.asarray(groups.get(str(t.combo),[]),int)
  if rule=='walkforward':
   f=np.zeros(len(ix),bool)
   for n in learned.get(str(t.game_date),[]):
    f|=F[n][ix]
  else:f=np.asarray(rules[rule][ix],bool)
  legs=L.iloc[ix]
  flagged=bool(f.any())
  pnl=float(t.pnl);stake=float(t.stake)
  status='unchanged';keep=np.ones(len(ix),bool)
  mult=np.nan;ratio=np.nan;source=''
  if flagged and action=='skip':
   status='skipped';pnl=0.;keep[:]=False
  elif flagged and action=='prune':
   keep=~f
   rem=legs.iloc[np.flatnonzero(keep)]
   if not len(rem):
    status='skipped';pnl=0.
   else:
    asks=pd.to_numeric(rem.ask,errors='coerce').to_numpy(float)
    complete=len(legs)==int(t.n_legs)
    valid=complete and np.isfinite(asks).all() and (asks>0).all() and (asks<1).all()
    if valid:
     posted=float(1/np.prod(asks))
     if len(rem)==1:
      a=float(asks[0]);ratio=float(a/(a+.07*a*(1-a)));source='single_taker_fee'
     else:ratio,source=ratio17(posted,t,pricing)
     valid=np.isfinite(ratio) and ratio>0
    if not valid:
     if missing=='retain':
      status='unpriceable_retained';pnl=float(t.pnl);keep[:]=True
     else:
      status='unpriceable_skipped';pnl=0.;keep[:]=False
    else:
     hits=pd.to_numeric(rem.hit,errors='coerce').to_numpy(float)
     status='pruned'
     mult=posted*ratio
     if np.any(hits==0):pnl=-stake
     elif np.all(~np.isfinite(hits)):pnl=0.
     else:
      voids=~np.isfinite(hits)
      settled=mult*float(np.prod(asks[voids])) if voids.any() else mult
      pnl=stake*settled-stake
  rows.append(dict(combo=str(t.combo),new_pnl=float(pnl),new_stake=0. if status in ['skipped','unpriceable_skipped'] else stake,
    status=status,flagged=flagged,removed=int((~keep).sum()),remaining=int(keep.sum()),
    new_multiplier=mult,rfq_ratio=ratio,rfq_source=source,keep=keep.tolist()))
 S=pd.DataFrame(rows)
 CACHE[key]=S
 return S

def cohort(name):
 L,T,F,groups,ids,masks,W,R=tsetup()
 if name=='all574':m=np.ones(len(T),bool)
 elif name=='forward265':m=T.combo.isin(W).to_numpy()
 elif name=='dec26':
  dec=set(L.loc[L.game_date=='2026-12-26','combo']);m=T.combo.isin(dec).to_numpy()
 elif name=='dec26_core5':
  dec=set(L.loc[L.game_date=='2026-12-26','combo']);m=T.combo.isin(dec).to_numpy()&(T.sport!='NCAAB').to_numpy()
 elif name=='all_core5':m=(T.sport!='NCAAB').to_numpy()
 elif name=='ncaab':m=(T.sport=='NCAAB').to_numpy()
 elif name=='confirmed_pregame':m=(T.all_pregame&(T.sport!='NCAAB')).to_numpy()
 else:raise ValueError(name)
 return np.asarray(m,bool)

def trec(co,rule='ABCD',action='prune',compare='original',pricing='fixed',missing='skip',fold=None):
 L,T,F,groups,ids,masks,W,R=tsetup()
 m=cohort(co)
 if fold is not None:
  m=m&((T.game_date>=fold['start'])&(T.game_date<=fold['end'])).to_numpy()
 S=simulate(rule,action,pricing,missing)
 Z=T.loc[m].copy().reset_index(drop=True);X=S.loc[m].reset_index(drop=True)
 st=Z.stake.to_numpy(float);orig=Z.pnl.to_numpy(float);new=X.new_pnl.to_numpy(float)
 if compare=='original':ref=orig
 else:
  other=simulate(rule,'skip' if compare=='skip' else 'prune',pricing,missing).loc[m]
  ref=other.new_pnl.to_numpy(float)
 gain=new-ref
 label=f'{co}|{rule}|{action}|vs_{compare}'
 if pricing!='fixed':label+='|'+pricing
 if missing!='skip':label+='|missing_'+missing
 if fold is not None:label+=f"|fold{fold['fold']}"
 pid=PMAP.get(('T3',label))
 shadow=bool((Z.sport=='NCAAB').any())
 row=dict(version='AFL-17',track='T3',shard=SHARD,hypothesis='T3|'+label,primary=bool(pid),primary_id=pid,
  testing_family='primary_preregistered' if pid else 'exploratory_diagnostic',description=label,
  sport='NCAAB' if shadow else 'CORE5',market='Tickets',kind='ticket_intervention',shadow=shadow,
  forward=bool(co=='forward265' and fold is None),n=int(len(Z)),games=0,dates=0,roi=None,effect=None,
  t_game=None,t_date=None,p_game=None,p_date=None,p_conservative=None,ex_top=None,lodo_min=None,lodo_max=None,
  profit=None,stake=None,max_game_date=None)
 if not len(Z):
  LEDGER.append(clean(row));return row
 row.update(ratio_stats(Z,gain,st))
 ns=X.new_stake.to_numpy(float);surv=ns>0
 pay=np.maximum(orig+st,new+ns)
 top=int(np.argmax(pay));k=np.ones(len(Z),bool);k[top]=False
 agg=pd.DataFrame({'d':Z.game_date,'g':gain,'s':st}).groupby('d').sum()
 den=st.sum()-agg.s
 lo=((gain.sum()-agg.g)/den.where(den>0)).replace([np.inf,-np.inf],np.nan).dropna()
 games=set();orig_n=orig_b=ret_n=ret_b=rem_n=rem_b=0
 orig_ex=ret_ex=0.;orig_priced=ret_priced=0
 for t,x in zip(Z.itertuples(index=False),X.itertuples(index=False)):
  ix=np.asarray(groups.get(str(t.combo),[]),int);legs=L.iloc[ix]
  games.update(legs.game_key.astype(str))
  keep=np.asarray(x.keep,bool)
  h=pd.to_numeric(legs.hit,errors='coerce').to_numpy(float)
  a=pd.to_numeric(legs.ask,errors='coerce').to_numpy(float)
  ok=np.isin(h,[0,1]);b=ok&(h==0)
  orig_n+=int(ok.sum());orig_b+=int(b.sum())
  ret_n+=int((ok&keep).sum());ret_b+=int((b&keep).sum())
  rem_n+=int((ok&~keep).sum());rem_b+=int((b&~keep).sum())
  priced=ok&np.isfinite(a)
  orig_ex+=float(((h[priced]==0).astype(float)-(1-a[priced])).sum());orig_priced+=int(priced.sum())
  p2=priced&keep
  ret_ex+=float(((h[p2]==0).astype(float)-(1-a[p2])).sum());ret_priced+=int(p2.sum())
 ob=orig_b/orig_n if orig_n else None;rb=ret_b/ret_n if ret_n else None
 ns_ex=float(ns[k].sum())
 row.update(games=len(games),game_clusters=int(Z.game_key.nunique()),dates=int(Z.game_date.nunique()),
  max_game_date=str(max(Z.date_max.astype(str).max(),Z.game_date.max())),
  profit=float(gain.sum()),stake=float(st.sum()),baseline_pnl=float(orig.sum()),reference_pnl=float(ref.sum()),
  retained_pnl=float(new.sum()),retained_stake=float(ns.sum()),
  baseline_roi=float(orig.sum()/st.sum()),roi=float(new.sum()/ns.sum()) if ns.sum()>0 else None,
  retained_roi=float(new.sum()/ns.sum()) if ns.sum()>0 else None,
  surviving_tickets=int(surv.sum()),survival_rate=float(surv.mean()),
  winning_tickets=int((new>0).sum()),original_winning_tickets=int((orig>0).sum()),
  flagged=int(X.flagged.sum()),status_counts={str(a):int(b) for a,b in X.status.value_counts().items()},
  original_settled_legs=orig_n,retained_settled_legs=ret_n,removed_settled_legs=rem_n,
  original_leg_bust_rate=ob,retained_leg_bust_rate=rb,
  removed_leg_bust_rate=rem_b/rem_n if rem_n else None,
  leg_bust_reduction_pp=100*(ob-rb) if ob is not None and rb is not None else None,
  original_excess_bust_pp=100*orig_ex/orig_priced if orig_priced else None,
  retained_excess_bust_pp=100*ret_ex/ret_priced if ret_priced else None,
  ex_top=float(gain[k].sum()/st[k].sum()) if k.any() else None,
  portfolio_ex_top=float(new[k].sum()/ns_ex) if ns_ex>0 else None,
  lodo_min=float(lo.min()) if len(lo) else None,lodo_max=float(lo.max()) if len(lo) else None,
  rfq_sources={str(a):int(b) for a,b in X.loc[X.rfq_source!='','rfq_source'].value_counts().items()})
 LEDGER.append(clean(row));return row

def track3(s):
 L,T,F,groups,ids,masks,W,R=tsetup()
 if s in [26,27,28,29,30,33]:
  co={26:'all574',27:'forward265',28:'dec26',29:'all_core5',30:'ncaab',33:'confirmed_pregame'}[s]
  for rule in ['ABCD','A','B','C','D','BCD']:
   for action in ['skip','prune']:trec(co,rule,action)
   trec(co,rule,'prune','skip')
  if s==27:
   out=T[['combo','game_date','sport','stake','pnl']].copy()
   for action in ['skip','prune']:
    S=simulate('ABCD',action)
    for c in ['new_pnl','new_stake','status','removed','remaining','new_multiplier','rfq_ratio']:
     out[action+'_'+c]=S[c].to_numpy()
   out['forward']=out.combo.isin(W)
   out.to_parquet(OUT/'ticket_comparison.parquet',index=False,compression='zstd')
   seen=set();overlap=0
   for day in sorted(T.loc[T.combo.isin(W),'game_date'].unique()):
    cur=set()
    for c in T.loc[T.combo.isin(W)&(T.game_date==day),'combo']:cur|=ids[c]
    overlap+=len(cur&seen);seen|=cur
   assert overlap==0
   return dict(forward_tickets=len(W),cross_date_game_overlap=overlap)
  if s==28:
   for action in ['skip','prune']:trec('dec26_core5','ABCD',action)
   trec('dec26_core5','ABCD','prune','skip')
  return {}
 if s==31:
  for co in ['all574','forward265','dec26']:
   for pricing in ['walkforward','rfq097','rfq095']:
    trec(co,'ABCD','prune','original',pricing)
    trec(co,'ABCD','prune','skip',pricing)
   trec(co,'ABCD','prune','original','fixed','retain')
   trec(co,'ABCD','prune','original','walkforward','retain')
  return {}
 if s==32:
  ds=sorted(T.loc[T.combo.isin(W),'game_date'].unique())
  folds=[]
  for j,ch in enumerate(np.array_split(np.array(ds,dtype=object),min(6,len(ds)))):
   fold=dict(fold=j+1,start=str(ch[0]),end=str(ch[-1]));folds.append(fold)
   for action in ['skip','prune']:trec('forward265','ABCD',action,fold=fold)
   trec('forward265','ABCD','prune','skip',fold=fold)
  return dict(folds=folds)
 if s==34:
  for co in ['all574','forward265','dec26']:
   for rule in ['AB','AC','CD']:
    for action in ['skip','prune']:trec(co,rule,action)
    trec(co,rule,'prune','skip')
  return {}
 if s==35:
  learned,eligible,wf=walkforward()
  CACHE['wfinfo']=wf
  for co in ['forward265','dec26']:
   for action in ['skip','prune']:trec(co,'walkforward',action)
   trec(co,'walkforward','prune','skip')
  return dict(walkforward=wf)
 raise ValueError(s)

if __name__=='__main__':
 start=time.time()
 if 0<=SHARD<16:details=track1(SHARD)
 elif 16<=SHARD<26:details=track2(SHARD)
 elif 26<=SHARD<36:details=track3(SHARD)
 else:raise ValueError(SHARD)
 names=[r['hypothesis'] for r in LEDGER]
 assert len(names)==len(set(names)),[n for n,c in collections.Counter(names).items() if c>1][:10]
 dump(OUT/'ledger.json',LEDGER);dump(OUT/'details.json',details)
 dump(OUT/'verification.json',dict(shard=SHARD,version='AFL-17',seconds=time.time()-start,
  preregistration_sha256=hashlib.sha256(PREPATH.read_bytes()).hexdigest(),checks=CHECKS,
  max_game_date=max([v['max'] for v in CHECKS.values() if v.get('max')] or [MAX]),
  rows_ge_2026_12_27=sum(v['rows_ge_2026_12_27'] for v in CHECKS.values()),tests=len(LEDGER)))
 print('AFL-17 shard',SHARD,'tests',len(LEDGER),'seconds',round(time.time()-start,1),flush=True)

