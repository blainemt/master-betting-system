
PROPS=['Receiving','REB','Rushing','PTS','3PM','AST','NHL Points','Passing','Player']

def ticket_data():
 if 'tickets_built' in CACHE:return CACHE['tickets_built']
 L=data('ticket_legs.parquet').copy()
 T=data('tickets.parquet').copy()
 P=data('ticket_times.parquet')[['combo','placed_t']]
 M=data('ticket_preplacement.parquet')
 L['side']=L.side.astype(str).str.lower()
 L['game_key']=L.sport.astype(str)+':'+L.game.astype(str)
 L=L.merge(P,on='combo',how='left')
 if len(M):L=L.merge(M,on=['combo','market_ticker','side'],how='left')
 else:L['injury']=None;L['ticket_quote_t']=np.nan;L['live']=False
 C=data('canonical_tipoff_utc.parquet')
 L=L.merge(C[['sport','game_key','canonical_tip']],on=['sport','game_key'],how='left')
 # Canonical AFL-13 coverage ends Dec 25. For otherwise unmatched ticket games,
 # use the earliest recorded sportsbook start from the staged AFL-14 events.
 M0=game_mapping()
 E0=data('events.parquet')[['sport','gid','start']].copy()
 E0['gid']=E0.gid.astype(str)
 E0=E0.groupby(['sport','gid'],as_index=False).start.min()
 M0=M0.merge(E0,on=['sport','gid'],how='left')
 fallback={(r.sport,r.game_key):r.start for r in M0.itertuples() if pd.notna(r.start)}
 fb=pd.Series([fallback.get((sp,g),np.nan) for sp,g in zip(L.sport,L.game_key)],index=L.index,dtype=float)
 L['tipoff_source']=np.where(L.canonical_tip.notna(),'canonical',np.where(fb.notna(),'sportsbook_start_fallback','missing'))
 L['canonical_tip']=L.canonical_tip.fillna(fb)
 L['ticker']=L.market_ticker.astype(str)
 def fam(r):
  s=str(r.series).upper()
  if 'TEAMTOTAL' in s:return 'TeamTotal'
  if s.endswith('TOTAL'):return 'Total'
  if 'SPREAD' in s:return 'Spread'
  if s.endswith('GAME'):return 'ML'
  if bool(r.is_prop):return 'Player'
  return 'Other'
 L['family']=[fam(r) for r in L.itertuples()]
 L['leg_type']=np.where(L.is_prop.astype(bool),np.where(L.side=='yes','player_yes','player_no'),
                  np.where(L.family.isin(['ML','Spread','TeamTotal']),'game_team','game_total'))
 L['hit']=np.where(L.outcome=='hit',1.,np.where(L.outcome=='miss',0.,np.nan))
 live=L.leg_live_placement.fillna(False).astype(bool)|L.live.fillna(False).astype(bool)|L.timing.eq('in_game')
 after=L.placed_t.notna()&L.canonical_tip.notna()&(L.placed_t>=L.canonical_tip)
 L['pregame']=~live&~after&(L.placed_t.notna()&L.canonical_tip.notna() | L.timing.eq('pregame'))
 L['t']=L.placed_t
 L['player']=np.where(L.is_prop.astype(bool),L.pcode.astype(str),'')
 # Derive player code from ticker when missing.
 miss=L.is_prop.astype(bool)&L.pcode.isna()
 L.loc[miss,'player']=[x.split('-')[2] if len(x.split('-'))>=3 else '' for x in L.loc[miss,'ticker']]
 T=T.merge(P,on='combo',how='left')
 T['game_date']=T.date_max.astype(str)
 CACHE['tickets_built']=(L,T)
 return L,T

