"""scout-2026-12-10-293: do 2023-24 closing NHL puck-line prices already price the empty-net margin effect (#292)?
Read-only: data/projection_cache/nhl_situ/games_analysis.pkl (closing ML/total/puck-line no-vig probs, 2023-24) and nhl_points_scored.pkl. Exploratory."""
import pandas as pd, numpy as np, math
from scipy.stats import poisson
from scipy.optimize import fsolve
g=pd.read_pickle('data/projection_cache/nhl_situ/games_analysis.pkl')
k=np.arange(16); M=np.subtract.outer(k,k); T=np.add.outer(k,k)+np.eye(16)
def probs(lh,la,line,q=0.5):
    J=np.outer(poisson.pmf(k,lh),poisson.pmf(k,la)); return J[M>0].sum()+q*np.trace(J), J[T>line].sum(), J
rows=[]
for _,r in g.iterrows():
    pm,po,line=r.close_p_ml,r.close_p_over,r.close_tot
    if not (pm==pm and po==po and line==line and r.close_p_pl_fav==r.close_p_pl_fav): continue
    f=lambda x:[a-b for a,b in zip(probs(math.exp(x[0]),math.exp(x[1]),line)[:2],[pm,po])]
    sol,info,ier,_=fsolve(f,[math.log(line/2*1.05),math.log(line/2*.95)],full_output=True)
    if ier!=1: continue
    _,_,J=probs(math.exp(sol[0]),math.exp(sol[1]),line)
    fh=bool(r.close_pl_fav_home); pois_fav2=J[M>=2].sum() if fh else J[M<=-2].sum()
    m=r.margin if fh else -r.margin
    rows.append(dict(book_fav2=r.close_p_pl_fav,pois_fav2=pois_fav2,act_fav2=m>=2,favp=pm if fh else 1-pm,line=line,p_over=po,act_over=r.total>line,pois_o=J[T>line].sum()))
D=pd.DataFrame(rows); print('games',len(D),'of',len(g))
print('fav -1.5: book %.3f  poisson-from-close %.3f  actual %.3f'%(D.book_fav2.mean(),D.pois_fav2.mean(),D.act_fav2.mean()))
D['fb']=pd.cut(D.favp,[.5,.58,.65,1]); print(D.groupby('fb',observed=True).agg(n=('act_fav2','size'),book=('book_fav2','mean'),pois=('pois_fav2','mean'),act=('act_fav2','mean')).round(3))
print('dog +1.5: book %.3f poisson %.3f actual %.3f'%(1-D.book_fav2.mean(),1-D.pois_fav2.mean(),1-D.act_fav2.mean()))
print('Brier fav-1.5 book %.4f poisson %.4f'%(((D.book_fav2-D.act_fav2)**2).mean(),((D.pois_fav2-D.act_fav2)**2).mean()))
print('totals: close no-vig over %.3f actual %.3f, by line'%(D.p_over.mean(),D.act_over.mean())); print(D.groupby('line').agg(n=('p_over','size'),p_over=('p_over','mean'),act=('act_over','mean')).round(3))
