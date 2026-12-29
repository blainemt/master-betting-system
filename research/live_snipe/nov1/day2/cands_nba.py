# Nov 1 day2: NBA YES N+ legs from frozen all100_nba rerender list (Model % conservative), live Kalshi asks, fresh ESPN injuries; no DTD, no bench. Read-only.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,re,sys,unicodedata
from datetime import datetime,timezone,timedelta
ROOT='/workspace/master-betting'
def nn(s): return unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower().replace('.','').strip()
BENCH={'Sandro Mamukelashvili','Payton Pritchard','Jamal Shead',"Day'Ron Sharpe"}
INJ={nn(i['athlete']['displayName']):i.get('status') for t in json.load(open('inj_nba.json'))['injuries'] for i in t['injuries']}
SER={'Rebounds':'KXNBAREB','Assists':'KXNBAAST','Threes':'KXNBA3PT','Points':'KXNBAPTS'}
M={}
for s in set(SER.values()):
    st,j=req('GET',f'/trade-api/v2/markets?series_ticker={s}&status=open&limit=1000')
    for m in j.get('markets',[]): M[(nn(m['title'].split(':')[0]),s,int(re.search(r': (\d+)\+',m['title']).group(1)))]=m
now=datetime.now(timezone.utc); out=[]
for line in open(ROOT+'/data/lists/all100_nba_2026-11-01.rerender.md'):
    c=[x.strip() for x in line.split('|')]
    if len(c)<10 or not c[1].isdigit(): continue
    game,tm=c[2].split(' · '); player=c[3]; mk=c[4]; side=c[5]; p=float(c[7].rstrip('%'))/100
    mm=re.match(r'(\d+)\+ \(YES\)',side)
    if not mm or mk not in SER or p<0.78 or 'Day-To-Day' in c[-2] or player in BENCH: continue
    if INJ.get(nn(player)): continue
    k=int(mm.group(1)); m=M.get((nn(player),SER[mk],k))
    if not m or m['status']!='active': print('no mkt',player,mk,k); continue
    t=datetime.strptime('2026-11-01 '+tm.replace(' PT',''),'%Y-%m-%d %I:%M %p')+timedelta(hours=8); st=t.replace(tzinfo=timezone.utc)
    if st<=now+timedelta(minutes=15): continue
    ya=float(m.get('yes_ask_dollars') or 0)
    if not (0.5<=ya<=0.98): continue
    team=m['ticker'].split('-')[2][:3]
    a,h=game.split(' @ ')
    out.append(dict(game=game,start_utc=st.isoformat(),player=player,team=team,ticker=m['ticker'],event=m['event_ticker'],stat=mk.lower(),k=k,leg=f'{k}+ {mk.lower()}',side='yes',p_raw=p,p_cal=p,p=p,price=ya,gap=p-ya,inj='Not listed',flags=[]))
json.dump(out,open('cands_nba.json','w'),indent=1)
for o in out: print(o['game'][:30],o['player'],o['team'],o['leg'],o['p'],o['price'])
