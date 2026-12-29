#!/usr/bin/env python3
"""Round 194: read-only placed-ticket/terminal-market join and clustering."""
import collections, datetime as dt, hashlib, json, math, re
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
R=Path('/workspace/master-betting'); O=R/'research/model_continuous/round_194'
INDEX=R/'data/real_kalshi_combos.jsonl'; CACHE=R/'research/strategy_lab/cache/kalshi_markets.json'; REF=R/'research/model_continuous/round_18/settlement_refresh.json'
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def num(v):
 try:
  n=float(v)
  return n if math.isfinite(n) else None
 except (TypeError,ValueError):return None
def first(l, keys):
 for k in keys:
  v=num(l.get(k))
  if v is not None and 0<=v<=1:return v,k
 return None,None
def sport(t):
 for prefix,s in [('KXNBA','NBA'),('KXNFL','NFL'),('KXNHL','NHL'),('KXNCAAMB','NCAAB'),('KXNCAAB','NCAAB'),('KXNCAAF','NCAAF'),('KXMLB','MLB')]:
  if t.startswith(prefix):return s
 return None
def game(t):
 m=re.match(r'^KX[A-Z0-9]+-(\d{2}(?:OCT|NOV|DEC)\d{2}[A-Z0-9]+)-',t)
 return m.group(1) if m else None
