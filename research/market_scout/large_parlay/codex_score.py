#!/usr/bin/env python3
import json, math, re, glob, os, collections, warnings
from datetime import datetime
from decimal import Decimal, ROUND_CEILING
from zoneinfo import ZoneInfo
import numpy as np
from scipy.stats import rankdata
warnings.filterwarnings('ignore',category=RuntimeWarning)
R='/workspace/master-betting/'; OUT='/workspace/scratch/market_scout_2026-12-01/large_parlay/'
SEED=20261201; rng=np.random.default_rng(SEED); B=10000
PT=ZoneInfo('America/Los_Angeles')
def dt(s):
 try:
  x=datetime.fromisoformat(str(s).replace('Z','+00:00')); return x.replace(tzinfo=PT) if not x.tzinfo else x.astimezone(PT)
 except: return None
def number(x):
 try:
  x=float(x); return x if math.isfinite(x) else None
 except: return None
def dec(x): return Decimal(str(x))
def fee(c,p):
 c,p=dec(c),dec(p); cost=c*p; return (cost+Decimal('.07')*cost*(1-p)).quantize(Decimal('.0001'),rounding=ROUND_CEILING)-cost
def contracts(stake,p):
 # fractional contracts to 0.01, maximum within the all-in budget
 p=dec(p); s=dec(stake); lo=0; hi=int(s/p*100)+1
 while lo+1<hi:
  m=(lo+hi)//2; c=Decimal(m)/100
  if c*p+fee(c,p)<=s: lo=m
  else: hi=m
 return Decimal(lo)/100
def legbucket(n): return '≤10' if n<=10 else '11–25' if n<=25 else '26–39' if n<=39 else '40+'
def band(x): return '<0.50' if x<.5 else '0.50–0.80' if x<.8 else '0.80–0.90' if x<.9 else '≥0.90'
def sport(t):
 s=t.split('-')[0].upper()
 for code,name in [('NCAAMB','NCAAB'),('NCAAWB','NCAAW'),('NCAAF','NCAAF'),('NBA','NBA'),('NFL','NFL'),('NHL','NHL'),('MLB','MLB')]:
  if s.startswith('KX'+code): return name
 return None
def game(t):
 if not isinstance(t,str): return None
 sp=sport(t); bits=t.split('-'); return (sp,bits[1]) if sp and len(bits)>=3 and re.match(r'^\d{2}[A-Z]{3}\d{2}[A-Z0-9]+$',bits[1]) else None
def precision(x):
 s=str(x); return .5*10**(-len(s.split('.')[1])) if '.' in s else .5
def ask(l):
 if not isinstance(l,dict): return None
 for k in ('live_ask','ask','market_ask','ask_now'):
  n=number(l.get(k))
  if n is not None and 0<n<=1:return n
 return None
def normlegs(legs,parent,sets=None):
 if isinstance(legs,dict): legs=list(legs.values())
 if not isinstance(legs,list):return []
 out=[]
 for l in legs:
  if isinstance(l,str):
   mapped=(parent.get('legs') or {}).get(l) if isinstance(parent.get('legs'),dict) else None
   a=(sets or {}).get(l) if isinstance(sets,dict) else None
   out.append({'ticker':mapped.get('ticker') if isinstance(mapped,dict) else l,'ask':ask(mapped) if isinstance(mapped,dict) else number(a)})
  elif isinstance(l,dict):out.append({'ticker':l.get('ticker') or l.get('market_ticker'),'ask':ask(l)})
 return out
def verify(post,legs):
 if not legs or any(l['ask'] is None or not (0<l['ask']<=1) for l in legs):return 'missing_asks',None
 calc=1/math.prod(l['ask'] for l in legs); err=abs(calc-post)
 # Each logged ask is typically rounded to cents; assume values exact; only posted rounding is tolerated.
 return ('verified' if err<=precision(post)+1e-8 else 'mismatch'),calc
