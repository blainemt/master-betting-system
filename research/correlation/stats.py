import pickle,collections,csv,math,sys
import numpy as np
rng=np.random.default_rng(20261208)
def agg(rows):
    """rows: list of pair dicts -> per-cluster arrays"""
    cl=collections.defaultdict(lambda:np.zeros(8))
    for p in rows:
        s=cl[p['cluster']]; a,b=p['a'],p['b']
        s[0]+=1; s[1]+=a; s[2]+=b; s[3]+=a*b
        if p['pa'] is not None and p['pb'] is not None:
            s[4]+=1; s[5]+=a*b; s[6]+=p['pa']*p['pb']
        s[7]+=0
    return np.array(list(cl.values()))
def metrics(S,same):
    n=S[0]
    if n==0: return None
    mA,mB=S[1]/n,S[2]/n
    if same: mA=mB=(mA+mB)/2
    j=S[3]/n; ind=mA*mB
    den=math.sqrt(max(mA*(1-mA)*mB*(1-mB),1e-12))
    phi=(j-ind)/den if mA*(1-mA)*mB*(1-mB)>1e-9 else float('nan')
    lift=j/ind if ind>0 else float('nan')
    la=(S[5]/S[6]) if S[4]>0 and S[6]>0 else float('nan')
    return dict(n=int(n),mA=mA,mB=mB,joint=j,indep=ind,lift=lift,phi=phi,lift_vs_ask=la,
                n_priced=int(S[4]),joint_priced=(S[5]/S[4] if S[4] else float('nan')),indep_ask=(S[6]/S[4] if S[4] else float('nan')))
def boot(C,same,B=1000):
    k=len(C)
    if k<3: return {}
    out=[]
    idx=rng.integers(0,k,size=(B,k))
    for i in range(B):
        S=C[idx[i]].sum(0); m=metrics(S,same)
        out.append((m['lift'],m['phi'],m['lift_vs_ask']))
    o=np.array(out,dtype=float)
    r={}
    for j,nm in enumerate(['lift','phi','lift_vs_ask']):
        v=o[:,j]; v=v[~np.isnan(v)]
        if len(v)>=B*0.8: r[nm+'_lo'],r[nm+'_hi']=float(np.percentile(v,2.5)),float(np.percentile(v,97.5))
    return r
def group_stats(P,B=1000):
    g=collections.defaultdict(list)
    for p in P: g[p['key']].append(p)
    res=[]
    for key,rows in g.items():
        C=agg(rows); same=rows[0]['la']==rows[0]['lb']
        m=metrics(C.sum(0),same)
        m.update(boot(C,same,B)); m['key']=key; m['n_clusters']=len(C)
        sp,rel,lab=key.split('|'); m.update(sport=sp,relation=rel,labels=lab,grp=rows[0]['grp'])
        res.append(m)
    return res
def tentative(m):
    return m['n']<100 or m['n_clusters']<10
if __name__=='__main__':
    P=pickle.load(open('pairs.pkl','rb'))
    res=group_stats(P)
    cols=['grp','sport','relation','labels','n','n_clusters','mA','mB','joint','indep','lift','lift_lo','lift_hi','phi','phi_lo','phi_hi','n_priced','joint_priced','indep_ask','lift_vs_ask','lift_vs_ask_lo','lift_vs_ask_hi','key']
    res.sort(key=lambda m:(m['grp'],m['relation'],-m['n']))
    with open('pair_stats.csv','w',newline='') as fh:
        w=csv.DictWriter(fh,fieldnames=cols,extrasaction='ignore'); w.writeheader()
        for m in res:
            w.writerow({c:(round(m[c],4) if isinstance(m.get(c),float) else m.get(c)) for c in cols})
    print(len(res),'groups')
