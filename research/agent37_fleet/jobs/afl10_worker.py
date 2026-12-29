#!/usr/bin/env python3
"""AFL-10 research/paper only. Hard cutoff 2026-12-26."""
import sys,argparse,json,math,os,time,warnings,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from scipy import stats,optimize
from scipy.special import expit
from sklearn.tree import DecisionTreeRegressor
from sklearn.metrics import roc_auc_score
warnings.filterwarnings('ignore')

IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'))
OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'))
MAXD='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
SPORTS=['NBA','NFL','NHL','NCAAF','NCAAB']
CS=[.005,.02,.1,.5]
LEDGER=[];SHARD=-1;CACHE={};FOLDS=[]

def find(name):
 h=sorted(IN.rglob(name))
 if not h:raise FileNotFoundError(name)
 return h[0]

def clean_json(o):
 if isinstance(o,dict):return {str(k):clean_json(v) for k,v in o.items()}
 if isinstance(o,(list,tuple)):return [clean_json(v) for v in o]
 if isinstance(o,np.ndarray):return clean_json(o.tolist())
 if isinstance(o,np.integer):return int(o)
 if isinstance(o,np.bool_):return bool(o)
 if isinstance(o,(float,np.floating)):return float(o) if np.isfinite(o) else None
 if o is pd.NA or o is pd.NaT:return None
 return o

def save(name,obj):
 with open(OUT/name,'w') as f:json.dump(clean_json(obj),f,indent=1,default=str)

def verify_inputs():
 v={}
 for p in sorted(IN.rglob('*')):
  if not p.is_file():continue
  low=p.name.lower()
  assert not any(x in low for x in ['.db','.sqlite','-wal','-shm','api_key']),p
  if p.suffix=='.parquet':
   d=pd.read_parquet(p)
   info={'rows':len(d),'dates':{}}
   for c in ['game_date','history_date','sb_date','date','max_game_date']:
    if c in d:
     s=d[c].dropna().astype(str).str[:10]
     bad=int((s>='2026-12-27').sum())
     assert bad==0,(p,c,bad)
     info['dates'][c]={'max':str(s.max()) if len(s) else None,'rows_ge_2026_12_27':bad}
   if 'sport' in d:assert set(d.sport.dropna())<=set(CORE)
   assert not any(any(b in c.lower() for b in ['star_absent','co_star','ctg_team','cla-093']) for c in d.columns)
   v[p.name]=info
 return v

def data(name):
 if name not in CACHE:
  d=pd.read_parquet(find(name))
  if 'game_date' in d:
   d=d[d.game_date.astype(str)<=MAXD].copy()
   assert (d.game_date.astype(str)<=MAXD).all()
   assert (d.timing=='pregame').all()
   assert (d.minutes_to_tip>0).all()
   assert d.groupby('game_key').game_date.nunique().max()==1
  CACHE[name]=d.reset_index(drop=True)
 return CACHE[name]

def scope(D,s):
 if s=='POOLED':return D[D.sport!='NCAAB']
 return D[D.sport==s]

def cluster(effect,inf,labels):
 inf=np.asarray(inf,float)
 codes,uni=pd.factorize(pd.Series(labels).astype(str),sort=False)
 G=len(uni)
 if len(inf)<3 or G<2:return None,None
 sums=np.bincount(codes,weights=inf,minlength=G)
 se=math.sqrt(float((sums**2).sum())*G/(G-1))
 if se<=1e-14:return None,None
 t=float(effect/se)
 return t,float(2*stats.t.sf(abs(t),G-1))

def logtest(track,family,hyp,effect,inf,dates,games,kind='diagnostic',shadow=False,forward=True,level=None,ex_top=None,primary=False,extra=None):
 dates=np.asarray(dates).astype(str)
 if len(dates)==0:
  tg=pg=td=pdt=None;ng=0
 else:
  tg,pg=cluster(effect,inf,games);td,pdt=cluster(effect,inf,dates)
  ng=int(pd.Series(games).nunique())
 p=max(pg,pdt) if pg is not None and pdt is not None else None
 row=dict(version='AFL-10',track=track,shard=SHARD,family=family,hypothesis=hyp,kind=kind,
  effect=float(effect) if effect is not None else None,level_effect=level,t_game=tg,t_date=td,
  p_game=pg,p_date=pdt,p_conservative=p,n=int(len(dates)),games=ng,dates=int(len(set(dates))),
  shadow=bool(shadow),forward=bool(forward),primary=bool(primary),ev_ex_top_payout=ex_top)
 if extra:row.update(extra)
 LEDGER.append(row)
 return row

def shadow(D):return bool(len(D) and (D.sport=='NCAAB').any())

def meanlog(track,family,hyp,D,y,**kw):
 y=np.asarray(y,float);ok=np.isfinite(y)
 d=D.loc[ok];y=y[ok]
 if not len(y):return logtest(track,family,hyp,None,[],[],[],**kw)
 m=float(y.mean())
 return logtest(track,family,hyp,m,(y-m)/len(y),d.game_date.to_numpy(),d.game_key.astype(str).to_numpy(),**kw)

EXEC={
 'taker':('ask',.07),
 'mid_maker':('mid_prob',.0175),
 'mid_zero':('mid_prob',0.),
 'bid_maker':('bid',.0175),
 'bid_zero':('bid',0.)}

def ratio(pay,cost):
 return float(np.sum(pay)/np.sum(cost)-1) if len(pay) and np.sum(cost)>0 else None

