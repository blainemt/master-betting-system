
K3=['sport','gid','market']

def fresh_mask(D,w,soft_u='u',sharp_u='ref_u',soft_t='t',sharp_t='ref_t'):
 su=D[soft_u].to_numpy(float);ru=D[sharp_u].to_numpy(float)
 st=D[soft_t].to_numpy(float);rt=D[sharp_t].to_numpy(float)
 decision=np.fmax(st,rt)
 return (np.isfinite(su)&np.isfinite(ru)&np.isfinite(st)&np.isfinite(rt)&
   (np.abs(st-rt)<=w*60)&(np.abs(su-ru)<=w*60)&
   (su<=st)&(ru<=rt)&(decision-su<=w*60)&(decision-ru<=w*60))

def filter_fresh_quotes(Q,w):
 if w is None:return Q
 return Q[np.isfinite(Q.u)&np.isfinite(Q.t)&(Q.u<=Q.t)&((Q.t-Q.u)<=w*60)]

def candidates(sp,mk,phase='open_multi',anchor_name='default',w=10,mode='strict',soft=None,Q=None):
 key=('cand',sp,mk,phase,anchor_name,w,mode,tuple(soft or SOFT))
 if Q is None and key in CACHE:return CACHE[key]
 if Q is None:
  B=opening()
  U=B[(B.sport==sp)&(B.market==mk)&(B.phase==phase)].copy()
 else:U=Q.copy()
 if not len(U):return pd.DataFrame()
 soft=soft or SOFT
 if mode=='strict':U=filter_fresh_quotes(U,w)
 R=anchor(U,anchor_name)
 if not len(R):return pd.DataFrame()
 S=U[U.bookmaker.isin(soft)].copy()
 if not len(S):return pd.DataFrame()
 R=R[['sport','gid','market','line','fair','t','u','book1']].rename(columns={
  'line':'ref_line','fair':'ref_fair','t':'ref_t','u':'ref_u','book1':'ref_book'})
 S=S.merge(R,on=K3,how='inner')
 if mode=='strict':S=S[fresh_mask(S,w)].copy()
 elif mode=='snapshot':
  S=S[np.isfinite(S.t)&np.isfinite(S.ref_t)&((S.t-S.ref_t).abs()<=w*60)].copy()
 if not len(S):return pd.DataFrame()
 S=S[(S.t<S.canonical_start)&(S.ref_t<S.canonical_start)].copy() if mode!='baseline' else S
 if not len(S):return pd.DataFrame()

 # Pre-outcome anomaly checks.
 S['peer_fair']=np.nan;S['peer_n']=0
 peers=U[U.bookmaker.isin(SOFT)].copy()
 if len(peers):
  # Translate each peer to the sharp reference line, then compare in that common space.
  peers['peer_at_ref']=np.nan
  peers=peers.merge(R[['sport','gid','market','ref_line']],on=K3,how='inner')
  peers['peer_at_ref']=shift(peers.fair.to_numpy(float),sp,mk,peers.line.to_numpy(float),peers.ref_line.to_numpy(float))
  # Leave-one-book-out median.
  pm={}
  for g,z in peers.groupby('gid',sort=False):
   vals=z.peer_at_ref.to_numpy(float);bs=z.bookmaker.to_numpy()
   for j,b in enumerate(bs):
    other=vals[np.arange(len(vals))!=j]
    other=other[np.isfinite(other)]
    pm[(g,b)]=(float(np.median(other)) if len(other) else np.nan,len(other))
  pp=[pm.get((g,b),(np.nan,0)) for g,b in zip(S.gid,S.bookmaker)]
  S['peer_fair']=[x[0] for x in pp];S['peer_n']=[x[1] for x in pp]

 sh=U[U.bookmaker.isin(SHARP)].merge(R[['sport','gid','market','ref_line','ref_book']],on=K3,how='inner')
 disagreement={}
 if len(sh):
  sh['sf']=shift(sh.fair.to_numpy(float),sp,mk,sh.line.to_numpy(float),sh.ref_line.to_numpy(float))
  sh=sh[sh.bookmaker!=sh.ref_book]
  if anchor_name=='sharp_median':sh=sh.iloc[:0]
  if len(sh):disagreement=sh.groupby('gid').sf.median().to_dict()

 B=opening()
 C=B[(B.sport==sp)&(B.market==mk)&(B.phase=='close')]
 CC=consensus(C)
 CC=CC[['sport','gid','market','line','fair','t']].rename(columns={'line':'close_line','fair':'close_fair','t':'close_t'})
 S=S.merge(CC,on=K3,how='left')
 rp=shift(S.ref_fair.to_numpy(float),sp,mk,S.ref_line.to_numpy(float),S.line.to_numpy(float))
 sides=[]
 for first in [True,False]:
  z=S.copy();z['first']=first
  z['price']=z.p1 if first else z.p2
  z['book']=z.bookmaker
  z['sharp_p']=rp if first else 1-rp
  z['edge']=z.sharp_p-z.price
  lag=(z.ref_line-z.line) if mk=='Total' else ((z.line-z.ref_line) if mk=='Spread' else pd.Series(0.,index=z.index))
  z['line_lag']=lag if first else -lag
  z['open_line']=z.line;z['open_fair']=z.fair
  sides.append(z)
 Z=pd.concat(sides,ignore_index=True)
 soft_ref=shift(Z.fair.to_numpy(float),sp,mk,Z.line.to_numpy(float),Z.ref_line.to_numpy(float))
 other=Z.gid.map(disagreement).to_numpy(float)
 over=Z.p1+Z.p2-1
 Z['anomaly']=((Z.edge>.15)|(over<-.01)|(over>.15)|
   ((Z.line-Z.ref_line).abs()/sigma(sp,mk)>.35 if mk!='ML' else False)|
   ((Z.peer_n>=2)&((soft_ref-Z.peer_fair).abs()>.08))|
   (np.isfinite(other)&(np.abs(other-Z.ref_fair)>.08)))
 Z['anomaly']=Z['anomaly'].astype(bool)
 E=data('events.parquet')[['sport','gid','hs','away_score']].drop_duplicates(['sport','gid'])
 Z=Z.merge(E,on=['sport','gid'],how='inner')
 Z=settle(Z)
 dt=pd.to_datetime(Z.game_date)
 Z['season']=dt.dt.year if sp=='MLB' else np.where(dt.dt.month>=7,dt.dt.year,dt.dt.year-1)
 Z=Z[Z.season.between(2020,2026)].reset_index(drop=True)
 Z['lag_type']=np.select([np.isclose(Z.line_lag,0),np.isclose(Z.line_lag.abs(),.5),Z.line_lag.abs()>=1-1e-9],
   ['same_point','half_point','full_point_or_more'],default='other_fraction')
 # Distinguish favorable and unfavorable line differences.
 Z.loc[Z.line_lag< -1e-9,'lag_type']='unfavorable_'+Z.loc[Z.line_lag< -1e-9,'lag_type']
 if Q is None:
  # Keep cache bounded.
  if len([k for k in CACHE if isinstance(k,tuple) and k[0]=='cand'])>12:
   for k in list(CACHE):
    if isinstance(k,tuple) and k[0]=='cand':CACHE.pop(k)
  CACHE[key]=Z
 return Z

