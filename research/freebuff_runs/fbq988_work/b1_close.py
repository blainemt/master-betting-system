import pandas as pd, numpy as np, duckdb
from scipy.stats import norm
W='research/freebuff_runs/fbq988_work/'
prim=pd.read_parquet(W+'primary_combined.parquet')
na=pd.read_parquet(W+'game_all_with_quotes.parquet')
# sigmas same as join_game_derived
h=pd.read_parquet('research/freebuff_runs/fbq_fs_20261229_1455_0086_work/inputs/hist_games.parquet')
h=h[h.date_et.astype(str)<'2026-07-01'].copy()
h['res']=np.where(h.market=='spread',h.home_margin+h.line,h.actual_total-h.line)
sig=h[h.market.isin(['spread','total'])].groupby(['league','market']).res.std().to_dict()
sigs={ (k[0].lower(),k[1]):float(v) for k,v in sig.items() }
print('sigmas',sigs)
# game rows keyed
gk=na[['ticket','market_ticker','side','book_eid','book_outcome','market_type','line','sport','commence_time']].drop_duplicates(['ticket','market_ticker','side'])
for d in [gk]: d['commence_time']=pd.to_datetime(d.commence_time,utc=True,errors='coerce')
# main tables
hm=pd.read_parquet(W+'book_game_main_h2h.parquet'); sm=pd.read_parquet(W+'book_game_main_spread.parquet'); tm=pd.read_parquet(W+'book_game_main_total.parquet')
for d in [hm,sm,tm]:
    d['snapshot_ts']=pd.to_datetime(d.snapshot_ts,utc=True); d['commence_time']=pd.to_datetime(d.commence_time,utc=True)

def close_pick(df,keys):
    df=df.sort_values('snapshot_ts'); return df.drop_duplicates(keys,keep='last')
gk=gk.merge(prim[['ticket','market_ticker','side','source']],on=['ticket','market_ticker','side'],how='left')
game=gk[gk.source=='game_main_derived'].copy()
parts=[]
# total
gt=game[game.market_type=='total'].merge(tm,left_on='book_eid',right_on='event_id',how='left',suffixes=('','_bk'))
gt=gt[gt.snapshot_ts<=gt.commence_time]
gt=close_pick(gt,['ticket','market_ticker','side'])
sig_t=gt.sport.str.lower().map({k[0]:v for k,v in sigs.items() if k[1]=='total'})
mu=sig_t*norm.ppf(gt.main_fair)
gt['b1_p_yes']=norm.sf((gt.line-gt.main_point-mu)/sig_t)
gt['b1_fair_sel']=np.where(gt.side=='yes',gt.b1_p_yes,1-gt.b1_p_yes)
gt['b1_src']='total_close_main_normal'
parts.append(gt[['ticket','market_ticker','side','b1_fair_sel','b1_p_yes','snapshot_ts','b1_src']])
# spread
gs=game[game.market_type=='spread'].merge(sm,left_on=['book_eid','book_outcome'],right_on=['event_id','outcome'],how='left',suffixes=('','_bk'))
gs=gs[gs.snapshot_ts<=gs.commence_time]
gs=close_pick(gs,['ticket','market_ticker','side'])
sig_s=gs.sport.str.lower().map({k[0]:v for k,v in sigs.items() if k[1]=='spread'})
mu=sig_s*norm.ppf(gs.fair)
gs['b1_p_yes']=norm.sf((gs.line+gs.point-mu)/sig_s)
gs['b1_fair_sel']=np.where(gs.side=='yes',gs.b1_p_yes,1-gs.b1_p_yes)
gs['b1_src']='spread_close_main_normal'
parts.append(gs[['ticket','market_ticker','side','b1_fair_sel','b1_p_yes','snapshot_ts','b1_src']])
# h2h
gh=game[game.market_type=='moneyline'].merge(hm,left_on=['book_eid','book_outcome'],right_on=['event_id','outcome'],how='left',suffixes=('','_bk'))
gh=gh[gh.snapshot_ts<=gh.commence_time]
gh=close_pick(gh,['ticket','market_ticker','side'])
gh['b1_p_yes']=gh.fair
gh['b1_fair_sel']=np.where(gh.side=='yes',gh.b1_p_yes,1-gh.b1_p_yes)
gh['b1_src']='h2h_close_fair'
parts.append(gh[['ticket','market_ticker','side','b1_fair_sel','b1_p_yes','snapshot_ts','b1_src']])
gclose=pd.concat(parts,ignore_index=True)
print('game close rows',len(gclose),'matched rows',len(game),'fair_sel notna',gclose.b1_fair_sel.notna().sum())
print(gclose.b1_src.value_counts().to_dict())

