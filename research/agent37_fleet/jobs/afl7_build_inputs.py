#!/usr/bin/env python3
"""AFL-7 safe input staging. Exports only; never opens databases."""
import os, sys, json, re, collections, hashlib, shutil, math, unicodedata, csv, ast
from pathlib import Path
import numpy as np, pandas as pd, pyarrow.parquet as pq

ROOT=Path('/workspace/master-betting')
F=ROOT/'research/agent37_fleet'
OUT=F/'jobs/afl7_inputs'
OUT.mkdir(exist_ok=True)
MAXD='2026-12-26'
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB']
MON={m:i+1 for i,m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}
SPORT_MAP={'nba':'NBA','nfl':'NFL','nhl':'NHL','cbb':'NCAAB','ncaab':'NCAAB','ncaamb':'NCAAB','cfb':'NCAAF','ncaaf':'NCAAF','mlb':'MLB'}

def num(x):
 try:
  if x is None or isinstance(x,(dict,list,tuple,bool)): return np.nan
  v=float(x)
  return v if np.isfinite(v) else np.nan
 except Exception: return np.nan

def pos(x):
 v=num(x)
 return v if np.isfinite(v) and v>0 else np.nan

def first(d,keys):
 for k in keys:
  v=pos(d.get(k))
  if np.isfinite(v): return v,k
 return np.nan,None

def tdate(t):
 if not isinstance(t,str): return None
 m=re.search(r'-(\d\d)([A-Z]{3})(\d\d)',t)
 if not m or m.group(2) not in MON:return None
 return f'20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}'

def pdate(v):
 if v is None:return None
 if isinstance(v,pd.Timestamp): v=v.isoformat()
 if not isinstance(v,str):return None
 if not re.match(r'^\d{4}-\d{2}-\d{2}',v):return None
 if len(v)>10 and (v.endswith('Z') or re.search(r'[+-]\d\d:\d\d$',v)):
  try:return pd.Timestamp(v).tz_convert('America/Los_Angeles').strftime('%Y-%m-%d')
  except Exception:pass
 return v[:10]

def sport_of(l):
 if not isinstance(l,dict):return 'UNKNOWN'
 for k in ['market_ticker','ticker','event_ticker','series','base_series']:
  s=str(l.get(k) or '').upper()
  for pre,sp in [('KXNBA','NBA'),('KXNHL','NHL'),('KXNFL','NFL'),('KXNCAAMB','NCAAB'),('KXNCAAB','NCAAB'),('KXNCAAF','NCAAF'),('KXMLB','MLB')]:
   if s.startswith(pre):return sp
 v=str(l.get('sport') or l.get('sport_from_series') or '').lower()
 if v in SPORT_MAP:return SPORT_MAP[v]
 if v:return 'OTHER'
 return 'UNKNOWN'

def combo_id(d):
 for k in ['mve','market_ticker','ticker','combo','combo_ticker','market','key']:
  v=d.get(k)
  if isinstance(v,str) and v.startswith('KXMVE'):return v
 return None

def load(p):
 p=Path(p)
 if p.suffix=='.parquet':return pd.read_parquet(p).to_dict('records')
 if p.suffix=='.csv':
  with open(p,newline='') as f:return list(csv.DictReader(f))
 if p.suffix in ('.jsonl','.ndjson'):
  out=[]
  with open(p,errors='replace') as f:
   for l in f:
    try:out.append(json.loads(l))
    except Exception:pass
  return out
 try:
  with open(p) as f:return [json.load(f)]
 except Exception:return []

def walk(o,ctx=None):
 ctx=dict(ctx or {})
 if isinstance(o,dict):
  for k in ['slate_date','date_pt','date','ts_pt','placed_at','ts_rfq','ts_utc']:
   d=pdate(o.get(k))
   if d:
    ctx['date']=d;break
  cid=combo_id(o)
  if cid:ctx['combo']=cid
  if isinstance(o.get('legs'),list) and o['legs'] and isinstance(o['legs'][0],dict):
   ctx['legs']=o['legs']
  yield o,ctx
  for k,v in o.items():
   if isinstance(v,(dict,list)):
    yield from walk(v,ctx)
 elif isinstance(o,list):
  for v in o:
   if isinstance(v,(dict,list)):yield from walk(v,ctx)

def allin_from_gross(g):
 if not np.isfinite(g) or g<1:return np.nan
 p=1/g
 return 1/(p+.07*p*(1-p))

