import sys
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
from run import *
# Quote a broad maximum-size ticket to see the achievable payout.
maximum=add_to([],C['legs'],1e12,collections.Counter(),seed=100,maxlegs=160)
print('maximum',stats(maximum))
check(maximum)
for idx,tier in enumerate([100,250,500,1000]):
 if idx>0:pass
 factor={100:2.0,250:2.5,500:3.0,1000:4.0}[tier]
 u=usage()
 # Prefer lower prices more strongly for higher tiers.
 sel=add_to([],C['legs'],tier*factor,u,seed=200+idx,maxlegs=160)
 save(D+f'legs_{tier}X.json',sel)
 check(sel)
 print(tier,stats(sel),'PM overlap',sum(key(l) in PM for l in sel))
save(D+'maximum.json',maximum)