def settle(Z):
 Z=Z.copy().reset_index(drop=True)
 if not len(Z):return Z
 hs=Z.hs.to_numpy(float);aw=Z.away_score.to_numpy(float);line=Z.line.to_numpy(float);mk=Z.market.to_numpy()
 v=np.where(mk=='Total',hs+aw-line,np.where(mk=='Spread',hs-aw+line,hs-aw))
 f=Z['first'].to_numpy(bool);v=np.where(f,v,-v)
 price=Z.price.to_numpy(float)
 result=np.where(np.abs(v)<1e-9,0,np.where(v>0,1,-1))
 payout=np.where(result==1,1/price,np.where(result==0,1.,0.))
 Z['result']=result;Z['payout']=payout;Z['profit']=payout-1
 bad=Z.close_t.notna()&(Z.close_t<=Z.t)
 Z.loc[bad,['close_line','close_fair','close_t']]=np.nan
 cf=vshift(Z,Z.close_fair,Z.close_line,Z.line)
 of=vshift(Z,Z.open_fair,Z.open_line,Z.line)
 cf=np.where(f,cf,1-cf);of=np.where(f,of,1-of)
 Z['clv']=cf-of;Z['exec_clv']=cf-price;Z['close_ev']=cf/price-1
 diff=Z.close_line.to_numpy(float)-Z.line.to_numpy(float)
 lc=np.where(mk=='Total',diff,np.where(mk=='Spread',-diff,np.nan))
 Z['line_clv']=np.where(f,lc,-lc)
 ok=np.isfinite(hs)&np.isfinite(aw)&np.isfinite(price)&(price>0)
 return Z.loc[ok].reset_index(drop=True)

