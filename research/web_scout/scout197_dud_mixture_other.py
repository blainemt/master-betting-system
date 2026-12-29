# Scout 197: read-only. Extend #196 dud-game NB mixture to NBA rebounds / assists / threes alt floors.
# Mixture: X ~ (1-d) NB(mu,r) + d NB(c*mu,r); mu solved so mixture P(X>line)=consensus no-vig p. (d,c) fit per group on 2023-24, scored 2025.
import json, sys, pandas as pd, numpy as np
from scipy.stats import nbinom
from scipy.optimize import minimize
Q=pd.read_pickle('data/engine/quotes_nba.pkl'); Q=Q[Q.modal]
P=json.load(open('models/lab/artifacts/kalshi_alt_dispersion.json'))['parameters']
CFG={'player_rebounds':(5,6),'player_assists':(4,5),'player_threes':(2,3)}
def nsf(k,mu,r): return nbinom.sf(k-1,r,r/(r+mu))
def msf(k,mu,r,dd,c): return (1-dd)*nsf(k,mu,r)+dd*nsf(k,c*mu,r)
def mpmf(x,mu,r,dd,c): return (1-dd)*nbinom.pmf(x,r,r/(r+mu))+dd*nbinom.pmf(x,r,r/(r+c*mu))
def solve(line,p,r,dd,c):
    k=np.floor(line)+1; lo=np.full(len(k),0.01); hi=np.full(len(k),60.0)
    for _ in range(45):
        m=(lo+hi)/2; up=msf(k,m,r,dd,c)<p; lo=np.where(up,m,lo); hi=np.where(up,hi,m)
    return (lo+hi)/2
def nll(w,x):
    dd=1/(1+np.exp(-w[0])); c=1/(1+np.exp(-w[1])); mu=solve(x.line.values,x.p.values,x.r.values,dd,c)
    return -np.log(np.maximum(mpmf(x.actual.values.astype(int),mu,x.r.values,dd,c),1e-12)).mean()
for mkt,(cut,maxoff) in CFG.items():
    q=Q[Q.market==mkt]
    d=q.groupby(['gid','pid']).agg(season=('season','first'),line=('line','first'),actual=('actual','first'),p=('p_over_nv','mean')).reset_index()
    d=d[d.actual.notna()&(d.p>0.02)&(d.p<0.98)].copy(); d['g']=np.where(d.line<cut,'low','high')
    art={k.split('|')[-1]:v['dispersion'] for k,v in P.items() if k.startswith(f'nba|PROP:{mkt}|')}
    d['r']=d.line.map(lambda l: art.get(f'{int(l//10*10)}:{int(l//10*10)+10}')); d=d[d.r.notna()]
    print(f'\n######## {mkt}  (low = line<{cut}); n player-games train {int((d.season<=2024).sum())}, test {int((d.season==2025).sum())}')
    W={}
    for g in ['low','high']:
        x=d[(d.season<=2024)&(d.g==g)]
        res=minimize(nll,[-2.5,-0.7],args=(x,),method='Nelder-Mead',options=dict(maxiter=120,xatol=1e-3,fatol=1e-6))
        W[g]=(1/(1+np.exp(-res.x[0])),1/(1+np.exp(-res.x[1]))); base=nll([-30,0],x)
        print(g,'fit d=%.3f c=%.3f'%W[g],'train nll mix %.5f vs plain %.5f'%(res.fun,base))
    te=d[d.season==2025].copy()
    for g in ['low','high']:
        x=te[te.g==g]; print(g,'test nll mix %.5f vs plain %.5f'%(nll([np.log(W[g][0]/(1-W[g][0]+1e-12)+1e-12),np.log(W[g][1]/(1-W[g][1])+1e-12) if W[g][1]>1e-9 else -30],x),nll([-30,0],x)))
    def legs(mp):
        out=[]
        for g,x in te.groupby('g'):
            dd,c=mp[g]; mu=solve(x.line.values,x.p.values,x.r.values,dd,c); x=x.assign(mu=mu)
            for off in range(1,maxoff+1):
                t=x.copy(); t['thr']=np.floor(t.line)+1-off; t=t[t.thr>=1]; t['pm']=msf(t.thr.values,t.mu.values,t.r.values,dd,c); t['y']=(t.actual>=t.thr).astype(int); out.append(t)
        a=pd.concat(out); return a[(a.pm>0.5)&(a.pm<0.999)]
    for name,mp in [('plain NB',{'low':(0,1),'high':(0,1)}),('mixture',W)]:
        a=legs(mp); h=a[a.pm>=0.80]; rows=[]
        for g,x in h.groupby('g'):
            gg=x.groupby('gid').apply(lambda z: pd.Series(dict(e=(z.y-z.pm).sum(),n=len(z)))); gap=gg.e.sum()/gg.n.sum(); G=len(gg)
            se=np.sqrt(((gg.e-gap*gg.n)**2).sum())/gg.n.sum()*np.sqrt(G/(G-1)); rows.append(dict(g=g,n=len(x),games=G,p=round(x.pm.mean(),4),hit=round(x.y.mean(),4),gap=round(gap,4),se=round(se,4)))
        hb=h.assign(pb=pd.cut(h.pm,[0.8,0.9,0.95,1],right=False)).groupby(['g','pb'],observed=True).apply(lambda x: round(x.y.mean()-x.pm.mean(),4))
        print(f'== 2025 {name}: Brier all alts p>0.5 {((a.pm-a.y)**2).mean():.5f}  n={len(a)}'); print(pd.DataFrame(rows).to_string(index=False)); print(hb.to_string())
    sys.stdout.flush()
