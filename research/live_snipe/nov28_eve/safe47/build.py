import json, sys, math, collections
from datetime import datetime, timezone
exec(open('/tmp/kq.py').read().split('import sys')[0])
NOW=datetime.now(timezone.utc)
files=['tonight/scored.json','tmrw/scored.json','props/scored.json','nfl29/scored.json']
rows={}
for f in files:
    for r in json.load(open(f)): rows[r['ticker']]=r
orig=json.load(open('/workspace/master-betting/data/real_bets/kalshi_nov28_eve_BIG_47leg_legs.json'))
# candidate sides
cands=[]
for r in rows.values():
    if r['sport'] not in ('nba','nhl','nfl'): continue
    if r.get('kind')=='GAME':
        if r.get('raw_p') is None or r.get('cal_p') is None or r.get('push_p',0)>0: continue
        py=min(r['raw_p'],r['cal_p']); pn=1-max(r['raw_p'],r['cal_p'])
    else:
        if r['series'] not in ('KXNHLPTS','KXNFLRECYDS','KXNFLRSHYDS','KXNFLPASSYDS'): continue
        if r.get('rej') and 'minutes' in r['rej']: pass
        py=min(r['raw_p'],r['p']); pn=1-max(r['raw_p'],r['p'])
    for side,p in (('yes',py),('no',pn)):
        if p>=0.85: cands.append((r,side,p))
print('cands',len(cands))
ts=list({c[0]['ticker'] for c in cands}); M={}
for i in range(0,len(ts),80):
    s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(ts[i:i+80])+'&limit=100')
    for m in j.get('markets') or []: M[m['ticker']]=m
out=[]
for r,side,p in cands:
    m=M.get(r['ticker'])
    if not m or m.get('status')!='active': continue
    ya=float(m.get('yes_ask_dollars') or 0); yb=float(m.get('yes_bid_dollars') or 0)
    ask=ya if side=='yes' else (round(1-yb,4) if yb>0 else 0)
    sz=float(m.get('yes_ask_size_fp') or 0) if side=='yes' else float(m.get('yes_bid_size_fp') or 0)
    if ask<=0 or ask>=0.99 or sz<10: continue
    st=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00'))
    mins=(st-NOW).total_seconds()/60
    if mins<30: continue
    d=dict(r); d.update(side=side,p=p,ask_now=ask,price=ask,ask_size=sz,mins_to_start=mins,leg=('NOT: ' if side=='no' else '')+r['leg'],kind=r['kind'],title=m.get('title'),yes_sub=m.get('yes_sub_title'),no_sub=m.get('no_sub_title'))
    out.append(d)
json.dump(out,open('safe47/pool.json','w'),indent=1,default=str)
print(len(out)); print(collections.Counter((c['sport'],c['series']) for c in out))
