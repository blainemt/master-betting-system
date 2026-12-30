import sys,json,subprocess,os,collections,time
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_nbanhl')
from execpm import *

def net(rec):
 b=choose(rec['rfq'].get('quotes'),3)
 if not b:return 0
 i=b[0]
 return i['n']/(i['cost']+i['fee'])

def clear_bad(tier,rec):
 if rec.get('bad'):
  rec['previously_removed']=rec.get('previously_removed',[])+rec['bad']
  rec['bad']=[]
  save(D+f'latest_{tier}X.json',rec)

def check(legs):
 for i,l in enumerate(legs):
  assert l['sport'] in ('NBA','NHL')
  assert l['ticker'].startswith(('KXNBA','KXNHL'))
  assert l['side_ask']>=.90-1e-9
  assert compatible(legs[:i],l,100), (l, 'incompatible')

def run(tier):
 if os.path.exists(ROOT+f'data/real_bets/2026-12-29_D29_NBANHL_{tier}X.json'):
  print('Already placed',tier);return
 legs=json.load(open(D+f'legs_{tier}X.json'))
 valid={key(l) for l in C['legs']}
 legs=[l for l in legs if key(l) in valid]
 check(legs)
 rec=ask_quote(tier,legs,3)
 attempts=[]
 for attempt in range(4):
  clear_bad(tier,rec)
  attempts.append(rec)
  if net(rec)>=tier:break
  if attempt==3:break
  current=rec['legs']
  old=net(rec)
  factor=min(2.5,max(1.15,(tier*1.06)/old)) if old else 1.25
  u=usage()
  for l in current:u[key(l)]-=1
  added=add_to(current,C['legs'],posted(current)*factor,u,seed=tier+attempt+1,maxlegs=150)
  if len(added)==len(current):
   print('No more compatible legs',flush=True);break
  rec=ask_quote(tier,added,3)

 clear_bad(tier,rec)
 attempts[-1]=rec if rec not in attempts else attempts[-1]
 # Choose best quoted combination if under target.
 usable=[a for a in attempts if choose(a['rfq'].get('quotes'),3)]
 chosen=max(usable,key=net) if usable else rec
 if chosen is not rec:
  print('Requoting best earlier combination',stats(chosen['legs']),net(chosen),flush=True)
  chosen=ask_quote(tier,chosen['legs'],3)
  clear_bad(tier,chosen)
  if not choose(chosen['rfq'].get('quotes'),3):
   chosen=ask_quote(tier,rec['legs'],3);clear_bad(tier,chosen)
 if not choose(chosen['rfq'].get('quotes'),3):
  chosen=ask_quote(tier,chosen['legs'],3,wait=15);clear_bad(tier,chosen)
 save(D+f'latest_{tier}X.json',chosen)
 save(D+f'legs_{tier}X.json',chosen['legs'])
 check(chosen['legs'])
 mode='target' if net(chosen)>=tier or (choose(chosen['rfq'].get('quotes'),3) and choose(chosen['rfq']['quotes'],3)[0]['mult']>=tier) else 'best'
 if mode=='best' and os.environ.get('ALLOW_FALLBACK')!='1':
  print('HOLD: target not reached',net(chosen),flush=True);return
 subprocess.run([sys.executable,D+'place.py',str(tier),mode],check=True)

if __name__=='__main__':
 run(int(sys.argv[1]))
