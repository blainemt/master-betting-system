#!/usr/bin/env python3
"""AFL-9 research/paper only. Hard cutoff 2026-12-26."""
import sys,argparse,json,math,os,time,traceback,warnings,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from scipy import stats
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier,RandomForestClassifier
from sklearn.metrics import roc_auc_score,brier_score_loss
warnings.filterwarnings('ignore')
IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'))
OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'))
MAXD='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
SPORTS=['NBA','NFL','NHL','NCAAF','NCAAB']
MODELS=['logistic','l1_logistic','hgb','rf']
LEDGER=[];SHARD=-1;CACHE={}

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

EDGES=np.array([0,1.1,2,3,5,10,20,50,100,250,np.inf],float)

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

NUM=['ask','ask_logit','is_yes','bid_ask_spread','minutes_to_tip','ask_size','volume','open_interest',
 'n_prior','min_mean10','min_std10','min_min5','min_trend','dnp_rate10','starter_rate10','rest_days','is_b2b',
 'usage_mean10','usage_trend','line_vs_player_mean10','line_z_score','side_cushion','prior_side_rate10','stat_trend',
 'injury_known','injury_questionable','injury_doubtful','injury_out','injury_limited','team_inj_out','team_inj_questionable',
 'abs_closing_spread','closing_total','team_closing_spread','is_favorite','is_underdog','backed_team_spread','is_home',
 'team_score10','team_pace','team_def','team_fouls','opp_def','total_line_vs_close',
 'kalshi_pregame_abs_spread','kalshi_pregame_total','nba_prot_yes']
FAMS=['3PM','AST','Blocks','Goals','ML','NHL Points','Other','PTS','PRA','Passing','REB','Receiving','Rushing','SOG','Spread','Steals','Total']
FEATS=NUM+['fam_'+f for f in FAMS]+['sport_'+s for s in SPORTS]

def load():
 if 'D' in CACHE:return CACHE['D']
 D=pd.read_parquet(find('fullboard_features.parquet'))
 D=D[D.game_date<=MAXD].copy()
 assert (D.game_date<=MAXD).all()
 assert set(D.sport)<=set(CORE)
 assert set(D.price_type)=={'real_kalshi_ask'}
 assert set(D.timing)=={'pregame'}
 assert (D.minutes_to_tip>0).all()
 h=D.history_date.notna()
 assert (D.loc[h,'history_date'].astype(str)<D.loc[h,'game_date'].astype(str)).all()
 assert D.groupby('game_key').game_date.nunique().max()==1
 D=D.sort_values('row_id').reset_index(drop=True)
 D['ask_logit']=np.log(D.ask/(1-D.ask))
 for f in FAMS:D['fam_'+f]=(D.family==f).astype('float32')
 for s in SPORTS:D['sport_'+s]=(D.sport==s).astype('float32')
 D['nba_prot_yes']=D.nba_prot_yes.astype(float)
 CACHE['D']=D
 return D

def scope(D,s):
 if s=='POOLED':return D[D.sport!='NCAAB'].copy()
 if s=='ALL':return D.copy()
 return D[D.sport==s].copy()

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

def logtest(track,family,hyp,effect,inf,dates,games,kind='diagnostic',shadow=False,forward=True,
            level=None,ex_top=None,primary=False,extra=None):
 dates=np.asarray(dates).astype(str)
 if len(dates)==0:
  tg=pg=td=pdate=None;ng=0
 else:
  td,pdate=cluster(effect,inf,dates)
  if isinstance(games[0] if not isinstance(games,pd.Series) else games.iloc[0],(tuple,list,np.ndarray)):
   vals=[];labs=[]
   for v,gs in zip(inf,games):
    for g in gs:vals.append(float(v)/len(gs));labs.append(str(g))
   tg,pg=cluster(effect,vals,labs);ng=len(set(labs))
  else:
   tg,pg=cluster(effect,inf,games);ng=int(pd.Series(games).nunique())
 p=max(pg,pdate) if pg is not None and pdate is not None else None
 row=dict(version='AFL-9',track=track,shard=SHARD,family=family,hypothesis=hyp,kind=kind,
  effect=float(effect) if effect is not None else None,level_effect=level,t_game=tg,t_date=td,
  p_game=pg,p_date=pdate,p_conservative=p,n=int(len(dates)),games=ng,dates=int(len(set(dates))),
  shadow=bool(shadow),forward=bool(forward),primary=bool(primary),ev_ex_top_payout=ex_top)
 if extra:row.update(extra)
 LEDGER.append(row)
 return row

