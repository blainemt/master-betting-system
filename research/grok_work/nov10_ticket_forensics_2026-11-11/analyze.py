import json,re,math,random
from collections import defaultdict
import numpy as np
L=json.load(open('selected_legs.json')); S=json.load(open('kalshi_leg_settlements.json'))
rows=[]
for l in L:
    s=S.get(l['ticker'],{}); r=s.get('result')
    if r not in ('yes','no'): continue
    y=1 if r==l['side'] else 0
    m=re.match(r'[A-Z0-9]+-(\d\d[A-Z]{3}\d\d[A-Z]+)',l['ticker'])
    game=m.group(1) if m else l['event']
    mk=l['mid'] if l['mid'] else l['price']
    rows.append(dict(l,y=y,game=game,mkt=min(max(mk,0.01),0.99)))
print('graded pregame selected legs',len(rows),'games',len({r['game'] for r in rows}),'dates',sorted({r['date'] for r in rows}))
def ll(p,y): p=np.clip(p,1e-4,1-1e-4); return -(y*np.log(p)+(1-y)*np.log(1-p))
def boot_diff(a,b,y,g,B=4000,seed=0):
    # cluster bootstrap by game; returns mean diff (a-b) LL and 95% CI
    rng=np.random.default_rng(seed); gs=sorted(set(g)); idx=defaultdict(list)
    for i,x in enumerate(g): idx[x].append(i)
    d=ll(a,y)-ll(b,y); out=[]
    for _ in range(B):
        pick=rng.choice(len(gs),len(gs)); ii=np.concatenate([idx[gs[k]] for k in pick]); out.append(d[ii].mean())
    return d.mean(),np.percentile(out,2.5),np.percentile(out,97.5)
def wilson(k,n,z=1.96):
    if n==0: return (float('nan'),)*2
    ph=k/n; den=1+z*z/n; c=(ph+z*z/(2*n))/den; h=z*math.sqrt(ph*(1-ph)/n+z*z/(4*n*n))/den; return c-h,c+h
def ece(p,y,bins):
    e=0
    for lo,hi in bins:
        m=(p>=lo)&(p<hi)
        if m.sum(): e+=m.sum()/len(p)*abs(p[m].mean()-y[m].mean())
    return e
res={}
# 1. claimed-prob reliability (all legs; claimed = model p if present else market)
bins=[(0,.6),(.6,.7),(.7,.8),(.8,.9),(.9,.95),(.95,1.01)]
print('\n== all selected legs: claimed prob (model if present else market) ==')
cl=np.array([r['p'] if r['p'] is not None else r['mkt'] for r in rows]); Y=np.array([r['y'] for r in rows])
tab=[]
for lo,hi in bins:
    m=(cl>=lo)&(cl<hi); n=int(m.sum()); k=int(Y[m].sum())
    if n: lo_,hi_=wilson(k,n); tab.append((lo,hi,n,k,round(cl[m].mean(),3),round(k/n,3),round(lo_,3),round(hi_,3))); print(tab[-1])
res['claimed_reliability']=tab
# 2. model-p legs: model vs market
M=[r for r in rows if r['p'] is not None]
p=np.array([r['p'] for r in M]); q=np.array([r['mkt'] for r in M]); y=np.array([r['y'] for r in M]); g=[r['game'] for r in M]
print('\n== legs with model p: n',len(M),'games',len(set(g)))
print('mean model p %.4f  mean market %.4f  hit %.4f'%(p.mean(),q.mean(),y.mean()))
lo_,hi_=wilson(int(y.sum()),len(y)); print('hit Wilson CI %.3f-%.3f'%(lo_,hi_))
print('LL model %.4f market %.4f | Brier model %.4f market %.4f'%(ll(p,y).mean(),ll(q,y).mean(),((p-y)**2).mean(),((q-y)**2).mean()))
d=boot_diff(p,q,y,g); print('dLL model-market %.4f CI %.4f..%.4f'%d)
print('ECE model %.4f market %.4f'%(ece(p,y,bins),ece(q,y,bins)))
res['model_legs']=dict(n=len(M),games=len(set(g)),mean_p=p.mean(),mean_mkt=q.mean(),hit=y.mean(),hit_ci=(lo_,hi_),LL_model=ll(p,y).mean(),LL_mkt=ll(q,y).mean(),
    brier_model=((p-y)**2).mean(),brier_mkt=((q-y)**2).mean(),dLL=d,ece_model=ece(p,y,bins),ece_mkt=ece(q,y,bins))
print('-- by model bucket')
tb=[]
for lo,hi in bins:
    m=(p>=lo)&(p<hi); n=int(m.sum())
    if n: k=int(y[m].sum()); w=wilson(k,n); tb.append((lo,hi,n,round(p[m].mean(),3),round(q[m].mean(),3),round(k/n,3),round(w[0],3),round(w[1],3))); print(tb[-1])
