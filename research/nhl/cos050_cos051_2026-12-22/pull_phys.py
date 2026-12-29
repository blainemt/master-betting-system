import json,urllib.request,time,os
from concurrent.futures import ThreadPoolExecutor
os.makedirs('phys/pbp',exist_ok=True); os.makedirs('phys/box',exist_ok=True); os.makedirs('phys/roster',exist_ok=True)
G=json.load(open('games_2026.json'))
ids=[g['id'] for g in G if g['gameState'] in ('OFF','FINAL')]
def get(u):
    for k in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'research'}),timeout=40).read()
        except Exception: time.sleep(1+2*k)
def job(i):
    for kind in ['play-by-play','boxscore']:
        d='pbp' if kind=='play-by-play' else 'box'
        f=f'phys/{d}/{i}.json'
        if not os.path.exists(f):
            b=get(f'https://api-web.nhle.com/v1/gamecenter/{i}/{kind}')
            if b: open(f,'wb').write(b)
with ThreadPoolExecutor(6) as ex: list(ex.map(job,ids))
teams=sorted({g[s]['abbrev'] for g in G for s in ('awayTeam','homeTeam')})
for t in teams:
    b=get(f'https://api-web.nhle.com/v1/roster/{t}/20262027')
    if b: open(f'phys/roster/{t}.json','wb').write(b)
print(len(ids),len(os.listdir('phys/pbp')),len(os.listdir('phys/box')),len(os.listdir('phys/roster')))
