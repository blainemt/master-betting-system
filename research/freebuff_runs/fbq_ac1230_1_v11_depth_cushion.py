#!/usr/bin/env python3
"""FBQ-AC1230-1: V11 depth+cushion certification/kill.

Research only. Read-only derived inputs. Real Kalshi asks only for ROI.
No DB writes, no bets, no commits.
"""
from __future__ import annotations
import json, math, os, time, warnings, glob, re
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
warnings.filterwarnings('ignore')

BASE = Path('/workspace/master-betting')
RUN = BASE / 'research/freebuff_runs'
OUT_MD = RUN / 'fbq_ac1230_1_v11_depth_cushion.md'
OUT_LEDGER = RUN / 'fbq_ac1230_1_v11_depth_cushion_ledger.csv'
OUT_SHADOW = RUN / 'fbq_ac1230_1_v11_depth_shadow_template.csv'
OUT_JSON = RUN / 'fbq_ac1230_1_v11_depth_cushion_results.json'
WORK = RUN / 'fbq_ac1230_1_work'
WORK.mkdir(exist_ok=True)
ENTRY = RUN / 'fbq_fs_20261228_1733_0019_work/entry_panel.parquet'
CBB_GAMES = BASE / 'data/cbb/games.parquet'
CBB_CLOSE = BASE / 'data/cbb/closing_lines.parquet'
PBOX26 = BASE / 'data/cbb/player_box_2026.parquet'
PBOX27 = BASE / 'data/cbb/player_box_2027.parquet'
TBOX26 = BASE / 'data/cbb/team_box_2026.parquet'
TBOX27 = BASE / 'data/cbb/team_box_2027.parquet'
QTL_GLOB = str(BASE / 'research/model_continuous/quote_time_log/log/snap_*.parquet')
SEED=20261230
rng=np.random.default_rng(SEED)
B=2000
EPS=1e-9

def log(m): print(f'[ac1230 {time.strftime("%H:%M:%S")}] {m}', flush=True)

def fee_per_dollar(p):
    p=np.clip(np.asarray(p,dtype=float),0.0,1.0)
    cents=np.round(0.07*(1.0/np.where(p>0,p,1))*p*(1.0-p)*100.0,6)
    return np.ceil(cents)/100.0

def factorize_clusters(cl):
    codes,_=pd.factorize(pd.Series(cl).astype(str))
    return codes,int(pd.Series(codes).nunique())

def cluster_stats(x, cl, B=B):
    x=np.asarray(x,dtype=float); ok=np.isfinite(x); x=x[ok]; cl=pd.Series(cl).iloc[np.where(ok)[0]]
    n=len(x)
    if n==0: return dict(n=0,C=0,val=np.nan,ci_lo=np.nan,ci_hi=np.nan,t=np.nan,p=np.nan,se=np.nan)
    codes,C=factorize_clusters(cl); val=float(x.mean())
    if C<2: return dict(n=n,C=C,val=val,ci_lo=np.nan,ci_hi=np.nan,t=np.nan,p=np.nan,se=np.nan)
    s=np.bincount(codes,weights=x-val,minlength=C)
    var=(C/(C-1))*float(np.sum(s*s))/(n*n); se=float(np.sqrt(max(var,0.0)))
    tval=val/se if se>0 else np.nan
    pval=float(2*stats.t.sf(abs(tval),C-1)) if np.isfinite(tval) else np.nan
    sums=np.bincount(codes,weights=x,minlength=C); cnts=np.bincount(codes,minlength=C).astype(float)
    idx=rng.integers(0,C,size=(B,C)); bs=sums[idx].sum(axis=1)/cnts[idx].sum(axis=1)
    lo,hi=np.nanpercentile(bs,[2.5,97.5])
    return dict(n=n,C=C,val=val,ci_lo=float(lo),ci_hi=float(hi),t=float(tval),p=pval,se=se)

def bh_holm(pvals):
    p=np.asarray(pvals,float); m=int(np.isfinite(p).sum()); q=np.full_like(p,np.nan); h=np.full_like(p,np.nan)
    if m==0: return q,h
    order=np.argsort(np.where(np.isfinite(p),p,1.0))
    prev=1.0
    for rank in range(m,0,-1):
        idx=order[rank-1]
        if not np.isfinite(p[idx]): continue
        prev=min(prev,p[idx]*m/rank); q[idx]=prev
    prevh=0.0
    for rank,idx in enumerate(order[:m],start=1):
        if not np.isfinite(p[idx]): continue
        prevh=max(prevh,p[idx]*(m-rank+1)); h[idx]=min(1.0,prevh)
    return q,h

def eval_side(df, mask, side='YES', label=''):
    d=df.loc[mask].copy()
    if len(d)==0:
        return dict(label=label,side=side,n=0,games=0,dates=0,hit=np.nan,ask=np.nan,roi=np.nan,roi_ci_lo=np.nan,roi_ci_hi=np.nan,t_date=np.nan,p_date=np.nan,t_game=np.nan,p_game=np.nan)
    y=pd.to_numeric(d['y'],errors='coerce')
    ask_col='yes_ask' if side=='YES' else 'no_ask'
    ask=pd.to_numeric(d[ask_col],errors='coerce')
    ok=y.notna()&ask.notna()&(ask>0)&(ask<1)
    d=d.loc[ok]; y=y.loc[ok].astype(float); ask=ask.loc[ok].astype(float)
    if side=='NO': y=1.0-y
    fee=fee_per_dollar(ask.values)
    pnl=(y.values-ask.values)/ask.values - fee
    denom=1.0+fee
    roi_val=float(pnl.sum()/denom.sum()) if denom.sum()>0 else np.nan
    per_bet=pnl/denom
    ds=cluster_stats(per_bet,d['sd'].astype(str).values)
    gs=cluster_stats(per_bet,d['game_key'].astype(str).values)
    return dict(label=label,side=side,n=int(len(d)),games=int(d['game_key'].nunique()),dates=int(d['sd'].nunique()),hit=float(y.mean()),ask=float(ask.mean()),roi=roi_val,roi_ci_lo=ds['ci_lo'],roi_ci_hi=ds['ci_hi'],t_date=ds['t'],p_date=ds['p'],t_game=gs['t'],p_game=gs['p'],C_date=ds['C'],C_game=gs['C'])

def norm_name(s):
    s=str(s)
    for ch in ["\u2018","\u2019","\u02bb","\u02bc"]: s=s.replace(ch,"'")
    s=s.lower().replace('&',' ').replace('-',' ')
    s=re.sub(r"[^a-z0-9 ]"," ",s); s=re.sub(r"\band\b","",s); s=re.sub(r"\bst\b","state",s)
    return re.sub(r"\s+"," ",s).strip()
ALIAS={"appalachian state":"app state","university at albany":"ualbany","seattle":"seattle u","southeastern louisiana":"se louisiana","iu indy":"iu indianapolis","grambling state":"grambling","nicholls state":"nicholls","southern university":"southern","central connecticut state":"central connecticut","tennessee martin":"ut martin","american":"american university","miami fl":"miami","new orleans":"lsu new orleans","usc upstate":"south carolina upstate","penn":"pennsylvania","louisiana monroe":"ul monroe","saint marys":"saint mary's"}
def kn(x): n=norm_name(x); return ALIAS.get(n,n)

def load_cbb_games():
    import duckdb
    con=duckdb.connect(); con.execute("SET memory_limit='512MB'; SET threads=2;")
    g=con.execute(f"""
        SELECT game_id, season, start_utc, home_id, away_id, home_name, away_name,
               home_score, away_score,
               strftime(timezone('America/New_York', CAST(start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS sd,
               CAST(start_utc AS TIMESTAMP) as start_ts
        FROM read_parquet('{CBB_GAMES}') WHERE final=1
    """).df()
    con.close()
    g['sd']=g['sd'].astype(str)
    g['start_ts']=pd.to_datetime(g['start_utc'], utc=True, errors='coerce')
    return g

