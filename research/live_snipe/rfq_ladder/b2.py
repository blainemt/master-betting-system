import sys; sys.path.insert(0,'.')
from run import *
tc=1000; M=nfl_universe(); Gm=nfl_slots(M,'high')
items=[]
for seed in (1,2):
    for ng in (4,6,8,10,12,14):
        rng=random.Random(100*seed+ng); need=-(-40//ng)
        el=[g for g in Gm if len(Gm[g])>=need] if ng<14 else [g for g in Gm if len(Gm[g])>=3]
        rng.shuffle(el); gs=el[:ng]
        if len(gs)<ng: print('not enough games',ng,len(gs)); continue
        caps={g:len(Gm[g]) for g in gs}; n,left=alloc(caps,40)
        legs=[l for g in gs for l in nfl_legs(Gm,g,n[g],rng)]
        items.append(dict(test='T2_gamecount40',variant=f'high_g{ng}_s{seed}',legs=legs))
run_batch(items,tc,wait=45)