def game_mapping():
 if 'mapping' in CACHE:return CACHE['mapping']
 E=data('events.parquet').copy()
 for c in ['sport','gid','event_id']:E[c]=E[c].astype(str)
 A=json.load(open(find('team_aliases.json')));alias=A['alias'];abbr=A['abbr']
 @lru_cache(maxsize=None)
 def codes(sp,c):
  out=set()
  if sp in ['NBA','NHL','NFL','MLB']:
   out.add(str(c))
   for name,v in alias.get(sp,{}).items():
    if v==c and len(name)<=4 and ' ' not in name:out.add(name.upper())
  elif sp in abbr:
   v=abbr[sp].get(c)
   if v:out.add(str(v).upper())
  return tuple(sorted(x for x in out if x))
 idx=collections.defaultdict(list)
 for i,r in E.iterrows():
  ds={str(r.game_date)}
  if pd.notna(r.start):
   for tz in ['America/New_York','America/Los_Angeles']:
    ds.add(pd.Timestamp(float(r.start),unit='s',tz='UTC').tz_convert(tz).strftime('%Y-%m-%d'))
  for d in ds:idx[(r.sport,d)].append(i)
 C=data('canonical_tipoff_utc.parquet')
 L=data('ticket_legs.parquet')[['sport','game','game_date']].copy()
 L['game_key']=L.sport.astype(str)+':'+L.game.astype(str)
 G=pd.concat([C[['sport','game_key','game_date']],L[['sport','game_key','game_date']]],ignore_index=True).drop_duplicates(['sport','game_key'])
 rows=[]
 for r in G.itertuples():
  if ':' not in str(r.game_key):continue
  suffix=str(r.game_key).split(':',1)[1]
  m=re.match(r'^(\d{2}[A-Z]{3}\d{2})(\d{4})?(.+)$',suffix)
  if not m:continue
  try:dd=pd.to_datetime(m.group(1),format='%y%b%d').strftime('%Y-%m-%d')
  except Exception:continue
  teams=m.group(3);hits=set()
  for day in dict.fromkeys([dd,str(r.game_date)]):
   for i in idx.get((r.sport,day),[]):
    e=E.loc[i]
    if any(teams==a+h for a in codes(r.sport,e.away) for h in codes(r.sport,e.home)):
     hits.add(str(e.gid))
  if len(hits)==1:rows.append(dict(sport=r.sport,game_key=r.game_key,gid=next(iter(hits))))
 M=pd.DataFrame(rows,columns=['sport','game_key','gid'])
 K=data('kalshi.parquet')[['sport','game_key','gid']].drop_duplicates(['sport','game_key']).copy()
 K['gid']=K.gid.astype(str)
 M=pd.concat([K,M],ignore_index=True).drop_duplicates(['sport','game_key'])
 CACHE['mapping']=M
 return M

def sb_timeline():
 if 'timeline' in CACHE:return CACHE['timeline']
 B=opening()
 b=B[(B.game_date>='2026-08-01')&B.t.notna()&B.bookmaker.isin(SHARP)].copy()
 H=history()
 h=H[(H.game_date>='2026-08-01')&H.bookmaker.isin(SHARP)].copy()
 cols=['sport','gid','market','bookmaker','line','p1','p2','fair','t','u']
 Q=pd.concat([b[cols],h[cols]],ignore_index=True).drop_duplicates(['sport','gid','market','bookmaker','t'])
 Q=Q[Q.t.notna()].copy()
 # Build sharp reference at each snapshot.
 R=anchor(Q,'default',keys=['sport','gid','market','t'])
 # Consensus fallback for game environment when no sharp book exists.
 allb=B[(B.game_date>='2026-08-01')&B.t.notna()].copy()
 AC=consensus(allb,keys=['sport','gid','market','t'])
 timeline={}
 for name,D in [('sharp',R),('consensus',AC)]:
  mp={}
  for k,z in D.sort_values('t').groupby(K3,sort=False):
   mp[k]=(z.t.to_numpy(float),z.line.to_numpy(float),z.fair.to_numpy(float))
  timeline[name]=mp
 CACHE['timeline']=timeline
 return timeline

def lookup(mp,k,t):
 z=mp.get(k)
 if z is None or not np.isfinite(t):return (np.nan,np.nan,np.nan,np.nan,np.nan,np.nan)
 ts,ls,fs=z
 j=int(np.searchsorted(ts,t,side='right')-1)
 if j<0:return (np.nan,np.nan,np.nan,np.nan,np.nan,np.nan)
 return (ts[0],ls[0],fs[0],ts[j],ls[j],fs[j])

