# scout id 290: is the Kalshi combo RFQ markup lower near tip? Kalshi help center: RFQ quotes; "combos built well before the event starts" can have fewer participants quoting. Markup = fill_yes_price / product(leg side_ask) on our real filled combos, vs hours from fill to earliest leg tip; OLS with #289 controls. read-only, exploratory.
import json, math, numpy as np
from datetime import datetime, timezone, timedelta
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
def ts(v):
    if v is None: return None
    try:
        if isinstance(v,(int,float)): return float(v)/(1000 if v>1e11 else 1)
        s=str(v).replace('Z','+00:00')
        d=datetime.fromisoformat(s)
        if d.tzinfo is None: d=d.replace(tzinfo=timezone(timedelta(hours=-8)))
        return d.timestamp()
    except Exception: return None
fill={};G={}
for l in open('data/real_kalshi_combos.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('row_type')=='leg_grades':
        if x.get('graded_complete') and x.get('ticket_type')=='combo': G[x['ticker']]=x
    else:
        tk=x.get('ticker'); fp=x.get('fill_yes_price')
        if tk and isinstance(fp,(int,float)) and 0<fp<1:
            ft=next((ts(x.get(k)) for k in ('ts_pt','fill_ts_utc','fill_time_utc','executed_ts','accept_ts_utc') if ts(x.get(k))),None)
            tip=ts(x.get('earliest_tip_pt'))
            fill[tk]=(fp,ft,tip)
need=set(g.get('market_ticker') for x in G.values() for g in x['legs'])
tipmap={}
for l in open('research/forward_tracker/log.jsonl'):
    i=l.find('"ticker":"')
    if i<0: continue
    tk=l[i+10:l.find('"',i+10)]
    if tk in need and tk not in tipmap:
        try: tipmap[tk]=ts(json.loads(l).get('tip'))
        except Exception: pass
P('leg tickers needed',len(need),'with tracker tip',len(tipmap))
R=[];miss=0
for tk,x in G.items():
    L=x['legs']
    if tk not in fill or not L or any(not isinstance(g.get('side_ask'),(int,float)) for g in L): continue
    fp,ft,_=fill[tk]
    tips=[tipmap.get(g.get('market_ticker')) for g in L]; tips=[t for t in tips if t]
    tip=min(tips) if len(tips)>=0.5*len(L) and tips else None
    if ft is None or tip is None: miss+=1; continue
    A=math.prod(g['side_ask'] for g in L)
    R.append(dict(y=math.log(fp/A),lead=(tip-ft)/3600,n=len(L),lp=math.log(A),no=float(np.mean([g.get('side')=='no' for g in L])),ma=float(np.mean([g['side_ask'] for g in L]))))
P('tickets with fill time and earliest tip:',len(R),'missing times:',miss)
lead=np.array([r['lead'] for r in R]); y=np.array([r['y'] for r in R])
P('lead hours: min %.1f median %.1f max %.1f'%(lead.min(),np.median(lead),lead.max()))
for lo,hi in [(-99,0),(0,1),(1,3),(3,8),(8,99)]:
    m=(lead>lo)&(lead<=hi)
    if m.sum()>=4: P(f'  lead {lo}..{hi}h n={m.sum()} geo-mean markup {math.exp(y[m].mean()):.2f} median legs {np.median([R[i]["n"] for i in np.where(m)[0]]):.0f} median NO share {np.median([R[i]["no"] for i in np.where(m)[0]]):.2f}')
X=np.array([[1,min(max(r['lead'],-2),24),r['n'],r['lp'],r['no'],r['ma']] for r in R])
b,*_=np.linalg.lstsq(X,y,rcond=None); e=y-X@b; s2=e@e/(len(y)-X.shape[1]); se=np.sqrt(np.diag(s2*np.linalg.inv(X.T@X)))
for nm,bb,ss in zip(['const','lead_h(clip -2..24)','n_legs','log_product','no_share','mean_ask'],b,se): P(f'  {nm:20s} coef {bb:+.4f} se {ss:.4f} t {bb/ss:+.2f}')
open('research/web_scout/scout290_combo_markup_by_lead.out.txt','w').write('\n'.join(out)+'\n')
