"""Part A scoring (PREREG sec 2-4). Seed 20261203, ONE rng stream consumed in script order. Run after fit.py."""
import os, sys, json, numpy as np, pandas as pd
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from lib import *
from models.harness import norm_name
rng=np.random.default_rng(20261203); B=2000; LOG=[]; RES={}
def pr(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); LOG.append(s)
FP=json.load(open(f'{D}/fit_params.json'))
def lg(p): p=np.clip(p,1e-6,1-1e-6); return np.log(p/(1-p))
def recal(p,f):
    p=np.asarray(p,float); pn=1/(1+np.exp(-(f['recal']['a']+f['recal']['b']*lg(p)))); return np.where(p>=.75,pn,p)
def flat(p,f):
    p=np.asarray(p,float); return np.where(p>=.75,np.clip(p+f['flat']['delta'],1e-4,1-1e-4),p)
def ll(p,y): p=np.clip(p,1e-6,1-1e-6); return -(y*np.log(p)+(1-y)*np.log(1-p))
def boot(g,cols,fn):
    """g: group labels; cols: dict name->array; fn(sums dict)->scalar. Returns pt, lo, hi, pval."""
    df=pd.DataFrame(cols); df['_g']=np.asarray(g); S=df.groupby('_g').sum(); names=list(S.columns); A=S.values; n=len(A)
    pt=fn(dict(zip(names,A.sum(0)))); idx=rng.integers(n,size=(B,n)); T=A[idx].sum(1)
    d=[fn(dict(zip(names,T[i]))) for i in range(B)] if False else fn({k:T[:,j] for j,k in enumerate(names)})
    d=np.asarray(d); lo,hi=np.percentile(d,[2.5,97.5]); p=(2*min((d>=0).sum(),(d<=0).sum())+1)/(B+1)
    return float(pt),float(lo),float(hi),float(p),int(n)
def mean_diff(g,a,b):  # mean(a-b) per leg
    return boot(g,{'d':a-b,'c':np.ones(len(a))},lambda s:s['d']/s['c'])
def gapci(g,y,p):
    return boot(g,{'e':y-p,'c':np.ones(len(y))},lambda s:s['e']/s['c'])
BANDS=[(.75,.80),(.80,.85),(.85,.90),(.90,.95),(.95,1.01)]
def bandtab(tag,g,y,p):
    out={}; pr(f'  bands own-p [{tag}]:')
    for lo,hi in BANDS:
        m=(p>=lo)&(p<hi); n=int(m.sum())
        if n<5: out[f'{lo}-{hi}']=dict(n=n); pr(f'    {lo:.2f}-{min(hi,1):.2f} n={n}'); continue
        pt,l,h,pv,G=gapci(g[m],y[m],p[m]); out[f'{lo}-{hi}']=dict(n=n,games=G,p=float(p[m].mean()),hit=float(y[m].mean()),gap_pp=pt*100,ci=[l*100,h*100])
        pr(f'    {lo:.2f}-{min(hi,1):.2f} n={n:6d} g={G:4d} p={p[m].mean():.4f} hit={y[m].mean():.4f} gap={pt*100:+.2f}pp [{l*100:+.2f},{h*100:+.2f}]'+(' THIN' if n<100 else ''))
    return out
def arms(U,f):
    p=U.p_tc.values; return {'TC':p,'FLAT':flat(p,f),'RECAL':recal(p,f)}
