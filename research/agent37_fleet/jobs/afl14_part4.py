
def kalshi_frame(sp,reference):
 K=data('kalshi.parquet');K=K[K.sport==sp].copy()
 if not len(K):return pd.DataFrame()
 Q=books(sp)
 O=Q[(Q.phase=='open')&(Q.source!='espn_recorded_untimestamped')]
 C=Q[(Q.phase=='close')&(Q.source!='espn_recorded_untimestamped')]
 R=sharp(O) if reference=='sharp' else consensus(O)
 if not len(R):return pd.DataFrame()
 R=R[['sport','gid','market','line','fair','t','n_books']].rename(columns={'line':'sb_line','fair':'sb_fair','t':'sb_t'})
 CC=consensus(C)[['sport','gid','market','line','fair','t']].rename(columns={'line':'close_line','fair':'close_fair','t':'close_t'})
 Z=K.merge(R,on=['sport','gid','market'],how='inner')
 Z=Z[(Z.sb_t<=Z.t)&(Z.t<Z.tipoff)&(Z.sb_t<Z.tipoff)].copy()
 if not len(Z):return Z
 Z=Z.merge(CC,on=['sport','gid','market'],how='left')
 Z.loc[Z.close_t.notna()&(Z.close_t<=Z.t),['close_line','close_fair','close_t']]=np.nan
 Z['sb_p']=np.nan;Z['close_p']=np.nan
 for mk,ix in Z.groupby('market').indices.items():
  z=Z.iloc[ix]
  p=shift(z.sb_fair.to_numpy(float),sp,mk,z.sb_line.to_numpy(float),z.line.to_numpy(float))
  c=shift(z.close_fair.to_numpy(float),sp,mk,z.close_line.to_numpy(float),z.line.to_numpy(float))
  f=z['first'].to_numpy(bool)
  Z.iloc[ix,Z.columns.get_loc('sb_p')]=np.where(f,p,1-p)
  Z.iloc[ix,Z.columns.get_loc('close_p')]=np.where(f,c,1-c)
 Z['price']=Z.ask.astype(float)
 Z['kalshi_cost']=Z.price+.07*Z.price*(1-Z.price)
 Z['edge']=Z.sb_p-Z.kalshi_cost
 Z['exact']=np.isclose(Z.line,Z.sb_line)
 Z['lead_hours']=(Z.tipoff-Z.t)/3600
 # Last observed Kalshi midpoint before canonical tipoff, for market-movement diagnostics.
 last=K.sort_values('t').drop_duplicates(['ticker','side'],keep='last')[['ticker','side','t','bid','ask']].rename(
   columns={'t':'last_t','bid':'last_bid','ask':'last_ask'})
 Z=Z.merge(last,on=['ticker','side'],how='left')
 Z['kalshi_mid_move']=np.where(Z.last_t>Z.t,(Z.last_bid+Z.last_ask)/2-(Z.bid+Z.ask)/2,np.nan)
 Z['result']=np.where(Z.hit==1,1,-1)
 Z['payout']=np.where(Z.hit==1,1/Z.kalshi_cost,0.)
 Z['profit']=Z.payout-1
 Z['clv']=Z.close_p-Z.sb_p
 Z['close_ev']=Z.close_p/Z.kalshi_cost-1
 diff=Z.close_line-Z.sb_line
 Z['line_clv']=np.where(Z.market=='Total',np.where(Z['first'],diff,-diff),
                np.where(Z.market=='Spread',np.where(Z['first'],-diff,diff),np.nan))
 assert (Z.sb_t<=Z.t).all() and (Z.t<Z.tipoff).all()
 return Z

def kalshi_pick(Z,th=None,baseline=False):
 if not len(Z):return Z.copy()
 z=Z if th is None else Z[Z.edge>=th-1e-12]
 z=z.copy()
 if baseline:
  z['_dist']=((z.bid+z.ask)/2-.5).abs()
  z=z.sort_values(['game_key','market','t','_dist','ticker','side'],kind='stable')
 else:
  z=z.sort_values(['game_key','market','t','edge','ticker','side'],ascending=[True,True,True,False,True,True],kind='stable')
 return z.drop_duplicates(['sport','game_key','market']).reset_index(drop=True)