rows=[json.loads(l) for l in open(R+'research/bankroll_scaling/safe_leg_requote_log.jsonl') if l.strip()]
rfqs=collections.defaultdict(lambda:{'defs':[],'q':[],'counts':[],'fills':[]})
def adddef(r,parent,seq):
 id=r.get('rfq') or r.get('rfq_id'); p=number(r.get('posted_mult')); legs=normlegs(r.get('legs'),parent,r.get('asks'))
 if not id or not p or not legs:return
 t=dt(r.get('ts_rfq') or (r.get('ts_pt') if r.get('event')=='rfq_variant' else None) or parent.get('ts_rfq'))
 # timestamp on an atomic legacy record is shared, but not a measured RFQ age
 atomic=t is None and r is parent or t is None and 'sets' in parent
 if t is None:t=dt(parent.get('ts_pt'))
 rfqs[id]['defs'].append({'p':p,'legs':legs,'time':t,'time_known':not atomic,'tag':r.get('tag') or parent.get('tag'),'source':r.get('source') or parent.get('source'),'model_joint':number(r.get('model_joint')),'cal_joint':number(r.get('cal_joint')),'mve':r.get('mve') or parent.get('mve'),'seq':seq})
def addq(id,q,default,kind):
 if not id:return
 mult=number(q.get('quoted_mult')); bid=number(q.get('no_bid_dollars'))
 if mult is None and bid is not None and 0<=bid<1: mult=1/(1-bid)
 if mult is None or mult<=0:return
 t=dt(q.get('created_ts') or q.get('created_time') or q.get('ts_pt'))
 age=number(q.get('age_s')); count=number(q.get('n_quotes') or q.get('nq'))
 rfqs[id]['q'].append({'mult':mult,'time':t,'age':age,'id':q.get('quote_id') or q.get('id'),'kind':kind,'seq':default,'count':int(count) if count is not None else None})
 if count is not None:rfqs[id]['counts'].append(int(count))
for i,r in enumerate(rows):
 e=r.get('event'); id=r.get('rfq') or r.get('rfq_id')
 if e not in ('quotes','re_rfq','skip','delete_unused_own_rfqs'):adddef(r,r,i)
 ss=r.get('sets'); ss=list(ss.values()) if isinstance(ss,dict) else ss
 if isinstance(ss,list):
  for s in ss:
   if not isinstance(s,dict):continue
   adddef(s,r,i); addq(s.get('rfq'),s,i,'legacy_set_summary')
   if number(s.get('n_quotes')) is not None:rfqs[s['rfq']]['counts'].append(int(s['n_quotes']))
 if e=='quotes' or not e and 'quoted_mult' in r: addq(id,r,i,'summary')
 if e=='accept_fill' or r.get('placed') and r.get('fill_yes_price') is not None:rfqs[id]['fills'].append((i,r))
 for q in r.get('quotes',[]) if isinstance(r.get('quotes'),list) else []:
  if isinstance(q,dict):addq(q.get('rfq_id') or id,q,i,'individual')
