
SRC={0:'college_pregame_candles',1:'ess001_trades',2:'nfl_pregame_candles',3:'nightly_game_lines',4:'quote_time_log',5:'xres037_panel_settled'}
def iso(t):
 if t is None or not np.isfinite(t):return None
 return pd.to_datetime(float(t),unit='s',tz='UTC').isoformat()

def canonical_seq(buffer=0):
 S=Seq()
 K=data('canonical_tipoff_utc.parquet').set_index('game_key')
 ct=S.C.game_key.map(K.canonical_tip).to_numpy(float)
 assert np.isfinite(ct).all()
 ct=np.minimum(ct,S.C.tip.to_numpy(float))-buffer
 keep=S.t<ct[S.cid]
 removed=int((~keep).sum())
 for name in ['cid','t','bid','ask','low','last','src','mid']:
  setattr(S,name,getattr(S,name)[keep])
 S.C=S.C.copy();S.C['tip']=ct
 S.tip=ct[S.cid]
 n=len(S.C)
 S.start=np.searchsorted(S.cid,np.arange(n),side='left')
 S.end=np.searchsorted(S.cid,np.arange(n),side='right')
 assert (S.t<S.tip).all()
 prepare(S)
 return S,removed

def signal_data(S,w,th,delayed=False):
 e,l=steam12(S,w,th,delayed)
 D=frame(S,l)
 D['n_subsequent']=S.remaining[l]
 D['start_t']=S.t[e]
 D['delta']=S.mid[l]-S.mid[e]
 D['post_src']=[SRC.get(int(x),str(x)) for x in S.src[l]]
 D['initial_src']=[SRC.get(int(x),str(x)) for x in S.src[e]]
 return D

def simple_roi(D):
 if not len(D):return dict(n=0,games=0,dates=0,roi=None)
 p=D['limit'].to_numpy(float);c=p+.0175*p*(1-p)
 return dict(n=int(len(D)),games=int(D.game_key.nunique()),dates=int(D.game_date.nunique()),
   wins=int((D.hit==1).sum()),roi=ratio(D.hit.to_numpy(float),c),profit=float((D.hit-c).sum()))