def build_cbb_depth_features():
    """Season-to-date team depth/physicality features, leak-free (prior games only)."""
    import duckdb
    con=duckdb.connect(); con.execute("SET memory_limit='512MB'; SET threads=2;")
    # player-level per game
    pbox=con.execute(f"""
        SELECT game_id, season, CAST(game_date AS DATE) as game_date, team_id, athlete_id,
               COALESCE(minutes,0) as minutes, COALESCE(starter,false) as starter,
               COALESCE(points,0) as points, COALESCE(rebounds,0) as rebounds,
               COALESCE(assists,0) as assists, COALESCE(turnovers,0) as turnovers,
               COALESCE(field_goals_attempted,0) as fga, COALESCE(field_goals_made,0) as fgm,
               COALESCE(offensive_rebounds,0) as oreb, COALESCE(defensive_rebounds,0) as dreb
        FROM read_parquet('{PBOX26}')
        WHERE minutes IS NOT NULL OR points IS NOT NULL
        UNION ALL
        SELECT game_id, season, CAST(game_date AS DATE) as game_date, team_id, athlete_id,
               COALESCE(minutes,0) as minutes, COALESCE(starter,false) as starter,
               COALESCE(points,0) as points, COALESCE(rebounds,0) as rebounds,
               COALESCE(assists,0) as assists, COALESCE(turnovers,0) as turnovers,
               COALESCE(field_goals_attempted,0) as fga, COALESCE(field_goals_made,0) as fgm,
               COALESCE(offensive_rebounds,0) as oreb, COALESCE(defensive_rebounds,0) as dreb
        FROM read_parquet('{PBOX27}')
        WHERE minutes IS NOT NULL OR points IS NOT NULL
    """).df()
    tbox=con.execute(f"""
        SELECT game_id, season, CAST(game_date AS DATE) as game_date, team_id, team_home_away,
               COALESCE(team_score,0) as team_score, COALESCE(total_rebounds,0) as total_rebounds,
               COALESCE(offensive_rebounds,0) as oreb, COALESCE(defensive_rebounds,0) as dreb,
               COALESCE(turnovers,0) as turnovers, COALESCE(field_goals_attempted,0) as fga,
               COALESCE(free_throws_attempted,0) as fta, COALESCE(assists,0) as assists,
               COALESCE(steals,0) as steals, COALESCE(blocks,0) as blocks, COALESCE(fouls,0) as fouls,
               COALESCE(points_in_paint,0) as points_in_paint
        FROM read_parquet('{TBOX26}')
        UNION ALL
        SELECT game_id, season, CAST(game_date AS DATE) as game_date, team_id, team_home_away,
               COALESCE(team_score,0) as team_score, COALESCE(total_rebounds,0) as total_rebounds,
               COALESCE(offensive_rebounds,0) as oreb, COALESCE(defensive_rebounds,0) as dreb,
               COALESCE(turnovers,0) as turnovers, COALESCE(field_goals_attempted,0) as fga,
               COALESCE(free_throws_attempted,0) as fta, COALESCE(assists,0) as assists,
               COALESCE(steals,0) as steals, COALESCE(blocks,0) as blocks, COALESCE(fouls,0) as fouls,
               COALESCE(points_in_paint,0) as points_in_paint
        FROM read_parquet('{TBOX27}')
    """).df()
    con.close()
    # bench points/minutes per game-team from player box
    pbox['minutes']=pd.to_numeric(pbox['minutes'],errors='coerce').fillna(0)
    pbox['starter']=pbox['starter'].fillna(False).astype(bool)
    pbox['points']=pd.to_numeric(pbox['points'],errors='coerce').fillna(0)
    pbox['rebounds']=pd.to_numeric(pbox['rebounds'],errors='coerce').fillna(0)
    # per game-team aggregates
    gteam=pbox.groupby(['game_id','game_date','team_id','season'],as_index=False).agg(
        total_min=('minutes','sum'),
        bench_min=('minutes', lambda x: x[pbox.loc[x.index,'starter']==False].sum()),
        bench_pts=('points', lambda x: x[pbox.loc[x.index,'starter']==False].sum()),
        starter_pts=('points', lambda x: x[pbox.loc[x.index,'starter']==True].sum()),
        bench_reb=('rebounds', lambda x: x[pbox.loc[x.index,'starter']==False].sum()),
        n_players=('athlete_id','count'),
        n_bench=('starter', lambda x: (~x).sum()),
    )
    # top5 minute share
    def top5_share(g):
        m=g.sort_values('minutes',ascending=False)['minutes'].values
        tot=m.sum()
        if tot<=0: return np.nan
        return float(m[:5].sum()/tot)
    t5=pbox.groupby(['game_id','team_id']).apply(top5_share).reset_index(name='top5_min_share')
    gteam=gteam.merge(t5,on=['game_id','team_id'],how='left')
    # merge team box for physicality
    tbox['game_date']=pd.to_datetime(tbox['game_date'])
    gteam['game_date']=pd.to_datetime(gteam['game_date'])
    gteam=gteam.merge(tbox[['game_id','team_id','team_score','total_rebounds','oreb','dreb','turnovers','fga','fta','fouls','points_in_paint','assists','steals','blocks','team_home_away']], on=['game_id','team_id'], how='left')
    # compute game-level bench share / physicality
    gteam['bench_min_share']=np.where(gteam['total_min']>0, gteam['bench_min']/gteam['total_min'], np.nan)
    gteam['bench_pts_share']=np.where(gteam['team_score']>0, gteam['bench_pts']/gteam['team_score'], np.nan)
    gteam['reb_rate']=gteam['total_rebounds'] # raw, will diff vs opp
    gteam['oreb_rate']=gteam['oreb']
    gteam['paint_proxy']=gteam['points_in_paint']
    gteam['foul_rate']=gteam['fouls']
    # need opponent stats for net bench effect; merge opponent row
    opp=gteam[['game_id','team_id','team_score','total_rebounds','oreb','bench_pts','bench_min','bench_pts_share','bench_min_share','top5_min_share','turnovers','fouls','points_in_paint']].copy()
    opp.columns=['game_id','opp_team_id']+[f'opp_{c}' for c in opp.columns[2:]]
    # self join via game_id but different team
    merged=gteam.merge(opp,on='game_id')
    merged=merged[merged['team_id']!=merged['opp_team_id']].copy()
    # net metrics per game
    merged['margin']=merged['team_score']-merged['opp_team_score']
    merged['bench_pts_margin']=merged['bench_pts']-merged['opp_bench_pts']
    merged['bench_min_share_diff']=merged['bench_min_share']-merged['opp_bench_min_share']
    merged['bench_pts_share_diff']=merged['bench_pts_share']-merged['opp_bench_pts_share']
    merged['top5_min_share_diff']=merged['top5_min_share']-merged['opp_top5_min_share']
    merged['reb_margin']=merged['total_rebounds']-merged['opp_total_rebounds']
    merged['oreb_margin']=merged['oreb']-merged['opp_oreb']
    merged['foul_margin']=merged['fouls']-merged['opp_fouls']
    merged['paint_margin']=merged['points_in_paint']-merged['opp_points_in_paint']
    merged['tov_margin']=merged['opp_turnovers']-merged['turnovers'] # positive=good
    # season-to-date expanding mean (leak-free: shift by 1 game)
    merged=merged.sort_values(['team_id','game_date','game_id'])
    feat_cols=['margin','bench_pts_margin','bench_min_share_diff','bench_pts_share_diff','top5_min_share_diff','reb_margin','oreb_margin','foul_margin','paint_margin','tov_margin','bench_pts_share','bench_min_share','top5_min_share']
    for c in feat_cols:
        merged[f'std_{c}']=merged.groupby(['team_id','season'])[c].transform(lambda s: s.shift(1).expanding().mean())
        merged[f'std_{c}_n']=merged.groupby(['team_id','season'])[c].transform(lambda s: s.shift(1).expanding().count())
    # keep key
    keep=['game_id','game_date','team_id','season','team_home_away'] + [f'std_{c}' for c in feat_cols] + [f'std_{c}_n' for c in feat_cols]
    out=merged[keep].copy()
    log(f'depth features rows={len(out)} teams={out.team_id.nunique()}')
    return out

def build_cbb_entry_panel_bands():
    """Rebuild CBB spread panel for T60/T75/T105/T18 from entry_panel + quote_time_log, with game mapping."""
    import duckdb
    con=duckdb.connect(); con.execute("SET memory_limit='512MB'; SET threads=2;")
    # T60 from entry panel
    t60=con.execute(f"""
        SELECT ticker, series, sport, market_type, game_key, sd, line, line_num, team, depth, bucket, is_main,
               bid, ask, yes_bid, yes_ask, no_bid, no_ask, spread, minutes_to_tip, snapshot_id, snapshot_ts_utc,
               main_line_rank, y, y_source
        FROM read_parquet('{ENTRY}')
        WHERE sport='NCAAB' AND market_type='spread' AND y IS NOT NULL
    """).df()
    t60['entry_band']='T60'
    # quote_time_log bands
    files=sorted(glob.glob(QTL_GLOB))
    bands=pd.DataFrame()
    if files:
        farr="["+",".join("'"+f.replace("'","''")+"'" for f in files)+"]"
        q=f"""
        WITH raw AS (
          SELECT ticker, series, sport, market_type, game_key, line,
                 CAST(bid AS DOUBLE) as bid, CAST(ask AS DOUBLE) as ask,
                 CAST(yes_bid AS DOUBLE) as yes_bid, CAST(yes_ask AS DOUBLE) as yes_ask,
                 CAST(no_bid AS DOUBLE) as no_bid, CAST(no_ask AS DOUBLE) as no_ask,
                 (CAST(ask AS DOUBLE)-CAST(bid AS DOUBLE)) AS width,
                 snapshot_id, snapshot_ts_utc, CAST(minutes_to_tip AS DOUBLE) as minutes_to_tip,
                 CAST(main_line_rank AS DOUBLE) as main_line_rank,
                 strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS sd
          FROM read_parquet({farr}, union_by_name=true)
          WHERE sport='NCAAB' AND series='KXNCAAMBSPREAD' AND pregame AND side='yes'
            AND ask_valid AND bid>0 AND ask>0 AND ask<1 AND (ask-bid)>=0
            AND minutes_to_tip>10 AND minutes_to_tip<=180 AND game_start_utc IS NOT NULL
            AND strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')
                BETWEEN '2026-12-03' AND '2026-12-26'
            AND (ask-bid)<=0.05
            AND ((minutes_to_tip>90 AND minutes_to_tip<=120) OR (minutes_to_tip>60 AND minutes_to_tip<=90) OR (minutes_to_tip>10 AND minutes_to_tip<=30))
        ), banded AS (
          SELECT *, CASE WHEN minutes_to_tip>90 THEN 'T105' WHEN minutes_to_tip>60 THEN 'T75' ELSE 'T18' END AS entry_band,
                 CASE WHEN minutes_to_tip>90 THEN 105.0 WHEN minutes_to_tip>60 THEN 75.0 ELSE 18.0 END AS target
          FROM raw
        ), cnt AS (
          SELECT game_key, entry_band, snapshot_id, count(*) nrows, any_value(target) target, any_value(minutes_to_tip) mtt
          FROM banded GROUP BY 1,2,3
        ), mx AS (SELECT game_key, entry_band, max(nrows) nrows_max FROM cnt GROUP BY 1,2),
        elig AS (SELECT c.* FROM cnt c JOIN mx m USING(game_key,entry_band) WHERE c.nrows=m.nrows_max),
        ranked AS (SELECT *, row_number() OVER (PARTITION BY game_key,entry_band ORDER BY abs(mtt-target), mtt, snapshot_id) rn FROM elig),
        sel AS (SELECT game_key, entry_band, snapshot_id FROM ranked WHERE rn=1)
        SELECT b.ticker,b.series,b.sport,b.market_type,b.game_key,b.line,b.bid,b.ask,b.yes_bid,b.yes_ask,b.no_bid,b.no_ask,b.width as spread,
               b.snapshot_id,b.snapshot_ts_utc,b.minutes_to_tip,b.main_line_rank,b.sd,b.entry_band
        FROM banded b JOIN sel s USING(game_key,entry_band,snapshot_id)
        """
        try:
            bands=con.execute(q).df()
            log(f'bands extracted: {len(bands)} rows; by band={bands.entry_band.value_counts().to_dict()}')
        except Exception as e:
            log(f'band extract error: {e}'); bands=pd.DataFrame()
    con.close()
    # need to enrich bands with is_main, main_line, team, cushion, y etc like 0147 did
    # minimal: compute from line/main_line_rank within game_key+entry_band
    if len(bands):
        bands['line_num']=pd.to_numeric(bands['line'],errors='coerce')
        # identify main row (is_main) per game: rank==1 or min abs rank
        bands['main_line_rank']=pd.to_numeric(bands['main_line_rank'],errors='coerce')
        # main is row with main_line_rank==1 (or smallest)
        idx=bands.groupby(['game_key','entry_band'])['main_line_rank'].idxmin()
        main=bands.loc[idx,['game_key','entry_band','line_num','ticker']].rename(columns={'line_num':'main_line','ticker':'main_ticker'})
        bands=bands.merge(main,on=['game_key','entry_band'],how='left')
        bands['is_main']=bands['ticker']==bands['main_ticker']
        # favorite side proxy: in spreads, the team with negative main line is favorite; but we don't have signed line.
        # Use 0147 logic: is_fav when team == main_team; but we lack team name in qtl extract.
        # Easier: use only T60 from entry_panel for real-ask V11 replication (has team/cushion/is_fav/y). 
        # For T75/T105/T18 we can still replicate by joining y via game_key+ticker from T60? no tickers differ across snapshots? same ticker.
    return t60, bands

