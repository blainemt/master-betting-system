"""NHL participation check: last-6 game TOI/GP via public api-web.nhle.com. Read-only."""
import json,urllib.request,time
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
out={}
for t in ('NYR','VAN','NSH','VGK'):
    sch=get(f'https://api-web.nhle.com/v1/club-schedule-season/{t}/20262027')['games']
    played=[g for g in sch if g['gameState'] in ('OFF','FINAL')]
    last=[g['id'] for g in played[-6:]]
    r=get(f'https://api-web.nhle.com/v1/roster/{t}/current')
    for grp in ('forwards','defensemen'):
        for p in r[grp]:
            n=p['firstName']['default']+' '+p['lastName']['default']
            try: gl=get(f"https://api-web.nhle.com/v1/player/{p['id']}/game-log/20262027/2")['gameLog']
            except Exception as e: gl=[]
            m={g['gameId']:g for g in gl}
            rows=[(m[i]['toi'],m[i]['goals']) if i in m else ('DNP',None) for i in last]
            out[n]=dict(team=t,pos=grp,id=p['id'],last6=rows,gp=len(gl),goals=sum(g['goals'] for g in gl),team_gp=len(played))
            time.sleep(.1)
json.dump(out,open('nhl_check.json','w'),indent=1)
for n,v in out.items(): print(f"{v['team']} {n:24} {v['pos'][:3]} gp{v['gp']}/{v['team_gp']} g{v['goals']} {v['last6']}")