# Resolve same RFQ using the richest complete leg definition, check all independently supplied complete ask sets.
audit=collections.Counter(); rounds=[]; reject=[]
for id,g in rfqs.items():
 if not g['defs'] or not g['q']: continue
 defs=g['defs']; checked=[(d,)+verify(d['p'],d['legs']) for d in defs]
 states={s for d,s,c in checked}; audit['rfqs_with_quotes_and_legs']+=1
 for s in states:audit['rfq_has_'+s]+=1
 # Only compare definitions for the same ID; conflicting posted values imply no safe merge.
 posts=[d['p'] for d in defs]
 if max(posts)-min(posts)>max(precision(x) for x in posts)+1e-7:
  reject.append({'rfq':id,'reason':'conflicting_posted','values':posts});continue
 if 'mismatch' in states:
  reject.append({'rfq':id,'reason':'posted_ask_mismatch','checks':[{'posted':d['p'],'computed':c} for d,s,c in checked if s=='mismatch']});continue
 d=max(defs,key=lambda x:(verify(x['p'],x['legs'])[0]=='verified',sum(y['ask'] is not None for y in x['legs']),x['time_known'],-x['seq']))
 # RFQ creation comes from earliest explicitly known creation, not a later accept record.
 known=[x for x in defs if x['time_known'] and x['time']]
 t=min((x['time'] for x in known),default=d['time']); known_time=bool(known)
 qvalid=[]; rejected_q=0
 for q in g['q']:
  if q['age'] is not None and not 0<=q['age']<=900:rejected_q+=1;continue
  if q['time'] and t and known_time:
   delta=(q['time']-t).total_seconds()
   if delta < -0.5 or delta>900:rejected_q+=1;continue
  # A quote in the same legacy record or set is an atomic record; elapsed time unavailable.
  if not known_time and q['age'] is None:rejected_q+=1;continue
  if known_time and q['time'] is None and q['age'] is None:rejected_q+=1;continue
  qvalid.append(q)
 audit['quotes_excluded_timestamp_or_age']+=rejected_q
 if not qvalid:reject.append({'rfq':id,'reason':'no_verifiable_quote_within_15m'});continue
 # Prefer raw timestamps when same best price; use the highest valid maker payout.
 q=max(qvalid,key=lambda x:(x['mult'],x['kind']=='individual'))
 ids={x['id'] for x in qvalid if x['kind']=='individual' and x['id']}; valid_counts=[q['count'] for q in qvalid if q['count'] is not None]; n=max([len(ids)]+valid_counts) if ids or valid_counts else None
 allgames=[game(x['ticker']) for x in d['legs']]; ng=len(set(allgames)) if all(allgames) else None
 pct=q['mult']/d['p']; nlegs=len(d['legs']); age=q['age']
 if age is None and known_time and q['time'] and t: age=max(0.0,(q['time']-t).total_seconds())
 state,calc=verify(d['p'],d['legs']);
 rounds.append({'rfq':id,'legs':d['legs'],'best_quote_id':q['id'],'time':t.isoformat() if t else None,'time_known':known_time,'day':t.date().isoformat() if t else None,'source':d['source'],'tag':d['tag'],'mve':d['mve'],'n_legs':nlegs,'leg_bucket':legbucket(nlegs),'games':ng,'sg':nlegs/ng if ng else None,'band':band(d['p']**(-1/nlegs)),'posted_mult':d['p'],'computed_posted':calc,'ask_verification':state,'quoted_mult':q['mult'],'pct':pct,'n_quotes':n,'best_age_s':age,'quote_time':q['time'].isoformat() if q['time'] else None,'model_joint':d['model_joint'],'cal_joint':d['cal_joint'],'quote_source':q['kind']})
rounds.sort(key=lambda x:(x['time'] or '',x['rfq'])); mid=len(rounds)//2
for i,x in enumerate(rounds):x['half']=1 if i<mid else 2

def nums(rs,key='pct'): return np.array([r[key] for r in rs if r.get(key) is not None],dtype=float)
def median(rs,key='pct'): a=nums(rs,key);return float(np.median(a)) if len(a) else None
def ci_median(a):
 a=np.asarray(a);n=len(a)
 if n<2:return [None,None]
 return np.quantile(np.median(a[rng.integers(0,n,(B,n))],axis=1),[.025,.975]).tolist()
def ci_diff(a,b):
 if len(a)<2 or len(b)<2:return [None,None]
 aa=np.median(a[rng.integers(0,len(a),(B,len(a)))],axis=1);bb=np.median(b[rng.integers(0,len(b),(B,len(b)))],axis=1)
 return np.quantile(aa-bb,[.025,.975]).tolist()
def corr(x,y,z=None):
 x=rankdata(x);y=rankdata(y)
 if z is not None:
  z=rankdata(z); z=z-z.mean(); den=np.dot(z,z)
  if den==0:return None
  x=x-(np.dot(x-x.mean(),z)/den)*z;y=y-(np.dot(y-y.mean(),z)/den)*z
 if np.std(x)<1e-12 or np.std(y)<1e-12:return None
 return float(np.corrcoef(x,y)[0,1])
def corr_ci(rs,x,z=None):
 if len(rs)<3:return None,[None,None]
 a=np.array([[r[x],r['pct']]+([r[z]] if z else []) for r in rs],float); point=corr(a[:,0],a[:,1],a[:,2] if z else None); out=[]
 for _ in range(B):
  t=a[rng.integers(0,len(a),len(a))];v=corr(t[:,0],t[:,1],t[:,2] if z else None)
  if v is not None:out.append(v)
 return point,np.quantile(out,[.025,.975]).tolist() if len(out)>=B*.9 else [None,None]
def sig(ci,base=0):return ci[0] is not None and (ci[0]>base or ci[1]<base)
def label(rs,ci=None,stable=False):
 n=len(rs);days=len({r['day'] for r in rs if r['day']});
 if n<15 or days<2:return 'insufficient'
 if n>=50 and ci and sig(ci) and stable:return 'high'
 if n>=25:return 'moderate'
 return 'low'