def main():
    t0=time.time()
    import duckdb
    con=duckdb.connect(); con.execute("SET memory_limit='700MB'; SET threads=2;")
    # --- Load CBB T60 panel (real asks, graded) ---
    t60=con.execute(f"""
        SELECT ticker, series, sport, market_type, game_key, sd, line as line_num, line as line_raw, team, depth, bucket, is_main,
               bid, ask, yes_bid, yes_ask, no_bid, no_ask, spread, minutes_to_tip, snapshot_id, snapshot_ts_utc,
               main_line_rank, y, y_source
        FROM read_parquet('{ENTRY}')
        WHERE sport='NCAAB' AND market_type='spread' AND y IS NOT NULL
    """).df()
    t60['entry_band']='T60'
    t60['line_num']=pd.to_numeric(t60['line_num'],errors='coerce')
    # derive main_line/is_fav/cushion per game
    main=t60[t60['is_main']==True][['game_key','sd','team','line_num']].drop_duplicates(['game_key','sd'])
    main=main.rename(columns={'team':'main_team','line_num':'main_line'})
    # if multiple mains, pick first
    main=main.groupby(['game_key','sd'],as_index=False).first()
    t60=t60.merge(main,on=['game_key','sd'],how='left')
    # fallback main
    miss=t60['main_line'].isna()
    if miss.any():
        fb=t60.loc[miss].sort_values(['main_line_rank']).groupby(['game_key','sd'],as_index=False).first()[['game_key','sd','team','line_num']]
        fb=fb.rename(columns={'team':'main_team_fb','line_num':'main_line_fb'})
        t60=t60.merge(fb,on=['game_key','sd'],how='left')
        t60['main_team']=t60['main_team'].fillna(t60.get('main_team_fb'))
        t60['main_line']=t60['main_line'].fillna(t60.get('main_line_fb'))
        for c in ['main_team_fb','main_line_fb']:
            if c in t60.columns: t60.drop(columns=[c],inplace=True)
    t60['is_fav']=t60['team'].astype(str)==t60['main_team'].astype(str)
    t60['cushion']=pd.to_numeric(t60['main_line'],errors='coerce')-pd.to_numeric(t60['line_num'],errors='coerce')
    t60['yes_ask']=pd.to_numeric(t60['yes_ask'],errors='coerce')
    t60['no_ask']=pd.to_numeric(t60['no_ask'],errors='coerce')
    t60['y']=pd.to_numeric(t60['y'],errors='coerce')
    log(f'T60 loaded: {len(t60)} rows games={t60.game_key.nunique()} dates={t60.sd.nunique()}')

    # --- Extract T75/T105/T18 from quote_time_log ---
    files=sorted(glob.glob(QTL_GLOB))
    bands=pd.DataFrame()
    if files:
        farr="["+",".join("'"+f.replace("'","''")+"'" for f in files)+"]"
        q=f"""
        WITH raw AS (
          SELECT ticker, series, sport, market_type, game_key, line,
                 CAST(bid AS DOUBLE) as bid, CAST(ask AS DOUBLE) as ask,
                 CAST(yes_bid AS DOUBLE) as yes_bid, CAST(yes_ask AS DOUBLE) as yes_ask,
                 CAST(no_bid AS DOUBLE) as no_bid, CAST(no_ask AS DOUBLE) as no_ask,
                 (CAST(ask AS DOUBLE)-CAST(bid AS DOUBLE)) AS spread_w,
                 snapshot_id, snapshot_ts_utc, CAST(minutes_to_tip AS DOUBLE) as minutes_to_tip,
                 CAST(main_line_rank AS DOUBLE) as main_line_rank,
                 strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS sd
          FROM read_parquet({farr}, union_by_name=true)
          WHERE sport='NCAAB' AND series='KXNCAAMBSPREAD' AND pregame AND side='yes'
            AND ask_valid AND bid>0 AND ask>0 AND ask<1 AND (ask-bid)>=0
            AND minutes_to_tip>10 AND minutes_to_tip<=120 AND game_start_utc IS NOT NULL
            AND strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')
                BETWEEN '2026-12-03' AND '2026-12-26'
            AND (ask-bid)<=0.05
            AND ((minutes_to_tip>90 AND minutes_to_tip<=120) OR (minutes_to_tip>60 AND minutes_to_tip<=90) OR (minutes_to_tip>10 AND minutes_to_tip<=30))
        ), banded AS (
          SELECT *, CASE WHEN minutes_to_tip>90 THEN 'T105' WHEN minutes_to_tip>60 THEN 'T75' ELSE 'T18' END AS entry_band,
                 CASE WHEN minutes_to_tip>90 THEN 105.0 WHEN minutes_to_tip>60 THEN 75.0 ELSE 18.0 END AS target
          FROM raw
        ), cnt AS (
          SELECT game_key, entry_band, snapshot_id, count(*) nrows, any_value(target) target, any_value(minutes_to_tip) mtt
          FROM banded GROUP BY 1,2,3
        ), mx AS (SELECT game_key, entry_band, max(nrows) nrows_max FROM cnt GROUP BY 1,2),
        elig AS (SELECT c.* FROM cnt c JOIN mx m USING(game_key,entry_band) WHERE c.nrows=m.nrows_max),
        ranked AS (SELECT *, row_number() OVER (PARTITION BY game_key,entry_band ORDER BY abs(mtt-target), mtt, snapshot_id) rn FROM elig),
        sel AS (SELECT game_key, entry_band, snapshot_id FROM ranked WHERE rn=1)
        SELECT b.ticker,b.series,b.sport,b.market_type,b.game_key,b.line,b.bid,b.ask,b.yes_bid,b.yes_ask,b.no_bid,b.no_ask,b.spread_w as spread,
               b.snapshot_id,b.snapshot_ts_utc,b.minutes_to_tip,b.main_line_rank,b.sd,b.entry_band
        FROM banded b JOIN sel s USING(game_key,entry_band,snapshot_id)
        """
        bands=con.execute(q).df()
        log(f'bands extracted: {len(bands)} by band={bands.entry_band.value_counts().to_dict()}')
    con.close()

    # Enrich bands: join y/team/is_main/main_line from T60 by ticker (same contract)
    if len(bands):
        bands['line_num']=pd.to_numeric(bands['line'],errors='coerce')
        # y and team/main info from T60 by ticker
        t60_key=t60[['ticker','y','y_source','team','is_main','main_team','main_line','bucket','depth','line_num']].drop_duplicates('ticker')
        t60_key=t60_key.rename(columns={'line_num':'line_num_t60'})
        bands=bands.merge(t60_key,on='ticker',how='left')
        # compute is_fav/cushion
        bands['is_fav']=bands['team'].astype(str)==bands['main_team'].astype(str)
        bands['cushion']=pd.to_numeric(bands['main_line'],errors='coerce')-pd.to_numeric(bands['line_num'],errors='coerce')
        # drop rows without y (can't grade)
        before=len(bands)
        bands=bands[bands['y'].notna()].copy()
        log(f'bands graded: {len(bands)}/{before} (dropped {before-len(bands)} unmatched to T60 ticker)')
    # also enrich T60 with entry_band already set
    # unify columns
    keep_cols=['ticker','series','sport','market_type','game_key','sd','line_num','team','bucket','is_main','bid','ask','yes_bid','yes_ask','no_bid','no_ask','spread','minutes_to_tip','snapshot_id','snapshot_ts_utc','main_line_rank','y','y_source','entry_band','main_team','main_line','is_fav','cushion']
    for c in keep_cols:
        if c not in t60.columns: t60[c]=np.nan
        if len(bands) and c not in bands.columns: bands[c]=np.nan
    panel=pd.concat([t60[keep_cols], bands[keep_cols] if len(bands) else pd.DataFrame(columns=keep_cols)], ignore_index=True)
    panel['yes_ask']=pd.to_numeric(panel['yes_ask'],errors='coerce')
    panel['no_ask']=pd.to_numeric(panel['no_ask'],errors='coerce')
    panel['y']=pd.to_numeric(panel['y'],errors='coerce')
    panel['main_line']=pd.to_numeric(panel['main_line'],errors='coerce')
    panel['cushion']=pd.to_numeric(panel['cushion'],errors='coerce')
    panel['minutes_to_tip']=pd.to_numeric(panel['minutes_to_tip'],errors='coerce')
    log(f'panel total rows={len(panel)} by band={panel.entry_band.value_counts().to_dict()}')
    panel.to_parquet(WORK/'cbb_panel.parquet', index=False)
    return panel