def evaluate(tag,U,f,full=True):
    g=U.gid.values; y=U.y.values.astype(float); P=arms(U,f); R={}
    pr(f'\n### {tag}: n={len(U)} games={U.gid.nunique()} raw hit={y.mean():.4f} raw p={P["TC"].mean():.4f} gap={100*(y-P["TC"]).mean():+.2f}pp')
    L={k:ll(v,y) for k,v in P.items()}; R['LL']={k:float(v.mean()) for k,v in L.items()}
    for a,b in [('RECAL','TC'),('RECAL','FLAT'),('FLAT','TC')]:
        pt,lo,hi,pv,G=boot(g,{'d':L[a]-L[b],'c':np.ones(len(y))},lambda s:s['d']/s['c']); R[f'dLL_{a}-{b}']=dict(pt=pt,ci=[lo,hi],p=pv)
        pr(f'  dLL {a}-{b} = {pt*1e4:+.2f}e-4 [{lo*1e4:+.2f},{hi*1e4:+.2f}] p={pv:.4f}')
    if full:
        R['bands']={k:bandtab(k,g,y,v) for k,v in P.items()}
        R['admit']={}
        for k,v in P.items(): R['admit'][k]=int((v>=.80).sum()); 
        pr(f'  admitted (p>=.80): '+', '.join(f'{k} {R["admit"][k]}' for k in P)+f' | raw .75-.80 legs {int(((P["TC"]>=.75)&(P["TC"]<.80)).sum())}')
        for nm,m in [('RECAL_adds',(P['RECAL']>=.8)&(P['TC']<.8)),('RECAL_drops',(P['TC']>=.8)&(P['RECAL']<.8)),('FLAT_drops',(P['TC']>=.8)&(P['FLAT']<.8)),('FLAT_adds',(P['FLAT']>=.8)&(P['TC']<.8))]:
            if m.sum()<5: R['admit'][nm]=dict(n=int(m.sum())); pr(f'  {nm}: n={int(m.sum())}'); continue
            pt,lo,hi,pv,G=gapci(g[m],y[m],P['TC'][m]); R['admit'][nm]=dict(n=int(m.sum()),hit=float(y[m].mean()),p_tc=float(P['TC'][m].mean()),gap_vs_tc_pp=pt*100,ci=[lo*100,hi*100])
            pr(f'  {nm}: n={int(m.sum())} hit={y[m].mean():.4f} p_tc={P["TC"][m].mean():.4f} gap vs TC p={pt*100:+.2f}pp [{lo*100:+.2f},{hi*100:+.2f}]')
        R['by_market']={}
        for mk in OFFS:
            m=(U.market==mk).values
            if m.sum()<50: continue
            dd=boot(g[m],{'d':L['RECAL'][m]-L['TC'][m],'c':np.ones(m.sum())},lambda s:s['d']/s['c'])
            gt=gapci(g[m],y[m],P['TC'][m]); m8=m&(P['TC']>=.8); m8r=m&(P['RECAL']>=.8)
            g8=gapci(g[m8],y[m8],P['TC'][m8]) if m8.sum()>20 else (np.nan,)*5; g8r=gapci(g[m8r],y[m8r],P['RECAL'][m8r]) if m8r.sum()>20 else (np.nan,)*5
            R['by_market'][mk]=dict(n=int(m.sum()),dLL_R_TC=dd[:3],gap_all_TC=gt[:3],n80=int(m8.sum()),gap80_TC=g8[:3],gap80_RECAL=g8r[:3])
            pr(f'  {mk}: n={m.sum()} dLL R-TC {dd[0]*1e4:+.2f}e-4 [{dd[1]*1e4:+.2f},{dd[2]*1e4:+.2f}] | all-U gap TC {gt[0]*100:+.2f} | p>=.80: n={int(m8.sum())} gap TC {g8[0]*100:+.2f} [{g8[1]*100:+.2f},{g8[2]*100:+.2f}] RECAL(own>=.80,n={int(m8r.sum())}) {g8r[0]*100:+.2f}')
    return R
H=pd.read_pickle(f'{D}/hist_legs.pkl'); H=H[H.p_tc>=.75].copy(); H['gid']=H.gid.astype(str)
pr('PREREG 23fe54466; tailcal-affected legs in U:',int((H.p_tc!=H.p_nb).sum()),'of',len(H))
# ---- PRIMARY
RES['PRIMARY']=evaluate('PRIMARY fit 2023-24 -> test 2025',H[H.season==2025],FP['PRIMARY_2023-24'])
# ---- LOSO
RES['LOSO']={}; pooled={'g':[],'y':[],'TC':[],'FLAT':[],'RECAL':[]}
for s in [2023,2024,2025]:
    U=H[H.season==s]; f=FP[{2023:'LOSO_no2023',2024:'LOSO_no2024',2025:'LOSO_no2025'}[s]]
    RES['LOSO'][s]=evaluate(f'LOSO test {s}',U,f,full=(s!=2025))
    P=arms(U,f); pooled['g']+=list(U.gid.values); pooled['y']+=list(U.y.values.astype(float))
    for k in P: pooled[k]+=list(P[k])
