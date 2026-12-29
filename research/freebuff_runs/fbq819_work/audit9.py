import json, glob, re, unicodedata, numpy as np, pandas as pd, duckdb
ROOT='/workspace/master-betting'
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower().strip()
    return re.sub(r'[^a-z ]','',s)
# fs + prior star
fs=pd.read_parquet(f'{ROOT}/research/freebuff_runs/fs_nhl_dataset.parquet',
  columns=['gid','date','season','pid','team','opp','pos','home','y_points','y_sog','pp_share_prior','sog_rate60_prior','close_p_ml'])
sk=fs[fs['pos']!='G']
ss=sk.groupby(['season','pid']).agg(gp=('gid','nunique'),pts=('y_points','sum'),sog=('y_sog','sum')).reset_index()
ss['ppg']=ss['pts']/ss['gp']
rate25=ss[(ss['season']=='2025-26')&(ss['gp']>=20)].set_index('pid')['ppg'].to_dict()
# star flags by gid/team for 2026-27 using prior_ppg from 2025-26
f27=fs[fs['season']=='2026-27'].copy()
f27['prior_ppg']=f27['pid'].map(rate25)
f27['star']=0
for (gid,team),idx in f27.groupby(['gid','team']).groups.items():
    x=f27.loc[idx]
    ff=x[x['pos']=='F'].sort_values('prior_ppg',ascending=False)
    dd=x[x['pos']=='D'].sort_values('prior_ppg',ascending=False)
    for k in range(min(3,len(ff))):
        if pd.notna(ff['prior_ppg'].iloc[k]): f27.loc[ff.index[k],'star']=1
    for k in range(min(1,len(dd))):
        if pd.notna(dd['prior_ppg'].iloc[k]): f27.loc[dd.index[k],'star']=1
print('fs27 star share', f27['star'].mean())
star_map=f27.set_index(['gid','pid'])['star'].to_dict()
team_map=f27.set_index(['gid','pid'])['team'].to_dict()
pos_map=f27.set_index(['gid','pid'])['pos'].to_dict()
# box game + player
games=[]; players=[]
for p in glob.glob(f'{ROOT}/data/raw/nhl_box/*.json'):
    d=json.load(open(p)); gid=str(d['id'])
    et=pd.Timestamp(d['startTimeUTC']).tz_convert('America/New_York')
    games.append({'gid':gid,'et_date':et.strftime('%Y-%m-%d'),'home':d['homeTeam']['abbrev'],'away':d['awayTeam']['abbrev'],
                  'home_score':d['homeTeam'].get('score'),'away_score':d['awayTeam'].get('score')})
    for side in ['homeTeam','awayTeam']:
        team=d[side]['abbrev']; pb=d.get('playerByGameStats',{}).get(side,{})
        for grp in ['forwards','defense','goalies']:
            for pl in pb.get(grp,[]):
                players.append({'gid':gid,'team':team,'pid':str(pl.get('playerId')),'sweater':pl.get('sweaterNumber'),
                    'bname':pl.get('name',{}).get('default',''),'pos':pl.get('position'),
                    'points':pl.get('points',0) if grp!='goalies' else 0,'sog':pl.get('sog',0) if grp!='goalies' else 0})
bg=pd.DataFrame(games); bp=pd.DataFrame(players)
bp['last']=bp['bname'].map(lambda s: ' '.join(norm(s).replace('.','').split()[1:]) if len(norm(s).replace('.','').split())>1 else '')
bp['init']=bp['bname'].map(lambda s: norm(s).replace('.','').split()[0][0] if norm(s).replace('.','').split() else '')
bp['skey']=bp['last']+'|'+bp['init']
# nhl names map
names=json.load(open(f'{ROOT}/data/raw/nhl_names.json'))
name_map={norm(v):k for k,v in names.items()}
con=duckdb.connect()
# PTS last pregame + results
pts=con.execute(f"""select ticker,kalshi_title,line,game_key,game_date_pt,yes_bid,yes_ask,no_bid,no_ask,snapshot_ts_utc,minutes_to_tip,
   row_number() over (partition by ticker order by snapshot_ts_utc desc) rn
   from read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/*.parquet') where series='KXNHLPTS' and pregame""").fetchdf()
