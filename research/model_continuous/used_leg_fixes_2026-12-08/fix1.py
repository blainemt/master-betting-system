"""MR-37 Fix 1: big-gap shrink on forward tracker. Spec: PREREG.md. Read-only."""
import sys, json, datetime, collections, importlib.util
import numpy as np
D='/workspace/master-betting/research/'
spec=importlib.util.spec_from_file_location('e202',D+'strategy_lab/exp202_tilt.py'); e202=importlib.util.module_from_spec(spec); spec.loader.exec_module(e202)
B=2000; SEED=20261203; PT=datetime.timezone(datetime.timedelta(hours=-8))
rep,G,nlegs=e202.build('report_2026-12-08.json')
print('graded',len(G),'legs',nlegs,'reported graded',rep['graded'])
assert len(G)==rep['graded']
ns=[r for r in G if not r['seed']]
def prep(rows, onerung=True):
    L=e202.pick_rungs(ns,20261207) if onerung else list(ns)
    out=[]
    for r in L:
        if r.get('cal_p') is None or r.get('ask') is None: continue
        r=dict(r); r['day']=datetime.datetime.fromisoformat(r['tip']).astimezone(PT).date().isoformat(); out.append(r)
    return out
def chk():
    L=prep(ns); games={r['gkey'] for r in L}
    print('one-rung nonseed legs',len(L),'games',len(games))
    return L
L1=chk()
def arrays(L,gapkey='cal_p'):
    return dict(cal=np.array([r['cal_p'] for r in L]),ask=np.array([r['ask'] for r in L]),mp=np.array([r['model_p'] for r in L]),y=np.array([r['y'] for r in L],float),
                g=np.array([r['gkey'] for r in L]),sport=np.array([r['sport'] for r in L]),day=np.array([r['day'] for r in L]),mkt=np.array([r['market'] for r in L]))
def shrink(a,g,w,gapsrc='cal'):
    gap=(a['cal'] if gapsrc=='cal' else a['mp'])-a['ask']; t=gap>=g-1e-12
    return np.where(t,a['ask']+w*(a['cal']-a['ask']),a['cal']),t
def ll(p,y): p=np.clip(p,.01,.99); return -(y*np.log(p)+(1-y)*np.log(1-p))
def sub(a,m): return {k:v[m] for k,v in a.items()}
GRID=[(g,w) for g in (.05,.08,.10) for w in np.round(np.arange(0,1.01,.1),1)]
def fit(a,gapsrc='cal'):
    best=None
    for g,w in GRID:
        p,_=shrink(a,g,w,gapsrc); v=ll(p,a['y']).mean()
        if best is None or v<best[0]-1e-12 or (abs(v-best[0])<=1e-12 and w>best[2]): best=(v,g,w)
    return best[1],best[2],best[0]
def boot(stat,a,rng_seed=SEED):
    """stat(a_sub)->scalar; game-clustered bootstrap."""
    rng=np.random.default_rng(rng_seed); games,inv=np.unique(a['g'],return_inverse=True); idx=[np.where(inv==i)[0] for i in range(len(games))]
    pt=stat(a); out=np.empty(B)
    for b in range(B):
        s=rng.integers(0,len(games),len(games)); ii=np.concatenate([idx[i] for i in s]); out[b]=stat(sub(a,ii))
    return pt,np.nanpercentile(out,2.5),np.nanpercentile(out,97.5),out
def used(a): return a['cal']>=.75
def dll(a,g,w,gapsrc='cal'): 
    p,_=shrink(a,g,w,gapsrc); return (ll(a['cal'],a['y'])-ll(p,a['y'])).mean()
def dbr(a,g,w,gapsrc='cal'):
    p,_=shrink(a,g,w,gapsrc); return ((a['cal']-a['y'])**2-(p-a['y'])**2).mean()
def pval_onesided(out): return (np.sum(out<=0)+1)/(len(out)+1)
def holm(ps):
    o=np.argsort(ps); m=len(ps); adj=np.empty(m); run=0
    for r,i in enumerate(o): run=max(run,min(1,(m-r)*ps[i])); adj[i]=run
    return adj
