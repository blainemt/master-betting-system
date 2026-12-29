
def prepared_tickets():
 if 'prepared_tickets' in CACHE:return CACHE['prepared_tickets']
 L,T=ticket_data()
 L=L.copy()
 L['tipoff']=L.canonical_tip
 # Use placement time only; missing placement cannot establish causality.
 L=attach_context(L,decision='t')
 L=leg_returns(L)
 # Player-prop steam proxy: Kalshi's own earlier-to-later pregame ask movement is not sharp steam.
 # Add sportsbook crossbook sequences for player props when two observations exist before placement.
 S=data('sportsbook_sequences.parquet').copy()
 S['sb_epoch']=ep(S.sb_ts)
 S=S[np.isfinite(S.sb_epoch)].sort_values('sb_epoch')
 sm={k:z for k,z in S.groupby(['ticker','side'],sort=False)}
 L['prop_sb_move']=np.nan
 for i,r in L.iterrows():
  if not bool(r.is_prop) or pd.isna(r.t):continue
  z=sm.get((r.ticker,r.side))
  if z is None:continue
  z=z[(z.sb_epoch<=r.t)]
  if pd.notna(r.tipoff):z=z[z.sb_epoch<r.tipoff]
  if len(z)>=2 and z.sb_epoch.iloc[-1]>z.sb_epoch.iloc[0]:
   L.at[i,'prop_sb_move']=float(z.sb_fair.iloc[-1]-z.sb_fair.iloc[0])
 CACHE['prepared_tickets']=(L,T)
 return L,T

def ticket_frame(T,L):
 T=T.copy().reset_index(drop=True)
 # Cluster tickets that share any game into connected components.
 parent={}
 def root(x):
  parent.setdefault(x,x)
  while parent[x]!=x:
   parent[x]=parent[parent[x]];x=parent[x]
  return x
 def union(a,b):
  a=root(a);b=root(b)
  if a!=b:parent[b]=a
 games=L.groupby('combo').game_key.apply(lambda x:sorted(set(x))).to_dict()
 for c in T.combo:
  gs=games.get(c,[])
  root('ticket:'+str(c))
  for g in gs:union('ticket:'+str(c),'game:'+str(g))
 T['game_key']=[root('ticket:'+str(c)) for c in T.combo]
 T['games_list']=[games.get(c,[]) for c in T.combo]
 T['stake']=pd.to_numeric(T.stake,errors='coerce')
 T['pnl']=pd.to_numeric(T.pnl,errors='coerce')
 T=T[T.stake.gt(0)&T.pnl.notna()].copy()
 T['profit']=T.pnl/T.stake
 T['payout']=(T.pnl+T.stake)/T.stake
 T['result']=np.where(T.pnl>0,1,-1)
 T['sport']=np.where(T.sports.astype(str).str.contains('NCAAB'),'NCAAB','CORE5')
 T['clv']=np.nan
 return T.reset_index(drop=True)

def money(T):
 if T is None or not len(T):return dict(tickets=0,stake=0.,pnl=0.,roi=None)
 st=float(T.stake.sum());pn=float(T.pnl.sum())
 return dict(tickets=int(len(T)),stake=st,pnl=pn,roi=pn/st if st else None,
   wins=int((T.pnl>0).sum()),losses=int((T.pnl<0).sum()))

