
def main20():
 audit={}
 M=game_mapping()
 mapping={(str(r.sport),str(r.game_key)):str(r.gid) for r in M.itertuples()}
 C=data('canonical_tipoff_utc.parquet')
 tips={(str(r.sport),str(r.game_key)):float(r.canonical_tip) for r in C.itertuples() if pd.notna(r.canonical_tip)}
 CT=data('contracts.parquet').copy();CT['side']=CT.side.astype(str).str.lower()
 CT=CT[CT.sport.isin(CORE)&CT.hit.isin([0,1])].copy()
 meta_cols=['sport','game_key','game_date','ticker','side','family','hit']
 metas=[CT[meta_cols].copy()];supp=[]
 for n in ['crossbook.parquet','player_features.parquet','kalshi.parquet']:
  X=data(n).copy();X['side']=X.side.astype(str).str.lower()
  if n=='kalshi.parquet':
   X['family']=X.market.astype(str);X['t']=pd.to_numeric(X.t,errors='coerce')
  else:X['t']=ep(X.quote_ts)
  X=X[X.sport.isin(CORE)&X.hit.isin([0,1])].copy()
  metas.append(X[meta_cols]);supp.append(X)
 L0,T0=ticket_data();L0=L0.copy().reset_index(drop=True);L0['side']=L0.side.astype(str).str.lower()
 series_map={'3PT':'3PM','PTS':'PTS','REB':'REB','AST':'AST','SOG':'SOG','GOAL':'Goals','PASSYDS':'Passing','RSHYDS':'Rushing','RUSHYDS':'Rushing','RECYDS':'Receiving','PRA':'PRA'}
 def ticket_family(r):
  if not bool(r.is_prop):return str(r.family)
  s=str(r.series).upper();rest=s[2:] if s.startswith('KX') else s
  if rest.startswith(str(r.sport)):rest=rest[len(str(r.sport)):]
  fam=series_map.get(rest,'Player')
  if r.sport=='NHL' and fam=='PTS':fam='NHL Points'
  return fam
 L0['prop_family']=[ticket_family(r) for r in L0.itertuples()]
 metas.append(L0[['sport','game_key','game_date','ticker','side','prop_family','hit']].rename(columns={'prop_family':'family'}))
 meta=pd.concat(metas,ignore_index=True)
 for c in ['sport','game_key','game_date','ticker','side','family']:meta[c]=meta[c].astype(str)
 meta=meta.drop_duplicates(['ticker','side']).reset_index(drop=True)
 meta['k']=np.arange(len(meta),dtype=np.int32)
 meta['gid']=[mapping.get((sp,g),np.nan) for sp,g in zip(meta.sport,meta.game_key)]
 meta['tipoff']=[tips.get((sp,g),np.nan) for sp,g in zip(meta.sport,meta.game_key)]
 props,P,paudit=build_props20(meta)
 audit.update(paudit);print('props matched',paudit,flush=True)
 ks=set(props)
 idx=meta.loc[meta.k.isin(ks),['ticker','side','k']]
 qparts=[]
 def addq(d):
  d=d[['k','t','bid','ask']].copy();d=d[d.k.notna()]
  d['k']=d.k.astype(np.int32)
  for c in ['t','bid','ask']:d[c]=pd.to_numeric(d[c],errors='coerce').astype(float)
  qparts.append(d)
 cm=CT[['cid','ticker','side']].merge(idx,on=['ticker','side'],how='inner')
 cmap=dict(zip(cm.cid,cm.k))
 f=pq.ParquetFile(find('quote_events.parquet'))
 for batch in f.iter_batches(batch_size=400000,columns=['cid','t','bid','ask','src']):
  q=batch.to_pandas();q=q[q.src.isin([0,2,3,4,5])&q.cid.isin(cmap)].copy()
  q['k']=q.cid.map(cmap);q['ask']=q.ask.astype(float)/10000;q['bid']=q.bid.astype(float)/10000
  addq(q)
 for X in supp:
  addq(X[['ticker','side','t','bid','ask']].merge(idx,on=['ticker','side'],how='inner'))
 Q=pd.concat(qparts,ignore_index=True);del qparts,supp;gc.collect()
 Q=Q[np.isfinite(Q.t)&Q.ask.between(.01,.99)&Q.bid.between(0,.99)&(Q.bid<=Q.ask+1e-12)]
 Q=Q.sort_values(['k','t','ask'],ascending=[True,True,False],kind='stable').drop_duplicates(['k','t'])
 qg={int(k):g for k,g in Q.groupby('k',sort=False)}
 rows=[];ac=collections.Counter()
 for r in meta[meta.k.isin(ks)].itertuples():
  k=int(r.k)
  if not np.isfinite(r.tipoff):ac['matched_without_canonical_tipoff']+=1;continue
  if k not in qg:ac['matched_without_quotes']+=1;continue
  books=props[k]
  for q in qg[k].itertuples():
   t=float(q.t)
   if not(t<r.tipoff and t<CUT):ac['quotes_not_pregame']+=1;continue
   vals=[]
   for book,z in books['books'].items():
    j=int(np.searchsorted(z[0],t,side='right')-1)
    if j>=0:
     bt=float(z[0][j]);assert bt<=t<r.tipoff
     vals.append((book,bt,float(z[1][j]),float(z[2][j])))
   if not vals:ac['quotes_before_any_sportsbook']+=1;continue
   # Contemporaneous consensus: retain books observed within 30 minutes of the latest available sportsbook snapshot.
   latest=max(v[1] for v in vals)
   vals=[v for v in vals if v[1]>=latest-1800]
   fair=float(np.median([v[2] for v in vals]))
   sharp=None
   for b in ['pinnacle','circasports','circa','bookmaker','bookmakereu','lowvig','betonlineag']:
    hitb=[v for v in vals if v[0]==b]
    if hitb:sharp=hitb[0];break
   minvig=sorted(vals,key=lambda v:(v[3],-v[1],v[0]))[0]
   if sharp is None:sharp=minvig
   ask=float(q.ask)
   rows.append(dict(sport=r.sport,game_key=r.game_key,gid=str(r.gid),game_date=r.game_date,ticker=r.ticker,side=r.side,
    family=r.family,player=books['player'],line=books['line'],hit=float(r.hit) if pd.notna(r.hit) else np.nan,
    t=t,tipoff=float(r.tipoff),sb_t=latest,sb_t_min=min(v[1] for v in vals),ask=ask,bid=float(q.bid),
    bid_ask_spread=ask-float(q.bid),cost=ask+.07*ask*(1-ask),sb_consensus_fair=fair,
    sharpest_available_fair=sharp[2],min_vig_book_fair=minvig[2],sharp_book=sharp[0],min_vig_book=minvig[0],
    min_vig=minvig[3],n_books=len(vals)))
 X=pd.DataFrame(rows)
 assert len(X)>0
 assert ((X.sb_t_min<=X.sb_t)&(X.sb_t<=X.t)&(X.t<X.tipoff)).all()
 audit['quote_exclusions']=dict(ac)
 audit['causal_quote_rows']=len(X)
 audit['causal_contract_sides']=int(X[['ticker','side']].drop_duplicates().shape[0])
 audit['causal_by_sport']=X.drop_duplicates(['ticker','side']).sport.value_counts().to_dict()
 audit['age_minutes_quantiles']={str(q):float(((X.t-X.sb_t)/60).quantile(q)) for q in [.1,.25,.5,.75,.9]}
 save16(X,'props20.parquet')

 # Tickets and frozen AFL-19 decisions.
 T=data('tickets19.parquet').copy();L=data('ticket_legs19.parquet').copy()
 G=pd.read_csv(find('all_ticket_gate_decisions.csv'))
 T['combo']=T.combo.astype(str);L['combo']=L.combo.astype(str);G['combo']=G.combo.astype(str)
 assert len(T)==574 and len(G)==574 and T.combo.is_unique and G.combo.is_unique
 T=T.merge(G[['combo','forward265','dec26','enhanced_skip','abcd_skip']],on='combo',validate='one_to_one')
 for c in ['forward265','dec26','enhanced_skip','abcd_skip']:
  assert T[c].isin([True,False]).all();T[c]=T[c].astype(bool)
 parent={}
 def root(x):
  parent.setdefault(x,x)
  while parent[x]!=x:
   parent[x]=parent[parent[x]];x=parent[x]
  return x
 B=pd.read_parquet(find('board19.parquet'),columns=['sport','game_key','gid','game_date'])
 assert (B.game_date.dropna().astype(str).str[:10]<=MAX).all()
 for D in [B,L]:
  for sp,g,gid in D[['sport','game_key','gid']].drop_duplicates().itertuples(index=False):
   a=root('g:'+str(g))
   if pd.notna(gid):
    b=root(str(sp)+':gid:'+str(gid))
    if a!=b:parent[a]=b
 L['cluster_game']=[root('g:'+str(g)) for g in L.game_key]
 groups={c:g for c,g in L.groupby('combo',sort=False)}
 for c in T.combo:
  root('ticket:'+c)
  if c in groups:
   for g in groups[c].cluster_game:
    a=root('ticket:'+c);b=root(g)
    if a!=b:parent[a]=b
 T['cluster_game']=[root('ticket:'+str(c)) for c in T.combo]
 T['sport']=np.where(T.sports.astype(str).str.contains('NCAAB'),'NCAAB','CORE5')
 T['placed_date']=[pd.Timestamp(t,unit='s',tz='UTC').tz_convert('America/Los_Angeles').strftime('%Y-%m-%d') if pd.notna(t) else str(d) for t,d in zip(T.placed_t,T.date_min)]
 T['eval_date']=[min(a,str(b)) for a,b in zip(T.placed_date,T.date_min)]
 T['game_date']=T.eval_date
 T['payout']=T.pnl+T.stake
 T['all_pregame']=[bool(c in groups and groups[c].pregame.fillna(False).astype(bool).all()) for c in T.combo]

 recs=collections.defaultdict(list)
 with gzip.open(find('multipliers20.jsonl.gz'),'rt') as f:
  for line in f:
   z=json.loads(line);assert z['game_date']<=MAX;recs[z['combo']].append(z)
 def priority(z):
  return {'combo_fill':0,'accept_fill':0,'combo_placed':0,'accept_fill_reconstructed':1,'leg_grades':3,'settlement':4,'close':4}.get(z['row_type'],2)
 rf={}
 for n in ['rfq_fills.parquet','rfq_features.parquet']:
  R=pd.read_parquet(find(n))
  for c in ['date','max_game_date']:
   if c in R:assert (R[c].dropna().astype(str).str[:10]<=MAX).all(),(n,c)
  for z in R.to_dict('records'):
   for key in [z.get('combo'),z.get('key')]:
    if isinstance(key,str) and key and key not in rf and pd.notna(z.get('posted_mult')):
     rf[key]=(float(z['posted_mult']),str(z.get('posted_source')))
 pm=[];ps=[]
 for r in T.itertuples():
  m={}
  for z in sorted(recs.get(r.combo,[]),key=priority):
   for k,v in z.items():
    if k not in m:m[k]=v
  v=np.nan;src='missing'
  if 'posted_mult' in m:v=m['posted_mult'];src='posted_mult'
  elif 'prod_ask' in m:v=1/m['prod_ask'];src='1/prod_ask'
  elif 'ask_joint' in m:v=1/m['ask_joint'];src='1/ask_joint'
  elif r.combo in rf:v,src=rf[r.combo];src='rfq_archive:'+src
  elif 'reconstructed_posted' in m:v=m['reconstructed_posted'];src='reconstructed_leg_asks'
  elif r.combo in groups:
   a=pd.to_numeric(groups[r.combo].ask,errors='coerce')
   if len(a)>=int(r.n_legs) and a.between(.000001,1).all():
    p=float(np.prod(a.to_numpy(float)))
    if p>0:v=1/p;src='reconstructed_staged_leg_asks'
  pm.append(float(v));ps.append(src)
 T['posted_mult']=pm;T['posted_source']=ps
 T['n_legs']=pd.to_numeric(T.n_legs,errors='coerce')
 T['n_legs']=T.n_legs.fillna(T.combo.map({c:len(g) for c,g in groups.items()}))
 audit['ticket_multiplier_sources']=T.posted_source.value_counts().to_dict()
 audit['ticket_missing_placement']=int(T.placed_t.isna().sum())
 audit['ticket_duplicate_placement_timestamps']=int(T.loc[T.placed_t.notna()].duplicated(['placed_date','placed_t'],keep=False).sum())
 audit['ticket_leg_counts']=dict(tickets=len(T),legs=len(L),forward=int(T.forward265.sum()),dec26=int(T.dec26.sum()))
 save16(T,'tickets20.parquet')
 save16(L[['combo','leg_idx','sport','game_key','cluster_game','game_date','ticker','side','hit','ask','pregame']].copy(),'ticket_legs20.parquet')
 for n in ['props20.parquet','tickets20.parquet','ticket_legs20.parquet']:
  d=pd.read_parquet(OUT/n)
  for c in ['game_date','date_min','date_max','placed_date','eval_date']:
   if c in d:
    v=d[c].dropna().astype(str).str[:10];bad=int((v>='2026-12-27').sum());assert bad==0
    CHECKS[n+':'+c]=dict(rows=len(d),max=str(v.max()) if len(v) else None,rows_ge_2026_12_27=bad)
 dump(OUT/'stage_audit20.json',dict(audit=audit,checks=CHECKS))
 print(json.dumps(clean(audit)),flush=True)

if __name__=='__main__':main20()
