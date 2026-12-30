import sys,json,time,os,glob,fcntl,math,collections,random,subprocess
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live80')
sys.path.insert(0,'/workspace/master-betting')
from place_base import *
import execlive as E

FLOOR=.80; STAKE=fp.default_ticket_stake()
PREFIX='D29_LIVE80'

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

def score_leg(l,u,noise):
 p=float(l['side_ask'])
 model=l.get('model_p') if l.get('model_p') is not None else float(l.get('live_p') or p)
 edge=float(model)-p
 # Prefer low prices, but favor legs with a cushion above the moving market price.
 out=p+.06*u[key(l)]+.015*noise.get(key(l),0)
 if edge<.02:out+=.065
 elif edge<.035:out+=.030
 live=l.get('live_p')
 if live is not None and float(live)<p+.015:out+=.035
 if l.get('segment')!='full':out+=.015
 if float(l.get('live_p') or model)<FLOOR+.025:out+=.02
 out+=max(0,p-float(l['side_bid']))*.3
 return out

def build(tier,seed=0):
 u=used();rng=random.Random(seed+tier)
 cs=list(E.C['legs'])
 noise={key(l):rng.random() for l in cs}
 ordered=sorted(cs,key=lambda l:score_leg(l,u,noise))
 sel=[]
 for maxg in range(1,13):
  for l in ordered:
   if posted(sel)>=tier or len(sel)>=100:break
   if compatible(sel,l,maxg):sel.append(dict(l))
  if posted(sel)>=tier or len(sel)>=100:break
 # Prune unnecessary high-priced legs if the remaining ticket still reaches target.
 for l in sorted(list(sel),key=lambda x:-x['side_ask']):
  rest=[x for x in sel if key(x)!=key(l)]
  if len(rest)>=2 and posted(rest)>=tier:sel=rest
 return sel

def fill_missing(sel,tier,exclude):
 out=list(sel)
 u=used()
 for l in sorted(E.C['legs'],key=lambda x:score_leg(x,u,{})):
  if posted(out)>=tier:break
  if key(l) in exclude or any(x['ticker']==l['ticker'] for x in out):continue
  if compatible(out,l,12):out.append(dict(l))
 return out

def get_quote(rec,remaining):
 return choose(rec.get('rfq',{}).get('quotes') or [],remaining) if rec else None

def quote(tier,legs,stake=None):
 global STAKE
 if stake is None:
  STAKE=fp.default_ticket_stake()
  stake=STAKE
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

 records=[];row=None;exclude=set()
 try:
  for attempt in range(12):
   # Refresh the complete available candidate pool before constructing the ticket.
   candidates=[l for l in E.C['legs'] if key(l) not in exclude]
   if attempt in (3,6) or len(candidates)<3:
    rebuild()
    exclude.clear()
    candidates=list(E.C['legs'])
   elif attempt>0:
    rebuild()
    exclude.clear()
   legs=build(tier,seed=attempt)
   # After repeated live-price changes, use fewer qualified legs to complete the ticket.
   if attempt>=3 and legs:
    cap=14 if attempt<6 else 8
    reduced=[]
    for leg in legs:
     if len(reduced)>=cap:break
     reduced.append(leg)
    legs=reduced
   if len(legs)<2:raise RuntimeError('Not enough qualified legs')
   rec=quote(tier,legs)
   records.append(rec)
   for b in rec.get('bad') or []:
    E.C['legs']=[l for l in E.C['legs'] if key(l)!=b['ticker']+':'+b['side']]

   z=get_quote(rec,STAKE)
   if z:
    print('ACCEPTING',label,z[0],flush=True)
    result=accept(tier,label,rec,z[1])
    if isinstance(result,dict):
     row=result;break
     pass
   else:
    improved=fill_missing(rec['legs'],tier,exclude|{key(x) for x in rec['legs']})
    if rec['rfq'].get('market_ticker'):
     second=requote_same(rec,STAKE)
     if second:
      records.append(second)
      z=get_quote(second,STAKE)
      if z:
       result=accept(tier,label,second,z[1])
       if isinstance(result,dict):
        row=result;break

   for x in rec['rfq'].get('collection_conflict_log') or []:
    dropped=x.get('dropped')
    if dropped:
     # Suppress the dropped leg only if it was unavailable; conflicting legs can
     # still be used when a different combination is selected.
     if x.get('code') in getattr(fp,'UNAVAILABLE_CODES',[]):
      exclude.update(key(l) for l in E.C['legs'] if l['ticker']==dropped)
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
   if i>0:rebuild()
   elif i==0:rebuild()
   try:
    place(tier)
   except Exception as e:
    import traceback,glob as _glob
    traceback.print_exc()
    unresolved=False
    for pp in _glob.glob(D+'pending_*.json'):
     if json.load(open(pp)).get('state') in ('accepting','accepted_unverified'):
      unresolved=True
    if unresolved or existing(tier):
     raise
    print('Ticket failed; continuing with remaining tickets',tier,repr(e),flush=True)
 finally:
  bal.update(after=balance(transport()),after_at=datetime.now(PT).isoformat())
  save(bp,bal);print('BALANCE',bal,flush=True)

if __name__=='__main__':main()
