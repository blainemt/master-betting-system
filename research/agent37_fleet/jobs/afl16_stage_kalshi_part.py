
import unicodedata
PROPS=['Receiving','REB','Rushing','PTS','3PM','AST','NHL Points','Passing','Player','SOG','Goals','PRA']
K3=['sport','gid','market']
CUT=pd.Timestamp('2026-12-27',tz='America/Los_Angeles').timestamp()

def save16(d,n):
 d=d.copy()
 for c in ['game_date','slate_date_ticket','date_min','date_max']:
  if c in d:
   v=d[c].dropna().astype(str).str[:10]
   assert int((v>='2026-12-27').sum())==0,(n,c)
 for c in d:
  if d[c].dtype==object:
   nn=d[c].dropna()
   if len(nn) and isinstance(nn.iloc[0],(list,dict,set)):
    d[c]=d[c].map(lambda x:json.dumps(sorted(x) if isinstance(x,set) else clean(x)) if isinstance(x,(list,dict,set)) else x)
   else:
    types=set(type(x).__name__ for x in nn.head(1000))
    if len(types)>1:d[c]=d[c].map(lambda x:None if pd.isna(x) else str(x))
 d.to_parquet(OUT/n,index=False,compression='zstd')
 print('saved',n,len(d),(OUT/n).stat().st_size,flush=True)

def words16(s):
 if not isinstance(s,str):return []
 s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
 return [w for w in re.sub('[^a-z ]',' ',s).split() if w not in ('jr','sr','ii','iii','iv')]

def implied16(o):
 o=pd.to_numeric(o,errors='coerce').to_numpy(float)
 with np.errstate(all='ignore'):
  return np.where(o<0,-o/(-o+100),np.where(o>0,100/(o+100),np.nan))

def family16(series,isprop=False):
 s=str(series).upper()
 if 'TEAMTOTAL' in s:return 'TeamTotal'
 if s.endswith('TOTAL'):return 'Total'
 if 'SPREAD' in s:return 'Spread'
 if s.endswith('GAME'):return 'ML'
 return 'Player' if isprop else 'Other'

def team_codes(sp,c):
 A=json_aliases();out=set()
 if sp in ['NBA','NHL','NFL','MLB']:
  out.add(str(c))
  for name,v in A['alias'].get(sp,{}).items():
   if v==c and len(name)<=4 and ' ' not in name:out.add(name.upper())
 elif sp in A['abbr']:
  v=A['abbr'][sp].get(c)
  if v:out.add(str(v).upper())
 return out

@lru_cache(maxsize=None)
def codes16(sp,c):return tuple(sorted(team_codes(sp,c)))

def pcode16(ticker):
 b=str(ticker).split('-')
 return b[2] if len(b)>=3 else ''

def prop_line16(ticker):
 b=str(ticker).split('-')
 try:return float(b[-1])-.5 if len(b)>=4 else np.nan
 except:return np.nan