pts=pts[pts['rn']==1].copy()
res=con.execute(f"""select ticker,result from read_json_auto('{ROOT}/research/forward_tracker/results.jsonl', format='newline_delimited') where ticker like 'KXNHLPTS-%'""").fetchdf()
pts=pts.merge(res,on='ticker',how='left')
pts['player']=pts['kalshi_title'].str.split(':').str[0].str.strip()
pts['token']=pts['ticker'].str.split('-').str[2]
pts['player_norm']=pts['player'].map(norm)
pts['last']=pts['player_norm'].map(lambda s: ' '.join(s.split()[1:]) if len(s.split())>1 else '')
pts['init']=pts['player_norm'].map(lambda s: s.split()[0][0] if s.split() else '')
pts['skey']=pts['last']+'|'+pts['init']
pts['sweater']=pts['token'].str.extract(r'(\d+)$')[0]
pts['no_spread']=pts['no_ask']-pts['no_bid']; pts['yes_spread']=pts['yes_ask']-pts['yes_bid']
print('PTS tickers',len(pts),'no_ask q',pts['no_ask'].quantile([0.1,0.5,0.9]).round(3).to_dict(),'no_spread q',pts['no_spread'].quantile([0.5,0.9]).round(3).to_dict())
pts['band_boost']=(pts['no_ask']>=0.85)&(pts['no_ask']<=0.98)&(pts['no_spread']<=0.06)
pts['band_hl']=(pts['no_ask']>=0.35)&(pts['no_ask']<=0.70)&(pts['no_spread']<=0.06)
print('PTS band boost',pts['band_boost'].sum(),'band_hl',pts['band_hl'].sum(),'settled',pts['result'].notna().sum())
# match game_key -> gid using box date/codes
codemap={'LA':'LAK','NJ':'NJD','SJ':'SJS','TB':'TBL'}
def kcode(t): return codemap.get(t,t)
gk=pts[['game_key','game_date_pt']].drop_duplicates().copy(); gk['et_date']=gk['game_date_pt'].astype(str)
gk['codes']=gk['game_key'].str.split('|').str[1]
def mg(row):
    codes=row['codes'][7:]
    for a,b in [(codes[:3],codes[3:]),(codes[:2],codes[2:]),(codes[:3],codes[3:])]:
        A,B=kcode(a),kcode(b); sub=bg[bg['et_date']==row['et_date']]
        m=sub[(sub['away']==A)&(sub['home']==B)]
        if len(m)==1: return m['gid'].iloc[0]
    return None
gmap=dict(zip(gk['game_key'],[mg(r) for _,r in gk.iterrows()]))
pts['gid']=pts['game_key'].map(gmap)
# player pid matching: nhl_names first, then box skey
pts['pid']=pts['player_norm'].map(name_map)
merged=pts.merge(bp[['gid','skey','sweater','pid','team','pos']],on=['gid','skey'],how='left',suffixes=('','_b'))
pts['pid_final']=pts['pid'].where(pts['pid'].notna(), merged['pid_b'])
pts['team']=merged['team']; pts['pos_b']=merged['pos']
print('pid match',pts['pid_final'].notna().mean(),'team from box',pts['team'].notna().mean())
pts['star']=[star_map.get((g,p),np.nan) for g,p in zip(pts['gid'],pts['pid_final'])]
pts['team_fs']=[team_map.get((g,p),None) for g,p in zip(pts['gid'],pts['pid_final'])]
pts['team']=pts['team'].fillna(pts['team_fs'])
print('star mapped',pts['star'].notna().mean(),'star mean',pts['star'].mean())
# favorite from GAME
gm=con.execute(f"""select ticker,game_key,yes_bid,yes_ask,row_number() over (partition by ticker order by snapshot_ts_utc desc) rn
   from read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/*.parquet') where series='KXNHLGAME' and pregame""").fetchdf()