g=np.array(pooled['g']); y=np.array(pooled['y']); Pp={k:np.array(pooled[k]) for k in ['TC','FLAT','RECAL']}
pr(f'\n### LOSO pooled n={len(y)}'); RES['LOSO_pooled']={}
for a,b in [('RECAL','TC'),('RECAL','FLAT')]:
    pt,lo,hi,pv,G=boot(g,{'d':ll(Pp[a],y)-ll(Pp[b],y),'c':np.ones(len(y))},lambda s:s['d']/s['c']); RES['LOSO_pooled'][f'dLL_{a}-{b}']=dict(pt=pt,ci=[lo,hi],p=pv); pr(f'  dLL {a}-{b} = {pt*1e4:+.2f}e-4 [{lo*1e4:+.2f},{hi*1e4:+.2f}] p={pv:.4f}')
RES['LOSO_pooled']['bands']={k:bandtab('pooled '+k,g,y,Pp[k]) for k in ['TC','RECAL']}
# ---- Holm FA
FA=[('dLL R-TC primary',RES['PRIMARY']['dLL_RECAL-TC']['p']),('dLL R-FLAT primary',RES['PRIMARY']['dLL_RECAL-FLAT']['p']),('dLL R-TC LOSO pooled',RES['LOSO_pooled']['dLL_RECAL-TC']['p']),('dLL R-FLAT LOSO pooled',RES['LOSO_pooled']['dLL_RECAL-FLAT']['p'])]
def holm(ps):
    o=np.argsort([p for _,p in ps]); adj=[0]*len(ps); m=len(ps); run=0
    for r,i in enumerate(o): run=max(run,min(1,(m-r)*ps[i][1])); adj[i]=run
    return adj
adj=holm(FA); RES['Holm_FA']={n:dict(p=p,adj=a) for (n,p),a in zip(FA,adj)}
pr('\nHolm FA:',{n:(round(p,4),round(a,4)) for (n,p),a in zip(FA,adj)})
# ---- PASS rule
pb=RES['PRIMARY']; bands_ok=all(abs(v['gap_pp'])<=2.0 for v in pb['bands']['RECAL'].values() if 'gap_pp' in v)
P1=pb['dLL_RECAL-TC']['ci'][1]<0 and pb['dLL_RECAL-TC']['pt']<0; P2=bands_ok
vsF=pb['dLL_RECAL-FLAT']['ci'][1]<0
lo_ok=sum(1 for s in [2023,2024,2025] if RES['LOSO'][s]['dLL_RECAL-TC']['pt']<0)>=2 and RES['LOSO_pooled']['dLL_RECAL-TC']['ci'][1]<0
RES['verdict']=dict(P1=bool(P1),P2=bool(P2),PASS=bool(P1 and P2),beats_flat=bool(vsF),robust_loso=bool(lo_ok))
pr('\nVERDICT',RES['verdict'])
# ---- 2026-27 synthetic
A=pd.read_pickle(f'{D}/anch26.pkl'); fF=FP['FINAL_2023-25']
S=[]
for mk in ['player_points','player_rebounds','player_assists']:
    S.append(expand(A[A.market==mk].copy(),mk))
S=pd.concat(S,ignore_index=True)
S['hitv']=(S.y_val>=S.thr).astype(float)
for tag,zero in [('b',[]),('a',['dnp','min0'])]:
    T=S[S.astat.isin(['ok']+zero)].copy(); T['y']=np.where(T.astat=='ok',T.hitv,0.0)
    U=T[T.p_tc>=.75].copy(); U['gid']=U.gid.astype(str)
    RES[f'Y26_{tag}']=evaluate(f'2026-27 synthetic ({tag}) FINAL fit 2023-25',U,fF)
json.dump(RES,open(f'{D}/results_a.json','w'),indent=1,default=float)
open(f'{D}/results_a.txt','w').write('\n'.join(LOG))
S.to_pickle(f'{D}/legs26.pkl')