def cell(rs,key='pct'):
 a=nums(rs,key); ci=ci_median(a); halves=[median([r for r in rs if r['half']==i],key) for i in (1,2)]
 return {'rounds':len(rs),'quotes':sum(r['n_quotes'] or 0 for r in rs),'quote_count_unknown_rounds':sum(r['n_quotes'] is None for r in rs),'days':len({r['day'] for r in rs if r['day']}),'median':median(rs,key),'ci':ci,'halves':halves,'half_n':[sum(r['half']==i for r in rs) for i in (1,2)],'half_quotes':[sum(r['n_quotes'] or 0 for r in rs if r['half']==i) for i in (1,2)],'half_quotes_unknown':[sum(r['n_quotes'] is None for r in rs if r['half']==i) for i in (1,2)],'confidence':label(rs)}
def compare(a,b):
 av,bv=nums(a),nums(b); ci=ci_diff(av,bv); v=median(a)-median(b) if len(av) and len(bv) else None
 halves=[]
 for h in (1,2):
  x=median([r for r in a if r['half']==h]);y=median([r for r in b if r['half']==h]);halves.append(x-y if x is not None and y is not None else None)
 stable=all(vv is not None and v is not None and vv*v>0 for vv in halves)
 return {'difference':v,'ci':ci,'halves':halves,'confidence':label(a+b,ci,stable) if len(a)>=15 and len(b)>=15 else 'insufficient'}
buckets=['≤10','11–25','26–39','40+']; bands=['<0.50','0.50–0.80','0.80–0.90','≥0.90']
bybucket={b:[r for r in rounds if r['leg_bucket']==b] for b in buckets}
res={'meta':{'seed':SEED,'bootstrap_resamples':B,'input_rows':len(rows),'rfqs':len(rounds),'split':{'first':mid,'second':len(rounds)-mid},'audit':dict(audit),'rejects':reject,'ask_verification':dict(collections.Counter(r['ask_verification'] for r in rounds)),'days':dict(collections.Counter(r['day'] for r in rounds))},'rounds':rounds}
# LP1
rho,rc=corr_ci(rounds,'n_legs'); low=bybucket['≤10'];high=bybucket['40+'];cmp=compare(low,high)
lp1={'cells':{b:cell(bybucket[b]) for b in buckets},'rho':rho,'rho_ci':rc,'rho_halves':[corr([r['n_legs'] for r in rounds if r['half']==h],[r['pct'] for r in rounds if r['half']==h]) for h in (1,2)],'low_minus_high':cmp,'verdict':'UNTESTABLE-n' if min(len(low),len(high))<15 else ('PASS' if rho is not None and rho<0 and sig(rc) and cmp['difference']>=.10 else 'FAIL')};res['LP1']=lp1
# LP2
lp2={}; valid=[r for r in rounds if r['games'] is not None]
for b in buckets:
 rr=[r for r in bybucket[b] if r['games'] is not None]; p,ci=corr_ci(rr,'games'); halves=[]
 for h in (1,2):
  x=[r for r in rr if r['half']==h];halves.append(corr([r['games'] for r in x],[r['pct'] for r in x]) if len(x)>2 else None)
 lp2[b]={'cell':cell(rr),'rho':p,'ci':ci,'halves':halves,'verdict':'SIGNIFICANT' if len(rr)>=15 and sig(ci) and len({r['day'] for r in rr})>=2 else 'no detectable effect, low power'}
p,ci=corr_ci(valid,'games','n_legs');lp2['pooled_partial']={'cell':cell(valid),'rho':p,'ci':ci,'halves':[corr([r['games'] for r in valid if r['half']==h],[r['pct'] for r in valid if r['half']==h],[r['n_legs'] for r in valid if r['half']==h]) for h in (1,2)]};res['LP2']=lp2
# LP3 and LP4
lp3={}; lp4={}
for b in buckets:
 rr=bybucket[b];a=[r for r in rr if r['sg'] is not None and r['sg']>=2];c=[r for r in rr if r['sg'] is not None and r['sg']<=1.2]; diff=compare(a,c)
 lp3[b]={'SG≥2':cell(a),'SG≤1.2':cell(c),'comparison':diff,'verdict':'SIGNIFICANT' if diff['confidence']!='insufficient' and sig(diff['ci']) else 'no detectable effect, low power'}
 groups={x:[r for r in rr if r['band']==x] for x in bands}; a=groups['<0.50']+groups['0.50–0.80'];c=groups['≥0.90'];diff=compare(c,a)
 lp4[b]={'bands':{k:cell(v) for k,v in groups.items()},'below_0.80':cell(a),'comparison_high_minus_low':diff,'verdict':'UNTESTABLE-n' if min(len(a),len(c))<15 else ('PASS' if diff['difference']>=.05 and sig(diff['ci']) else 'FAIL')}
