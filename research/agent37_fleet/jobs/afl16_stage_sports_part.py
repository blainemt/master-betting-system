
import unicodedata
PROPS=['Receiving','REB','Rushing','PTS','3PM','AST','NHL Points','Passing','Player']
K3=['sport','gid','market']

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
    d[c]=d[c].map(lambda x:json.dumps(clean(x)) if isinstance(x,(list,dict)) else (json.dumps(sorted(x)) if isinstance(x,set) else x))
 d.to_parquet(OUT/n,index=False,compression='zstd')
 print('saved',n,len(d),(OUT/n).stat().st_size,flush=True)

def catread(p,cols=None):
 t=pq.read_table(p,columns=cols)
 d=t.to_pandas(strings_to_categorical=True) if False else t.to_pandas()
 for c in d:
  if pa.types.is_string(t.schema.field(c).type) or pa.types.is_large_string(t.schema.field(c).type):
   d[c]=d[c].astype('category')
 return d

def audit_dates(d,n):
 for c in ['game_date','slate_date_ticket','date_min','date_max']:
  if c in d:
   v=d[c].dropna().astype(str).str[:10]
   bad=int((v>='2026-12-27').sum())
   assert bad==0,(n,c,bad)
   old=CHECKS.get(n+':'+c,dict(rows=0,max=None,rows_ge_2026_12_27=0))
   mx=str(v.max()) if len(v) else None
   CHECKS[n+':'+c]=dict(rows=old['rows']+len(d),max=max([x for x in [old['max'],mx] if x] or [None]) if (old['max'] or mx) else None,rows_ge_2026_12_27=0)
 if 'sport' in d:
  assert set(d.sport.dropna().astype(str).unique())<=set(CORE),(n,set(d.sport.dropna().astype(str).unique()))