cache=json.loads(CACHE.read_text()); refresh=json.loads(REF.read_text())['records']; public_path=O/'public_markets.json'; public=json.loads(public_path.read_text()) if public_path.exists() else {}; records=[]; excluded_tickets=[]; seen=set(); files={}; ticket_count=0
for line_no,line in enumerate(INDEX.read_text().splitlines(),1):
 try: r=json.loads(line)
 except json.JSONDecodeError:continue
 f=r.get('legs_file') or r.get('receipt'); time=r.get('placed_at') or r.get('fill_time_utc') or r.get('ts_pt'); market=r.get('market_ticker');
 if not(f and time and market):continue
 try: day=dt.datetime.fromisoformat(time.replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
 except (ValueError,TypeError):continue
 if day>'2026-11-30':continue
 # Preclude opening either prohibited Nov 29 live ticket's files or scoring their markets.
 if day=='2026-11-29' and ('live' in (str(f)+str(r.get('source',''))).lower()):
  excluded_tickets.append({'line':line_no,'file':f,'reason':'prohibited_nov29_live'});continue
 if market in seen:excluded_tickets.append({'line':line_no,'file':f,'reason':'duplicate_ticket'});continue
 if not (num(r.get('contracts')) is not None and num(r.get('contracts'))>0 and (r.get('order_id') or r.get('source')=='kalshi_api_fill')):
  excluded_tickets.append({'line':line_no,'file':f,'reason':'unverified_fill'});continue
 pth=R/f
 if not pth.is_file():excluded_tickets.append({'line':line_no,'file':f,'reason':'file_missing'});continue
 try:
  data=json.loads(pth.read_text()); legs=data if isinstance(data,list) else data.get('legs')
 except (ValueError,AttributeError):legs=None
 if not isinstance(legs,list):excluded_tickets.append({'line':line_no,'file':f,'reason':'legs_not_list'});continue
 seen.add(market);ticket_count+=1;files[f]=digest(pth)
 dupe=collections.Counter((str(x.get('ticker') or x.get('kalshi_ticker') or x.get('market_ticker') or ''),str(x.get('side') or '').lower()) for x in legs if isinstance(x,dict))
 for i,l in enumerate(legs):
  if not isinstance(l,dict):records.append({'ticket':market,'leg_index':i,'status':'leg_not_object'});continue
  t=str(l.get('ticker') or l.get('kalshi_ticker') or l.get('market_ticker') or ''); side=str(l.get('side') or '').lower(); g=game(t); sp=sport(t)
  p,ps=first(l,['model_p','p','hit_prob','calibrated']); ask,aks=first(l,['market_ask','ask_now','price','ask','live_ask','pool_ask'])
  if ask is None and side=='yes':
   av=num(l.get('yes_ask'))
   if av is not None and 0<=av<=100:ask=av/100 if av>1 else av;aks='yes_ask'
  row={'ticket':market,'ticket_id':r.get('id'),'ticket_date_pt':day,'legs_file':f,'leg_index':i,'ticker':t,'side':side,'sport':sp,'game':g,'p':p,'p_field':ps,'ask':ask,'ask_field':aks,'duplicate_in_ticket':dupe[(t,side)]>1}
  if not t:row['status']='missing_ticker'
  elif side not in ('yes','no'):row['status']='missing_or_invalid_side'
  elif row['duplicate_in_ticket']:row['status']='duplicate_within_ticket'
  # Exclude all Nov 29 event outcomes to ensure no prohibited live-ticket settlement is read.
  elif re.search(r'-26NOV29',t):row['status']='nov29_settlement_excluded'
  else:
   cr=cache.get(t) or {}; rr=(refresh.get(t) or {}).get('body',{}).get('market',{})
   market_result=rr.get('result') if rr.get('status')=='finalized' else cr.get('result'); status=rr.get('status') if rr.get('status')=='finalized' else cr.get('status')
   row['settlement_source']='round_18/settlement_refresh.json' if rr.get('status')=='finalized' else 'strategy_lab/cache/kalshi_markets.json'
   if status!='finalized' and t in public:
    pr=public[t]; status=pr.get('status'); market_result=pr.get('result'); row['settlement_source']='round_194/public_markets.json'
    if pr.get('market_type') not in (None,'binary') or str(pr.get('expiration_value','')).lower() in ('cancelled','canceled'): market_result='scalar_or_cancelled'
   row['market_status']=status;row['market_result']=market_result
   if status!='finalized':row['status']='missing_or_nonfinal'
   elif market_result not in ('yes','no'):row['status']='void_scalar_or_unknown'
   elif rr and cr.get('status')=='finalized' and cr.get('result') in ('yes','no') and rr.get('result') in ('yes','no') and rr['result']!=cr['result']:row['status']='conflicting_settlements'
   else:row['status']='graded';row['hit']=int(side==market_result)
  records.append(row)

def score(label, rows, rng):
 groups=collections.defaultdict(list)
 for x in rows:
  if x.get('status')=='graded' and x.get('p') is not None and 0<x['p']<1 and x.get('sport') and x.get('game'):
   groups[(x['ticket'],x['sport'],x['game'])].append(x)
 groups={k:v for k,v in groups.items() if len(v)>=2}
 legs=[x for group in groups.values() for x in group]; n=len(legs); misses=sum(1-x['hit'] for x in legs)
 out={'split':label,'n_legs':n,'n_tickets':len({x['ticket'] for x in legs}),'n_games':len({(x['sport'],x['game']) for x in legs}),'n_bundles':len(groups),'misses':misses,'D':None,'null_5_95':None,'p_null_ge':None,'logit_shift':None}
 if n==0 or misses in (0,n):return out
 q=np.array([1-x['p'] for x in legs]); logits=np.log(q/(1-q)); target=misses/n
 lo,hi=-50.,50.
 for _ in range(100):
  mid=(lo+hi)/2; mean=np.mean(1/(1+np.exp(-(logits+mid))))
  if mean<target:lo=mid
  else:hi=mid
 shift=(lo+hi)/2; q=1/(1+np.exp(-(logits+shift))); ends=np.cumsum([len(v) for v in groups.values()]); starts=np.r_[0,ends[:-1]]
 ev=np.add.reduceat(q,starts); var=np.add.reduceat(q*(1-q),starts); den=var.sum(); m=np.add.reduceat(np.array([1-x['hit'] for x in legs]),starts); obs=float(np.sum((m-ev)**2)/den)
 draws=(rng.random((2000,n))<q).astype(np.int8); sm=np.add.reduceat(draws,starts,axis=1); null=np.sum((sm-ev)**2,axis=1)/den
 out.update(D=obs,null_5_95=[float(x) for x in np.quantile(null,[.05,.95])],p_null_ge=float(np.mean(null>=obs)),logit_shift=shift)
 return out
rng=np.random.default_rng(194); graded=[x for x in records if x['status']=='graded']; splits=[('all',graded)]+[(s,[x for x in graded if x.get('sport')==s]) for s in ('NBA','NHL','NFL','NCAAB','NCAAF','MLB')]+[(s.upper(),[x for x in graded if x.get('side')==s]) for s in ('yes','no')]; scores=[score(k,v,rng) for k,v in splits]
paired=[x for x in graded if x.get('p') is not None and x.get('ask') is not None]; unique=set((x['ticker'],x['side']) for x in paired)
summary={'sources':{'index_sha256':digest(INDEX),'cache_sha256':digest(CACHE),'refresh_sha256':digest(REF),'public_sha256':digest(public_path) if public_path.exists() else None,'legs_file_sha256':files},'tickets_loaded':ticket_count,'excluded_tickets':excluded_tickets,'statuses':dict(collections.Counter(x['status'] for x in records)),'graded_tickets':len({x['ticket'] for x in graded}),'graded_games':len({(x['sport'],x['game']) for x in graded if x.get('sport') and x.get('game')}),'paired_occurrences':len(paired),'paired_unique_sides':len(unique),'scores':scores}
(O/'legs.jsonl').write_text(''.join(json.dumps(x,sort_keys=True)+'\n' for x in records));(O/'results.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in summary.items() if k!='sources'},indent=2))
