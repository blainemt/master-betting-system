import sys; sys.path.insert(0,'.')
from run import *
tc=1000; M=nfl_universe(); Gm=nfl_slots(M,'mixed'); Gh=nfl_slots(M,'high')
def ladder(G,seed,mode,tag,band):
    rng=random.Random(seed); el=[g for g in G if len(G[g])>=5]; rng.shuffle(el); gs=el[:8]
    per={g:nfl_legs(G,g,5,rng) for g in gs}
    if mode=='A': full=[l for g in gs for l in per[g]]
    else: full=[per[g][r] for r in range(5) for g in gs]
    return [dict(test='T1_ladder',variant=f'{tag}_{band}_s{seed}_n{n}',legs=full[:n]) for n in (10,25,40)]
items=ladder(Gm,1,'A','A_seq5perGame','mixed')+ladder(Gm,2,'B','B_roundrobin8games','mixed')+ladder(Gm,3,'A','A_seq5perGame','mixed')+ladder(Gh,1,'A','A_seq5perGame','high')
run_batch(items,tc,wait=45)