def bet(D,track,family,label,execution='taker',fade=False,forward=True,primary=False,log=True,promotable=None):
 D=D.reset_index(drop=True)
 if len(D)==0:
  if log:logtest(track,family,label,None,[],[],[],kind='strategy',forward=forward,primary=primary,shadow=False)
  return dict(n=0)
 col,fee=EXEC[execution]
 if not fade:
  price=D[col].to_numpy(float);hit=D.hit.to_numpy(float)
 else:
  hit=1-D.hit.to_numpy(float)
  if col=='ask':price=D.opp_ask.to_numpy(float)
  elif col=='mid_prob':price=1-D.mid_prob.to_numpy(float)
  else:price=1-D.ask.to_numpy(float)
 ok=np.isfinite(price)&(price>0)&(price<1)&np.isfinite(hit)
 D=D.loc[ok].reset_index(drop=True);price=price[ok];hit=hit[ok]
 if not len(D):
  if log:logtest(track,family,label,None,[],[],[],kind='strategy',forward=forward,primary=primary)
  return dict(n=0)
 cost=price+fee*price*(1-price);pay=hit.copy()
 r=ratio(pay,cost);n=len(D)
 inf=(pay-(1+r)*cost)/cost.sum()
 dates=D.game_date.astype(str).to_numpy();games=D.game_key.astype(str).to_numpy()
 ud=sorted(set(dates));half=len(ud)//2
 first=np.isin(dates,ud[:half])
 # Remove the single winning contract with the largest return per dollar.
 top=int(np.argmax(np.where(pay>0,pay/cost,-np.inf)))
 keep=np.ones(n,bool);keep[top]=False
 ex=ratio(pay[keep],cost[keep])
 agg=pd.DataFrame({'d':dates,'p':pay,'c':cost}).groupby('d').sum()
 lodo=((agg.p.sum()-agg.p)/(agg.c.sum()-agg.c)-1).to_numpy() if len(ud)>1 else np.array([])
 tg,_=cluster(r,inf,games);td,_=cluster(r,inf,dates)
 out=dict(n=n,games=int(len(set(games))),dates=len(ud),wins=int(hit.sum()),losses=int(n-hit.sum()),
  first_date=ud[0],last_date=ud[-1],hit_rate=float(hit.mean()),mean_price=float(price.mean()),
  roi=r,profit=float((pay-cost).sum()),t_game=tg,t_date=td,ex_top=ex,
  first_half_roi=ratio(pay[first],cost[first]),second_half_roi=ratio(pay[~first],cost[~first]),
  lodo_min=float(lodo.min()) if len(lodo) else None,lodo_max=float(lodo.max()) if len(lodo) else None)
 if execution!='taker':
  # Uniform reduction in hit probability that eliminates the hypothetical profit.
  tol=float((pay-cost).mean())
  out['adverse_selection_tolerance_pp']=100*tol
  out['break_even_fill_hit_rate']=float(cost.mean())
  # If a fraction of posted orders fills, profit per posted order scales linearly.
  # Under asymmetric fills, winners fill at rate f and losers fill at rate 1:
  # solve f*sum(win profits) + sum(loss profits)=0.
  wp=float((pay-cost)[hit==1].sum());lp=float(-(pay-cost)[hit==0].sum())
  out['min_winner_to_loser_fill_ratio']=float(lp/wp) if wp>0 else None
  for fr in [.25,.5]:
   out[f'profit_per_posted_order_fill_{int(fr*100)}']=float(fr*(pay-cost).mean())
  for adv in [.01,.02]:
   out[f'roi_adverse_{int(adv*100)}pp']=float((pay.sum()-adv*n)/cost.sum()-1)
 if log:
  if promotable is None:promotable=execution=='taker'
  logtest(track,family,label,r,inf,dates,games,kind='strategy' if promotable else 'hypothetical_passive',
   shadow=shadow(D),forward=forward,level=r,ex_top=ex,primary=primary,
   extra=dict(hit_rate=out['hit_rate'],losses=out['losses'],lodo_min=out['lodo_min'],lodo_max=out['lodo_max'],
              first_half_roi=out['first_half_roi'],second_half_roi=out['second_half_roi'],execution=execution))
 return out

def forward_mask(D):
 # Fixed sport-specific warm-up: first 25% of each sport's dates, minimum five.
 mask=pd.Series(False,index=D.index)
 base=data('fullboard.parquet')
 for sp in D.sport.dropna().unique():
  ds=sorted(base.loc[base.sport==sp,'game_date'].unique())
  initial=max(5,int(math.ceil(len(ds)*.25)))
  if initial<len(ds):mask|=(D.sport==sp)&(D.game_date>=ds[initial])
 return mask

PRE=['bid_ask_spread','minutes_to_tip','is_yes','ask_size','volume','open_interest',
 'n_prior','min_mean10','min_std10','min_min5','min_trend','dnp_rate10','starter_rate10','rest_days','is_b2b',
 'usage_mean10','usage_trend','line_vs_player_mean10','line_z_score','side_cushion','prior_side_rate10','stat_trend',
 'injury_known','injury_questionable','injury_doubtful','injury_out','injury_limited','team_inj_out','team_inj_questionable',
 'is_home','team_score10','team_pace','team_def','team_fouls','opp_def','kalshi_pregame_abs_spread','kalshi_pregame_total','nba_prot_yes']
CLOSE=['abs_closing_spread','closing_total','team_closing_spread','is_favorite','is_underdog','backed_team_spread','total_line_vs_close']
FAMS=['3PM','AST','ML','NHL Points','PTS','Passing','REB','Receiving','Rushing','Spread','Total']

def liquid():
 if 'liquid' in CACHE:return CACHE['liquid']
 D=data('favorites.parquet')
 D=D[(D.bid_ask_spread<=.020001)&(D.ask>=.80-1e-9)].copy().sort_values('row_id').reset_index(drop=True)
 h=D.history_date.notna()
 assert (D.loc[h,'history_date'].astype(str)<D.loc[h,'game_date'].astype(str)).all()
 D['is_yes']=(D.side=='yes').astype(float)
 for f in FAMS:D['fam_'+f]=(D.family==f).astype('float32')
 for s in SPORTS:D['sport_'+s]=(D.sport==s).astype('float32')
 for c in ['ask_size','volume','open_interest']:D[c]=np.log1p(pd.to_numeric(D[c],errors='coerce').clip(lower=0))
 D['minutes_to_tip']=np.log1p(D.minutes_to_tip)
 CACHE['liquid']=D
 return D

def features(fs):
 return PRE+(CLOSE if fs=='closing_benchmark' else [])+['fam_'+f for f in FAMS]+['sport_'+s for s in SPORTS]

def logit(p):
 p=np.clip(np.asarray(p,float),1e-4,1-1e-4)
 return np.log(p/(1-p))

def prep(train,test,fs):
 cols=features(fs)
 A=train[cols].apply(pd.to_numeric,errors='coerce').replace([np.inf,-np.inf],np.nan).to_numpy(float)
 B=test[cols].apply(pd.to_numeric,errors='coerce').replace([np.inf,-np.inf],np.nan).to_numpy(float)
 keep=np.isfinite(A).any(axis=0)
 A=A[:,keep];B=B[:,keep];cols=[c for c,k in zip(cols,keep) if k]
 med=np.nanmedian(A,axis=0)
 ma=~np.isfinite(A);mb=~np.isfinite(B)
 A=np.where(ma,med,A);B=np.where(mb,med,B)
 miss=np.flatnonzero(ma.mean(axis=0)>.01)
 A=np.column_stack([A,ma[:,miss].astype(float)]);B=np.column_stack([B,mb[:,miss].astype(float)])
 cols=cols+[cols[i]+'__missing' for i in miss]
 mu=A.mean(axis=0);sd=A.std(axis=0)
 k=sd>1e-8
 A=np.clip((A[:,k]-mu[k])/sd[k],-5,5);B=np.clip((B[:,k]-mu[k])/sd[k],-5,5)
 cols=[c for c,kk in zip(cols,k) if kk]
 A=np.column_stack([np.ones(len(A)),A]);B=np.column_stack([np.ones(len(B)),B])
 return A.astype(np.float64),B.astype(np.float64),['intercept']+cols

