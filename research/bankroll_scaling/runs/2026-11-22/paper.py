import json,sys
sys.path.insert(0,'.')
from kenv import req
P='/workspace/master-betting/data/paper_trial_2026-11-06_to_2026-12-05/rolling_50_100/'
out={}
def grade(legs,name):
    tk=[l['ticker'] for l in legs]; R={}
    s,j=req('GET','/trade-api/v2/markets?tickers='+','.join(tk)+'&limit=100')
    for m in j.get('markets',[]): R[m['ticker']]=m.get('result')
    rows=[(l['ticker'],l.get('side','yes'),R.get(l['ticker'])) for l in legs]
    h=sum(1 for t,s_,r in rows if r==s_); miss=[(t,s_) for t,s_,r in rows if r in('yes','no') and r!=s_]; pend=[t for t,s_,r in rows if r not in('yes','no')]
    print(name,len(rows),'hit',h,'miss',miss,'pend',pend); out[name]=dict(n=len(rows),hit=h,miss=miss,pend=pend)
d=json.load(open(P+'routine_tickets_2026-11-21.json'))
for t in d['tickets']: grade(t['legs'],t['tag'])
c=json.load(open(P+'2026-11-21.json'))['candidate']; grade([dict(ticker=l['ticker'],side='yes') for l in c['legs']],'codex_r62_2026-11-21')
json.dump(out,open('paper_graded.json','w'),indent=1)