def correlation_track():
 L,T=prepared_tickets()
 out={}
 Z=L[L.pregame&L.hit.isin([0,1])&L.ask.between(.01,.999)].copy()
 Z=Z.drop_duplicates(['combo','ticker','side'])
 pairs=[]
 for c,g in Z.groupby('combo',sort=False):
  rows=list(g.itertuples(index=False))
  for a,b in itertools.combinations(rows,2):
   same=a.game_key==b.game_key
   if same and a.player and a.player==b.player and bool(a.is_prop) and bool(b.is_prop):typ='same_player_multi_stat'
   elif same:typ='same_game_other'
   else:typ='different_games_same_slate' if a.game_date==b.game_date else 'different_dates'
   spread=a.pre_spread if same else np.nan
   pairs.append((c,a.game_key if same else 'ticket:'+str(c),max(a.game_date,b.game_date),typ,
      float(a.bust*b.bust),(1-a.ask)*(1-b.ask),
      bool(a.ask>=.8 and b.ask>=.8),spread,
      bool(a.leg_type=='player_yes' and b.leg_type=='player_yes'),
      a.sport if a.sport==b.sport else 'MIXED'))
 P=pd.DataFrame(pairs,columns=['combo','game_key','game_date','pair_type','co_bust','expected','both_high','spread','both_player_yes','sport'])
 if len(P):
  P['excess']=P.co_bust-P.expected
  groups=[(typ,P[P.pair_type==typ]) for typ in sorted(P.pair_type.unique())]
  same=P.pair_type.isin(['same_player_multi_stat','same_game_other'])
  for th in [7.5,10.,12.5,15.]:
   groups.append((f'same_game_spread>={th:g}',P[same&(P.spread>=th)]))
   groups.append((f'same_game_player_yes_spread>={th:g}',P[same&P.both_player_yes&(P.spread>=th)]))
  groups.append(('same_game_spread<7.5',P[same&(P.spread<7.5)]))
  for name,g in groups:
   for scope,z in [('all',g),('both_ask>=0.80',g[g.both_high])]:
    z=z.copy().reset_index(drop=True)
    if not len(z):continue
    # Equal-weight tickets so tickets with many legs do not dominate inference.
    agg=z.groupby('combo',as_index=False).agg(game_key=('game_key','first'),game_date=('game_date','max'),
       co_bust=('co_bust','mean'),expected=('expected','mean'),excess=('excess','mean'),pairs=('excess','size'))
    info=dict(pairs=int(len(z)),tickets=int(len(agg)),observed_co_bust=float(z.co_bust.mean()),
      expected_independent=float(z.expected.mean()),
      excess_pp=float(100*(z.co_bust.mean()-z.expected.mean())),
      ratio=float(z.co_bust.sum()/z.expected.sum()) if z.expected.sum()>0 else None,
      ticket_weighted_observed=float(agg.co_bust.mean()),ticket_weighted_expected=float(agg.expected.mean()))
    record(agg,'T3','T3|tickets|correlation',f'{name}|{scope}','CORE5','Pairs',kind='diagnostic',col='excess',extra=info)
    out[f'{name}|{scope}']=info

 # Same-slate macro correlation across unique legs, including different tickets.
 U=Z.drop_duplicates(['ticker','side']).copy()
 daily=[]
 for day,g in U.groupby('game_date'):
  if len(g)<2:continue
  b=g.bust.to_numpy(float);p=(1-g.ask).to_numpy(float);n=len(g)
  obs=(b.sum()**2-(b**2).sum())/(n*(n-1))
  ex=(p.sum()**2-(p**2).sum())/(n*(n-1))
  daily.append(dict(game_date=day,game_key='slate:'+day,sport='CORE5',legs=n,bust_rate=float(b.mean()),
    expected_bust=float(p.mean()),co_bust=float(obs),expected=float(ex),excess=float(obs-ex)))
 DD=pd.DataFrame(daily)
 if len(DD):
  record(DD,'T3','T3|tickets|correlation','same_slate_unique_legs','CORE5','Pairs',kind='diagnostic',col='excess',
    extra=dict(observed_co_bust=float(DD.co_bust.mean()),expected_independent=float(DD.expected.mean()),
               excess_pp=float(100*DD.excess.mean())))
  out['same_slate_unique_legs']=dict(dates=len(DD),observed_co_bust=float(DD.co_bust.mean()),
    expected_independent=float(DD.expected.mean()),excess_pp=float(100*DD.excess.mean()),
    daily_excess_sd_pp=float(100*(DD.bust_rate-DD.expected_bust).std()))
 return dict(correlations=out,slates=DD.to_dict('records'))