def meanlog(track,family,hyp,D,y,**kw):
 y=np.asarray(y,float);ok=np.isfinite(y)
 d=D.loc[ok];y=y[ok]
 if not len(y):
  return logtest(track,family,hyp,None,[],[],[],**kw)
 m=float(y.mean())
 return logtest(track,family,hyp,m,(y-m)/len(y),d.game_date.to_numpy(),d.game_key.astype(str).to_numpy(),**kw)

def is_shadow(D):
 return bool(len(D) and (D.sport=='NCAAB').any())

def roi(pay,cost):
 return float(np.sum(pay)/np.sum(cost)-1) if len(pay) and np.sum(cost)>0 else None

def bet(D,track,family,label,fade=False,forward=True,primary=False,log=True):
 if len(D)==0:
  if log:logtest(track,family,label,None,[],[],[],kind='strategy',forward=forward,primary=primary)
  return dict(n=0)
 price=D.opp_ask.to_numpy(float) if fade else D.ask.to_numpy(float)
 hit=D.opp_hit.to_numpy(float) if fade else D.hit.to_numpy(float)
 cost=price+.07*price*(1-price)
 pay=hit.copy()
 r=roi(pay,cost);n=len(D)
 inf=(pay-(1+r)*cost)/cost.sum()
 dates=D.game_date.astype(str).to_numpy();games=D.game_key.astype(str).to_numpy()
 ud=sorted(set(dates));half=len(ud)//2
 first=np.isin(dates,ud[:half]);second=~first
 top=int(np.argmax(pay/cost))
 keep=np.ones(n,bool);keep[top]=False
 ex=roi(pay[keep],cost[keep])
 # Also remove the single largest absolute dollar payout per contract; identical for binary legs
 # when ranked by return on cost.
 agg=pd.DataFrame({'d':dates,'p':pay,'c':cost}).groupby('d').sum()
 lodo=[]
 if len(ud)>1:
  lodo=((agg.p.sum()-agg.p)/(agg.c.sum()-agg.c)-1).tolist()
 tg,pg=cluster(r,inf,games);td,pdt=cluster(r,inf,dates)
 out=dict(n=n,games=int(len(set(games))),dates=len(ud),first_date=ud[0],last_date=ud[-1],
  hit_rate=float(hit.mean()),mean_ask=float(price.mean()),edge_pp=float(100*(hit-price).mean()),
  roi=r,profit=float((pay-cost).sum()),cost=float(cost.sum()),mean_fee=float((cost-price).mean()),
  t_game=tg,t_date=td,ex_top=ex,
  first_half_roi=roi(pay[first],cost[first]),second_half_roi=roi(pay[second],cost[second]),
  first_half_hit=float(hit[first].mean()) if first.any() else None,
  second_half_hit=float(hit[second].mean()) if second.any() else None,
  lodo_min=float(min(lodo)) if lodo else None,lodo_max=float(max(lodo)) if lodo else None,
  bid_ask_spread_mean=float(D.bid_ask_spread.mean()) if D.bid_ask_spread.notna().any() else None,
  bid_ask_spread_median=float(D.bid_ask_spread.median()) if D.bid_ask_spread.notna().any() else None)
 if fade:
  out.update(favorite_mean_ask=float(D.ask.mean()),vig_mean=float(D.roundtrip_vig.mean()),
   vig_median=float(D.roundtrip_vig.median()),
   gross_roi=float(pay.sum()/price.sum()-1),
   direct_opposite_share=float((D.opp_kind=='direct_opposite_ask').mean()))
 if log:
  logtest(track,family,label,r,inf,dates,games,kind='strategy',shadow=is_shadow(D),forward=forward,
   level=r,ex_top=ex,primary=primary,extra=dict(hit_rate=out['hit_rate'],mean_ask=out['mean_ask'],
   lodo_min=out['lodo_min'],lodo_max=out['lodo_max']))
 return out

