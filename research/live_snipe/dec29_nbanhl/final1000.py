import sys
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
import place
from execpm import *

old=json.load(open(D+'latest_1000X.json'))
legs=list(old['legs'])

# Remove a small set of weaker legs: wider spreads and props affected by
# unresolved teammate injuries, while retaining both sports.
def weakness(l):
 s=(l['side_ask']-l['side_bid'])*20
 if l.get('wider'):s+=1
 if l.get('player') and l['game'] in BLOCKED:s+=.7
 if l.get('model_p') is not None:s-=.5
 if key(l) in PM:s+=.2
 if l['side_ask']>=.97:s+=.5
 return s

for l in sorted(legs,key=weakness,reverse=True)[:8]:
 legs.remove(l)

for i,l in enumerate(legs):
 assert compatible(legs[:i],l,100)

rq.delete_rfq(transport(),old['rfq'].get('rfq_id'))
rec=ask_quote(1000,legs,3,wait=7)
if rec.get('bad'):
 rec['previously_removed']=rec.get('previously_removed',[])+rec['bad']
 rec['bad']=[]
 save(D+'latest_1000X.json',rec)
if not choose(rec['rfq'].get('quotes'),3):
 rec=ask_quote(1000,old['legs'],3,wait=10)
 if rec.get('bad'):
  rec['previously_removed']=rec.get('previously_removed',[])+rec['bad']
  rec['bad']=[]
  save(D+'latest_1000X.json',rec)
sys.argv=['place.py','1000','best']
place.main()