def pick(Z,th=.03,clean_only=False):
 if Z is None or not len(Z):return pd.DataFrame()
 z=Z[Z.edge>=th-1e-12]
 if clean_only:z=z[~z.anomaly]
 z=z.sort_values(['sport','gid','edge','book'],ascending=[True,True,False,True],kind='stable')
 return z.drop_duplicates(K3).reset_index(drop=True)

def cat(parts):
 parts=[p for p in parts if p is not None and len(p)]
 return pd.concat(parts,ignore_index=True) if parts else pd.DataFrame()

def delayed_quotes(sp,mk,anchor_name='default',w=10,delay=0,include_close=False,soft=None):
 """Build delayed-side quotes for each game at the first eligible later snapshot."""
 key=('delay',sp,mk,anchor_name,w,delay,include_close,tuple(soft or SOFT))
 if key in CACHE:return CACHE[key]
 H=history()
 h=H[(H.sport==sp)&(H.market==mk)].copy()
 if not include_close:h=h[h.before_close].copy()
 B=opening()
 o=B[(B.sport==sp)&(B.market==mk)&(B.phase=='open_multi')][['gid','t']].drop_duplicates('gid').rename(columns={'t':'signal_t'})
 h=h.merge(o,on='gid',how='inner')
 h=h[h.t>=h.signal_t+delay*60]
 h=h[h.t>h.signal_t]
 h=h.drop(columns=['close_t'],errors='ignore')
 if not len(h):
  CACHE[key]=pd.DataFrame();return CACHE[key]
 first=h.groupby('gid').t.transform('min')
 h=h[h.t==first].copy()
 # Use the same candidate construction, but retain snapshot availability even if quotes are stale.
 q=candidates(sp,mk,anchor_name=anchor_name,w=w,mode='strict',soft=soft,Q=h)
 if len(q):
  q=q.drop(columns=['signal_t'],errors='ignore').merge(o,on='gid',how='left')
 # Also retain raw delayed soft quotes for unconditional delayed-fill diagnostics.
 raw=h[h.bookmaker.isin(soft or SOFT)].copy()
 CACHE[key]=(q,raw)
 if len([k for k in CACHE if isinstance(k,tuple) and k[0]=='delay'])>8:
  for k in list(CACHE):
   if isinstance(k,tuple) and k[0]=='delay' and k!=key:
    CACHE.pop(k);break
 return CACHE[key]

def delayed(S,sp,mk,th=.03,anchor_name='default',w=10,delay=0,include_close=False,conditional=True,soft=None):
 if S is None or not len(S):return pd.DataFrame(),dict(signals=0,observed=0,filled=0,fill_rate=None,observed_rate=None)
 dq=delayed_quotes(sp,mk,anchor_name,w,delay,include_close,soft)
 if not isinstance(dq,tuple):return pd.DataFrame(),dict(signals=len(S),observed=0,filled=0,fill_rate=0.,observed_rate=0.)
 q,raw=dq
 keys=['sport','gid','market','book','first']
 rr=[]
 for first in [True,False]:
  z=raw.copy();z['book']=z.bookmaker;z['first']=first;z['price']=z.p1 if first else z.p2
  rr.append(z)
 R=cat(rr)
 observed=0
 U=pd.DataFrame()
 if len(R):
  base=S[keys+['t','price','line','edge']].rename(columns={'t':'initial_t','price':'initial_price','line':'initial_line','edge':'initial_edge'})
  U=R.merge(base,on=keys,how='inner')
  observed=len(U)
 if conditional:
  if len(q):
   base=S[keys+['t','price','line','edge']].rename(columns={'t':'initial_t','price':'initial_price','line':'initial_line','edge':'initial_edge'})
   D=q.merge(base,on=keys,how='inner')
   D=D[(D.edge>=th-1e-12)&(~D.anomaly)].copy()
  else:D=pd.DataFrame()
 else:
  D=U.copy()
  if len(D):
   B=opening()
   C=consensus(B[(B.sport==sp)&(B.market==mk)&(B.phase=='close')])
   C=C[K3+['line','fair','t']].rename(columns={'line':'close_line','fair':'close_fair','t':'close_t'})
   D=D.drop(columns=['close_t','close_line','close_fair'],errors='ignore')
   D=D.merge(C,on=K3,how='left')
   D['open_line']=D.line;D['open_fair']=D.fair
   E=data('events.parquet')[['sport','gid','hs','away_score']].drop_duplicates(['sport','gid'])
   D=settle(D.merge(E,on=['sport','gid'],how='inner'))
 if len(D):
  assert (D.t>D.initial_t).all()
  assert (D.t<D.canonical_start).all()
  D['delay_min']=(D.t-D.initial_t)/60
  initial=S[keys+['profit']].rename(columns={'profit':'initial_profit'})
  D=D.merge(initial,on=keys,how='left')
 info=dict(signals=int(len(S)),observed=int(observed),filled=int(len(D)),
   observed_rate=float(observed/len(S)),fill_rate=float(len(D)/len(S)),
   median_delay_min=float(D.delay_min.median()) if len(D) else None,
   initial_roi_on_filled=float(D.initial_profit.mean()) if len(D) else None)
 return D.reset_index(drop=True),info