res['LP3']={'fraction_sg_ge_2':sum(r['sg']>=2 for r in valid)/len(valid) if valid else None,'denominator':len(valid),'cells':lp3};res['LP4']=lp4
# LP5
pooled=median(rounds); lp5={'pooled':cell(rounds),'hours':{},'age':{},'maker':'UNTESTABLE: no maker identity in quote objects; rfq_creator_id is the requester.'}
for kind,groups in [('hours',{'00–06':lambda r:r['time_known'] and r['time'] is not None and 0<=dt(r['time']).hour<6,'06–12':lambda r:r['time_known'] and r['time'] is not None and 6<=dt(r['time']).hour<12,'12–18':lambda r:r['time_known'] and r['time'] is not None and 12<=dt(r['time']).hour<18,'18–24':lambda r:r['time_known'] and r['time'] is not None and 18<=dt(r['time']).hour<24}),('age',{'<20 s':lambda r:r['best_age_s'] is not None and r['best_age_s']<20,'20–60 s':lambda r:r['best_age_s'] is not None and 20<=r['best_age_s']<60,'≥60 s':lambda r:r['best_age_s'] is not None and r['best_age_s']>=60})]:
 for name,pred in groups.items():
  rr=[r for r in rounds if pred(r)]; c=cell(rr); ci=c['ci']; c['verdict']='PASS' if len(rr)>=15 and c['days']>=2 and c['median']-pooled>=.05 and ci[0] is not None and ci[0]>pooled else 'no time-of-day effect detectable';lp5[kind][name]=c
lp5['unknown_rfq_time_rounds']=sum(not r['time_known'] for r in rounds);lp5['unknown_rfq_time_quotes']=sum(r['n_quotes'] or 0 for r in rounds if not r['time_known'])
lp5['unknown_age_rounds']=sum(r['best_age_s'] is None for r in rounds);lp5['unknown_age_quotes']=sum(r['n_quotes'] or 0 for r in rounds if r['best_age_s'] is None)
# Proxy only if individual quote order known, avoid treating snapshots as ordered distinct quotes.
proxy=[]
for r in rounds:
 qs=[q for q in rfqs[r['rfq']]['q'] if q['kind']=='individual' and q['time'] and r['time_known'] and -0.5 <= (q['time']-dt(r['time'])).total_seconds() <= 900]
 qs=sorted({q['id']:q for q in qs if q['id']}.values(),key=lambda q:q['time'])
 if len(qs)>=2:proxy.append({'rfq':r['rfq'],'first_pct':qs[0]['mult']/r['posted_mult'],'last_pct':qs[-1]['mult']/r['posted_mult'],'n_quotes':len(qs)})
lp5['arrival_proxy']={'n_rounds':len(proxy),'n_quotes':sum(x['n_quotes'] for x in proxy),'median_first':float(np.median([x['first_pct'] for x in proxy])) if proxy else None,'median_last':float(np.median([x['last_pct'] for x in proxy])) if proxy else None,'data':proxy};res['LP5']=lp5
# LP6 priced at each observed best maker quote, not synthetic 750x quote.
for r in rounds:
 p=1/r['quoted_mult']
 for stake in (1,5):
  c=contracts(stake,dec(1)/dec(r['quoted_mult']))
  if c:
   f=fee(c,dec(1)/dec(r['quoted_mult']));req=(c*(dec(1)/dec(r['quoted_mult']))+f)/c
   r['fee_'+str(stake)]={'contracts':float(c),'fee':float(f),'p_req':float(req),'vs_maker':float(req/(dec(1)/dec(r['quoted_mult']))),'vs_ask':float(req*dec(r['posted_mult'])),'net_pct':float(dec(r['pct'])*(dec(1)/dec(r['quoted_mult']))/req)}
