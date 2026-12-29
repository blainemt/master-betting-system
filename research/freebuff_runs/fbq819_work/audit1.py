import glob, json, os, re, numpy as np, pandas as pd, duckdb
from datetime import datetime
from zoneinfo import ZoneInfo
ET=ZoneInfo('America/New_York')
ROOT='/workspace/master-betting'

# 1. box games
rows=[]
for p in glob.glob(f'{ROOT}/data/raw/nhl_box/*.json'):
    try:
        d=json.load(open(p))
        utc=pd.Timestamp(d['startTimeUTC'])
        et=utc.tz_convert('America/New_York')
        rows.append({'gid':str(d['id']),'et_date':et.strftime('%Y-%m-%d'),
                     'home':d['homeTeam']['abbrev'],'away':d['awayTeam']['abbrev'],
                     'home_score':d['homeTeam'].get('score'),'away_score':d['awayTeam'].get('score'),
                     'gameDate':d.get('gameDate')})
    except Exception as e:
        print('box err',p,e)
box=pd.DataFrame(rows)
print('box games',len(box),'dates',box['et_date'].nunique(),box['et_date'].min(),box['et_date'].max())
print('null scores',box['home_score'].isna().sum())

# 2. fs dataset games
fs=pd.read_parquet(f'{ROOT}/research/freebuff_runs/fs_nhl_dataset.parquet',
    columns=['gid','date','season','start_dt','team','opp','home','y_goals','close_p_ml'])
g=fs[fs['home']==1].drop_duplicates('gid').copy()
g['et_date']=pd.to_datetime(g['start_dt'],utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
print('fs games',len(g),'seasons',g['season'].value_counts().to_dict(),'dates',g['et_date'].min(),g['et_date'].max())
print('overlap box gids in fs', box['gid'].isin(set(g['gid'])).sum(),'of',len(box))

# 3. Kalshi coverage
con=duckdb.connect()
ql=f"""select series, sport, count(*) rows, count(distinct ticker) tickers, count(distinct game_date_pt) dates,
  min(game_date_pt) mn, max(game_date_pt) mx
  from read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/*.parquet')
  where sport='NHL' group by 1,2 order by 1"""
print(con.execute(ql).fetchdf().to_string())
glob_all=con.execute(f"""select count(*) rows, count(distinct ticker) tickers, count(distinct snapshot_id) snaps,
  count(distinct game_date_pt) dates, min(game_date_pt) mn, max(game_date_pt) mx
  from read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/*.parquet')""").fetchdf()
print('global', glob_all.to_string())
res=con.execute(f"""select split_part(ticker,'-',1) series, count(*) n, count(distinct substr(split_part(ticker,'-',2),1,7)) dates
  from read_json_auto('{ROOT}/research/forward_tracker/results.jsonl', format='newline_delimited')
  group by 1 order by n desc""").fetchdf()
print('results by series', res.head(30).to_string())
print('results total', con.execute(f"""select count(*) from read_json_auto('{ROOT}/research/forward_tracker/results.jsonl', format='newline_delimited')""").fetchone())