# props close from sharp_event_odds via duckdb filtered
pe=pd.read_parquet(W+'props_primary_explore.parquet')
props_info=pe[['ticket','market_ticker','side','event_id','market','player_y','point','snapshot_ts','commence_time']].copy()
props_info['player_l']=props_info.player_y.astype(str).str.lower()
props_info['commence_time']=pd.to_datetime(props_info.commence_time,utc=True)
# primary props rows
props_prim=prim[prim.source=='prop_main_exact'][['ticket','market_ticker','side']].drop_duplicates()
props_info=props_prim.merge(props_info,on=['ticket','market_ticker','side'],how='left')
print('prop prim rows info',len(props_info),'unique eids',props_info.event_id.nunique())
eids=sorted(props_info.event_id.dropna().unique().tolist())
mkts=['player_points','player_rebounds','player_assists','player_threes','player_goals','player_shots_on_goal']
con=duckdb.connect()
try: con.execute("SET temp_directory='/tmp/opencode/duck_temp'")
except Exception as e: print('temp dir warn',e)
con.execute("SET threads=1")
idlist="','".join(eids); mklist="','".join(mkts)
q=f"""SELECT event_id, market, lower(player) AS player_l, point, bookmaker, snapshot_ts, outcome, price
FROM read_parquet('research/freebuff_runs/fbq950_work/bundle/sharp_event_odds.parquet')
WHERE kind='close' AND event_id IN ('{idlist}') AND market IN ('{mklist}') AND outcome IN ('Over','Under')"""
sd=con.execute(q).fetchdf(); print('sharp close rows fetched',len(sd)); print(sd.head(3).to_string())
def imp(p):
    p=pd.to_numeric(p,errors='coerce')
    return np.where(p>0, 100.0/(p+100.0), (-p)/((-p)+100.0))
sd['imp']=imp(sd.price)
# pivot over/under per book key
key=['event_id','market','player_l','point','bookmaker','snapshot_ts']
pv=sd.pivot_table(index=key,columns='outcome',values='imp',aggfunc='mean').reset_index()
pv=pv.dropna(subset=['Over','Under'])
pv['p_over_book']=pv['Over']/(pv['Over']+pv['Under'])
# latest snapshot per event/market/player/point? take max snapshot_ts; usually one close snapshot
maxs=pv.groupby(['event_id','market','player_l','point']).snapshot_ts.transform('max')
pv=pv[pv.snapshot_ts==maxs]
cl=pv.groupby(['event_id','market','player_l','point']).agg(p_over_close=('p_over_book','median'),close_n_books=('bookmaker','nunique'),close_snapshot_ts=('snapshot_ts','first')).reset_index()
print('prop close fair rows',len(cl),cl.close_n_books.describe().to_dict())
m=props_info.merge(cl,on=['event_id','market','player_l','point'],how='left')
m['b1_p_yes']=m.p_over_close
m['b1_fair_sel']=np.where(m.side=='yes',m.b1_p_yes,1-m.b1_p_yes)
m['b1_src']='prop_close_dvig'
print('prop close matched',m.b1_fair_sel.notna().sum(),'/',len(m),'missing eids',m[m.b1_fair_sel.isna()].event_id.value_counts().to_dict())

allclose=pd.concat([gclose[['ticket','market_ticker','side','b1_fair_sel','b1_p_yes','b1_src']],m[['ticket','market_ticker','side','b1_fair_sel','b1_p_yes','b1_src']]],ignore_index=True)
out=prim.merge(allclose,on=['ticket','market_ticker','side'],how='left')
out=out.drop_duplicates(['ticket','market_ticker','side'])
out.to_parquet(W+'primary_with_b1_close.parquet',index=False)
print('merged primary',len(out),'b1 notna',out.b1_fair_sel.notna().sum(),out.b1_src.value_counts(dropna=False).to_dict())
print('b1 fair diff vs fair_sel mean',(out.b1_fair_sel-out.fair_sel).abs().mean())
