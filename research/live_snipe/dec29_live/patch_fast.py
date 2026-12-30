from pathlib import Path
D=Path('/workspace/master-betting/research/live_snipe/dec29_live')

def rep(s,a,b):
 assert a in s,a
 return s.replace(a,b,1)

p=D/'fullmodel.py';s=p.read_text()
s=rep(s,"if ask>=.99:return False,'no meaningful payout',{}",
         "if ask>=.99 and not l.get('_final_check'):return False,'no meaningful payout',{}")
s=rep(s,"if bid<.85 or ask-bid>.0601:","if bid<.80 or ask-bid>.1001:")
p.write_text(s)

p=D/'place_base.py';s=p.read_text()
s=rep(s," good,bad=refresh(t,legs)"," good,bad=refresh(t,[dict(l,_final_check=True) for l in legs])")
p.write_text(s)

p=D/'runlive.py';s=p.read_text()
a=s.index("def build(tier,seed=0):")
b=s.index("def get_quote(")
s=s[:a]+'''def score_leg(l,u,noise):
 p=float(l['side_ask'])
 model=l.get('model_p') if l.get('model_p') is not None else float(l.get('live_p') or p)
 edge=float(model)-p
 # Prefer low prices, but favor legs with a cushion above the moving market price.
 out=p+.06*u[key(l)]+.015*noise.get(key(l),0)
 if edge<.02:out+=.035
 elif edge<.035:out+=.015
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

'''+s[b:]

a=s.index(" records=[];row=None;exclude=set();legs=build(tier)")
b=s.index(" for n in range(1,5):")
s=s[:a]+''' records=[];row=None;exclude=set()
 try:
  for attempt in range(8):
   # Refresh the complete available candidate pool before constructing the ticket.
   candidates=[l for l in E.C['legs'] if key(l) not in exclude]
   if attempt in (3,6) or len(candidates)<3:
    rebuild()
    exclude.clear()
    candidates=list(E.C['legs'])
   elif attempt>0:
    fresh,bad=refresh(transport(),candidates)
    E.C['legs']=fresh
   legs=build(tier,seed=attempt)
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
    if result=='invalid':
     fresh,_=refresh(transport(),E.C['legs'])
     E.C['legs']=fresh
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

'''+s[b:]
p.write_text(s.replace(chr(34)*0 + "STAKE=2.50", "FLOOR=.90; STAKE=2.50", 1))
