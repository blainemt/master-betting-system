"""Part B (PREREG sec 5). Own rng stream default_rng(20261203), order: gaps (b) S0,S1,K,Kg by group; Brier diffs (K-S0,K-S1,Kg-S0,Kg-S1); (a) sensitivity; history LOSO."""
import os, sys, json, numpy as np, pandas as pd
D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,D)
from lib import *
rng=np.random.default_rng(20261203); B=2000; LOG=[]; RES={}
def pr(*a):
    s=' '.join(str(x) for x in a); print(s,flush=True); LOG.append(s)
def boot(g,d,c=None):
    c=np.ones(len(d)) if c is None else c
    df=pd.DataFrame({'d':d,'c':c,'g':g}).groupby('g').sum(); A=df.values; n=len(A); idx=rng.integers(n,size=(B,n)); T=A[idx].sum(1); v=T[:,0]/T[:,1]
    pt=A[:,0].sum()/A[:,1].sum(); lo,hi=np.percentile(v,[2.5,97.5]); p=(2*min((v>=0).sum(),(v<=0).sum())+1)/(B+1); return float(pt),float(lo),float(hi),float(p),int(n)
FB=json.load(open(f'{D}/fit_b.json'))
def shifts(F,arm,fb):
    b=F.bin.values; g=F.g.values
    if arm=='S0': return np.where(b=='0.5-1.0',fb['S0']['0.5-1.0'],fb['S0']['1.0-1.5'])
    if arm=='S1': return np.where(b=='0.5-1.0',fb['S1']['0.5-1.0'],fb['S1']['1.0-1.5'])
    if arm=='K': return np.array([fb['K'][f'{gg}|{bb}'] for gg,bb in zip(g,b)])
    if arm=='Kg': return np.array([fb['Kg'][gg] for gg in g])
def farover(A,mk='player_points'):
    A=A[A.market==mk]; rows=[]
    for off in range(1,16):
        t=A.copy(); t['thr']=np.floor(t.line)+1+off; t['sd']=np.sqrt(t.mu+t.mu**2/t.r); t['dist']=(t.thr-t.line)/t.sd; t=t[(t.dist>=.5)&(t.dist<1.5)].copy()
        t['p_plain']=nsf(t.thr.values,t.mu.values,t.r.values); rows.append(t)
    F=pd.concat(rows,ignore_index=True); F=F[F.p_plain>.01].copy(); F['g']=np.where(F.line<15,'role','star'); F['bin']=np.where(F.dist<1.0,'0.5-1.0','1.0-1.5'); return F