def pool_pick(sports,mk,th=.03,anchor_name='default',w=10,mode='strict',clean_only=False,soft=None):
 return cat([pick(candidates(sp,mk,anchor_name=anchor_name,w=w,mode=mode,soft=soft),th,clean_only) for sp in sports])

def pool_delay(S,th=.03,anchor_name='default',w=10,delay=0,include_close=False,conditional=True,soft=None):
 if S is None or not len(S):return pd.DataFrame(),dict(signals=0,observed=0,filled=0,fill_rate=None,observed_rate=None)
 parts=[];infos=[]
 for (sp,mk),z in S.groupby(['sport','market'],sort=False):
  d,i=delayed(z,sp,mk,th,anchor_name,w,delay,include_close,conditional,soft)
  parts.append(d);infos.append(i)
 D=cat(parts);n=sum(i['signals'] for i in infos);ob=sum(i['observed'] for i in infos)
 return D,dict(signals=n,observed=ob,filled=len(D),observed_rate=ob/n if n else None,fill_rate=len(D)/n if n else None,
  median_delay_min=float(D.delay_min.median()) if len(D) else None,
  initial_roi_on_filled=float(D.initial_profit.mean()) if len(D) else None)

def sport_label(sports):
 return sports[0] if len(sports)==1 else ('CORE5' if list(sports)==NONSHADOW else '+'.join(sports))

