import json, glob, re, unicodedata, numpy as np, pandas as pd, duckdb
ROOT='/workspace/master-betting'
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower().strip()
    return re.sub(r'[^a-z ]','',s)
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
                    'goals':pl.get('goals',0) if grp!='goalies' else 0,'assists':pl.get('assists',0) if grp!='goalies' else 0,
                    'points':pl.get('points',0) if grp!='goalies' else 0,'sog':pl.get('sog',0) if grp!='goalies' else 0})
bg=pd.DataFrame(games); bp=pd.DataFrame(players)
# check SO mismatches: compare cover from box final score vs fs player goal sum
fs=pd.read_parquet(f'{ROOT}/research/freebuff_runs/fs_nhl_dataset.parquet',columns=['gid','season','team','home','y_goals'])
fg_home=fs[fs['home']==1].groupby('gid')['y_goals'].sum(); fg_away=fs[fs['home']==0].groupby('gid')['y_goals'].sum()
c=bg.set_index('gid').join(pd.DataFrame({'fsh':fg_home,'fsa':fg_away}),how='inner')
c['box_cov15']=((c['home_score']-c['away_score']).abs()>=2).astype(int)
c['fs_cov15']=((c['fsh']-c['fsa']).abs()>=2).astype(int)
c['box_cov25']=((c['home_score']-c['away_score']).abs()>=3).astype(int)
c['fs_cov25']=((c['fsh']-c['fsa']).abs()>=3).astype(int)
print('cover15 agree',(c['box_cov15']==c['fs_cov15']).mean(),'cover25 agree',(c['box_cov25']==c['fs_cov25']).mean(), 'n',len(c))
# game_key mapping
con=duckdb.connect()
sp=con.execute(f"""
 select ticker, kalshi_title, yes_sub_title, line, game_key, game_date_pt, game_start_utc, game_start_pt,
        yes_bid, yes_ask, no_bid, no_ask, snapshot_ts_utc, minutes_to_tip,
        row_number() over (partition by ticker order by snapshot_ts_utc desc) rn
 from read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/*.parquet')
 where series='KXNHLSPREAD' and pregame
""").fetchdf()
sp=sp[sp['rn']==1].copy()
gm=con.execute(f"""
 select ticker, kalshi_title, game_key, game_date_pt, yes_bid, yes_ask, no_bid, no_ask,
        row_number() over (partition by ticker order by snapshot_ts_utc desc) rn
 from read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/*.parquet')
 where series='KXNHLGAME' and pregame
""").fetchdf()
gm=gm[gm['rn']==1].copy()
print('SPREAD tickers',len(sp),'GAME',len(gm))
print('SPREAD game_keys',sp['game_key'].nunique(),'GAME',gm['game_key'].nunique())
print('sample game_key', sp['game_key'].unique()[:5], sp['ticker'].head(4).tolist())
# code map
codemap={'LA':'LAK','NJ':'NJD','SJ':'SJS','TB':'TBL'}
box_codes=set(bg['home'])|set(bg['away'])
def kcode(t): return codemap.get(t,t)
gk=sp[['game_key','game_date_pt']].drop_duplicates().copy()
gk['et_date']=pd.to_datetime(gk['game_date_pt']).dt.strftime('%Y-%m-%d')
gk['codes']=gk['game_key'].str.split('|').str[1]
# match by date: try all splits of codes into two team codes from box codes
def match_game(row):
    codes=row['codes'][7:]  # strip 26DEC03
    # try split 3+3, 2+3, 3+2
    for a,b in [(codes[:3],codes[3:]),(codes[:2],codes[2:]),(codes[:3],codes[3:])]:
        A,B=kcode(a),kcode(b)
        sub=bg[(bg['et_date']==row['et_date'])]
        m=sub[(sub['away']==A)&(sub['home']==B)]
        if len(m)==1: return m['gid'].iloc[0], A, B
    return None,None,None
res=[]
for _,r in gk.iterrows():
    g,A,B=match_game(r)
    res.append((r['game_key'],g,A,B))