def fit_predict(kind,C,A,B,y,oa,ob):
 if kind=='logistic':
  def fun(w):
   z=oa+A@w
   loss=np.sum(np.logaddexp(0,z)-y*z)+.5/C*np.dot(w,w)
   g=A.T@(expit(z)-y)+w/C
   return loss,g
  res=optimize.minimize(fun,np.zeros(A.shape[1]),jac=True,method='L-BFGS-B',options={'maxiter':150,'ftol':1e-10})
  w=res.x
  return expit(ob+B@w),w
 if kind=='ridge':
  # Weighted ridge on the one-step log-odds residual; equivalent curvature to logistic at the anchor.
  p=expit(oa);v=p*(1-p)
  H=(A.T*v)@A+np.eye(A.shape[1])/C
  w=np.linalg.solve(H,A.T@(y-p))
  return expit(ob+B@w),w
 if kind=='gbdt':
  # Offset boosting: every tree starts from the market log-odds.
  cfg={.005:(12,.025,100.),.02:(20,.04,50.),.1:(30,.06,25.),.5:(45,.08,10.)}[C]
  trees=[]
  za=oa.copy();zb=ob.copy()
  for j in range(cfg[0]):
   p=expit(za);g=y-p;h=p*(1-p)
   tree=DecisionTreeRegressor(max_depth=2,min_samples_leaf=max(80,int(.01*len(y))),random_state=1000+j)
   tree.fit(A[:,1:],g)
   leaf=tree.apply(A[:,1:])
   nl=tree.tree_.node_count
   gs=np.bincount(leaf,weights=g,minlength=nl);hs=np.bincount(leaf,weights=h,minlength=nl)
   val=gs/(hs+cfg[2])
   za+=cfg[1]*val[leaf]
   zb+=cfg[1]*val[tree.apply(B[:,1:])]
  return expit(zb),None
 raise ValueError(kind)

def walk(s,configs,fs='pregame'):
 D=scope(liquid(),s).copy().reset_index(drop=True)
 dates=np.array(sorted(D.game_date.unique()))
 initial=max(5,int(math.ceil(len(dates)*.25)))
 blocks=np.array_split(dates[initial:],4)
 preds={c:[] for c in configs};coefs={c:None for c in configs}
 for bi,block in enumerate(blocks):
  if not len(block):continue
  start=str(block[0])
  train=D[D.game_date<start].copy();test=D[D.game_date.isin(block)].copy()
  # Purge any game appearing in test, even if dates were inconsistent.
  train=train[~train.game_key.isin(set(test.game_key))]
  assert len(train)>0 and str(train.game_date.max())<str(test.game_date.min())
  overlap=len(set(train.game_key)&set(test.game_key));assert overlap==0
  if len(train)>30000:train=train.sample(30000,random_state=370+bi)
  A,B,cols=prep(train,test,fs)
  y=train.bust.to_numpy(float)
  FOLDS.append(dict(scope=s,feature_set=fs,fold=bi,train_rows=len(train),test_rows=len(test),
    train_max=str(train.game_date.max()),test_min=str(test.game_date.min()),test_max=str(test.game_date.max()),game_overlap=overlap))
  for c in configs:
   anchor,kind,C=c
   ba=1-(train.mid_prob if anchor=='mid' else train.ask).to_numpy(float)
   bb=1-(test.mid_prob if anchor=='mid' else test.ask).to_numpy(float)
   p,w=fit_predict(kind,C,A,B,y,logit(ba),logit(bb))
   preds[c].append(pd.Series(p,index=test.index))
   if w is not None:coefs[c]=dict(zip(cols,map(float,w)))
 out={}
 idx=preds[configs[0]][0].index
 for part in preds[configs[0]][1:]:idx=idx.append(part.index)
 P=D.loc[idx].copy()
 for c in configs:P[name(c)]=pd.concat(preds[c]).loc[idx].to_numpy()
 return P.sort_values('row_id').reset_index(drop=True),coefs

def name(c):return f'{c[0]}|{c[1]}|C={c[2]:g}'

def losses(y,p):
 p=np.clip(p,1e-6,1-1e-6)
 return -(y*np.log(p)+(1-y)*np.log(1-p))

def auc(y,p):
 return float(roc_auc_score(y,p)) if len(np.unique(y))>1 else None

def evaluate(P,c,s,fs):
 y=P.bust.to_numpy(float);p=P[name(c)].to_numpy(float)
 out=dict(scope=s,feature_set=fs,anchor=c[0],model=c[1],C=c[2],n=len(P),games=int(P.game_key.nunique()),
  dates=int(P.game_date.nunique()),brier=float(np.mean((p-y)**2)),logloss=float(losses(y,p).mean()),auc=auc(y,p),
  mean_predicted_bust=float(p.mean()),actual_bust=float(y.mean()))
 for b,base in [('mid',1-P.mid_prob.to_numpy(float)),('ask',1-P.ask.to_numpy(float))]:
  imp=(base-y)**2-(p-y)**2
  lab=f'{s}|{fs}|{name(c)}|vs_{b}'
  primary=(c==('mid','logistic',.02) and fs=='pregame')
  r=meanlog('T1','brier',lab,P,imp,kind='prediction',shadow=s=='NCAAB',forward=True,primary=primary)
  li=losses(y,base)-losses(y,p)
  rl=meanlog('T1','logloss',lab,P,li,kind='prediction',shadow=s=='NCAAB',forward=True)
  out[b]=dict(brier=float(np.mean((base-y)**2)),logloss=float(losses(y,base).mean()),auc=auc(y,base),
   brier_improvement=float(imp.mean()),t_game=r['t_game'],t_date=r['t_date'],
   logloss_improvement=float(li.mean()),logloss_t_game=rl['t_game'],logloss_t_date=rl['t_date'])
 out['beats_both_all_metrics']=bool(all(out['brier']<out[b]['brier'] and out['logloss']<out[b]['logloss'] and out['auc'] is not None and out['auc']>out[b]['auc'] for b in ['mid','ask']))
 return out

def grid(anchors,kinds,cs=CS):
 return [(a,k,c) for a in anchors for k in kinds for c in cs]

