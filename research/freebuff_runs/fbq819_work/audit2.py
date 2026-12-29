import json, glob, re, unicodedata, numpy as np, pandas as pd, duckdb
ROOT='/workspace/master-betting'
fs=pd.read_parquet(f'{ROOT}/research/freebuff_runs/fs_nhl_dataset.parquet',
   columns=['gid','date','season','start_dt','pid','name','team','opp','pos','home','y_goals','y_assists','y_points','y_sog','cur_toi','cur_pp_toi','pp_share','pp_unit'])
print('pos vals', fs['pos'].value_counts().to_dict())
print('rows per game', fs.groupby('gid').size().describe().to_dict())
# goals check against box
box=pd.DataFrame()
rows=[]
for p in glob.glob(f'{ROOT}/data/raw/nhl_box/*.json'):
    d=json.load(open(p))
    rows.append({'gid':str(d['id']),'home':d['homeTeam']['abbrev'],'away':d['awayTeam']['abbrev'],
                 'home_score':d['homeTeam'].get('score'),'away_score':d['awayTeam'].get('score')})
box=pd.DataFrame(rows)
tg=fs.groupby(['gid','team'])['y_goals'].sum().unstack(fill_value=0)
print('goal sums sample', tg.head(3))
# check first box gid
gid=box['gid'].iloc[0]
print('box',box[box['gid']==gid].to_string())
print('fs team goals', fs[fs['gid']==gid].groupby('team')['y_goals'].sum().to_dict())

# prior-season per player stats
sk=fs[fs['pos']!='G'].copy()
# season summary per pid
ss=sk.groupby(['season','pid']).agg(gp=('gid','nunique'),pts=('y_points','sum'),sog=('y_sog','sum'),
    toi=('cur_toi','sum')).reset_index()
ss['ppg']=ss['pts']/ss['gp']; ss['spg']=ss['sog']/ss['gp']; ss['toi_g']=ss['toi']/ss['gp']
print('player-season rows',len(ss),'pid per season',ss.groupby('season')['pid'].nunique().to_dict())
# rank top by season
for s in ['2023-24','2024-25','2025-26']:
    x=ss[ss['season']==s]
    print(s,'ppg>0.9',(x['ppg']>=0.9).sum(),'ppg>0.7',(x['ppg']>=0.7).sum(),'gp>=20',(x['gp']>=20).sum())

# Kalshi PTS mapping
con=duckdb.connect()
pts=con.execute(f"""
  select ticker, kalshi_title, line, game_key, game_date_pt, snapshot_ts_utc, yes_bid, yes_ask, no_bid, no_ask,
         row_number() over (partition by ticker order by snapshot_ts_utc desc) rn
  from read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/*.parquet')
  where series='KXNHLPTS' and pregame
""").fetchdf()
pts=pts[pts['rn']==1].copy()
print('PTS tickers last pregame',len(pts))
# results join
res=con.execute(f"""select ticker, result, status from read_json_auto('{ROOT}/research/forward_tracker/results.jsonl', format='newline_delimited') where ticker like 'KXNHLPTS-%'""").fetchdf()
print('PTS results',len(res), res['result'].value_counts().to_dict())
m=pts.merge(res, on='ticker', how='left')
print('joined', m['result'].notna().sum(),'of',len(m))
m['dtoken']=m['ticker'].str.split('-').str[1].str.slice(0,7)
print('joined dates', m[m['result'].notna()]['game_date_pt'].nunique(), sorted(m[m['result'].notna()]['game_date_pt'].unique()))
print('quote dates', sorted(m['game_date_pt'].unique()))
print('joined per date', m[m['result'].notna()].groupby('game_date_pt').size().to_dict())
# player names
names=json.load(open(f'{ROOT}/data/raw/nhl_names.json'))
print('nhl_names',len(names))
# normalize
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower().strip()
    return re.sub(r'[^a-z ]','',s)
name_map={norm(v):k for k,v in names.items()}
print('name_map',len(name_map))
m['player']=m['kalshi_title'].str.split(':').str[0].str.strip()
m['pnorm']=m['player'].map(norm)
m['pid']=m['pnorm'].map(name_map)
print('pid matched',m['pid'].notna().mean(), 'unique players',m['player'].nunique(),'unmatched players',m.loc[m['pid'].isna(),'player'].unique()[:20])
# check pid in fs 2026-27
pids27=set(fs[fs['season']=='2026-27']['pid'])
print('matched pid in fs27', m.loc[m['pid'].notna(),'pid'].isin(pids27).mean())
