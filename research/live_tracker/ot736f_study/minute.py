import json,datetime as dt,sys
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
C=json.load(open('candles_1m.json'))
D=json.load(open('now_2126.json'))
def price_prob(yb,ya,last,side):
    ymid=None
    if yb is not None and ya is not None:
        if yb>0 and ya>0 and ya<1: ymid=(yb+ya)/2
        elif yb<=0 and 0<ya<=0.20:
            ymid = last if (last and 0<last<=ya) else ya/2
        elif ya>=1 and yb>=0.95: ymid=(yb+1)/2
    if ymid is None and last and last>0: ymid=last
    if ymid is None: return None
    return ymid if side=='yes' else 1-ymid
def state(lt,T):
    best=None
    for c in C[lt]['body'].get('candlesticks',[]):
        if c['end_period_ts']<=T: best=c
        else: break
    if best is None: return None
    f=lambda v: float(v) if v not in (None,'') else None
    pr=best.get('price',{})
    return f(best['yes_bid'].get('close_dollars')),f(best['yes_ask'].get('close_dollars')),f(pr.get('close_dollars',pr.get('previous_dollars')))
def fl(v): return float(v) if v not in (None,'') else None
mode=sys.argv[1] if len(sys.argv)>1 else 'tracker'
for tk,c in D['combos'].items():
  if not tk.endswith(('OT736F','OXWOEE','PKOKQD')): continue
  print('\n###',tk[-6:])
  T0=int(dt.datetime(2026,12,15,20,40,tzinfo=PT).timestamp())
  for k in range(0,50):
    T=T0+60*k+59
    prod=1; lost=False; det=[]
    for s in c['mve_selected_legs']:
        lt=s['market_ticker']; m=D['legs'].get(lt) or {}
        res=m.get('result')
        # settlement time unknown; treat finalized as settled only if quotes are 0/1
        q=state(lt,T)
        if q is None: p=None
        else:
            yb,ya,last=q
            if res in ('yes','no') and (ya is None or ya>=1) and (yb is None or yb<=0):
                p = 1.0 if res==s['side'] else 0.0
            else:
                p=price_prob(yb,ya,last,s['side'])
                if mode=='box' and 'WSHDAL' in lt and T>=int(dt.datetime(2026,12,16,5,19,31,tzinfo=dt.timezone.utc).timestamp()):
                    p=1.0
        if p is None: det.append((lt,'?')); continue
        if p==0: lost=True
        prod*=p
    hm=dt.datetime.fromtimestamp(T-59,PT).strftime('%H:%M')
    print(hm, 'LOST' if lost else f'{100*prod:.3f}%', end=' | ')
  print()