ARMS=['S0','S1','K','Kg']
def run(tag,F,fb,y,keep):
    F=F[keep].copy(); y=y[keep]; F['y']=y; gid=F.gid.astype(str).values
    pr(f'\n### {tag}: n={len(F)} games={F.gid.nunique()} role n={int((F.g=="role").sum())} star n={int((F.g=="star").sum())} hit role {F[F.g=="role"].y.mean():.4f} star {F[F.g=="star"].y.mean():.4f}; mean p_plain role {F[F.g=="role"].p_plain.mean():.4f} star {F[F.g=="star"].p_plain.mean():.4f}')
    R={'n':len(F),'games':int(F.gid.nunique())}; P={}
    for a in ARMS: P[a]=np.clip(F.p_plain.values+shifts(F,a,fb),0,1)
    R['plain_gap']={}
    for gg in ['role','star']:
        m=(F.g==gg).values; r=boot(gid[m],(F.y.values-F.p_plain.values)[m]); R['plain_gap'][gg]=dict(n=int(m.sum()),games=r[4],gap_pp=r[0]*100,ci=[r[1]*100,r[2]*100]); pr(f'  plain NB {gg}: n={int(m.sum())} g={r[4]} gap={r[0]*100:+.2f}pp [{r[1]*100:+.2f},{r[2]*100:+.2f}]')
    R['gap']={}
    for a in ARMS:
        R['gap'][a]={}
        for gg in ['role','star']:
            m=(F.g==gg).values; r=boot(gid[m],(F.y.values-P[a])[m]); R['gap'][a][gg]=dict(n=int(m.sum()),games=r[4],gap_pp=r[0]*100,ci=[r[1]*100,r[2]*100],hw=(r[2]-r[1])*50)
            pr(f'  {a:3s} {gg:4s}: n={int(m.sum())} g={r[4]} p={P[a][m].mean():.4f} hit={F.y.values[m].mean():.4f} gap={r[0]*100:+.2f}pp [{r[1]*100:+.2f},{r[2]*100:+.2f}]')
    br={a:(P[a]-F.y.values)**2 for a in ARMS}; R['brier']={a:float(v.mean()) for a,v in br.items()}; pr('  Brier:',{a:round(v,5) for a,v in R['brier'].items()})
    R['dBrier']={}
    for a,b in [('K','S0'),('K','S1'),('Kg','S0'),('Kg','S1')]:
        r=boot(gid,br[a]-br[b]); R['dBrier'][f'{a}-{b}']=dict(pt=r[0],ci=[r[1],r[2]],p=r[3]); pr(f'  dBrier {a}-{b} = {r[0]*1e4:+.2f}e-4 [{r[1]*1e4:+.2f},{r[2]*1e4:+.2f}] p={r[3]:.4f}')
    ps=[(k,v['p']) for k,v in R['dBrier'].items()]; o=np.argsort([p for _,p in ps]); run_=0; adj={}
    for rk,i in enumerate(o): run_=max(run_,min(1,(len(ps)-rk)*ps[i][1])); adj[ps[i][0]]=run_
    for k in R['dBrier']: R['dBrier'][k]['holm']=adj[k]
    pr('  Holm FB:',{k:round(v,4) for k,v in adj.items()}); return R
A=pd.read_pickle(f'{D}/anch26.pkl'); F=farover(A); F['gid']=F.gid.astype(str)
hitv=(F.y_val>=F.thr).astype(float).values
okb=(F.astat=='ok').values
RES['b']=run('2026-27 far-over points rungs (b) played-only',F,FB,np.where(okb,hitv,np.nan),okb)
oka=F.astat.isin(['ok','dnp','min0']).values
RES['a']=run('2026-27 (a) scratch=loss sensitivity',F,FB,np.where(okb,hitv,0.0),oka)
# decision
def dec(a):
    g=RES['b']['gap'][a]; within=all(abs(g[x]['gap_pp'])<=1.0 for x in ['role','star'])
    br=RES['b']['brier']; beats=br[a]<br['S0'] and br[a]<br['S1']; cis=all(g[x]['hw']<=2.0 for x in ['role','star'])
    return dict(within_1pp=bool(within),brier_beats_S0_and_S1=bool(beats),both_groups_CI_halfwidth_le_2pp=bool(cis),KEEP=bool(within and beats))
g0=RES['b']['gap']['S0']; RES['decision']={'K':dec('K'),'Kg':dec('Kg'),'S0_already_within_1pp':bool(all(abs(g0[x]['gap_pp'])<=1.0 for x in ['role','star'])),'S0_games_role_star':[g0['role']['games'],g0['star']['games']]}
pr('\nDECISION',RES['decision'])
# history LOSO K vs S1 (and S0 flagged)
HF=pd.read_pickle(f'{D}/hist_farover.pkl'); HF['gid']=HF.gid.astype(str); RES['hist_loso']={}
for s in [2023,2024,2025]:
    T=HF[HF.season==s].copy(); fb=dict(FB); fb['S1']=FB['LOSO'][str(s)]['S1']; fb['K']=FB['LOSO'][str(s)]['K']; fb['Kg']=FB['LOSO'][str(s)]['Kg']
    RES['hist_loso'][s]=run(f'HISTORY LOSO season {s} (S1/K/Kg refit without it; S0 {"IN-SAMPLE (tailcal window)" if s==2025 else "shipped"})',T,fb,T.y.values.astype(float),np.ones(len(T),bool))
json.dump(RES,open(f'{D}/results_b.json','w'),indent=1,default=float); open(f'{D}/results_b.txt','w').write('\n'.join(LOG))
