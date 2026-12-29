#!/usr/bin/env python3
import sys,json,re,csv,collections,math,shutil
from pathlib import Path
import numpy as np,pandas as pd
sys.path.insert(0,str(Path(__file__).parent))
from afl12_build_inputs import *

def normmode(x):
 s=str(x or '').lower().replace('-','_').replace(' ','_')
 if s in ['all_in','allin','power']:return 'all_in'
 if s in ['hedge','flex']:return 'hedge'
 return 'unknown'

def norm(x):return re.sub('[^a-z0-9]','',str(x or '').lower())
def side(x):
 return {'more':'more','over':'more','yes':'more','less':'less','under':'less','no':'less'}.get(str(x).lower(),str(x).lower())
def day(v):
 if not isinstance(v,str) or not v:return None
 try:
  t=pd.Timestamp(v)
  if pd.isna(t):return None
  if t.tzinfo is not None:t=t.tz_convert('America/New_York')
  return t.strftime('%Y-%m-%d')
 except:return None

PAY=json.load(open(safe(R/'data/dabble_payouts.json')))
def standard(mode,k):
 try:
  if mode=='all_in':return float(PAY['all_in'][str(int(k))])
  if mode=='hedge':return float(PAY['hedge'][str(int(k))]['0'])
 except:pass
 return np.nan

inventory=[];dropped=collections.Counter()
files=json.load(open('/tmp/afl12_dabfiles.json'))
for s in files:
 p=R/s
 try:
  safe(p)
  inventory.append(dict(path=s,bytes=p.stat().st_size,status='safe_inventoried'))
 except Exception:
  inventory.append(dict(path=s,bytes=0,status='excluded'))

def loadj(p):return json.load(open(safe(p)))

# Combine graded slip summaries; later sources do not overwrite non-null values.
summaries={}
summary_paths=sorted((R/'data/iteration').glob('dabble_*/dabble_slips_summary.json'))
summary_paths += [R/'data/real_bets/dabble_slips_summary.json']
summary_paths += sorted((R/'research/bugs/cos034_dabble').glob('regraded_dabble_slips_summary*.json'))
for p in summary_paths:
 ds=re.findall(r'20\d\d-\d\d-\d\d',str(p))
 if any(d>MAX for d in ds):continue
 j=loadj(p)
 for x in j.get('slips',[]):
  dt=str(x.get('date') or '')[:10]
  if not dt or dt>MAX:dropped['summary_future_or_undated']+=1;continue
  sid=str(x.get('slip_id'))
  old=summaries.get(sid,{})
  merged=dict(old)
  for k,v in x.items():
   if v is not None:merged[k]=v
  merged['_source']=str(p.relative_to(R))
  summaries[sid]=merged

saved={}
for p in sorted((R/'research/dabble_tracking/slips').glob('*.json')):
 m=re.search(r'20\d\d-\d\d-\d\d',p.name)
 if not m or m.group()>MAX:continue
 x=loadj(p)
 if not isinstance(x,dict):continue
 dt=str(x.get('date') or x.get('slate_date') or m.group())[:10]
 if dt>MAX:continue
 sid=str(x.get('slip_id') or p.stem)
 x['_date']=dt;x['_file']=str(p.relative_to(R))
 saved[sid]=x

aut=loadj(R/'research/loss_autopsy/dabble_audit.json')
aud={str(x['slip_id']):x for x in aut['slips'] if str(x.get('date') or '') and str(x['date'])[:10]<=MAX}

legs=[];slips=[]
def addleg(origin,sid,sp,dt,player,market,sd,line,mult,kind,prob=np.nan,hit=np.nan,game='',tag=''):
 sp=sport(sp)
 if sp not in CORE:dropped['leg_noncore']+=1;return
 if not dt or dt>MAX:dropped['leg_future_or_undated']+=1;return
 mult=num(mult)
 legs.append(dict(origin=origin,slip_id=str(sid or ''),sport=sp,game_date=dt,player=str(player or ''),
   market=str(market or ''),side=side(sd),line=num(line),multiplier=mult,multiplier_kind=kind,
   probability=num(prob),hit=num(hit),game_key=sp+':'+str(game or (dt+':'+str(player))),tag=str(tag or '')))

def legmult(l):
 for k in ['actual_multiplier','app_multiplier']:
  v=num(l.get(k))
  if np.isfinite(v) and v>0:return v,'displayed'
 v=num(l.get('multiplier'))
 if np.isfinite(v) and v>0:return v,'logged'
 for k in ['est_multiplier','inferred_multiplier','inferred_pick_multiplier']:
  v=num(l.get(k))
  if np.isfinite(v) and v>0:return v,'estimated'
 return np.nan,'missing'