gm=gm[gm['rn']==1].copy(); gm['teamcode']=gm['ticker'].str.split('-').str[-1].str.extract(r'^([A-Z]+)')[0].map(kcode)
gm['mid']=(gm['yes_bid']+gm['yes_ask'])/2; gm['gid']=gm['game_key'].map(gmap)
gm=gm[gm['gid'].notna()]
fav=gm.sort_values('mid').groupby('gid').tail(1)[['gid','teamcode']].rename(columns={'teamcode':'fav_code'})
pts=pts.merge(fav,on='gid',how='left')
pts['role']=np.where(pts['team']==pts['fav_code'],'lead',np.where(pts['team'].notna(),'trail',None))
pts['y_no']=np.where(pts['result']=='no',1,np.where(pts['result']=='yes',0,np.nan))
print('role counts',pts['role'].value_counts().to_dict())
print('band boost by role/star:'); print(pts[pts['band_boost']].groupby(['role','star']).size().to_string())
print('band hl by role/star:'); print(pts[pts['band_hl']].groupby(['role','star']).size().to_string())
print('settled band boost by line/role/star:'); print(pts[pts['band_boost']&pts['y_no'].notna()].groupby(['line','role','star']).size().to_string())
print('settled band hl by line/role/star:'); print(pts[pts['band_hl']&pts['y_no'].notna()].groupby(['line','role','star']).size().to_string())
# SPREAD
sp=con.execute(f"""select ticker,kalshi_title,line,game_key,game_date_pt,yes_bid,yes_ask,no_bid,no_ask,
  row_number() over (partition by ticker order by snapshot_ts_utc desc) rn
  from read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/*.parquet') where series='KXNHLSPREAD' and pregame""").fetchdf()
sp=sp[sp['rn']==1].copy()
sp['teamcode']=sp['ticker'].str.split('-').str[-1].str.extract(r'^([A-Z]+)')[0].map(kcode)
sp['gid']=sp['game_key'].map(gmap)
sp=sp[sp['gid'].notna()].copy()
sp=sp.merge(bg[['gid','home','away','home_score','away_score','et_date']],on='gid',how='left')
sp['is_home']=sp['teamcode']==sp['home']; sp['is_away']=sp['teamcode']==sp['away']
sp['team']=np.where(sp['is_home'],sp['home'],np.where(sp['is_away'],sp['away'],None))
sp['score']=np.where(sp['is_home'],sp['home_score'],sp['away_score'])
sp['opp_score']=np.where(sp['is_home'],sp['away_score'],sp['home_score'])
sp['margin']=sp['score']-sp['opp_score']; sp['cover']=(sp['margin']>sp['line']).astype(int)
sp['spread']=sp['yes_ask']-sp['yes_bid']
sp=sp.merge(fav,on='gid',how='left'); sp['is_fav']=sp['teamcode']==sp['fav_code']
print('SPREAD rows',len(sp),'games',sp['gid'].nunique(),'fav rows',sp['is_fav'].sum())
print(sp[sp['is_fav']].groupby('line').agg(n=('yes_ask','size'),ask_med=('yes_ask','median'),spread_med=('spread','median'),
   pass_spread=('spread',lambda s:(s<=0.06).mean()),cover=('cover','mean')).round(3).to_string())
print('SPREAD fav band counts by line (ask bands):')
for lo,hi,nm in [(0.35,0.70,'hl'),(0.85,0.98,'boost')]:
    x=sp[sp['is_fav']&(sp['yes_ask']>=lo)&(sp['yes_ask']<=hi)&(sp['spread']<=0.06)]
    print(nm, x.groupby('line').size().to_dict())
# dates with both spread settled and pts settled band
sp_dates=set(sp[sp['is_fav']&(sp['line'].isin([1.5,2.5]))]['et_date'].dropna())
pts_dates=set(pts.loc[pts['y_no'].notna(),'game_date_pt'])
print('spread dates',len(sp_dates),'pts dates',len(pts_dates),'intersection',len(sp_dates&pts_dates))
# combine settled band legs with spread
p2=pts[pts['y_no'].notna()].copy()
print('settled PTS total',len(p2),'with fav',p2['fav_code'].notna().sum(),'with gid in spread',p2['gid'].isin(sp['gid']).sum())