def attach_context(D,decision='t'):
 D=D.copy().reset_index(drop=True)
 if not len(D):return D
 M=game_mapping()
 if 'gid' in D:D=D.drop(columns='gid')
 D=D.merge(M,on=['sport','game_key'],how='left')
 TL=sb_timeline()
 n=len(D)
 fields=['open_spread','open_total','pre_spread','pre_total','close_spread','close_total',
         'steam','steam_close','steam_open_t','steam_pre_t','steam_close_t','pre_total_t','pre_spread_t','open_spread_line','pre_spread_line']
 F={c:np.full(n,np.nan) for c in fields}
 E=data('events.parquet')[['sport','gid','home','away','hs','away_score']].drop_duplicates(['sport','gid']).copy()
 E['gid']=E.gid.astype(str)
 em={(r.sport,r.gid):r for r in E.itertuples()}
 K=data('kalshi.parquet')[['ticker','side','market','line','first']].drop_duplicates(['ticker','side'])
 orient={(str(r.ticker),str(r.side)):(str(r.market),float(r.line),bool(r.first)) for r in K.itertuples()}

 for i,r in enumerate(D.itertuples(index=False)):
  if pd.isna(r.gid):continue
  sp=str(r.sport);gid=str(r.gid);t=float(getattr(r,decision)) if pd.notna(getattr(r,decision)) else np.nan
  tip=float(r.tipoff) if pd.notna(r.tipoff) else np.nan
  for mk,short in [('Spread','spread'),('Total','total')]:
   k=(sp,gid,mk)
   z=lookup(TL['sharp'],k,t)
   if not np.isfinite(z[3]):z=lookup(TL['consensus'],k,t)
   F['open_'+short][i]=abs(z[1]) if short=='spread' else z[1]
   F['pre_'+short][i]=abs(z[4]) if short=='spread' else z[4]
   F['pre_'+short+'_t'][i]=z[3]
   if short=='spread':
    F['open_spread_line'][i]=z[1];F['pre_spread_line'][i]=z[4]
   c=lookup(TL['sharp'],k,tip-1e-3 if np.isfinite(tip) else np.nan)
   if not np.isfinite(c[3]):c=lookup(TL['consensus'],k,tip-1e-3 if np.isfinite(tip) else np.nan)
   F['close_'+short][i]=abs(c[4]) if short=='spread' else c[4]
  o=orient.get((str(r.ticker),str(r.side)))
  if o is None and hasattr(r,'family') and str(r.family) in ['ML','Spread','Total']:
   o=parse_orientation(sp,gid,str(r.ticker),str(r.side),str(r.family),em)
  if o is not None:
   mk,line,first=o;k=(sp,gid,mk)
   z=lookup(TL['sharp'],k,t)
   if np.isfinite(z[3]) and z[3]>z[0]:
    a=shift1k(z[2],sp,mk,z[1],line);b=shift1k(z[5],sp,mk,z[4],line)
    F['steam'][i]=(b-a) if first else (a-b)
    F['steam_open_t'][i]=z[0];F['steam_pre_t'][i]=z[3]
   c=lookup(TL['sharp'],k,tip-1e-3 if np.isfinite(tip) else np.nan)
   if np.isfinite(c[3]) and c[3]>c[0]:
    a=shift1k(c[2],sp,mk,c[1],line);b=shift1k(c[5],sp,mk,c[4],line)
    F['steam_close'][i]=(b-a) if first else (a-b)
    F['steam_close_t'][i]=c[3]
 for c,v in F.items():D[c]=v
 ok=D.steam_pre_t.notna()
 assert (D.loc[ok,'steam_pre_t']<=D.loc[ok,decision]).all()
 return D

def parse_orientation(sp,gid,ticker,side,family,em):
 e=em.get((sp,gid))
 if e is None:return None
 bits=ticker.split('-')
 if len(bits)<3:return None
 suf=bits[-1]
 A=json_aliases()
 def codes(c):
  out=set()
  if sp in ['NBA','NHL','NFL','MLB']:
   out.add(str(c))
   for name,v in A['alias'].get(sp,{}).items():
    if v==c and len(name)<=4 and ' ' not in name:out.add(name.upper())
  elif sp in A['abbr']:
   v=A['abbr'][sp].get(c)
   if v:out.add(str(v).upper())
  return out
 line=np.nan;first=None
 try:
  if family=='Total':line=float(suf)-.5;first=True
  elif family=='ML':
   line=0.
   if suf in codes(e.home):first=True
   elif suf in codes(e.away):first=False
  elif family=='Spread':
   m=re.match(r'^([A-Z]+?)([0-9]+(?:[.][0-9]+)?)$',suf)
   if m:
    c=m.group(1);v=float(m.group(2))-.5
    if c in codes(e.home):line=-v;first=True
    elif c in codes(e.away):line=v;first=False
 except ValueError:return None
 if first is None:return None
 if side=='no':first=not first
 return family,float(line),bool(first)

@lru_cache(maxsize=None)
def json_aliases():
 return json.load(open(find('team_aliases.json')))

