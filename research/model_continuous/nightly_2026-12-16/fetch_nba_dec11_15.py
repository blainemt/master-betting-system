#!/usr/bin/env python3
"""Free ESPN GETs: 2026-27 NBA completed games Oct 20 - Dec 10 2026 -> compact player box rows (nba_box_dec11_15.csv.gz)."""
import requests,json,time,datetime as dt,concurrent.futures as cf,pandas as pd,os
S=requests.Session();S.headers['User-Agent']='Mozilla/5.0'
def get(u):
    for k in range(3):
        try:
            r=S.get(u,timeout=20)
            if r.status_code==200:return r.json()
            if r.status_code in(403,429):time.sleep(5)
        except Exception:time.sleep(2)
    return None
days=[];d=dt.date(2026,12,11)
while d<=dt.date(2026,12,15):days.append(d);d+=dt.timedelta(1)
def sb(d):
    j=get(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={d:%Y%m%d}')
    if not j:return [('ERR',str(d))]
    return [(e['id'],e['date']) for e in j.get('events',[]) if e['competitions'][0]['status']['type']['completed'] and e.get('season',{}).get('type')==2]
with cf.ThreadPoolExecutor(6) as ex:games=[g for gs in ex.map(sb,days) for g in gs]
errs=[g for g in games if g[0]=='ERR'];games=[g for g in games if g[0]!='ERR'];print('games',len(games),'sb errors',errs,flush=True)
def one(g):
    gid,date=g;j=get(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={gid}')
    if not j:return [{'gid':gid,'err':1}]
    rows=[]
    for t in j.get('boxscore',{}).get('players',[]):
        ab=t['team']['abbreviation'];st=t['statistics'][0];keys=st['keys']
        for a in st.get('athletes',[]):
            s=dict(zip(keys,a.get('stats',[])))
            def f(k):
                try:return float(s.get(k))
                except (TypeError,ValueError):return None
            def mk(k,i):
                try:return float(s.get(k).split('-')[i])
                except Exception:return None
            rows.append(dict(gid=gid,date=date,team=ab,pid=a['athlete']['id'],name=a['athlete']['displayName'],active=a.get('active'),dnp=a.get('didNotPlay'),reason=a.get('reason'),starter=a.get('starter'),
              min=f('minutes'),pts=f('points'),reb=f('rebounds'),ast=f('assists'),tov=f('turnovers'),fga=mk('fieldGoalsMade-fieldGoalsAttempted',1),tpm=mk('threePointFieldGoalsMade-threePointFieldGoalsAttempted',0),fta=mk('freeThrowsMade-freeThrowsAttempted',1)))
    return rows or [{'gid':gid,'err':2}]
with cf.ThreadPoolExecutor(6) as ex:R=[r for rs in ex.map(one,games) for r in rs]
D=pd.DataFrame(R);D.to_csv('nba_box_dec11_15.csv.gz',index=False,compression='gzip');print('rows',len(D),'games',D.gid.nunique(),'errs',int(D.get('err',pd.Series()).notna().sum()))