def title_mult(title):
 if not isinstance(title,str):return np.nan
 m=re.search(r'(?<![\d.])(\d[\d,]*(?:\.\d+)?)\s*[xX]\b',title)
 return num(m.group(1)) if m else np.nan

allids=list(dict.fromkeys(list(saved)+list(summaries)+list(aud)))
for sid in allids:
 x=saved.get(sid,{});g=summaries.get(sid,{});a=aud.get(sid,{})
 dt=str(g.get('date') or x.get('_date') or a.get('date') or '')[:10]
 if not dt or dt>MAX:continue
 al=a.get('legs') or []
 xl=[l for l in (x.get('legs') or []) if isinstance(l,dict)]
 sourcelegs=al if al else xl
 sports=[];future=False;dates=[dt]
 for l in list(al)+list(xl):
  sp=sport(l.get('sport') or l.get('league') or x.get('sport'))
  if sp not in ['NONE','']:sports.append(sp)
  ld=day(l.get('game_date')) if l.get('game_date') else day(l.get('start_utc')) if l.get('start_utc') else None
  if ld:
   dates.append(ld)
   if ld>MAX:future=True
 if future:dropped['slip_future_leg']+=1;continue
 if not sports or not set(sports)<=set(CORE):
  dropped['slip_noncore_or_unknown_sport']+=1;continue
 dt=max(dates)
 k=num(g.get('original_legs',x.get('size',x.get('n_legs',a.get('n_legs',len(sourcelegs))))))
 if not np.isfinite(k):k=len(sourcelegs)
 k=int(k)
 mode=normmode(g.get('mode')) 
 if mode=='unknown':mode=normmode(x.get('mode'))
 title=str(g.get('title') or x.get('title') or '')
 if mode=='unknown':
  if re.search('all[- ]?in',title,re.I):mode='all_in'
  elif re.search('hedge',title,re.I):mode='hedge'

 displayed=np.nan;msource='missing'
 for obj,keys in [(x,['multiplier'])]:
  for key in keys:
   v=num(obj.get(key))
   if np.isfinite(v) and v>0:displayed=v;msource='saved_slip_multiplier'
 if not np.isfinite(displayed):
  v=title_mult(title)
  if np.isfinite(v):displayed=v;msource='slip_title'
 ents=a.get('entries') or []
 if ents:
  vals=[num(e.get('mult')) for e in ents if isinstance(e,dict)]
  vals=[v for v in vals if np.isfinite(v) and v>0]
  if len(set(vals))==1:displayed=vals[0];msource='entered_slip'

 graded={norm(l.get('player'))+'|'+str(l.get('market') or ''):l for l in al}
 byplayer=collections.defaultdict(list)
 for l in al:byplayer[norm(l.get('player'))].append(l)
 mults=[];kinds=[];probs=[]
 for l in (xl if xl else al):
  sp=sport(l.get('sport') or l.get('league') or x.get('sport'))
  ld=(day(l.get('game_date')) if l.get('game_date') else day(l.get('start_utc')) if l.get('start_utc') else None) or dt
  mult,kind=legmult(l)
  match=byplayer.get(norm(l.get('player')),[])
  gr=match[0] if len(match)==1 else l
  res=str(gr.get('result') or '').lower()
  hit=1 if res in ['hit','win','won'] else 0 if res in ['miss','loss','lost'] else np.nan
  prob=l.get('p_est',l.get('model_p'))
  if prob is None:prob=gr.get('p_est') if gr.get('p_est') is not None else gr.get('model_p')
  addleg('saved_slips',sid,sp,ld,l.get('player'),l.get('stat') or l.get('market'),l.get('side') or l.get('selection'),
         l.get('line'),mult,kind,prob,hit,l.get('event_id') or l.get('game') or '',l.get('multiplier_tag') or l.get('multiplier_kind') or '')
  mults.append(mult);kinds.append(kind);probs.append(num(prob))

 counts=g.get('counts') or a.get('counts') or {}
 wins=int(counts.get('win',counts.get('hit',0)) or 0);loss=int(counts.get('loss',counts.get('miss',0)) or 0)
 if not counts and al:
  wins=sum(str(l.get('result')).lower() in ['hit','win','won'] for l in al)
  loss=sum(str(l.get('result')).lower() in ['miss','loss','lost'] for l in al)
 unresolved=g.get('unresolved_picks') or []
 graded_ok=bool((wins+loss)>0 and not unresolved and str(g.get('status',a.get('status',''))) not in ['unresolved','pending'])
 if a and a.get('status')!='graded' and not g:graded_ok=False
 placement=str(a.get('placement') or '')
 ps=str(g.get('placed_status') or x.get('placed_status') or '')
 if not placement:
  placement='real' if ps.startswith('placed_') else 'paper'
 cohort=str(g.get('cohort') or x.get('cohort') or '')
 excluded=bool(a.get('superseded') or a.get('exclude_from_original_grading') or x.get('superseded') or x.get('superseded_by') or
               x.get('not_adopted') or x.get('exclude_from_grading') or cohort in ['superseded','archived_revision','not_adopted'])
 active=wins+loss if graded_ok else k
 # Voided picks reduce the leg count.
 active=min(k,active) if active>0 else k
 st=standard(mode,k)
 product=np.nan;product_kind='missing'
 if len(mults)==k and k>0 and np.all(np.isfinite(mults)):
  product=float(np.prod(mults))
  product_kind='displayed' if all(z=='displayed' for z in kinds) else 'logged_or_estimated'
 ap=num(x.get('app_multiplier_product'))
 if np.isfinite(ap) and ap>0 and not np.isfinite(product):
  product=ap;product_kind='recorded_product'

 stdret=np.nan;adjret=np.nan
 if graded_ok and mode in ['all_in','hedge']:
  if mode=='all_in':
   base=standard('all_in',active)
   if np.isfinite(base):stdret=base if loss==0 else 0.
  else:
   table=PAY['hedge'].get(str(active))
   if table is not None:stdret=float(table.get(str(loss),0.))
  if np.isfinite(stdret):
   if np.isfinite(displayed) and np.isfinite(st):adjret=stdret*displayed/st
   elif np.isfinite(product):adjret=stdret*product

 stake=num(g.get('stake_if_saved',x.get('stake',a.get('stake'))))
 slips.append(dict(slip_id=sid,game_date=dt,sport=sorted(set(sports))[0],sports='+'.join(sorted(set(sports))),
   game_key='DABBLE:'+sid,mode=mode,k=k,active_k=active,wins=wins,misses=loss,graded=graded_ok,
   placement=placement,excluded=excluded,displayed=displayed,multiplier_source=msource,standard=st,
   leg_product=product,leg_product_kind=product_kind,standard_return=stdret,adjusted_return=adjret,
   stake=stake,mean_probability=float(np.nanmean(probs)) if len(probs) and np.isfinite(probs).any() else np.nan,
   source=x.get('_file') or g.get('_source') or 'research/loss_autopsy/dabble_audit.json'))