def shift1k(p,sp,mk,a,b):
 if not(np.isfinite(p) and np.isfinite(a) and np.isfinite(b)):return np.nan
 if mk=='ML' or abs(a-b)<1e-9:return float(p)
 adv=(a-b) if mk=='Total' else (b-a)
 return float(stats.norm.cdf(stats.norm.ppf(min(max(float(p),1e-5),1-1e-5))+adv/sigma(sp,mk)))

def kalshi_legs(which='latest'):
 key=('kalshi_legs',which)
 if key in CACHE:return CACHE[key]
 C=data('contracts.parquet').copy()
 K=data('canonical_tipoff_utc.parquet')[['sport','game_key','canonical_tip']]
 C=C.merge(K,on=['sport','game_key'],how='inner')
 C=C[C.hit.isin([0,1])&C.sport.isin(CORE)].copy()
 C['side']=C.side.astype(str).str.lower()
 cutoff=pd.Timestamp('2026-12-27',tz='America/Los_Angeles').timestamp()
 parts=[];audit=collections.Counter()
 ci=C.set_index('cid')
 tips=ci.canonical_tip
 f=pq.ParquetFile(find('quote_events.parquet'))
 for batch in f.iter_batches(batch_size=300000,columns=['cid','t','bid','ask','src']):
  q=batch.to_pandas();audit['quote_rows']+=len(q)
  q['tipoff']=q.cid.map(tips)
  q['ask']=q.ask.astype(float)/10000;q['bid']=q.bid.astype(float)/10000
  pre=q.tipoff.notna()&(q.t<q.tipoff)&(q.t<cutoff)
  audit['not_pregame_or_unmapped']+=int((~pre).sum())
  valid=pre&q.ask.between(.02,.98)&q.bid.between(0,.98)&(q.bid<=q.ask)&q.src.isin([0,2,3,4,5])
  q=q[valid].copy()
  if which=='early':
   q=q[q.t<=q.tipoff-3600]
  q=q.sort_values('t',kind='stable').drop_duplicates('cid',keep='first' if which=='early' else 'last')
  parts.append(q)
 Q=pd.concat(parts,ignore_index=True).sort_values('t',kind='stable').drop_duplicates('cid',keep='first' if which=='early' else 'last')
 del parts
 D=Q.drop(columns='tipoff').merge(C,on='cid',how='inner').rename(columns={'canonical_tip':'tipoff'})

 # Add supplemental real Kalshi quotes, including NFL and moneylines.
 X=data('crossbook.parquet',cols=None)
 X=X[['sport','game_key','game_date','ticker','side','family','ask','bid','hit','quote_ts','line' if 'line' in X else 'home_line']].copy()
 X['t']=ep(X.quote_ts)
 X=X.merge(K,on=['sport','game_key'],how='inner').rename(columns={'canonical_tip':'tipoff','family':'family'})
 X=X[(X.t<X.tipoff)&(X.t<cutoff)&X.ask.between(.02,.98)&X.bid.between(0,.98)&(X.bid<=X.ask)&X.hit.isin([0,1])].copy()
 if which=='early':X=X[X.t<=X.tipoff-3600]
 X['src']=9
 cols=['sport','game_key','game_date','ticker','side','family','ask','bid','hit','t','tipoff','src']
 A=data('player_features.parquet').copy()
 A['t']=ep(A.quote_ts)
 AA=A[['sport','game_key','game_date','ticker','side','family','ask','bid','hit','t']].merge(K,on=['sport','game_key'],how='inner').rename(columns={'canonical_tip':'tipoff'})
 AA=AA[(AA.t<AA.tipoff)&(AA.t<cutoff)&AA.ask.between(.02,.98)&AA.bid.between(0,.98)&(AA.bid<=AA.ask)&AA.hit.isin([0,1])].copy()
 if which=='early':AA=AA[AA.t<=AA.tipoff-3600]
 AA['src']=10
 D=pd.concat([D[cols],X[cols],AA[cols]],ignore_index=True)
 D['side']=D.side.astype(str).str.lower()
 D=D.sort_values('t',kind='stable').drop_duplicates(['ticker','side'],keep='first' if which=='early' else 'last')
 D=D[D.ask>=.80-1e-12].copy().reset_index(drop=True)
 D['leg_type']=np.where(D.family.isin(PROPS),np.where(D.side=='yes','player_yes','player_no'),
                 np.where(D.family.isin(['ML','Spread','TeamTotal']),'game_team','game_total'))
 D=attach_context(D)
 feat=['ticker','side','player_key','injury_status','history_date','min_mean10','min_trend','starter_rate10','usage_trend','dnp_rate10','team_pace','team_inj_out','is_b2b','quote_ts']
 A=A[feat].drop_duplicates(['ticker','side'])
 D=D.merge(A,on=['ticker','side'],how='left')
 ft=ep(D.quote_ts)
 # Player features are used only if their recorded quote and historical date precede the decision.
 valid=(ft<=D.t.to_numpy(float))&(D.history_date.notna().to_numpy())&(D.history_date.fillna('9999-12-31').astype(str).to_numpy(dtype=str)<D.game_date.astype(str).to_numpy(dtype=str))
 for c in ['injury_status','min_mean10','min_trend','starter_rate10','usage_trend','dnp_rate10','team_pace','team_inj_out','is_b2b']:
  D.loc[~valid,c]=np.nan
 D=leg_returns(D)
 assert (D.t<D.tipoff).all()
 assert (D.game_date<=MAX).all()
 audit['selected_highprob_legs']=len(D)
 audit['mapped_sportsbook_legs']=int(D.gid.notna().sum())
 audit['causal_steam_legs']=int(D.steam.notna().sum())
 CACHE[key]=D
 CACHE[('audit',which)]=dict(audit)
 return D