def track1(s):
 plan={
 0:[('POOLED','pregame',grid(['mid'],['logistic','ridge']))],
 1:[('POOLED','pregame',grid(['ask'],['logistic','ridge']))],
 2:[('POOLED','pregame',grid(['mid','ask'],['gbdt']))],
 3:[('NBA','pregame',grid(['mid','ask'],['logistic','ridge','gbdt']))],
 4:[('NFL','pregame',grid(['mid','ask'],['logistic','ridge','gbdt']))],
 5:[('NHL','pregame',grid(['mid','ask'],['logistic','ridge','gbdt']))],
 6:[('NCAAF','pregame',grid(['mid','ask'],['logistic','ridge','gbdt']))],
 7:[('NCAAB','pregame',grid(['mid','ask'],['logistic','ridge','gbdt']))],
 8:[('POOLED','closing_benchmark',grid(['mid','ask'],['logistic','ridge','gbdt']))],
 9:[('NBA','closing_benchmark',grid(['mid','ask'],['logistic','ridge','gbdt']))],
 10:[('NFL','closing_benchmark',grid(['mid','ask'],['logistic','ridge','gbdt'])),('NHL','closing_benchmark',grid(['mid','ask'],['logistic','ridge','gbdt']))],
 11:[('NCAAF','closing_benchmark',grid(['mid','ask'],['logistic','ridge','gbdt'])),('NCAAB','closing_benchmark',grid(['mid','ask'],['logistic','ridge','gbdt']))]}
 results=[];importance={}
 for sp,fs,cfg in plan[s]:
  t=time.time()
  P,co=walk(sp,cfg,fs)
  for c in cfg:
   results.append(evaluate(P,c,sp,fs))
   if co[c] is not None and c[2]==.02:
    importance[f'{sp}|{fs}|{name(c)}']=sorted(co[c].items(),key=lambda kv:-abs(kv[1]))[:12]
  print('track1',sp,fs,len(cfg),'models',round(time.time()-t,1),'s',flush=True)
 return dict(models=results,coefficients=importance)

SPREADS=[('<=0.01',-1,.01),('0.01-0.02',.01,.02),('0.02-0.03',.02,.03),('0.03-0.05',.03,.05),('>0.05',.05,10)]
BANDS=[('0.05-0.20',.05,.20),('0.20-0.50',.20,.50),('0.50-0.80',.50,.80),('0.80-0.90',.80,.90),('0.90-0.95',.90,.95),('0.95+',.95,1.01)]

def spread_mask(D,lo,hi):
 x=D.bid_ask_spread
 return (x>lo+1e-6)&(x<=hi+1e-6) if lo>=0 else (x<=hi+1e-6)

def band_mask(D,lo,hi):
 if hi==.95:return (D.ask>=lo-1e-9)&(D.ask<=.95+1e-9)
 if lo==.95:return D.ask>.95+1e-9
 return (D.ask>=lo-1e-9)&(D.ask<hi-1e-9)

def cell(D,label,forward=True,passive=True):
 if not len(D):return dict(n=0)
 sh=shadow(D)
 a=meanlog('T2','calibration_ask',label,D,D.hit-D.ask,shadow=sh,forward=forward)
 m=meanlog('T2','calibration_mid',label,D,D.hit-D.mid_prob,shadow=sh,forward=forward)
 out=dict(n=len(D),games=int(D.game_key.nunique()),dates=int(D.game_date.nunique()),
  hit_rate=float(D.hit.mean()),mean_ask=float(D.ask.mean()),mean_mid=float(D.mid_prob.mean()),
  hit_minus_ask_pp=float(100*(D.hit-D.ask).mean()),hit_minus_mid_pp=float(100*(D.hit-D.mid_prob).mean()),
  ask_t=[a['t_game'],a['t_date']],mid_t=[m['t_game'],m['t_date']])
 for e in (EXEC if passive else ['taker']):
  out[e]=bet(D,'T2','execution',label+'|'+e,execution=e,forward=forward)
 return out

def track2(s):
 B=data('fullboard.parquet')
 if s==12:D=scope(B,'POOLED');label='POOLED'
 elif 13<=s<=17:
  label={13:'NBA',14:'NFL',15:'NHL',16:'NCAAF',17:'NCAAB'}[s];D=scope(B,label)
 elif s==18:D=scope(B,'POOLED');label='POOLED'
 else:D=scope(B,'POOLED');label='POOLED'
 D=forward_only(D)
 out={'scope':label,'cells':{},'selection':{}}
 groups=[(label,D)]
 if s==18:groups=[('POOLED|YES',D[D.side=='yes']),('POOLED|NO',D[D.side=='no'])]
 if s==19:
  groups=[('POOLED|near_<=90m',D[D.minutes_to_tip<=90]),('POOLED|early_>90m',D[D.minutes_to_tip>90])]
 for lab,G in groups:
  main=G[G.ask<=.95+1e-9]
  out['cells'][lab+'|all']=cell(main,lab+'|all')
  for sn,lo,hi in SPREADS:
   out['cells'][f'{lab}|spread {sn}|all']=cell(main[spread_mask(main,lo,hi)],f'{lab}|spread {sn}|all')
  for bn,blo,bhi in BANDS:
   H=G[band_mask(G,blo,bhi)]
   out['cells'][f'{lab}|all|ask {bn}']=cell(H,f'{lab}|all|ask {bn}')
   for sn,lo,hi in SPREADS:
    k=f'{lab}|spread {sn}|ask {bn}'
    out['cells'][k]=cell(H[spread_mask(H,lo,hi)],k)
  # Walk-forward passive selection: choose spread/ask cells whose earlier-date
  # realized returns were positive, then evaluate only on later dates.
  if s in (12,13,14,15,16,17):
   full=scope(B,'POOLED' if s==12 else label)
   full=full[full.ask<=.95+1e-9].copy()
   full['_sp']=''
   for sn,lo,hi in SPREADS:full.loc[spread_mask(full,lo,hi),'_sp']=sn
   full['_bd']=''
   for bn,lo,hi in BANDS:full.loc[band_mask(full,lo,hi),'_bd']=bn
   full['_cell']=full._sp+'|'+full._bd
   dates=sorted(full.game_date.unique())
   initial=max(5,int(math.ceil(len(dates)*.25)))
   for e in ['mid_maker','bid_maker','mid_zero','bid_zero']:
    chosen=[]
    col,fee=EXEC[e]
    for block in np.array_split(np.array(dates[initial:]),4):
     if not len(block):continue
     tr=full[full.game_date<block[0]];te=full[full.game_date.isin(block)]
     assert not(set(tr.game_key)&set(te.game_key))
     p=tr[col];profit=tr.hit-(p+fee*p*(1-p))
     z=pd.DataFrame({'c':tr._cell,'profit':profit,'g':tr.game_key}).groupby('c').agg(profit=('profit','sum'),n=('profit','size'),games=('g','nunique'))
     good=set(z[(z.profit>0)&(z.n>=100)&(z.games>=20)].index)
     chosen.append(te[te._cell.isin(good)])
    Q=pd.concat(chosen,ignore_index=True) if chosen else full.iloc[:0]
    out['selection'][e]=bet(Q,'T2','walkforward_passive_selection',f'{lab}|prior-positive cells|{e}',execution=e,forward=True)
 return out

