
def logit(p):
 p=np.clip(np.asarray(p,float),1e-5,1-1e-5)
 return np.log(p/(1-p))

def fit13(train,test,features,lam=.01,nonlinear=False):
 X=train[features].apply(pd.to_numeric,errors='coerce').to_numpy(float,copy=True)
 T=test[features].apply(pd.to_numeric,errors='coerce').to_numpy(float,copy=True)
 X[~np.isfinite(X)]=np.nan;T[~np.isfinite(T)]=np.nan
 med=np.zeros(len(features))
 for j in range(len(features)):
  v=X[:,j][np.isfinite(X[:,j])]
  if len(v):med[j]=np.median(v)
 X=np.where(np.isfinite(X),X,med);T=np.where(np.isfinite(T),T,med)
 mu=X.mean(0);sd=X.std(0);sd[sd<1e-8]=1
 X=np.clip((X-mu)/sd,-5,5);T=np.clip((T-mu)/sd,-5,5)
 off=logit(train.fair);offt=logit(test.fair)
 y=train.hit.to_numpy(float)
 keep=np.abs(train.pay.to_numpy(float)-y)<1e-6
 if nonlinear:
  from sklearn.ensemble import HistGradientBoostingClassifier
  # Learn residual direction with shallow trees; blend fixed 50/50 with the market.
  A=np.column_stack([off,X]);B=np.column_stack([offt,T])
  if len(np.unique(y[keep]))<2:return 1/(1+np.exp(-offt)),{}
  m=HistGradientBoostingClassifier(max_iter=60,max_depth=2,learning_rate=.05,min_samples_leaf=60,l2_regularization=10,random_state=13)
  m.fit(A[keep],y[keep])
  p=.5*m.predict_proba(B)[:,1]+.5/(1+np.exp(-offt))
  return p,{}
 A=np.column_stack([np.ones(len(X)),X]);B=np.column_stack([np.ones(len(T)),T])
 A=A[keep];yy=y[keep];oo=off[keep]
 def fun(w):
  z=oo+A@w
  loss=np.mean(np.logaddexp(0,z)-yy*z)+lam*np.sum(w*w)/2
  pr=1/(1+np.exp(-np.clip(z,-40,40)))
  return loss,A.T@(pr-yy)/len(yy)+lam*w
 res=optimize.minimize(fun,np.zeros(A.shape[1]),jac=True,method='L-BFGS-B',options={'maxiter':150})
 p=1/(1+np.exp(-np.clip(offt+B@res.x,-40,40)))
 return p,dict(zip(['intercept']+list(features),map(float,res.x)))

def settle(v):
 push=np.abs(v)<1e-9
 return push

