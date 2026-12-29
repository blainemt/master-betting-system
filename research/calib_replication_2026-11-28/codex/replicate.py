#!/usr/bin/env python3
"""Independent offline calibration replication; writes only alongside this script."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
from collections import Counter, defaultdict
import json, gzip, math, glob
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
SEED=20261128
rng=np.random.default_rng(SEED)
B=2000
EPS=1e-6
SPORTS=['nba','nhl','nfl']
FIX={'nba':.13,'nhl':.35,'nfl':0.}
P=json.loads((ROOT/'data/engine/alt_ladder_v1.json').read_text())
L=[]
def line(s=''): L.append(str(s))
def table(headers, rows):
 line('| '+' | '.join(headers)+' |'); line('| '+' | '.join(['---']*len(headers))+' |')
 for row in rows: line('| '+' | '.join(str(x) for x in row)+' |')
 line()
def f(x, nd=4):
 if x is None or not np.isfinite(x): return 'NA'
 return f'{x:.{nd}f}'
def lg(x): return logit(np.clip(np.asarray(x,dtype=float),EPS,1-EPS))
def losses(y,p):
 p=np.clip(np.asarray(p,dtype=float),EPS,1-EPS); y=np.asarray(y,dtype=float)
 return (p-y)**2, -(y*np.log(p)+(1-y)*np.log1p(-p))
def fitstack(tr):
 x=np.column_stack([np.ones(len(tr)),lg(tr.model),lg(tr.ask)])
 y=tr.y.to_numpy()
 def fun(b):
  z=x@b
  return np.mean(np.logaddexp(0,z)-y*z), x.T@(expit(z)-y)/len(y)
 res=minimize(fun,np.array([0.,0.,1.]),jac=True,method='BFGS',options={'gtol':1e-8,'maxiter':1000})
 if not np.all(np.isfinite(res.x)) or np.max(np.abs(fun(res.x)[1]))>1e-5:
  raise RuntimeError(f'stack optimizer failed: {res.message}')
 return res.x

def bestw(df):
 d=(df.model-df.ask).to_numpy(); den=d@d
 return np.clip(((df.y-df.ask).to_numpy()@d)/den,0,1) if den else np.nan

def ci(df,col,base='ask'):
 z=df[['night',col,base]].copy();z['diff']=z[col]-z[base]
 g=z.groupby('night').agg(s=('diff','sum'),n=('diff','size'))
 if len(g)<2:return (np.nan,np.nan)
 idx=rng.integers(0,len(g),(B,len(g)))
 values=g.s.to_numpy()[idx].sum(axis=1)/g.n.to_numpy()[idx].sum(axis=1)
 return np.quantile(values,[.025,.975])

# One latest timestamped grade file for each night.
by=defaultdict(list)
for p in glob.glob(str(ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days/*/leg_grades_*.json.gz')):
 by[Path(p).parent.name].append(Path(p))
raw=[]
for night,fs in sorted(by.items()):
 p=max(fs,key=lambda x:x.name)
 for v in json.loads(gzip.decompress(p.read_bytes())): raw.append(dict(v,night=night))
r=pd.DataFrame(raw)
raw_counts=Counter(r.grade.fillna('missing'))
r['family']=r.market.fillna('').map(lambda x:'prop' if str(x).startswith('PROP') else ('game' if str(x).startswith(('SPREAD','TOTAL','ML')) else 'other'))
r['model']=pd.to_numeric(r.model_p,errors='coerce');r['ask']=pd.to_numeric(r.ask,errors='coerce')
good=(r.league.isin(SPORTS)&r.family.isin(['prop','game'])&r.market_type.isin(['main','alt'])&r.grade.isin(['win','loss'])&r.model.between(0,1)&r.ask.between(0,1)&r.ticker.notna()&r.side.isin(['yes','no']))
d=r[good].copy(); d['y']=(d.grade=='win').astype(int)
dup=int(d.duplicated(['night','ticker','side']).sum())
# Conflicting duplicates are disclosed and the last record is consistently retained.
conflict=0
for _,g in d[d.duplicated(['night','ticker','side'],keep=False)].groupby(['night','ticker','side']):
 if len(g[['model','ask','y','league','market','market_type']].drop_duplicates())>1: conflict+=1
d=d.drop_duplicates(['night','ticker','side'],keep='last').copy()
allrows=d.copy()
# When only a low-probability side is observed the actual favorite is unavailable.
counts=d.groupby(['night','ticker']).size().rename('sides')
high=(d.sort_values(['night','ticker','model','side'],ascending=[True,True,False,False]).drop_duplicates(['night','ticker']).merge(counts,on=['night','ticker']))
missing_fav=int(((high.sides==1)&(high.model<.5)).sum())
high=high[~((high.sides==1)&(high.model<.5))].copy()

line('# Independent calibration replication')
line()
line('Seed 20261128; 2,000 percentile cluster bootstrap draws. Scores are leg-weighted means; bootstrap resamples whole test nights and retains all legs per sampled night. CI is for Brier(method) minus Brier(ask); negative favors method. Log loss uses probability clipping to [0.000001, 0.999999]. NA means unavailable or fewer than two test nights. No uncertainty interval adjusts for model fitting, model selection, or dependence across nights.')
line()
line('## Input audit')
line()
table(['measure','value'],[['nightly files',len(by)],['first night',min(by)],['last night',max(by)],['raw rows',len(r)],['wins',raw_counts['win']],['losses',raw_counts['loss']],['voids',raw_counts['void']],['eligible rows before deduplication',int(good.sum())],['duplicate night/ticker/side rows',dup],['conflicting duplicate keys',conflict],['eligible unique side rows',len(d)],['favorite rows',len(high)],['singleton low-model tickers excluded from favorite sample',missing_fav]])
line('Family is PROP prefix versus SPREAD/TOTAL/ML prefix; unknown families are excluded. Favorite is the higher observed model probability per night/ticker, ties choose yes. A lone observed side is kept only if its model probability is at least 0.5, assuming complementary probabilities; missing favorite sides cannot be scored. Both-sides analysis keeps all eligible available sides, including singletons. Unsettled/void and missing/invalid model or ask rows are excluded. Ask is an executable-side price, not a no-vig probability. Grading files are not independent verification of actual outcomes.')
line()
table(['sport','nights','favorite legs','both sides','prop','game'],[[s,d[d.league==s].night.nunique(),len(high[high.league==s]),len(d[d.league==s]),len(high[(high.league==s)&(high.family=='prop')]),len(high[(high.league==s)&(high.family=='game')])] for s in SPORTS])
line('## Forward validation')
line()
line('The stack is fit separately per sport, pooling families and line types: sigmoid(intercept + b logit(model) + c logit(ask)), unpenalized leg-weighted maximum likelihood, on earlier sport nights only. Expanding folds require at least five earlier nights with that sport. The 70/30 split uses the first floor(0.7 × sport nights) for training and the rest for testing, independently per sport. Fixed weights are prespecified here; their original selection may have used this same sample. Production uses the coefficient file and the engine logit formula, without promotion gating, only for test dates ≥ 2026-11-10; no fallback where coefficients are absent. As production predictions may be missing, all other methods in its comparison are on their full test cell; where available, production uses the same rows. Reporting the coefficients is not a claim that the engine actually deploys them. Stack and weight fitting are separate for the two samples.')
line()
line('Each score cell contains Brier / log loss; each bracket is the 95% night-cluster CI for Brier difference from ask. Rows include sport totals and all observed family × type cells. Missing cells are listed after the tables. Fixed blend: NBA 0.13, NHL 0.35, NFL 0.00.')
line()
allpred={}; stability=[]
for sample,df in [('favorite',high),('both-sides',allrows)]:
 for validation in ['expanding','split']:
  ps=[]
  for sport in SPORTS:
   z=df[df.league==sport].copy(); nights=sorted(z.night.unique())
   if validation=='expanding': folds=[(nights[:i],[nights[i]]) for i in range(5,len(nights))]
   else:
    n=int(.7*len(nights)); folds=[(nights[:n],nights[n:])] if n and n<len(nights) else []
   for train,test in folds:
    tr=z[z.night.isin(train)]; te=z[z.night.isin(test)].copy()
    if not len(tr) or not len(te): continue
    assert max(train)<min(test), (sport,train,test)
    if validation=='expanding': assert len(train)>=5
    if validation=='expanding' and sample=='favorite': stability.append((sport,test[0],len(train),bestw(tr),bestw(te)))
    b=fitstack(tr)
    te['raw']=te.model;te['fixed']=FIX[sport]*te.model+(1-FIX[sport])*te.ask
    te['stack']=expit(b[0]+b[1]*lg(te.model)+b[2]*lg(te.ask))
    te['production']=np.nan
    for fam in ['prop','game']:
     k=sport+'|'+fam; mask=(te.family==fam)&(te.night>='2026-11-10')
     if k in P['blend']:
      a,bm,ba=P['blend'][k];te.loc[mask,'production']=expit(a+bm*lg(te.loc[mask,'model'])+ba*lg(te.loc[mask,'ask']))
    ps.append(te)
  pred=pd.concat(ps,ignore_index=True) if ps else pd.DataFrame()
  allpred[(sample,validation)]=pred
  line(f'### {sample}; {validation}')
  line()
  rows=[]
  for s in SPORTS:
   for fam,typ in [('all','all'),('prop','main'),('prop','alt'),('game','main'),('game','alt')]:
    z=pred[pred.league==s]
    if fam!='all':z=z[(z.family==fam)&(z.market_type==typ)]
    if z.empty: continue
    metrics={}
    for method in ['raw','ask','fixed','stack','production']:
     t=z[z[method].notna()].copy()
     if t.empty: metrics[method]='NA';continue
     bl,ll=losses(t.y,t[method]); bb,_=losses(t.y,t.ask); t['score']=bl;t['base']=bb
     desc=f'{f(bl.mean())} / {f(ll.mean())}'
     if method!='ask':
      lo,hi=ci(t,'score','base');desc+=f' [{f(lo)}, {f(hi)}]'
     metrics[method]=desc
    rows.append([s,fam,typ,len(z),z.night.nunique()]+[metrics[k] for k in ['raw','ask','fixed','stack','production']])
  table(['sport','family','type','n','nights','raw','ask','fixed','stack','production'],rows)
line('NBA game and NHL game cells have no eligible observations in these inputs. NHL prop has no production coefficients. NFL expanding test begins only after its fifth observed NFL night; small test-night counts limit inference. Score estimates reflect graded and quoted legs, not a random sample of all markets. Training nights are defined by slate date, not verified timestamp of label availability; the Nov 15 grade file is dated Nov 17, so on Nov 17 a before-game fit is not established.')
line()
line('## Best linear weight stability')
line()
line('Brier-optimal w in [0,1], leg-weighted, on favorite rows per sport pooling families/types. Expanding values are computed on each fold’s training nights, never the test night; leave-one-night-out weights use all other nights and are descriptive, not forward validation. Ranges report minima and maxima; boundaries indicate constrained optima.')
line()
rows=[]
for s in SPORTS:
 z=high[high.league==s]; dates=sorted(z.night.unique()); ex=[w for sp,_,_,w,_ in stability if sp==s]; oracle=[w for sp,_,_,_,w in stability if sp==s];lo=[bestw(z[z.night!=t]) for t in dates]
 rows.append([s,len(dates),len(ex),f(min(ex)) if ex else 'NA',f(max(ex)) if ex else 'NA',f(min(oracle)) if oracle else 'NA',f(max(oracle)) if oracle else 'NA',len(lo),f(min(lo)) if lo else 'NA',f(max(lo)) if lo else 'NA',f(bestw(z))])
table(['sport','nights','exp folds','train min','train max','test oracle min','test oracle max','LOO fits','LOO min','LOO max','full w'],rows)
line('The test-oracle weight minimizes Brier on each test night using its outcomes, and is shown solely as a descriptive measure of variation; it is never used for forward predictions.')
line()
line('Expanding weights by test date:')
line()
table(['sport','test night','training nights','training w','test oracle w'],[[s,t,n,f(w),f(o)] for s,t,n,w,o in stability])
line('## Reliability and high-probability substitution')
line()
line('Descriptive, all eligible favorite observations, not out-of-sample model-selection evidence. Bins are left-closed/right-open except the last includes 1. Brier and log-loss changes are replacement minus raw model, first within the flagged group and then across all sport legs (only flagged predictions are replaced). Negative is improvement. The NFL [0.80,0.90) row is separate.')
line()
rows=[]
for s in SPORTS:
 z=high[high.league==s]
 for a,b in [(0,.5),(.5,.6),(.6,.7),(.7,.8),(.8,.9),(.9,.95),(.95,1.000001)]:
  t=z[(z.model>=a)&(z.model<b)]
  if len(t):rows.append([s,f'{a:.2f}–{min(b,1):.2f}',len(t),t.night.nunique(),f(t.y.mean()),f(t.model.mean()),f(t.ask.mean())])
table(['sport','model bin','n','nights','hit','mean model','mean ask'],rows)
rows=[]
for s in SPORTS:
 z=high[high.league==s]
 for name,mask in [('>=0.95',z.model>=.95)]+([('[0.80,0.90)',(z.model>=.8)&(z.model<.9))] if s=='nfl' else []):
  t=z[mask];
  if t.empty:continue
  bm,lm=losses(t.y,t.model);ba,la=losses(t.y,t.ask)
  rows.append([s,name,len(t),t.night.nunique(),f(t.y.mean()),f(t.model.mean()),f(t.ask.mean()),f((ba-bm).mean()),f((la-lm).mean()),f((ba-bm).sum()/len(z)),f((la-lm).sum()/len(z))])
table(['sport','bin','n','nights','hit','mean model','mean ask','group ΔBrier','group Δlogloss','all ΔBrier','all Δlogloss'],rows)
line('For the NBA ≥0.95 favorite group, counts at model ≥ 0.999999 and corresponding losses are shown below. Log loss for those losses depends directly on the clipping threshold; Brier is essentially unaffected.')
line()
table(['sport','model >= 0.999999','losses'],[[s,int(((high.league==s)&(high.model>=1-EPS)).sum()),int(((high.league==s)&(high.model>=1-EPS)&(high.y==0)).sum())] for s in SPORTS])
line('## Real-leg source checks')
line()
real=json.loads((ROOT/'research/strategy_lab/real_legs_graded.json').read_text())
# Collect receipt legs recursively, associating a leg with a receipt file, without executing repo code.
def dictionaries(obj):
 if isinstance(obj,dict):
  yield obj
  for v in obj.values(): yield from dictionaries(v)
 elif isinstance(obj,list):
  for v in obj: yield from dictionaries(v)
def getticker(x): return x.get('ticker') or x.get('kalshi_ticker') or x.get('market_ticker')
def getside(x):
 s=x.get('side',x.get('selection_side','yes'))
 return str(s).lower() if s is not None else 'yes'
receipt_keys=set()
receipts=0
for p in (ROOT/'data/real_bets').glob('*receipt*.json'):
 try: obj=json.loads(p.read_text())
 except (ValueError,OSError):continue
 receipts+=1
 for v in dictionaries(obj):
  tick=getticker(v)
  if isinstance(tick,str) and tick.startswith('KX') and getside(v) in ['yes','no']: receipt_keys.add((tick,getside(v)))
nightgrade={(v.ticker,v.side):int(v.grade=='win') for v in d.itertuples()}
linked=matched=ask_checked=ask_equal=p_checked=p_equal=receipt_match=grade_match=grade_checked=0
filecache={}
for v in real:
 fp=ROOT/'data/real_bets'/str(v.get('file',''))
 if not fp.is_file():continue
 linked+=1
 if fp not in filecache:
  try:filecache[fp]=list(dictionaries(json.loads(fp.read_text())))
  except (OSError,ValueError):filecache[fp]=[]
 tick=v.get('ticker');side=v.get('side','yes')
 candidates=[x for x in filecache[fp] if getticker(x)==tick and getside(x)==side]
 if candidates:
  matched+=1
  a=candidates[0]
  ask=next((a[k] for k in ('market_ask','ask','yes_ask','no_ask') if isinstance(a.get(k),(int,float))),None)
  if ask is not None and isinstance(v.get('ask'),(int,float)):
   if ask>1:ask/=100
   ask_checked+=1;ask_equal+=abs(ask-v['ask'])<.0051
  p=next((a[k] for k in ('model_p','hit_prob','p_model','p') if isinstance(a.get(k),(int,float))),None)
  if p is not None and isinstance(v.get('p'),(int,float)):
   p_checked+=1;p_equal+=abs(p-v['p'])<.0011
 if (tick,side) in receipt_keys:receipt_match+=1
 if (tick,side) in nightgrade and v.get('hit') in (0,1):
  grade_checked+=1;grade_match+=int(v['hit']==nightgrade[(tick,side)])
table(['measure','value'],[['graded records',len(real)],['distinct referenced file names',len(set(str(v.get('file')) for v in real))],['records with referenced data/real_bets file',linked],['records matching ticker/side in referenced file',matched],['ask matches / comparable',f'{ask_equal} / {ask_checked}'],['model matches / comparable',f'{p_equal} / {p_checked}'],['ticker/side also found in a receipt',receipt_match],['outcome matches / overlapping nightly grades',f'{grade_match} / {grade_checked}'],['receipt files read',receipts]])
line('Comparison of price/model checks uses absolute tolerances 0.0051 and 0.0011, respectively; asks over 1 are converted from cents. Receipt membership is ticker/side presence and does not establish a fill for a particular referenced leg. Nightly grade overlap is a consistency check, not independent outcome verification. Grade provenance includes historical reconstructed rules and live bets, and the file is a selected/deduplicated derivative rather than raw fills; it is not pooled into the forward paper tests. Raw receipt files do not generally contain settled outcomes. Live flags and source labels are those in the derivative, not independently established.')
line()
rc=Counter((x.get('src','?'),str(x.get('live'))) for x in real)
table(['source','live','n'],[[s,l,n] for (s,l),n in sorted(rc.items())])
rows=[]
for s in SPORTS:
 for kind in ['all','>=0.95']:
  z=[v for v in real if v.get('sport')==s and isinstance(v.get('p'),(int,float)) and isinstance(v.get('ask'),(int,float)) and v.get('hit') in (0,1) and 0<=v['p']<=1 and 0<=v['ask']<=1 and (kind=='all' or v['p']>=.95)]
  if z:
   y=np.array([v['hit'] for v in z]);p=np.array([v['p'] for v in z]);a=np.array([v['ask'] for v in z]);bp,lp=losses(y,p);ba,la=losses(y,a)
   rows.append([s,kind,len(z),f(y.mean()),f(p.mean()),f(a.mean()),f(bp.mean()),f(ba.mean()),f(lp.mean()),f(la.mean())])
table(['sport','model','n','hit','mean model','mean ask','model Brier','ask Brier','model logloss','ask logloss'],rows)

# RFQ best-maker quote, one RFQ per observation, split by RFQ date.
q=json.loads((ROOT/'research/strategy_lab/rfq_quotes.json').read_text())
combos=[]
with (ROOT/'data/real_kalshi_combos.jsonl').open() as h:
 for ln in h:
  try:combos.append(json.loads(ln))
  except ValueError:pass
comboids={str(c.get('rfq_id')) for c in combos if c.get('rfq_id')}
quote=[]; audit=Counter()
for r in q:
 audit['all']+=1
 date=r.get('date');posted=r.get('posted');qs=r.get('quotes')
 if not date or not isinstance(posted,(int,float)) or not np.isfinite(posted) or posted<=0 or not isinstance(qs,list):continue
 qq=[float(v) for v in qs if isinstance(v,(int,float)) and np.isfinite(v) and v>0]
 if not qq:continue
 audit['date_posted_quotes']+=1
 posted_rebuilt=None
 # Restrict strict audit to receipt explicitly linked by RFQ ID, full ask list.
 for fn in r.get('files',[]):
  path=ROOT/fn
  if not (fn.startswith('data/real_bets/') and 'receipt' in path.name and path.suffix=='.json'): continue
  try: obj=json.loads(path.read_text())
  except (ValueError,OSError): continue
  if str(obj.get('rfq',obj.get('rfq_id',''))) != str(r.get('rfq')): continue
  legs=obj.get('legs')
  if not isinstance(legs,list) or not legs:continue
  asks=[v.get('market_ask') if isinstance(v,dict) else None for v in legs]
  if not all(isinstance(a,(int,float)) and 0<a<=1 for a in asks):continue
  if isinstance(obj.get('n_legs'),int) and obj['n_legs']!=len(asks):continue
  posted_rebuilt=float(np.exp(-np.log(asks).sum()))
  break
 if posted_rebuilt is not None:
  audit['complete_receipt']+=1
  if abs(posted_rebuilt/posted-1)<.01:audit['posted_within1pct']+=1
 # Quotes in rfq_quotes are ratios, not absolute multipliers. Reconstruct best quoted multiplier from recorded posted.
 best=max(qq)
 quote.append(dict(rfq=r.get('rfq'),date=date,posted=posted,ratio=best,rebuilt=posted_rebuilt,placed=bool(r.get('placed')),combo=str(r.get('rfq')) in comboids))
qdf=pd.DataFrame(quote)
line('## RFQ haircut')
line()
line('One observation per RFQ with at least one positive recorded maker quote; choose the highest maker multiplier, before fees. The quote file stores normalized quote ratios, so maker multiplier is reconstructed as max(quote ratios) × recorded posted; strict analysis divides this by the independently recomputed product-of-asks posted from an RFQ-matched receipt. The source ratios are rounded and raw quote provenance is heterogeneous. The strict receipt subset is selected and is not representative of all requests; recorded posted includes estimates in the supplementary sample. Dates are recorded RFQ dates. No clipping of ratios or predictions; ratios can exceed 1. The flat baseline is the training median ratio. MAE is on ratio scale, and the log-linear fit is OLS on log ratio; its slope interval resamples training dates, not individual quotes. Excluded no-quote requests have no observed maker multiplier.')
line()
table(['measure','value'],[['RFQ records',audit['all']],['date + posted + positive quotes',audit['date_posted_quotes']],['linked receipt with full asks and matching RFQ',audit['complete_receipt']],['rebuilt/recorded posted within 1%',audit['posted_within1pct']],['complete-date records matched to combo ledger RFQ',int(qdf.combo.sum())],['combo ledger records',len(combos)]])

def haircut(data,label):
 if data.empty:return
 data=data.copy();dates=sorted(data.date.unique());n=int(.7*len(dates));train=data[data.date.isin(dates[:n])];test=data[data.date.isin(dates[n:])]
 assert not n or n==len(dates) or dates[n-1]<dates[n]
 if len(train)<2 or len(test)<1:return
 x=np.log(train.posted.to_numpy());y=np.log(train.ratio.to_numpy());a,b=np.linalg.lstsq(np.column_stack([np.ones(len(x)),x]),y,rcond=None)[0]
 pred=np.exp(a+b*np.log(test.posted.to_numpy())); med=float(np.median(train.ratio));true=test.ratio.to_numpy()
 # Bootstrap whole date clusters and refit; skip degenerate x.
 groups=[train[train.date==date] for date in dates[:n]]; co=[]
 for _ in range(B):
  ids=rng.integers(0,len(groups),len(groups));j=pd.concat([groups[i] for i in ids]);xx=np.log(j.posted.to_numpy());yy=np.log(j.ratio.to_numpy())
  if np.ptp(xx)>1e-12:co.append(np.linalg.lstsq(np.column_stack([np.ones(len(xx)),xx]),yy,rcond=None)[0][1])
 lo,hi=np.quantile(co,[.025,.975]) if len(co)>10 else (np.nan,np.nan)
 return [label,len(data),len(dates),len(train),len(test),dates[n-1],dates[n],f(a),f(b),f(lo),f(hi),f(10**b),f(np.mean(np.abs(pred-true))),f(np.mean(np.abs(med-true))),f(med),int(data.placed.sum())]
strict=qdf[qdf.rebuilt.notna()].copy()
strict['ratio']=strict.ratio*strict.posted/strict.rebuilt
strict['posted']=strict.rebuilt
hr=[haircut(strict,'receipt-rebuilt'),haircut(qdf,'recorded-posted')]
table(['sample','RFQs','dates','train n','test n','last train','first test','intercept','slope','slope CI low','slope CI high','10x multiplier','fit MAE','median MAE','train median','placed n'],[x for x in hr if x])
line('The 10x value is 10^slope: a multiplicative change in quoted/posted ratio for a 10-fold increase in posted payout. This is not a causal estimate; quote availability, RFQ selection, date drift, leg correlation, and fee differences may confound it. The recorded-posted sample is a sensitivity analysis, not independently reconstructed for every RFQ. Some RFQs with a filled ratio but no list of maker quotes are excluded. Best quote may not be the accepted quote; filled-only records do not stand in for observed maker quote lists.')
line()
(OUT/'RESULTS.md').write_text('\n'.join(L)+'\n')
print('Wrote',OUT/'RESULTS.md')
