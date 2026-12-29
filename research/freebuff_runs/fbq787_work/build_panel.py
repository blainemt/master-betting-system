import sqlite3, duckdb, pandas as pd, numpy as np, re, unicodedata, time, json
from pathlib import Path
T0=time.time()
ROOT=Path('/workspace/master-betting'); HERE=ROOT/'research/freebuff_runs'; WORK=HERE/'fbq787_work'
def log(m): print(f'[{time.time()-T0:6.1f}s] {m}', flush=True)
def norm_name(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower().strip()
    return re.sub(r'[^a-z ]','',s).replace('  ',' ')
def am2p(x):
    x=pd.to_numeric(x,errors='coerce')
    return np.where(x>0, 100/(x+100), (-x)/((-x)+100))
BAD_MMDD={'11-28','11-29'}
SPREAD_MAX=0.05

# ---------------- odds_hist real-vig alt ladders ----------------
con=sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro', uri=True)
q="""
WITH ranked AS (
  SELECT sport,event_id,commence_time,snapshot_ts,book,market,player,line,over_price,under_price,
         ROW_NUMBER() OVER (PARTITION BY sport,event_id,book,market,player,line ORDER BY snapshot_ts DESC) rn
  FROM prop_lines
  WHERE sport IN ('basketball_nba','americanfootball_nfl','icehockey_nhl')
    AND snapshot_ts < commence_time
), conv AS (
  SELECT *,
    CASE WHEN over_price>0 THEN 100.0/(over_price+100.0) ELSE -over_price/(-over_price+100.0) END AS po,
    CASE WHEN under_price>0 THEN 100.0/(under_price+100.0) ELSE -under_price/(-under_price+100.0) END AS pu
  FROM ranked WHERE rn=1
)
SELECT sport,event_id,commence_time,market,player,line,
  COUNT(DISTINCT book) AS nbooks,
  AVG(po/(po+pu)) AS fair, AVG(po) AS raw_over,
  SQRT(MAX(AVG((po/(po+pu))*(po/(po+pu)))-AVG(po/(po+pu))*AVG(po/(po+pu)),0)) AS book_fair_sd
FROM conv WHERE po IS NOT NULL AND pu IS NOT NULL
GROUP BY sport,event_id,commence_time,market,player,line
"""
g=pd.read_sql_query(q, con)
con.close()
g['ct']=pd.to_datetime(g['commence_time'],utc=True,errors='coerce')
g=g[g.ct.notna()].copy()
g['date']=g['ct'].dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
g['player_norm']=g['player'].map(norm_name)
g['vig_half']=g['raw_over']-g['fair']
g=g[(g['nbooks']>=2)&g['fair'].between(1e-4,1-1e-4)&(g['vig_half'].between(-0.01,SPREAD_MAX))].copy()
log(f'consensus rungs {len(g)}')

# ladder geometry
g['ladder_id']=g['sport']+'|'+g['event_id'].astype(str)+'|'+g['player_norm']+'|'+g['market']
g=g.sort_values(['ladder_id','line'])
n_r=g.groupby('ladder_id')['line'].transform('nunique')
g['n_rungs']=n_r
g=g[g['n_rungs']>=2].copy()
# main line: max nbooks then closest to 0.5 then median line
g['_c50']=(g['fair']-0.5).abs()
g['_nb']=-g['nbooks']
g['_main_rank']=g.groupby('ladder_id').cumcount()  # placeholder
main=g.sort_values(['ladder_id','_nb','_c50','line']).groupby('ladder_id').first()[['line','fair']].rename(columns={'line':'main_line','fair':'main_q'})
g=g.merge(main,on='ladder_id',how='left')
g['is_alt']=(g['line']-g['main_line']).abs()>1e-9
g['alt_signed']=g['line']-g['main_line']
lr=g.groupby('ladder_id')['line'].agg(['min','max']).rename(columns={'min':'line_min','max':'line_max'})
g=g.merge(lr,on='ladder_id',how='left')
g['ladder_range']=g['line_max']-g['line_min']
g['line_frac']=np.where(g['ladder_range']>1e-9,(g['line']-g['line_min'])/g['ladder_range'],0.5)
g['alt_frac']=np.where(g['ladder_range']>1e-9,g['alt_signed']/g['ladder_range'],0.0)
g['range_rel']=g['ladder_range']/np.maximum(g.groupby('ladder_id')['line'].transform(lambda s:s.abs().median()),1.0)
def logit_arr(p):
    p=np.clip(np.asarray(p,float),1e-6,1-1e-6)
    return np.log(p/(1-p))
def sigmoid_arr(x):
    return 1/(1+np.exp(-np.asarray(x,float)))
g['u_mkt']=logit_arr(g['fair']); g['main_u']=logit_arr(g['main_q'])
g['u_delta']=g['u_mkt']-g['main_u']
# leave-one-out ladder logit residual: fit u = a+b*line excluding rung k
curv=np.zeros(len(g),float)
usable=np.zeros(len(g),bool)
for lid, idx in g.groupby('ladder_id').groups.items():
    idx=np.asarray(list(idx))
    if len(idx)<3: continue
    x=g.loc[idx,'line'].to_numpy(float); u=g.loc[idx,'u_mkt'].to_numpy(float)
    if np.std(x)<1e-9: continue
    for j in range(len(idx)):
        mask=np.ones(len(idx),bool); mask[j]=False
        xm=x[mask]; um=u[mask]
        if np.std(xm)<1e-9: continue
        b=np.cov(xm,um,bias=True)[0,1]/np.var(xm)
        a=um.mean()-b*xm.mean()
        curv[idx[j]]=u[j]-(a+b*x[j]); usable[idx[j]]=True
g['ladder_curvature']=curv
g['curv_usable']=usable
log(f'multi-rung rungs {len(g)} ladders {g.ladder_id.nunique()} alt rows {int(g.is_alt.sum())}')

# ---------------- outcomes + features ----------------
db=duckdb.connect()
# NBA
nba=db.execute(f"SELECT gid, date_et, season, market, stat, player, actual, line AS main_line_nba, n_prior, mean_stat, med_stat, sd_stat, cv, z_mean, min_mean, min_sd, pct_min24, pct_min20, p_min_lt24, p_min_lt20, prior_over_main, rest_days, b2b, three_in_four, four_in_six, five_in_eight, games_last7, travel_miles, tz_shift, opp_rest_days, opp_b2b, rest_adv, altitude_visitor, starter_pf, posg_pf, p_pf36, t_pace, ot_pace, pace_game, t_net_rtg, ot_net_rtg, rating_home, rating_away, spread_proxy_home, blowout_proxy, blowout_rate_prior, dvp_stat, dvp_posg_pts, dvp_posg_reb, dvp_posg_ast, dvp_posg_tpm, has_move, move, max_span, open_lead FROM read_parquet('{HERE}/fs_nba_base.parquet')").fetchdf()
nba['date']=nba['date_et'].astype(str).str[:10]
nba['player_norm']=nba['player'].map(norm_name)
nba['market']='player_'+nba['stat'].map({'pts':'points','reb':'rebounds','ast':'assists','tpm':'threes'})
nba=nba[nba['market'].isin(['player_points','player_rebounds','player_assists','player_threes'])].copy()
nba=nba[~nba['date'].str.slice(5,10).isin(BAD_MMDD)]
nba_key=nba.dropna(subset=['actual']).drop_duplicates(['date','player_norm','market'])
nba_j=nba_key[['date','player_norm','market','gid','season','actual']].rename(columns={'actual':'actual_stat'})
nba_f=nba.drop_duplicates(['gid','player_norm','market']).set_index(['gid','player_norm','market'])
log(f'nba base rows {len(nba)} keys {len(nba_key)}')
# NFL
nfl=db.execute(f"SELECT gid, date, season, market, player_key, actual FROM read_parquet('{HERE}/fs_parlay_legs.parquet') WHERE sport='NFL' AND price_source='book_contract'").fetchdf()
nfl['player_norm']=nfl['player_key'].map(norm_name)
nfl=nfl[~nfl['date'].astype(str).str.slice(5,10).isin(BAD_MMDD)]
nfl_key=nfl.drop_duplicates(['date','player_norm','market'])
nfl_j=nfl_key[['date','player_norm','market','gid','season','actual']].rename(columns={'actual':'actual_stat'})
nfl_ds=db.execute(f"""SELECT gid, player_name, date, position,
 targets_last,targets_ewm5,targets_ewm10,targets_ma3, carries_last,carries_ewm5,carries_ewm10,carries_ma3,
 receptions_last,receptions_ewm5,receptions_ewm10,receptions_ma3, receiving_yards_last,receiving_yards_ewm5,receiving_yards_ewm10,receiving_yards_ma3,
 rushing_yards_last,rushing_yards_ewm5,rushing_yards_ewm10,rushing_yards_ma3, snap_pct_last,snap_pct_ewm5,snap_pct_ewm10,snap_pct_ma3,
 target_share_last,target_share_ewm5,target_share_ewm10,target_share_ma3, air_yards_share_last,air_yards_share_ewm5,air_yards_share_ewm10,air_yards_share_ma3,
 wopr_last,wopr_ewm5,wopr_ewm10,wopr_ma3, receiving_air_yards_last,receiving_air_yards_ewm5,receiving_air_yards_ewm10,receiving_air_yards_ma3,
 route_proxy_last,route_proxy_ewm5,route_proxy_ewm10,route_proxy_ma3, team_spread,total_line,team_implied_total,abs_spread,dome,temp_f,wind_mph,
 team_rest,player_rest_days,short_week,long_rest,div_game,is_qb,is_rb,is_wr,is_te,games_played_prior,season_game_num,week
 FROM read_parquet('{HERE}/fs_nfl_dataset.parquet')""").fetchdf()
nfl_ds['player_norm']=nfl_ds['player_name'].map(norm_name)
nfl_ds=nfl_ds.drop_duplicates(['gid','player_norm'])
log(f'nfl keys {len(nfl_j)} ds {len(nfl_ds)}')
# NHL
nhl=db.execute(f"SELECT gid, date, season, market, player_key, actual FROM read_parquet('{HERE}/fs_parlay_legs.parquet') WHERE sport='NHL' AND price_source='book_contract'").fetchdf()
nhl['player_norm']=nhl['player_key'].map(norm_name)
nhl=nhl[~nhl['date'].astype(str).str.slice(5,10).isin(BAD_MMDD)]
nhl_key=nhl.drop_duplicates(['date','player_norm','market'])
nhl_j=nhl_key[['date','player_norm','market','gid','season','actual']].rename(columns={'actual':'actual_stat'})
nhl_cf=db.execute(f"""SELECT gid, player, market, pos_D, home, rest, b2b, three_in_four, tz_shift, travel_km, homecoming, backup, goalie_b2b, g_workload,
 pdo10, sh10, shot_minus_goal, ppg_for, ppg_against, pens_drawn, block_rate, hits, fo_pct, close_p_ml, close_tot, opp_rest, opp_b2b,
 team_rest_roll, team_gf10, team_ga10, opp_team_gf10, opp_team_ga10, toi_prior, pp_toi_prior, pp_share_prior, shifts_prior, ppg_prior, toi_prior3, pp_toi_prior3, pp_share_prior3, toi_trend, pp_share_trend, goal_rate60_prior, assist_rate60_prior, point_rate60_prior, sog_rate60_prior
 FROM read_parquet('{HERE}/fs_nhl_contracts_features.parquet')""").fetchdf()
nhl_cf['player_norm']=nhl_cf['player'].map(norm_name)
nhl_cf=nhl_cf.drop_duplicates(['gid','player_norm','market'])
log(f'nhl keys {len(nhl_j)} cf {len(nhl_cf)}')

# join each sport separately
g['market']=g['market'].astype(str)
out=[]
# NBA
gnba=g[g['sport']=='basketball_nba'].merge(nba_j,on=['date','player_norm','market'],how='left')
gnba=gnba.merge(nba.drop_duplicates(['gid','player_norm','market']).drop(columns=['date','actual','season','player','stat'],errors='ignore'),on=['gid','player_norm','market'],how='left')
gnba['sport_name']='NBA'; gnba['family']='NBA_'+gnba['market'].str.replace('player_','')
out.append(gnba)
# NFL
gnfl=g[g['sport']=='americanfootball_nfl'].merge(nfl_j,on=['date','player_norm','market'],how='left')
gnfl=gnfl.merge(nfl_ds.drop(columns=['date'],errors='ignore'),on=['gid','player_norm'],how='left')
gnfl['sport_name']='NFL'; gnfl['family']='NFL_'+gnfl['market'].str.replace('player_','')
out.append(gnfl)
# NHL
gnhl=g[g['sport']=='icehockey_nhl'].merge(nhl_j,on=['date','player_norm','market'],how='left')
gnhl=gnhl.merge(nhl_cf.drop(columns=['player'],errors='ignore'),on=['gid','player_norm','market'],how='left')
gnhl['sport_name']='NHL'; gnhl['family']='NHL_'+gnhl['market'].str.replace('player_','')
out.append(gnhl)
P=pd.concat(out,ignore_index=True)
log(f'joined rows {len(P)} actual matched {P.actual_stat.notna().sum()}')
P=P[P['actual_stat'].notna()].copy()
P['y']=(P['actual_stat']>P['line']).astype(int)
log(f'after outcome filter rows {len(P)} ladders {P.ladder_id.nunique()}')
# candidate features (prior box/PBP)
P=P.reset_index(drop=True)
cand_box=np.full(len(P),np.nan)
sp=P['sport_name'].to_numpy(); mk=P['market'].to_numpy()
m=sp=='NBA'
cand_box[m]=np.log((P.loc[m,'p_min_lt20'].fillna(0).astype(float).to_numpy()+0.01)/(P.loc[m,'p_min_lt24'].fillna(0).astype(float).to_numpy()+0.01))
m=sp=='NFL'
recv=np.isin(mk,['player_reception_yds','player_receptions'])
num=np.where(recv,P['targets_ewm5'].astype(float),P['carries_ewm5'].astype(float))
den=np.where(recv,P['targets_ma3'].astype(float),P['carries_ma3'].astype(float))
with np.errstate(invalid='ignore',divide='ignore'):
    cand_box[m]=np.log((num+0.5)/(den+0.5))[m]
m=sp=='NHL'
with np.errstate(invalid='ignore',divide='ignore'):
    cand_box[m]=(np.log((P['toi_prior'].astype(float)+1)/(P['toi_prior3'].astype(float)+1))+P['pp_share_trend'].astype(float).fillna(0))[m]
P['cand_box_role_shock']=cand_box
P['cand_ladder_curvature']=P['ladder_curvature']
P['cand_cross_book_disp']=P['book_fair_sd'].fillna(0)
P['season']=P['season'].astype(str)
P=P[~P['date'].str.slice(5,10).isin(BAD_MMDD)].copy()
# derive season if any missing from date
P=P[~P['date'].str.slice(5,10).isin(BAD_MMDD)].copy()
log(P.groupby(['sport_name','family','season']).agg(rows=('line','size'),ladders=('ladder_id','nunique'),games=('gid','nunique'),alt=('is_alt','sum')).to_string())
P.to_parquet(WORK/'hist_panel.parquet',index=False)
log(f'saved hist_panel {P.shape} {P.memory_usage(deep=True).sum()/1e6:.1f} MB')