mg=pd.DataFrame(res,columns=['game_key','gid','away','home'])
print('game_key matched',mg['gid'].notna().mean(),mg['gid'].notna().sum(),'of',len(mg))
print(mg[mg['gid'].isna()]['game_key'].head(10).tolist())
# PTS mapping
pts=con.execute(f"""
 select ticker, kalshi_title, line, game_key, game_date_pt, snapshot_ts_utc, yes_bid, yes_ask, no_bid, no_ask,
        row_number() over (partition by ticker order by snapshot_ts_utc desc) rn
 from read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/*.parquet')
 where series='KXNHLPTS' and pregame
""").fetchdf()
pts=pts[pts['rn']==1].copy()
resdf=con.execute(f"""select ticker, result from read_json_auto('{ROOT}/research/forward_tracker/results.jsonl', format='newline_delimited') where ticker like 'KXNHLPTS-%'""").fetchdf()
pts=pts.merge(resdf,on='ticker',how='left')
pts['player']=pts['kalshi_title'].str.split(':').str[0].str.strip()
pts['token']=pts['ticker'].str.split('-').str[2]
pts['pnorm']=pts['player'].map(norm)
# match to box players in matched games
gkmap=dict(zip(mg['game_key'],mg['gid']))
pts['gid']=pts['game_key'].map(gkmap)
bp['bkey']=bp['bname'].map(lambda s: norm(s).replace('.',''))
# build box key: last name + first initial
def bk(n):
    n=norm(n); parts=n.split()
    if len(parts)<2: return (n,'')
    return (' '.join(parts[1:]), parts[0][0])
bp['last']=bp['bname'].map(lambda s: ' '.join(norm(s).replace('.','').split()[1:]) if len(norm(s).replace('.','').split())>1 else '')
bp['init']=bp['bname'].map(lambda s: norm(s).replace('.','').split()[0][0] if norm(s).replace('.','').split() else '')
bp['skey']=bp['last']+'|'+bp['init']
pts['last']=pts['pnorm'].map(lambda s: ' '.join(s.split()[1:]) if len(s.split())>1 else '')
pts['init']=pts['pnorm'].map(lambda s: s.split()[0][0] if s.split() else '')
pts['skey']=pts['last']+'|'+pts['init']
pts['sweater']=pts['token'].str.extract(r'(\d+)$')[0]
merged=pts.merge(bp[['gid','skey','sweater','team','pid','pos','points','sog']],on=['gid','skey'],how='left',suffixes=('','_b'))
print('PTS box match rate', merged['pid'].notna().mean(), 'n',len(merged))
print('unique tickers matched', merged.loc[merged['pid'].notna(),'ticker'].nunique(), 'unmatched sample', merged.loc[merged['pid'].isna(),['player','gid']].drop_duplicates().head(15).to_string())
# among matched games and settled
m2=merged[merged['result'].notna() & merged['pid'].notna()]
print('settled matched', len(m2), 'vs',merged['result'].notna().sum())
# settle check vs box points (result yes means actual points > line)
def out_from_res(r): return 1 if r=='yes' else (0 if r=='no' else np.nan)
m2=m2.copy(); m2['y']=m2['result'].map({'yes':1,'no':0})
m2['box_y']=(m2['points']>m2['line']).astype(float)
print('settle vs box agree', (m2['y']==m2['box_y']).mean(), 'mismatch', (m2['y']!=m2['box_y']).sum(), 'n',len(m2))
print('dates settled matched', m2['game_date_pt'].nunique(), sorted(m2['game_date_pt'].unique()))
# SPREAD settle
spt=sp.merge(mg[['game_key','gid','away','home']],on='game_key',how='left')
spt=spt[spt['gid'].notna()].copy()
# team code suffix from ticker last token
spt['teamcode']=spt['ticker'].str.split('-').str[-2].str.extract(r'^([A-Z]+)')[0]
spt['teamcode']=spt['teamcode'].map(kcode)
# map to box home/away
boxg=bg.set_index('gid')
spt=spt.join(boxg[['home','away','home_score','away_score','et_date']],on='gid')
spt['team']=np.where(spt['teamcode']==spt['home'],spt['home'],np.where(spt['teamcode']==spt['away'],spt['away'],None))
print('SPREAD team mapped', spt['team'].notna().mean(), 'n',len(spt))
spt['score']=np.where(spt['team']==spt['home'],spt['home_score'],spt['away_score'])
spt['opp_score']=np.where(spt['team']==spt['home'],spt['away_score'],spt['home_score'])
spt['margin']=spt['score']-spt['opp_score']
spt['cover']=(spt['margin']>spt['line']).astype(int)
print('SPREAD dates', spt['et_date'].nunique(), spt['et_date'].min(), spt['et_date'].max(), 'games', spt['gid'].nunique())
# favorite by GAME mid
gg=gm.copy(); gg['teamcode']=gg['ticker'].str.split('-').str[-1].str.extract(r'^([A-Z]+)')[0].map(kcode)
gg['mid']=(gg['yes_bid']+gg['yes_ask'])/2
# map gid
gg=gg.merge(mg[['game_key','gid','away','home']],on='game_key',how='left')
gg=gg[gg['gid'].notna()]
print('GAME gid match', len(gg), 'tickers')
fav=gg.sort_values('mid').groupby('gid').tail(1)[['gid','teamcode','mid']].rename(columns={'teamcode':'fav_code','mid':'fav_mid'})
print('fav games',len(fav))