# Actual entered slips, deduplicated by entry identifier.
actual={}
live=loadj(R/'research/live_tracker/dabble_entries.json')
for e in live.get('entries',[]):
 dt=str(e.get('date') or live.get('date') or '')[:10]
 if not dt or dt>MAX:continue
 sid=str(e.get('slip') or '')
 linked=next((s for s in slips if s['slip_id']==sid),None)
 if sid and linked is None and (sid in saved or sid in summaries or sid in aud):continue
 actual[str(e['id'])]=dict(entry_id=str(e['id']),slip_id=sid,game_date=dt,sport=linked['sport'] if linked else 'NBA',
   sports=linked['sports'] if linked else 'unknown',mode=normmode(e.get('mode')),k=int(e['picks']),
   displayed=num(e.get('mult')),stake=num(e.get('stake')),payout=np.nan,misses=np.nan,
   settlement='unsettled',source='research/live_tracker/dabble_entries.json')

res=pd.read_csv(safe(R/'research/dabble_tracking/results_ledger.csv'),dtype={'entry_id':str})
for r in res.to_dict('records'):
 dt=str(r['date'])[:10]
 if dt>MAX:continue
 eid=str(r['entry_id'])
 matches=[key for key in actual if key==eid or key.startswith(eid) or eid.startswith(key)]
 if len(matches)==1:
  z=actual[matches[0]]
 else:
  z=dict(entry_id=eid,slip_id='',game_date=dt,sport='NBA',sports='unknown',mode=normmode(r['mode']),k=int(r['picks']),
         displayed=num(r['mult']),stake=num(r['stake']),source='research/dabble_tracking/results_ledger.csv')
  actual[eid]=z
 z.update(payout=num(r['payout']),misses=num(r['misses']),stake=num(r['stake']),displayed=num(r['mult']),
          settlement='estimated_partial' if str(r.get('hedge_tier_model','')).startswith('estimate') else 'recorded_or_standard')

