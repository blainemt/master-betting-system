import sys; sys.path.insert(0,'.')
from run import *
tc=1000; M=nfl_universe(); Gm=nfl_slots(M,'mixed'); Gh=nfl_slots(M,'high'); Gd=nfl_slots(M,'mid')
items=[]
for seed in (1,2):
    rng=random.Random(500+seed); el=[g for g in Gm if len(Gm[g])>=5 and len(Gh.get(g,{}))>=5 and len(Gd.get(g,{}))>=5]; rng.shuffle(el); gs=el[:8]
    for n in (10,25,40):
        for band,G in (('mixed',Gm),('mid',Gd),('high',Gh)):
            r2=random.Random(900+seed)
            per={g:nfl_legs(G,g,5,r2) for g in gs}; full=[l for g in gs for l in per[g]]
            items.append(dict(test='T3_band',variant=f'{band}_n{n}_s{seed}',legs=full[:n]))
run_batch(items,tc,wait=45)