def track4(s):
 plan={30:['NBA'],31:['NFL'],32:['NHL'],33:['NCAAF','MLB'],34:['NCAAB'],35:['NBA','NFL','NHL','NCAAF','MLB']}
 sports=plan[s];coverage=[]
 pooled=collections.defaultdict(list)
 for sp in sports:
  for ref in ['sharp','consensus']:
   Z=kalshi_frame(sp,ref)
   coverage.append(dict(sport=sp,reference=ref,rows=int(len(Z)),
     games=int(Z.game_key.nunique()) if len(Z) else 0,
     exact_rows=int(Z.exact.sum()) if len(Z) else 0,
     timing_violations=int(((Z.sb_t>Z.t)|(Z.t>=Z.tipoff)).sum()) if len(Z) else 0))
   for mk in ['Total','Spread','ML']:
    M=Z[Z.market==mk] if len(Z) else pd.DataFrame()
    subsets={'all_translated':M}
    if len(M):
     subsets['exact_line']=M[M.exact]
     subsets['liquid']=M[(M.ask-M.bid)<=.03]
     subsets['early_6h']=M[M.lead_hours>=6]
    else:
     for n in ['exact_line','liquid','early_6h']:subsets[n]=M
    for name,D in subsets.items():
     for th in [.02,.03]:
      z=kalshi_pick(D,th)
      if s==35:pooled[(mk,ref,name,th)].append(z)
      else:record(z,'T4',f'{sp}|{mk}|kalshi_vs_{ref}|{name}',f'net_edge>={th:.2f}',sp,mk,
                  primary=(ref=='sharp' and name in ['all_translated','exact_line']))
    if s!=35:
     b=kalshi_pick(M,baseline=True)
     record(b,'T4',f'{sp}|{mk}|kalshi_vs_{ref}|baseline','first_available_near_50',sp,mk,kind='baseline')
     if len(b):
      diagnostic(b,'T4',f'{sp}|{mk}|kalshi_vs_{ref}|baseline','kalshi_midpoint_movement',sp,mk,'kalshi_mid_move',100)
 if s==35:
  for (mk,ref,name,th),parts in pooled.items():
   parts=[p for p in parts if len(p)]
   z=pd.concat(parts,ignore_index=True) if parts else pd.DataFrame()
   record(z,'T4',f'CORE5|{mk}|kalshi_vs_{ref}|{name}',f'net_edge>={th:.2f}','CORE5',mk,primary=ref=='sharp')
 return dict(coverage=coverage)

def main():
 global SHARD
 ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=None);a=ap.parse_args()
 SHARD=a.shard if a.shard is not None else int(os.environ.get('AGENT37_SHARD_INDEX','0'))
 started=time.time()
 verification={}
 for p in sorted(IN.rglob('*')):
  if not p.is_file():continue
  low=p.name.lower()
  assert not any(x in low for x in ['.db','.sqlite','-wal','-shm','api_key']),p
  if p.suffix=='.parquet':
   import pyarrow.parquet as pq
   names=pq.ParquetFile(p).schema_arrow.names
   if 'game_date' in names:
    d=pd.read_parquet(p,columns=['game_date']).game_date.dropna().astype(str)
    bad=int((d>='2026-12-27').sum());assert bad==0,(p,bad)
    verification[p.name]=dict(rows=len(d),max_game_date=str(d.max()) if len(d) else None,rows_ge_cutoff=bad)
 if SHARD<12:res=track1(SHARD)
 elif SHARD<22:res=track2(SHARD)
 elif SHARD<30:res=track3(SHARD)
 else:res=track4(SHARD)
 keys=[(r['track'],r['family'],r['hypothesis']) for r in LEDGER]
 assert len(keys)==len(set(keys)), 'duplicate hypotheses'
 out=dict(version='AFL-14',shard=SHARD,seconds=time.time()-started,result=res,ledger=LEDGER,folds=FOLDS,verification=verification)
 with open(OUT/'result.json','w') as f:json.dump(clean(out),f,default=str)
 print('finished shard',SHARD,'tests',len(LEDGER),'seconds',round(time.time()-started,1),flush=True)

if __name__=='__main__':main()
