#!/usr/bin/env python3
"""Previously exposed paper-pair diagnostic, not feature matched or execution proof."""
import collections,datetime as dt,gzip,hashlib,json,math,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent;R=P.parents[4];D=R/'data/paper_trial_2026-11-06_to_2026-12-05/days'
rel=(P/'PREREG.md').relative_to(R)
commit=subprocess.check_output(['git','log','-1','--format=%H','--',str(rel)],cwd=R,text=True).strip()
assert commit and subprocess.check_output(['git','show',f'{commit}:{rel}'],cwd=R)==(P/'PREREG.md').read_bytes()
def read(p):
 with (gzip.open(p,'rt') if str(p).endswith('.gz') else p.open()) as f:return json.load(f)
def tm(s):
 try:
  z=dt.datetime.fromisoformat(s.replace('Z','+00:00'));return z if z.tzinfo else None
 except (AttributeError,ValueError,TypeError):return None
def prob(x):return type(x) in (int,float) and math.isfinite(x) and 0<x<1
def fee(x):return .07*x*(1-x)
counts=collections.Counter();pairs=[];hashes={}
for n in range(10,29):
 day=f'2026-11-{n:02}';d=D/day;c=d/'candidates.json.gz'
 if not c.exists():c=d/'candidates.json'
 gs=sorted(d.glob('leg_grades_*.json.gz'))
 if not c.exists() or not gs:counts['missing_days']+=1;continue
 g=gs[-1]
 for f in (c,g):hashes[str(f.relative_to(R))]=hashlib.sha256(f.read_bytes()).hexdigest()
 doc=read(c);freeze=tm(doc.get('frozen_at_pt'));groups=collections.defaultdict(list)
 for x in doc.get('candidates_included',[]):groups[(x.get('ticker'),x.get('side'))].append(x)
 tickers=collections.defaultdict(dict)
 for (ticker,side),xs in groups.items():
  if len(xs)!=1:counts['duplicate_candidate_sides']+=len(xs);continue
  x=xs[0];start=tm(x.get('start_utc'));fetch=tm(x.get('source_fetched_at'))
  if not(freeze and start and fetch and fetch<=freeze<start):counts['invalid_time']+=1;continue
  if not(prob(x.get('model_p')) and prob(x.get('ask')) and side in ('yes','no') and ticker and x.get('event_id')):counts['invalid_identity_probability']+=1;continue
  tickers[ticker][side]=dict(x,date=day)
 sel=collections.defaultdict(list)
 for ticker,sides in tickers.items():
  if set(sides)!={'yes','no'}:continue
  a,b=sides['yes'],sides['no']
  if a.get('league')!='nba' or b.get('league')!='nba' or a.get('market')!='PROP:player_points' or a.get('market')!=b.get('market') or str(a['event_id'])!=str(b['event_id']):continue
  if abs((tm(a['source_fetched_at'])-tm(b['source_fetched_at'])).total_seconds())>5:counts['pair_time_mismatch']+=1;continue
  sel[str(a['event_id'])].append((ticker,a,b))
 selected=[]
 for key,z in sorted(sel.items()):
  z.sort(key=lambda t:hashlib.sha256((day+t[0]).encode()).hexdigest());selected.append(z[0]);counts['selected_before_grades']+=1
 gg=collections.defaultdict(list)
 for x in read(g):gg[(x.get('ticker'),x.get('side'))].append(x)
 def grade(x):
  z=gg.get((x['ticker'],x['side']),[])
  if len(z)!=1:counts['missing_duplicate_grade']+=1;return None
  z=z[0]
  if any(x.get(k)!=z.get(k) for k in ('ticker','side','league','market','ask','model_p')) or z.get('grade') not in ('win','loss'):counts['invalid_grade']+=1;return None
  return dict(x,y=int(z['grade']=='win'))
 for ticker,a,b in selected:
  aa,bb=grade(a),grade(b)
  if aa is None or bb is None:counts['incomplete']+=1;continue
  if aa['y']+bb['y']!=1:counts['noncomplementary']+=1;continue
  choose_yes=a['model_p']>=b['model_p'];pairs.append((aa,bb) if choose_yes else (bb,aa))
import numpy as np
out={'prereg_commit':commit,'counts':dict(counts),'source_hashes':hashes,'paired_games':len(pairs),'sides':{}}
for j,label in enumerate(('higher_model','opposite')):
 rows=[z[j] for z in pairs];n=len(rows)
 if not n:out['sides'][label]={'n':0};continue
 y=np.array([r['y'] for r in rows]);p=np.array([r['model_p'] for r in rows]);a=np.array([r['ask'] for r in rows]);days=np.array([r['date'] for r in rows]);cost=np.array([x+fee(x) for x in a]);a1=a+.01;assert np.all(a1<=1+1e-12);cost1=np.array([x+fee(x) for x in a1]);ll=lambda v:float(np.mean(-y*np.log(v)-(1-y)*np.log1p(-v)))
 z={'n':n,'dates':len(set(days)),'hits':int(y.sum()),'hit':float(y.mean()),'model':float(p.mean()),'ask':float(a.mean()),'model_ll':ll(p),'ask_ll':ll(a),'model_brier':float(np.mean((y-p)**2)),'ask_brier':float(np.mean((y-a)**2)),'roi':float(y.sum()/cost.sum()-1),'roi_plus_cent':float(y.sum()/cost1.sum()-1),'stress_above_dollar':int(np.sum(a+.01>1+1e-12)),'ci95':None,'p_two_sided':None}
 if n>=30 and len(set(days))>=10:
  tests=[]
  for gi,(group,seed) in enumerate(((np.array([r['event_id'] for r in rows]),129710+j),(days,129810+j))):
   unique,idx=np.unique(group,return_inverse=True);net=np.bincount(idx,weights=y-cost);den=np.bincount(idx,weights=cost);rng=np.random.default_rng(seed);boot=[];exceed=0
   for _ in range(40):
    ix=rng.integers(len(unique),size=(250,len(unique)));boot.extend((net[ix].sum(axis=1)/den[ix].sum(axis=1)).tolist())
    signs=rng.choice([-1,1],size=(250,len(unique)));exceed+=int((np.abs(signs@net)>=abs(net.sum())-1e-12).sum())
   tests.append(([float(v) for v in np.quantile(boot,[.025,.975])],(exceed+1)/10001))
  z['game_ci95'],z['game_p']=tests[0];z['date_ci95'],z['date_p']=tests[1];z['p_two_sided']=max(z['game_p'],z['date_p'])
 out['sides'][label]=z
pvals=[out['sides'][k].get('p_two_sided') or 1.0 for k in ('higher_model','opposite')]
order=np.argsort(pvals); qbh=np.empty(2);qby=np.empty(2)
for target,mult in ((qbh,1),(qby,1.5)):
 target[order]=np.minimum(1,np.minimum.accumulate((np.array(pvals)[order]*2*mult/np.arange(1,3))[::-1])[::-1])
out['multiplicity']={'slots':2,'p':pvals,'BH':qbh.tolist(),'BY':qby.tolist()}
out['limits']='Reused exposed copied prices and grades; no size, fill, independent forecast custody or verified settlement; diagnostic is not matched to historical feature.'
(P/'economic.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out['sides'],indent=2))
