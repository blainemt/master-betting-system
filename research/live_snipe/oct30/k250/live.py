# Oct 30 ~5:50 PM PT: LIVE leg pricing for in-progress NBA games (one-time live exception, Blaine [pt530u]).
# Live model (C5 method): ESPN box (score, clock, stats, minutes, fouls) + pregame model mu/emin from preview_refresh_1145;
# remaining-stat NB; final P = 0.5*live model + 0.5*Kalshi live mid. Read-only.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,math,re,unicodedata,urllib.request
from scipy.stats import nbinom
ROOT='/workspace/master-betting'
def nm(s): return re.sub(r'[^a-z]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower())
d=json.load(open(ROOT+'/research/loop_runs/preview_2026-10-30/preview_refresh_1145.json'))['all_list_a_rows']
sb=json.load(urllib.request.urlopen('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261030'))
live={e['id']:e for e in sb['events'] if e['status']['type']['state']=='in'}
BOX={}
for eid in live:
    j=json.load(urllib.request.urlopen(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}'))
    st=j['header']['competitions'][0]['status']; comp=j['header']['competitions'][0]['competitors']
    P={}
    for tm in j['boxscore'].get('players',[]):
        for sg in tm['statistics']:
            keys=sg.get('keys')
            for a in sg['athletes']:
                P[nm(a['athlete']['displayName'])]=dict(dnp=a.get('didNotPlay'),ej=a.get('ejected'),s=dict(zip(keys,a.get('stats',[]))))
    per=st.get('period'); cl=st.get('displayClock','0:00'); c=(int(cl.split(':')[0])+float(cl.split(':')[1])/60) if ':' in cl else float(cl or 0)/60
    el=(per-1)*12+(12-c) if per<=4 else 48; sc=[int(x.get('score') or 0) for x in comp]
    BOX[eid]=dict(el=el,rem=max(48-el,0),margin=abs(sc[0]-sc[1]),P=P,desc=f"Q{per} {cl} {sc}")
    print(eid,BOX[eid]['desc'])
rows=[r for r in d if r['league']=='nba' and r['event_id'] in BOX]
tick=sorted({r['ticker'] for r in rows}); Q={}
for i in range(0,len(tick),100):
    s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(tick[i:i+100])+'&limit=200')
    for m in j.get('markets',[]): Q[m['ticker']]=m
DISP={'points':2.2,'rebounds':1.4,'assists':1.5,'threes':1.3}
KEY={'points':'points','rebounds':'rebounds','assists':'assists'}
out=[]
for r in rows:
    b=BOX[r['event_id']]; m=Q.get(r['ticker']); p=b['P'].get(nm(r['player']))
    if not m or m['status']!='active' or not p or p['dnp'] or p['ej'] or not p['s'] or r['stat'] not in DISP: continue
    if b['margin']>=20: continue  # blowout: starters' minutes unpredictable
    s=p['s']
    try:
        cur=int(s['threePointFieldGoalsMade-threePointFieldGoalsAttempted'].split('-')[0]) if r['stat']=='threes' else int(s[KEY[r['stat']]])
        mins=int(s.get('minutes') or 0); pf=int(s.get('fouls') or 0)
    except Exception: continue
    if mins<6 or not r.get('emin') or not r.get('mu'): continue
    k=int(r['k']); need=k-cur
    if need<=0: continue
    emin=r['emin']; r0=r['mu']/emin
    # conservative minutes: NO side uses the HIGH remaining-minutes estimate, YES side the LOW one
    pace=min(mins*48/max(b['el'],1),40); ff=0.6 if pf>=5 else 0.85 if pf>=4 else 1.0
    rhi=min(max(max(pace,emin)-mins,0),b['rem'])
    rlo=min(max(min(pace,emin)-mins,0),b['rem'])*ff*(0.8 if b['margin']>=14 else 1.0)
    rate_hi=(cur+r0*12)/(mins+12); rate_hi=max(rate_hi,r0); rate_lo=min((cur+r0*12)/(mins+12),r0)
    def pyf(rm,rt):
        lam=max(rt*rm,1e-6); n=lam/(DISP[r['stat']]-1); pp=n/(n+lam); return float(1-nbinom.cdf(need-1,n,pp)),lam
    py_lo,lam_lo=pyf(rlo,rate_lo); py_hi,lam_hi=pyf(rhi,rate_hi); py=None
    rmin=rhi; lam=lam_hi
    ya=float(m.get('yes_ask_dollars') or 0); yb=float(m.get('yes_bid_dollars') or 0); na=float(m.get('no_ask_dollars') or 0)
    if ya<=0 or yb<=0: continue
    mid=(ya+yb)/2
    info=f"{b['desc']} | {r['player']} {r['stat']} {cur} in {mins}m pf{pf}, need {need} more, proj lo +{lam_lo:.1f} in {rlo:.0f}m / hi +{lam_hi:.1f} in {rhi:.0f}m"
    base=dict(game=r['game'],live=True,player=r['player'],ticker=r['ticker'],event='-'.join(r['ticker'].split('-')[:2]),stat=r['stat'],k=k,info=info,start_utc=r['start_utc'])
    for side,lm,ask,km in (('yes',py_lo,ya,mid),('no',1-py_hi,na,1-mid)):
        P=0.5*lm+0.5*km
        if .05<ask<.97 and P>=ask and lm>=ask and P>=0.70 and km>=0.60:
            out.append(dict(base,side=side,leg=(r['strike'] if side=='yes' else 'NOT '+r['strike']),p=P,live_model=lm,price=ask,book_nb=km))
out.sort(key=lambda c:math.log(c['p'])/math.log(c['price']))
json.dump(out,open('cands_live.json','w'),indent=1)
print(len(rows),len(out))
for c in out[:50]: print(round(c['p'],3),'lm',round(c['live_model'],3),'ask',c['price'],c['side'],c['leg'],'|',c['info'])