def forward_only(D):
 return D[forward_mask(D)].copy()

PRIMARY=('mid','logistic',.02)

def canonical(s='POOLED'):
 key=('canonical',s)
 if key not in CACHE:
  P,_=walk(s,[PRIMARY],'pregame')
  P['risk']=P[name(PRIMARY)]-(1-P.mid_prob)
  CACHE[key]=P
 return CACHE[key].copy()

def flag(P,frac):
 P=P.sort_values(['sport','game_date','risk','row_id'],ascending=[True,True,False,True],kind='stable')
 rank=P.groupby(['sport','game_date'],sort=False).cumcount()
 size=P.groupby(['sport','game_date'],sort=False).row_id.transform('size')
 f=pd.Series(rank.to_numpy()<np.ceil(size.to_numpy()*frac),index=P.index)
 return f.reindex(P.index).sort_index()
FINE=[1.1,2,3,5,10,20,50,100,250]

FLAB=['1.1-2x','2-3x','3-5x','5-10x','10-20x','20-50x','50-100x','100-250x','250x+']

def bin_idx(m):
 m=np.asarray(m,float)
 return np.clip(np.searchsorted(np.array(FINE),m,side='right')-1,0,8)

def pava_dec(y,w):
 vals=[];weights=[];counts=[]
 for yy,ww in zip(y,w):
  vals.append(float(yy));weights.append(float(ww));counts.append(1)
  while len(vals)>1 and vals[-2]<vals[-1]:
   w2=weights[-2]+weights[-1]
   v=(vals[-2]*weights[-2]+vals[-1]*weights[-1])/w2
   c=counts[-2]+counts[-1]
   vals[-2:]=[v];weights[-2:]=[w2];counts[-2:]=[c]
 return np.repeat(vals,counts)

class Curve:
 def __init__(self,d,weights=None):
  d=d.reset_index(drop=True)
  x=d.posted_mult.values.astype(float);y=d.ratio.values.astype(float)
  w=np.ones(len(d)) if weights is None else np.asarray(weights,float)
  ok=w>0
  x=x[ok];y=y[ok];w=w[ok]
  b=bin_idx(x)
  self.med=np.full(9,np.nan);self.mean=np.full(9,np.nan);self.n=np.zeros(9);self.center=np.full(9,np.nan)
  for i in range(9):
   z=b==i
   if z.any():
    order=np.argsort(y[z]);yy=y[z][order];ww=w[z][order]
    cw=np.cumsum(ww);half=cw[-1]/2
    j=np.searchsorted(cw,half,side='left')
    if abs(cw[j]-half)<1e-10 and j+1<len(yy):self.med[i]=(yy[j]+yy[j+1])/2
    else:self.med[i]=yy[j]
    self.mean[i]=np.average(y[z],weights=w[z]);self.n[i]=w[z].sum()
    self.center[i]=np.exp(np.average(np.log(x[z]),weights=w[z]))
  lx=np.log(x)
  X=np.column_stack([np.ones(len(x)),lx])
  sw=np.sqrt(w)
  self.lin=np.linalg.lstsq(X*sw[:,None],y*sw,rcond=None)[0]
  valid=np.isfinite(self.med)
  BX=np.column_stack([np.ones(valid.sum()),np.log(self.center[valid])])
  bw=np.sqrt(np.sqrt(self.n[valid]))
  self.log=np.linalg.lstsq(BX*bw[:,None],np.log(self.med[valid])*bw,rcond=None)[0]
  if self.log[1]>0:self.log=np.array([np.log(np.median(y)),0.])
  # Monotonic parametric fit: nonnegative slope is constrained to a flat curve.
  if self.lin[1]>0:self.lin=np.array([np.average(y,weights=w),0.])
  self.iso_x=self.center[np.isfinite(self.med)]
  self.iso_y=pava_dec(self.med[np.isfinite(self.med)],self.n[np.isfinite(self.med)])

 def __call__(self,m,model='empirical'):
  m=np.asarray(m,float)
  if model=='empirical':
   out=self.med[bin_idx(m)].copy()
   miss=~np.isfinite(out)
   if miss.any():out[miss]=np.interp(np.log(np.maximum(m[miss],1)),np.log(self.iso_x),self.iso_y)
   return out
  if model=='isotonic':return np.interp(np.log(np.maximum(m,1)),np.log(self.iso_x),self.iso_y)
  if model=='loglinear':return np.clip(self.lin[0]+self.lin[1]*np.log(np.maximum(m,1)),.01,1.5)
  if model=='loglog':return np.clip(np.exp(self.log[0]+self.log[1]*np.log(np.maximum(m,1))),.01,1.5)
  raise ValueError(model)
def curves():
 if 'curves' in CACHE:return CACHE['curves']
 A=pd.read_parquet(find('rfq_fills.parquet'))
 assert (A.date.astype(str)<=MAXD).all()
 out={}
 for d in sorted(data('favorites.parquet').game_date.unique()):
  past=A[A.date.astype(str)<d]
  # Require fills themselves to refer only to earlier games.
  past=past[past.max_game_date.isna()|(past.max_game_date.astype(str)<d)]
  if len(past)>=10:
   assert str(past.date.max())<d
   out[d]=Curve(past)
 CACHE['curves']=out
 return out

def select_ticket(order,games,players,asks):
 # Highest-ask greedy ticket. If its multiplier is too small, retain the longest
 # possible prefix and replace the next leg with the highest-ranked feasible leg.
 # Backtracking guarantees a feasible ticket whenever one exists.
 n=len(order)
 chosen=[]
 def compatible(i,ch):
  for j in ch:
   if games[i]==games[j]:return False
   if players[i] is not None and players[i]==players[j]:return False
  return True
 for i in order:
  if compatible(i,chosen):chosen.append(i)
  if len(chosen)==3:break
 if len(chosen)<3:return None
 limit=1/1.10+1e-12
 if np.prod([asks[i] for i in chosen])<=limit:return chosen

 # Search for a replacement of the third leg, preserving the first two.
 a,b=chosen[0],chosen[1]
 for c in order:
  if asks[a]*asks[b]*asks[c]<=limit and compatible(c,[a,b]):
   return [a,b,c]

 # If necessary, preserve the first leg and change the second and third.
 # Enumerate second legs in descending preference; choose best feasible third.
 for b in order:
  if b==a or not compatible(b,[a]):continue
  for c in order:
   if c==a or c==b:continue
   if asks[a]*asks[b]*asks[c]<=limit and compatible(c,[a,b]):
    return [a,b,c]

 # Exhaustive fallback: find any feasible triple, preferring highest first leg.
 # Only the lowest-priced legs need be considered for the final two positions.
 low=list(reversed(order))
 for a in order:
  for b in low:
   if b==a or not compatible(b,[a]):continue
   for c in low:
    if c in (a,b):continue
    if asks[a]*asks[b]*asks[c]<=limit and compatible(c,[a,b]):
     return [a,b,c]
   # If this b cannot work with any c, continue.
 return None

