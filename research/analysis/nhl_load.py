import json,glob,pandas as pd
def toi(s):
    m,sec=s.split(':');return int(m)+int(sec)/60
rows=[];grows=[]
for f in sorted(glob.glob('/workspace/master-betting/data/raw/nhl_box/*.json')):
    d=json.load(open(f))
    if str(d['id'])[4:6]!='02': continue
    if d.get('gameState') not in ('OFF','FINAL'): continue
    for side,opp in (('homeTeam','awayTeam'),('awayTeam','homeTeam')):
        t=d[side]['abbrev'];o=d[opp]['abbrev']
        pg=d['playerByGameStats'][side]
        for pos in ('forwards','defense'):
            for p in pg[pos]:
                rows.append(dict(gid=d['id'],date=d['gameDate'],season=str(d['id'])[:4],team=t,opp=o,home=side=='homeTeam',pid=p['playerId'],pos=pos[0],sog=p['sog'],toi=toi(p['toi']),pts=p['points'],team_sog=d[side]['sog'],opp_sog=d[opp]['sog']))
        for g in pg['goalies']:
            if g.get('starter'):
                grows.append(dict(gid=d['id'],date=d['gameDate'],season=str(d['id'])[:4],team=t,opp=o,pid=g['playerId'],saves=g['saves'],sa=g['shotsAgainst'],toi=toi(g['toi'])))
df=pd.DataFrame(rows);gd=pd.DataFrame(grows)
df['date']=pd.to_datetime(df.date);gd['date']=pd.to_datetime(gd.date)
# back-to-back flag per team
tg=df[['team','date','gid']].drop_duplicates().sort_values(['team','date'])
tg['rest']=tg.groupby('team').date.diff().dt.days
df=df.merge(tg[['team','gid','rest']],on=['team','gid'])
og=tg.rename(columns={'team':'opp','rest':'opp_rest'})[['opp','gid','opp_rest']]
df=df.merge(og,on=['opp','gid'])
gd=gd.merge(tg[['team','gid','rest']],on=['team','gid']).merge(og,on=['opp','gid'])
df.to_pickle('nhl_skaters.pkl');gd.to_pickle('nhl_goalies.pkl')
print(len(df),len(gd),df.season.value_counts().to_dict())