def fit(train,kind,seed=37):
 X=train[FEATS].replace([np.inf,-np.inf],np.nan).astype(float)
 cols=[c for c in FEATS if X[c].notna().any() and X[c].nunique(dropna=True)>1]
 X=X[cols]
 y=train.bust.to_numpy(int)
 if kind=='logistic':
  m=make_pipeline(SimpleImputer(strategy='median',add_indicator=True),StandardScaler(),
                  LogisticRegression(C=.2,max_iter=300,solver='lbfgs',random_state=seed))
 elif kind=='l1_logistic':
  m=make_pipeline(SimpleImputer(strategy='median',add_indicator=True),StandardScaler(),
                  LogisticRegression(C=.03,l1_ratio=1.0,max_iter=300,solver='liblinear',random_state=seed))
 elif kind=='hgb':
  m=HistGradientBoostingClassifier(max_iter=100,learning_rate=.06,max_leaf_nodes=15,min_samples_leaf=60,
                                  l2_regularization=5,early_stopping=False,random_state=seed)
 elif kind=='rf':
  m=make_pipeline(SimpleImputer(strategy='median',add_indicator=True),
    RandomForestClassifier(n_estimators=80,max_depth=10,min_samples_leaf=40,max_features=.5,n_jobs=2,random_state=seed))
 else:raise ValueError(kind)
 m.fit(X,y)
 return m,cols

def predict(model,D):
 m,cols=model
 X=D[cols].replace([np.inf,-np.inf],np.nan).astype(float)
 return m.predict_proba(X)[:,1]

def importance(model,test,kind):
 m,cols=model
 if kind in ('logistic','l1_logistic'):
  imp=m.steps[0][1]
  names=list(imp.get_feature_names_out(cols))
  coef=m.steps[-1][1].coef_[0]
  out={c:0. for c in cols}
  for n,v in zip(names,coef):
   base=n.replace('missingindicator_','')
   if n==base:out[base]+=float(v)
  return {k:dict(value=v,type='standardized_log_odds_coefficient') for k,v in out.items()}
 if kind=='rf':
  imp=m.steps[0][1];names=list(imp.get_feature_names_out(cols))
  out={c:0. for c in cols}
  for n,v in zip(names,m.steps[-1][1].feature_importances_):
   out[n.replace('missingindicator_','')]+=float(v)
  return {k:dict(value=v,type='rf_impurity') for k,v in out.items()}
 rng=np.random.default_rng(91)
 T=test.iloc[rng.choice(len(test),min(len(test),2500),replace=False)]
 X=T[cols].replace([np.inf,-np.inf],np.nan).astype(float).copy()
 y=T.bust.to_numpy(int)
 base=float(np.mean((m.predict_proba(X)[:,1]-y)**2))
 out={}
 for c in cols:
  old=X[c].to_numpy().copy()
  X[c]=rng.permutation(old)
  loss=float(np.mean((m.predict_proba(X)[:,1]-y)**2))
  X[c]=old
  out[c]=dict(value=loss-base,type='oos_permutation_brier_increase')
 return out

def walk(s,kind,threshold=.80,want_importance=False):
 key=(s,kind,threshold)
 if key in CACHE and not want_importance:return CACHE[key]
 D=scope(load(),s);D=D[D.ask>=threshold].copy()
 dates=np.array(sorted(D.game_date.unique()))
 initial=max(5,int(math.ceil(len(dates)*.25)))
 blocks=np.array_split(dates[initial:],4)
 preds=[];folds=[];imps=[]
 for bi,block in enumerate(blocks):
  if not len(block):continue
  start=str(block[0]);train=D[D.game_date<start];test=D[D.game_date.isin(block)].copy()
  assert len(train)>0 and str(train.game_date.max())<str(test.game_date.min())
  overlap=set(train.game_key)&set(test.game_key);assert not overlap
  cap=30000
  if len(train)>cap:train=train.sample(cap,random_state=370+bi)
  model=fit(train,kind)
  test['p_bust']=predict(model,test)
  test['fold']=bi
  preds.append(test)
  folds.append(dict(fold=bi,train_rows=len(train),test_rows=len(test),train_max=str(train.game_date.max()),
                    test_min=str(test.game_date.min()),test_max=str(test.game_date.max()),game_overlap=len(overlap)))
  if want_importance and (kind!='hgb' or bi==len(blocks)-1):
   imps.append(importance(model,test,kind))
 P=pd.concat(preds).sort_values('row_id').reset_index(drop=True)
 assert P.row_id.is_unique
 P['risk']=P.p_bust-(1-P.ask)
 res=(P,folds,imps)
 CACHE[key]=res
 return res