def track1(s):
 markets=['Total','Spread','ML']
 if s in [0,1,2,3,4]:
  sp=['NBA','NFL','NHL','NCAAF','NCAAB'][s]
  coverage={}
  B=opening()
  for mk in markets:
   u=B[(B.sport==sp)&(B.market==mk)&(B.phase=='open_multi')]
   coverage[mk]=dict(rows=len(u),with_update=int(u.u.notna().sum()),
      update_age_median_min=float(((u.t-u.u)/60).median()) if u.u.notna().any() else None)
   base=candidates(sp,mk,w=None,mode='baseline')
   for th in [.02,.03,.04]:
    record(pick(base,th),'T1',f'T1|{sp}|{mk}|baseline',f'edge>={th:.2f}',sp,mk)
   for w in [2,5,10,30]:
    Z=candidates(sp,mk,w=w,mode='strict')
    for th in [.02,.03,.04]:
     record(pick(Z,th),'T1',f'T1|{sp}|{mk}|strict_fresh_{w}m',f'edge>={th:.2f}',sp,mk)
     record(pick(Z,th,True),'T1',f'T1|{sp}|{mk}|strict_fresh_{w}m_clean',f'edge>={th:.2f}',sp,mk)
    if len(base):
     # Fixed AFL-14 selections, retaining only those whose original quotes satisfy freshness.
     for th in [.03]:
      p=pick(base,th)
      if len(p):
       record(p[fresh_mask(p,w)],'T1',f'T1|{sp}|{mk}|baseline_retained_fresh_{w}m',f'edge>={th:.2f}',sp,mk)
   if len(base):
    p=pick(base,.03)
    if len(p):
     record(p[~fresh_mask(p,10)],'T1',f'T1|{sp}|{mk}|stale_or_missing', 'edge>=0.03',sp,mk)
     record(p[p.anomaly],'T1',f'T1|{sp}|{mk}|anomalous','edge>=0.03',sp,mk)
  return dict(coverage=coverage)

 if s in [5,6,7]:
  mk=markets[s-5];infos={}
  sports=NONSHADOW
  for th in [.02,.03,.04]:
   S=pool_pick(sports,mk,th,w=10,clean_only=True)
   record(S,'T1',f'T1|CORE5|{mk}|clean_initial',f'edge>={th:.2f}','CORE5',mk)
   for name,delay,inc in [('next',0,False),('15m',15,False),('30m',30,False),('60m',60,False),('next_including_close',0,True)]:
    for conditional in [True,False]:
     D,i=pool_delay(S,th,delay=delay,include_close=inc,conditional=conditional)
     typ='remaining_edge' if conditional else 'unconditional'
     lab=f'{name}|{typ}|edge>={th:.2f}'
     record(D,'T1',f'T1|CORE5|{mk}|delayed',lab,'CORE5',mk,extra=i)
     infos[lab]=i
  # Baseline AFL-14 signal delayed execution, to show how much of the original lead survives.
  S=pool_pick(sports,mk,.03,w=None,mode='baseline')
  for name,delay,inc in [('next',0,False),('next_including_close',0,True)]:
   D,i=pool_delay(S,.03,delay=delay,include_close=inc,conditional=False)
   record(D,'T1',f'T1|CORE5|{mk}|baseline_delayed',f'{name}|unconditional|edge>=0.03','CORE5',mk,extra=i)
  return dict(delayed=infos)

 if s==8:
  for sp in [None]+NONSHADOW+['NCAAB']:
   sports=NONSHADOW if sp is None else [sp];label=sport_label(sports)
   for mk in markets:
    for mode in ['baseline','strict']:
     Zs=[]
     for x in sports:
      Zs.append(candidates(x,mk,w=None if mode=='baseline' else 10,mode=mode))
     for th in [.02,.03]:
      S=cat([pick(z,th,mode=='strict') for z in Zs])
      if not len(S):continue
      for lag in ['same_point','half_point','full_point_or_more','unfavorable_half_point','unfavorable_full_point_or_more','other_fraction','unfavorable_other_fraction']:
       z=S[S.lag_type==lag]
       if len(z) or (sp is None and lag in ['same_point','half_point','full_point_or_more']):
        record(z,'T1',f'T1|{label}|{mk}|{mode}_line_lag',f'{lag}|edge>={th:.2f}',label,mk)
  return {}

 if s==9:
  # Pooled freshness and snapshot-only comparison.
  for mk in markets:
   base=pool_pick(NONSHADOW,mk,.03,w=None,mode='baseline')
   for th in [.02,.03,.04]:
    b=pool_pick(NONSHADOW,mk,th,w=None,mode='baseline')
    record(b,'T1',f'T1|CORE5|{mk}|baseline',f'edge>={th:.2f}','CORE5',mk)
    if len(b):
     record(b[~fresh_mask(b,10)],'T1',f'T1|CORE5|{mk}|stale_or_missing',f'edge>={th:.2f}','CORE5',mk)
     record(b[b.anomaly],'T1',f'T1|CORE5|{mk}|anomalous',f'edge>={th:.2f}','CORE5',mk)
    for w in [2,5,10,30]:
     record(pool_pick(NONSHADOW,mk,th,w=w),'T1',f'T1|CORE5|{mk}|strict_fresh_{w}m',f'edge>={th:.2f}','CORE5',mk)
     record(pool_pick(NONSHADOW,mk,th,w=w,clean_only=True),'T1',f'T1|CORE5|{mk}|strict_fresh_{w}m_clean',f'edge>={th:.2f}','CORE5',mk)
     if len(b):
      snap=np.isfinite(b.t)&np.isfinite(b.ref_t)&((b.t-b.ref_t).abs()<=w*60)
      record(b[snap],'T1',f'T1|CORE5|{mk}|snapshot_only_{w}m',f'edge>={th:.2f}','CORE5',mk)
  return {}

 if s in [10,11]:
  markets2=['Total'] if s==10 else ['Spread','ML']
  for mk in markets2:
   for mode in ['baseline','strict']:
    Z={sp:candidates(sp,mk,w=None if mode=='baseline' else 10,mode=mode,soft=SOFT_EXT) for sp in NONSHADOW}
    for th in ([.02,.03,.04] if mode=='strict' else [.03]):
     original={sp:candidates(sp,mk,w=None if mode=='baseline' else 10,mode=mode) for sp in NONSHADOW}
     for bk in SOFT_EXT:
      z=cat([pick(v[v.book==bk],th,mode=='strict') for v in Z.values() if len(v)])
      record(z,'T1',f'T1|CORE5|{mk}|{mode}_soft_book',f'{bk}|edge>={th:.2f}','CORE5',mk)
     for bk in SOFT:
      z=cat([pick(v[v.book!=bk],th,mode=='strict') for v in original.values() if len(v)])
      record(z,'T1',f'T1|CORE5|{mk}|{mode}_leave_one_soft_out',f'without_{bk}|edge>={th:.2f}','CORE5',mk)
     ext=cat([pick(v,th,mode=='strict') for v in Z.values() if len(v)])
     record(ext,'T1',f'T1|CORE5|{mk}|{mode}_including_bovada',f'edge>={th:.2f}','CORE5',mk)
  return {}

 if s==12:
  availability={}
  B=opening()
  for a in ANCHORS:
   availability[a]=int(((B.phase=='open_multi')&B.bookmaker.isin(ANCHORS[a])).sum())
   for mk in markets:
    for th in [.02,.03,.04]:
     S=pool_pick(NONSHADOW,mk,th,anchor_name=a,w=10,clean_only=True)
     record(S,'T1',f'T1|CORE5|{mk}|anchor_{a}',f'edge>={th:.2f}','CORE5',mk)
    S=pool_pick(NONSHADOW+['NCAAB'],mk,.03,anchor_name=a,w=10,clean_only=True)
    if len(S):
     for sp,z in S.groupby('sport'):
      record(z,'T1',f'T1|{sp}|{mk}|anchor_{a}','edge>=0.03',sp,mk)
  return dict(anchor_quote_rows=availability)

 if s==13:
  for mk in markets:
   for mode in ['baseline','strict']:
    for th in [.02,.03]:
     S=pool_pick(NONSHADOW,mk,th,w=None if mode=='baseline' else 10,mode=mode,clean_only=mode=='strict')
     for season in range(2020,2027):
      z=S[S.season==season] if len(S) else S
      record(z,'T1',f'T1|CORE5|{mk}|{mode}_season',f'{season}|edge>={th:.2f}','CORE5',mk)
     if len(S):
      for (sp,season),z in S.groupby(['sport','season']):
       record(z,'T1',f'T1|{sp}|{mk}|{mode}_season',f'{season}|edge>={th:.2f}',sp,mk)
      for bk in SOFT:
       z=S[S.book!=bk]
       # Fixed-selection removal complements the reselected leave-one-book-out test.
       record(z,'T1',f'T1|CORE5|{mk}|{mode}_fixed_remove_book',f'without_{bk}|edge>={th:.2f}','CORE5',mk)
  return {}
 raise ValueError(s)