BANDS=[('.75-.80',.75,.80),('.80-.85',.80,.85),('.85+',.85,1.01)]
def bandtab(a,p,key):
    out={}
    for nm,lo,hi in BANDS+[('<.75 (dropped below floor)',0,.75)]:
        m=(p>=lo)&(p<hi) if nm.startswith('<')==False else (p<.75)
        if m.sum()==0: out[nm]=dict(n=0); continue
        out[nm]=dict(n=int(m.sum()),games=int(len(np.unique(a['g'][m]))),hit=round(float(a['y'][m].mean()),4),p=round(float(p[m].mean()),4),gap_pp=round(float((a['y'][m]-p[m]).mean()*100),2))
    return out
def gapci(a,p,lo,hi):
    m=(p>=lo)&(p<hi); 
    if m.sum()<20: return None
    s=sub(a,m); s['pp']=p[m]
    pt,l,h,_=boot(lambda x:(x['y']-x['pp']).mean()*100,s,SEED); return [round(pt,2),round(l,2),round(h,2)],int(m.sum()),int(len(np.unique(s['g'])))
res={}
def run(L,label,gapsrc='cal'):
    a0=arrays(L); a=sub(a0,used(a0)); tr=np.isin(a['day'],['2026-12-03','2026-12-04','2026-12-05']); te=np.isin(a['day'],['2026-12-06','2026-12-07'])
    R=dict(label=label,n_used=int(len(a['y'])),n_train=int(tr.sum()),n_test=int(te.sum()),days=dict(collections.Counter(a['day'])))
    g,w,trll=fit(sub(a,tr),gapsrc); R['fit']=dict(g=g,w=float(w),train_ll=trll,train_ll_cal=float(ll(a['cal'][tr],a['y'][tr]).mean()))
    t=sub(a,te); p,tm=shrink(t,g,w,gapsrc); R['test_treated_legs']=int(tm.sum()); R['test_treated_games']=int(len(np.unique(t['g'][tm]))); R['test_games']=int(len(np.unique(t['g'])))
    R['treated_hit_minus_cal_pp']=round(float((t['y'][tm]-t['cal'][tm]).mean()*100),2) if tm.sum() else None
    R['untreated_hit_minus_cal_pp']=round(float((t['y'][~tm]-t['cal'][~tm]).mean()*100),2)
    pooled=boot(lambda x:dll(x,g,w,gapsrc),t); R['pooled_dLL']=[float(pooled[0]),float(pooled[1]),float(pooled[2])]; R['pooled_p']=float(pval_onesided(pooled[3]))
    R['pooled_dBrier']=[float(x) for x in boot(lambda x:dbr(x,g,w,gapsrc),t)[:3]]
    ps=[R['pooled_p']]; R['sport']={}
    for sp in ['nba','ncaab','nhl']:
        m=t['sport']==sp
        if m.sum()<30: R['sport'][sp]=dict(n=int(m.sum())); ps.append(1.0); continue
        s=sub(t,m); bt=boot(lambda x:dll(x,g,w,gapsrc),s); 
        R['sport'][sp]=dict(n=int(m.sum()),games=int(len(np.unique(s['g']))),treated=int(shrink(s,g,w,gapsrc)[1].sum()),dLL=[float(x) for x in bt[:3]],p=float(pval_onesided(bt[3])),dBrier=[float(x) for x in boot(lambda x:dbr(x,g,w,gapsrc),s)[:3]])
        ps.append(R['sport'][sp]['p'])
    adj=holm(np.array(ps)); R['holm_adj']=dict(zip(['pooled','nba','ncaab','nhl'],[float(x) for x in adj]))
    # bands pre/post per sport + pooled
    R['bands']={}
    for nm,m in [('pooled',np.ones(len(t['y']),bool)),('nba',t['sport']=='nba'),('ncaab',t['sport']=='ncaab'),('nhl',t['sport']=='nhl')]:
        s=sub(t,m); pp,_=shrink(s,g,w,gapsrc); R['bands'][nm]=dict(pre=bandtab(s,s['cal'],'cal'),post=bandtab(s,pp,'post'))
    # >=.80 survivors vs dropped
    pre80=t['cal']>=.80; surv=pre80&(p>=.80); drop=pre80&(p<.80)
    R['ge80']=dict(pre_n=int(pre80.sum()),pre_hit=float(t['y'][pre80].mean()),pre_p=float(t['cal'][pre80].mean()),dropped=int(drop.sum()),dropped_hit=float(t['y'][drop].mean()) if drop.sum() else None,survive_n=int(surv.sum()),survive_hit=float(t['y'][surv].mean()),survive_p_post=float(p[surv].mean()))
    # CI: survivors hit minus pre hit
    def sd(x):
        pp,_=shrink(x,g,w,gapsrc); pr=x['cal']>=.80; sv=pr&(pp>=.80)
        return x['y'][sv].mean()-x['y'][pr].mean()
    d=boot(sd,t); R['ge80']['survivor_minus_pre_hit_pp']=[round(float(x)*100,2) for x in d[:3]]
    pa=boot(lambda x:(x['y'][shrink(x,g,w,gapsrc)[0]>=.80]-shrink(x,g,w,gapsrc)[0][shrink(x,g,w,gapsrc)[0]>=.80]).mean()*100,t); R['post80_gap_pp']=[round(float(x),2) for x in pa[:3]]
    pb=boot(lambda x:(x['y'][x['cal']>=.80]-x['cal'][x['cal']>=.80]).mean()*100,t); R['pre80_gap_pp']=[round(float(x),2) for x in pb[:3]]
    # LODO
    days=sorted(set(a['day'])); lod=[]; tot=[]
    for d_ in days:
        trm=a['day']!=d_; tem=~trm; gg,ww,_=fit(sub(a,trm),gapsrc); s=sub(a,tem); lod.append(dict(day=d_,g=gg,w=float(ww),n=int(tem.sum()),games=int(len(np.unique(s['g']))),treated=int(shrink(s,gg,ww,gapsrc)[1].sum()),dLL=float(dll(s,gg,ww,gapsrc))))
    R['lodo']=lod
    # pooled LODO dLL with bootstrap: rebuild per-leg dLL
    perleg=np.empty(len(a['y']))
    for d_ in days:
        trm=a['day']!=d_; gg,ww,_=fit(sub(a,trm),gapsrc); m=~trm; s=sub(a,m); p_,_=shrink(s,gg,ww,gapsrc); perleg[m]=ll(s['cal'],s['y'])-ll(p_,s['y'])
    aa=dict(a); aa['pl']=perleg; R['lodo_pooled_dLL']=[float(x) for x in boot(lambda x:x['pl'].mean(),aa)[:3]]
    R['lodo_days_positive']=int(sum(1 for x in lod if x['dLL']>0))
    # all-days (in-sample) fit for descriptive
    g2,w2,_=fit(a,gapsrc); R['fit_all_days_descriptive']=dict(g=g2,w=float(w2))
    return R
out={}
out['primary_cal_gap_onerung']=run(L1,'primary: cal-gap, one rung')
L2=prep(ns,onerung=False); out['sens_allrungs']=run(L2,'sensitivity: all rungs')
out['sens_modelgap_onerung']=run(L1,'sensitivity: model_p gap (gap8 def), one rung','mp')
json.dump(out,open('results_fix1.json','w'),indent=1,default=float)
for k,R in out.items():
    print('=====',k); print({x:R[x] for x in ['n_used','n_train','n_test','fit','test_games','test_treated_legs','test_treated_games','treated_hit_minus_cal_pp','untreated_hit_minus_cal_pp','pooled_dLL','pooled_p','pooled_dBrier','holm_adj','ge80','pre80_gap_pp','post80_gap_pp','lodo_pooled_dLL','lodo_days_positive']})
    for sp,v in R['sport'].items(): print(sp,v)
    print(R['lodo'])