def flags(P,score='risk'):
 P=P.copy()
 # Rank within each sport and date using predictions only.
 P=P.sort_values(['sport','game_date',score,'row_id'],ascending=[True,True,False,True],kind='stable')
 rank=P.groupby(['sport','game_date'],sort=False).cumcount()
 size=P.groupby(['sport','game_date'],sort=False).row_id.transform('size')
 P['top10']=rank<np.ceil(size*.10)
 P['top20']=rank<np.ceil(size*.20)
 return P.sort_values('row_id').reset_index(drop=True)

def quality(P):
 y=P.bust.to_numpy(int);p=P.p_bust.to_numpy(float);base=1-P.ask.to_numpy(float)
 auc=lambda z:float(roc_auc_score(y,z)) if len(np.unique(y))>1 else None
 return dict(n=len(P),games=int(P.game_key.nunique()),dates=int(P.game_date.nunique()),
  bust_rate=float(y.mean()),mean_predicted_bust=float(p.mean()),mean_implied_bust=float(base.mean()),
  auc=auc(p),market_auc=auc(base),brier=float(np.mean((p-y)**2)),market_brier=float(np.mean((base-y)**2)),
  brier_improvement=float(np.mean((base-y)**2)-np.mean((p-y)**2)))

def lift(P,mask):
 T=P[mask]
 if not len(T):return dict(n=0)
 return dict(n=len(T),bust_rate=float(T.bust.mean()),implied_bust=float((1-T.ask).mean()),
  predicted_bust=float(T.p_bust.mean()),lift_pp=float(100*(T.bust-(1-T.ask)).mean()),
  lift_ratio=float(T.bust.mean()/(1-T.ask).mean()))

def evaluate_model(s,kind,threshold):
 P,folds,imps=walk(s,kind,threshold,want_importance=True)
 out={}
 for ev in ([.80,.85] if threshold==.80 else [.85]):
  E=flags(P[P.ask>=ev].copy())
  label=f'{s}|{kind}|train>={threshold:.2f}|eval>={ev:.2f}'
  q=quality(E);sh=s=='NCAAB'
  y=E.bust.to_numpy(float);p=E.p_bust.to_numpy(float);base=1-E.ask.to_numpy(float)
  meanlog('T1','model_brier',label+'|Brier improvement vs Kalshi',E,(base-y)**2-(p-y)**2,shadow=sh)
  for name,col in [('top10','top10'),('top20','top20')]:
   q[name]=lift(E,E[col])
   T=E[E[col]]
   meanlog('T1','model_lift',label+'|'+name+' excess bust',T,T.bust-(1-T.ask),shadow=sh)
   A=flags(P[P.ask>=ev].copy(),score='p_bust') if name=='top10' and 'abs' not in q else None
   if A is not None:q['abs']=A
  A=q.pop('abs',None)
  if A is not None:
   q['absolute_probability_top10']=lift(A,A.top10)
   q['absolute_probability_top20']=lift(A,A.top20)
   for name,col in [('top10','top10'),('top20','top20')]:
    T=A[A[col]]
    meanlog('T1','model_lift_absolute',label+'|absolute '+name+' excess bust',T,T.bust-(1-T.ask),shadow=sh)
  E['calbin']=pd.cut(E.p_bust,[-.001,.02,.05,.10,.15,.20,.30,.50,1.001])
  q['calibration']=[dict(bin=str(k),n=len(g),predicted=float(g.p_bust.mean()),actual=float(g.bust.mean()),
                         implied=float((1-g.ask).mean())) for k,g in E.groupby('calbin',observed=True)]
  E['askbin']=pd.cut(E.ask,[.7999,.85,.90,.95,1],right=False)
  q['ask_calibration']=[dict(bin=str(k),**quality(g)) for k,g in E.groupby('askbin',observed=True)]
  agg={}
  for im in imps:
   for f,v in im.items():
    agg.setdefault(f,[]).append(v['value'])
  typ=next(iter(imps[0].values()))['type'] if imps and imps[0] else None
  vals={f:float(np.sum(v)/len(imps)) for f,v in agg.items()}
  order=sorted(vals,key=lambda f:abs(vals[f]) if kind in ('logistic','l1_logistic') else vals[f],reverse=True)
  q['importance_type']=typ
  q['feature_importance']={f:vals[f] for f in order}
  q['folds']=folds
  # Direct ROI of retaining legs outside the top decile.
  kept=E[~E.top10]
  q['veto_retained']=bet(kept,'T1','model_veto',label+'|retain outside top10',forward=True)
  out[label]=q
 return out

