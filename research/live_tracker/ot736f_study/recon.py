import json,datetime as dt
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
C=json.load(open('candles_1m.json'))
D=json.load(open('now_2126.json'))
def ts(h,m):
    return int(dt.datetime(2026,12,15,h,m,tzinfo=PT).timestamp())
def quote(lt,t):
    cs=C[lt]['body'].get('candlesticks',[])
    best=None
    for c in cs:
        if c['end_period_ts']<=t: best=c
        else: break
    if best is None: return None
    f=lambda k: (lambda v: float(v) if v not in (None,'') else None)((best.get(k) or {}).get('close_dollars'))
    return f('yes_bid'),f('yes_ask'),best['end_period_ts']
def p_no_tracker(yb,ya,last=None):
    # mirror compute.price_prob for side no
    ymid=None
    if yb is not None and ya is not None:
        if yb>0 and ya>0 and ya<1: ymid=(yb+ya)/2
        elif yb<=0 and 0<ya<=0.20:
            ymid = last if (last and 0<last<=ya) else ya/2
        elif ya>=1 and yb>=0.95: ymid=(yb+1)/2
    if ymid is None: return None
    return 1-ymid
times=[(17,26),(20,45),(20,48),(20,54),(20,59),(21,6),(21,13),(21,22),(21,26)]
res={}
for tk,c in D['combos'].items():
    name=tk[-6:]
    print('\n###',name)
    for h,m in times:
        t=ts(h,m)+59
        prod=1.0; miss=0; rows=[]
        for s in c['mve_selected_legs']:
            lt=s['market_ticker']; q=quote(lt,t)
            m_=D['legs'].get(lt) or {}
            if q is None: miss+=1; continue
            yb,ya,_=q
            p=p_no_tracker(yb,ya) if s['side']=='no' else (None if p_no_tracker(yb,ya) is None else 1-p_no_tracker(yb,ya))
            if p is None: miss+=1; continue
            prod*=p; rows.append((lt,s['side'],yb,ya,p))
        res[(name,(h,m))]=rows
        print(f'{h:02d}:{m:02d} product {100*prod:.3f}%  unpriced {miss}')
json.dump({f'{k[0]}|{k[1][0]:02d}{k[1][1]:02d}':v for k,v in res.items()},open('recon_legs.json','w'))
