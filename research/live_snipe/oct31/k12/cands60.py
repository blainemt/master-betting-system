# Oct 31: candidate NBA YES floor legs (all strikes) with live Kalshi asks; pregame + injury-gated. Read-only.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,sys
from datetime import datetime,timezone,timedelta
ROOT='/workspace/master-betting'; sys.path.insert(0,ROOT); from engine import injury_gate as ig
now=datetime.now(timezone.utc); E=ig.load(now)
rows=[r for r in json.load(open('list_a_all.json')) if r['league']=='nba' and datetime.fromisoformat(r['start_utc'])>now+timedelta(minutes=10)]
tick=sorted({r['ticker'] for r in rows}); Q={}
for i in range(0,len(tick),100):
    s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(tick[i:i+100])+'&limit=200')
    for m in j.get('markets',[]): Q[m['ticker']]=m
out=[]
for r in rows:
    m=Q.get(r['ticker']); f=E.fields(r)
    if not m or m['status']!='active' or not f.get('injury_soft_ok') or f.get('injury_blocked') or f.get('injury_status'): continue
    ya=float(m.get('yes_ask_dollars') or 0); p=r['model']
    if not (.03<ya<.99) or p<.60: continue
    out.append(dict(game=r['game'],start_utc=r['start_utc'],player=r['player'],ticker=r['ticker'],event=m['event_ticker'],stat=r['stat'],k=r['k'],leg=r['strike'],side='yes',p=p,price=ya,gap=p-ya,book_nb=r.get('book_nb'),emin=r.get('emin'),flags=r.get('flags',[])))
json.dump(out,open('cands60.json','w'),indent=1)
print(len(rows),len(out))
