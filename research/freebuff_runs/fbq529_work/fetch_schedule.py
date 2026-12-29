import requests, time, json, pandas as pd, sys, os
S=requests.Session(); S.headers['User-Agent']='Mozilla/5.0 (research; fbq529)'
HY='probablePitcher,lineups,officials,weather,venue,decisions,linescore'
OUT='research/freebuff_runs/fbq529_work'
os.makedirs(OUT,exist_ok=True)
def get(u):
    for i in range(5):
        try:
            r=S.get(u,timeout=60)
            if r.status_code==200: return r.json()
            time.sleep(2**(i+1))
        except Exception: time.sleep(2**(i+1))
    raise RuntimeError(u)
def flat(g):
    t=g['teams']; a=t['away']; h=t['home']
    off={o['officialType']:(o['official']['id'],o['official']['fullName']) for o in g.get('officials',[])}
    w=g.get('weather') or {}
    def ip(x): return (x or {}).get('id')
    return dict(game_pk=g['gamePk'], season=int(g['season']), official_date=g['officialDate'],
        game_utc=g['gameDate'], game_type=g['gameType'], status=g['status']['detailedState'],
        day_night=g.get('dayNight'), double_header=g.get('doubleHeader'), game_number=g.get('gameNumber'),
        venue_id=g['venue']['id'], venue=g['venue']['name'],
        away_id=a['team']['id'], away=a['team']['name'], home_id=h['team']['id'], home=h['team']['name'],
        away_score=a.get('score'), home_score=h.get('score'),
        away_sp_id=ip(a.get('probablePitcher')), away_sp=a.get('probablePitcher',{}).get('fullName'),
        home_sp_id=ip(h.get('probablePitcher')), home_sp=h.get('probablePitcher',{}).get('fullName'),
        hp_ump_id=off.get('Home Plate',(None,None))[0], hp_ump=off.get('Home Plate',(None,None))[1],
        wx_condition=w.get('condition'), wx_temp_f=w.get('temp'), wx_wind=w.get('wind'),
        away_lineup=json.dumps([p['id'] for p in (g.get('lineups') or {}).get('awayPlayers',[]) if p.get('id')]),
        home_lineup=json.dumps([p['id'] for p in (g.get('lineups') or {}).get('homePlayers',[]) if p.get('id')]),
        line_score=json.dumps((g.get('linescore') or {}).get('teams',{})))
import datetime as dt
for season in [2023,2024,2025,2026]:
    rows=[]; d=dt.date(season,3,1); end=dt.date(season,11,20)
    while d<=end:
        e=min(d+dt.timedelta(days=13),end)
        j=get(f'https://statsapi.mlb.com/api/v1/schedule?sportId=1&gameType=R&startDate={d}&endDate={e}&hydrate={HY}')
        for day in j.get('dates',[]):
            for g in day['games']: rows.append(flat(g))
        d=e+dt.timedelta(days=1); time.sleep(0.15)
    df=pd.DataFrame(rows).drop_duplicates('game_pk').sort_values(['official_date','game_pk'])
    df.to_parquet(f'{OUT}/games_{season}.parquet',compression='zstd',index=False)
    fin=df[df.status.isin(['Final','Completed Early','Game Over'])]
    print(season,'games',len(df),'final',len(fin),'dates',df.official_date.min(),df.official_date.max(),'ump_ok',df.hp_ump_id.notna().mean().round(3),'lineup_ok',(df.away_lineup.str.len()>5).mean().round(3),flush=True)
