"""Fetch per-game goalie rows (free NHL stats REST) into goalie_features_cache/goalie_games_<season>.json. Resumable."""
import json,sys,time,urllib.request
from pathlib import Path
C=Path(__file__).parent/'goalie_features_cache';C.mkdir(exist_ok=True)
U='https://api.nhle.com/stats/rest/en/goalie/summary?isAggregate=false&isGame=true&start={s}&limit=100&sort=%5B%7B%22property%22:%22gameId%22,%22direction%22:%22ASC%22%7D,%7B%22property%22:%22playerId%22,%22direction%22:%22ASC%22%7D%5D&cayenneExp=seasonId={season}%20and%20gameTypeId=2'
def get(season,refresh=False):
    f=C/f'goalie_games_{season}.json'
    if f.exists() and not refresh: return json.load(open(f))
    rows=[];s=0
    while True:
        d=json.load(urllib.request.urlopen(urllib.request.Request(U.format(s=s,season=season),headers={'User-Agent':'curl/8.5.0'}),timeout=60))['data']
        rows+=d;s+=len(d)
        if len(d)<100:break
        time.sleep(.2)
    json.dump(rows,open(f,'w'));return rows
if __name__=='__main__':
    for season in sys.argv[1:]:print(season,len(get(season,refresh=season=='20262027')))
