# Oct 30 ~5:45 PM PT: candidate legs for Blaine's $1.50 >=250x (target 500x) Kalshi combo [pt530u]. Read-only.
exec(open('/tmp/kq.py').read().split('import sys')[0])
import json,sys
from datetime import datetime,timezone,timedelta
ROOT='/workspace/master-betting'; sys.path.insert(0,ROOT); from engine import injury_gate as ig
now=datetime.now(timezone.utc); E=ig.load(now)
d=json.load(open(ROOT+'/research/loop_runs/preview_2026-10-30/preview_refresh_1145.json'))
rows=[r for r in d['all_list_a_rows'] if r['league']=='nba' and datetime.fromisoformat(r['start_utc'])>now+timedelta(minutes=10)]
tick=sorted({r['ticker'] for r in rows}); Q={}
for i in range(0,len(tick),100):
    s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(tick[i:i+100])+'&limit=200')
    for m in j.get('markets',[]): Q[m['ticker']]=m
out=[]
for r in rows:
    m=Q.get(r['ticker']); f=E.fields(r)
    if not m or m['status']!='active' or not f.get('injury_soft_ok') or f.get('injury_blocked'): continue
    if (r.get('emin') or 0)<26: continue
    if r.get('book_nb') is None or abs(r.get('model_incumbent',r['model'])-r['book_nb'])>=.15: continue
    ya=float(m.get('yes_ask_dollars') or 0); na=float(m.get('no_ask_dollars') or 0); p=r['model']
    base=dict(game=r['game'],start_utc=r['start_utc'],player=r['player'],ticker=r['ticker'],event='-'.join(r['ticker'].split('-')[:2]),stat=r['stat'],k=r['k'],book_nb=r['book_nb'],emin=r.get('emin'))
    if .05<ya<.97 and p>=ya and p>=.5: out.append(dict(base,side='yes',leg=r['strike'],p=p,price=ya))
    if .05<na<.97 and 1-p>=na and 1-p>=.5: out.append(dict(base,side='no',leg=f"NOT {r['strike']}",p=1-p,price=na))
out.sort(key=lambda c:-(c['p']-c['price']))
json.dump(out,open('cands_pre.json','w'),indent=1)
print(len(rows),len(out))
for c in out[:60]: print(c['game'],c['player'],c['side'],c['leg'],'p',round(c['p'],3),'ask',c['price'],'book',round(c['book_nb'],3))