def ticket_summary(R,col,label,log=True,primary=False):
 if not len(R):return dict(dates=0)
 # Average draws within each date so repeated draws do not inflate sample size.
 daily=R.groupby('date',sort=True).agg(pay=(col,'mean'),hit=('won','mean')).reset_index()
 y=daily.pay.to_numpy(float)-1
 effect=float(y.mean());n=len(y)
 # Distribute daily influence over selected games according to draw frequency.
 games=[];weights=[]
 for d in daily.date:
  z=R[R.date==d]
  cnt={}
  for gs in z.games:
   for g in gs:cnt[g]=cnt.get(g,0)+1
  games.append(cnt)
 # Build game-clustered influence manually. Square-root weights preserve
 # variance across the multiple games contributing to each averaged date.
 agg={}
 for v,cnt in zip((y-effect)/n,games):
  total=sum(cnt.values())
  for g,c in cnt.items():agg[g]=agg.get(g,0)+v*math.sqrt(c/total)
 td,pd_=cluster(effect,(y-effect)/n,daily.date)
 tg,pg=cluster(effect,list(agg.values()),list(agg.keys()))

 # Exclude the single highest-payout date, removing all its tie-break draws.
 topdate=daily.loc[daily.pay.idxmax(),'date']
 ex=float(daily.loc[daily.date!=topdate,'pay'].mean()-1) if n>1 else None
 draws=R.groupby('draw')[col].mean()-1
 lodo=[float(np.delete(y,i).mean()) for i in range(n)] if n>1 else []
 half=n//2
 rng=np.random.default_rng(909)
 bs=y[rng.integers(0,n,size=(5000,n))].mean(axis=1)
 out=dict(dates=n,games=len(agg),draws=int(R.draw.nunique()),tickets=len(R),
  hit_rate=float(daily.hit.mean()),roi=effect,ci95=[float(np.quantile(bs,.025)),float(np.quantile(bs,.975))],
  t_game=tg,t_date=td,ex_top=ex,
  first_half_roi=float(y[:half].mean()) if half else None,second_half_roi=float(y[half:].mean()),
  lodo_min=min(lodo) if lodo else None,lodo_max=max(lodo) if lodo else None,
  draw_p05=float(draws.quantile(.05)),draw_p95=float(draws.quantile(.95)),
  draw_min=float(draws.min()),draw_max=float(draws.max()),positive_draws=float((draws>0).mean()),
  mean_ask=float(R.mean_ask.mean()),median_posted_mult=float(R.mult.median()),min_posted_mult=float(R.mult.min()),
  share_099_legs=float(R.n099.sum()/(3*len(R))),
  first_date=str(daily.date.min()),last_date=str(daily.date.max()))
 if log:
  ps=[pg,pd_]
  LEDGER.append(dict(version='AFL-10',track='T3',shard=SHARD,family='3leg',hypothesis=label,kind='strategy',
   effect=effect,level_effect=effect,t_game=tg,t_date=td,p_game=pg,p_date=pd_,
   p_conservative=max(ps) if all(p is not None for p in ps) else None,n=n,games=len(agg),dates=n,
   shadow=False,forward=True,primary=primary,ev_ex_top_payout=ex,hit_rate=out['hit_rate'],
   mean_ask=out['mean_ask'],lodo_min=out['lodo_min'],lodo_max=out['lodo_max']))
 out['daily']=[dict(date=str(r.date),pay=float(r.pay),hit=float(r.hit)) for r in daily.itertuples()]
 return out


def watch_forward(D):
 base=data('favorites.parquet');mask=pd.Series(False,index=D.index)
 for sp in D.sport.unique():
  ds=sorted(base.loc[base.sport==sp,'game_date'].unique())
  initial=max(5,int(math.ceil(len(ds)*.25)))
  if initial<len(ds):mask|=(D.sport==sp)&(D.game_date>=ds[initial])
 return mask

def watch(s):
 D=data('favorites.parquet').copy()
 if s==20:
  lab='NHL Spread NO 0.85-0.90'
  W=D[(D.sport=='NHL')&(D.family=='Spread')&(D.side=='no')]
 else:
  lab='NFL Passing YES 0.85-0.90'
  W=D[(D.sport=='NFL')&(D.family=='Passing')&(D.side=='yes')]
 W=W[(W.ask>=.85-1e-9)&(W.ask<.90-1e-9)].copy()
 L=W[W.bid_ask_spread<=.020001].copy()
 Fw=L[watch_forward(L)].copy()
 out={}
 def add(k,X,e='taker',forward=True,primary=False):
  out[k]=bet(X,'T3',lab,lab+'|'+k,execution=e,forward=forward,primary=primary)
 add('forward',Fw,primary=True)
 add('full_descriptive',L,forward=False)
 add('forward|spread<=0.01',Fw[Fw.bid_ask_spread<=.010001])
 add('forward|spread 0.01-0.02',Fw[(Fw.bid_ask_spread>.010001)])
 add('forward|ask 0.85-0.875',Fw[Fw.ask<.875])
 add('forward|ask 0.875-0.90',Fw[Fw.ask>=.875])
 add('forward|near<=90m',Fw[Fw.minutes_to_tip<=90])
 add('forward|early>90m',Fw[Fw.minutes_to_tip>90])
 one=Fw.sort_values(['ask','row_id'],ascending=[False,True]).drop_duplicates('game_key')
 add('forward|one highest-ask leg per game',one)
 for e in ['mid_maker','bid_maker','mid_zero','bid_zero']:add('forward|'+e,Fw,e=e)
 # Residual-model veto on the same forward legs.
 P=canonical('POOLED')
 key=P.set_index('row_id')
 Q=Fw[Fw.row_id.isin(key.index)].copy()
 Q['risk']=Q.row_id.map(key.risk)
 add('forward|model-covered',Q)
 add('forward|veto predicted excess bust>0',Q[Q.risk<=0])
 # Closing-spread benchmark is diagnostic only.
 if s==20:
  add('forward|closing benchmark |spread|<1.5',Fw[Fw.abs_closing_spread<1.5])
  add('forward|closing benchmark |spread|>=1.5',Fw[Fw.abs_closing_spread>=1.5])
 else:
  add('forward|closing benchmark |spread|<7.5',Fw[Fw.abs_closing_spread<7.5])
  add('forward|closing benchmark |spread|>=7.5',Fw[Fw.abs_closing_spread>=7.5])
 return dict(watchlist=lab,results=out)

