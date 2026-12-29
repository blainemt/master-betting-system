#!/usr/bin/env python3
"""Fetch 2026-27 NBA regular-season box scores (ESPN public API) into round_014/box.jsonl. Read-only elsewhere."""
import json, time, urllib.request, sys
from datetime import date, timedelta
from pathlib import Path
OUT=Path(__file__).resolve().parent/'box.jsonl'
start=date(2026,10,20); end=date.fromisoformat(sys.argv[1]) if len(sys.argv)>1 else date(2026,12,14)
done=set()
if OUT.exists():
    for ln in open(OUT): done.add(json.loads(ln)['gid'])
def J(u):
    for i in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
        except Exception as e:
            if i==3: print('fail',u,e); return None
            time.sleep(2+i*2)
ev=[]
d=start
while d<=end:
    s=J(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={d:%Y%m%d}&limit=100')
    for e in (s or {}).get('events',[]):
        st=e['competitions'][0]['status']['type']; stype=e.get('season',{}).get('type')
        if st.get('completed') and stype==2: ev.append((e['id'],e['date']))
    d+=timedelta(days=1); time.sleep(0.15)
print('final reg-season events',len(ev),'cached',len(done))
with open(OUT,'a') as fh:
    for gid,gdate in ev:
        if gid in done: continue
        s=J(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={gid}')
        if not s: continue
        rows=[]
        for t in s.get('boxscore',{}).get('players',[]):
            ab=t['team']['abbreviation']
            for stt in t.get('statistics',[]):
                keys=stt.get('keys') or stt.get('labels')
                for a in stt.get('athletes',[]):
                    v=dict(zip(keys,a.get('stats',[])))
                    mn=v.get('minutes'); pts=v.get('points')
                    rows.append(dict(name=a['athlete']['displayName'],aid=a['athlete']['id'],team=ab,min=mn,pts=pts,dnp=bool(a.get('didNotPlay'))))
        fh.write(json.dumps(dict(gid=gid,date=gdate,players=rows))+'\n'); fh.flush(); time.sleep(0.1)
print('done')