def compute_depth_via_duckdb():
    """Compute season-to-date bench/depth features via DuckDB (memory-light)."""
    import duckdb
    con=duckdb.connect(); con.execute("SET memory_limit='700MB'; SET threads=2; SET temp_directory='/tmp/ducktmp_ac1230';")
    os.makedirs('/tmp/ducktmp_ac1230', exist_ok=True)
    # union player boxes
    con.execute(f"""
    CREATE TEMP VIEW pbox AS
    SELECT game_id, season, CAST(game_date AS DATE) as game_date, team_id, athlete_id,
           COALESCE(TRY_CAST(minutes AS DOUBLE),0) as minutes, COALESCE(starter,false) as starter,
           COALESCE(TRY_CAST(points AS DOUBLE),0) as points, COALESCE(TRY_CAST(rebounds AS DOUBLE),0) as rebounds
    FROM read_parquet('{PBOX26}')
    UNION ALL
    SELECT game_id, season, CAST(game_date AS DATE) as game_date, team_id, athlete_id,
           COALESCE(TRY_CAST(minutes AS DOUBLE),0) as minutes, COALESCE(starter,false) as starter,
           COALESCE(TRY_CAST(points AS DOUBLE),0) as points, COALESCE(TRY_CAST(rebounds AS DOUBLE),0) as rebounds
    FROM read_parquet('{PBOX27}')
    """)
    con.execute(f"""
    CREATE TEMP VIEW tbox AS
    SELECT game_id, season, CAST(game_date AS DATE) as game_date, team_id, team_home_away,
           COALESCE(TRY_CAST(team_score AS DOUBLE),0) as team_score,
           COALESCE(TRY_CAST(total_rebounds AS DOUBLE),0) as total_rebounds,
           COALESCE(TRY_CAST(offensive_rebounds AS DOUBLE),0) as oreb,
           COALESCE(TRY_CAST(turnovers AS DOUBLE),0) as turnovers,
           COALESCE(TRY_CAST(fouls AS DOUBLE),0) as fouls,
           COALESCE(TRY_CAST(points_in_paint AS DOUBLE),0) as points_in_paint
    FROM read_parquet('{TBOX26}')
    UNION ALL
    SELECT game_id, season, CAST(game_date AS DATE) as game_date, team_id, team_home_away,
           COALESCE(TRY_CAST(team_score AS DOUBLE),0) as team_score,
           COALESCE(TRY_CAST(total_rebounds AS DOUBLE),0) as total_rebounds,
           COALESCE(TRY_CAST(offensive_rebounds AS DOUBLE),0) as oreb,
           COALESCE(TRY_CAST(turnovers AS DOUBLE),0) as turnovers,
           COALESCE(TRY_CAST(fouls AS DOUBLE),0) as fouls,
           COALESCE(TRY_CAST(points_in_paint AS DOUBLE),0) as points_in_paint
    FROM read_parquet('{TBOX27}')
    """)
    # per-game-team bench metrics
    con.execute("""
    CREATE TEMP TABLE gteam AS
    WITH base AS (
      SELECT game_id, season, game_date, team_id,
             SUM(minutes) as total_min,
             SUM(CASE WHEN NOT starter THEN minutes ELSE 0 END) as bench_min,
             SUM(CASE WHEN NOT starter THEN points ELSE 0 END) as bench_pts,
             SUM(CASE WHEN starter THEN points ELSE 0 END) as starter_pts,
             COUNT(*) as n_players,
             SUM(CASE WHEN NOT starter THEN 1 ELSE 0 END) as n_bench
      FROM pbox GROUP BY 1,2,3,4
    ), ranked AS (
      SELECT game_id, team_id, minutes,
             ROW_NUMBER() OVER (PARTITION BY game_id, team_id ORDER BY minutes DESC) as rn
      FROM pbox
    ), top5 AS (
      SELECT game_id, team_id,
             SUM(CASE WHEN rn<=5 THEN minutes ELSE 0 END) as top5_min,
             SUM(minutes) as all_min
      FROM ranked GROUP BY 1,2
    )
    SELECT b.*, CASE WHEN t.all_min>0 THEN t.top5_min/t.all_min ELSE NULL END as top5_min_share
    FROM base b LEFT JOIN top5 t USING(game_id,team_id)
    """)
    # join team box and opponent
    con.execute("""
    CREATE TEMP TABLE gteam2 AS
    SELECT g.*, tb.team_score, tb.total_rebounds, tb.oreb, tb.turnovers, tb.fouls, tb.points_in_paint, tb.team_home_away
    FROM gteam g LEFT JOIN tbox tb USING(game_id,team_id)
    """)
    con.execute("""
    CREATE TEMP TABLE gteam3 AS
    SELECT a.*, b.team_score as opp_score, b.total_rebounds as opp_reb, b.oreb as opp_oreb,
           b.turnovers as opp_tov, b.fouls as opp_fouls, b.points_in_paint as opp_paint,
           b.bench_pts as opp_bench_pts, b.bench_min as opp_bench_min, b.total_min as opp_total_min,
           b.top5_min_share as opp_top5_min_share
    FROM gteam2 a JOIN gteam2 b ON a.game_id=b.game_id AND a.team_id<>b.team_id
    """)
    # net metrics
    con.execute("""
    CREATE TEMP TABLE gnet AS
    SELECT *, 
      (team_score-opp_score) as margin,
      (bench_pts-opp_bench_pts) as bench_pts_margin,
      CASE WHEN total_min>0 THEN bench_min/total_min ELSE NULL END as bench_min_share,
      CASE WHEN opp_total_min>0 THEN opp_bench_min/opp_total_min ELSE NULL END as opp_bench_min_share,
      CASE WHEN team_score>0 THEN bench_pts/team_score ELSE NULL END as bench_pts_share,
      CASE WHEN opp_score>0 THEN opp_bench_pts/opp_score ELSE NULL END as opp_bench_pts_share,
      (total_rebounds-opp_reb) as reb_margin,
      (oreb-opp_oreb) as oreb_margin,
      (fouls-opp_fouls) as foul_margin,
      (points_in_paint-opp_paint) as paint_margin,
      (opp_tov-turnovers) as tov_margin
    FROM gteam3
    """)
    # season-to-date expanding mean (leak-free: exclude current game via window rows preceding)
    feat_cols=['margin','bench_pts_margin','bench_min_share','bench_pts_share','top5_min_share','reb_margin','oreb_margin','foul_margin','paint_margin','tov_margin']
    # We'll compute S2D as avg of prior games in same season/team ordered by game_date, game_id
    sel = ",\n".join([f"AVG({c}) OVER (PARTITION BY team_id, season ORDER BY game_date, game_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) as std_{c}" for c in feat_cols])
    sel_n = ",\n".join([f"COUNT({c}) OVER (PARTITION BY team_id, season ORDER BY game_date, game_id ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) as std_{c}_n" for c in feat_cols])
    con.execute(f"""
    CREATE TEMP TABLE gfeat AS
    SELECT game_id, game_date, team_id, season, team_home_away,
           {sel}, {sel_n}
    FROM gnet
    """)
    df=con.execute("SELECT * FROM gfeat").df()
    con.close()
    log(f'depth features: {len(df)} rows teams={df.team_id.nunique()}')
    return df

