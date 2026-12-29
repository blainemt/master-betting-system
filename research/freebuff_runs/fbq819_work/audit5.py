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
                    'goals':pl.get('goals',0) if grp!='goalies' else 0,'points':pl.get('points',0) if grp!='goalies' else 0,
                    'sog':pl.get('sog',0) if grp!='goalies' else 0})
bg=pd.DataFrame(games); bp=pd.DataFrame(players)
# locate cover15 disagreement
fs=pd.read_parquet(f'{ROOT}/research/freebuff_runs/fs_nhl_dataset.parquet',columns=['gid','season','team','home','y_goals'])
fg_home=fs[fs['home']==1].groupby('gid')['y_goals'].sum(); fg_away=fs[fs['home']==0].groupby('gid')['y_goals'].sum()
c=bg.set_index('gid').join(pd.DataFrame({'fsh':fg_home,'fsa':fg_away}),how='inner')
c['bm']=c['home_score']-c['away_score']; c['fm']=c['fsh']-c['fsa']
c['box_cov15']=(c['bm'].abs()>=2).astype(int); c['fs_cov15']=(c['fm'].abs()>=2).astype(int)
print('disagree games'); print(c[c['box_cov15']!=c['fs_cov15']].to_string())
# gid 2026020449 box teams/counts
for g in ['2026020449','2026020455']:
    x=bp[bp['gid']==g]
    print(g,'players',len(x),'teams',x['team'].value_counts().to_dict(),'pos',x['pos'].value_counts().to_dict())
print('box players per game describe'); print(bp.groupby('gid').size().value_counts().head(10))
print('games with <30 players', (bp.groupby('gid').size()<30).sum())

con=duckdb.connect()
sp=con.execute(f"""select ticker, kalshi_title, yes_sub_title, line, game_key, game_date_pt, yes_bid, yes_ask, no_bid, no_ask, snapshot_ts_utc, row_number() over (partition by ticker order by snapshot_ts_utc desc) rn from read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/*.parquet') where series='KXNHLSPREAD' and pregame""").fetchdf()
sp=sp[sp['rn']==1].copy()
gm=con.execute(f"""select ticker, kalshi_title, yes_sub_title, game_key, game_date_pt, yes_bid, yes_ask, no_bid, no_ask, row_number() over (partition by ticker order by snapshot_ts_utc desc) rn from read_parquet('{ROOT}/research/model_continuous/quote_time_log/log/*.parquet') where series='KXNHLGAME' and pregame""").fetchdf()
gm=gm[gm['rn']==1].copy()
codemap={'LA':'LAK','NJ':'NJD','SJ':'SJS','TB':'TBL'}
def kcode(t): return codemap.get(t,t)
gk=sp[['game_key','game_date_pt']].drop_duplicates().copy()
gk['et_date']=gk['game_date_pt'].astype(str)
gk['codes']=gk['game_key'].str.split('|').str[1]
def match_game(row):
    codes=row['codes'][7:]
    for a,b in [(codes[:3],codes[3:]),(codes[:2],codes[2:]),(codes[:3],codes[3:])]:
        A,B=kcode(a),kcode(b)
        sub=bg[bg['et_date']==row['et_date']]
        m=sub[(sub['away']==A)&(sub['home']==B)]
        if len(m)==1: return m['gid'].iloc[0], A, B
    return None,None,None
mg=pd.DataFrame([(r['game_key'],)+match_game(r) for _,r in gk.iterrows()],columns=['game_key','gid','away','home'])
spt=sp.merge(mg,on='game_key',how='left'); spt=spt[spt['gid'].notna()].copy()
spt['teamcode']=spt['ticker'].str.split('-').str[-2].str.extract(r'^([A-Z]+)')[0].map(kcode)
bgi=bg.set_index('gid')
spt['home_b']=bgi.reindex(spt['gid'])['home'].values; spt['away_b']=bgi.reindex(spt['gid'])['away'].values
spt['hs']=bgi.reindex(spt['gid'])['home_score'].values; spt['as_']=bgi.reindex(spt['gid'])['away_score'].values
spt['et_date_b']=bgi.reindex(spt['gid'])['et_date'].values
spt['team']=np.where(spt['teamcode']==spt['home_b'],spt['home_b'],np.where(spt['teamcode']==spt['away_b'],spt['away_b'],None))
print('SPREAD team mapped', spt['team'].notna().mean(), 'n',len(spt))
spt['score']=np.where(spt['team']==spt['home_b'],spt['hs'],spt['as_'])
spt['opp_score']=np.where(spt['team']==spt['home_b'],spt['as_'],spt['hs'])
spt['margin']=spt['score']-spt['opp_score']
spt['cover']=(spt['margin']>spt['line']).astype(int)
print('SPREAD dates', spt['et_date_b'].nunique(), spt['et_date_b'].min(), spt['et_date_b'].max(), 'games', spt['gid'].nunique())
# favorite by GAME mid
gg=gm.copy(); gg['teamcode']=gg['ticker'].str.split('-').str[-1].str.extract(r'^([A-Z]+)')[0].map(kcode)
gg['mid']=(gg['yes_bid']+gg['yes_ask'])/2
gg=gg.merge(mg,on='game_key',how='left'); gg=gg[gg['gid'].notna()]
fav=gg.sort_values('mid').groupby('gid').tail(1)[['gid','teamcode','mid']].rename(columns={'teamcode':'fav_code','mid':'fav_mid'})
print('fav games',len(fav))
# fav vs spread line1.5 price
l15=spt[spt['line']==1.5].copy()
print('line1.5 rungs',len(l15),'games',l15['gid'].nunique())
# merge fav
l15=l15.merge(fav,on='gid',how='left')
l15['is_fav']=(l15['teamcode']==l15['fav_code'])
print('fav identified',l15['fav_code'].notna().mean(),'fav rungs',l15['is_fav'].sum(),'games',l15[l15['is_fav']]['gid'].nunique())
print('fav yes_ask quantiles', l15[l15['is_fav']]['yes_ask'].quantile([0.1,0.25,0.5,0.75,0.9]).round(3).to_dict())
print('fav spread quantiles', (l15[l15['is_fav']]['yes_ask']-l15[l15['is_fav']]['yes_bid']).quantile([0.1,0.25,0.5,0.75,0.9]).round(3).to_dict())
# check fav by spread price agreement with GAME
by_sp=l15.sort_values('yes_ask').groupby('gid').tail(1)[['gid','teamcode']].rename(columns={'teamcode':'fav_code_sp'})
chk=fav.merge(by_sp,on='gid',how='inner')
print('favorite agreement GAME vs SPREAD', (chk['fav_code']==chk['fav_code_sp']).mean(), 'n',len(chk))
# dates with settled spread and PTS results intersection
print('spread settled dates', sorted(spt['et_date_b'].unique()))