def track1(s):
 K=data('canonical_tipoff_utc.parquet')
 KI=K.set_index('game_key')
 ex=dict(sport_scope='POOLED',price_type='real_kalshi')
 if s==0:
  S=seq();prepare(S)
  D=signal_data(S,'afl11',.02)
  sim=sim12(S,D.event_idx.to_numpy(np.int64),'bid',None,'cross')
  base=scope_mask(D,'POOLED')&D.is_forward.to_numpy(bool)
  ge=base&(D.n_subsequent.to_numpy()>=3)
  D['limit']=sim['limit'];D['fill_t']=sim['fill_t']
  filled=sim['valid']&sim['filled']
  F=D.loc[ge&filled].copy().reset_index(drop=True)
  assert len(F)==113 and F.game_key.nunique()==29 and F.game_date.nunique()==6,(len(F),F.game_key.nunique(),F.game_date.nunique())
  O=data('tipoff_sources.parquet')
  og={k:d for k,d in O.groupby('game_key')}
  for c in ['canonical_tip','independent_tip','sportsbook_tip','consensus_tip','latest_recorded_tip','spread_minutes','conflict','n_independent_sources']:
   F[c]=F.game_key.map(KI[c])
  F['post_utc']=F.t0.map(iso);F['fill_utc']=F.fill_t.map(iso)
  F['canonical_utc']=F.canonical_tip.map(iso)
  F['afl12_tip_utc']=F.tip.map(iso)
  F['canonical_post_minutes']=(F.canonical_tip-F.t0)/60
  F['canonical_fill_minutes']=(F.canonical_tip-F.fill_t)/60
  F['post_after_canonical']=F.t0>=F.canonical_tip
  F['fill_after_canonical']=F.fill_t>=F.canonical_tip
  F['post_after_independent']=F.t0>=F.independent_tip
  F['fill_after_independent']=F.fill_t>=F.independent_tip
  fill_sources=[];last_mid=[];pre_counts=[];after_counts=[];path=[]
  for r in F.itertuples():
   i=int(r.event_idx);end=int(S.end[int(r.cid)])
   jj=np.arange(i+1,end)
   hit=jj[np.isclose(S.t[jj],r.fill_t)]
   j=int(hit[0]) if len(hit) else i
   fill_sources.append(SRC.get(int(S.src[j]),str(S.src[j])))
   pre=jj[S.t[jj]<r.canonical_tip]
   last_mid.append(float(S.mid[pre[-1]]) if len(pre) else float(S.mid[i]))
   pre_counts.append(int(np.sum(S.ok[pre])) if len(pre) else 0)
   after_counts.append(int(len(jj)-len(pre)))
   path.append(json.dumps([dict(t=iso(S.t[q]),bid=round(float(S.bid[q]),4) if np.isfinite(S.bid[q]) else None,
       ask=round(float(S.ask[q]),4) if np.isfinite(S.ask[q]) else None,src=SRC.get(int(S.src[q]),str(S.src[q])))
       for q in np.arange(int(S.start[int(r.cid)]),end)]))
  F['fill_src']=fill_sources;F['last_pregame_mid']=last_mid
  F['canonical_subsequent']=pre_counts;F['removed_subsequent']=after_counts
  F['quote_path']=path
  cols=['cid','ticker','side','sport','game_key','game_date','family','hit','initial_src','post_src','fill_src','start_t','t0','fill_t',
        'post_utc','fill_utc','afl12_tip_utc','canonical_utc','canonical_tip','independent_tip','sportsbook_tip','consensus_tip',
        'latest_recorded_tip','spread_minutes','conflict','n_independent_sources','canonical_post_minutes','canonical_fill_minutes',
        'post_after_canonical','fill_after_canonical','post_after_independent','fill_after_independent','bid','ask','limit','delta',
        'n_subsequent','canonical_subsequent','removed_subsequent','last_pregame_mid','quote_path']
  F=F[cols].copy()
  F.to_parquet(OUT/'ge3_forensic_fills.parquet',index=False,compression='zstd')
  games=[]
  for gk,d in F.groupby('game_key',sort=True):
   k=KI.loc[gk];src=og[gk]
   times={name:sorted(set(iso(v) for v in z.start)) for name,z in src.groupby('source')}
   games.append(dict(game_key=gk,sport=str(d.sport.iloc[0]),game_date=str(d.game_date.iloc[0]),
      **simple_roi(d),afl12_tip_utc=iso(k.afl12_tip),canonical_tip_utc=iso(k.canonical_tip),
      independent_tip_utc=iso(k.independent_tip),spread_minutes=float(k.spread_minutes),
      conflicting_sources=bool(k.conflict),post_after_canonical=int(d.post_after_canonical.sum()),
      fill_after_canonical=int(d.fill_after_canonical.sum()),
      min_fill_minutes_before=float(d.canonical_fill_minutes.min()),
      median_fill_minutes_before=float(d.canonical_fill_minutes.median()),source_times=times))
  pd.DataFrame([{k:(json.dumps(v) if isinstance(v,dict) else v) for k,v in g.items()} for g in games]).to_parquet(OUT/'ge3_forensic_games.parquet',index=False)

  evaluate(F,'T1','forensic','forensic|original_ge3',price=F['limit'],fee=.0175,kind='diagnostic',extra=ex)
  groups={}
  masks={
   'canonical_pregame':~F.post_after_canonical.astype(bool)&~F.fill_after_canonical.astype(bool),
   'canonical_poststart':F.post_after_canonical.astype(bool)|F.fill_after_canonical.astype(bool),
   'independent_confirmed_pregame':F.independent_tip.notna()&~F.post_after_independent.astype(bool)&~F.fill_after_independent.astype(bool)&~F.fill_after_canonical.astype(bool),
   'no_independent_start':F.independent_tip.isna(),
   'conflicting_start_times':F.conflict.astype(bool),
   'agreeing_start_times':~F.conflict.astype(bool),
   'fill_within_5m':F.canonical_fill_minutes.between(0,5,inclusive='right'),
   'fill_5_to_15m':(F.canonical_fill_minutes>5)&(F.canonical_fill_minutes<=15),
   'fill_15_to_30m':(F.canonical_fill_minutes>15)&(F.canonical_fill_minutes<=30),
   'fill_over_30m':F.canonical_fill_minutes>30,
  }
  for name,m in masks.items():
   Z=F.loc[m].reset_index(drop=True)
   groups[name]=evaluate(Z,'T1','forensic','forensic|'+name,price=Z['limit'],fee=.0175,kind='diagnostic',extra=ex)
  breakdown={}
  for c in ['sport','game_date','family','initial_src','post_src','fill_src']:
   breakdown[c]={str(k):simple_roi(d) for k,d in F.groupby(c)}
  # Compare source coverage of all original fills, including the losing lt3 group.
  A=D.loc[base&filled].copy()
  A['coverage']=np.where(A.n_subsequent>=3,'ge3','lt3')
  coverage={}
  for (cv,src),d in A.groupby(['coverage','post_src']):
   coverage[f'{cv}|{src}']=simple_roi(d)
  # One contract per game and per ticker: reduce dependence on repeated contracts.
  one=F.sort_values(['t0','cid']).drop_duplicates('game_key').reset_index(drop=True)
  groups['first_fill_per_game']=evaluate(one,'T1','forensic','forensic|first_fill_per_game',price=one['limit'],fee=.0175,kind='diagnostic',extra=ex)
  tk=F.sort_values(['t0','cid']).drop_duplicates('ticker').reset_index(drop=True)
  groups['first_fill_per_ticker']=evaluate(tk,'T1','forensic','forensic|first_fill_per_ticker',price=tk['limit'],fee=.0175,kind='diagnostic',extra=ex)

  # Timezone sensitivity: diagnostic only; canonical times themselves are never shifted.
  tz={}
  for hours in [-8,-5,-4,-3,-1,1,3,4,5,8]:
   shifted=F.canonical_tip+hours*3600
   tz[str(hours)]=dict(fills_at_or_after_shifted=int((F.fill_t>=shifted).sum()),posts_at_or_after_shifted=int((F.t0>=shifted).sum()))
  leak=int((F.post_after_canonical|F.fill_after_canonical).sum())
  confirmed=int(masks['independent_confirmed_pregame'].sum())
  if leak==0 and confirmed==len(F):
   verdict='genuine_pregame_timing'
  elif leak==len(F):
   verdict='post_tipoff_leakage'
  elif leak>0:
   verdict='mixed_pregame_and_post_tipoff'
  else:
   verdict='pregame_on_available_times_with_partial_independent_coverage'
  return dict(forensic=dict(verdict=verdict,fills=len(F),games=int(F.game_key.nunique()),dates=sorted(F.game_date.unique().tolist()),
    original=simple_roi(F),leaked_fills=leak,independent_confirmed_fills=confirmed,
    conflicting_fills=int(F.conflict.sum()),groups=groups,breakdown=breakdown,source_coverage=coverage,
    timezone_sensitivity=tz,game_details=games,
    timing=dict(median_post_minutes=float(F.canonical_post_minutes.median()),median_fill_minutes=float(F.canonical_fill_minutes.median()),
      min_fill_minutes=float(F.canonical_fill_minutes.min()),median_limit=float(F['limit'].median()),
      median_delta=float(F.delta.median()),mean_last_pregame_mid=float(F.last_pregame_mid.mean()),hit_rate=float(F.hit.mean()))),
    canonical=json.load(open(find('timing_staging.json'))))

 # Shards 1-8: canonical reruns.
 configs={
  1:[('30',.02,'bid',None,False,0),('30',.03,'bid',None,False,0),('30',.05,'bid',None,False,0)],
  2:[('60',.02,'bid',None,False,0),('60',.03,'bid',None,False,0),('60',.05,'bid',None,False,0)],
  3:[('30',.02,'bid',.02,False,0),('30',.03,'bid',.02,False,0),('30',.05,'bid',.02,False,0)],
  4:[('60',.02,'bid',.02,False,0),('60',.03,'bid',.02,False,0),('60',.05,'bid',.02,False,0)],
  5:[('30',.02,'bid+0.01',None,False,0),('60',.02,'bid+0.01',None,False,0),('30',.05,'bid',.03,False,0),('60',.05,'bid',.03,False,0)],
  6:[('30',.02,'bid',None,True,0),('60',.02,'bid',None,True,0),('30',.05,'bid',None,True,0),('60',.05,'bid',None,True,0)],
  7:[('afl11',.02,'bid',None,False,0),('afl11',.03,'bid',None,False,0),('afl11',.05,'bid',None,False,0)],
  8:[('30',.02,'bid',None,False,300),('60',.02,'bid',None,False,300),('afl11',.02,'bid',None,False,300),('30',None,'bid',None,False,0)]
 }[s]
 out=[];seqs={}
 for w,th,pl,drop,delayed,buf in configs:
  if buf not in seqs:seqs[buf]=canonical_seq(buf)
  S,removed=seqs[buf]
  D=signal_data(S,w,th,delayed)
  sim=sim12(S,D.event_idx.to_numpy(np.int64),pl,drop,'cross')
  f=sim['filled']
  assert (D.loc[f,'t0'].to_numpy()<D.loc[f,'tip'].to_numpy()).all()
  assert (sim['fill_t'][f]<D.loc[f,'tip'].to_numpy()).all()
  sig='unconditional' if th is None else f'up>={th:.2f}'
  guard='none' if drop is None else f'cancel{int(round(drop*100))}c'
  window=w if w=='afl11' else w+'m'
  fam=f'canonical|{window}'
  lab=f'{fam}|{sig}|{pl}|{guard}|cross|buffer{buf//60}m'+('|delayed' if delayed else '')
  base=scope_mask(D,'POOLED')&D.is_forward.to_numpy(bool)
  independent=D.game_key.map(KI.n_independent_sources).fillna(0).to_numpy()>0
  for coverage in ['all','ge3','independent_all']:
   mask=base.copy()
   if coverage=='ge3':mask &= D.n_subsequent.to_numpy()>=3
   if coverage=='independent_all':mask &= independent
   primary=(coverage=='all' and w!='afl11' and th is not None and not delayed and buf==0)
   kind='strategy' if coverage!='ge3' and w!='afl11' else 'diagnostic'
   result=maker12(D.loc[mask].reset_index(drop=True),subset_sim(sim,mask),'T1',fam,lab+'|'+coverage,
                  primary=primary,kind=kind,extra=ex)
   out.append(dict(label=lab+'|'+coverage,window=w,signal=sig,placement=pl,guard=guard,coverage=coverage,
                   buffer_seconds=buf,delayed=delayed,removed_quote_events=removed,result=result))
  print('done',lab,flush=True)
 C=data('contracts.parquet')
 for sp,z in C.groupby('sport'):
  tr=z[~z.is_forward];te=z[z.is_forward]
  if len(tr) and len(te):
   ov=len(set(tr.game_key)&set(te.game_key));assert ov==0
   assert tr.game_date.max()<te.game_date.min()
   FOLDS.append(dict(track='T1',sport=sp,train_max=str(tr.game_date.max()),test_min=str(te.game_date.min()),game_overlap=ov))
 return dict(cells=out)
