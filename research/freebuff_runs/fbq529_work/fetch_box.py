import requests, time, json, pandas as pd, numpy as np, sys, os, glob
from concurrent.futures import ThreadPoolExecutor
S0=requests.Session(); S0.headers['User-Agent']='Mozilla/5.0 (research; fbq529)'
OUT='research/freebuff_runs/fbq529_work'
PIT=['inningsPitched','outs','battersFaced','numberOfPitches','strikes','balls','hits','runs','earnedRuns','homeRuns','baseOnBalls','intentionalWalks','strikeOuts','hitBatsmen','wildPitches','groundOuts','airOuts','gamesStarted']
def get_box(gp):
    u=f'https://statsapi.mlb.com/api/v1/game/{gp}/boxscore'
    for i in range(4):
        try:
            r=requests.get(u,timeout=30,headers={'User-Agent':'Mozilla/5.0 (research; fbq529)'})
            if r.status_code==200: return gp,r.json()
            if r.status_code==404: return gp,None
            time.sleep(1.5*(i+1))
        except Exception: time.sleep(1.5*(i+1))
    return gp,None
def parse(gp,j):
    rows=[]
    for side in ('away','home'):
        t=j['teams'][side]; plist=t.get('pitchers',[])
        if not plist: continue
        pid=plist[0]; pl=t['players'].get(f'ID{pid}')
        if not pl: continue
        st=pl['stats']['pitching']
        r=dict(game_pk=gp,side=side,team_id=t['team']['id'],pitcher_id=pid,name=pl['person']['fullName'],is_probable_starter=1)
        for k in PIT: r[k]=st.get(k)
        rows.append(r)
    return rows
for season in [2023,2024,2025,2026]:
    g=pd.read_parquet(f'{OUT}/games_{season}.parquet')
    g=g[g.status.isin(['Final','Completed Early','Game Over'])]
    gps=[int(x) for x in g.game_pk.unique()]
    out=f'{OUT}/box_starters_{season}.parquet'
    if os.path.exists(out): print(season,'exists',flush=True); continue
    t0=time.time(); rows=[]; miss=0
    with ThreadPoolExecutor(8) as ex:
        for n,res in enumerate(ex.map(get_box,gps),1):
            if res[1]:
                try: rows+=parse(res[0],res[1])
                except Exception: miss+=1
            else: miss+=1
            if n%500==0: print(season,'box',n,'/',len(gps),round(time.time()-t0),'s',flush=True)
    df=pd.DataFrame(rows)
    df.to_parquet(out,compression='zstd',index=False)
    print(season,'DONE rows',len(df),'miss',miss,'sec',round(time.time()-t0),flush=True)
