import sys,json,time,os,glob,fcntl,math,collections,random,subprocess
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live')
sys.path.insert(0,'/workspace/master-betting')
from place_base import *
import execlive as E

STAKE=2.50
PREFIX='D29_LIVE'

def close(rec):
 try:
  if rec and rec.get('rfq',{}).get('rfq_id'):rq.delete_rfq(transport(),rec['rfq']['rfq_id'])
 except Exception as e:print('cleanup',type(e).__name__,flush=True)

def rebuild():
 print('Rebuilding candidates',flush=True)
 with open(D+'build_latest.log','w') as f:
  p=subprocess.run([sys.executable,D+'build_full.py'],stdout=f,stderr=subprocess.STDOUT,timeout=90)
 if p.returncode:raise RuntimeError('Candidate rebuild failed; see build_latest.log')
 E.C.clear();E.C.update(json.load(open(D+'candidates.json')))
 # Avoid props in games already well into a blowout.
 filtered=[]
 for l in E.C['legs']:
  if l.get('player'):
   try:
    import re
    scores=[int(x) for x in re.findall(r' ([0-9]+)(?= /| ;)',l['game_state'])]
    if len(scores)==2 and abs(scores[0]-scores[1])>=20:continue
   except Exception:pass
   if l.get('player_already_hit'):continue
  filtered.append(l)
 E.C['legs']=filtered
 print('Candidates',stats(E.C['legs']),flush=True)

def used():
 u=collections.Counter()
 if os.path.exists(ROOT+'data/real_kalshi_combos.jsonl'):
  for f in glob.glob(ROOT+'data/real_bets/2026-12-29_'+PREFIX+'_*.json'):
   try:d=json.load(open(f))
   except:continue
   if d.get('placed') and '_TOPUP' not in str(d.get('ticket')):
    for l in d.get('legs',[]):u[key(l)]+=1
 return u

def build(tier,seed=0):
 u=used();rng=random.Random(seed+tier)
 cs=list(E.C['legs'])
 # Prefer lower qualifying prices to reach the target with fewer legs.
 noise={key(l):rng.random() for l in cs}
 def score(l):
  return -math.log(1/float(l['side_ask'])) + .035*u[key(l)] + .025*noise[key(l)]
 # Build a diversified core first.
 sel=[]
 for maxg in range(1,13):
  while posted(sel)<tier and len(sel)<100:
   options=sorted((l for l in cs if compatible(sel,l,maxg)),key=lambda l:
      score(l)+(.012 if maxg>1 and any(x['game']==l['game'] for x in sel) else 0))
   if not options:break
   sel.append(dict(options[0]))
  if posted(sel)>=tier:break
 return sel

def fill_missing(sel,tier,exclude):
 out=list(sel)
 for l in sorted(E.C['legs'],key=lambda x:x['side_ask']):
  if posted(out)>=tier:break
  if key(l) in exclude or any(x['ticker']==l['ticker'] for x in out):continue
  if compatible(out,l,12):out.append(dict(l))
 return out

def get_quote(rec,remaining):
 return choose(rec.get('rfq',{}).get('quotes') or [],remaining) if rec else None

def quote(tier,legs,stake=STAKE):
 rec=E.ask_quote(tier,legs,stake=stake,wait=5)
 for l in rec['legs']:
  if 'series' not in l:raise RuntimeError('Quote lost leg metadata')
 return rec

def requote_same(rec,stake):
 s,rid,b=rq.create_rfq(transport(),rec['rfq']['market_ticker'],stake)
 if s not in (200,201) or not rid:return None
 qs=rq.poll_quotes(transport(),rid,wait_s=5,user_id=fp.OUR_USER_ID)
 out=dict(rec);out.update(stake=stake,rfq=dict(rfq_id=rid,market_ticker=rec['rfq']['market_ticker'],quotes=qs),quoted_at=time.time())
 print('requote',rec['label'],[i for i,q in ranked(qs)][:3],flush=True)
 return out

def value(rec):
 z=get_quote(rec,STAKE)
 return z[0]['mult'] if z else 0

