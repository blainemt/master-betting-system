import sys; sys.path.insert(0,'.')
from run import *
tc=int(sys.argv[1]); rng=random.Random(5)
M=nfl_universe(); G=nfl_slots(M,'mixed')
top=[g for g in G if len(G[g])>=10]; rng.shuffle(top)
legs=[]
for g in top[:2]: legs+=nfl_legs(G,g,5,rng)
items=[dict(test='probe',variant='probe_10leg_tc%d'%tc,legs=legs)]
run_batch(items,tc)
