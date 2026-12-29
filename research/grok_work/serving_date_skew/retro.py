"""Retro LL: current serving (local-date) vs UTC-consistent serving on frozen panels.
p_new = P(X>=ceil(line)) from bundle.dist.export(prod_mean + base_new - base_old). Paper only.
PRE-STATED: recommend fix if pooled LL(new)-LL(old) < 0 with game-cluster 95% CI excluding 0 AND new better on >=3/4 dates.
Neutral/no-harm if CI spans 0 (fix still justified on train/serve consistency, not on accuracy)."""
import json,sys,gzip,math,pickle,random
from pathlib import Path
import numpy as np, pandas as pd
ROOT=Path('/workspace/master-betting'); H=ROOT/'models/v2/nba'
sys.path[:0]=[str(H),str(H.parent/'market'),str(ROOT)]
from data import scoreboard, regular_events
from features import load_games
from v3_features import build3
import p0
sys.path.insert(0,str(ROOT/'research/grok_work/daily_panel'))
PAN={'2026-11-05':'lateout_retro/panel_2026-11-05_frozen.jsonl.gz','2026-11-06':'lateout_retro/panel_2026-11-06_frozen.jsonl.gz',
     '2026-11-07':'lateout_retro/panel_2026-11-07_frozen.jsonl.gz','2026-11-10':'minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz'}
sel=json.load(open(H/'results.json'))['markets']
BU={m:pickle.load(open(H/'artifacts'/('p0' if sel[m].get('p0_notes') else 'v3')/(m+'.pkl'),'rb')) for m in sel}
games=load_games(); out=[]
for D,pp in PAN.items():
    ev=regular_events(scoreboard(D)); utc={str(e['id']):e['date'][:10] for e in ev}
    pred=json.load(open(ROOT/f'data/predictions/nba_{D}.json'))['players']; P=list(pred.values()) if isinstance(pred,dict) else pred
    byname={(p['display'],p['team']):p for p in P}
    outf=Path(__file__).parent/f'retro_rows_{D}.csv'
    if outf.exists(): out+=pd.read_csv(outf,dtype={'g':str}).to_dict('records'); print(D,'cached',flush=True); continue
    _,so=build3(games,until=D,history_only=True)
    pre=[g for g in games if g['gid'] not in utc]  # pregame: today's slate never in history
    SN={u:build3(pre,until=u,history_only=True)[1] for u in set(utc.values())}
    R=[json.loads(l) for l in gzip.open(ROOT/'research/grok_work'/pp,'rt')]
    cache={}
    for r in R:
        p=byname.get((r['player'],r['team'])); m=r['market'].replace('PROP:','')
        if not p or m not in p['markets'] or m not in BU: continue
        key=(p['athlete_id'],)
        if key not in cache:
            e=next(e for e in ev if str(e['id'])==str(p['event_id'])); cc=e['competitions'][0]['competitors']
            me=next(c for c in cc if c['team']['abbreviation']==p['team']); opp=next(c for c in cc if c is not me)['team']['abbreviation']
            h=int(me['homeAway']=='home')
            a,_,_=so.make3(str(p['athlete_id']),p['team'],opp,h,D,[]); b,_,_=SN[utc[str(e['id'])]].make3(str(p['athlete_id']),p['team'],opp,h,utc[str(e['id'])],[])
            fa,fb=pd.DataFrame([a]),pd.DataFrame([b])
            for f in (fa,fb): f['pra_prior10']=f.points_prior10+f.rebounds_prior10+f.assists_prior10
            cache[key]=(fa,fb,a['back_to_back'],b['back_to_back'])
        fa,fb,bo,bn=cache[key]; bu=BU[m]
        d=float(bu.mean(fb)[0]-bu.mean(fa)[0]); mu=float(p['markets'][m]['mean'])
        if mu<=0: continue
        k=math.ceil(r['line'])
        def tail(x):
            pm=np.asarray(bu.dist.export(max(.01,x))['pmf']); return float(pm[k:].sum())
        out.append(dict(date=D,g=r['g'],player=r['player'],market=m,line=r['line'],p_panel=r['p'],p_old=tail(mu),p_new=tail(mu+d),m=r['m'],d=d,b2b_old=bo,b2b_new=bn))
    pd.DataFrame([o for o in out if o['date']==D]).to_csv(outf,index=False)
    print(D,len([o for o in out if o['date']==D]),flush=True)
pd.DataFrame(out).to_csv(Path(__file__).parent/'retro_rows.csv',index=False)