def load_all_sports():
 B=normalize(data('books.parquet'))
 audit_dates(B,'books.parquet')
 E=data('events.parquet').copy()
 for c in ['sport','gid','event_id']:E[c]=E[c].astype(str)
 audit_dates(E,'events.parquet')
 cols=['sport','gid','game_date','market','bookmaker','line','p1','p2','t','u','fair','canonical_start']
 U=pd.read_parquet(find('updates.parquet'))
 for c in ['sport','event_id','bookmaker','market']:U[c]=U[c].astype(str)
 audit_dates(U,'updates.parquet')
 B=B.merge(U[['sport','event_id','t','bookmaker','market','u']].drop_duplicates(['sport','event_id','t','bookmaker','market']),
   on=['sport','event_id','t','bookmaker','market'],how='left')
 del U
 G=B[B.canonical_start.notna()].groupby(['sport','gid']).canonical_start.min().rename('base_start').reset_index()
 # Tighten sportsbook starts with canonical Kalshi tipoffs where mapped.
 M=game_mapping()
 C=data('canonical_tipoff_utc.parquet')[['sport','game_key','canonical_tip']]
 MC=M.merge(C,on=['sport','game_key']).groupby(['sport','gid']).canonical_tip.min().rename('kalshi_tip').reset_index()
 G=G.merge(MC,on=['sport','gid'],how='outer')
 G['tip']=G[['base_start','kalshi_tip']].min(axis=1)
 G=G[['sport','gid','tip']]

 EM=pd.concat([B[['sport','event_id','gid','game_date']],E[['sport','event_id','gid','game_date']]],ignore_index=True).drop_duplicates(['sport','event_id'])
 parts=[]
 b=B[B.bookmaker.isin(SHARP+SOFT_EXT)][cols].copy()
 b['source_kind']='books'
 parts.append(b)
 audit=collections.Counter()
 for p in sorted(IN.rglob('pairs_*.parquet')):
  suffix=p.name.split('_')[1]
  up=find('updates_'+suffix)
  d=pd.read_parquet(p,columns=['sport','event_id','t','bookmaker','market','line','game_date','start','p1','p2'])
  for c in ['sport','event_id','t','bookmaker','market']:
   if c!='t':d[c]=d[c].astype(str)
  audit_dates(d,p.name)
  audit['raw_pair_rows']+=len(d)
  d=d[d.bookmaker.isin(SHARP+SOFT_EXT)].copy()
  u=pd.read_parquet(up)
  for c in ['sport','event_id','bookmaker','market']:u[c]=u[c].astype(str)
  audit_dates(u,up.name)
  u=u[u.bookmaker.isin(SHARP+SOFT_EXT)].copy()
  m=u.market_u.to_numpy(float);bk=u.book_u.to_numpy(float)
  u['u']=np.where(np.isfinite(m),m,bk)
  u['t']=u.t.astype(float)
  u=u.sort_values('u',na_position='first').drop_duplicates(['sport','event_id','t','bookmaker','market'])
  d['t']=d.t.astype(float)
  d=d.merge(u[['sport','event_id','t','bookmaker','market','u']],on=['sport','event_id','t','bookmaker','market'],how='left')
  del u
  d=d.drop(columns='game_date').merge(EM,on=['sport','event_id'],how='inner')
  d['canonical_start']=pd.to_numeric(d.start,errors='coerce')
  d['p1']=d.p1.astype(float);d['p2']=d.p2.astype(float)
  d['fair']=d.p1/(d.p1+d.p2)
  d['source_kind']='history'
  d=d[cols+['source_kind']]
  parts.append(d)
  del d
  gc.collect()
  print('loaded',p.name,flush=True)
 H=pd.concat(parts,ignore_index=True);del parts;gc.collect()
 for c in ['sport','gid','game_date','market','bookmaker','source_kind']:H[c]=H[c].astype(str)
 H=H.merge(G,on=['sport','gid'],how='left')
 H['canonical_start']=H[['canonical_start','tip']].min(axis=1)
 H=H.drop(columns='tip')
 audit['combined_rows']=len(H)
 H=H[H.t.notna()&H.canonical_start.notna()&(H.t<H.canonical_start)&H.line.notna()&
     H.p1.between(.001,.999)&H.p2.between(.001,.999)].copy()
 H.loc[~(np.isfinite(H.u)&(H.u<=H.t)),'u']=np.nan
 H['_bal']=(H.fair-.5).abs()
 H['_hasu']=H.u.notna()
 H=H.sort_values(['sport','gid','market','t','bookmaker','_hasu','_bal','line'],ascending=[True,True,True,True,True,False,True,True],kind='stable')
 H=H.drop_duplicates(['sport','gid','market','t','bookmaker']).drop(columns=['_bal','_hasu'])
 audit['pregame_deduplicated_rows']=len(H)
 for c in ['sport','gid','game_date','market','bookmaker','source_kind']:H[c]=H[c].astype('category')
 gc.collect()
 return H,B,dict(audit)

def fast_anchor(F):
 keys=K3+['t']
 S=F[F.bookmaker.isin(SHARP)].copy()
 if not len(S):return pd.DataFrame(columns=keys+['ref_line','ref_fair','ref_u','ref_book'])
 pin=S[S.bookmaker=='pinnacle'][keys].drop_duplicates()
 pin['_pin']=1
 S=S.merge(pin,on=keys,how='left')
 S=S[S._pin.isna()|(S.bookmaker=='pinnacle')].drop(columns='_pin')
 cnt=S.groupby(keys+['line'],sort=False,observed=True).size().rename('cnt').reset_index()
 med=S.groupby(keys,sort=False,observed=True).line.median().rename('med').reset_index()
 cnt=cnt.merge(med,on=keys,how='left')
 cnt['dist']=(cnt.line-cnt['med']).abs()
 cnt=cnt.sort_values(keys+['cnt','dist','line'],ascending=[True]*len(keys)+[False,True,True],kind='stable')
 chosen=cnt.drop_duplicates(keys)[keys+['line']]
 Z=S.merge(chosen,on=keys+['line'],how='inner')
 a=Z.groupby(keys,sort=False,observed=True).agg(ref_line=('line','first'),ref_fair=('fair','median'),
    ref_u=('u','min'),ref_book=('bookmaker','first')).reset_index()
 return a