def risk_flags(D):
 D=D.reset_index(drop=True)
 low=np.array([bool(np.isfinite(v) and v<=LOWTOTAL.get(sp,np.nan)) for sp,v in zip(D.sport,D.pre_total)],bool)
 py=D.leg_type.eq('player_yes').to_numpy()
 f={
  'player_yes_spread_7.5':py&(D.pre_spread.to_numpy(float)>=7.5),
  'player_yes_spread_10':py&(D.pre_spread.to_numpy(float)>=10),
  'player_yes_spread_15':py&(D.pre_spread.to_numpy(float)>=15),
  'player_yes_low_total':py&low,
  'steam_against_0.02':D.steam.to_numpy(float)<=-.02,
  'steam_against_0.03':D.steam.to_numpy(float)<=-.03,
  'steam_against_0.05':D.steam.to_numpy(float)<=-.05,
  'ask_0.80_to_0.85':(D.ask.to_numpy(float)>=.80)&(D.ask.to_numpy(float)<.85),
 }
 if 'prop_sb_move' in D:f['player_sportsbook_move_against_0.03']=D.prop_sb_move.to_numpy(float)<=-.03
 return f

def walkforward_track():
 D=kalshi_legs('latest')
 D=D[D.sport.isin(NONSHADOW)].copy().reset_index(drop=True)
 L,T=prepared_tickets()
 TT=ticket_frame(T,L)
 # Exclude tickets containing live legs from the pregame ticket evaluation.
 livecombos=set(L.loc[~L.pregame,'combo'])
 TT['all_pregame']=~TT.combo.isin(livecombos)
 # Ticket decision date: Pacific placement date, otherwise first game date.
 TT['decision_date']=[pd.Timestamp(t,unit='s',tz='UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')
    if pd.notna(t) else d for t,d in zip(TT.placed_t,TT.game_date)]
 # Use the earliest date to ensure training precedes placement and every game on the ticket.
 TT['eval_date']=[min(a,str(b)) for a,b in zip(TT.decision_date,TT.date_min)]

 # Map Kalshi keys to sportsbook gids to enforce overlap checks under both identifiers.
 M=game_mapping()
 mp={(r.sport,r.game_key):str(r.gid) for r in M.itertuples()}
 def ids(sp,g):
  out={str(g)}
  if (sp,g) in mp:out.add(str(sp)+':gid:'+mp[(sp,g)])
  
  return out

 ticket_groups={c:g.copy().reset_index(drop=True) for c,g in L.groupby('combo')}
 folds=[];rows=[];legout=[]
 eligible=TT[TT.all_pregame&TT.sport.ne('NCAAB')].copy()
 for day in sorted(eligible.eval_date.unique()):
  test=eligible[eligible.eval_date==day]
  testids=set()
  for c in test.combo:
   for r in ticket_groups[c].itertuples():testids|=ids(r.sport,r.game_key)
  train=D[D.game_date<day].copy()
  if len(train):
   overlap=np.array([bool(ids(sp,g)&testids) for sp,g in zip(train.sport,train.game_key)])
   removed=int(overlap.sum());train=train.loc[~overlap].reset_index(drop=True)
  else:removed=0
  if len(train)<200 or train.game_date.nunique()<5:continue
  trainids=set()
  for sp,g in train[['sport','game_key']].drop_duplicates().itertuples(index=False):trainids|=ids(sp,g)
  assert not(trainids&testids)
  assert train.game_date.max()<day
  flags=risk_flags(train)
  chosen=[];scores={}
  for name,m in flags.items():
   z=train.loc[m]
   if len(z)>=50 and z.game_key.nunique()>=10:
    excess=float(z.excess_bust.mean());roi=float(z.profit.mean())
    scores[name]=dict(n=int(len(z)),excess_bust=excess,roi=roi)
    if excess>.01 and roi<0:chosen.append(name)
  # Limit to the three strongest training signals to avoid vetoing nearly every long ticket.
  chosen=sorted(chosen,key=lambda n:scores[n]['excess_bust'],reverse=True)[:3]
  folds.append(dict(date=day,train_max=str(train.game_date.max()),train_legs=len(train),
     train_games=int(train.game_key.nunique()),removed_overlap=removed,game_overlap=0,chosen=chosen,scores=scores))
  for r in test.itertuples():
   g=ticket_groups[r.combo]
   ff=risk_flags(g)
   high=g.ask.to_numpy(float)>=.8
   veto=np.zeros(len(g),bool)
   for n in chosen:
    if n in ff:veto|=ff[n]&high
   rec=r._asdict();rec.pop('Index',None)
   rec['veto']=bool(veto.any());rec['vetoed_legs']=int(veto.sum())
   rec['steam_veto']=bool(((g.steam<=-.02).to_numpy()&high).any())
   rec['blowout_veto']=bool((ff['player_yes_spread_10']&high).any())
   rows.append(rec)
   gg=g.copy();gg['veto']=veto;legout.append(gg)

 W=pd.DataFrame(rows)
 if not len(W):return dict(folds=folds,error='No walk-forward tickets')
 W['game_date']=W.eval_date
 base=money(W);kept=money(W[~W.veto]);removed=money(W[W.veto])
 record(W,'T3','T3|tickets|walkforward','baseline','CORE5','Tickets',extra=dict(dollar_metrics=base))
 record(W[~W.veto],'T3','T3|tickets|walkforward','retained','CORE5','Tickets',extra=dict(dollar_metrics=kept))
 record(W[W.veto],'T3','T3|tickets|walkforward','vetoed','CORE5','Tickets',extra=dict(dollar_metrics=removed))
 W['veto_gain']=np.where(W.veto,-W.profit,0.)
 record(W,'T3','T3|tickets|walkforward','veto_gain','CORE5','Tickets',kind='diagnostic',col='veto_gain',
   extra=dict(dollar_gain=float(-removed['pnl'])))
 for name in ['steam_veto','blowout_veto']:
  record(W[~W[name]],'T3','T3|tickets|fixed_filter',name+'|retained','CORE5','Tickets',extra=dict(dollar_metrics=money(W[~W[name]])))
  record(W[W[name]],'T3','T3|tickets|fixed_filter',name+'|vetoed','CORE5','Tickets',extra=dict(dollar_metrics=money(W[W[name]])))
 LG=pd.concat(legout,ignore_index=True)
 LG=LG[LG.hit.isin([0,1])&(LG.ask>=.8)].drop_duplicates(['ticker','side']).reset_index(drop=True)
 veto_record(LG,LG.veto.to_numpy(bool),'T3|tickets|walkforward_legs','learned')
 dec=W[W.game_date=='2026-12-26']
 W.drop(columns=['games_list']).to_parquet(OUT/'walkforward_tickets.parquet',index=False,compression='zstd')
 return dict(baseline=base,retained=kept,vetoed=removed,dollar_gain=float(-removed['pnl']),
   dec26=dict(baseline=money(dec),retained=money(dec[~dec.veto]),vetoed=money(dec[dec.veto])),
   folds=folds,fold_game_overlap=0,
   note='Veto skips the entire original ticket; no replacement ticket price is assumed. Training uses earlier-date real Kalshi board legs.')