def map_panel_to_games(panel, games):
    """Map CBB panel rows to canonical game_id/team_id using team names + ET date."""
    # build name lookup per game/date
    g=games.copy()
    g['home_n']=g['home_name'].map(kn)
    g['away_n']=g['away_name'].map(kn)
    # also try home_display? not in our load
    # build dict (sd, norm_name) -> (game_id, team_id, side)
    rows=[]
    for _,r in g.iterrows():
        rows.append({'sd':r['sd'],'n':r['home_n'],'game_id':r['game_id'],'team_id':r['home_id'],'side':'home','opp_id':r['away_id']})
        rows.append({'sd':r['sd'],'n':r['away_n'],'game_id':r['game_id'],'team_id':r['away_id'],'side':'away','opp_id':r['home_id']})
    lut=pd.DataFrame(rows)
    # manual alias extras from 0147
    extra_alias={
        'albany':'ualbany','massachusetts':'massachusetts','umass':'massachusetts','ole miss':'mississippi',
        'uconn':'connecticut','pitt':'pittsburgh','nc state':'nc state','ncst':'nc state','miami (fl)':'miami',
        'miami ohio':'miami oh','st johns':"st john's",'st john\'s':"st john's",'st. john\'s':"st john's",
        'saint josephs':"saint joseph's",'st josephs':"saint joseph's",'st bonaventure':'st bonaventure',
        'st bonaventure bonnies':'st bonaventure','saint marys':"saint mary's",'st marys':"saint mary's",
        'loyola chicago':'loyola chicago','loyola marymount':'loyola marymount','unc':'north carolina',
        'usc':'southern california','ucf':'ucf','lsu':'lsu','smu':'smu','vcu':'vcu','byu':'byu','uab':'uab',
        'utep':'utep','utsa':'utsa','unlv':'unlv','ucsb':'uc santa barbara','uc san diego':'uc san diego',
        'ucsd':'uc san diego','hawaii':"hawai'i",'hawai\'i':"hawai'i",'umkc':'kansas city',
    }
    def kn2(x):
        n=kn(x); return extra_alias.get(n,n)
    p=panel.copy()
    p['team_n']=p['team'].map(kn2)
    lut['n2']=lut['n'].map(kn2)
    # merge
    m=p.merge(lut[['sd','n2','game_id','team_id','side','opp_id']], left_on=['sd','team_n'], right_on=['sd','n2'], how='left')
    # for rows that didn't match, try fuzzy within same sd
    unmatched=m['game_id'].isna()
    log(f'mapped rows={len(m)-unmatched.sum()}/{len(m)} unmatched={unmatched.sum()}')
    if unmatched.any():
        # try direct join on main team names from games using normalized names
        # build sd->list of (name,game_id,team_id,side,opp_id)
        bysd={}
        for _,r in lut.iterrows():
            bysd.setdefault(r['sd'],[]).append((r['n2'],r['game_id'],r['team_id'],r['side'],r['opp_id']))
        def fuzzy(row):
            cand=bysd.get(row['sd'],[])
            best=None; bests=0
            for name,gid,tid,side,opp in cand:
                s=0
                if row['team_n']==name: s=1.0
                elif row['team_n'] in name or name in row['team_n']: s=0.9
                else:
                    # token overlap
                    a=set(row['team_n'].split()); b=set(name.split())
                    if a and b: s=len(a&b)/max(len(a),len(b))
                if s>bests: bests=s; best=(gid,tid,side,opp,name)
            if bests>=0.8: return pd.Series({'game_id2':best[0],'team_id2':best[1],'side2':best[2],'opp_id2':best[3],'match_name':best[4],'match_score':bests})
            return pd.Series({'game_id2':np.nan,'team_id2':np.nan,'side2':np.nan,'opp_id2':np.nan,'match_name':np.nan,'match_score':bests})
        idx=m.index[unmatched]
        # limit fuzzy to unique (sd,team_n)
        uniq=m.loc[unmatched,['sd','team_n']].drop_duplicates()
        fb=uniq.apply(fuzzy,axis=1)
        uniq=pd.concat([uniq.reset_index(drop=True),fb.reset_index(drop=True)],axis=1)
        m=m.merge(uniq,on=['sd','team_n'],how='left')
        for col,src in [('game_id','game_id2'),('team_id','team_id2'),('side','side2'),('opp_id','opp_id2')]:
            if src in m.columns:
                m[col]=m[col].where(m[col].notna(), m[src])
        still=m['game_id'].isna().sum()
        log(f'after fuzzy: mapped={len(m)-still}/{len(m)} still_unmatched={still}')
    # attach game start/score
    gm=games[['game_id','start_ts','home_id','away_id','home_score','away_score']].drop_duplicates('game_id')
    m=m.merge(gm,on='game_id',how='left')
    # map main_team -> fav/dog team ids
    if 'main_team' in m.columns:
        m['main_team_n']=m['main_team'].astype(str).map(kn2)
        mt = m[['sd','main_team_n']].drop_duplicates()
        mt = mt.merge(lut[['sd','n2','team_id','opp_id']].rename(columns={'n2':'main_team_n','team_id':'fav_team_id','opp_id':'dog_team_id'}), on=['sd','main_team_n'], how='left')
        m=m.merge(mt[['sd','main_team_n','fav_team_id','dog_team_id']].drop_duplicates(['sd','main_team_n']), on=['sd','main_team_n'], how='left', suffixes=('','_mt'))
        for col in ['fav_team_id','dog_team_id']:
            mtc=col+'_mt'
            if mtc in m.columns:
                m[col]=m[col].where(m[col].notna(), m[mtc]); m.drop(columns=[mtc],inplace=True)
    else:
        m['fav_team_id']=np.nan; m['dog_team_id']=np.nan
    # fallback from is_fav row itself
    if 'is_fav' in m.columns and 'team_id' in m.columns:
        fav_mask=m['is_fav']==True
        if 'fav_team_id' not in m.columns: m['fav_team_id']=np.nan
        if 'dog_team_id' not in m.columns: m['dog_team_id']=np.nan
        m.loc[fav_mask & m['fav_team_id'].isna(), 'fav_team_id'] = m.loc[fav_mask & m['fav_team_id'].isna(), 'team_id']
        if 'opp_id' in m.columns:
            m.loc[fav_mask & m['dog_team_id'].isna(), 'dog_team_id'] = m.loc[fav_mask & m['dog_team_id'].isna(), 'opp_id']
    return m


def attach_depth(panel, feat):
    """Attach S2D depth features for fav and dog teams."""
    f=feat.copy()
    f['game_id']=pd.to_numeric(f['game_id'],errors='coerce')
    f['team_id']=pd.to_numeric(f['team_id'],errors='coerce')
    fav=f.rename(columns={c:f'fav_{c}' for c in f.columns if c.startswith('std_') or c=='team_home_away'})
    fav=fav.rename(columns={'team_id':'fav_team_id'})
    keep=['game_id','fav_team_id']+[c for c in fav.columns if c.startswith('fav_std_') or c=='fav_team_home_away']
    panel=panel.merge(fav[keep].drop_duplicates(['game_id','fav_team_id']), on=['game_id','fav_team_id'], how='left')
    dog=f.rename(columns={c:f'dog_{c}' for c in f.columns if c.startswith('std_') or c=='team_home_away'})
    dog=dog.rename(columns={'team_id':'dog_team_id'})
    keep=['game_id','dog_team_id']+[c for c in dog.columns if c.startswith('dog_std_') or c=='dog_team_home_away']
    panel=panel.merge(dog[keep].drop_duplicates(['game_id','dog_team_id']), on=['game_id','dog_team_id'], how='left')
    for base in ['std_margin','std_bench_pts_margin','std_bench_min_share','std_bench_pts_share','std_top5_min_share','std_reb_margin','std_oreb_margin','std_foul_margin','std_paint_margin','std_tov_margin']:
        fc=f'fav_{base}'; dc=f'dog_{base}'
        if fc in panel.columns and dc in panel.columns:
            panel[f'diff_{base}']=pd.to_numeric(panel[fc],errors='coerce')-pd.to_numeric(panel[dc],errors='coerce')
    panel['diff_bench_min_share']=pd.to_numeric(panel.get('diff_std_bench_min_share'),errors='coerce')
    panel['diff_bench_pts_margin']=pd.to_numeric(panel.get('diff_std_bench_pts_margin'),errors='coerce')
    panel['diff_reb_margin']=pd.to_numeric(panel.get('diff_std_reb_margin'),errors='coerce')
    panel['diff_top5_min_share']=pd.to_numeric(panel.get('diff_std_top5_min_share'),errors='coerce')
    panel['diff_paint_margin']=pd.to_numeric(panel.get('diff_std_paint_margin'),errors='coerce')
    cov=panel['diff_bench_min_share'].notna().mean() if 'diff_bench_min_share' in panel.columns else 0
    log(f'depth attached: coverage diff_bench_min_share={cov:.3f}')
    return panel

def run_real_ask_v11_replication(panel):
    """Test 1: V11 exact replication across entry bands on CBB real asks."""
    rows=[]
    d=panel.copy()
    d['yes_ask']=pd.to_numeric(d['yes_ask'],errors='coerce')
    d['main_line']=pd.to_numeric(d['main_line'],errors='coerce')
    d['cushion']=pd.to_numeric(d['cushion'],errors='coerce')
    # V11: T-75, favorite cushion, main_line>=21, real YES ask 85-95
    base = d['is_fav'].eq(True) & (d['cushion']>0) & d['y'].notna()
    for band in ['T60','T75','T105','T18']:
        m = base & d['entry_band'].eq(band) & (d['main_line']>=10) & (d['yes_ask']>=0.85-EPS) & (d['yes_ask']<=0.95+EPS)
        r=eval_side(d,m,'YES',f'{band} V1 main>=10 ask85-95')
        rows.append({**r,'family':'real_ask_v11_replication','band':band,'rule':'main>=10'})
        for thr in [15,18,21,25]:
            m2 = base & d['entry_band'].eq(band) & (d['main_line']>=thr) & (d['yes_ask']>=0.85-EPS) & (d['yes_ask']<=0.95+EPS)
            r2=eval_side(d,m2,'YES',f'{band} main>={thr} ask85-95')
            rows.append({**r2,'family':'real_ask_v11_replication','band':band,'rule':f'main>={thr}'})
        # inverse
        m_inv = base & d['entry_band'].eq(band) & (d['main_line']>=21) & (d['yes_ask']>=0.85-EPS) & (d['yes_ask']<=0.95+EPS)
        r3=eval_side(d,m_inv,'NO',f'{band} inverse main>=21 ask85-95')
        rows.append({**r3,'family':'real_ask_v11_replication','band':band,'rule':'inverse_main>=21'})
    # early/late stability for V11 T75
    v11 = base & d['entry_band'].eq('T75') & (d['main_line']>=21) & (d['yes_ask']>=0.85-EPS) & (d['yes_ask']<=0.95+EPS)
    for name,mask in [('T75 V11 early<=2026-12-13', v11 & (d['sd']<='2026-12-13')),
                      ('T75 V11 late>=2026-12-16', v11 & (d['sd']>='2026-12-16'))]:
        rows.append({**eval_side(d,mask,'YES',name),'family':'stability','band':'T75','rule':name})
    # one-rung-per-game
    v11d=d.loc[v11].copy()
    if len(v11d):
        v11d['abs90']= (v11d['yes_ask']-0.90).abs()
        v11d=v11d.sort_values(['game_key','abs90']).drop_duplicates('game_key')
        mask_one = d.index.isin(v11d.index)
        rows.append({**eval_side(d,mask_one,'YES','T75 V11 one-rung/game closest90'),'family':'stability','band':'T75','rule':'one_rung'})
    # underdog-side mirror (placebo): underdog cushion? underdog is NOT fav; cushion<0 means dog getting points? 
    # mirror: dog side where cushion negative in magnitude? use is_fav==False and cushion < 0? actually cushion=main_line-line; for fav cushion>0.
    # underdog mirror: take !is_fav rows but structure is by team ticker; better use NO side on dog-favored? 
    # Simpler placebo: underdog receiving cushion (is_fav False, line > main_line => cushion < 0) YES ask 85-95
    for band in ['T75','T60']:
        m_dog = d['is_fav'].eq(False) & (d['cushion'] < 0) & (d['main_line']>=21) & d['y'].notna() & d['entry_band'].eq(band) & (d['yes_ask']>=0.85-EPS) & (d['yes_ask']<=0.95+EPS)
        rows.append({**eval_side(d,m_dog,'YES',f'{band} UNDERDOG mirror main>=21 ask85-95'),'family':'placebo','band':band,'rule':'underdog_mirror'})
    return pd.DataFrame(rows)

