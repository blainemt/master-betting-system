"""Last completed game per team on today's slate (api-web.nhle.com public): saves boxscores to nhl_box_new/ and writes
last_game.json {team: {game_id, date, played: {norm name: toi}}} for the played-team's-last-game check."""
import json,urllib.request,os
import assist_model as am
UA={'User-Agent':'Mozilla/5.0'}
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30))
TEAMS=['BUF', 'EDM', 'MTL', 'ANA', 'OTT', 'VGK', 'TBL', 'BOS', 'FLA', 'PIT', 'NYI', 'CGY', 'CBJ', 'MIN', 'WPG', 'CHI', 'UTA', 'STL', 'VAN', 'NSH', 'SEA', 'WSH']
out={}
for t in TEAMS:
    s=get(f'https://api-web.nhle.com/v1/club-schedule-season/{t}/20262027')
    done=[g for g in s['games'] if g.get('gameState') in ('OFF','FINAL') and g['gameType']==2]
    g=max(done,key=lambda g:g['gameDate']); gid=g['id']
    fp=f'nhl_box_new/{gid}.json'
    if not os.path.exists(fp) and not os.path.exists(f'/workspace/master-betting/data/raw/nhl_box/{gid}.json'):
        json.dump(get(f'https://api-web.nhle.com/v1/gamecenter/{gid}/boxscore'),open(fp,'w'))
    b=json.load(open(fp if os.path.exists(fp) else f'/workspace/master-betting/data/raw/nhl_box/{gid}.json'))
    side='homeTeam' if b['homeTeam']['abbrev']==t else 'awayTeam'
    pl={}
    for grp in ('forwards','defense','goalies'):
        for p in b['playerByGameStats'][side].get(grp,[]):
            pl[am.norm(p['name']['default'])]=dict(id=p['playerId'],toi=p.get('toi'),pos=grp)
    out[t]=dict(game_id=gid,date=g['gameDate'],played=pl)
    print(t,gid,g['gameDate'],len(pl))
# also fetch any other final games since data/raw/nhl_box latest (for assist model freshness): Dec 8 slate
sc=get('https://api-web.nhle.com/v1/score/2026-12-09')
for g in sc.get('games',[]):
    fp=f"nhl_box_new/{g['id']}.json"
    if g.get('gameState') in ('OFF','FINAL') and not os.path.exists(fp): json.dump(get(f"https://api-web.nhle.com/v1/gamecenter/{g['id']}/boxscore"),open(fp,'w'))
json.dump(out,open('last_game.json','w'),indent=1)