def fades(s):
 out={}
 if s==22:
  P=canonical('POOLED')
  configs=[('POOLED',PRIMARY,P)]
 else:
  cfg=[('ask','logistic',.02),('mid','ridge',.02),('mid','gbdt',.02)]
  P,_=walk('NBA',cfg,'pregame')
  configs=[]
  for c in cfg:
   X=P.copy();X['risk']=X[name(c)]-(1-X.mid_prob)
   configs.append(('NBA',c,X))
 for sp,c,P in configs:
  N=P[(P.sport=='NBA')&(P.family=='Spread')&(P.ask>=.85-1e-9)&(P.bid_ask_spread<=.020001)].copy().reset_index(drop=True)
  N=N[N.opp_ask.notna()&(N.opp_ask>0)].copy().reset_index(drop=True)
  base=f'{sp}|{name(c)}'
  if s==22:
   out[base+'|all liquid NBA Spread fades']=bet(N[N.opp_ask<=.10+1e-9],'T3','NBA Spread fade',base+'|all liquid NBA Spread fades',fade=True)
  for frac in [.10,.20]:
   fl=flag(N,frac).to_numpy(bool)
   T=N[fl]
   E=T[T.opp_ask<=.10+1e-9].copy()
   lab=f'{base}|top{int(frac*100)}|opp<=0.10'
   out[lab]=bet(E,'T3','NBA Spread fade',lab,fade=True,primary=(s==22 and frac==.10))
   if s==22:
    out[lab+'|direct only']=bet(E[E.opp_kind=='direct_opposite_ask'],'T3','NBA Spread fade',lab+'|direct only',fade=True)
    one=E.sort_values(['risk','row_id'],ascending=[False,True]).drop_duplicates('game_key')
    out[lab+'|one per game']=bet(one,'T3','NBA Spread fade',lab+'|one per game',fade=True)
    for e in ['mid_maker','bid_maker']:
     out[lab+'|'+e]=bet(E,'T3','NBA Spread fade',lab+'|'+e,execution=e,fade=True)
    for side in ['yes','no']:
     out[lab+'|favorite '+side]=bet(E[E.side==side],'T3','NBA Spread fade',lab+'|favorite '+side,fade=True)
  if s==22:
   # Absolute positive expected-value rule using the model's opposite probability.
   p=N[name(c)].to_numpy(float);o=N.opp_ask.to_numpy(float)
   E=N[(o<=.10+1e-9)&(p>o+.07*o*(1-o))]
   lab=base+'|positive model EV|opp<=0.10'
   out[lab]=bet(E,'T3','NBA Spread fade',lab,fade=True)
 return dict(results=out)

def combos(s):
 P=canonical('POOLED')
 # Pooled model is trained only on liquid legs. For the unrestricted baseline,
 # use the same out-of-sample dates and all AFL-9 confirmed-pregame favorites.
 dates=set(P.game_date)
 P['veto10']=flag(P,.10).to_numpy(bool)
 P['veto20']=flag(P,.20).to_numpy(bool)
 if s==24:
  D=data('favorites.parquet')
  D=D[(D.sport!='NCAAB')&(D.ask>=.80)&D.game_date.isin(dates)].copy()
  variant='unrestricted_baseline'
 else:
  D=P[P.sport!='NCAAB'].copy()
  variant={25:'liquid_unfiltered',26:'liquid_veto_top10',27:'liquid_veto_top20'}[s]
  if s==26:D=D[~D.veto10].copy()
  if s==27:D=D[~D.veto20].copy()
  assert (D.bid_ask_spread<=.020001).all()
 C=curves();rows=[];skipped=[]
 for date,S in D.groupby('game_date',sort=True):
  if date not in C:
   skipped.append(str(date));continue
  S=S.sort_values('row_id').reset_index(drop=True)
  asks=S.ask.to_numpy(float);games=S.game_key.astype(str).tolist()
  players=[p if isinstance(p,str) else None for p in S.player_key]
  hits=S.hit.to_numpy(int)
  # Optimize selection: retain only the highest-ask candidates plus enough
  # lower-priced candidates to satisfy the multiplier. Use all rows for fidelity.
  made=0
  for draw in range(200):
   seed=int(hashlib.sha256(f'AFL10|{date}|{draw}'.encode()).hexdigest()[:16],16)
   rr=np.random.default_rng(seed).random(len(S))
   order=np.lexsort((rr,-asks)).tolist()
   ch=select_ticket(order,games,players,asks)
   if ch is None:continue
   assert len(set(games[i] for i in ch))==3
   pp=[players[i] for i in ch if players[i] is not None];assert len(pp)==len(set(pp))
   mult=1/float(np.prod(asks[ch]));assert mult>=1.10-1e-9
   won=int(all(hits[i]==1 for i in ch))
   ratio_=float(C[date](np.array([mult]),'empirical')[0])
   rows.append(dict(date=str(date),draw=draw,games=tuple(games[i] for i in ch),won=won,mult=mult,
      mean_ask=float(np.mean(asks[ch])),n099=int(np.sum(asks[ch]>=.99-1e-9)),
      pay=won*mult*ratio_,pay_cross=won*mult*.983,pay_posted=won*mult,
      pay_iso=won*mult*float(C[date](np.array([mult]),'isotonic')[0])))
   made+=1
  if not made:skipped.append(str(date))
 R=pd.DataFrame(rows)
 out={'variant':variant,'skipped_dates':skipped}
 if not len(R):return out
 for col,nm in [('pay','walkforward_rfq'),('pay_cross','cross_game_0.983'),('pay_posted','posted'),('pay_iso','isotonic_rfq')]:
  out[nm]=ticket_summary(R,col,f'{variant}|{nm}',primary=col=='pay' and s in (25,26))
 return out

def timing_summary(D):
 if not len(D):return dict(n=0)
 q=lambda x:{str(k):float(v) for k,v in pd.Series(x).quantile([.1,.25,.5,.75,.9]).items()}
 return dict(n=len(D),games=int(D.game_key.nunique()),dates=int(D.game_date.nunique()),
  kalshi_minutes_to_tip=q(D.minutes_to_tip),sportsbook_minus_kalshi_minutes=q(D.delta_min),
  sportsbook_before_or_at_kalshi=int((D.delta_min<=1e-9).sum()),
  sportsbook_after_kalshi=int((D.delta_min>1e-9).sum()),
  within_30_minutes=int((D.delta_min.abs()<=30).sum()),
  median_books=float(D.n_books.median()),
  by_sport_family={f'{a}|{b}':int(n) for (a,b),n in D.groupby(['sport','family']).size().items()},
  settlement_sources={str(k):int(v) for k,v in D.settlement_source.value_counts().items()})

