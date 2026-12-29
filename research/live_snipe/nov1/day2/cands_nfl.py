# Nov 1 NFL: candidate Kalshi YES N+ prop legs with model P from latest NFL forecast pmf/quantiles, fresh ESPN injuries, live asks. Read-only.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,sys,re,math,glob,unicodedata
from datetime import datetime,timezone,timedelta
ROOT='/workspace/master-betting'; sys.path.insert(0,ROOT)
from models.v2 import runtime; from models.harness import norm_name; from engine import tail_runtime
now=datetime.now(timezone.utc)
SER={'KXNFLPASSYDS':'player_pass_yds','KXNFLRSHYDS':'player_rush_yds','KXNFLRECYDS':'player_reception_yds','KXNFLREC':'player_receptions'}
# games
G={}
for f in ['sb_20261101.json','sb_20261102.json']:
    for e in json.load(open(f))['events']:
        c=e['competitions'][0]; o=(c.get('odds') or [{}])[0]
        tm={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}
        G[(tm['away'],tm['home'])]=dict(start=e['date'],spread=o.get('details'),ou=o.get('overUnder'),wx=(e.get('weather') or {}).get('displayValue',''),status=e['status']['type']['name'],short=e['shortName'])
# injuries (fresh ESPN)
INJ={}
for t in json.load(open('inj.json'))['injuries']:
    for i in t['injuries']: INJ[norm_name(i['athlete']['displayName'])]=(i.get('status'),i.get('date'),(i.get('shortComment') or '')[:120])
BAD={'Out','Questionable','Doubtful','Injured Reserve','Suspension','Physically Unable to Perform'}
# kalshi markets live
M=[]
for s in SER:
    cur=None
    while True:
        st,j=req('GET',f'/trade-api/v2/markets?series_ticker={s}&status=open&limit=1000'+(f'&cursor={cur}' if cur else ''))
        ms=j.get('markets',[]); M+=[dict(m,series=s) for m in ms]; cur=j.get('cursor')
        if not cur or not ms: break
pred={}
for date in ['2026-11-01','2026-11-02']:
    d=runtime._load('nfl',date) or {}
    for k,v in d.get('players',{}).items(): pred[(date,k)]=v
KX={'LA':'LAR','WAS':'WSH','JAC':'JAX'}  # kalshi->espn
out=[];miss=set()
for m in M:
    ev=m['event_ticker'].split('-')[1]  # 26NOV01BALBUF
    date='2026-11-0'+ev[6]; teams=ev[7:]
    tt=re.match(r'^(.*): (\d+)\+',m['title'])
    if not tt: continue
    name,k=tt.group(1),int(tt.group(2))
    nk=norm_name(name); pl=pred.get((date,nk))
    if not pl: miss.add((name,m['series'])); continue
    team=pl['team']
    gk=next((g for g in G if teams in (g[0]+g[1], KX.get(g[0],g[0])+KX.get(g[1],g[1])) or (g[0] in teams and g[1] in teams) or set(teams)>=set()), None)
    gk=[g for g in G if (KX.get(g[0],g[0]) if False else g[0]) in teams.replace('LAR','LAR') and g[1] in teams.replace('WAS','WSH').replace('JAC','JAX')]
    gk=[g for g in G if teams.replace('WAS','WSH').replace('JAC','JAX').replace('LA','LAR').replace('LARR','LAR').replace('LARC','LAC') == g[0]+g[1]]
    if not gk: miss.add(('game',teams)); continue
    g=G[gk[0]]; st=datetime.fromisoformat(g['start'].replace('Z','+00:00'))
    if st<=now+timedelta(minutes=15) or g['status']!='STATUS_SCHEDULED': continue
    mk=SER[m['series']]
    p=runtime.p_over('nfl',date,name,mk,k-0.5)
    if p is None: continue
    inj=INJ.get(nk,(pl.get('injury_status'),None,''))
    if inj[0] in BAD or pl.get('injury_status') in BAD: continue
    try: ta=tail_runtime.adjust('nfl',mk,'over',p,None,None)['p_if_plays']
    except Exception: ta=p
    mm=pl['markets'][mk]
    ya=float(m.get('yes_ask_dollars') or 0)
    pc=min(p,ta if ta is not None else p, 0.5+(p-0.5)*0.90, 0.95)   # conservative: min(raw, calibrated, 10% shrink), cap 95%
    pc=min(pc,ya+0.06)
    out.append(dict(game=g['short'],start_utc=st.isoformat(),player=pl['display'],team=team,ticker=m['ticker'],event=m['event_ticker'],stat=mk,k=k,leg=f"{k}+ {mk.replace('player_','').replace('_',' ')}",side='yes',p_raw=p,p_cal=ta,p=pc,price=ya,gap=pc-ya,mean=mm.get('mean'),sd=mm.get('predictive_sd'),inj=inj[0],inj_note=inj[2],snap=pl['inputs'].get('snap_pct_L3'),tshare=pl['inputs'].get('target_share'),spread=g['spread'],ou=g['ou'],wx=g['wx'],flags=mm.get('flags',[])))
json.dump(out,open('cands_nfl.json','w'),indent=1)
print('markets',len(M),'cands',len(out),'missing names',len(miss))
print(sorted(miss)[:40])
