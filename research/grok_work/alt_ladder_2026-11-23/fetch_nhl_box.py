"""Polite fetch of 2026-27 NHL regular-season boxscores (public api-web.nhle.com), 1 req/s, completed games only."""
import json,time,urllib.request,pathlib
out=pathlib.Path('nhl_box_2026'); miss=0
for n in range(1,420):
    gid=f'202602{n:04d}'; fp=out/f'{gid}.json'
    if fp.exists(): continue
    time.sleep(1.0)
    try:
        d=json.load(urllib.request.urlopen(urllib.request.Request(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore',headers={'User-Agent':'personal research'}),timeout=30))
    except Exception as e:
        print(gid,'err',e,flush=True); miss+=1
        if miss>5: break
        continue
    if d.get('gameState') not in ('OFF','FINAL'):
        print(gid,'state',d.get('gameState'),flush=True); miss+=1
        if miss>8: break
        continue
    fp.write_text(json.dumps({k:d.get(k) for k in ('id','gameDate','startTimeUTC','awayTeam','homeTeam','playerByGameStats','gameState')}))
print('done',len(list(out.glob('*.json'))))