def ticket_summary_track():
 L,T=prepared_tickets()
 TT=ticket_frame(T,L)
 out=dict(all=money(TT),source=json.load(open(find('ticket_source.json'))))
 live=set(L.loc[~L.pregame,'combo'])
 out['all_pregame']=money(TT[~TT.combo.isin(live)])
 out['contains_live_or_unknown_timing']=money(TT[TT.combo.isin(live)])
 Z=L[L.pregame&L.hit.isin([0,1])&L.ask.between(.8,.999)].drop_duplicates(['ticker','side']).reset_index(drop=True)
 for scope,z in [('nonshadow',Z[Z.sport!='NCAAB']),('NCAAB',Z[Z.sport=='NCAAB'])]:
  label='CORE5' if scope=='nonshadow' else 'NCAAB'
  for typ in ['player_yes','player_no','game_team','game_total']:
   legrecord(z[z.leg_type==typ],f'T3|real_ticket_legs|{label}',typ,label,typ)
  zz=z[z.steam.notna()].reset_index(drop=True)
  for st in [.02,.03,.05]:
   veto_record(zz,zz.steam<=-st+1e-12,f'T3|real_ticket_legs|{label}|steam',f'against>={st:.2f}',label)
  zz=z[z.prop_sb_move.notna()].reset_index(drop=True)
  for st in [.02,.03,.05]:
   veto_record(zz,zz.prop_sb_move<=-st+1e-12,f'T3|real_ticket_legs|{label}|player_sportsbook_move',f'against>={st:.2f}',label)

 D=L[(L.game_date=='2026-12-26')].copy()
 dec_combos=set(D.combo)
 DT=TT[TT.combo.isin(dec_combos)]
 out['dec26']=money(DT)
 U=D[D.hit.isin([0,1])].drop_duplicates(['ticker','side']).copy()
 out['dec26_coverage']=dict(leg_occurrences=len(D),unique_settled_legs=len(U),
   pregame_occurrences=int(D.pregame.sum()),unique_busted=int((U.hit==0).sum()),
   unique_highprob=int((U.ask>=.8).sum()),unique_highprob_busted=int(((U.ask>=.8)&(U.hit==0)).sum()),
   sportsbook_mapped=int(U.gid.notna().sum()),steam_available=int(U.steam.notna().sum()))
 groups=[]
 for (typ,pre),g in U.groupby(['leg_type','pregame']):
  h=g[g.ask>=.8]
  groups.append(dict(leg_type=typ,pregame=bool(pre),legs=len(g),busts=int(g.bust.sum()),
    highprob_legs=len(h),highprob_busts=int(h.bust.sum()),
    highprob_bust_rate=float(h.bust.mean()) if len(h) else None,
    highprob_expected_bust=float((1-h.ask).mean()) if len(h) else None))
 out['dec26_by_type']=groups
 H=U[(U.ask>=.8)&U.pregame].copy()
 for typ in ['player_yes','player_no','game_team','game_total']:
  z=H[H.leg_type==typ]
  for name,m in [('spread>=10',z.pre_spread>=10),('spread<10',z.pre_spread<10),
                 ('steam_against>=0.02',z.steam<=-.02)]:
   legrecord(z[m],f'T3|dec26|{typ}',name,'CORE5',typ)
 alldec=[]
 for typ in ['player_yes','player_no','game_team','game_total']:
  z=U[(U.leg_type==typ)&(U.ask>=.8)]
  for name,m in [('all',pd.Series(True,index=z.index)),('close_spread>=10',z.close_spread>=10),
                 ('close_spread<10',z.close_spread<10),('opening_spread>=10',z.open_spread>=10),
                 ('closing_steam_against>=0.02',z.steam_close<=-.02),
                 ('closing_steam_available',z.steam_close.notna())]:
   q=z[m]
   alldec.append(dict(leg_type=typ,group=name,legs=int(len(q)),busts=int(q.bust.sum()),
      bust_rate=float(q.bust.mean()) if len(q) else None,
      expected_bust=float((1-q.ask).mean()) if len(q) else None))
 out['dec26_all_timing_diagnostic']=alldec
 out['dec26_coverage']['closing_steam_available']=int(U.steam_close.notna().sum())
 out['dec26_coverage']['tipoff_sources']={str(k):int(v) for k,v in U.tipoff_source.value_counts().items()}
 bust=H[H.hit==0].copy()
 counts=D.groupby(['ticker','side']).size().rename('ticket_occurrences').reset_index()
 bust=bust.merge(counts,on=['ticker','side'],how='left').sort_values('ticket_occurrences',ascending=False)
 cols=['sport','ticker','side','leg_type','ask','ticket_occurrences','open_spread','pre_spread','close_spread','pre_total','steam','injury']
 out['dec26_highprob_busts']=bust[cols].head(40).to_dict('records')
 out['dec26_tickets']=DT[['combo','tag','n_legs','n_miss','stake','pnl','sports']].to_dict('records')
 # Attribute losing tickets by whether they contained a high-probability bust.
 hb=set(D.loc[(D.ask>=.8)&(D.hit==0),'combo'])
 out['dec26_with_highprob_bust']=money(DT[DT.combo.isin(hb)])
 out['dec26_without_highprob_bust']=money(DT[~DT.combo.isin(hb)])
 return out