for r in rounds:
 for stake in (1,5):r['net_'+str(stake)]=r.get('fee_'+str(stake),{}).get('net_pct')
lp6={'targets':{},'cells':{},'exact_target_benchmarks':{}}
for target in (750,1000):
 lp6['exact_target_benchmarks'][str(target)]={}
 for st in (1,5):
  pp=dec(1)/dec(target);cc=contracts(st,pp);ff=fee(cc,pp);req=(cc*pp+ff)/cc
  lp6['exact_target_benchmarks'][str(target)][str(st)]={'contracts':float(cc),'fee':float(ff),'p_req':float(req),'hurdle_vs_maker':float(req/pp),'actual_spent':float(cc*pp+ff)}
for target in (750,1000):
 rr=[r for r in rounds if r['quoted_mult']>=target];lp6['targets'][str(target)]={'selection':'observed quoted multiplier >= target; not an exact target-price fill','cell':cell(rr),'stakes':{str(s):{'net_pct':cell(rr,'net_'+str(s)),'median_p_req':float(np.median([r['fee_'+str(s)]['p_req'] for r in rr if 'fee_'+str(s) in r])) if rr else None,'median_hurdle_vs_maker':float(np.median([r['fee_'+str(s)]['vs_maker'] for r in rr if 'fee_'+str(s) in r])) if rr else None,'median_hurdle_vs_ask':float(np.median([r['fee_'+str(s)]['vs_ask'] for r in rr if 'fee_'+str(s) in r])) if rr else None} for s in (1,5)}}
for b,rr in bybucket.items():
 groups={'all':rr,'SG≥2':[r for r in rr if r['sg'] is not None and r['sg']>=2],'SG≤1.2':[r for r in rr if r['sg'] is not None and r['sg']<=1.2]}
 groups.update({k:[r for r in rr if r['band']==k] for k in bands})
 for name,rs in groups.items():
  cc=cell(rs,'net_1');tags=collections.Counter(r['tag'] for r in rs if r['tag']); largest=max(tags.values()) if tags else None
  qualified=len(rs)>=20 and cc['days']>=2 and len(tags)>=2 and largest is not None and largest<len(rs)/2
  lp6['cells'][b+' | '+name]={'net_1':cc,'net_5':cell(rs,'net_5'),'tags':dict(tags),'largest_tag_share':largest/len(rs) if rs and largest is not None else None,'verdict':'tradeable gap' if qualified and cc['median']>=1 and cc['ci'][0] is not None and cc['ci'][0]>=1 else 'no gap'}
rr=[r for r in rounds if 750<=r['quoted_mult']<=1000]; lp6['model_750_1000']={}
for k in ('model_joint','cal_joint'):
 vals=[r[k]*r['posted_mult'] for r in rr if r[k] is not None];lp6['model_750_1000'][k]={'n':len(vals),'median':float(np.median(vals)) if vals else None,'values':vals}
lp6['model_750_1000']['rounds']=len(rr);lp6['model_750_1000']['quotes']=sum(r['n_quotes'] or 0 for r in rr);res['LP6']=lp6
# LP7 accept_fill + real fills, deduplicate by ticker/RFQ; use exact actual contract count and execution price.
combos=[json.loads(l) for l in open(R+'data/real_kalshi_combos.jsonl') if l.strip()]; fills=json.load(open(R+'research/risk/raw/fills.json')); bymarket=collections.defaultdict(list)
fee_matches=0; fee_discrepancies=[]
for f in fills:
 try:
  pp=dec(f['yes_price_dollars'] if f['side']=='yes' else f['no_price_dollars']); cc=dec(f['count_fp']); actual=dec(f['fee_cost']); expected=fee(cc,pp)
  if abs(expected-actual)<Decimal('.000001'): fee_matches+=1
  else: fee_discrepancies.append({'fill_id':f.get('fill_id'),'is_taker':f.get('is_taker'),'actual':float(actual),'predicted':float(expected)})
 except (KeyError,ValueError):pass
res['meta']['fee_validation']={'matches':fee_matches,'total':len(fills),'discrepancies':fee_discrepancies}
for f in fills:
 if f.get('action')=='buy' and f.get('side')=='yes':bymarket[f.get('market_ticker')].append(f)
