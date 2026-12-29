import espn,json,re,unicodedata
def norm(s):
    s=unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().upper()
    s=re.sub(r'\b(JR|SR|II|III|IV)\b\.?','',s)
    return re.sub(r'[^A-Z]','',s)
sb=espn.get('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261210',fresh=True)
players={}; games={}
for e in sb['events']:
    eid=e['id']; st=e['status']['type']['name']
    d=espn.get(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}',fresh=(st!='STATUS_FINAL'))
    comp=e['competitions'][0]['competitors']
    sc={c['team']['abbreviation']:int(c.get('score') or 0) for c in comp}
    games[eid]=dict(name=e['shortName'],status=st,score=sc)
    for t in d['boxscore']['players']:
        ta=t['team']['abbreviation']
        for blk in t['statistics']:
            keys=blk['keys']
            for a in blk['athletes']:
                st_=dict(zip(keys,a['stats']))
                def num(k):
                    v=st_.get(k); 
                    try: return float(v)
                    except: return None
                tp=st_.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted','0-0').split('-')[0]
                players[norm(a['athlete']['displayName'])+'|'+ta]=dict(name=a['athlete']['displayName'],id=a['athlete']['id'],team=ta,game=eid,min=num('minutes'),pts=num('points'),reb=num('rebounds'),ast=num('assists'),tpm=float(tp or 0),starter=a.get('starter'),dnp=a.get('didNotPlay'))
json.dump(dict(players=players,games=games),open('dec10_box.json','w'))
print(len(players),{k:v['status'] for k,v in games.items()})
