"""Fit FLAT delta and RECAL (a,b) on TRAIN folds only (history). Part B shifts too. No test-fold scoring here."""
import os, sys, json, numpy as np, pandas as pd
from scipy.optimize import minimize
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
HL=pd.read_pickle(f'{D}/hist_legs.pkl'); U=HL[HL.p_tc>=.75]
def lg(p): p=np.clip(p,1e-6,1-1e-6); return np.log(p/(1-p))
def fit_recal(p,y):
    z=lg(p)
    def f(w):
        t=w[0]+w[1]*z; return np.mean(np.logaddexp(0,t)-y*t)
    def g(w):
        t=w[0]+w[1]*z; s=1/(1+np.exp(-t)); return np.array([np.mean(s-y),np.mean((s-y)*z)])
    r=minimize(f,[0,1],jac=g,method='BFGS'); return dict(a=float(r.x[0]),b=float(r.x[1]),nll=float(r.fun),n=int(len(y)))
def fit_flat(p,y): return dict(delta=float((y-p).mean()),n=int(len(y)))
folds={'PRIMARY_2023-24':[2023,2024],'LOSO_no2023':[2024,2025],'LOSO_no2024':[2023,2025],'LOSO_no2025':[2023,2024],'FINAL_2023-25':[2023,2024,2025]}
out={}
for k,ss in folds.items():
    t=U[U.season.isin(ss)]; out[k]=dict(seasons=ss,recal=fit_recal(t.p_tc.values,t.y.values),flat=fit_flat(t.p_tc.values,t.y.values))
    print(k,out[k])
json.dump(out,open(f'{D}/fit_params.json','w'),indent=1)
# Part B: far-over cells for points, plain NB p
HM=pd.read_pickle(f'{D}/hist_main.pkl'); HM=HM[HM.market=='player_points'].copy()
sys.path.insert(0,D); from lib import nsf
rows=[]
for off in range(1,16):
    t=HM.copy(); t['thr']=np.floor(t.line)+1+off; t['sd']=np.sqrt(t.mu+t.mu**2/t.r); t['dist']=(t.thr-t.line)/t.sd
    t=t[(t.dist>=.5)&(t.dist<1.5)].copy(); t['p_plain']=nsf(t.thr.values,t.mu.values,t.r.values); t['y']=(t.actual>=t.thr).astype(int); rows.append(t)
F=pd.concat(rows,ignore_index=True); F=F[F.p_plain>.01].copy(); F['g']=np.where(F.line<15,'role','star'); F['bin']=np.where(F.dist<1.0,'0.5-1.0','1.0-1.5')
F.to_pickle(f'{D}/hist_farover.pkl')
def cell(x): return float((x.y-x.p_plain).mean())
B={'S1':{b:cell(F[(F.season.isin([2023,2024,2025]))&(F.bin==b)]) for b in ['0.5-1.0','1.0-1.5']},
   'K':{f'{g}|{b}':cell(F[(F.g==g)&(F.bin==b)]) for g in ['role','star'] for b in ['0.5-1.0','1.0-1.5']},
   'Kg':{g:cell(F[F.g==g]) for g in ['role','star']},
   'S0':{'0.5-1.0':-0.0402501225914088,'1.0-1.5':-0.03508479060000993},
   'n':{'role':int((F.g=='role').sum()),'star':int((F.g=='star').sum())}}
# LOSO shifts (for history stability check)
L={}
for s in [2023,2024,2025]:
    tr=F[F.season!=s]; L[s]={'S1':{b:cell(tr[tr.bin==b]) for b in ['0.5-1.0','1.0-1.5']},'K':{f'{g}|{b}':cell(tr[(tr.g==g)&(tr.bin==b)]) for g in ['role','star'] for b in ['0.5-1.0','1.0-1.5']},'Kg':{g:cell(tr[tr.g==g]) for g in ['role','star']}}
B['LOSO']=L
json.dump(B,open(f'{D}/fit_b.json','w'),indent=1); print(json.dumps({k:v for k,v in B.items() if k!='LOSO'},indent=1))