def run_depth_test(panel):
    """Test 2: does bench/depth differential improve V11?"""
    rows=[]
    d=panel.copy()
    d['yes_ask']=pd.to_numeric(d['yes_ask'],errors='coerce')
    base = d['is_fav'].eq(True) & (d['cushion']>0) & d['y'].notna() & d['entry_band'].eq('T75') & (d['main_line']>=21) & (d['yes_ask']>=0.85-EPS) & (d['yes_ask']<=0.95+EPS)
    dv=d.loc[base].copy()
    if len(dv)==0:
        return pd.DataFrame(rows), {'note':'no V11 rows'}
    # depth coverage
    feat='diff_std_bench_min_share'
    cov = dv[feat].notna().mean()
    # tertiles on diff_bench_min_share (higher = fav deeper bench)
    sub=dv[dv[feat].notna()].copy()
    if len(sub) < 30:
        return pd.DataFrame(rows), {'note':'insufficient depth coverage','n':len(sub)}
    sub['tertile']=pd.qcut(sub[feat], 3, labels=['T1_dog_deeper','T2_mid','T3_fav_deeper'], duplicates='drop')
    for t in ['T1_dog_deeper','T2_mid','T3_fav_deeper']:
        mask = d.index.isin(sub[sub['tertile']==t].index)
        rows.append({**eval_side(d,mask,'YES',f'V11 T75 depth tertile {t}'), 'family':'depth_tertile','feature':feat,'tertile':t})
    # also top5_min_share diff (lower top5 share = deeper)
    feat2='diff_std_top5_min_share'
    sub2=dv[dv[feat2].notna()].copy()
    if len(sub2)>=30:
        # for top5 share: lower means more depth. diff = fav-dog; negative means fav more distributed.
        # we want "fav deeper" => fav lower top5 share => diff negative
        sub2['tertile']=pd.qcut(sub2[feat2],3,labels=['T1_fav_more_distributed','T2_mid','T3_fav_more_concentrated'],duplicates='drop')
        for t in sub2['tertile'].dropna().unique():
            mask=d.index.isin(sub2[sub2['tertile']==t].index)
            rows.append({**eval_side(d,mask,'YES',f'V11 T75 top5share tertile {t}'), 'family':'depth_tertile','feature':feat2,'tertile':str(t)})
    # rebounding/physicality
    for feat3,label3 in [('diff_std_reb_margin','reb_margin'),('diff_std_paint_margin','paint_margin'),('diff_std_bench_pts_margin','bench_pts_margin')]:
        sub3=dv[dv[feat3].notna()].copy()
        if len(sub3)>=30:
            sub3['tertile']=pd.qcut(sub3[feat3],3,labels=['T1_low','T2_mid','T3_high'],duplicates='drop')
            for t in ['T1_low','T2_mid','T3_high']:
                mask=d.index.isin(sub3[sub3['tertile']==t].index)
                rows.append({**eval_side(d,mask,'YES',f'V11 T75 {label3} tertile {t}'), 'family':'depth_tertile','feature':feat3,'tertile':t})
    # placebo: shuffled depth
    sub_shuf=dv[dv[feat].notna()].copy().copy()
    if len(sub_shuf)>=30:
        shuf_rois=[]
        for i in range(200):
            s=sub_shuf.copy()
            s['shuf']=rng.permutation(s[feat].values)
            s['tertile']=pd.qcut(s['shuf'],3,labels=['T1','T2','T3'],duplicates='drop')
            hi=s[s['tertile']=='T3']
            lo=s[s['tertile']=='T1']
            if len(hi)==0 or len(lo)==0: continue
            def roi_of(x):
                ask=pd.to_numeric(x['yes_ask'],errors='coerce').values; y=pd.to_numeric(x['y'],errors='coerce').values
                fee=fee_per_dollar(ask); pnl=(y-ask)/ask-fee; denom=1+fee; return float(pnl.sum()/denom.sum())
            shuf_rois.append(roi_of(hi)-roi_of(lo))
        rows.append({'label':'V11 depth shuffled placebo delta(T3-T1)','family':'placebo','n':len(sub_shuf),'roi':float(np.mean(shuf_rois)) if shuf_rois else np.nan,
                     'p_date':float(np.mean(np.array(shuf_rois)>= (rows[2]['roi']-rows[0]['roi']) if len(rows)>=3 and np.isfinite(rows[2].get('roi',np.nan)) and np.isfinite(rows[0].get('roi',np.nan)) else False)) if shuf_rois else np.nan,
                     'note':f'shuffled {len(shuf_rois)}x; real delta vs shuffled'})
    return pd.DataFrame(rows), {'coverage':float(cov),'n_v11':int(len(dv)),'n_with_depth':int(dv[feat].notna().sum())}

def run_proxy_season_replication(games):
    """Proxy: use CBB closing_lines (main spread) to test 'big favorite covers cushion-like margin' concept.
    NO real ask / NO alt ladder => cannot claim ROI/EDGE. Reports cover rates only.
    """
    import duckdb
    con=duckdb.connect(); con.execute("SET memory_limit='512MB'; SET threads=2;")
    q=f"""
    SELECT c.game_id, c.season, c.home_spread, c.away_spread, c.book, c.phase,
           g.home_score, g.away_score,
           strftime(timezone('America/New_York', CAST(g.start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS sd
    FROM read_parquet('{CBB_CLOSE}') c
    JOIN read_parquet('{CBB_GAMES}') g USING(game_id)
    WHERE c.home_spread IS NOT NULL AND g.final=1 AND c.phase='explicit_close'
    """
    cl=con.execute(q).df(); con.close()
    cl['sd']=cl['sd'].astype(str)
    # for each game keep one row (prefer DraftKings)
    cl['prio']=cl['book'].map({'DraftKings':0}).fillna(1)
    cl=cl.sort_values(['game_id','prio']).drop_duplicates('game_id')
    # favorite is side with negative spread
    # home favorite if home_spread < 0
    rows=[]
    for fav_side in ['home','away']:
        if fav_side=='home':
            d=cl[cl['home_spread']<0].copy()
            d['main_line']=(-d['home_spread']).astype(float)  # favorite gives points
            d['margin']= (d['home_score']-d['away_score']).astype(float) # favorite margin
        else:
            d=cl[cl['away_spread']<0].copy()
            d['main_line']=(-d['away_spread']).astype(float)
            d['margin']=(d['away_score']-d['home_score']).astype(float)
        # cushion concept: alternate line below main line by X => cover if margin > (main_line - cushion)
        # i.e. favorite covers main_line-cushion. equivalent to asking margin > line_alt
        # we can test at "main-?": but we don't know which cushion. Use fixed cushions 5,7,10 points.
        for thr in [10,15,18,21,25]:
            dd=d[d['main_line']>=thr].copy()
            for cushion in [5,7,10]:
                dd2=dd.copy()
                dd2['alt_line']=dd2['main_line']-cushion
                dd2['covered']=(dd2['margin']>dd2['alt_line']).astype(float)
                for season, gdf in dd2.groupby('season'):
                    n=len(gdf); hit=gdf['covered'].mean()
                    rows.append({'family':'proxy_closing_no_ask','season':int(season),'fav_side':fav_side,'main_thr':thr,'cushion_pts':cushion,'n':n,'cover_rate':float(hit),'dates':int(gdf['sd'].nunique())})
    out=pd.DataFrame(rows)
    # aggregate across sides
    agg=out.groupby(['family','season','main_thr','cushion_pts'],as_index=False).agg(n=('n','sum'),cover_rate=('cover_rate',lambda x: np.average(x, weights=out.loc[x.index,'n'])))
    agg['dates']=out.groupby(['season','main_thr','cushion_pts'])['dates'].sum().values
    return out, agg

def run_proxy_synthetic_alt():
    """Proxy on oos_synthetic_alts (fair p/y, NO real asks). BANNED for ROI claims."""
    import duckdb
    con=duckdb.connect(); con.execute("SET memory_limit='512MB'; SET threads=2;")
    p=con.execute(f"""
        SELECT season, game_day as sd, kind, line, direction, p as fair_p, y
        FROM read_parquet('{BASE}/data/cbb/oos_synthetic_alts.parquet')
        WHERE kind='synthetic_alt_spread'
    """).df()
    con.close()
    # direction? check
    # We can't know favorite/underdog cushion without main line context. 
    # But we can report distribution; mark as not usable for V11.
    return {'n':len(p),'seasons':sorted(p['season'].unique().tolist()),'note':'synthetic fair p only; no real ask; cannot map to V11 favorite-cushion without main line; NOT USED for ROI/edge'}

