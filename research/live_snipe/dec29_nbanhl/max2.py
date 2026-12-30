import sys
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
from run import *
best=[]
for seed in range(3):
 # Use no overlap penalty to maximize posted multiplier.
 sel=add_to([],C['legs'],1e12,collections.Counter(),seed=400+seed,maxlegs=180)
 check(sel)
 print(seed,stats(sel))
 if posted(sel)>posted(best):best=sel

# Local improvement: replace selected legs with lower-priced compatible alternatives.
for _ in range(2):
 changed=0
 for i in range(len(best)):
  cur=best[i];rest=best[:i]+best[i+1:]
  alternatives=[l for l in C['legs'] if l['game']==cur['game'] and l['side_ask']<cur['side_ask']-.001]
  for l in sorted(alternatives,key=lambda x:x['side_ask']):
   if (dt(l['start_utc'])-datetime.now(timezone.utc)).total_seconds()<180:continue
   if compatible(rest,l,100):
    best[i]=dict(l);changed+=1;break
 best=add_to(best,C['legs'],1e12,collections.Counter(),seed=500,maxlegs=180)
 print('improved',changed,stats(best))
check(best)
save(D+'maximum2.json',best)
r=ask_quote(250,best,3,wait=10)
print('conflicts',r['rfq'].get('collection_conflict_log'))