for sid,a in aud.items():
 linked=next((s for s in slips if s['slip_id']==sid),None)
 if linked is None:continue
 entries={str(e.get('id')):e for e in (a.get('entries') or []) if isinstance(e,dict)}
 for rr in a.get('recorded_results') or []:
  if not isinstance(rr,dict):continue
  eid=str(rr.get('entry_id'))
  matches=[key for key in actual if key==eid or key.startswith(eid) or eid.startswith(key)]
  e=entries.get(eid,{})
  if len(matches)==1:z=actual[matches[0]]
  else:
   z=dict(entry_id=eid,slip_id=sid,game_date=linked['game_date'],sport=linked['sport'],sports=linked['sports'],
     mode=normmode(e.get('mode')) if e.get('mode') else linked['mode'],k=linked['k'],
     displayed=num(e.get('mult',linked['displayed'])),stake=num(rr.get('stake')),source='research/loss_autopsy/dabble_audit.json')
   actual[eid]=z
  if not np.isfinite(num(z.get('payout'))):
   z.update(payout=num(rr.get('payout')),misses=num(rr.get('misses')),settlement='recorded_audit')

# Early actual entries stored in real_entries.
for l in open(safe(R/'data/real_entries.jsonl')):
 try:x=json.loads(l)
 except:continue
 if 'dabble' not in str(x.get('tag','')).lower() and 'dabble' not in str(x.get('venue','')).lower():continue
 dt=str(x.get('placed_at') or '')[:10]
 if not dt or dt>MAX:continue
 ls=x.get('legs') or []
 sports=[sport(q.get('league') or q.get('sport')) for q in ls if isinstance(q,dict)]
 if not sports or not set(sports)<=set(CORE):dropped['real_entry_noncore']+=1;continue
 ldates=[day(q.get('start_utc')) for q in ls if isinstance(q,dict) and q.get('start_utc')]
 if any(d and d>MAX for d in ldates):continue
 eid=str(x.get('id'))
 if eid in actual:continue
 mode=normmode(x.get('mode'));k=int(x.get('size') or len(ls));mult=num(x.get('multiplier'))
 candidates=[s for s in slips if s['game_date']==dt and s['mode']==mode and s['k']==k and np.isfinite(s['displayed']) and s['displayed']==mult]
 # Match by player sets when possible.
 names={norm(q.get('player')) for q in ls if isinstance(q,dict)}
 linked=None
 for s in candidates:
  xx=saved.get(s['slip_id'],{})
  sn={norm(q.get('player')) for q in xx.get('legs',[]) if isinstance(q,dict)}
  if sn and sn==names:linked=s;break
 payout=np.nan;miss=np.nan
 if linked and linked['graded']:
  payout=linked['adjusted_return']*num(x.get('stake'));miss=linked['misses']
 actual[eid]=dict(entry_id=eid,slip_id=linked['slip_id'] if linked else '',game_date=dt,sport=sports[0],sports='+'.join(sorted(set(sports))),
   mode=mode,k=k,displayed=mult,stake=num(x.get('stake')),payout=payout,misses=miss,
   settlement='reconstructed_adjusted' if np.isfinite(payout) else 'unsettled',source='data/real_entries.jsonl')

AC=pd.DataFrame(actual.values())
if len(AC):
 AC['standard']=[standard(m,k) for m,k in zip(AC['mode'],AC.k)]
 AC['game_key']='DABBLE:'+np.where(AC.slip_id.astype(str)!='',AC.slip_id.astype(str),AC.entry_id.astype(str))

# App observations and board scrapes.
for p in sorted((R/'research/dabble_tracking/board').glob('app_offer_observations_*.json')):
 if any(d>MAX for d in re.findall(r'20\d\d-\d\d-\d\d',p.name)):continue
 for r in loadj(p):
  dt=day(r.get('start_utc'));ob=day(r.get('observed_at'))
  if ob and ob>MAX:continue
  addleg('app_screenshots','',r.get('league'),dt,r.get('player'),r.get('stat'),r.get('selection'),r.get('line'),
         r.get('app_multiplier'),'displayed',game=r.get('game'),tag=r.get('tag'))