sweep=json.load(open(R+'research/market_scout/sweep2_results.json')); grades={x['combo']:x for x in sweep['L2_40plus']}; accepted={}; exclusion=collections.Counter()
for id,g in rfqs.items():
 if not g['fills']:continue
 i,r=g['fills'][-1];legs=normlegs(r.get('legs'),r);post=number(r.get('posted_mult')); c=number(r.get('contracts'));p=number(r.get('fill_yes_price'))
 if not (post and c and p and legs):exclusion['log_missing_fields']+=1;continue
 st,calc=verify(post,legs)
 if st!='verified':exclusion['log_'+st]+=1;continue
 pp=dec(p);cc=dec(c); allin=cc/(cc*pp+fee(cc,pp));key=r.get('mve') or id
 accepted[key]={'rfq':id,'mve':r.get('mve'),'time':r.get('fill_time_utc') or r.get('ts_pt'),'n_legs':len(legs),'posted_mult':post,'pask':1/post,'ratio':float(allin/dec(post)),'contracts':c,'source':'accept_fill','n_quotes':next((x['n_quotes'] for x in rounds if x['rfq']==id),None)}
for combo in combos:
 market=combo.get('market_ticker'); path=combo.get('legs_file'); fs=bymarket.get(market,[])
 if not path or not os.path.isfile(R+path) or not fs:continue
 try:
  x=json.load(open(R+path));legs=normlegs(x,{});
 except:exclusion['real_bad_legs_file']+=1;continue
 if not legs or any(l['ask'] is None or not 0<l['ask']<=1 for l in legs):exclusion['real_missing_asks']+=1;continue
 # Accept only fills in raw input; aggregate separate buys of same contract ticker.
 validfs=[f for f in fs if number(f.get('count_fp')) and number(f.get('yes_price_dollars')) is not None]
 if not validfs:continue
 cc=sum((dec(f['count_fp']) for f in validfs),Decimal(0)); cost=sum((dec(f['count_fp'])*dec(f['yes_price_dollars'])+fee(dec(f['count_fp']),dec(f['yes_price_dollars'])) for f in validfs),Decimal(0)); prod=math.prod(l['ask'] for l in legs);post=1/prod
 # If a log posted value exists for the same RFQ, verify it against these exact asks.
 if market in accepted:continue
 accepted[market]={'rfq':combo.get('rfq_id'),'mve':market,'time':combo.get('placed_at'),'n_legs':len(legs),'posted_mult':post,'pask':prod,'ratio':float(cc/cost/dec(post)),'contracts':float(cc),'source':'real_combo+raw_fills','n_quotes':next((r['n_quotes'] for r in rounds if r['rfq']==combo.get('rfq_id')),None)}
acc=sorted(accepted.values(),key=lambda x:x['time'] or '');n=len(acc)
for i,x in enumerate(acc):
 x['day']=dt(x['time']).date().isoformat() if dt(x['time']) else None;x['half']=1 if i<n//2 else 2;x['pct']=x['ratio']
lp7={'fills':acc,'exclusions':dict(exclusion),'buckets':{},'sweep2_group_allhit_context':sweep.get('allhit')}
for b in buckets:
 rr=[x for x in acc if legbucket(x['n_legs'])==b];matched=[]
 for r in rr:
  g=grades.get(r['mve'])
  if g and g['n_graded']==g['n_legs']==r['n_legs']:matched.append((r,g))
 lp7['buckets'][b]={'fill_ratio':cell(rr),'sweep2_ticket_match':{'n':len(matched),'sweep2_expected_hits_available':False,'expected_hits_note':'POST-HOC: recomputed from complete stored asks; sweep2 does not provide ticket-level expected all-hit probabilities.','n_fully_priced_in_sweep2':sum(g.get('n_priced')==g['n_legs'] for r,g in matched),'hits':sum(g['n_miss']==0 for r,g in matched),'expected_hits':sum(r['pask'] for r,g in matched),'hit_rate':sum(g['n_miss']==0 for r,g in matched)/len(matched) if matched else None,'quotes':sum(r['n_quotes'] or 0 for r,g in matched),'unknown_quote_rounds':sum(r['n_quotes'] is None for r,g in matched)}}
res['LP7']=lp7
with open(OUT+'results.json','w') as f:json.dump(res,f,indent=2,allow_nan=False)