def build_props(meta,em):
 audit=collections.Counter()
 E=data('events.parquet')
 ev={}
 for r in E.itertuples():
  ev[(str(r.sport),str(r.event_id))]=(str(r.gid),str(r.home),str(r.away))
 smap={'player_points':'PTS','player_rebounds':'REB','player_assists':'AST','player_threes':'3PM',
 'player_shots_on_goal':'SOG','player_goals':'Goals','player_pass_yds':'Passing','player_rush_yds':'Rushing',
 'player_reception_yds':'Receiving','player_points_rebounds_assists':'PRA'}
 parts=[]
 f=pq.ParquetFile(find('sharp_event_odds.parquet'))
 for batch in f.iter_batches(batch_size=250000):
  d=batch.to_pandas();audit['sharp_event_odds_rows']+=len(d)
  d=d[d.market.astype(str).str.startswith('player_')].copy()
  audit['player_prop_rows']+=len(d)
  if not len(d):continue
  d['sport']=d.sport.astype(str).str.upper()
  d['t']=ep(d.snapshot_ts);d['ct']=ep(d.commence_time)
  gd=pd.to_datetime(d.ct,unit='s',utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
  ok=d.sport.isin(CORE)&(gd<=MAX)&(d.t<CUT)&(d.t<d.ct)&d.outcome.isin(['Over','Under'])
  audit['excluded_or_nonpregame']+=int((~ok).sum())
  d=d[ok].copy();d['game_date']=gd[ok].to_numpy()
  d['family']=d.market.astype(str).str.replace('_alternate','',regex=False).map(smap)
  d.loc[(d.sport=='NHL')&(d.family=='PTS'),'family']='NHL Points'
  d=d[d.family.notna()&d.player.notna()&d.point.notna()].copy()
  d['imp']=implied16(d.price)
  d=d[d.imp.between(.001,.999)]
  for c in ['sport','event_id','bookmaker','family','outcome','player','game_date']:d[c]=d[c].astype('category')
  parts.append(d[['sport','event_id','bookmaker','family','outcome','player','point','t','imp','game_date']])
 S=pd.concat(parts,ignore_index=True);del parts
 for c in ['sport','event_id','bookmaker','family','outcome','player','game_date']:S[c]=S[c].astype(str)
 audit['bookmakers']=S.bookmaker.value_counts().to_dict()
 keys=['sport','event_id','bookmaker','family','player','point','t']
 O=S[S.outcome=='Over'].groupby(keys,as_index=False).imp.median().rename(columns={'imp':'over'})
 U=S[S.outcome=='Under'].groupby(keys,as_index=False).imp.median().rename(columns={'imp':'under'})
 del S;gc.collect()
 P=O.merge(U,on=keys,how='inner');del O,U
 P=P[(P.over+P.under).between(.95,1.25)].copy()
 P['fair']=P.over/(P.over+P.under)
 audit['two_sided_prop_rows']=len(P)

 # Index contracts by game and family.
 targets=collections.defaultdict(list)
 for r in meta.itertuples():
  if r.family in PROPS and pd.notna(r.gid):
   targets[(str(r.sport),str(r.gid),str(r.family))].append((int(r.k),str(r.ticker),str(r.side)))

 timelines=collections.defaultdict(dict)
 consensus_rows=collections.defaultdict(list)
 matched=set()
 for (sp,eid,fam),g in P.groupby(['sport','event_id','family'],sort=False):
  e=ev.get((str(sp),str(eid)))
  if e is None:continue
  gid,h,aw=e
  tt=targets.get((str(sp),gid,str(fam)))
  if not tt:continue
  teams=list(codes16(str(sp),h))+list(codes16(str(sp),aw))
  players={}
  for pl in g.player.unique():
   w=words16(pl)
   if len(w)<2:continue
   variants={w[0][0]+w[-1],w[0][0]+''.join(w[1:])}
   players[pl]=[re.sub('[^A-Z0-9]','',v.upper()) for v in variants]
  pg={k:z.sort_values('t') for k,z in g.groupby(['player','point'],sort=False)}
  for k,ticker,side in tt:
   pc=pcode16(ticker);line=prop_line16(ticker)
   if not np.isfinite(line):continue
   hits=[]
   for pl,vs in players.items():
    if (pl,line) not in pg:continue
    for team in teams:
     if pc.startswith(team):
      rest=pc[len(team):]
      if any(re.fullmatch(re.escape(v)+r'\d*',rest) for v in vs):
       hits.append(pl);break
   if len(set(hits))!=1:continue
   z=pg[(hits[0],line)]
   matched.add(k)
   for book,bz in z.groupby('bookmaker',sort=False):
    vals=bz.fair.to_numpy(float)
    if side=='no':vals=1-vals
    timelines[k][str(book)]=(bz.t.to_numpy(float),vals)
   audit['matched_contract_sides']+=1
 del P;gc.collect()

 # Existing ticker-level sportsbook sequences; retain as a separate, broader benchmark.
 extra=[]
 for n,tc in [('sportsbook_sequences.parquet','sb_ts'),('crossbook.parquet','sb_ts'),('sportsbook_expanded.parquet','sb_t'),('player_features.parquet',None)]:
  if tc is None:continue
  try:X=data(n)
  except FileNotFoundError:continue
  audit[n+'_rows']=len(X)
  if 'sb_source' in X:audit[n+'_sources']={str(k):int(v) for k,v in X.sb_source.astype(str).value_counts().items()}
  z=X[['sport','game_date','ticker','side','sb_fair']].copy()
  z['t']=ep(X[tc]) if tc=='sb_ts' else pd.to_numeric(X[tc],errors='coerce').to_numpy(float)
  z['source']=X['sb_source'].astype(str) if 'sb_source' in X else n
  extra.append(z)
 X=pd.concat(extra,ignore_index=True)
 X['side']=X.side.astype(str).str.lower()
 X=X[np.isfinite(X.t)&X.sb_fair.between(0,1)&(X.t<CUT)]
 mi={(str(r.ticker),str(r.side)):int(r.k) for r in meta[meta.family.isin(PROPS)].itertuples()}
 X['k']=[mi.get((str(a),str(b)),-1) for a,b in zip(X.ticker,X.side)]
 X=X[X.k>=0].copy()
 audit['supplemental_player_rows']=len(X)
 broad=collections.defaultdict(dict)
 if len(X):
  X=X.groupby(['k','source','t'],as_index=False).sb_fair.median().sort_values('t')
  for (k,src),z in X.groupby(['k','source'],sort=False):
   broad[int(k)][str(src)]=(z.t.to_numpy(float),z.sb_fair.to_numpy(float))
 audit['supplemental_player_contract_sides']=len(broad)
 return dict(timelines),dict(broad),dict(audit)

def prop_move(books,t,tip):
 if not books or not np.isfinite(t):return np.nan,np.nan
 sharp=[];other=[]
 for b,(ts,vs) in books.items():
  j=int(np.searchsorted(ts,min(t,tip) if np.isfinite(tip) else t,side='left')-1)
  if j>=1 and ts[j]>ts[0]:
   item=(float(vs[j]-vs[0]),float(ts[j]))
   if b=='pinnacle':return item
   (sharp if b in SHARP else other).append(item)
 use=sharp if sharp else other
 if not use:return np.nan,np.nan
 return float(np.median([x[0] for x in use])),float(max(x[1] for x in use))

def stage_kalshi():
 audit=collections.Counter()
 M=game_mapping()
 mapping={(str(r.sport),str(r.game_key)):str(r.gid) for r in M.itertuples()}
 E=data('events.parquet').copy()
 for c in ['sport','gid','event_id']:E[c]=E[c].astype(str)
 em={(str(r.sport),str(r.gid)):r for r in E.drop_duplicates(['sport','gid']).itertuples()}
 estart=E.groupby(['sport','gid']).start.min().to_dict()
 C=data('canonical_tipoff_utc.parquet')
 tips={(str(r.sport),str(r.game_key)):float(r.canonical_tip) for r in C.itertuples() if pd.notna(r.canonical_tip)}
 def tipof(sp,g):
  if (sp,g) in tips:return tips[(sp,g)],'canonical'
  gid=mapping.get((sp,g))
  v=estart.get((sp,gid),np.nan)
  return (float(v),'sportsbook_start_fallback') if pd.notna(v) else (np.nan,'missing')

 CT=data('contracts.parquet').copy()
 CT['side']=CT.side.astype(str).str.lower()
 CT=CT[CT.sport.isin(CORE)&CT.hit.isin([0,1])].copy()
 sources=[]
 meta_cols=['sport','game_key','game_date','ticker','side','family','hit']

 # Build unified metadata and integer-indexed quote arrays.
 metas=[CT[meta_cols].copy()]
 supp=[]
 for n in ['crossbook.parquet','player_features.parquet','kalshi.parquet']:
  X=data(n).copy()
  X['side']=X.side.astype(str).str.lower()
  if n=='kalshi.parquet':
   X['family']=X.market.astype(str)
   X['t']=pd.to_numeric(X.t,errors='coerce')
  else:X['t']=ep(X.quote_ts)
  X=X[X.sport.isin(CORE)&X.hit.isin([0,1])].copy()
  metas.append(X[meta_cols])
  supp.append(X)
 L,T=ticket_data()
 L=L.copy().reset_index(drop=True)
 L['side']=L.side.astype(str).str.lower()
 # Restore AFL-15 family to specific prop families for matching.
 series_map={'3PT':'3PM','PTS':'PTS','REB':'REB','AST':'AST','SOG':'SOG','GOAL':'Goals','PASSYDS':'Passing','RSHYDS':'Rushing','RUSHYDS':'Rushing','RECYDS':'Receiving','PRA':'PRA'}
 def ticket_family(r):
  if not bool(r.is_prop):return str(r.family)
  s=str(r.series).upper()
  rest=s[2:] if s.startswith('KX') else s
  if rest.startswith(str(r.sport)):rest=rest[len(str(r.sport)):]
  fam=series_map.get(rest,'Player')
  if r.sport=='NHL' and fam=='PTS':fam='NHL Points'
  return fam
 L['prop_family']=[ticket_family(r) for r in L.itertuples()]
 lm=L[['sport','game_key','game_date','ticker','side','prop_family','hit']].rename(columns={'prop_family':'family'})
 metas.append(lm)
 meta=pd.concat(metas,ignore_index=True)
 for c in ['sport','game_key','game_date','ticker','side','family']:meta[c]=meta[c].astype(str)
 meta=meta.drop_duplicates(['ticker','side']).reset_index(drop=True)
 meta['k']=np.arange(len(meta),dtype=np.int32)
 meta['gid']=[mapping.get((sp,g),np.nan) for sp,g in zip(meta.sport,meta.game_key)]
 tt=[tipof(sp,g) for sp,g in zip(meta.sport,meta.game_key)]
 meta['tipoff']=[x[0] for x in tt];meta['tipoff_source']=[x[1] for x in tt]
 idx=meta[['ticker','side','k']]
 print('metadata',len(meta),flush=True)

 qparts=[]
 def addq(d):
  d=d[['k','t','bid','ask']].copy()
  d=d[d.k.notna()]
  d['k']=d.k.astype(np.int32)
  d['t']=pd.to_numeric(d.t,errors='coerce').astype(float)
  d['bid']=pd.to_numeric(d.bid,errors='coerce').astype(float)
  d['ask']=pd.to_numeric(d.ask,errors='coerce').astype(float)
  tip=meta.tipoff.to_numpy(float)[d.k.to_numpy()]
  ok=np.isfinite(d.t)&(d.t<tip)&(d.t<CUT)&d.ask.between(.01,.99)&d.bid.between(0,.99)&(d.bid<=d.ask+1e-12)
  qparts.append(d.loc[ok].copy())

 cm=CT[['cid','ticker','side']].merge(idx,on=['ticker','side'],how='left')
 cmap=pd.Series(cm.k.to_numpy(),index=cm.cid.to_numpy())
 f=pq.ParquetFile(find('quote_events.parquet'))
 for batch in f.iter_batches(batch_size=400000,columns=['cid','t','bid','ask','src']):
  q=batch.to_pandas();audit['quote_events_rows']+=len(q)
  q=q[q.src.isin([0,2,3,4,5])].copy()
  q['k']=q.cid.map(cmap)
  q['ask']=q.ask.astype(float)/10000;q['bid']=q.bid.astype(float)/10000
  addq(q)
 for n,X in zip(['crossbook','player_features','kalshi'],supp):
  z=X[['ticker','side','t','bid','ask']].merge(idx,on=['ticker','side'],how='left')
  audit[n+'_quote_rows']+=len(z);addq(z)
 del supp;gc.collect()
 Q=pd.concat(qparts,ignore_index=True);del qparts;gc.collect()
 Q=Q.sort_values(['k','t','ask'],ascending=[True,True,False],kind='stable').drop_duplicates(['k','t'],keep='first').reset_index(drop=True)
 audit['unified_pregame_quotes']=len(Q)
 print('quotes',len(Q),flush=True)

 # Sharp game-line timelines, keeping each book separate.
 S=pd.read_parquet(find('sharp_timeline.parquet'))
 audit_dates16(S,'sharp_timeline.parquet')
 S=S[np.isfinite(S.t)&np.isfinite(S.u)&(S.u<=S.t)&(S.t<S.canonical_start)].copy()
 sharp={}
 for key,z in S.sort_values('t').groupby(['sport','gid','market'],sort=False):
  sharp[tuple(map(str,key))]={str(b):(bz.t.to_numpy(float),bz.line.to_numpy(float),bz.fair.to_numpy(float),bz.u.to_numpy(float)) for b,bz in z.groupby('bookmaker',sort=False)}
 del S;gc.collect()

 # Spread context: sharp first, then consensus fallback.
 B=opening()
 bs=B[(B.market=='Spread')&(B.game_date>='2026-08-01')&B.t.notna()&(B.t<B.canonical_start)].copy()
 for c in ['sport','gid','market','bookmaker']:bs[c]=bs[c].astype(str)
 AC=consensus(bs,keys=['sport','gid','market','t'])
 spreads={}
 for (sp,gid,mk),z in AC.sort_values('t').groupby(['sport','gid','market'],sort=False):
  spreads[(str(sp),str(gid))]=(z.t.to_numpy(float),z.line.to_numpy(float))
 del bs,AC;gc.collect()
 CACHE.pop('books.parquet',None);CACHE.pop('O',None)

 def spread_at(sp,gid,t,tip):
  if pd.isna(gid) or not np.isfinite(t):return np.nan,np.nan
  limit=min(t,tip) if np.isfinite(tip) else t
  books=sharp.get((sp,str(gid),'Spread'),{})
  order=['pinnacle']+[b for b in books if b!='pinnacle']
  vals=[]
  for b in order:
   if b not in books:continue
   ts,ls,fs,us=books[b]
   j=int(np.searchsorted(ts,limit,side='left')-1)
   if j>=0:
    if b=='pinnacle':return abs(float(ls[j])),float(ts[j])
    vals.append((float(ls[j]),float(ts[j])))
  if vals:return abs(float(np.median([v[0] for v in vals]))),max(v[1] for v in vals)
  z=spreads.get((sp,str(gid)))
  if z is not None:
   j=int(np.searchsorted(z[0],limit,side='left')-1)
   if j>=0:return abs(float(z[1][j])),float(z[0][j])
  return np.nan,np.nan

 K=data('kalshi.parquet')[['ticker','side','market','line','first']].drop_duplicates(['ticker','side'])
 orient={(str(r.ticker),str(r.side)):(str(r.market),float(r.line),bool(r.first)) for r in K.itertuples()}
 def orientation(r):
  if r.family in PROPS:return None
  o=orient.get((str(r.ticker),str(r.side)))
  if o is None and r.family in ['ML','Spread','Total'] and pd.notna(r.gid):
   o=parse_orientation(str(r.sport),str(r.gid),str(r.ticker),str(r.side),str(r.family),em)
  return o

 def game_series(sp,gid,o):
  if o is None or pd.isna(gid):return None
  mk,line,first=o
  books=sharp.get((str(sp),str(gid),str(mk)))
  if not books:return None
  # Build a timeline at every sharp snapshot. Prefer Pinnacle when it has two observations.
  events=np.unique(np.concatenate([v[0] for v in books.values()]))
  per={}
  for b,(ts,ls,fs,us) in books.items():
   p=shift(fs,str(sp),str(mk),ls,np.full(len(ls),line))
   if not first:p=1-p
   per[b]=(ts,p-p[0])
  moves=np.full(len(events),np.nan)
  for j,t in enumerate(events):
   if 'pinnacle' in per:
    ts,mv=per['pinnacle'];i=int(np.searchsorted(ts,t,side='right')-1)
    if i>=1:
     moves[j]=mv[i];continue
   vals=[]
   for b,(ts,mv) in per.items():
    if b=='pinnacle':continue
    i=int(np.searchsorted(ts,t,side='right')-1)
    if i>=1:vals.append(mv[i])
   if vals:moves[j]=float(np.median(vals))
  return events,moves

 props,broad,paudit=build_props(meta,em)
 audit['props']=paudit
 print('props',paudit,flush=True)

 def prop_series(books):
  if not books:return None
  events=np.unique(np.concatenate([v[0] for v in books.values()]))
  mv=np.full(len(events),np.nan)
  for j,t in enumerate(events):
   mv[j]=prop_move(books,float(t)+1e-6,np.inf)[0]
  return events,mv

 series={};game_cache={}
 for r in meta.itertuples():
  if r.family in PROPS:
   z=prop_series(props.get(int(r.k)))
  else:
   o=orientation(r)
   ck=(str(r.sport),str(r.gid),o)
   if ck not in game_cache:game_cache[ck]=game_series(r.sport,r.gid,o)
   z=game_cache[ck]
  if z is not None:series[int(r.k)]=z
 print('steam series',len(series),flush=True)

 def at(z,t):
  if z is None or not np.isfinite(t):return np.nan,np.nan
  ts,mv=z
  j=int(np.searchsorted(ts,t,side='left')-1)
  if j<0:return np.nan,np.nan
  return float(mv[j]),float(ts[j])

 # Player features and schedule-derived back-to-backs.
 A=data('player_features.parquet').copy()
 A['ft']=ep(A.quote_ts)
 A=A[A.family.isin(PROPS)].copy()
 A['player']=[pcode16(t) for t in A.ticker]
 feat={}
 for key,z in A.sort_values('ft').groupby(['sport','game_key','player'],sort=False):
  feat[tuple(map(str,key))]=z

 team_days=collections.defaultdict(set)
 for r in E.drop_duplicates(['sport','gid']).itertuples():
  day=str(r.game_date)
  if pd.notna(r.start):
   day=pd.Timestamp(float(r.start),unit='s',tz='UTC').tz_convert('America/New_York').strftime('%Y-%m-%d')
  team_days[str(r.sport)].add((str(r.home),day))
  team_days[str(r.sport)].add((str(r.away),day))

 def player_context(sp,g,gid,ticker,t,day):
  pc=pcode16(ticker)
  starter=np.nan;b2b=np.nan;minutes=np.nan;ft=np.nan
  z=feat.get((str(sp),str(g),pc))
  if z is not None and np.isfinite(t):
   zz=z[(z.ft<t)&z.history_date.notna()]
   if len(zz):
    zz=zz[zz.history_date.astype(str)<str(day)]
   if len(zz):
    a=zz.iloc[-1]
    starter=float(a.starter_rate10) if pd.notna(a.starter_rate10) else np.nan
    b2b=float(a.is_b2b) if pd.notna(a.is_b2b) else np.nan
    minutes=float(a.min_mean10) if pd.notna(a.min_mean10) else np.nan
    ft=float(a.ft)
  if not np.isfinite(b2b) and pd.notna(gid):
   e=em.get((str(sp),str(gid)))
   if e is not None:
    hits=[]
    for team in [str(e.home),str(e.away)]:
     for c in codes16(str(sp),team):
      if pc.startswith(c):hits.append((len(c),team))
    if hits:
     team=sorted(hits,reverse=True)[0][1]
     gd=str(e.game_date)
     if pd.notna(e.start):gd=pd.Timestamp(float(e.start),unit='s',tz='UTC').tz_convert('America/New_York').strftime('%Y-%m-%d')
     prev=(pd.Timestamp(gd)-pd.Timedelta(days=1)).strftime('%Y-%m-%d')
     b2b=float((team,prev) in team_days[str(sp)])
  return starter,b2b,minutes,ft

 # Quote index boundaries.
 qk=Q.k.to_numpy(np.int32);qt=Q.t.to_numpy(float);qa=Q.ask.to_numpy(float);qb=Q.bid.to_numpy(float)
 starts=np.searchsorted(qk,np.arange(len(meta)),side='left')
 ends=np.searchsorted(qk,np.arange(len(meta)),side='right')

 board=[]
 for r in meta.itertuples():
  k=int(r.k);a,b=int(starts[k]),int(ends[k])
  if b<=a or r.hit not in [0,1]:continue
  # Match AFL-15: latest valid pregame quote, then retain asks >= .80.
  j=b-1
  while j>=a and not (.02<=qa[j]<=.98):j-=1
  if j<a or qa[j]<.80-1e-12:continue
  t=float(qt[j]);sp=str(r.sport);g=str(r.game_key)
  mv,st=at(series.get(k),t)
  spread,spreadt=spread_at(sp,r.gid,t,float(r.tipoff))
  isprop=r.family in PROPS
  starter=b2b=minutes=ft=np.nan
  bm=np.nan;bt=np.nan
  if isprop:
   starter,b2b,minutes,ft=player_context(sp,g,r.gid,r.ticker,t,r.game_date)
   bm,bt=prop_move(broad.get(k),t,float(r.tipoff))
  board.append(dict(sport=sp,game_key=g,game_date=str(r.game_date),ticker=str(r.ticker),side=str(r.side),
   family=str(r.family),hit=float(r.hit),gid=r.gid,tipoff=float(r.tipoff),tipoff_source=r.tipoff_source,
   t=t,ask=float(qa[j]),bid=float(qb[j]),steam=mv,steam_t=st,pre_spread=spread,pre_spread_t=spreadt,
   starter_rate10=starter,is_b2b=b2b,min_mean10=minutes,feature_t=ft,broad_prop_move=bm,broad_prop_t=bt,
   player=pcode16(r.ticker) if isprop else '',
   leg_type=('player_yes' if r.side=='yes' else 'player_no') if isprop else
      ('game_team' if r.family in ['ML','Spread','TeamTotal'] else 'game_total')))
 BD=leg_returns(pd.DataFrame(board))
 print('board',len(BD),flush=True)

 # Ticket legs at actual placement time.
 mk={(str(r.ticker),str(r.side)):int(r.k) for r in meta.itertuples()}
 L=L.drop_duplicates(['combo','ticker','side']).sort_values(['combo','leg_idx'],kind='stable').reset_index(drop=True)
 rows=[]
 for r in L.itertuples():
  sp=str(r.sport);g=str(r.game_key);gid=mapping.get((sp,g),np.nan)
  tip=float(r.canonical_tip) if pd.notna(r.canonical_tip) else np.nan
  t=float(r.placed_t) if pd.notna(r.placed_t) else np.nan
  k=mk.get((str(r.ticker),str(r.side)))
  confirmed=bool(np.isfinite(t) and np.isfinite(tip) and t<tip and not (
    bool(r.leg_live_placement) if pd.notna(r.leg_live_placement) else False) and not (
    bool(r.live) if pd.notna(r.live) else False) and str(r.timing)!='in_game')
  mv=st=spread=spreadt=starter=b2b=minutes=ft=bm=bt=np.nan
  if confirmed:
   mv,st=at(series.get(k),t)
   spread,spreadt=spread_at(sp,gid,t,tip)
   if bool(r.is_prop):
    starter,b2b,minutes,ft=player_context(sp,g,gid,r.ticker,t,r.game_date)
    bm,bt=prop_move(broad.get(k),t,tip)
  rows.append(dict(combo=str(r.combo),leg_idx=int(r.leg_idx),sport=sp,game_key=g,game_date=str(r.game_date),
   ticker=str(r.ticker),side=str(r.side),family=str(r.prop_family),hit=float(r.hit) if pd.notna(r.hit) else np.nan,
   gid=gid,tipoff=tip,tipoff_source=str(r.tipoff_source),t=t,ask=float(r.ask) if pd.notna(r.ask) else np.nan,
   steam=mv,steam_t=st,pre_spread=spread,pre_spread_t=spreadt,starter_rate10=starter,is_b2b=b2b,
   min_mean10=minutes,feature_t=ft,broad_prop_move=bm,broad_prop_t=bt,
   player=(str(r.player) if str(r.player) not in ['','nan','None'] else pcode16(r.ticker)) if bool(r.is_prop) else '',
   leg_type=str(r.leg_type),pregame=confirmed))
 TL=leg_returns(pd.DataFrame(rows))
 T=T.copy();T['combo']=T.combo.astype(str)
 assert len(T)==574 and T.combo.nunique()==574
 for name,D in [('board',BD),('tickets',TL)]:
  for c in ['steam_t','pre_spread_t','feature_t','broad_prop_t']:
   ok=D[c].notna()
   assert (D.loc[ok,c]<D.loc[ok,'t']).all(),(name,c)
 save16(BD,'board16.parquet');save16(TL,'ticket_legs16.parquet');save16(T,'tickets16.parquet')

 # Track 3: first qualifying quote for each threshold, spread filter and price bucket.
 trades=[]
 buckets=[('all',.05,.95),('0.05-0.25',.05,.25),('0.25-0.50',.25,.50),('0.50-0.80',.50,.80),('0.80-0.95',.80,.95)]
 for r in meta.itertuples():
  k=int(r.k);z=series.get(k)
  if z is None or r.hit not in [0,1]:continue
  a,b=int(starts[k]),int(ends[k])
  if b<=a:continue
  ts=qt[a:b];asks=qa[a:b];bids=qb[a:b];spds=asks-bids
  st,mv=z
  jj=np.searchsorted(st,ts,side='left')-1
  moves=np.where(jj>=0,mv[np.maximum(jj,0)],np.nan)
  if not np.any(moves>=.02-1e-12):continue
  close_mid=float((asks[-1]+bids[-1])/2);close_t=float(ts[-1])

  def emit(j,th,sf,bucket,execution,signal_j):
   ask=float(asks[j]);t=float(ts[j])
   cost=ask+.07*ask*(1-ask)
   hit=float(r.hit)
   payout=hit/cost
   clv=close_mid-(ask+float(bids[j]))/2 if close_t>t else np.nan
   trades.append((str(r.sport),str(r.game_key),str(r.game_date),str(r.ticker),str(r.side),str(r.family),
    th,sf,bucket,execution,t,float(ts[signal_j]),float(st[jj[signal_j]]),float(r.tipoff),
    ask,float(bids[j]),float(moves[signal_j]),hit,cost,payout,payout-1,clv,
    close_mid-cost if close_t>t else np.nan,close_mid/cost-1 if close_t>t else np.nan))

  for th in [.02,.03,.04,.05]:
   for sf in [.03,.05]:
    base=(moves>=th-1e-12)&(spds<=sf+1e-12)&(asks>=.05-1e-12)&(asks<=.95+1e-12)
    if not base.any():continue
    for bi,(bucket,lo,hi) in enumerate(buckets):
     upper=(asks<=hi+1e-12) if bucket in ['all','0.80-0.95'] else (asks<hi-1e-12)
     mask=base&(asks>=lo-1e-12)&upper
     w=np.flatnonzero(mask)
     if not len(w):continue
     j=int(w[0])
     emit(j,th,sf,bucket,'contemporaneous',j)
     for execution,delay in [('next',0),('delay5',300),('delay15',900)]:
      dj=j+1 if delay==0 else int(np.searchsorted(ts,ts[j]+delay,side='left'))
      if dj<=j:dj=j+1
      if dj>=len(ts):continue
      if not(.05-1e-12<=asks[dj]<=.95+1e-12 and spds[dj]<=sf+1e-12):continue
      emit(dj,th,sf,bucket,execution,j)
 cols=['sport','game_key','game_date','ticker','side','family','threshold','spread_filter','bucket','execution','t','signal_t','steam_t','tipoff',
 'ask','bid','steam','hit','cost','payout','profit','clv','exec_clv','close_ev']
 TR=pd.DataFrame(trades,columns=cols)
 TR['result']=np.where(TR.hit==1,1,-1)
 assert ((TR.steam_t<TR.signal_t)&(TR.signal_t<TR.tipoff)&(TR.t<TR.tipoff)).all()
 save16(TR,'kalshi_trades16.parquet')
 audit['metadata_contracts']=len(meta);audit['contracts_with_steam_series']=len(series)
 return dict(audit)

def audit_dates16(d,n):
 v=d.game_date.dropna().astype(str).str[:10]
 bad=int((v>='2026-12-27').sum());assert bad==0
 CHECKS[n+':game_date']=dict(rows=len(d),max=str(v.max()) if len(v) else None,rows_ge_2026_12_27=bad)
