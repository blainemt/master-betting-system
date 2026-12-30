import sys
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
from run import *
for f in glob.glob(D+'legs_*X.json'):
 if not f.endswith('legs_50X.json'):os.remove(f)
for idx,tier in enumerate([100,250,500,1000]):
 factor={100:2.2,250:3.0,500:5,1000:8}[tier]
 sel=add_to([],C['legs'],tier*factor,usage(),seed=300+idx,maxlegs=160)
 check(sel)
 save(D+f'legs_{tier}X.json',sel)
 print(tier,stats(sel),'PM overlap',sum(key(l) in PM for l in sel),flush=True)