def lag_labels(x):
 x=np.abs(np.asarray(x,float))
 return np.select([x<1e-8,np.isclose(x,.5),x>=1-1e-8],['same_line','half_point','full_point_or_more'],default='other_fraction')

def stage_sports():
 H,B,audit=load_all_sports()
 E=data('events.parquet')[['sport','gid','hs','away_score']].copy()
 E['sport']=E.sport.astype(str);E['gid']=E.gid.astype(str)
 E=E.drop_duplicates(['sport','gid'])
 # Export sharp timeline for Kalshi staging.
 recent=H[(H.game_date.astype(str)>='2026-08-01')&H.bookmaker.isin(SHARP)].copy()
 for c in ['sport','gid','game_date','market','bookmaker']:recent[c]=recent[c].astype(str)
 # Sharp timeline is constructed independently by the Kalshi staging job.
 del recent;gc.collect()

 out=[];aud2=collections.Counter()
 for sp in CORE:
  for mk in ['Total','Spread']:
   Q=H[(H.sport==sp)&(H.market==mk)].copy()
   if not len(Q):continue
   for c in ['sport','gid','game_date','market','bookmaker','source_kind']:Q[c]=Q[c].astype(str)
   Q=Q.reset_index(drop=True)
   F=Q[np.isfinite(Q.u)&(Q.u<=Q.t)&((Q.t-Q.u)<=600)].copy()
   aud2['quotes']+=len(Q);aud2['fresh_quotes']+=len(F)
   A=fast_anchor(F)
   S=F[F.bookmaker.isin(SOFT_EXT)].merge(A,on=K3+['t'],how='inner')
   S=S[(np.abs(S.u-S.ref_u)<=600)].copy()
   if not len(S):continue
   # Leave-one-out peer median among standard soft books.
   peers=F[F.bookmaker.isin(SOFT)][K3+['t','bookmaker','line','fair']].merge(A[K3+['t','ref_line']],on=K3+['t'],how='inner')
   peers['pf']=shift(peers.fair.to_numpy(float),sp,mk,peers.line.to_numpy(float),peers.ref_line.to_numpy(float))
   piv=peers.pivot_table(index=K3+['t'],columns='bookmaker',values='pf',aggfunc='first')
   # Compute peer median only for rows that could qualify, later.
   rp=shift(S.ref_fair.to_numpy(float),sp,mk,S.ref_line.to_numpy(float),S.line.to_numpy(float))
   sides=[]
   for first in [True,False]:
    z=S.copy();z['first']=first
    z['price']=z.p1 if first else z.p2
    z['sharp_p']=rp if first else 1-rp
    z['edge']=z.sharp_p-z.price
    lag=(z.ref_line-z.line) if mk=='Total' else (z.line-z.ref_line)
    z['line_lag']=lag if first else -lag
    sides.append(z[z.edge>=.02-1e-12])
   Z=pd.concat(sides,ignore_index=True)
   del sides
   if not len(Z):continue
   Z=Z.merge(E,on=['sport','gid'],how='inner')
   Z=Z[Z.hs.notna()&Z.away_score.notna()].copy()
   # Peer anomaly calculation.
   if len(piv):
    idx=pd.MultiIndex.from_frame(Z[K3+['t']])
    vals=piv.reindex(idx).to_numpy(float,copy=True)
    bc={b:i for i,b in enumerate(piv.columns)}
    for i,b in enumerate(Z.bookmaker):
     j=bc.get(b)
     if j is not None:vals[i,j]=np.nan
    Z['peer_n']=np.isfinite(vals).sum(axis=1)
    Z['peer_fair']=np.nan
    has=Z.peer_n.to_numpy()>0
    if has.any():Z.loc[has,'peer_fair']=np.nanmedian(vals[has],axis=1)
   else:
    Z['peer_n']=0;Z['peer_fair']=np.nan

   sh=F[F.bookmaker.isin(SHARP)][K3+['t','bookmaker','line','fair']].merge(A[K3+['t','ref_line','ref_book']],on=K3+['t'],how='inner')
   sh=sh[(sh.bookmaker!=sh.ref_book)&(sh.ref_book=='pinnacle')].copy()
   sh['sf']=shift(sh.fair.to_numpy(float),sp,mk,sh.line.to_numpy(float),sh.ref_line.to_numpy(float))
   other=sh.groupby(K3+['t'],as_index=False).sf.median()
   Z=Z.merge(other,on=K3+['t'],how='left')
   soft_ref=shift(Z.fair.to_numpy(float),sp,mk,Z.line.to_numpy(float),Z.ref_line.to_numpy(float))
   over=Z.p1+Z.p2-1
   Z['anomaly']=((Z.edge>.15)|(over<-.01)|(over>.15)|
      ((Z.line-Z.ref_line).abs()/sigma(sp,mk)>.35)|
      ((Z.peer_n>=2)&((soft_ref-Z.peer_fair).abs()>.08))|
      (np.isfinite(Z.sf)&((Z.sf-Z.ref_fair).abs()>.08))).astype(bool)
   Z['book']=Z.bookmaker
   Z['lag_type']=lag_labels(Z.line_lag)
   Z=Z.sort_values(['t','edge','book','first'],ascending=[True,False,True,False],kind='stable').reset_index(drop=True)

   # Select first qualifying bets for each preregistered threshold and diagnostic partition.
   selected=[]
   def select(frame,tag):
    if not len(frame):return
    z=frame.drop_duplicates(K3).copy()
    z['selection']=tag
    selected.append(z)
   for clean_only in [True,False]:
    base=Z[~Z.anomaly] if clean_only else Z
    mode='clean' if clean_only else 'all'
    for th in [.02,.03,.04]:
     z=base[base.edge>=th-1e-12]
     select(z[z.book.isin(SOFT)],f'{mode}|{th:.2f}|overall')
     if clean_only and th in [.02,.03]:
      zz=z[z.book.isin(SOFT)]
      for lag in ['same_line','half_point','full_point_or_more','other_fraction']:
       select(zz[zz.lag_type==lag],f'{mode}|{th:.2f}|first_lag_{lag}')
      for book in SOFT_EXT:
       select(z[z.book==book],f'{mode}|{th:.2f}|first_book_{book}')
      # Intraday-only: exclude each game-market's earliest recorded snapshot.
      first_t=Q.groupby(K3).t.min().rename('first_game_t').reset_index()
      zz=zz.merge(first_t,on=K3,how='left')
      select(zz[zz.t>zz.first_game_t].drop(columns='first_game_t'),f'{mode}|{th:.2f}|after_first_snapshot')
      # 5-minute freshness sensitivity.
      select(zz[((zz.t-zz.u)<=300)&((zz.t-zz.ref_u)<=300)&((zz.u-zz.ref_u).abs()<=300)],f'{mode}|{th:.2f}|fresh5')
   if not selected:continue
   P=pd.concat(selected,ignore_index=True)

   # Closing consensus from recorded closing phase; fallback to latest pregame snapshot.
   cl=B[(B.sport==sp)&(B.market==mk)&(B.phase=='close')].copy()
   cl=cl[cl.t<cl.canonical_start]
   CC=consensus(cl)[K3+['line','fair','t']].rename(columns={'line':'close_line','fair':'close_fair','t':'close_t'})
   last=Q.groupby(K3).t.transform('max')
   LC=consensus(Q[Q.t==last])[K3+['line','fair','t']].rename(columns={'line':'last_line','fair':'last_fair','t':'last_t'})
   P=P.merge(CC,on=K3,how='left').merge(LC,on=K3,how='left')
   P['open_line']=P.line;P['open_fair']=P.fair
   P['game_key']=P.sport+':'+P.gid
   dt=pd.to_datetime(P.game_date)
   P['season']=(dt.dt.year if sp=='MLB' else np.where(dt.dt.month>=7,dt.dt.year,dt.dt.year-1)).astype(int)
   P['signal_id']=np.arange(len(P)).astype(str)
   P['signal_id']=sp+':'+mk+':'+P.signal_id
   P['execution']='contemporaneous';P['signal_t']=P.t
   settled=settle(P)

   # Fallback closing value when the recorded close is absent or not after entry.
   def add_fallback(D):
    if not len(D):return D
    D=D.copy()
    miss=D.clv.isna()&D.last_t.notna()&(D.last_t>D.t)
    if miss.any():
     z=D.loc[miss].copy()
     cf=shift(z.last_fair.to_numpy(float),sp,mk,z.last_line.to_numpy(float),z.line.to_numpy(float))
     f=z['first'].to_numpy(bool);cf=np.where(f,cf,1-cf)
     sf=np.where(f,z.fair.to_numpy(float),1-z.fair.to_numpy(float))
     D.loc[miss,'clv']=cf-sf
     D.loc[miss,'exec_clv']=cf-z.price.to_numpy(float)
     D.loc[miss,'close_ev']=cf/z.price.to_numpy(float)-1
     diff=z.last_line.to_numpy(float)-z.line.to_numpy(float)
     lc=diff if mk=='Total' else -diff
     D.loc[miss,'line_clv']=np.where(f,lc,-lc)
    return D
   settled=add_fallback(settled)
   out.append(settled)

   # Delayed execution at the first later snapshot of the game-market.
   times={k:np.unique(z.to_numpy(float)) for k,z in Q.groupby('gid',sort=False).t}
   lookupq=Q.set_index(['gid','t','bookmaker'],drop=False)
   amap=A.set_index(['gid','t'])
   for execution,delay in [('next',0),('delay30',1800)]:
    rows=[]
    for r in P.itertuples(index=False):
     ts=times.get(r.gid)
     if ts is None:continue
     if delay==0:j=int(np.searchsorted(ts,r.t,side='right'))
     else:j=int(np.searchsorted(ts,r.t+delay*60,side='left'))
     if j>=len(ts):continue
     nt=float(ts[j])
     key=(r.gid,nt,r.book)
     if key not in lookupq.index:continue
     q=lookupq.loc[key]
     if not(np.isfinite(q.u) and q.u<=nt and nt-q.u<=600 and nt<q.canonical_start):continue
     d=r._asdict()
     d.update(t=nt,u=float(q.u),line=float(q.line),p1=float(q.p1),p2=float(q.p2),fair=float(q.fair),
              price=float(q.p1 if r.first else q.p2),execution=execution,signal_t=float(r.t),
              canonical_start=float(q.canonical_start))
     d['open_line']=d['line'];d['open_fair']=d['fair']
     d['delayed_edge']=np.nan
     if (r.gid,nt) in amap.index:
      a=amap.loc[(r.gid,nt)]
      if abs(float(a.ref_u)-float(q.u))<=600:
       ap=shift1k(float(a.ref_fair),sp,mk,float(a.ref_line),float(q.line))
       d['delayed_edge']=(ap if r.first else 1-ap)-d['price']
     rows.append(d)
    if rows:
     D=pd.DataFrame(rows)
     D=add_fallback(settle(D))
     assert (D.t>D.signal_t).all()
     out.append(D)
   print('sports',sp,mk,'quotes',len(Q),'signals',len(P),flush=True)
   del Q,F,A,S,Z,P,peers,piv
   gc.collect()
 R=pd.concat(out,ignore_index=True)
 keep=['sport','gid','game_key','game_date','market','book','first','line','price','t','u','canonical_start','fair',
 'ref_line','ref_fair','ref_u','ref_book','sharp_p','edge','line_lag','lag_type','anomaly','season','selection','signal_id',
 'execution','signal_t','delayed_edge','result','payout','profit','clv','exec_clv','close_ev','line_clv','close_t']
 for c in keep:
  if c not in R:R[c]=np.nan
 R=R[keep]
 assert (R.t<R.canonical_start).all()
 save16(R,'sports_bets.parquet')
 audit.update(aud2)
 audit['sports_by_market']={str(k):int(v) for k,v in H.groupby(['sport','market'],observed=True).size().items()}
 return audit
