import json, glob, re, unicodedata, numpy as np, pandas as pd, duckdb
ROOT='/workspace/master-betting'
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower().strip()
    return re.sub(r'[^a-z ]','',s)

# load box: games + player stats
games=[]; players=[]
for p in glob.glob(f'{ROOT}/data/raw/nhl_box/*.json'):
    d=json.load(open(p))
    gid=str(d['id'])
    et=pd.Timestamp(d['startTimeUTC']).tz_convert('America/New_York')
    games.append({'gid':gid,'et_date':et.strftime('%Y-%m-%d'),
                  'home':d['homeTeam']['abbrev'],'away':d['awayTeam']['abbrev'],
                  'home_score':d['homeTeam'].get('score'),'away_score':d['awayTeam'].get('score'),
                  'gameDate':d.get('gameDate')})
    for side in ['homeTeam','awayTeam']:
        team=d[side]['abbrev']
        pb=d.get('playerByGameStats',{}).get(side,{})
        for grp in ['forwards','defense','goalies']:
            for pl in pb.get(grp,[]):
                nm=pl.get('name',{}).get('default','')
                players.append({'gid':gid,'team':team,'pid':str(pl.get('playerId')),
                    'sweater':pl.get('sweaterNumber'),'bname':nm,'pos':pl.get('position'),
                    'goals':pl.get('goals',0) if grp!='goalies' else 0,
                    'assists':pl.get('assists',0) if grp!='goalies' else 0,
                    'points':pl.get('points',0) if grp!='goalies' else 0,
                    'sog':pl.get('sog',0) if grp!='goalies' else 0,
                    'pp_goals':pl.get('powerPlayGoals',0) if grp!='goalies' else 0,
                    'toi':pl.get('toi','00:00')})
box_g=pd.DataFrame(games); box_p=pd.DataFrame(players)
print('box games',len(box_g),'players',len(box_p),'skaters', (box_p['pos']!='G').sum())

# fs dataset 2026-27 players
fs=pd.read_parquet(f'{ROOT}/research/freebuff_runs/fs_nhl_dataset.parquet',
  columns=['gid','date','season','start_dt','pid','team','opp','pos','home','y_goals','y_assists','y_points','y_sog'])
fs27=fs[fs['season']=='2026-27']
# compare team goals
bs=box_g.set_index('gid')
tg=fs.groupby(['gid','team'])['y_goals'].sum().unstack(fill_value=0)
# map home/away goals from fs
fs_g=fs[fs['home']==1].drop_duplicates('gid').set_index('gid')
# compute home/away team from fs rows by home flag
home_team=fs[fs['home']==1].groupby('gid')['team'].first()
away_team=fs[fs['home']==0].groupby('gid')['team'].first()
goals_home=fs[fs['home']==1].groupby(['gid','team'])['y_goals'].sum().reset_index().set_index('gid')['y_goals']
goals_away=fs[fs['home']==0].groupby(['gid','team'])['y_goals'].sum().reset_index().set_index('gid')['y_goals']
cmp=box_g.set_index('gid').join(pd.DataFrame({'fs_home_team':home_team,'fs_away_team':away_team,'fs_home_goals':goals_home,'fs_away_goals':goals_away}), how='inner')
print('overlap games',len(cmp))
print('home team match', (cmp['home']==cmp['fs_home_team']).mean(), 'away team match',(cmp['away']==cmp['fs_away_team']).mean())
print('home goals match', (cmp['home_score']==cmp['fs_home_goals']).mean(), 'away goals match',(cmp['away_score']==cmp['fs_away_goals']).mean())
bad=cmp[(cmp['home_score']!=cmp['fs_home_goals'])|(cmp['away_score']!=cmp['fs_away_goals'])]
print('goal mismatches',len(bad)); print(bad.head(10).to_string())

# player outcome compare 2026-27 (players joined by gid,pid)
bpi=box_p[box_p['pos']!='G'][['gid','pid','team','goals','assists','points','sog','toi']].copy()
bpi['pid']=bpi['pid'].astype(str)
f27=fs27.copy(); f27['pid']=f27['pid'].astype(str)
mm=f27.merge(bpi, on=['gid','pid'], how='left', suffixes=('_fs','_box'))
print('fs27 player join box rate', mm['points'].notna().mean(), 'n',len(mm))
for a,b in [('y_points','points'),('y_sog','sog'),('y_goals','goals'),('y_assists','assists')]:
    x=mm.dropna(subset=[b])
    print(a,b,'match', (x[a]==x[b]).mean().round(4), 'n',len(x))
# check gid date mapping: box et_date vs fs date
cmpd=cmp.copy()
cmpd['fs_date']=fs_g.reindex(cmpd.index)['date'].astype(str)
print('date match', (cmpd['et_date']==cmpd['fs_date']).mean())
