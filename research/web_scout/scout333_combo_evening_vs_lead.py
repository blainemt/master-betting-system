# scout id 333: separate #332 (evening fills cost more) from #290 (last hour before first tip costs more). Same tickets with fill time + earliest leg tip; OLS with both terms + #289 controls. read-only, exploratory.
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
    d=datetime.fromtimestamp(ft,timezone(timedelta(hours=-8)))
    R.append(dict(ev=float(d.hour>=16),tiph=datetime.fromtimestamp(tip,timezone(timedelta(hours=-8))).hour,y=math.log(fp/A),lead=(tip-ft)/3600,n=len(L),lp=math.log(A),no=float(np.mean([g.get('side')=='no' for g in L])),ma=float(np.mean([g['side_ask'] for g in L]))))
P('tickets with fill time and earliest tip:',len(R),'missing times:',miss)
lead=np.array([r['lead'] for r in R]); y=np.array([r['y'] for r in R])
P('lead hours: min %.1f median %.1f max %.1f'%(lead.min(),np.median(lead),lead.max()))
for lo,hi in [(-99,0),(0,1),(1,3),(3,8),(8,99)]:
    m=(lead>lo)&(lead<=hi)
    if m.sum()>=4: P(f'  lead {lo}..{hi}h n={m.sum()} geo-mean markup {math.exp(y[m].mean()):.2f} median legs {np.median([R[i]["n"] for i in np.where(m)[0]]):.0f} median NO share {np.median([R[i]["no"] for i in np.where(m)[0]]):.2f}')
ev=np.array([r['ev'] for r in R])
P('corr(evening, lead) %.3f'%np.corrcoef(ev,lead)[0,1])
for e_ in (0,1):
    for lo,hi in [(-99,1),(1,99)]:
        m=(ev==e_)&(lead>lo)&(lead<=hi)
        if m.sum()>=3: P(f'  evening={e_} lead {lo}..{hi}h n={m.sum()} geo-mean markup {math.exp(y[m].mean()):.2f}')
        else: P(f'  evening={e_} lead {lo}..{hi}h n={m.sum()}')
def ols(cols,names):
    X=np.array([[1]+[c(r) for c in cols] for r in R])
    b,*_=np.linalg.lstsq(X,y,rcond=None); e=y-X@b; s2=e@e/(len(y)-X.shape[1]); se=np.sqrt(np.diag(s2*np.linalg.inv(X.T@X)))
    P('  model: '+', '.join(f'{nm} {bb:+.3f} (t {bb/ss:+.2f})' for nm,bb,ss in zip(['const']+names,b,se))+f'; R2 {1-e@e/((y-y.mean())@(y-y.mean())):.3f}')
ctl=[lambda r:r['n'],lambda r:r['lp'],lambda r:r['no']]; cn=['n_legs','log_product','no_share']
ols([lambda r:r['ev']]+ctl,['evening']+cn)
ols([lambda r:min(max(r['lead'],-2),24)]+ctl,['lead_h']+cn)
ols([lambda r:r['ev'],lambda r:min(max(r['lead'],-2),24)]+ctl,['evening','lead_h']+cn)
ols([lambda r:r['ev'],lambda r:float(r['lead']<=1)]+ctl,['evening','lead<=1h']+cn)
open('research/web_scout/scout333_combo_evening_vs_lead.out.txt','w').write('\n'.join(out)+'\n')
