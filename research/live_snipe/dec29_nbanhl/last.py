import sys
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
from run import *
# Refresh all candidate prices so construction uses current values.
good,bad=refresh(transport(),C['legs'])
print('refreshed',len(good),'bad',len(bad))
badkeys={b['ticker']+':'+b['side'] for b in bad}
C['legs']=good
doc=json.load(open(D+'candidates.json'));doc['legs']=good;save(D+'candidates.json',doc)

best=[]
for seed in range(4):
 sel=add_to([],good,1e12,collections.Counter(),seed=1000+seed,maxlegs=180)
 # Never submit exactly the same combination as an existing ticket.
 placed={(l['ticker'],l['side']) for l in json.load(open(ROOT+'data/real_bets/2026-12-29_D29_NBANHL_500X.json'))['legs']}
 if {(l['ticker'],l['side']) for l in sel}==placed:continue
 print(seed,stats(sel))
 if posted(sel)>posted(best):best=sel

check(best)
r=ask_quote(1000,best,3,wait=15)
clear_bad(1000,r)
