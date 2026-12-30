import sys
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
from run import *

def trim(base,target,seed):
 rng=random.Random(seed)
 sel=list(base);u=collections.Counter()
 for f in glob.glob(ROOT+'data/real_bets/2026-12-29_D29_NBANHL_*X.json'):
  for l in json.load(open(f))['legs']:u[key(l)]+=1
 while len(sel)>2:
  options=[]
  for i,l in enumerate(sel):
   nxt=posted(sel)*l['side_ask']
   if nxt<target:continue
   same_sport=sum(x['sport']==l['sport'] for x in sel)
   if same_sport<=3:continue
   # Remove weakest legs first: low model support, wider spreads, overlap,
   # and relatively safe legs that add little payout.
   score=(l['side_ask']-.9)*12
   score+=(l['side_ask']-l['side_bid'])*10
   score+=.6 if key(l) in PM else 0
   score+=.25*min(u[key(l)],3)
   if l.get('player') and l['game'] in BLOCKED:score+=.4
   if l.get('model_p') is not None:score-=.3
   score+=rng.random()*.5
   options.append((score,i))
  if not options:break
  _,i=max(options)
  sel.pop(i)
 return sel

if __name__=='__main__':
 tier=int(sys.argv[1]);target=float(sys.argv[2])
 base=json.load(open(D+'maximum2.json'))
 valid={key(l) for l in C['legs']}
 base=[l for l in base if key(l) in valid]
 sel=trim(base,target,tier)
 check(sel);save(D+f'legs_{tier}X.json',sel)
 print('trimmed',tier,stats(sel),flush=True)
 run(tier)