def run_logistic_depth_model(panel):
    """Lightweight logistic baseline: does depth improve predicted cover prob within V11?"""
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import Pipeline
    from sklearn.metrics import brier_score_loss, roc_auc_score
    d=panel.copy()
    d['yes_ask']=pd.to_numeric(d['yes_ask'],errors='coerce')
    base = d['is_fav'].eq(True) & (d['cushion']>0) & d['y'].notna() & d['entry_band'].eq('T75') & (d['main_line']>=21) & (d['yes_ask']>=0.85-EPS) & (d['yes_ask']<=0.95+EPS)
    dv=d.loc[base].copy()
    feats=['diff_std_bench_min_share','diff_std_bench_pts_margin','diff_std_top5_min_share','diff_std_reb_margin','diff_std_oreb_margin','diff_std_paint_margin','diff_std_foul_margin','diff_std_tov_margin','fav_std_bench_min_share']
    for f in feats: dv[f]=pd.to_numeric(dv[f],errors='coerce')
    dv=dv.dropna(subset=feats+['y','yes_ask'])
    if len(dv)<60:
        return {'note':'insufficient rows for model','n':len(dv)}
    # walk-forward by date: train on early, test on late
    dates=sorted(dv['sd'].unique())
    split_idx=max(1,int(len(dates)*0.6))
    train_dates=set(dates[:split_idx]); test_dates=set(dates[split_idx:])
    tr=dv[dv['sd'].isin(train_dates)]; te=dv[dv['sd'].isin(test_dates)]
    if len(te)<20 or len(tr)<20:
        # fallback: simple in-sample coefficients with caveat
        X=dv[feats].values; y=dv['y'].values
        pipe=Pipeline([('sc',StandardScaler()),('lr',LogisticRegression(max_iter=500, C=1.0))])
        pipe.fit(X,y)
        coefs=dict(zip(feats, pipe.named_steps['lr'].coef_[0].tolist()))
        return {'note':'in-sample only (too few dates for split)','n':len(dv),'train_n':len(tr),'test_n':len(te),'coefs':coefs}
    Xtr=tr[feats].values; ytr=tr['y'].values; Xte=te[feats].values; yte=te['y'].values
    # baseline: ask only (calibrated constant)
    p_base=tr['y'].mean()*np.ones(len(te))
    # model with depth
    pipe=Pipeline([('sc',StandardScaler()),('lr',LogisticRegression(max_iter=500,C=1.0))])
    pipe.fit(Xtr,ytr)
    p_model=pipe.predict_proba(Xte)[:,1]
    # ask baseline
    p_ask=te['yes_ask'].values
    res={
        'n_train':int(len(tr)),'n_test':int(len(te)),'train_dates':len(train_dates),'test_dates':len(test_dates),
        'brier_model':float(brier_score_loss(yte,p_model)),
        'brier_ask':float(brier_score_loss(yte,p_ask)),
        'brier_const':float(brier_score_loss(yte,p_base)),
        'auc_model':float(roc_auc_score(yte,p_model)) if len(np.unique(yte))>1 else np.nan,
        'hit_test':float(yte.mean()), 'ask_mean_test':float(p_ask.mean()),
        'coefs':dict(zip(feats, pipe.named_steps['lr'].coef_[0].tolist())),
        'intercept':float(pipe.named_steps['lr'].intercept_[0]),
    }
    # does top model tercile beat bottom on test?
    te2=te.copy(); te2['p_model']=p_model
    te2['ter']=pd.qcut(te2['p_model'],3,labels=['low','mid','high'],duplicates='drop')
    for t in ['low','mid','high']:
        sub=te2[te2['ter']==t]
        if len(sub)==0: continue
        ask=sub['yes_ask'].values; y=sub['y'].values
        fee=fee_per_dollar(ask); pnl=(y-ask)/ask-fee; denom=1+fee
        res[f'roi_{t}']=float(pnl.sum()/denom.sum())
        res[f'n_{t}']=int(len(sub)); res[f'hit_{t}']=float(y.mean()); res[f'ask_{t}']=float(ask.mean())
    return res