def nfl_dataset(market,pricing):
 G=data('nfl_games.parquet').copy()
 G=G[np.isfinite(G.hs)&np.isfinite(G.away_score)&np.isfinite(G.sp)&np.isfinite(G.tl)].copy()
 std=110/210
 G['line']=G.tl if market=='Total' else -G.sp
 G['price']=std;G['price2']=std;G['fair']=.5
 G['actual_vig']=False
 if pricing=='recorded':
  a,b=('over_price','under_price') if market=='Total' else ('home_spread_price','away_spread_price')
  p1=pd.to_numeric(G[a],errors='coerce').to_numpy(float);p2=pd.to_numeric(G[b],errors='coerce').to_numpy(float)
  ref=G.nflverse_total if market=='Total' else G.nflverse_spread
  same=np.isclose(ref.to_numpy(float),(G.tl if market=='Total' else G.sp).to_numpy(float))
  ok=np.isfinite(p1)&np.isfinite(p2)&(p1+p2>=.95)&(p1+p2<=1.25)&same
  if market=='Total':
   q1=G.sbr_over_price.to_numpy(float);q2=G.sbr_under_price.to_numpy(float)
   alt=~ok&np.isfinite(q1)&np.isfinite(q2)&(q1+q2>=.95)&(q1+q2<=1.25)&np.isclose(G.sbr_close_total.to_numpy(float),G.tl.to_numpy(float))
   p1=np.where(alt,q1,p1);p2=np.where(alt,q2,p2);ok=ok|alt
  G.loc[ok,'price']=p1[ok];G.loc[ok,'price2']=p2[ok]
  G.loc[ok,'fair']=p1[ok]/(p1[ok]+p2[ok]);G.loc[ok,'actual_vig']=True
 elif pricing in ['api_open','api_close','sbr_open']:
  if pricing=='sbr_open':
   G=G[G.sbr_open_total.notna()].copy() if market=='Total' else G.iloc[:0].copy()
   G['line']=G.sbr_open_total
  else:
   phase='open' if pricing=='api_open' else 'close'
   O=data('nfl_event_odds_clean.parquet')
   O=O[(O.market==market)&(O.phase==phase)].drop_duplicates('gid')
   G=G.drop(columns=['line','price','price2','fair','actual_vig']).merge(
      O[['gid','line','p1','p2','fair']].rename(columns={'p1':'price','p2':'price2'}),on='gid',how='inner')
   G['actual_vig']=True
 G=G.sort_values(['game_date','gid']).reset_index(drop=True)
 if not len(G):return G
 margin=G.hs-G.away_score
 v=G.hs+G.away_score-G.line if market=='Total' else margin+G.line
 push=np.abs(v)<1e-9
 G['hit']=(v>0).astype(float);G['hit2']=(v<0).astype(float)
 G['pay']=np.where(push,G.price,G.hit);G['pay2']=np.where(push,G.price2,G.hit2)
 G['total_level']=G.line if market=='Total' else G.tl
 G['abs_spread']=G.sp.abs() if market=='Total' else G.line.abs()
 G['home_spread_line']=G.line if market=='Spread' else -G.sp
 G['prior_total']=G.prior_total+G.tl-G.line if market=='Total' else G.prior_total
 G['prior_margin_vs_line']=G.prior_margin+G.home_spread_line
 G['wind_x_total']=G.wind*(G.total_level-44)
 G['qb_diff']=G.qb_away_backup-G.qb_home_backup
 return G

NFL_TOTAL=['wind','wind_high','cold','temp','indoor','division','rest_diff','short_rest','pace','abs_spread','total_level','prior_total','prior_ou','turf','weather_missing']
NFL_SPREAD=['wind','cold','indoor','division','rest_diff','short_rest','pace','abs_spread','home_spread_line','total_level','prior_margin','prior_margin_vs_line','prior_ats','home_field']
NFL_SAFE_TOTAL=[c for c in NFL_TOTAL if c not in ['wind','wind_high','cold','temp','weather_missing','wind_x_total']]
NFL_SAFE_SPREAD=[c for c in NFL_SPREAD if c not in ['wind','cold']]

def choose(O,th,fee=0.):
 p=O.pred.to_numpy(float)
 c1=O.price.to_numpy(float);c2=O.price2.to_numpy(float)
 c1=c1+fee*c1*(1-c1);c2=c2+fee*c2*(1-c2)
 e1=p-c1;e2=(1-p)-c2
 first=e1>=e2
 edge=np.where(first,e1,e2)
 Z=O.copy()
 Z['bet_price']=np.where(first,O.price,O.price2)
 Z['bet_pay']=np.where(first,O.pay,O.pay2)
 Z['bet_hit']=np.where(first,O.hit,O.hit2)
 Z['first_side']=first
 Z=Z.loc[np.isfinite(edge)&(edge>th)].copy()
 return Z.reset_index(drop=True)

def bet(Z,track,fam,label,extra,fee=0.,kind='strategy',primary=False):
 Z=Z.copy()
 if len(Z):
  Z['hit']=Z.bet_hit
 return evaluate(Z,track,fam,fam+'|'+label,price=Z.bet_price.to_numpy(float) if len(Z) else np.array([]),
   pay=Z.bet_pay.to_numpy(float) if len(Z) else np.array([]),fee=fee,kind=kind,primary=primary,extra=extra)

