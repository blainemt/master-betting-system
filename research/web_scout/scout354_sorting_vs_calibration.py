# scout354: sorting vs calibration (after Krishnan et al. arXiv 2612.19068): Murphy decomposition of cal_p vs Kalshi mid, walk-forward isotonic, within-game error correlation. Read-only, exploratory. Loader copied from scout349.
import json, math, numpy as np
from datetime import datetime
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
T=lambda s: datetime.fromisoformat(s.replace('Z','+00:00'))
res={}
for l in open('research/forward_tracker/results.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('status') in ('finalized','settled') and x.get('result') in ('yes','no'): res[x['ticker']]=x['result']
last={}
for l in open('research/forward_tracker/log.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('src')!='live' or x.get('cal_p') is None or x.get('ticker') not in res: continue
    try: lead=(T(x['tip'])-T(x['logged_at'])).total_seconds()/3600
    except: continue
    if lead<0 or lead>3: continue
    k=x['leg']
    if k not in last or x['logged_at']>last[k]['logged_at']: last[k]=x
rows=[]
for k,x in last.items():
    rows.append(dict(sport=x['sport'],market=x['market'],cm=x.get('cal_method'),cal_n=x.get('cal_n'),date=x['tip'][:10],game=x.get('game_id') or x.get('event'),
      p=min(max(float(x['cal_p']),0.005),0.995),y=1 if res[x['ticker']]==x['side'] else 0,ask=x.get('ask'),bid=x.get('bid')))
P('legs',len(rows))
lg=lambda p: math.log(p/(1-p))
def fit(X,y,lam=1.0):
    th=np.array([0.0,1.0])
    for _ in range(40):
        q=1/(1+np.exp(-(th[0]+th[1]*X)))
        g=np.array([np.sum(q-y),np.sum((q-y)*X)])+lam*(th-[0,1])
        v=q*(1-q); H=np.array([[v.sum(),(v*X).sum()],[(v*X).sum(),(v*X*X).sum()]])+lam*np.eye(2)
        st=np.linalg.solve(H,g); th=th-st
        if np.abs(st).max()<1e-8: break
    return th
def ll(p,y): p=min(max(p,1e-4),1-1e-4); return -(y*math.log(p)+(1-y)*math.log(1-p))

def cse(sel,key):
    g={}
    for o in sel: g.setdefault(o['game'],[]).append(o['y']-o[key])
    gv=np.array([sum(v) for v in g.values()]); return math.sqrt(len(gv)*np.var(gv))/len(sel)
for r in rows:
    r['mid']=min(max((float(r['ask'])+float(r['bid']))/2,0.005),0.995) if r['ask'] is not None and r['bid'] is not None else None
rows=[r for r in rows if r['mid'] is not None]
P('legs with mid',len(rows),'dates',min(r['date'] for r in rows),max(r['date'] for r in rows))
def murphy(q,k,nb=20):
    p=np.array([o[k] for o in q]); y=np.array([o['y'] for o in q]); yb=y.mean()
    edges=np.quantile(p,np.linspace(0,1,nb+1)); b=np.clip(np.searchsorted(edges,p,side='right')-1,0,nb-1)
    rel=res_=0.0
    for i in range(nb):
        m=b==i
        if m.sum()==0: continue
        rel+=m.sum()*(p[m].mean()-y[m].mean())**2; res_+=m.sum()*(y[m].mean()-yb)**2
    return np.mean((p-y)**2), rel/len(p), res_/len(p), yb*(1-yb)
P('(a) Murphy decomposition, 20 quantile bins: Brier / reliability(lower better) / resolution(higher better) / uncertainty')
for sp in ['ALL']+sorted(set(r['sport'] for r in rows)):
    q=rows if sp=='ALL' else [r for r in rows if r['sport']==sp]
    if len(q)<300: continue
    for k in ('p','mid'):
        B,REL,RES,U=murphy(q,k); P(f"  {sp:6s} n {len(q):5d} {k:4s} brier {B:.4f} rel {REL:.4f} res {RES:.4f} unc {U:.4f}")
def pav(x,y):
    o=np.argsort(x); xs=x[o]; ys=y[o].astype(float); blocks=[[ys[0],1,xs[0]]]
    for i in range(1,len(xs)):
        blocks.append([ys[i],1,xs[i]])
        while len(blocks)>1 and blocks[-2][0]/blocks[-2][1]>blocks[-1][0]/blocks[-1][1]:
            a=blocks.pop(); blocks[-1][0]+=a[0]; blocks[-1][1]+=a[1]; blocks[-1][2]=a[2]
    ux=np.array([b[2] for b in blocks]); uy=np.array([b[0]/b[1] for b in blocks]); return ux,uy
def apply(ux,uy,p):
    i=np.clip(np.searchsorted(ux,p,side='left'),0,len(ux)-1); return np.clip(uy[i],0.01,0.99)
dates=sorted(set(r['date'] for r in rows)); recs=[]
for d in dates[5:]:
    te=[r for r in rows if r['date']==d]
    for sp in set(r['sport'] for r in te):
        tr=[r for r in rows if r['date']<d and r['sport']==sp]
        if len(tr)<300: continue
        ux,uy=pav(np.array([r['p'] for r in tr]),np.array([r['y'] for r in tr]))
        for r in te:
            if r['sport']!=sp: continue
            o=dict(r); o['iso']=float(apply(ux,uy,np.array([r['p']]))[0]); recs.append(o)
P('(b) walk-forward isotonic recal of cal_p per sport (expanding window); share of cal->mid Brier gap closed')
for sp in ['ALL']+sorted(set(o['sport'] for o in recs)):
    q=recs if sp=='ALL' else [o for o in recs if o['sport']==sp]
    if len(q)<200: continue
    b={k:np.mean([(o[k]-o['y'])**2 for o in q]) for k in ('p','iso','mid')}
    gap=b['p']-b['mid']; sh=(b['p']-b['iso'])/gap if abs(gap)>1e-6 else float('nan')
    P(f"  {sp:6s} n {len(q):5d} brier cal {b['p']:.4f} iso {b['iso']:.4f} mid {b['mid']:.4f} gap closed {sh:+.2f}")
    h=[o for o in q if o['iso']>=0.80]; h2=[o for o in q if o['p']>=0.80]
    if len(h)>=50: P(f"         iso>=0.80 n {len(h)} hit-iso {np.mean([o['y']-o['iso'] for o in h]):+.4f} (se {cse(h,'iso'):.4f}) | cal>=0.80 n {len(h2)} hit-cal {np.mean([o['y']-o['p'] for o in h2]):+.4f} (se {cse(h2,'p'):.4f})")
P('(c) wrong together: within-game residual correlation, legs with p>=0.80 and p-mid>=0.03 (model likes more than market)')
def icc(q,k):
    g={}
    for o in q: g.setdefault(o['game'],[]).append(o['y']-o[k])
    num=0.0; npair=0; v=np.var([o['y']-o[k] for o in q])
    for e in g.values():
        if len(e)<2: continue
        s=sum(e); num+=(s*s-sum(x*x for x in e)); npair+=len(e)*(len(e)-1)
    return (num/npair)/v if npair else float('nan'), npair//2
for lab,flt in (('model-favored',lambda o:o['p']>=0.80 and o['p']-o['mid']>=0.03),('agree',lambda o:o['p']>=0.80 and abs(o['p']-o['mid'])<0.03),('all p>=0.80',lambda o:o['p']>=0.80)):
    q=[o for o in rows if flt(o)]
    if len(q)<100: continue
    ic,np_=icc(q,'p'); im,_=icc(q,'mid')
    fail=[o for o in q if o['y']==0]
    P(f"  {lab:14s} n {len(q):5d} pairs {np_:6d} resid corr vs cal {ic:+.3f} vs mid {im:+.3f} hit {np.mean([o['y'] for o in q]):.3f} mean cal {np.mean([o['p'] for o in q]):.3f} mean mid {np.mean([o['mid'] for o in q]):.3f}")
open('research/web_scout/scout354_sorting_vs_calibration.out.txt','w').write('\n'.join(out)+'\n')
P('(d) model-favored legs (p>=0.80, p-mid>=0.03): hit vs cal and vs mid, game-clustered se, by date half and sport')
mf=[o for o in rows if o['p']>=0.80 and o['p']-o['mid']>=0.03]
half=sorted(set(o['date'] for o in rows))[len(set(o['date'] for o in rows))//2]
for lab,q in (('all',mf),('H1 <'+half,[o for o in mf if o['date']<half]),('H2 >='+half,[o for o in mf if o['date']>=half]))+tuple((sp,[o for o in mf if o['sport']==sp]) for sp in sorted(set(o['sport'] for o in mf))):
    if len(q)<30: continue
    ng=len(set(o['game'] for o in q)); top=sorted([sum(1 for o in q if o['game']==g) for g in set(o['game'] for o in q)],reverse=True)
    P(f"  {lab:14s} n {len(q):5d} games {ng:4d} top5-game share {sum(top[:5])/len(q):.2f} hit {np.mean([o['y'] for o in q]):.3f} hit-cal {np.mean([o['y']-o['p'] for o in q]):+.4f} (se {cse(q,'p'):.4f}) hit-mid {np.mean([o['y']-o['mid'] for o in q]):+.4f} (se {cse(q,'mid'):.4f}) hit-ask {np.mean([o['y']-float(o['ask']) for o in q]):+.4f}")
open('research/web_scout/scout354_sorting_vs_calibration.out.txt','w').write('\n'.join(out)+'\n')