p=R/'research/dabble_tracking/dabble_offered_pool_2026-12-08.json'
j=loadj(p)
for r in j.get('entries',[]):
 kind='displayed' if r.get('confidence')=='screenshot_verified' else 'estimated'
 addleg('offered_pool','',r.get('league'),day(r.get('start_utc')),r.get('player'),r.get('stat'),r.get('side') or r.get('selection'),
        r.get('line'),r.get('est_multiplier'),kind,game=r.get('game'),tag=r.get('tag') or r.get('multiplier_tag'))

with open(safe(R/'research/dabble_tracking/picks_log.jsonl')) as f:
 for l in f:
  m=re.search(r'"start_utc"\s*:\s*"([^"]+)"',l)
  if not m:continue
  dt=day(m.group(1))
  if not dt or dt>MAX:continue
  r=json.loads(l)
  if r.get('superseded') or r.get('not_adopted') or r.get('replaced'):continue
  fr=day(r.get('frozen_at'))
  if fr and fr>MAX:continue
  mult=num(r.get('multiplier'))
  addleg('frozen_picks',r.get('slip_id'),r.get('sport'),dt,r.get('player'),r.get('market'),r.get('side'),r.get('line'),
         mult,'logged' if np.isfinite(mult) else 'missing',r.get('p_est',r.get('model_p')),game=r.get('game'),tag=r.get('multiplier_tag'))

board_count=0
for p in sorted((R/'data/dabble_board').glob('board_*.json')):
 m=re.search(r'board_(20\d\d-\d\d-\d\d)',p.name)
 if not m or m.group(1)>MAX:continue
 j=loadj(p);board_count+=1
 for r in j.get('rows',[]):
  dt=day(r.get('start_utc'))
  if not dt or dt>MAX:continue
  for sd,flag,pk,ok in [('more','over','over_price','under_price'),('less','under','under_price','over_price')]:
   if not r.get(flag):continue
   a1=num(r.get(pk));a2=num(r.get(ok))
   prob=np.nan
   # Public board prices are retained as raw values only when they form a valid two-sided decimal market.
   if np.isfinite(a1) and np.isfinite(a2) and a1>1 and a2>1:
    prob=(1/a1)/(1/a1+1/a2)
   addleg('public_board','',r.get('league'),dt,r.get('player'),r.get('stat'),sd,r.get('line'),np.nan,'missing',
          prob,game=r.get('game'),tag='public_board')

# Additional adjustment tables: retain explicit recorded multipliers separately from fitted values.
for fn in ['research/freebuff_runs/dabble_hedge_legs.csv','research/freebuff_runs/dabble_hedge_pool.csv']:
 p=R/fn
 if not p.exists():continue
 d=pd.read_csv(safe(p))
 print(fn,d.columns.tolist(),flush=True)
 for r in d.to_dict('records'):
  dt=None
  for c in ['game_date','date','slate_date','start_utc']:
   if isinstance(r.get(c),str):
    dt=day(r[c])
    if dt:break
  if not dt:
   m=re.search(r'20\d\d-\d\d-\d\d',str(r.get('slip_id') or r.get('slip') or ''))
   dt=m.group() if m else None
  v=num(r.get('multiplier_manifest_explicit'))
  if np.isfinite(v) and v>0:
   addleg(Path(fn).stem,r.get('slip_id') or r.get('slip') or '',r.get('sport') or r.get('league'),dt,r.get('player'),
      r.get('stat') or r.get('market'),r.get('side') or r.get('selection'),r.get('line'),v,'logged',
      r.get('p_est',r.get('model_p')),game=r.get('game') or '',tag=r.get('multiplier_src'))

L=pd.DataFrame(legs)
L=L.drop_duplicates(['origin','slip_id','game_date','sport','player','market','side','line','multiplier_kind'])
S=pd.DataFrame(slips)
save(L,'dabble_legs.parquet');save(S,'dabble_slips.parquet');save(AC,'dabble_actual.parquet')
shutil.copy2(safe(R/'data/dabble_payouts.json'),OUT/'dabble_payouts.json')
shutil.copy2(safe(B/'dabble_matched.parquet'),OUT/'dabble_matched.parquet')
pd.DataFrame(inventory).to_csv(OUT/'dabble_inventory.csv',index=False)
info=dict(inventory_files=len(inventory),summary_files=len(summary_paths),saved_slip_files=len(saved),audit_slips=len(aud),
 board_files=board_count,dropped=dict(dropped),legs=len(L),slips=len(S),actual_entries=len(AC),
 leg_sources=L.groupby(['origin','multiplier_kind']).size().rename('n').reset_index().to_dict('records'))
json.dump(info,open(OUT/'dabble_meta.json','w'),indent=2,default=str)
print(json.dumps(info,indent=2,default=str))
