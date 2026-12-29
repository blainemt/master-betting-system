"""Coarse roll-ups: lift vs class-marginal / model-p / ask independence, clustered bootstrap. Output rollup_stats.csv"""
import pickle,csv,collections,math
import numpy as np
rng=np.random.default_rng(7)
P=pickle.load(open('pairs.pkl','rb'))
L=list(csv.DictReader(open('legs.csv')))
cnt=collections.defaultdict(lambda:[0,0])
for x in L:
    g='dabble' if x['source']=='dabble' else ('legacy' if x['source']=='legacy' else 'kalshi')
    k=(g,x['sport'],f"{x['family']}_{x['side']}"); cnt[k][0]+=int(x['hit']); cnt[k][1]+=1
rate={k:v[0]/v[1] for k,v in cnt.items()}
def keyfns():
    return {
     'ALL_LABELS':lambda p:f"{p['sport']}|{p['rel']}|ALL",
     'FAMILY_ANYSIDE':lambda p:f"{p['sport']}|{p['rel']}|{'+'.join(sorted([p['fa'],p['fb']]))}",
     'SIDE_ONLY':lambda p:f"{p['sport']}|{p['rel']}|{'+'.join(sorted([p['sa'],p['sb']]))}",
    }
rows=[]
for lvl,fn in keyfns().items():
    g=collections.defaultdict(list)
    for p in P:
        if p['rel'].startswith('same_player_ladder'): pass
        g[(p['grp'],fn(p))].append(p)
    for (grp,key),ps in g.items():
        cl=collections.defaultdict(lambda:np.zeros(7))
        for p in ps:
            ec=rate[(grp,p['sport'],f"{p['fa']}_{p['sa']}")]*rate[(grp,p['sport'],f"{p['fb']}_{p['sb']}")]
            s=cl[p['cluster']]; ab=p['a']*p['b']
            s[0]+=1; s[1]+=ab; s[2]+=ec
            if p['pa'] is not None and p['pb'] is not None: s[3]+=1; s[4]+=ab; s[5]+=p['pa']*p['pb']
            if p['ma'] is not None and p['mb'] is not None: s[6]+=p['ma']*p['mb']
        C=np.array(list(cl.values())); S=C.sum(0)
        if S[0]<30 or len(C)<5: continue
        def r(num,den): return num/den if den>0 else float('nan')
        lift=r(S[1],S[2]); la=r(S[4],S[5]) if S[3]>0 else float('nan')
        k=len(C); idx=rng.integers(0,k,size=(600,k)); bs=np.array([ (lambda T:(r(T[1],T[2]),r(T[4],T[5]) if T[3]>0 else float('nan')))(C[i].sum(0)) for i in idx])
        lo=np.nanpercentile(bs[:,0],2.5); hi=np.nanpercentile(bs[:,0],97.5)
        rows.append(dict(level=lvl,grp=grp,sport=key.split('|')[0],relation=key.split('|')[1],labels=key.split('|')[2],n=int(S[0]),n_clusters=k,
            sum_joint=S[1],sum_indep_class=S[2],lift_vs_class=lift,lo=lo,hi=hi,lift_vs_ask=la,
            lift_vs_model=(r(S[1],S[6]) if S[6]>0 else float('nan'))))
rows.sort(key=lambda r:(r['grp'],r['level'],r['sport'],r['relation'],-r['n']))
with open('rollup_stats.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=list(rows[0])); w.writeheader()
    for r in rows: w.writerow({k:(round(v,4) if isinstance(v,float) else v) for k,v in r.items()})
print(len(rows))
