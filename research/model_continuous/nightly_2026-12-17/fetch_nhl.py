"""Fetch NHL regular-season boxscores 2023-24..2026-27 (to date) from public api-web.nhle.com; compact skater+goalie records."""
import json,gzip,time,urllib.request,concurrent.futures as cf,os,sys
from pathlib import Path
O=Path('/workspace/nightly_dec17/nhl');LOCAL=Path('/workspace/master-betting/data/raw/nhl_box')
def get(gid):
    lp=LOCAL/f'{gid}.json'
    if lp.exists():
        d=json.load(open(lp))
        if d.get('gameState') in ('OFF','FINAL'):return d
    for a in range(4):
        try:
            r=urllib.request.urlopen(urllib.request.Request(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore',headers={'User-Agent':'research/1.0'}),timeout=25);return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code==404:return None
            time.sleep(2+3*a)
        except Exception:time.sleep(2+3*a)
    return 'ERR'
def compact(d):
    out={'id':d['id'],'date':d['gameDate'],'start':d['startTimeUTC'],'state':d.get('gameState'),'home':d['homeTeam']['abbrev'],'away':d['awayTeam']['abbrev'],'hs':d['homeTeam'].get('score'),'as':d['awayTeam'].get('score'),'sk':[],'g':[]}
    for side,key in (('home','homeTeam'),('away','awayTeam')):
        P=d.get('playerByGameStats',{}).get(key,{})
        for pos in ('forwards','defense'):
            for x in P.get(pos,[]):out['sk'].append([side,x['playerId'],x['name']['default'],x.get('position'),x.get('goals'),x.get('assists'),x.get('points'),x.get('toi'),x.get('sog')])
        for x in P.get('goalies',[]):out['g'].append([side,x['playerId'],x['name']['default'],bool(x.get('starter')),x.get('toi'),x.get('shotsAgainst'),x.get('saves'),x.get('goalsAgainst')])
    return out
season=int(sys.argv[1]);maxn=int(sys.argv[2])
ids=[int(f'{season}02{n:04d}') for n in range(1,maxn+1)]
res=[];err=[]
with cf.ThreadPoolExecutor(8) as ex:
    for gid,d in zip(ids,ex.map(get,ids)):
        if d=='ERR':err.append(gid);continue
        if d is None or d.get('gameState') not in ('OFF','FINAL'):continue
        res.append(compact(d))
with gzip.open(O/f'box_{season}.json.gz','wt') as f:json.dump(res,f)
print(season,'games',len(res),'errors',len(err),err[:10])
