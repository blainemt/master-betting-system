import json, numpy as np, pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
F='/workspace/master-betting/research/forward_tracker/'; G='/workspace/master-betting/research/model_continuous/grok_dec09_scoring/'
res={}
for ln in open(F+'results.jsonl'):
    try: r=json.loads(ln)
    except ValueError: continue
    if r.get('result') in ('yes','no'): res[r['ticker']]=r['result']
for k,v in json.load(open(G+'dec09_results.json'))['results'].items():
    if v['status']=='finalized' and v['result'] in ('yes','no'): res[k]=v['result']
lo=datetime(2026,12,3,tzinfo=PT); hi=datetime(2026,12,10,tzinfo=PT); legs={}
with open(F+'log.jsonl') as fh:
    for ln in fh:
        if '"tip":"2026-12-' not in ln: continue
        try: r=json.loads(ln)
        except ValueError: continue
        if r.get('sport') not in ('ncaab','nhl'): continue
        try: tip=datetime.fromisoformat(r['tip']).astimezone(PT); la=datetime.fromisoformat(r['logged_at']).astimezone(PT)
        except Exception: continue
        if not(lo<=tip<hi) or la>=tip: continue
        k=r['leg']
        if k not in legs or r['logged_at']>=legs[k]['logged_at']: legs[k]=r
rows=[]
for r in legs.values():
    rs=res.get(r['ticker'])
    if rs is None or r.get('bid') is None: continue
    p=r.get('cal_p') if r.get('cal_p') is not None else r.get('model_p')
    rows.append(dict(date=datetime.fromisoformat(r['tip']).astimezone(PT).strftime('%Y-%m-%d'),sport=r['sport'],market=r['market'],side=r['side'],game=str(r['game_id']),ask=r['ask'],bid=r['bid'],p=p,y=int(rs==r['side'])))
df=pd.DataFrame(rows); df['w']=df.ask-df.bid; df['mid']=(df.ask+df.bid)/2
b=df[(df.ask>=.90)&(df.ask<=.95)&(df.bid>0)]
T=b[b.w<=.05+1e-9]; W=b[(b.w>.05+1e-9)&(b.w<=.30+1e-9)]
print('universe',len(df),'band',len(b),'T',len(T),'W',len(W))
def cl(s,fn,B=5000):
    keys=s.groupby(['date','game']).indices; ks=list(keys); rng=np.random.default_rng(20261209); idx=[keys[k] for k in ks]
    vals=[]
    for _ in range(B):
        ii=np.concatenate([idx[i] for i in rng.integers(0,len(ks),len(ks))]); vals.append(fn(s.iloc[ii]))
    return [float(np.percentile(vals,2.5)),float(np.percentile(vals,97.5))]
def rep(s,name):
    if len(s)<10: return dict(name=name,n=len(s))
    o=dict(name=name,n=len(s),games=int(s.groupby(['date','game']).ngroups),hit=float(s.y.mean()),ask=float(s.ask.mean()),mid=float(s.mid.mean()),p=float(s.p.mean()),
      y_minus_ask=float((s.y-s.ask).mean()),y_minus_ask_ci=cl(s,lambda z:(z.y-z.ask).mean()),y_minus_mid=float((s.y-s.mid).mean()),y_minus_mid_ci=cl(s,lambda z:(z.y-z.mid).mean()))
    bs=lambda z,c:((z[c]-z.y)**2).mean()
    o['brier']=dict(ask=float(bs(s,'ask')),mid=float(bs(s,'mid')),p=float(bs(s,'p')))
    for a,c in (('mid','ask'),('p','ask'),('p','mid')):
        f=lambda z,a=a,c=c:bs(z,a)-bs(z,c); o[f'brier_{a}_minus_{c}']=[float(f(s)),cl(s,f)]
    return o
out=[rep(T,'T tight book (spread<=.05), ask .90-.95'),rep(W,'W wide book (.05<spread<=.30), ask .90-.95')]
for (m,sd),g in T.groupby(['market','side']):
    if len(g)>=40: out.append(rep(g,f'T {m}/{sd}'))
for dt,g in T.groupby('date'): out.append(rep(g,f'T date {dt}'))
json.dump(out,open('results.json','w'),indent=1)
for o in out:
    if o['n']>=10: print(o['name'],o['n'],o['games'],'hit %.3f ask %.3f mid %.3f p %.3f | y-ask %+.3f %s | y-mid %+.3f %s'%(o['hit'],o['ask'],o['mid'],o['p'],o['y_minus_ask'],[round(x,3) for x in o['y_minus_ask_ci']],o['y_minus_mid'],[round(x,3) for x in o['y_minus_mid_ci']]))
    else: print(o)
print(out[0]['brier'],out[0]['brier_mid_minus_ask'],out[0]['brier_p_minus_ask'],out[0]['brier_p_minus_mid'])
