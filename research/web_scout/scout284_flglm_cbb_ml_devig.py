# scout id 284: FL-GLM one-parameter favourite-longshot adjustment (Goto, Takeishi, Yairi, arXiv 2604.17194) vs multiplicative / power / Shin de-vig on CBB closing ML.
# Fit b on 2024-25 seasons, test on 2026 and 2027-to-date. read-only, exploratory.
import numpy as np, pandas as pd, math
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True].copy(); g['game_id']=g.game_id.astype(str)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['home_ml','away_ml']).sort_values('priority').drop_duplicates('game_id'); cl['game_id']=cl.game_id.astype(str)
d=g.merge(cl[['game_id','home_ml','away_ml']],on='game_id')
d=d[(d.home_score!=d.away_score)]
imp=lambda o: np.where(o<0,-o/(-o+100),100/(o+100))
a,b=imp(d.home_ml.values.astype(float)),imp(d.away_ml.values.astype(float))
ok=(a+b>1.0)&(a+b<1.15); d=d[ok]; a,b=a[ok],b[ok]
d['pm']=a/(a+b)
def powk(x,y):
    lo,hi=1.0,4.0
    for _ in range(60):
        k=(lo+hi)/2
        if x**k+y**k>1: lo=k
        else: hi=k
    return x**((lo+hi)/2)
d['pp']=[powk(x,y) for x,y in zip(a,b)]
def shin(x,y):
    # two-outcome Shin: solve z by bisection so probs sum to 1
    S=x+y
    def pr(z,q): return (np.sqrt(z*z+4*(1-z)*q*q/S)-z)/(2*(1-z))
    lo,hi=0.0,0.5
    for _ in range(60):
        z=(lo+hi)/2
        if pr(z,x)+pr(z,y)>1: lo=z
        else: hi=z
    return pr((lo+hi)/2,x)
d['ps']=[shin(x,y) for x,y in zip(a,b)]
d['y']=(d.home_score>d.away_score).astype(float)
lg=lambda p: np.log(p/(1-p))
sg=lambda z: 1/(1+np.exp(-z))
tr=d[d.season.isin([2024,2025])]
# FL-GLM: logit(p)=beta*logit(pm), fit beta by 1-d search on log loss
def ll(p,y): p=np.clip(p,1e-6,1-1e-6); return float(-(y*np.log(p)+(1-y)*np.log(1-p)).mean())
bs=np.arange(0.90,1.30,0.0025); L=[ll(sg(bb*lg(tr.pm.values)),tr.y.values) for bb in bs]; beta=float(bs[int(np.argmin(L))])
d['pf']=sg(beta*lg(d.pm.values))
P('n games',len(d),'seasons',d.season.value_counts().sort_index().to_dict(),'fitted beta (2024-25)',round(beta,4))
for lbl,M in [('fit 2024-25',d[d.season.isin([2024,2025])]),('test 2026',d[d.season==2026]),('test 2027 to date',d[d.season==2027])]:
    P('==',lbl,'n',len(M),' logloss mult/power/shin/flglm:',*[round(ll(M[c].values,M.y.values),5) for c in ['pm','pp','ps','pf']])
    fav=np.where(M.pm>=0.5,1,0)
    for c in ['pm','pp','ps','pf']:
        M=M.assign(**{'f_'+c:np.where(fav==1,M[c],1-M[c])})
    M=M.assign(fw=np.where(fav==1,M.y,1-M.y))
    for lo,hi in [(0.75,0.85),(0.85,0.92),(0.92,0.96),(0.96,0.995)]:
        t=M[(M.f_pp>=lo)&(M.f_pp<hi)]
        if len(t)<30: continue
        se=math.sqrt(t.fw.mean()*(1-t.fw.mean())/len(t))
        P(f'  fav power-p {lo:.2f}-{hi:.2f} n={len(t):5d} win {100*t.fw.mean():5.1f} (se {100*se:.1f}) win minus: mult {100*(t.fw-t.f_pm).mean():+5.2f} power {100*(t.fw-t.f_pp).mean():+5.2f} shin {100*(t.fw-t.f_ps).mean():+5.2f} flglm {100*(t.fw-t.f_pf).mean():+5.2f}')
open('research/web_scout/scout284_flglm_cbb_ml_devig.out.txt','w').write('\n'.join(out)+'\n')