def track3(s):
 if s in [20,21,22,23,24]:
  sp=['NBA','NFL','NHL','NCAAF','NCAAB'][s-20]
  D=kalshi_legs('latest');D=D[D.sport==sp].reset_index(drop=True)
  blowout_track(D,[sp],sp)
  return dict(audit=CACHE.get(('audit','latest')),sport=sp,legs=len(D))
 if s==25:
  D=kalshi_legs('latest');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  blowout_track(D,NONSHADOW,'CORE5')
  return dict(audit=CACHE.get(('audit','latest')),legs=len(D))
 if s==26:
  D=kalshi_legs('latest');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  pace_track(D);return dict(audit=CACHE.get(('audit','latest')))
 if s==27:
  D=kalshi_legs('latest');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  steam_track(D);return dict(audit=CACHE.get(('audit','latest')))
 if s==28:
  D=kalshi_legs('latest');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  steam_track(D,col='steam_close',timing='closing_diagnostic')
  return dict(note='Closing diagnostic may use sportsbook information after the Kalshi quote; not a pre-placement signal.')
 if s==29:
  D=kalshi_legs('latest');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  injury_track(D);return {}
 if s==30:return correlation_track()
 if s==31:return walkforward_track()
 if s==32:return ticket_summary_track()
 if s==33:
  D=kalshi_legs('early');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  steam_track(D,timing='early_causal')
  for typ in ['player_yes','player_no','game_team','game_total']:
   z=D[D.leg_type==typ]
   legrecord(z,'T3|CORE5|early',typ,'CORE5',typ)
   for th in [7.5,10.,12.5,15.]:
    legrecord(z[z.pre_spread>=th],f'T3|CORE5|early|{typ}',f'spread>={th:g}','CORE5',typ)
  return dict(audit=CACHE.get(('audit','early')))
 if s==34:
  D=kalshi_legs('latest');D=D[D.sport.isin(NONSHADOW)].reset_index(drop=True)
  # One leg per game and type, selected by earliest? Use deterministic contract order independent of outcome.
  U=D.sort_values(['game_key','ticker','side']).drop_duplicates(['game_key','leg_type']).reset_index(drop=True)
  for typ in ['player_yes','player_no','game_team','game_total']:
   z=U[U.leg_type==typ].reset_index(drop=True)
   legrecord(z,'T3|CORE5|one_per_game',typ,'CORE5',typ)
   for th in [7.5,10.,12.5,15.]:
    veto_record(z,z.pre_spread>=th,f'T3|CORE5|one_per_game|{typ}',f'spread>={th:g}')
  for src,z in D.groupby('src'):
   legrecord(z,'T3|CORE5|source',str(src))
  liquid=D[(D.ask-D.bid)<=.03]
  for typ in ['player_yes','player_no','game_team','game_total']:
   legrecord(liquid[liquid.leg_type==typ],'T3|CORE5|liquid',typ,'CORE5',typ)
  return {}
 if s==35:
  D=kalshi_legs('latest')
  N=D[D.sport=='NCAAB'].reset_index(drop=True)
  pace_track(N,'NCAAB');steam_track(N,'NCAAB')
  # Real-ticket steam vetoes, including tickets with some live legs reported separately.
  L,T=prepared_tickets();TT=ticket_frame(T,L)
  out={}
  for name in ['steam_0.02','steam_0.03','steam_0.05','player_blowout_10']:
   flagged=set()
   for c,g in L.groupby('combo'):
    h=g[g.pregame&(g.ask>=.8)]
    if name.startswith('steam'):
     m=h.steam<=-float(name.split('_')[1])
    else:m=(h.leg_type=='player_yes')&(h.pre_spread>=10)
    if m.any():flagged.add(c)
   live=set(L.loc[~L.pregame,'combo'])
   z=TT[~TT.combo.isin(live)&TT.sport.ne('NCAAB')]
   a=z[~z.combo.isin(flagged)];b=z[z.combo.isin(flagged)]
   out[name]=dict(baseline=money(z),retained=money(a),vetoed=money(b))
   record(a,'T3','T3|tickets|all_history_fixed',name+'|retained','CORE5','Tickets',extra=dict(dollar_metrics=money(a)))
   record(b,'T3','T3|tickets|all_history_fixed',name+'|vetoed','CORE5','Tickets',extra=dict(dollar_metrics=money(b)))
  return out
 raise ValueError(s)