def canonical():
 if 'canonical' in CACHE:return CACHE['canonical']
 # Prespecified downstream model: pooled non-shadow HGB trained at ask >= .80.
 P,_,_=walk('POOLED','hgb',.80)
 P=flags(P)
 CACHE['canonical']=P
 return P

def forward_mask(D):
 base=load();mask=pd.Series(False,index=D.index)
 for sp,d in base.groupby('sport'):
  ds=sorted(d.game_date.unique());initial=max(5,int(math.ceil(len(ds)*.25)))
  if initial<len(ds):mask|=(D.sport==sp)&(D.game_date>=ds[initial])
 return mask

def fade_groups(D):
 groups={'ALL non-shadow':D[D.sport!='NCAAB']}
 for sp in SPORTS:groups[sp]=D[D.sport==sp]
 for (sp,fa),d in D.groupby(['sport','family']):
  groups[f'{sp} {fa}']=d
 return groups

def side_subsets(D):
 return [('mixed',D),('fade YES',D[D.side=='yes']),('fade NO',D[D.side=='no'])]

def coverage(D):
 rows={}
 def one(d):
  m=d.opp_ask.notna()
  return dict(n=len(d),matched=int(m.sum()),coverage=float(m.mean()) if len(d) else None,
   direct=int((d.opp_kind=='direct_opposite_ask').sum()),
   candle_orderbook=int((d.opp_kind=='kalshi_candle_orderbook').sum()),
   bid_ask_mean=float(d.bid_ask_spread.mean()) if d.bid_ask_spread.notna().any() else None,
   bid_ask_median=float(d.bid_ask_spread.median()) if d.bid_ask_spread.notna().any() else None,
   vig_mean=float(d.loc[m,'roundtrip_vig'].mean()) if m.any() else None,
   vig_median=float(d.loc[m,'roundtrip_vig'].median()) if m.any() else None,
   vig_p90=float(d.loc[m,'roundtrip_vig'].quantile(.9)) if m.any() else None)
 rows['ALL']=one(D)
 for col in ['source','sport','opp_kind']:
  for k,d in D.groupby(col):rows[f'{col}:{k}']=one(d)
 return rows