def place(tier):
 label=f'{PREFIX}_{tier}X'
 if existing(tier):
  print('Already placed',label,flush=True);return
 for p in glob.glob(D+'pending_*.json'):
  d=json.load(open(p))
  if d['state'] in ('accepting','accepted_unverified'):raise RuntimeError('Unresolved pending acceptance '+p)
 with open(ROOT+'data/real_kalshi_combos.jsonl') as f:
  for line in f:
   try:d=json.loads(line)
   except:continue
   if d.get('ticket')==label and d.get('placed'):raise RuntimeError('Already logged '+label)

 records=[];row=None;exclude=set();legs=build(tier)
 try:
  for attempt in range(4):
   legs=[l for l in legs if key(l) not in exclude]
   legs=fill_missing(legs,tier,exclude)
   if len(legs)<2:raise RuntimeError('Not enough qualified legs')
   rec=quote(tier,legs)
   records.append(rec)
   bad=list(rec.get('bad') or [])
   for b in bad:exclude.add(b['ticker']+':'+b['side'])
   for x in rec['rfq'].get('collection_conflict_log') or []:
    if x.get('dropped'):
     for l in E.C['legs']:
      if l['ticker']==x['dropped']:exclude.add(key(l))

   if value(rec)<tier*.85 and attempt<3:
    second=None
    missing=posted(rec['legs'])<tier*.98
    if missing or not value(rec):
     improved=fill_missing(rec['legs'],tier,exclude)
     if {key(x) for x in improved}!={key(x) for x in rec['legs']}:
      second=quote(tier,improved)
     elif rec['rfq'].get('market_ticker'):
      second=requote_same(rec,STAKE)
    elif rec['rfq'].get('market_ticker'):
     second=requote_same(rec,STAKE)
    if second:
     records.append(second)
     for b in second.get('bad') or []:exclude.add(b['ticker']+':'+b['side'])

   candidates=sorted([r for r in records if value(r)>0],key=value,reverse=True)
   restart=False
   for r in candidates:
    z=get_quote(r,STAKE)
    print('ACCEPTING',label,z[0],flush=True)
    result=accept(tier,label,r,z[1])
    if isinstance(result,dict):
     row=result;break
    records.remove(r);close(r)
    if result=='invalid':
     good,bad2=refresh(transport(),r['legs'])
     for b in bad2:exclude.add(b['ticker']+':'+b['side'])
    if len([x for x in records if value(x)>0])==0:break
   if row:break
   legs=[l for l in rec['legs'] if key(l) not in exclude]
   if attempt>=1:
    rebuild()
  if not row:raise RuntimeError('Ticket not filled '+label)
 finally:
  for r in records:close(r)

 for n in range(1,5):
  spent=sum(float(x['stake']) for x in existing(tier))
  remaining=round(STAKE-spent,4)
  if remaining<.12:break
  tr=None
  try:
   tr=requote_same(dict(label=label,rfq=dict(market_ticker=row['ticker']),legs=row['legs']),max(.01,round(remaining/1.03,2)))
   if not tr:break
   fits=[z for z in ranked(tr['rfq']['quotes']) if z[0]['cost']+z[0]['fee']<=remaining+.02]
   if not fits:
    close(tr);tr=None
    tr=requote_same(dict(label=label,rfq=dict(market_ticker=row['ticker']),legs=row['legs']),max(.01,round(remaining*.65,2)))
    if tr:fits=[z for z in ranked(tr['rfq']['quotes']) if z[0]['cost']+z[0]['fee']<=remaining+.02]
   reasonable=[z for z in fits if z[0]['mult']>=row['filled_mult']*.75]
   if not reasonable:
    print('No topup quote',label,flush=True);break
   got=accept(tier,label+f'_TOPUP{n}',tr,reasonable[0][1])
   if not isinstance(got,dict):break
  finally:
   if tr:close(tr)

 rows=existing(tier)
 stake=sum(x['stake'] for x in rows);pay=sum(x['payout'] for x in rows)
 print('TOTAL',label,json.dumps(dict(stake=round(stake,4),payout=round(pay,2),multiplier=round(pay/stake,2),**stats(rows[0]['legs']))),flush=True)

def main():
 lock=open(ROOT+'data/afternoon_ladder_2026-12-29.lock','a')
 fcntl.flock(lock,fcntl.LOCK_EX)
 bp=D+f'balance_{PREFIX}.json'
 if os.path.exists(bp):bal=json.load(open(bp))
 else:bal=dict(before=balance(transport()),before_at=datetime.now(PT).isoformat())
 save(bp,bal);print('BALANCE',bal,flush=True)
 tiers=[int(x) for x in sys.argv[1:]] or [50,100,250,500,1000]
 try:
  for i,tier in enumerate(tiers):
   if existing(tier):continue
   if i==0 or i==3:rebuild()
   place(tier)
 finally:
  bal.update(after=balance(transport()),after_at=datetime.now(PT).isoformat())
  save(bp,bal);print('BALANCE',bal,flush=True)

if __name__=='__main__':main()
