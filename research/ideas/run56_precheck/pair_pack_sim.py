# Ideas Bot run 56 pre-check (descriptive, exposed in-sample Nov 6-27; Nov 28-29 excluded): pair-packed vs one-leg-per-player tickets on k_legs.
import pandas as pd, numpy as np
d=pd.read_parquet('research/mass_search/data/k_legs.parquet')
d=d[(d.league=='nba')&(d.day>='2026-11-06')&(d.day<='2026-11-27')&(~d.model_p_saturated.fillna(False))]
d['pl']=d.ticker.str.split('-').str[2]
rng=np.random.default_rng(20261202)
def run(side,lo,hi,npairs,S=400):
    x=d[(d.side==side)&(d.ask>=lo)&(d.ask<=hi)]
    res={'pair':[],'single':[]}; perday=[]
    for day,g in x.groupby('day'):
        # one random rung per (player,family)
        g=g.sample(frac=1,random_state=int(rng.integers(1e9))).drop_duplicates(['pl','family'])
        fam_ct=g.groupby('pl').family.nunique(); pp=fam_ct[fam_ct>=2].index.values
        sp=g.pl.unique()
        if len(pp)<npairs or len(sp)<2*npairs: continue
        a_hit=[];a_ask=[];b_hit=[];b_ask=[]
        for _ in range(S):
            P=rng.choice(pp,npairs,replace=False); legs=[]
            for p in P: legs.append(g[g.pl==p].sample(2,random_state=int(rng.integers(1e9))))
            L=pd.concat(legs); a_hit.append(L.y.prod()); a_ask.append(L.ask.prod())
            Q=rng.choice(sp,2*npairs,replace=False); M=g[g.pl.isin(Q)].drop_duplicates('pl')
            b_hit.append(M.y.prod()); b_ask.append(M.ask.prod())
        perday.append((day,np.sum(a_hit),np.sum(a_ask),np.sum(b_hit),np.sum(b_ask)))
    pdf=pd.DataFrame(perday,columns=['day','ah','aa','bh','ba'])
    r_pair=pdf.ah.sum()/pdf.aa.sum(); r_single=pdf.bh.sum()/pdf.ba.sum()
    B=[];Bs=[]
    for _ in range(2000):
        s=pdf.sample(len(pdf),replace=True,random_state=int(rng.integers(1e9))); B.append(s.ah.sum()/s.aa.sum()); Bs.append(s.bh.sum()/s.ba.sum())
    return len(pdf),r_pair,np.percentile(B,[2.5,97.5]),r_single,np.percentile(Bs,[2.5,97.5]),pdf.aa.mean()/S
for side,lo,hi,k in [('no',0.75,0.94,5),('no',0.75,0.94,9),('yes',0.75,0.94,5),('no',0.80,0.94,9)]:
    n,rp,cp,rs,cs,ap=run(side,lo,hi,k)
    print('%s ask %.2f-%.2f %d pairs (%d legs): days %d  pair-packed all-hit/askprod %.3f [%.3f,%.3f]  one-per-player %.3f [%.3f,%.3f]  mean ask-prod %.4f'%(side,lo,hi,k,2*k,n,rp,*cp,rs,*cs,ap))