def brier(O,track,fam,label,extra):
 Z=O[np.abs(O.pay-O.hit)<1e-6].reset_index(drop=True)
 if not len(Z):return dict(n=0)
 y=Z.hit.to_numpy(float);p=Z.pred.to_numpy(float);b=Z.fair.to_numpy(float)
 # Positive diagnostic means improvement over market.
 d=logdiag(track,fam,fam+'|'+label,Z,(y-b)**2-(y-p)**2,extra=extra)
 return dict(n=len(Z),games=int(Z.game_key.nunique()),dates=int(Z.game_date.nunique()),
   brier_model=float(np.mean((y-p)**2)),brier_market=float(np.mean((y-b)**2)),
   improvement=float(np.mean((y-b)**2-(y-p)**2)),t_game=d['t_game'],t_date=d['t_date'])

def track2(s):
 plan={
 9:('Total','standard','ridge',.01),
 10:('Total','recorded','ridge',.01),
 11:('Spread','standard','ridge',.01),
 12:('Spread','recorded','ridge',.01),
 13:('Total','standard','no_observed_weather',.03),
 14:('Spread','standard','no_observed_weather',.03),
 15:('Total','standard','trees',None),
 16:('Spread','standard','trees',None),
 17:('Total','api','ridge',.01)
 }
 market,pricing,model,lam=plan[s]
 if s==17:
  out=[]
  for mk in ['Total','Spread']:
   for pr in ['api_open','api_close']+(['sbr_open'] if mk=='Total' else []):
    out.append(run_nfl(mk,pr,'ridge',.03))
  return dict(models=out)
 return dict(models=[run_nfl(market,pricing,model,lam)])

def run_nfl(market,pricing,model,lam):
 D=nfl_dataset(market,pricing)
 fam=f'NFL|{market}|{pricing}|{model}'
 ex=dict(sport_scope='NFL',price_type='real_sportsbook',dataset=pricing,market=market)
 if model=='no_observed_weather':
  features=NFL_SAFE_TOTAL if market=='Total' else NFL_SAFE_SPREAD
 else:
  features=NFL_TOTAL if market=='Total' else NFL_SPREAD
 if not len(D):return dict(family=fam,skipped='no data')
 pred=np.full(len(D),np.nan);coef={};seen=set()
 # Sparse API data: train on all earlier seasons of the corresponding closing-line dataset,
 # then evaluate only the API-priced games. Never train on the same or later season.
 base=None
 if pricing in ['api_open','api_close','sbr_open']:
  base=nfl_dataset(market,'standard')
 for season in range(2010,2027):
  te=(D.season==season).to_numpy()
  if not te.any():continue
  test=D.loc[te]
  source=D if base is None else base
  train=source[(source.season<season)&(source.game_date<test.game_date.min())]
  if len(train)<100:continue
  tg=set(train.game_key);eg=set(test.game_key)
  assert not(tg&eg) and not(seen&eg)
  assert train.game_date.max()<test.game_date.min()
  seen|=eg
  p,c=fit13(train,test,features,lam=lam or .01,nonlinear=(model=='trees'))
  pred[te]=p;coef[str(season)]=c
  FOLDS.append(dict(track='T2',family=fam,season=season,train_max=str(train.game_date.max()),
    test_min=str(test.game_date.min()),test_max=str(test.game_date.max()),train_games=len(tg),test_games=len(eg),game_overlap=0))
 O=D.loc[np.isfinite(pred)].copy().reset_index(drop=True)
 O['pred']=pred[np.isfinite(pred)]
 if not len(O):return dict(family=fam,skipped='no out-of-sample predictions',rows=len(D))
 cells=[]
 periods={'2010-2026':np.ones(len(O),bool),'2010-2019':(O.season<2020).to_numpy(),'2020-2026':(O.season>=2020).to_numpy()}
 briers={}
 for per,m in periods.items():
  briers[per]=brier(O.loc[m].reset_index(drop=True),'T2',fam,'brier_improvement|'+per,ex)
 kind='strategy'
 if pricing=='sbr_open':kind='hypothetical_passive'
 for th in [0.,.02,.04,.06]:
  Zall=choose(O,th)
  for per in periods:
   Z=Zall if per=='2010-2026' else Zall[Zall.season<2020] if per=='2010-2019' else Zall[Zall.season>=2020]
   Z=Z.reset_index(drop=True)
   r=bet(Z,'T2',fam,f'edge>{th:.2f}|{per}',dict(ex,seasons=int(Z.season.nunique()) if len(Z) else 0),
         kind=kind,primary=(th in [.02,.04,.06] and per=='2010-2026'))
   cells.append(dict(threshold=th,period=per,result=r))
  if th in [.02,.04]:
   for side in [True,False]:
    Z=Zall[Zall.first_side==side].reset_index(drop=True)
    if market=='Total':name='Over' if side else 'Under'
    else:name='Home' if side else 'Away'
    bet(Z,'T2',fam,f'edge>{th:.02f}|side={name}',ex,kind='diagnostic')
   if market=='Spread':
    fav=np.where(Zall.first_side,Zall.line<0,Zall.line>0)
    dog=np.where(Zall.first_side,Zall.line>0,Zall.line<0)
    for name,m in [('Fav',fav),('Dog',dog)]:
     bet(Zall.loc[m].reset_index(drop=True),'T2',fam,f'edge>{th:.02f}|side={name}',ex,kind='diagnostic')
   if pricing in ['recorded','api_open','api_close']:
    Z=Zall[Zall.actual_vig.astype(bool)].reset_index(drop=True)
    cells.append(dict(threshold=th,period='actual_vig_only',result=bet(Z,'T2',fam,f'edge>{th:.02f}|actual_vig_only',ex,kind=kind)))

 perseason=[]
 for season in range(2010,2027):
  Q=O[O.season==season]
  row=dict(season=season,games=int(Q.game_key.nunique()))
  for th in [.02,.04,.06]:
   Z=choose(Q,th) if len(Q) else Q
   if len(Q):
    r=bet(Z,'T2',fam,f'edge>{th:.02f}|season={season}',ex,kind='diagnostic')
   else:r=dict(n=0)
   row[f'edge>{th:.02f}']=r
  perseason.append(row)
 return dict(family=fam,market=market,pricing=pricing,model=model,features=features,rows=len(D),oos_games=int(O.game_key.nunique()),
   actual_vig_oos=int(O.actual_vig.sum()),min_date=str(O.game_date.min()),max_date=str(O.game_date.max()),
   brier=briers,cells=cells,per_season=perseason,last_coefficients=coef[max(coef)] if coef else {})

