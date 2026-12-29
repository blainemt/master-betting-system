
import json,collections,re
rows=[]
def walk(rec, ts):
    if not isinstance(rec,dict): return
    # sets format
    ss=rec.get('sets') or []
    if isinstance(ss,dict): ss=list(ss.values())
    for s in ss:
        walk(s, ts)
    legs=rec.get('legs')
    if isinstance(legs,dict): legs=list(legs.values())
    asks=rec.get('asks') or {}
    mp=rec.get('model_p') if isinstance(rec.get('model_p'),dict) else {}
    if isinstance(legs,list):
        for L in legs:
            if isinstance(L,dict):
                t=L.get('ticker'); a=L.get('ask_at_place', L.get('live_ask', L.get('ask'))); side=str(L.get('side','yes')).lower(); p=L.get('cal_use', L.get('cal_p', L.get('cons_p', L.get('model_p'))))
                b=L.get('bid_at_place', L.get('live_bid', L.get('bid')))
            else:
                t=L; a=asks.get(L); side='yes'; p=mp.get(L); b=None
            if t and isinstance(a,(int,float)):
                rows.append(dict(ts=ts,ticker=t,side=side,ask=a,bid=b,p=p))
for l in open('research/bankroll_scaling/safe_leg_requote_log.jsonl'):
    try: d=json.loads(l)
    except: continue
    walk(d, d.get('ts_pt') or d.get('ts_rfq'))
# first logged appearance per ticker+side
first={}
for r in sorted(rows,key=lambda r:str(r['ts'])):
    k=(r['ticker'],r['side'])
    if k not in first: first[k]=r
print('rows',len(rows),'distinct',len(first))
c=collections.Counter(); sides=collections.Counter(); b=collections.Counter()
for r in first.values():
    c[r['ticker'].split('-')[0]]+=1; sides[r['side']]+=1
    a=r['ask']; b['>=0.90' if a>=0.9 else '0.75-0.90' if a>=0.75 else '<0.75']+=1
print(c.most_common(15)); print(sides); print(b)
dates=collections.Counter(str(r['ts'])[:10] for r in first.values()); print(sorted(dates.items()))
json.dump(list(first.values()), open('/tmp/ms_h13_legs.json','w'))