def leg_returns(D):
 D=D.copy().reset_index(drop=True)
 D['price']=pd.to_numeric(D.ask,errors='coerce')
 D['cost']=D.price+.07*D.price*(1-D.price)
 D['bust']=1-D.hit
 D['excess_bust']=D.bust-(1-D.price)
 D['payout']=np.where(D.hit==1,1/D.cost,0.)
 D['profit']=np.where(D.hit.isin([0,1])&D.cost.gt(0),D.payout-1,np.nan)
 D['result']=np.where(D.hit==1,1,-1)
 D['clv']=np.nan
 return D

LOWTOTAL={'NBA':220.,'NFL':42.,'NHL':5.5,'NCAAB':140.,'NCAAF':50.,'MLB':8.}

def legrecord(D,family,label,sport='CORE5',market='All',extra=None):
 e={}
 if D is not None and len(D):
  z=D[D.hit.isin([0,1])]
  if len(z):
   ex=meanstats(z,'excess_bust')
   e=dict(bust_rate=float(z.bust.mean()),mean_ask=float(z.ask.mean()),
      excess_bust_pp=float(100*z.excess_bust.mean()),excess_t_game=ex['t_game'],excess_t_date=ex['t_date'])
 if extra:e.update(extra)
 return record(D,'T3',family,label,sport,market,extra=e)

def veto_record(D,mask,family,label,sport='CORE5'):
 D=D.copy().reset_index(drop=True)
 mask=np.asarray(mask,bool)
 legrecord(D[mask],family,label+'|flagged',sport)
 legrecord(D[~mask],family,label+'|retained',sport)
 # Incremental profit per original leg from skipping flagged legs.
 D['veto_gain']=np.where(mask,-D.profit,0.)
 return record(D,'T3',family,label+'|veto_gain',sport,kind='diagnostic',col='veto_gain',
   extra=dict(flagged=int(mask.sum()),flagged_share=float(mask.mean()) if len(D) else None))

def blowout_track(D,sports,label):
 for timing,col in [('opening','open_spread'),('predecision','pre_spread'),('closing_diagnostic','close_spread')]:
  for th in [.80,.85,.90]:
   for typ in ['player_yes','player_no','game_team','game_total']:
    Z=D[(D.ask>=th-1e-12)&(D.leg_type==typ)&D[col].notna()]
    if not len(Z):continue
    fam=f'T3|{label}|blowout|{timing}|{typ}|ask>={th:.2f}'
    legrecord(Z[Z[col]<7.5],fam,'spread<7.5',label,typ)
    for spth in [7.5,10.,12.5,15.]:
     legrecord(Z[Z[col]>=spth],fam,f'spread>={spth:g}',label,typ)