def track3(s):
 plan={
 18:('NBA','odds_api_close',.01),19:('NFL','odds_api_close',.01),
 20:('NHL','odds_api_close',.01),21:('NCAAF','odds_api_close',.01),
 22:('MLB','odds_api_close',.01),23:('NCAAB','odds_api_close',.01),
 24:('NBA','odds_api_kalshi',.01),25:('NFL','odds_api_kalshi',.01),
 26:('NHL','odds_api_kalshi',.01),27:('NCAAF','odds_api_kalshi',.01),
 28:('NCAAB','odds_api_kalshi',.01),29:('POOLED','odds_api_open',.03)
 }
 sp,ds,lam=plan[s]
 if sp=='POOLED':
  D=pd.concat([data(f'paid_{x}.parquet') for x in CORE],ignore_index=True)
 else:D=data(f'paid_{sp}.parquet').copy()
 D=D[D.dataset==ds].copy()
 out=[]
 if not len(D):return dict(models=[],coverage=dict(sport=sp,dataset=ds,rows=0,gap='No eligible multi-date paid-data rows.'))
 if sp=='POOLED':
  groups=[(a,b,d) for (a,b),d in D.groupby(['sport','market'])]
 else:groups=[(sp,b,d) for b,d in D.groupby('market')]
 for sport,market,Q in groups:
  Q=Q.sort_values(['game_date','game_key']).reset_index(drop=True)
  fam=f'{sport}|{ds}|{market}'
  fee=.07 if ds=='odds_api_kalshi' else 0.
  ex=dict(sport_scope=sport,price_type='kalshi' if fee else 'real_sportsbook',dataset=ds,market=market)
  if ds=='odds_api_kalshi':
   K=data('canonical_tipoff_utc.parquet').set_index('game_key')
   ct=Q.game_key.map(K.canonical_tip)
   deadline=np.minimum(Q.commence_epoch.to_numpy(float),ct.fillna(Q.commence_epoch).to_numpy(float))
   Q=Q[Q.quote_epoch.to_numpy(float)<deadline].reset_index(drop=True)
   features=['p_sb_minus_mid','p_sb_move','p_n_books','p_fair_sd','p_lag','p_bidask','p_minutes']
  else:
   features=['p_line','p_abs_line','p_overround','p_fair_sq']
   if ds=='odds_api_close':features+=['p_line_move','p_fair_move','p_has_open']
  if len(Q):
   assert (Q.groupby('game_key').game_date.nunique()==1).all()
  dates=np.array(sorted(Q.game_date.astype(str).unique()))
  cov=dict(family=fam,sport=sport,dataset=ds,market=market,rows=len(Q),games=int(Q.game_key.nunique()),dates=len(dates))
  if len(Q)<80 or len(dates)<6:
   cov['skipped']='Insufficient chronological paid-data rows for walk-forward testing.'
   out.append(cov);continue
  def seas(d):
   y=int(d[:4]);m=int(d[5:7])
   if sport=='MLB':return y
   if sport in ['NFL','NCAAF']:return y if m>=3 else y-1
   return y if m>=8 else y-1
  Q['season']=[seas(str(d)) for d in Q.game_date]
  counts=Q.groupby('season').size()
  usable=[int(z) for z in counts.index if counts[z]>=80]
  folds=[]
  if len(usable)>=2:
   starts=sorted(set(str(Q.loc[Q.season==z,'game_date'].min()) for z in usable[1:]))
   for i,a in enumerate(starts):folds.append((a,starts[i+1] if i+1<len(starts) else '9999-12-31','season'))
  else:
   cuts=sorted(set(str(dates[int(len(dates)*q)]) for q in [.35,.55,.70,.85]))
   for i,a in enumerate(cuts):folds.append((a,cuts[i+1] if i+1<len(cuts) else '9999-12-31','chronological_block'))
  pred=np.full(len(Q),np.nan);seen=set();last={}
  for fi,(a,b) in enumerate([(a,b) for a,b,_ in folds]):
   tr=(Q.game_date< a).to_numpy();te=((Q.game_date>=a)&(Q.game_date<b)).to_numpy()
   if tr.sum()<40 or not te.any():continue
   train=Q.loc[tr];test=Q.loc[te]
   tg=set(train.game_key);eg=set(test.game_key)
   assert not(tg&eg) and not(seen&eg)
   assert train.game_date.max()<test.game_date.min()
   seen|=eg
   pred[te],last=fit13(train,test,features,lam=lam)
   FOLDS.append(dict(track='T3',family=fam,fold=fi,train_max=str(train.game_date.max()),test_min=str(test.game_date.min()),
      test_max=str(test.game_date.max()),game_overlap=0))
  O=Q.loc[np.isfinite(pred)].copy().reset_index(drop=True)
  O['pred']=pred[np.isfinite(pred)]
  cov['oos_rows']=len(O)
  if not len(O):
   cov['skipped']='No out-of-sample predictions.';out.append(cov);continue
  cov['brier']=brier(O,'T3',fam,'brier_improvement',ex)
  cov['features']=features;cov['last_coefficients']=last;cov['cells']=[]
  for th in [0.,.02,.04,.06]:
   Z=choose(O,th,fee)
   r=bet(Z,'T3',fam,f'edge>{th:.02f}',ex,fee=fee,primary=th in [.02,.04])
   cov['cells'].append(dict(threshold=th,result=r))
  if fee:
   # Compare model against sportsbook fair probability as an additional diagnostic.
   Z=O.copy()
   Z['sportsbook_fair']=np.clip(Z.fair+Z.p_sb_minus_mid,1e-5,1-1e-5)
   keep=np.abs(Z.pay-Z.hit)<1e-6
   cov['brier_sportsbook']=float(np.mean((Z.loc[keep,'hit']-Z.loc[keep,'sportsbook_fair'])**2))
  out.append(cov)
 return dict(models=out,coverage=dict(sport=sp,dataset=ds,rows=len(D)))