res['model_bucket']=tb
print('-- by gap (model - market)')
gap=p-q; tg=[]
for lo,hi in [(-1,0),(0,.05),(.05,.10),(.10,.15),(.15,1)]:
    m=(gap>=lo)&(gap<hi); n=int(m.sum())
    if n: k=int(y[m].sum()); w=wilson(k,n); tg.append((lo,hi,n,round(p[m].mean(),3),round(q[m].mean(),3),round(k/n,3),round(w[0],3),round(w[1],3))); print(tg[-1])
res['gap_bucket']=tg
print('-- by sport series family')
fam=defaultdict(list)
for i,r in enumerate(M):
    s=r['series']; f='NHL' if 'NHL' in s else 'NBA' if 'NBA' in s else 'NFL' if 'NFL' in s else 'CBB' if 'NCAAMB' in s else 'CFB' if 'NCAAF' in s else s
    kind='prop' if any(x in s for x in ['PTS','REB','AST','3PT','PRA','GOAL','SOG','YDS','TD','STL','BLK','SAVES']) else 'line'
    fam[f+'_'+kind].append(i)
tf=[]
for k,ii in sorted(fam.items()):
    ii=np.array(ii); w=wilson(int(y[ii].sum()),len(ii))
    tf.append((k,len(ii),round(p[ii].mean(),3),round(q[ii].mean(),3),round(y[ii].mean(),3),round(w[0],3),round(w[1],3))); print(tf[-1])
res['family']=tf
# 3. OOS time-ordered amendments
dates=sorted({r['date'] for r in M}); D=np.array([r['date'] for r in M])
lg=lambda x: np.log(np.clip(x,1e-4,1-1e-4)/(1-np.clip(x,1e-4,1-1e-4)))
sig=lambda z:1/(1+np.exp(-z))
def fit_w(pp,qq,yy):
    ws=np.linspace(0,1,101); return ws[np.argmin([ll(sig(lg(qq)+w*(lg(pp)-lg(qq))),yy).mean() for w in ws])]
def fit_c(pp,qq,yy):
    cs=np.linspace(0,.3,61); return cs[np.argmin([ll(np.minimum(pp,qq+c),yy).mean() for c in cs])]
oos=dict(blend=[],cap=[]); test_mask=np.zeros(len(M),bool); pb=np.full(len(M),np.nan); pc=np.full(len(M),np.nan)
print('\n== expanding-window OOS (train dates < test date, min 100 train legs)')
for dt in dates:
    tr=D<dt; te=D==dt
    if tr.sum()<100 or te.sum()==0: continue
    w=fit_w(p[tr],q[tr],y[tr]); c=fit_c(p[tr],q[tr],y[tr])
    pb[te]=sig(lg(q[te])+w*(lg(p[te])-lg(q[te]))); pc[te]=np.minimum(p[te],q[te]+c); test_mask|=te
    print(dt,'train',int(tr.sum()),'test',int(te.sum()),'w=%.2f c=%.3f'%(w,c),'LL model %.4f mkt %.4f blend %.4f cap %.4f'%(ll(p[te],y[te]).mean(),ll(q[te],y[te]).mean(),ll(pb[te],y[te]).mean(),ll(pc[te],y[te]).mean()))
    oos['blend'].append((dt,int(tr.sum()),int(te.sum()),float(w))); oos['cap'].append((dt,float(c)))
tm=test_mask; gt=[g[i] for i in np.where(tm)[0]]
print('pooled OOS n',tm.sum(),'games',len(set(gt)))
for name,a in [('model',p),('market',q),('blend',pb),('cap',pc)]:
    print(' %-6s LL %.4f Brier %.4f ECE %.4f'%(name,ll(a[tm],y[tm]).mean(),((a[tm]-y[tm])**2).mean(),ece(a[tm],y[tm],bins)))
cmp={}
for a,b,nm in [(pb,p,'blend-model'),(pc,p,'cap-model'),(pb,q,'blend-market'),(pc,q,'cap-market'),(p,q,'model-market')]:
    d=boot_diff(a[tm],b[tm],y[tm],gt); cmp[nm]=d; print(' dLL %-13s %.4f CI %.4f..%.4f'%(nm,*d))
res['oos']=dict(folds=oos,n=int(tm.sum()),games=len(set(gt)),cmp=cmp,
   LL={nm:float(ll(a[tm],y[tm]).mean()) for nm,a in [('model',p),('market',q),('blend',pb),('cap',pc)]},
   Brier={nm:float(((a[tm]-y[tm])**2).mean()) for nm,a in [('model',p),('market',q),('blend',pb),('cap',pc)]})
json.dump(res,open('results.json','w'),indent=1,default=float)
