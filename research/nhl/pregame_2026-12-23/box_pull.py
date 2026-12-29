import json, urllib.request, time
def jget(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'curl/8.5.0'}),timeout=60))
s=json.load(open('score_1222.json'))
for g in s.get('games',[]):
    gid=g['id']
    b=jget(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore'); json.dump(b,open(f'box_{gid}.json','w'))
    time.sleep(.2)
    a,h=b['awayTeam'],b['homeTeam']
    lp=b.get('gameOutcome',{}).get('lastPeriodType')
    print(f"{gid} {a['abbrev']} {a.get('score')} @ {h['abbrev']} {h.get('score')} {b.get('gameState')} {lp} sog {a.get('sog')}-{h.get('sog')}")
    for side in ('awayTeam','homeTeam'):
        pg=b['playerByGameStats'][side]
        gl=[(x['name']['default'],x.get('starter'),x.get('toi'),x.get('shotsAgainst'),x.get('goalsAgainst'),x.get('decision')) for x in pg.get('goalies',[]) if x.get('toi') not in (None,'00:00')]
        print('   G',b[side]['abbrev'],gl)
        pts=[(p['name']['default'],p.get('goals'),p.get('assists'),p.get('points'),p.get('sog'),p.get('toi')) for grp in ('forwards','defense') for p in pg.get(grp,[]) if (p.get('points') or 0)>0]
        print('   P',pts)
