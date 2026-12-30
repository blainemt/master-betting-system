import sys
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
from run import *
print(datetime.now(PT))
print('candidates',len(C['legs']),collections.Counter((l['sport'],l['game'].split(':')[1][:7]) for l in C['legs']))
sel=json.load(open(D+'maximum2.json'))
print('games',collections.Counter(l['game'] for l in sel))
reasons=collections.Counter()
for l in C['legs']:
 if key(l) in {key(x) for x in sel}:continue
 ok=compatible(sel,l,100)
 if ok:print('can add',l['ticker'],l['side'],l['side_ask'],'minutes',(dt(l['start_utc'])-datetime.now(timezone.utc)).total_seconds()/60)
for l in sel:
 pass
old=json.load(open(D+'maximum.json'))
a={x['ticker']:x for x in json.load(open(D+'maximum2.json'))}
r=json.load(open(D+'latest_250X.json'))
changes=[]
for l in r['legs']:
 if l['ticker'] in a and abs(l['side_ask']-a[l['ticker']]['side_ask'])>.001:
  changes.append((l['ticker'],l['side'],a[l['ticker']]['side_ask'],l['side_ask']))
print('changes',changes)
print('old max still candidates',sum(key(l) in {key(x) for x in C['legs']} for l in old),len(old))