def gross_from_allin(a):
 # solve 0.07 p^2 - 1.07 p + 1/a = 0
 a=np.asarray(a,float)
 c=1/a
 p=(1.07-np.sqrt(1.07**2-.28*c))/.14
 return 1/p

def inventory():
 cache=OUT/'rfq_inventory.csv'
 if cache.exists():
  return pd.read_csv(cache).path.tolist()
 fs=set(json.load(open('/tmp/afl7_files.json')))
 fs.update(l.strip() for l in open('/tmp/afl7_extra.txt') if l.strip())
 return sorted(f for f in fs if 'holdout' not in Path(f).name.lower() and not (ROOT/f).is_symlink())

def main():
 meta={'cutoff_inclusive':MAXD,'dropped':{}}
 for name in ['ticket_legs.parquet','tickets.parquet','rfq_mult_rows.parquet']:
  d=pd.read_parquet(F/'jobs/afl6_inputs'/name)
  for c in ['game_date','slate_date_ticket','date_min','date_max','slate_date']:
   if c in d:
    bad=d[c].notna() & (d[c].astype(str)>MAXD)
    meta['dropped'][name+':'+c]=int(bad.sum());d=d[~bad]
  if 'sport' in d:d=d[d.sport.isin(CORE)]
  d.to_parquet(OUT/name,index=False)

 T=pd.read_parquet(OUT/'ticket_legs.parquet')
 K=pd.read_parquet(OUT/'tickets.parquet')
 known={}
 for c,g in T.groupby('combo'):
  known[c]={'sports':sorted(set(g.sport)),'dates':sorted(set(g.game_date.astype(str)))}
 for r in K.itertuples():
  if r.combo not in known:
   known[r.combo]={'sports':str(r.sports).replace(',','+').split('+'),'dates':[str(r.date_min),str(r.date_max)]}

 files=inventory()
 print('inventory files',len(files),flush=True)
 primary=['data/real_kalshi_combos.jsonl','data/real_kalshi_combos_backfill.jsonl']
 files=sorted(set(files+[p for p in primary if (ROOT/p).exists()]))

 # Build canonical actual-fill records by merging all records of the same combo.
 groups=collections.defaultdict(list)
 inventory_rows=[]
 quote_rows=[]
 secondary=[]
 fee_fills={}
 counters=collections.Counter()

 for p in files:
  path=ROOT/p
  try:data=load(path)
  except Exception as e:
   inventory_rows.append({'path':p,'bytes':path.stat().st_size,'error':str(e)});continue
  n=0; nf=0; nq=0; future=0
  raw_source=p.startswith('data/') or p.startswith('research/live_snipe/') or p.startswith('research/grok_work/') or p.startswith('research/bankroll_scaling/safe_leg_requote') or p.startswith('research/discovery/gb145_rfq_experiments/rfq_round') or p.startswith('research/market_scout/') or p.startswith('research/execution_audit/')
  for top in data:
   for d,ctx in walk(top):
    if 'fee_cost' in d and 'count_fp' in d and 'yes_price_dollars' in d and raw_source:
     dt=pdate(d.get('created_time'))
     mt=d.get('market_ticker') or d.get('ticker') or ''
     if dt and dt<=MAXD and str(mt).startswith('KXMVE'):
      fid=d.get('fill_id') or d.get('trade_id')
      if fid:
       c=pos(d.get('count_fp')); pr=pos(d.get('yes_price_dollars')); fe=num(d.get('fee_cost'))
       if np.isfinite(c) and np.isfinite(pr) and np.isfinite(fe):
        fee_fills[fid]={'fill_id':fid,'combo':mt,'date':dt,'contracts':c,'price':pr,'fee':fe,'is_taker':bool(d.get('is_taker')),'side':str(d.get('side'))}
    has=any(k in d for k in ['posted_mult','filled_allin_mult','fill_multiple_net','quoted_mult','best_mult','allin_mult','mult_all_in','prod_ask'])
    cid=combo_id(d)
    if p in primary and cid:
     groups[cid].append((p,d))
    if not has:continue
    n+=1
    legs=d.get('legs') if isinstance(d.get('legs'),list) and d.get('legs') and isinstance(d['legs'][0],dict) else ctx.get('legs',[])
    legdates=[tdate(l.get('market_ticker') or l.get('ticker') or l.get('event_ticker')) for l in legs if isinstance(l,dict)]
    legdates=[x for x in legdates if x]
    dates=[]
    for k in ['slate_date','date_pt','date_games','date','game_date','placed_at_pt','placed_at','ts_pt','ts_rfq','ts_utc','fill_time_pt']:
     v=pdate(d.get(k))
     if v:dates.append(v)
    cid=cid or ctx.get('combo')
    if cid in known:legdates += known[cid]['dates']
    if any(x>MAXD for x in dates+legdates):
     future+=1;continue
    posted,_=first(d,['posted_mult'])
    if not np.isfinite(posted):
     pa,_=first(d,['prod_ask','ask_joint'])
     if np.isfinite(pa):posted=1/pa
    actual,af=first(d,['filled_allin_mult','payout_multiple_allin','fill_multiple_net','filled_mult','mult_all_in','fill_allin_mult','filled_mult_allin','net_mult_all_in'])
    if np.isfinite(actual):nf+=1
    if any(k in d for k in ['quoted_mult','best_mult','best_yes_price','best_yes','allin_mult']):nq+=1
    if not raw_source:continue

    sports=sorted(set(sport_of(l) for l in legs if isinstance(l,dict)))
    if (not sports or 'UNKNOWN' in sports) and cid in known:sports=known[cid]['sports']
    dt=None
    for k in ['slate_date','date_pt','date_games','date','placed_at_pt','placed_at','ts_pt','ts_rfq','ts_utc']:
     dt=pdate(d.get(k))
     if dt:break
    dt=dt or ctx.get('date') or (min(legdates) if legdates else None)
    if not dt:
     m=re.search(r'20\d\d-\d\d-\d\d',Path(p).name)
     if m:dt=m.group(0)
    if dt and dt>MAXD:
     future+=1;continue

    # Actual fills in secondary raw receipts.
    if p not in primary and cid and np.isfinite(posted) and np.isfinite(actual):
     secondary.append(dict(key=cid,date=dt,posted_mult=posted,filled_mult=actual,n_legs=num(d.get('n_legs')) if np.isfinite(num(d.get('n_legs'))) else len(legs),
       sports='+'.join(sports),source=p,kind='fill',posted_source='posted_mult',filled_source=af,max_game_date=max(legdates) if legdates else None))

    # Quote-only observations. Avoid derived analysis summaries.
    if p.startswith('research/execution_audit/'):continue
    qpre=np.nan; qall=np.nan; qsrc=None
    if 'quoted_mult_prefee' in d:
     qpre=pos(d.get('quoted_mult_prefee')); qall=pos(d.get('quoted_mult'));qsrc='quoted_mult_prefee'
    else:
     bp,_=first(d,['best_yes_price','best_yes'])
     if np.isfinite(bp) and bp<=1:
      qpre=1/bp;qsrc='best_yes_price'
     else:
      qpre,_=first(d,['quoted_mult','best_mult'])
      if np.isfinite(qpre):qsrc='quoted_mult'
     if np.isfinite(qpre):qall=allin_from_gross(qpre)
    if np.isfinite(posted) and np.isfinite(qall):
     rid=d.get('rfq_id') or (d.get('rfq') if isinstance(d.get('rfq'),str) else None)
     qid=rid or cid
     if not qid:
      qid=hashlib.sha1(json.dumps([dt,posted,qpre,d.get('name'),d.get('tag')],default=str).encode()).hexdigest()[:20]
     quote_rows.append(dict(key=str(qid),combo=cid,date=dt,posted_mult=posted,filled_mult=qall,gross_mult=qpre,
       n_legs=num(d.get('n_legs')) if np.isfinite(num(d.get('n_legs'))) else len(legs),
       sports='+'.join(sports),source=p,kind='quote',posted_source='posted_mult',filled_source=qsrc,
       max_game_date=max(legdates) if legdates else None))
  inventory_rows.append({'path':p,'bytes':path.stat().st_size,'rfq_like_records':n,'explicit_fill_records':nf,'quote_like_records':nq,
                         'future_records_excluded':future,'used_as_raw_source':bool(raw_source)})

 # AFL-6 rows provide additional fallback values.
 old=pd.read_parquet(OUT/'rfq_mult_rows.parquet')
 oldmap={}
 for r in old.to_dict('records'):
  oldmap.setdefault(r['key'],[]).append(r)

 fills=[]
 excl=collections.Counter()
 for cid,items in groups.items():
  recs=[d for _,d in items]
  # Prioritize actual placement records over settlement records.
  def priority(d):
   e=d.get('event')
   if e=='correction':return -1
   if e in ('combo_fill','accept_fill','combo_placed'):return 0
   if e=='accept_fill_reconstructed':return 1
   if d.get('row_type')=='leg_grades':return 3
   if e in ('settlement','close','missed_legs_final_regrade'):return 4
   return 2
  recs=sorted(recs,key=priority)
  m={}
  for d in recs:
   for k,v in d.items():
    if v is not None and k not in m:m[k]=v

  legs=[]
  for d in recs:
   ls=d.get('legs')
   if isinstance(ls,list) and ls and isinstance(ls[0],dict):
    if len(ls)>len(legs):legs=ls
  dates=[]
  for d in recs:
   for k in ['slate_date','game_date']:
    x=pdate(d.get(k))
    if x:dates.append(x)
   ls=d.get('legs')
   if isinstance(ls,list):
    for l in ls:
     if isinstance(l,dict):
      x=tdate(l.get('market_ticker') or l.get('ticker') or l.get('event_ticker'))
      if x:dates.append(x)
  legdates=[tdate(l.get('market_ticker') or l.get('ticker') or l.get('event_ticker')) for l in legs]
  legdates=[x for x in legdates if x]
  if cid in known:
   legdates+=known[cid]['dates']
  placed=None
  for k in ['placed_at_pt','placed_at','placed_pt','ts_pt','ts_rfq','fill_time_utc','executed_ts']:
   placed=pdate(m.get(k))
   if placed:break
  if placed:dates.append(placed)
  if any(x>MAXD for x in dates+legdates):
   excl['future']+=1;continue
  sports=sorted(set(sport_of(l) for l in legs))
  if (not sports or 'UNKNOWN' in sports) and cid in known:sports=known[cid]['sports']
  if not sports or any(s not in CORE for s in sports):
   excl['noncore_or_unknown_sport']+=1;continue
  if m.get('paper') is True:
   excl['paper']+=1;continue
  if str(m.get('side') or 'yes').lower()=='no':
   excl['no_side_combo']+=1;continue
  nlegs=len(legs) or num(m.get('n_legs'))
  if not np.isfinite(nlegs) or nlegs<2:
   excl['single_or_unknown_legs']+=1;continue

  posted,ps=first(m,['posted_mult'])
  if not np.isfinite(posted):
   v,k=first(m,['prod_ask','ask_joint'])
   if np.isfinite(v):posted=1/v;ps='1/'+k
  reconstructed=np.nan
  for d in recs:
   ls=d.get('legs')
   if not isinstance(ls,list) or len(ls)<2:continue
   asks=[]
   for l in ls:
    if not isinstance(l,dict):break
    a,_=first(l,['side_ask','ask_at_place','ask','ask_at_build'])
    if not np.isfinite(a) or a>1:break
    asks.append(a)
   if len(asks)==len(ls):
    reconstructed=float(1/np.prod(asks));break
  if not np.isfinite(posted) and np.isfinite(reconstructed):
   posted=reconstructed;ps='reconstructed_leg_asks'

  filled,fs=first(m,['filled_allin_mult','payout_multiple_allin','fill_multiple_net','filled_mult','mult_all_in','fill_allin_mult'])
  contracts=pos(m.get('contracts'))
  cost,_=first(m,['actual_allin_cost','stake_allin','all_in','allin','total_cost'])
  if not np.isfinite(filled) and np.isfinite(contracts) and np.isfinite(cost):
   filled=contracts/cost;fs='contracts/allin_cost'
  if not np.isfinite(filled):
   # Settlement stake is documented as all-in including fees.
   for d in recs:
    if d.get('event')=='settlement':
     st=pos(d.get('stake')); mp,_=first(d,['max_payout','payout_if_won','contracts'])
     if np.isfinite(st) and np.isfinite(mp):
      filled=mp/st;fs='settlement_max_payout/stake';break
  if not np.isfinite(filled):
   v,k=first(m,['fill_multiple'])
   if np.isfinite(v):filled=v;fs=k
  if not np.isfinite(filled):
   for r in oldmap.get(cid,[]):
    v,k=first(r,['filled_allin_mult','fill_multiple_net'])
    if np.isfinite(v):filled=v;fs='afl6_'+k;break

  dt=pdate(m.get('slate_date')) or placed or (min(legdates) if legdates else None)
  if not dt:
   excl['undated']+=1;continue
  if not np.isfinite(posted) or not np.isfinite(filled):
   excl['missing_posted_or_fill']+=1;continue
  gross=np.nan
  fp,_=first(m,['fill_yes_price','yes_price'])
  if np.isfinite(fp) and fp<=1:gross=1/fp
  fills.append(dict(key=cid,date=dt,posted_mult=posted,filled_mult=filled,gross_mult=gross,n_legs=float(nlegs),
    sports='+'.join(sports),source='data/real_kalshi_combos.jsonl',kind='fill',posted_source=ps,filled_source=fs,
    max_game_date=max(legdates) if legdates else None,reconstructed_posted=reconstructed))

 seen={r['key'] for r in fills}
 for r in secondary:
  if r['key'] in seen:continue
  sp=r['sports'].split('+') if r['sports'] else []
  if not sp or any(s not in CORE for s in sp) or not r['date']:
   excl['secondary_unknown_sport_or_date']+=1;continue
  r['gross_mult']=np.nan
  fills.append(r);seen.add(r['key'])

 # Preserve any valid AFL-6 observations not otherwise recovered.
 for r in old.to_dict('records'):
  if r['key'] in seen:continue
  a=pos(r.get('filled_allin_mult')); p=pos(r.get('posted_mult'))
  sp=str(r.get('sports') or '').split('+')
  if np.isfinite(a) and np.isfinite(p) and all(s in CORE for s in sp):
   fills.append(dict(key=r['key'],date=str(r['slate_date']),posted_mult=p,filled_mult=a,gross_mult=np.nan,n_legs=num(r.get('n_legs')),
    sports='+'.join(sp),source='afl6_inputs/rfq_mult_rows.parquet',kind='fill',posted_source='posted_mult',filled_source='filled_allin_mult',max_game_date=None))
   seen.add(r['key'])

 Q={}
 for r in quote_rows:
  sp=r['sports'].split('+') if r['sports'] else []
  if not sp or any(s not in CORE for s in sp):
   excl['quote_noncore_or_unknown_sport']+=1;continue
  if not r['date']:
   excl['quote_undated']+=1;continue
  if r['key'] not in Q:Q[r['key']]=r
 # Deduplicate identical quote observations copied across files under different identifiers.
 quotes=list(Q.values())

 def clean(rows):
  d=pd.DataFrame(rows)
  if len(d)==0:return d
  d['ratio']=d.filled_mult/d.posted_mult
  ok=np.isfinite(d.ratio)&(d.ratio>0)&(d.posted_mult>=1)&(d.n_legs>=2)
  excl['invalid_ratio_or_single']+=int((~ok).sum())
  d=d[ok].copy()
  extreme=d.ratio>3
  excl['ratio_gt_3']+=int(extreme.sum())
  d=d[~extreme].copy()
  d['date']=d.date.astype(str)
  assert (d.date<=MAXD).all()
  return d.reset_index(drop=True)
 A=clean(fills); B=clean(quotes)
 if len(B):
  B=B.drop_duplicates(['combo','date','posted_mult','filled_mult']).copy()
  # A filled combo's own quote is not an independent observation in the combined sample.
  B['overlaps_fill']=B.combo.isin(set(A.key))
 A.to_parquet(OUT/'rfq_fills.parquet',index=False)
 B.to_parquet(OUT/'rfq_quotes.parquet',index=False)

 FF=pd.DataFrame(fee_fills.values())
 if len(FF):
  bad=set()
  for cid,items in groups.items():
   if cid in known and any(x>MAXD for x in known[cid]['dates']):bad.add(cid)
  allowed=set(A.key)
  FF=FF[FF.combo.isin(allowed)].copy()
  FF.to_parquet(OUT/'combo_fee_fills.parquet',index=False)
 pd.DataFrame(inventory_rows).to_csv(OUT/'rfq_inventory.csv',index=False)
 meta['rfq']={'inventory_files':len(inventory_rows),'fills':len(A),'quotes':len(B),'fee_fills':len(FF),'excluded':dict(excl),
   'fill_dates':int(A.date.nunique()),'quote_dates':int(B.date.nunique()) if len(B) else 0}
 print(json.dumps(meta,indent=2,default=str))
 json.dump(meta,open(OUT/'inputs_meta.json','w'),indent=2,default=str)

if __name__=='__main__':main()
