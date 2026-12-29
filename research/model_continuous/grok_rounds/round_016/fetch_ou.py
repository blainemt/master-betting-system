#!/usr/bin/env python3
"""Fetch pregame O/U and spread (ESPN summary pickcenter) for every game in round_014/box.jsonl (+ extra gids from argv) -> ou.json"""
import json, time, urllib.request, sys
from pathlib import Path
H=Path(__file__).resolve().parent; OUT=H/'ou.json'
gids=[json.loads(l)['gid'] for l in open(H.parent/'round_014'/'box.jsonl')]+sys.argv[1:]
ou=json.load(open(OUT)) if OUT.exists() else {}
for g in gids:
    if g in ou: continue
    for i in range(4):
        try:
            s=json.load(urllib.request.urlopen(urllib.request.Request(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={g}',headers={'User-Agent':'Mozilla/5.0'}),timeout=30)); break
        except Exception as e:
            s=None; time.sleep(2+2*i)
    pc=(s or {}).get('pickcenter') or []
    rec=None
    for p in pc:
        if p.get('overUnder') is not None:
            rec=dict(ou=p.get('overUnder'),spread=p.get('spread'),prov=(p.get('provider') or {}).get('name'),
                     home=((p.get('homeTeamOdds') or {}).get('team') or {}).get('abbreviation'),home_fav=(p.get('homeTeamOdds') or {}).get('favorite'))
            break
    comps={c['homeAway']:c.get('abbr') for c in (s or {}).get('competitors',[])} if s and 'competitors' in s else None
    if rec is None and s:
        hdr=s.get('header',{}).get('competitions',[{}])[0]
        rec=None
    if s:
        try:
            cc=s['header']['competitions'][0]['competitors']; ab={c['homeAway']:c['team']['abbreviation'] for c in cc}
            if rec: rec.update(home_abbr=ab.get('home'),away_abbr=ab.get('away'))
        except Exception: pass
    ou[g]=rec; time.sleep(0.1)
json.dump(ou,open(OUT,'w'))
print('games',len(ou),'with line',sum(1 for v in ou.values() if v))
