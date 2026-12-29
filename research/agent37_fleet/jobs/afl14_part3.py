
def cross_candidates(sp,mk,reference='sharp'):
 Q,O,C=market_base(sp,mk)
 U=Q[Q.phase=='open_multi'].copy()
 if not len(U):return pd.DataFrame(),{}
 if reference=='pinnacle':
  R=consensus(U[U.bookmaker=='pinnacle'])
 elif reference=='bovada':
  R=consensus(U[U.bookmaker=='bovada'])
 else:
  R=sharp(U)
 if not len(R):return pd.DataFrame(),{}
 S=U[U.bookmaker.isin(SOFT)].copy()
 R=R[['sport','gid','line','fair','t','book1']].rename(columns={'line':'ref_line','fair':'ref_fair','t':'ref_t','book1':'ref_book'})
 S=S.merge(R,on=['sport','gid'],how='inner')
 assert (S.t==S.ref_t).all()
 S=attach_close(S,consensus(C))
 if not len(S):return pd.DataFrame(),{}
 rp=shift(S.ref_fair.to_numpy(float),sp,mk,S.ref_line.to_numpy(float),S.line.to_numpy(float))
 sides=[]
 for first in [True,False]:
  z=S.copy();z['first']=first
  z['price']=z.p1 if first else z.p2
  z['book']=z.bookmaker
  z['sharp_p']=rp if first else 1-rp
  z['edge']=z.sharp_p-z.price
  if mk=='Total':lag=z.ref_line-z.line
  elif mk=='Spread':lag=z.line-z.ref_line
  else:lag=np.zeros(len(z))
  z['line_lag']=lag if first else -lag
  z['open_line']=z.line
  z['open_fair']=z.fair
  sides.append(z)
 Z=pd.concat(sides,ignore_index=True)
 Z=settle_frame(add_games(Z))
 Z['season']=season_of(sp,Z.game_date)
 disp=U.groupby(['sport','gid']).agg(line_min=('line','min'),line_max=('line','max'),books=('bookmaker','nunique'))
 same=U.merge(R[['sport','gid','ref_line']],on=['sport','gid'])
 same=same[np.isclose(same.line,same.ref_line)]
 fd=same.groupby(['sport','gid']).fair.agg(['min','max'])
 desc=dict(sport=sp,market=mk,reference=reference,multi_book_games=int(U.gid.nunique()),
   sharp_games=int(R.gid.nunique()),pinnacle_games=int(U.loc[U.bookmaker=='pinnacle','gid'].nunique()),
   mean_line_range=float((disp.line_max-disp.line_min).mean()) if len(disp) else None,
   mean_same_line_fair_range_pp=float(100*(fd['max']-fd['min']).mean()) if len(fd) else None,
   mean_sharp_minus_soft_implied_pp=float(100*Z.edge.mean()) if len(Z) else None)
 return Z,desc

def pick(Z,rule,th):
 if not len(Z):return Z.copy()
 col='edge' if rule=='price' else 'line_lag'
 z=Z[Z[col]>=th-1e-12].copy()
 z=z.sort_values(['sport','gid','edge','book'],ascending=[True,True,False,True],kind='stable')
 return z.drop_duplicates(['sport','gid','market']).reset_index(drop=True)

def walk_select(Z,rules):
 """Choose a rule using only earlier dates; evaluate on subsequent chronological blocks."""
 if not len(Z):return pd.DataFrame(),[]
 D=Z[['game_date','gid','season']].drop_duplicates('gid').copy()
 out=[];choices=[];seen=set()
 for a,b in folds_for(D,Z.sport.iloc[0]):
  train=Z[Z.game_date<a];test=Z[(Z.game_date>=a)&(Z.game_date<b)]
  best=None
  for rule,th in rules:
   z=pick(train,rule,th)
   if z.gid.nunique()<30:continue
   score=float(z.profit.mean())
   if z.clv.notna().sum()>=30:score+=float(z.close_ev.mean())
   if best is None or score>best[0]:best=(score,rule,th)
  if best is None:continue
  z=pick(test,best[1],best[2])
  assert not(set(train.gid)&set(test.gid))
  assert not(seen&set(z.gid))
  seen|=set(z.gid)
  out.append(z)
  choices.append(dict(start=a,end=b,rule=best[1],threshold=best[2],train_score=best[0]))
  if len(train) and len(test):
   FOLDS.append(dict(track='T3',family=f'{Z.sport.iloc[0]}|{Z.market.iloc[0]}',fold=a,
    train_max=str(train.game_date.max()),test_min=str(test.game_date.min()),test_max=str(test.game_date.max()),
    train_games=int(train.gid.nunique()),test_games=int(test.gid.nunique()),game_overlap=0))
 return (pd.concat(out,ignore_index=True) if out else pd.DataFrame()),choices

def track3(s):
 plan={22:['NFL'],23:['NBA'],24:['NHL'],25:['NCAAF'],26:['NCAAB'],27:['MLB'],
       28:['NFL','NBA','NHL','NCAAF','MLB'],29:['NFL','NBA','NHL','NCAAF','NCAAB','MLB']}
 sports=plan[s]
 desc=[];selected={}
 if s<28:
  for sp in sports:
   for mk in ['Total','Spread','ML']:
    for ref in ['sharp','pinnacle']:
     Z,d=cross_candidates(sp,mk,ref)
     if d:desc.append(d)
     rules=[('price',.02),('price',.03),('price',.04)]
     if mk!='ML':rules += [('line',1.),('line',1.5)]
     fam=f'{sp}|{mk}|{ref}_vs_soft'
     for rule,th in rules:
      z=pick(Z,rule,th) if len(Z) else pd.DataFrame()
      record(z,'T3',fam,f'{rule}>={th:.2f}',sp,mk,primary=ref=='sharp')
     if len(Z):
      w,ch=walk_select(Z,rules)
      record(w,'T3',fam,'walk_forward_selected',sp,mk,primary=ref=='sharp')
      selected[fam]=ch
  return dict(dispersion=desc,walk_forward=selected)
 pool=collections.defaultdict(list)
 for sp in sports:
  for mk in ['Total','Spread','ML']:
   Z,d=cross_candidates(sp,mk,'sharp' if s==28 else 'bovada')
   if not len(Z):continue
   if s==28:
    rules=[('price',.02),('price',.03),('price',.04)]+([] if mk=='ML' else [('line',1.),('line',1.5)])
    for rule,th in rules:
     pool[(mk,rule,th)].append(pick(Z,rule,th))
   else:
    for th in [.02,.03,.04]:
     record(pick(Z,'price',th),'T3',f'{sp}|{mk}|bovada_vs_soft',f'price>={th:.2f}',sp,mk)
 if s==28:
  for (mk,rule,th),parts in pool.items():
   z=pd.concat(parts,ignore_index=True)
   record(z,'T3',f'CORE5|{mk}|sharp_vs_soft',f'{rule}>={th:.2f}','CORE5',mk,primary=True)
 else:
  for sp in sports:
   for mk in ['Total','Spread']:
    Z,_=cross_candidates(sp,mk,'sharp')
    if not len(Z):continue
    for bk in ['draftkings','fanduel','betmgm','williamhill_us','fanatics']:
     z=pick(Z[Z.book==bk],'price',.02)
     record(z,'T3',f'{sp}|{mk}|sharp_vs_{bk}','price>=0.02',sp,mk)
 return dict(pooled=True)