def track2(s):
 pre=json.load(open(find('preregistration.json')))
 hs=pre['primary_hypotheses']
 assert len(hs)<=12
 idx=s-14
 pairs=list(dict.fromkeys((h['market'],h['edge']) for h in hs))
 mk,th=pairs[idx]
 S=pool_pick(NONSHADOW,mk,th,w=10,clean_only=True)
 out=[]
 for h in hs:
  if h['market']!=mk or h['edge']!=th:continue
  if h['execution']=='contemporaneous':D=S;extra={}
  else:D,extra=pool_delay(S,th)
  label=f"{h['id']}|{mk}|edge>={th:.2f}|{h['execution']}"
  r=record(D,'T2','PRIMARY',label,'CORE5',mk,primary=True,extra=dict(primary_id=h['id'],**extra))
  out.append(r['hypothesis'])
  # Later chronological subset is exploratory and separately logged.
  later=D[D.season>=2025] if len(D) else D
  if len(D) and 'season' not in D:
   dt=pd.to_datetime(D.game_date);later=D[np.where(dt.dt.month>=7,dt.dt.year,dt.dt.year-1)>=2025]
  record(later,'T2','T2|later_seasons',label,'CORE5',mk)
  if len(D):
   cols=[c for c in ['sport','gid','game_key','game_date','market','book','first','line','price','t','u','ref_book','ref_t','ref_u','edge','profit','payout','result','clv','exec_clv','close_ev'] if c in D]
   D[cols].to_parquet(OUT/f"{h['id']}_bets.parquet",index=False,compression='zstd')
 return dict(primary=out)