def track4(s):
 D=data('crossbook.parquet').copy()
 plan={28:('event_close','POOLED'),29:('event_close','NBA'),30:('event_close','NHL'),31:('event_close','NFL'),
       32:('event_close','NCAAB'),33:('event_available_pregame','POOLED'),
       34:('snapshot_available_pregame','POOLED'),35:('snapshot_last_pregame','POOLED')}
 bench,sp=plan[s]
 D=scope(D[D.benchmark==bench],sp).copy()
 assert (D.bid_ask_spread<=.020001).all()
 assert D.ask.between(.05-1e-9,.95+1e-9).all()
 qt=pd.to_datetime(D.quote_ts,utc=True,format='mixed');sb=pd.to_datetime(D.sb_ts,utc=True,format='mixed');cm=pd.to_datetime(D.commence,utc=True,format='mixed')
 assert (qt<cm).all() and (sb<cm).all()
 if 'available' in bench:assert (sb<=qt).all()
 P=D[D.horizon=='primary'].copy()
 F=forward_only(P)
 out=dict(benchmark=bench,scope=sp,timing_all=timing_summary(P),timing_forward=timing_summary(F),results={},prediction={})
 if not len(F):return out

 def run(X,label,execs=('taker','mid_maker','mid_zero'),primary=False):
  for th in [.02,.03,.04,.05]:
   T=X[X.dislocation>=th-1e-9].copy()
   for e in execs:
    k=f'{label}|gap>={th:.2f}|{e}'
    out['results'][k]=bet(T,'T4',bench,f'{sp}|{bench}|{k}',execution=e,forward=True,
      primary=primary and e=='taker')

 run(F,'all',primary=True)
 run(F[F.minutes_to_tip<=90],'near_tipoff_<=90m')
 run(F[(F.minutes_to_tip>90)&(F.minutes_to_tip<=180)],'middle_90-180m')
 run(F[F.minutes_to_tip>180],'early_>180m')
 run(F[F.delta_min.abs()<=30],'contemporaneous_abs30m')
 run(F[F.delta_min<=0],'sportsbook_available_at_kalshi')
 run(F[F.delta_min>0],'sportsbook_after_kalshi')
 for fa in ['ML','Spread','Total']:
  run(F[F.family==fa],f'family={fa}',execs=('taker','mid_maker'))
 run(F[F.n_books>=3],'consensus>=3books',execs=('taker','mid_maker'))
 run(F[F.settlement_source=='kalshi_settlement'],'direct_kalshi_settlements',execs=('taker',))

 # One contract per game: largest observed dislocation, chosen without outcomes.
 one=F.sort_values(['dislocation','leg_key'],ascending=[False,True]).drop_duplicates('game_key')
 run(one,'one_largest_gap_per_game',execs=('taker','mid_maker'))

 # Walk-forward threshold selection using only earlier dates.
 dates=sorted(P.game_date.unique())
 forward_dates=sorted(F.game_date.unique())
 if forward_dates:
  for e in ['taker','mid_maker']:
   selected=[];choices=[]
   col,fee=EXEC[e]
   for block in np.array_split(np.array(forward_dates),4):
    if not len(block):continue
    tr=P[P.game_date<block[0]];te=F[F.game_date.isin(block)]
    assert not(set(tr.game_key)&set(te.game_key))
    best=None
    for th in [.02,.03,.04,.05]:
     z=tr[tr.dislocation>=th-1e-9]
     if len(z)<30 or z.game_key.nunique()<10:continue
     p=z[col].to_numpy(float);r=ratio(z.hit.to_numpy(float),p+fee*p*(1-p))
     if r>0 and (best is None or r>best[1]):best=(th,r)
    choices.append(dict(start=str(block[0]),threshold=None if best is None else best[0],train_max=str(tr.game_date.max()) if len(tr) else None))
    if best is not None:selected.append(te[te.dislocation>=best[0]-1e-9])
   Q=pd.concat(selected,ignore_index=True) if selected else F.iloc[:0]
   k=f'walkforward_selected_threshold|{e}'
   out['results'][k]=bet(Q,'T4',bench,f'{sp}|{bench}|{k}',execution=e,forward=True)
   out.setdefault('threshold_choices',{})[e]=choices

 # Additional early and near snapshots, deduplicated within each timing group.
 A=D.copy()
 for label,mask in [
   ('all_snapshots|near_tipoff_<=90m',A.minutes_to_tip<=90),
   ('all_snapshots|early_>180m',A.minutes_to_tip>180)]:
  X=A[mask].copy()
  X['_dist']=(X.minutes_to_tip-(30 if 'near' in label else 360)).abs()
  X=X.sort_values(['_dist','quote_ts']).drop_duplicates('leg_key')
  X=forward_only(X)
  out.setdefault('alternate_timing',{})[label]=timing_summary(X)
  run(X,label,execs=('taker','mid_maker'))

 y=F.hit.to_numpy(float)
 for b in ['ask','mid_prob']:
  imp=(F[b].to_numpy(float)-y)**2-(F.sb_fair.to_numpy(float)-y)**2
  r=meanlog('T4','sportsbook_prediction',f'{sp}|{bench}|sb_fair vs {b}',F,imp,kind='prediction',shadow=sp=='NCAAB')
  out['prediction'][b]=dict(n=len(F),sportsbook_brier=float(np.mean((F.sb_fair-y)**2)),kalshi_brier=float(np.mean((F[b]-y)**2)),
    improvement=float(imp.mean()),t_game=r['t_game'],t_date=r['t_date'])
 if sp=='POOLED' and bench!='event_close':
  for sport in ['NBA','NFL','NHL']:
   run(F[F.sport==sport],f'sport={sport}',execs=('taker','mid_maker'))
 return out

def main():
 global SHARD
 ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=None);args=ap.parse_args()
 SHARD=args.shard if args.shard is not None else int(os.environ['AGENT37_SHARD_INDEX'])
 t=time.time();OUT.mkdir(parents=True,exist_ok=True)
 verification=verify_inputs()
 s=SHARD
 if 0<=s<=11:res=track1(s)
 elif 12<=s<=19:res=track2(s)
 elif 20<=s<=21:res=watch(s)
 elif 22<=s<=23:res=fades(s)
 elif 24<=s<=27:res=combos(s)
 elif 28<=s<=35:res=track4(s)
 else:raise ValueError(s)
 save('result.json',dict(shard=s,version='AFL-10',seconds=time.time()-t,verification=verification,
   folds=FOLDS,results=res,ledger=LEDGER))
 print('done',s,round(time.time()-t,1),'tests',len(LEDGER),flush=True)

if __name__=='__main__':main()