def pace_track(D,label='CORE5'):
 for timing,col in [('opening','open_total'),('predecision','pre_total'),('closing_diagnostic','close_total')]:
  Z=D[D[col].notna()].copy()
  Z['low']=[v<=LOWTOTAL.get(sp,np.nan) for sp,v in zip(Z.sport,Z[col])]
  for th in [.80,.85,.90]:
   for typ in ['player_yes','player_no','game_team','game_total']:
    z=Z[(Z.ask>=th-1e-12)&(Z.leg_type==typ)]
    for low in [True,False]:
     legrecord(z[z.low==low],f'T3|{label}|pace|{timing}|{typ}|ask>={th:.2f}','low_total' if low else 'higher_total',label,typ)
  if timing=='predecision':
   for sp in NONSHADOW:
    z=Z[(Z.sport==sp)&(Z.leg_type=='player_yes')]
    for low in [True,False]:
     legrecord(z[z.low==low],f'T3|{sp}|pace|{timing}|player_yes|ask>=0.80','low_total' if low else 'higher_total',sp,'player_yes')
   z=Z[(Z.leg_type=='player_yes')&(Z.pre_total<Z.open_total)]
   legrecord(z,f'T3|{label}|pace|total_moved_down','player_yes',label,'player_yes')
 # Historical team pace, normalized only against earlier dates.
 P=D[D.team_pace.notna()&(D.leg_type=='player_yes')].copy()
 if len(P):
  flags=pd.Series(False,index=P.index);known=pd.Series(False,index=P.index)
  for sp,z in P.groupby('sport'):
   for day in sorted(z.game_date.unique()):
    prev=z[z.game_date<day].drop_duplicates('game_key')
    if len(prev)<20:continue
    med=prev.team_pace.median()
    ix=z.index[z.game_date==day]
    known.loc[ix]=True;flags.loc[ix]=P.loc[ix,'team_pace']<med
  for low in [True,False]:
   legrecord(P[known&(flags==low)],f'T3|{label}|pace|historical_team_pace','slow' if low else 'fast',label,'player_yes')

def steam_track(D,label='CORE5',col='steam',timing='causal'):
 Z=D[D[col].notna()].copy().reset_index(drop=True)
 for th in [.80,.85,.90]:
  z=Z[Z.ask>=th-1e-12].reset_index(drop=True)
  fam=f'T3|{label}|steam|{timing}|ask>={th:.2f}'
  legrecord(z,fam,'all_with_steam',label)
  legrecord(z[z[col]>-.02],fam,'no_adverse_steam_2pp',label)
  legrecord(z[z[col]>=.02],fam,'favorable_steam>=0.02',label)
  for st in [.02,.03,.05]:
   veto_record(z,z[col]<=-st+1e-12,fam,f'against>={st:.2f}',label)
 for typ in ['game_team','game_total']:
  z=Z[Z.leg_type==typ].reset_index(drop=True)
  for st in [.02,.03,.05]:
   veto_record(z,z[col]<=-st+1e-12,f'T3|{label}|steam|{timing}|{typ}',f'against>={st:.2f}',label)

def injury_track(D,label='CORE5'):
 P=D[D.leg_type.isin(['player_yes','player_no'])].copy()
 inj=P.injury_status.astype(str)
 for name,m in [
  ('injury_questionable_or_day_to_day',inj.isin(['Questionable','Day-To-Day','Doubtful','Out','Limited'])),
  ('injury_not_listed',inj.eq('Not listed')),
  ('minutes_trend_down_3plus',P.min_trend<=-3),
  ('minutes_trend_stable_or_up',P.min_trend>-3),
  ('bench_or_rotation',P.starter_rate10<.5),
  ('regular_starter',P.starter_rate10>=.5),
  ('recent_dnp',P.dnp_rate10>0),
  ('back_to_back',P.is_b2b==1)]:
  for typ in ['player_yes','player_no']:
   legrecord(P[m&(P.leg_type==typ)],f'T3|{label}|player_context|{typ}',name,label,typ)
 # Retrospective mechanism check: final margin is never used as a pre-placement feature.
 E=data('events.parquet')[['sport','gid','hs','away_score']].drop_duplicates(['sport','gid']).copy()
 E['gid']=E.gid.astype(str)
 Z=D.merge(E,on=['sport','gid'],how='left')
 margin=(Z.hs-Z.away_score).abs()
 blow=pd.Series(np.nan,index=Z.index)
 limits={'NBA':15,'NFL':17,'NHL':3,'NCAAF':21,'NCAAB':15,'MLB':5}
 lim=Z.sport.map(limits)
 blow[margin.notna()]=(margin[margin.notna()]>=lim[margin.notna()]).astype(float)
 for typ in ['player_yes','player_no','game_team','game_total']:
  for b in [0,1]:
   legrecord(Z[(Z.leg_type==typ)&(blow==b)],f'T3|{label}|retrospective_final_margin|{typ}',
      'actual_blowout' if b else 'actual_nonblowout',label,typ)