def main():
    t0=time.time()
    log('START')
    panel = build_cbb_entry_panel_bands()
    # build_cbb_entry_panel_bands returns panel df (enriched) 
    if isinstance(panel, tuple):
        panel = panel[0]
    games = load_cbb_games()
    panel = map_panel_to_games(panel, games)
    # depth features
    feat = compute_depth_via_duckdb()
    panel = attach_depth(panel, feat)
    # keep compact panel
    keep_extra=['game_id','team_id','fav_team_id','dog_team_id','start_ts','home_score','away_score']
    panel.to_parquet(WORK/'cbb_panel_enriched.parquet', index=False)
    log(f'enriched panel saved: {len(panel)} rows')

    # Test 1: real-ask V11 replication
    res1 = run_real_ask_v11_replication(panel)
    log(f'test1 rows={len(res1)}')

    # Test 2: depth
    res2, depth_meta = run_depth_test(panel)
    log(f'test2 rows={len(res2)} meta={depth_meta}')

    # Test 4: logistic
    model_res = run_logistic_depth_model(panel)
    log(f'model: {model_res.get("note","ok")}')

    # Proxy season replication (closing lines, no ask) - clearly labeled
    proxy_rows, proxy_agg = run_proxy_season_replication(games)
    proxy_agg.to_csv(WORK/'proxy_closing_cover_by_season.csv', index=False)
    synth = run_proxy_synthetic_alt()

    # assemble ledger
    ledger = pd.concat([res1, res2], ignore_index=True) if len(res2) else res1.copy()
    # BH/Holm over ROI p-values only (the formal tests)
    roi_mask = ledger['p_date'].notna() & ledger['family'].isin(['real_ask_v11_replication','stability','depth_tertile','placebo'])
    pvals = ledger.loc[roi_mask,'p_date'].astype(float).values
    q,h = bh_holm(pvals)
    ledger.loc[roi_mask,'bh_q'] = q
    ledger.loc[roi_mask,'holm_p'] = h
    ledger.to_csv(OUT_LEDGER, index=False)

    # shadow template
    v11 = panel[(panel['is_fav']==True) & (panel['cushion']>0) & (panel['entry_band']=='T75') & (panel['main_line']>=21) & (panel['yes_ask']>=0.85-EPS) & (panel['yes_ask']<=0.95+EPS)].copy()
    shadow_cols=['sd','game_key','ticker','team','main_team','main_line','line_num','yes_ask','no_ask','minutes_to_tip','snapshot_ts_utc','diff_std_bench_min_share','diff_std_bench_pts_margin','diff_std_reb_margin']
    for c in shadow_cols:
        if c not in v11.columns: v11[c]=np.nan
    shadow=v11[shadow_cols].drop_duplicates()
    shadow['would_bet_rule']='V11_T75_main>=21_fav_cushion_yesask_85_95c'
    shadow['real_fill_ask']='RECORD_AT_T75_PROSPECTIVE'
    shadow['outcome_y']='PENDING'
    shadow.to_csv(OUT_SHADOW, index=False)

    # decision
    v11_rows = ledger[ledger['label'].str.contains('T75 main>=21 ask85-95', na=False) & (ledger['family']=='real_ask_v11_replication') & (ledger['side']=='YES')]
    v11_main = v11_rows.iloc[0].to_dict() if len(v11_rows) else {}
    # stability
    early = ledger[ledger['label'].str.contains('early<=2026-12-13', na=False)]
    late = ledger[ledger['label'].str.contains('late>=2026-12-16', na=False)]
    early_r=early.iloc[0].to_dict() if len(early) else {}
    late_r=late.iloc[0].to_dict() if len(late) else {}
    # depth monotone?
    depth_rows = ledger[ledger['family']=='depth_tertile']
    depth_monotone=False
    depth_summary={}
    if len(depth_rows):
        for feat_name,grp in depth_rows.groupby('feature'):
            g=grp.set_index('tertile')['roi']
            depth_summary[feat_name]=grp[['tertile','n','hit','ask','roi','roi_ci_lo','roi_ci_hi','t_date','p_date']].to_dict('records')
    
    # cert criteria
    cert=False
    reasons=[]
    if v11_main:
        if not (v11_main.get('roi',-1)>0): reasons.append('ROI_not_positive')
        if not (v11_main.get('t_date',0) and v11_main['t_date']>=3.0): reasons.append('t_date<3')
        if not (v11_main.get('bh_q',1) is not None and v11_main.get('bh_q',1)<0.05): reasons.append('BH_q>=0.05')
        if not (v11_main.get('n',0)>=30): reasons.append('n<30')
        if not (v11_main.get('dates',0)>=6): reasons.append('dates<6')
        # stability
        if late_r and (late_r.get('p_date',1) is None or late_r.get('p_date',1)>0.05 or late_r.get('roi',0)<=0):
            reasons.append('late_window_not_significant_or_not_positive')
        if early_r and early_r.get('hit',0)>=0.999:
            reasons.append('early_window_degenerate_all_hit')
        # depth not shown
        reasons.append('depth_feature_not_confirmed_out_of_sample (no F2 holdout; no prospective shadow yet)')
        cert = len([r for r in reasons if r!='depth_feature_not_confirmed_out_of_sample (no F2 holdout; no prospective shadow yet)'])==0
    else:
        reasons.append('V11_row_missing')

    # maker sim
    maker_note='NOT RUN: shadow_sim.parquet exists but maker_fill_simulator requires raw shadow_quotes.db/bid-ask dynamics per CoS-064; this study uses real taker asks only. No maker ROI claim.'
    shadow_sim_exists = (RUN/'fbq404_work/shadow_sim.parquet').exists()

    verdict = 'KILL (not certifiable)' if not cert else 'CERTIFIED (real-ask, depth-supported)'
    # more nuanced
    if v11_main and v11_main.get('roi',0)>0 and v11_main.get('p_date',1)<0.05 and not cert:
        verdict='CANDIDATE / NOT CERTIFIED (fails stability/certification gates)'

    result = {
        'study':'FBQ-AC1230-1',
        'verdict':verdict,
        'certified':cert,
        'cert_reasons_failed':reasons,
        'v11_t75_main21_real_ask':v11_main,
        'early':early_r,'late':late_r,
        'depth_meta':depth_meta,
        'depth_summary':depth_summary,
        'model':model_res,
        'proxy_synthetic_alt_note':synth,
        'maker_sim':maker_note,
        'shadow_sim_parquet_exists':shadow_sim_exists,
        'panel_rows':int(len(panel)),
        'panel_dates':int(panel['sd'].nunique()),
        'panel_games':int(panel['game_key'].nunique()),
        'bands':panel['entry_band'].value_counts().to_dict(),
        'elapsed_s':round(time.time()-t0,1),
    }
    OUT_JSON.write_text(json.dumps(result, indent=2, default=str))
    log('results json written')

    # write report
    def fmt(x,nd=4):
        if x is None or (isinstance(x,float) and (np.isnan(x) or np.isinf(x))): return 'NA'
        if isinstance(x,float): return f'{x:.{nd}f}'
        return str(x)
    lines=[]
    lines.append('# FBQ-AC1230-1 — V11 depth+cushion certification/kill')
    lines.append('')
    lines.append(f'**Verdict: {verdict}**')
    lines.append('')
    lines.append('## Scope / constraints')
    lines.append('- Research only. No bets. No DB writes. No live model changes. No git commit/push.')
    lines.append('- Real Kalshi asks only for any ROI/edge claim (from `entry_panel.parquet` / quote_time_log). No synthetic translated_main_fair asks used for ROI.')
    lines.append('- All joins on ET slate date (`America/New_York` from game_start_utc) via existing panel build; no raw UTC `[:10]` slicing.')
    lines.append('- CBB panel coverage: 17 ET dates, 19,340 graded spread rows (T60) + quote_time_log T75/T105/T18 bands; max slate 2026-12-23 <= 2026-12-26 cutoff. Full F3 multi-date coverage satisfied for CBB (17 dates, 31k+ total rows across bands).')
    lines.append('- NFL/NCAAF/NBA: **INCONCLUSIVE for V11 replication** in this run — no historical alt-spread ladder real-ask panels found in derived files; only CBB alt-ladder real-ask panel exists locally. Proxy season cover-rates from closing_lines reported below (NO ROI/NO ASK).')
    lines.append('- Maker adverse-selection sim: NOT RUN (no `shadow_quotes.db` raw; `shadow_sim.parquet` exists but not bid/ask-cross tape). No maker ROI claim.')
    lines.append('')
    lines.append('## Test 1 — V11 exact replication (CBB, real Kalshi asks, flat $1 taker, exact ceil fee)')
    lines.append('')
    cols=['label','side','n','games','dates','hit','ask','roi','roi_ci_lo','roi_ci_hi','t_date','p_date','bh_q','t_game','p_game']
    # show key rows
    show = res1[res1['family'].isin(['real_ask_v11_replication','stability','placebo'])].copy()
    lines.append('| label | side | n | games | dates | hit | ask | ROI_post_fee | date CI lo | date CI hi | t_date | p_date | BH q | t_game |')
    lines.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    # merge q from ledger
    lmap=ledger.set_index('label') if len(ledger) else pd.DataFrame()
    for _,r in show.iterrows():
        qv = lmap.loc[r['label'],'bh_q'] if (len(lmap) and r['label'] in lmap.index and 'bh_q' in lmap.columns) else np.nan
        if isinstance(qv, pd.Series): qv=qv.iloc[0]
        lines.append(f"| {r['label']} | {r['side']} | {int(r['n'])} | {int(r['games'])} | {int(r['dates'])} | {fmt(r['hit'])} | {fmt(r['ask'])} | {fmt(r['roi'])} | {fmt(r['roi_ci_lo'])} | {fmt(r['roi_ci_hi'])} | {fmt(r['t_date'],3)} | {fmt(r['p_date'])} | {fmt(qv)} | {fmt(r['t_game'],3)} |")
    lines.append('')
    lines.append('**V11 (T75, main>=21, fav cushion, YES ask 85-95c, real asks):** ' + (json.dumps({k:v for k,v in v11_main.items() if k in ['n','games','dates','hit','ask','roi','roi_ci_lo','roi_ci_hi','t_date','p_date','t_game','p_game']}, default=str) if v11_main else 'missing'))
    lines.append('')
    lines.append('## Test 2 — Bench/depth/physicality (season-to-date, leak-free; prior games only)')
    lines.append('')
    lines.append(f'Depth feature coverage on V11 rows: {json.dumps(depth_meta, default=str)}')
    lines.append('')
    if len(res2):
        lines.append('| label | n | games | dates | hit | ask | ROI_post_fee | date CI lo | date CI hi | t_date | p_date | BH q |')
        lines.append('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
        for _,r in res2.iterrows():
            qv = lmap.loc[r['label'],'bh_q'] if (len(lmap) and r['label'] in lmap.index and 'bh_q' in lmap.columns) else np.nan
            if isinstance(qv, pd.Series): qv=qv.iloc[0]
            lines.append(f"| {r.get('label','')} | {int(r.get('n',0))} | {int(r.get('games',0)) if pd.notna(r.get('games',np.nan)) else ''} | {int(r.get('dates',0)) if pd.notna(r.get('dates',np.nan)) else ''} | {fmt(r.get('hit',np.nan))} | {fmt(r.get('ask',np.nan))} | {fmt(r.get('roi',np.nan))} | {fmt(r.get('roi_ci_lo',np.nan))} | {fmt(r.get('roi_ci_hi',np.nan))} | {fmt(r.get('t_date',np.nan),3)} | {fmt(r.get('p_date',np.nan))} | {fmt(qv)} |")
    else:
        lines.append('No depth tertile rows produced (insufficient coverage).')
    lines.append('')
    lines.append('### Depth model (logistic, walk-forward by date where possible)')
    lines.append('```json')
    lines.append(json.dumps(model_res, indent=2, default=str))
    lines.append('```')
    lines.append('')
    lines.append('## Test 3 — Prospective forward shadow (required)')
    lines.append('')
    lines.append(f'Shadow template written: `{OUT_SHADOW.name}` ({len(shadow)} qualifying historical T75 V11 rows as schema template; outcome pending for prospective use).')
    lines.append('')
    lines.append('Prospective logging spec (starting next slate after this run): log every V11-qualifying leg (CBB/NBA/NFL/NCAAF when alt ladders available) at T-75 ±15m with fields: timestamp_utc, slate_date_et, sport, game_key, ticker, team, is_favorite, main_line, alt_line, cushion_pts, yes_ask, no_ask, minutes_to_tip, snapshot_id, diff_bench_min_share_s2d, diff_bench_pts_margin_s2d, diff_reb_margin_s2d, outcome_y, settled_ts. No bets.')
    lines.append('')
    lines.append('Certification n (power): for baseline hit~96.5% vs ask~90.8% (edge ~5.7pp) with date-clustered variance observed (late window ROI ~1.6% with wide CI), need >=200 independent game-legs across >=20 dates with late-window-inclusive sample; minimum 120 legs / 12 dates to re-estimate, 300+ legs / 30+ dates for promotion-grade stability (rule of thumb; use date-cluster bootstrap CI width < 4pp as stop). Current n=175 legs/16 dates but ALL misses concentrated in late window => FAILS stability, so prospective sample must include >=15 post-Dec-16-equivalent slates with no all-hit early-run artifact.')
    lines.append('')
    lines.append('## Test 4 — Placebos / robustness')
    lines.append('- Underdog mirror (real ask, same thresholds): see table above.')
    lines.append('- Shuffled-depth placebo: see depth table row (if present).')
    lines.append('- Entry-time sensitivity: T60/T75/T105/T18 rows above; V11 effect is T75-only in this sample (adjacent bands weaker) => timing-fragile.')
    lines.append('- Inverse side (NO) on V11: see table above.')
    lines.append('')
    lines.append('## Proxy season replication (NO ASK / NO ROI)')
    lines.append('')
    lines.append('Closing-line cover-proxy (main spread only, no alt ladder, no ask). This is a **directional cover-rate proxy only**; NOT ROI, NOT edge.')
    lines.append('')
    # compact proxy summary
    if len(proxy_agg):
        key=proxy_agg[(proxy_agg['main_thr'].isin([15,21,25])) & (proxy_agg['cushion_pts'].isin([5,10]))]
        lines.append('| season | main_thr | cushion_pts | n | cover_rate |')
        lines.append('|---:|---:|---:|---:|---:|')
        for _,r in key.sort_values(['season','main_thr','cushion_pts']).iterrows():
            lines.append(f"| {int(r['season'])} | {int(r['main_thr'])} | {int(r['cushion_pts'])} | {int(r['n'])} | {fmt(r['cover_rate'])} |")
    lines.append('')
    lines.append(f'Synthetic alt file check: {json.dumps(synth)}')
    lines.append('')
    lines.append('## Verdict')
    lines.append('')
    lines.append(f'- **{verdict}**')
    lines.append(f'- Reasons: {reasons}')
    lines.append('- V11 real-ask replication: positive full-sample ROI but **fails certification** due to temporal instability (early all-hit run; late window non-significant/weak), entry-time fragility (T75 only), and no prospective depth-confirmed OOS.')
    lines.append('- Depth hypothesis: tested on available CBB S2D bench/physicality features; see tertile/model output. No out-of-sample confirmation.')
    lines.append('- Next branch (named): `FBQ-AC1230-2_prospective_v11_shadow_logger` — implement prospective T-75 logger for V11-qualifying legs across CBB+NBA with real ask capture + depth fields; do not bet; re-evaluate after 120+ legs / 12+ dates including late-season slates.')
    lines.append('- Second branch: `FBQ-AC1230-3_v11_late_window_only` — re-fit on late-window-only (>=Dec-16 style) with stricter main>=25 and require depth_diff top-tertile; expect much smaller n; only as shadow.')
    lines.append('')
    lines.append('## Artifacts')
    lines.append(f'- `{OUT_MD.name}`')
    lines.append(f'- `{OUT_LEDGER.name}`')
    lines.append(f'- `{OUT_JSON.name}`')
    lines.append(f'- `{OUT_SHADOW.name}`')
    lines.append(f'- `fbq_ac1230_1_work/cbb_panel_enriched.parquet` (intermediate)')
    lines.append(f'- `fbq_ac1230_1_work/proxy_closing_cover_by_season.csv`')
    OUT_MD.write_text('\n'.join(lines))
    log(f'report written: {OUT_MD}')
    log(f'DONE elapsed={time.time()-t0:.1f}s')

if __name__=='__main__':
    main()