def track2(s):
 D=load();D=D[(D.ask>=.85)&(D.ask<=.99)].copy()
 G=fade_groups(D)
 main=['ALL non-shadow','NBA','NFL','NHL','NCAAF','NCAAB','NCAAF Total','NBA Spread','NBA PTS']
 others=sorted(k for k in G if k not in main)
 out={'results':{}}
 if s<=19:
  # Six raw shards partition all groups.
  alloc={14:['ALL non-shadow','NBA Spread','NBA PTS'],15:['NBA','NCAAF Total'],16:['NFL','NHL'],17:['NCAAF'],18:['NCAAB'],19:[]}
  alloc[19]=others[:len(others)//2]
  alloc[16]+=others[len(others)//2:]
  if s==14:out['coverage']=coverage(D)
  fw=forward_mask(D)
  for name in alloc[s]:
   if name not in G:continue
   d=G[name]
   for fav,opp in [(.85,.15),(.90,.10),(.95,.05)]:
    for mode in ['favorite','opposite']:
     z=d[(d.ask>=fav-1e-9)&d.opp_ask.notna()]
     if mode=='opposite':z=z[z.opp_ask<=opp+1e-9]
     for side,x in side_subsets(z):
      for period in ['forward','full']:
       xx=x[fw.loc[x.index]] if period=='forward' else x
       label=f'{name}|{mode}|fav>={fav:.2f}'+(f'|opp<={opp:.2f}' if mode=='opposite' else '')+f'|{side}|{period}'
       # Full-period tests only for principal groups to limit redundant testing.
       if period=='full' and name not in main:continue
       out['results'][label]=bet(xx,'T2','raw_fade',label,fade=True,forward=period=='forward',
          primary=(name in main and period=='forward' and mode=='opposite'))
  return out

 if s==23:
  P,_,_=walk('NCAAB','hgb',.80);P=flags(P)
  names=['NCAAB']
 else:
  P=canonical()
  names={20:['ALL non-shadow'],21:['NBA','NHL','NBA Spread','NBA PTS'],22:['NFL','NCAAF','NCAAF Total']}[s]
 P=P[(P.ask>=.85)&(P.ask<=.99)].copy()
 # Re-rank within the >=.85 universe, using only model predictions.
 P=flags(P)
 G=fade_groups(P)
 for name in names:
  if name not in G:continue
  d=G[name]
  for target in ['top10','top20']:
   z=d[d[target]]
   cov=coverage(z)['ALL']
   out.setdefault('target_coverage',{})[f'{name}|{target}']=cov
   for side,x in side_subsets(z[z.opp_ask.notna()]):
    label=f'{name}|model {target}|{side}'
    out['results'][label]=bet(x,'T2','model_fade',label,fade=True,primary=True)
    if side=='mixed':
     for sub,xx in [
       ('direct only',x[x.opp_kind=='direct_opposite_ask']),
       ('tight spread <=0.02',x[x.roundtrip_vig<=.020001]),
       ('opposite ask <=0.10',x[x.opp_ask<=.100001])]:
      lab=label+'|'+sub
      out['results'][lab]=bet(xx,'T2','model_fade_sensitivity',lab,fade=True)
 return out

def curves():
 if 'curves' in CACHE:return CACHE['curves']
 A=pd.read_parquet(find('rfq_fills.parquet'))
 assert (A.date.astype(str)<=MAXD).all()
 out={}
 for d in sorted(load().game_date.unique()):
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
  LEDGER.append(dict(version='AFL-9',track='T3',shard=SHARD,family='3leg',hypothesis=label,kind='strategy',
   effect=effect,level_effect=effect,t_game=tg,t_date=td,p_game=pg,p_date=pd_,
   p_conservative=max(ps) if all(p is not None for p in ps) else None,n=n,games=len(agg),dates=n,
   shadow=False,forward=True,primary=primary,ev_ex_top_payout=ex,hit_rate=out['hit_rate'],
   mean_ask=out['mean_ask'],lodo_min=out['lodo_min'],lodo_max=out['lodo_max']))
 out['daily']=[dict(date=str(r.date),pay=float(r.pay),hit=float(r.hit)) for r in daily.itertuples()]
 return out

def track3(s):
 P=canonical()
 D=P[(P.sport!='NCAAB')&(P.ask>=.80)].copy()
 variant={24:'a_unfiltered',25:'b_afl7_filtered',26:'c_filtered_plus_veto',27:'c_unfiltered_plus_veto',
          28:'b_filtered_no_099',29:'c_filtered_plus_quintile_veto'}[s]
 if variant.startswith('b') or variant.startswith('c_filtered'):
  D=D[(D.ask>=.85)&(~D.nba_prot_yes.astype(bool))&(~D.nba_pts_yes.astype(bool))].copy()
 if variant in ('c_filtered_plus_veto','c_unfiltered_plus_veto'):D=D[~D.top10].copy()
 if variant=='c_filtered_plus_quintile_veto':D=D[~D.top20].copy()
 if variant=='b_filtered_no_099':D=D[D.ask<.99].copy()
 C=curves();rows=[];skipped=[]
 for date,S in D.groupby('game_date',sort=True):
  if date not in C:continue
  S=S.sort_values('row_id').reset_index(drop=True)
  asks=S.ask.to_numpy(float);games=S.game_key.astype(str).tolist()
  players=[p if isinstance(p,str) else None for p in S.player_key]
  hits=S.hit.to_numpy(int)
  # Cache repeated selections to speed up 200 draws.
  memo={};made=0
  for draw in range(200):
   seed=int(hashlib.sha256(f'AFL9|{date}|{draw}'.encode()).hexdigest()[:16],16)
   rr=np.random.default_rng(seed).random(len(S))
   order=np.lexsort((rr,-asks)).tolist()
   ch=select_ticket(order,games,players,asks)
   if ch is None:continue
   assert len(set(games[i] for i in ch))==3
   pp=[players[i] for i in ch if players[i] is not None];assert len(pp)==len(set(pp))
   mult=1/float(np.prod(asks[ch]));assert mult>=1.10-1e-9
   won=int(all(hits[i]==1 for i in ch))
   ratio=float(C[date](np.array([mult]),'empirical')[0])
   rows.append(dict(date=str(date),draw=draw,games=tuple(games[i] for i in ch),won=won,mult=mult,
      mean_ask=float(np.mean(asks[ch])),n099=int(np.sum(asks[ch]>=.99-1e-9)),
      pay=won*mult*ratio,pay_cross=won*mult*.983,pay_posted=won*mult,
      pay_iso=won*mult*float(C[date](np.array([mult]),'isotonic')[0])))
   made+=1
  if not made:skipped.append(str(date))
 R=pd.DataFrame(rows)
 out={'variant':variant,'skipped_dates':skipped}
 if not len(R):return out
 primary=s in (24,25,26)
 for col,name in [('pay','walkforward_rfq'),('pay_cross','cross_game_0.983'),('pay_posted','posted'),('pay_iso','isotonic_rfq')]:
  out[name]=ticket_summary(R,col,f'{variant}|{name}',primary=primary and col=='pay')
 return out

def track4(s):
 D=load()
 sp,fa=[('NHL','Spread'),('NFL','Passing'),('NBA','3PM')][(s-30)//2]
 W=D[(D.sport==sp)&(D.family==fa)&(D.ask>=.85)].copy()
 name=f'{sp} {fa}'
 out={'watchlist':name,'results':{}}
 def add(label,x,forward=False):
  lab=f'{name}|{label}'
  out['results'][lab]=bet(x,'T4','watchlist',lab,forward=forward,primary=(label in ('forward','full')))
 if (s-30)%2==0:
  add('full',W)
  fw=W[forward_mask(W)]
  add('forward',fw,True)
  for side in ['yes','no']:
   add(f'side={side}',W[W.side==side])
   add(f'forward|side={side}',fw[fw.side==side],True)
  for lo,hi,b in [(.85,.90,'0.85-0.90'),(.90,.95,'0.90-0.95'),(.95,1.01,'0.95+')]:
   z=W[(W.ask>=lo)&(W.ask<hi)]
   add(f'ask={b}',z)
   for side in ['yes','no']:add(f'ask={b}|side={side}',z[z.side==side])
 else:
  ds=sorted(W.game_date.unique());half=len(ds)//2
  add('first half',W[W.game_date.isin(ds[:half])])
  add('second half',W[W.game_date.isin(ds[half:])])
  spread=W.bid_ask_spread
  for label,m in [
   ('spread<=0.01',spread<=.010001),
   ('spread 0.01-0.02',(spread>.010001)&(spread<=.020001)),
   ('spread 0.02-0.05',(spread>.020001)&(spread<=.050001)),
   ('spread>0.05',spread>.050001),
   ('spread missing',spread.isna())]:
   add(label,W[m])
  for col in ['ask_size','volume','open_interest']:
   z=W[W[col].notna()]
   if len(z):
    med=float(z[col].median())
    add(f'{col} <= median {med:g}',z[z[col]<=med])
    add(f'{col} > median {med:g}',z[z[col]>med])
  for source,z in W.groupby('source'):add('source='+str(source),z)
  add('matched opposite fade',W[W.opp_ask.notna()]) if False else None
  z=W[W.opp_ask.notna()]
  out['results'][name+'|fade opposite']=bet(z,'T4','watchlist_fade',name+'|fade opposite',fade=True,forward=False)
  out['liquidity']=dict(n=len(W),spread_coverage=int(spread.notna().sum()),
    spread_mean=float(spread.mean()),spread_median=float(spread.median()),
    spread_p90=float(spread.quantile(.9)),ask_size_coverage=int(W.ask_size.notna().sum()),
    ask_size_median=float(W.ask_size.median()) if W.ask_size.notna().any() else None,
    volume_coverage=int(W.volume.notna().sum()),volume_median=float(W.volume.median()) if W.volume.notna().any() else None,
    opposite_coverage=int(W.opp_ask.notna().sum()))
  daily=[]
  for d in ds:
   z=W[W.game_date==d]
   daily.append(dict(date=str(d),n=len(z),hit_rate=float(z.hit.mean()),
     roi=bet(z,'T4','', '',log=False)['roi'],
     lodo_roi=bet(W[W.game_date!=d],'T4','','',log=False).get('roi')))
  out['daily']=daily
 return out

def track1_tasks():
 tasks=[]
 # 24 models at >=.80, plus 12 separately trained >=.85 logistic and HGB models.
 for s in SPORTS+['POOLED']:
  for k in MODELS:tasks.append((s,k,.80))
 for s in SPORTS+['POOLED']:
  for k in ['logistic','hgb']:tasks.append((s,k,.85))
 # Balance expensive pooled and tree models across 14 shards.
 weights={'logistic':1,'l1_logistic':2,'hgb':3,'rf':3}
 tasks.sort(key=lambda t:-(weights[t[1]]*(2 if t[0] in ('POOLED','NCAAB') else 1)))
 bins=[[] for _ in range(14)];loads=[0]*14
 for t in tasks:
  i=int(np.argmin(loads));bins[i].append(t)
  loads[i]+=weights[t[1]]*(2 if t[0] in ('POOLED','NCAAB') else 1)
 return bins

def drivers():
 D=load();out={}
 # Descriptive univariate forward diagnostics; thresholds are fixed, not fitted.
 rules={
  'low minutes (<20)':D.min_mean10<20,
  'minutes decline (<-3)':D.min_trend<-3,
  'minutes volatility (>6)':D.min_std10>6,
  'prior missed games (>=0.2)':D.dnp_rate10>=.2,
  'back-to-back':D.is_b2b==1,
  'usage decline':D.usage_trend<0,
  'questionable':D.injury_questionable==1,
  'limited practice':D.injury_limited==1,
  'closing spread >=7.5':D.abs_closing_spread>=7.5,
  'closing spread >=10.5':D.abs_closing_spread>=10.5,
  'favorite team':D.is_favorite==1,
  'underdog team':D.is_underdog==1,
  'wide bid-ask (>0.03)':D.bid_ask_spread>.030001,
  'YES':D.side=='yes','NO':D.side=='no',
  'negative side cushion':D.side_cushion<0}
 fw=forward_mask(D)
 for sp in ['POOLED']+SPORTS:
  base=(D.sport!='NCAAB') if sp=='POOLED' else (D.sport==sp)
  for name,m in rules.items():
   z=D[base&fw&m.fillna(False)]
   if len(z)<20:continue
   r=meanlog('T1','univariate_driver',f'{sp}|{name}',z,z.bust-(1-z.ask),shadow=sp=='NCAAB')
   out[f'{sp}|{name}']=dict(n=len(z),bust_rate=float(z.bust.mean()),implied=float((1-z.ask).mean()),
      lift_pp=float(100*r['effect']),t_game=r['t_game'],t_date=r['t_date'])
 return out

def main():
 global SHARD
 ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=None);a=ap.parse_args()
 SHARD=a.shard if a.shard is not None else int(os.environ.get('AGENT37_SHARD_INDEX','0'))
 t0=time.time();OUT.mkdir(parents=True,exist_ok=True)
 res={'shard':SHARD,'version':'AFL-9'}
 try:
  base=find('fullboard_features.parquet').parent
  verification={};dropped=0
  for p in sorted(base.iterdir()):
   low=p.name.lower()
   assert not any(x in low for x in ['.db','.sqlite','-wal','-shm','api_key']),p.name
   if p.suffix=='.parquet':
    df=pd.read_parquet(p);checks={}
    for c in ['game_date','date','max_game_date','history_date']:
     if c in df:
      v=df[c].dropna().astype(str);bad=int((v>='2026-12-27').sum());dropped+=bad
      assert bad==0,(p.name,c,bad)
      checks[c]={'max':str(v.max()) if len(v) else None,'rows_after_cutoff':bad}
    if 'sport' in df:assert set(df.sport.dropna()).issubset(set(CORE))
    verification[p.name]={'rows':len(df),'dates':checks}
  D=load()
  res['data']=dict(max_game_date=str(D.game_date.max()),rows_ge_2026_12_27=dropped,
    final_holdout_rows=int(((D.game_date>='2026-12-28')&(D.game_date<='2027-02-25')).sum()),
    games_spanning_dates=int((D.groupby('game_key').game_date.nunique()>1).sum()),verification=verification)
  if 0<=SHARD<=13:
   res['track']='T1';out={}
   for s,k,t in track1_tasks()[SHARD]:
    print('training',s,k,t,flush=True)
    out.update(evaluate_model(s,k,t))
   res['result']={'models':out}
   if SHARD==0:res['result']['drivers']=drivers()
  elif 14<=SHARD<=23:res['track']='T2';res['result']=track2(SHARD)
  elif 24<=SHARD<=29:res['track']='T3';res['result']=track3(SHARD)
  elif 30<=SHARD<=35:res['track']='T4';res['result']=track4(SHARD)
  else:raise ValueError('bad shard')
  res['ledger']=LEDGER;res['status']='ok'
 except Exception as e:
  res['status']='error';res['error']=repr(e);res['traceback']=traceback.format_exc()
 res['seconds']=time.time()-t0
 save('result.json',res)
 print(json.dumps({'shard':SHARD,'status':res['status'],'seconds':res['seconds'],'error':res.get('error')}))
 if res['status']!='ok':sys.exit(1)

if __name__=='__main__':main()
