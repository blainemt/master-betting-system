#!/usr/bin/env python3
"""Exposed-data joint model and forward-only R191 forecast companion; no network."""
import datetime as dt, hashlib, importlib.util, itertools, json, math, os, sys, time
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
from scipy.optimize import minimize, minimize_scalar

H=Path(__file__).resolve().parent
R=H.parent
UTC=dt.timezone.utc
PT=ZoneInfo('America/Los_Angeles')
PARENT=R/'round_187/study.py'
spec=importlib.util.spec_from_file_location('r187',PARENT)
r187=importlib.util.module_from_spec(spec); spec.loader.exec_module(r187)

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def now(): return dt.datetime.now(UTC)
def parse(x):
 d=dt.datetime.fromisoformat(x.replace('Z','+00:00'))
 if d.tzinfo is None: raise ValueError('naive timestamp')
 return d.astimezone(UTC)
def feature(a,b): return min(2.0,abs(math.log(a/(1-a))-math.log(b/(1-b))))
def prob(a,b,beta): return r187.joint(a,b,max(-2.,min(2.,beta[0]+beta[1]*feature(a,b))))
def loss(p,y):
 p=min(1-1e-12,max(1e-12,p));return -y*math.log(p)-(1-y)*math.log1p(-p)
def objective(groups,beta,hetero):
 game=[]
 for _,pairs in groups:
  game.append(sum(loss(prob(a,b,beta),y) for a,b,y in pairs)/len(pairs))
 return sum(game)/len(game)+beta[0]**2/200+(beta[1]**2/20 if hetero else 0)
def fit(groups,hetero,min_games):
 if len(groups)<min_games or sum(len(v) for _,v in groups)<30: raise ValueError('insufficient training coverage')
 if hetero:
  res=minimize(lambda b:objective(groups,b,True),[0.,0.],method='L-BFGS-B',bounds=[(-2.,2.),(-2.,2.)],options={'ftol':1e-12,'maxiter':1000})
  if not res.success or not np.all(np.isfinite(res.x)): raise ValueError('heterogeneous optimizer failure '+str(res.message))
  return [float(x) for x in res.x]
 res=minimize_scalar(lambda b:objective(groups,[b,0.],False),bounds=(-2.,2.),method='bounded',options={'xatol':1e-10})
 if not res.success or not math.isfinite(res.x): raise ValueError('baseline optimizer failure')
 return [float(res.x),0.]
def evaluate(groups):
 base=fit(groups,False,10);model=fit(groups,True,10);ds=[];bs=[]
 for k,pairs in groups:
  rest=[item for item in groups if item[0]!=k]
  f0=fit(rest,False,9);f1=fit(rest,True,9)
  ds.append(sum(loss(prob(a,b,f0),y)-loss(prob(a,b,f1),y) for a,b,y in pairs)/len(pairs))
  bs.append(sum((prob(a,b,f0)-y)**2-(prob(a,b,f1)-y)**2 for a,b,y in pairs)/len(pairs))
 rng=np.random.default_rng(202);draws=rng.integers(0,len(ds),size=(10000,len(ds)))
 samples=np.asarray(ds)[draws].mean(axis=1)
 return {'baseline_coefficients':base,'challenger_coefficients':model,'logloss_baseline_minus_challenger':float(np.mean(ds)), 'brier_baseline_minus_challenger':float(np.mean(bs)), 'bootstrap_90_logloss':np.quantile(samples,[.05,.95]).tolist(),'games':len(groups),'pairs':sum(len(v) for _,v in groups)}
def snapshot_hashes():
 return {str(p.relative_to(R)):digest(p) for p in [H/'PREREG.md',H/'study.py',PARENT,R/'round_104/results.json',R/'round_191/PREREG.md',R/'round_191/study.py']}
def write_new(path,obj):
 with path.open('x') as f:json.dump(obj,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n');f.flush();os.fsync(f.fileno())
def train():
 src=R/'round_104/results.json'; rows,groups,rejected=r187.training(json.loads(src.read_text())['rows']); res=evaluate(groups)
 result={'protocol':'R202-NHL-PAIR-HETEROGENEITY','created_utc':now().isoformat(),'leg_count':len(rows),'rejected':rejected,'training':res,'hashes':snapshot_hashes(),'exposed_training':True,'promotion':False}
 write_new(H/'training_results.json',result)
 print(json.dumps(result,sort_keys=True),flush=True)
def check_frozen():
 model=H/'training_results.json'; manifest=json.loads((H/'manifest.json').read_text())
 if digest(model)!=manifest['model_sha256'] or snapshot_hashes()!=manifest['hashes']: raise ValueError('frozen source/model mismatch')
 return json.loads(model.read_text())
def init():
 model=json.loads((H/'training_results.json').read_text())
 if model['hashes']!=snapshot_hashes(): raise ValueError('training source mismatch')
 write_new(H/'manifest.json',{'created_utc':now().isoformat(),'hashes':snapshot_hashes(),'model_sha256':digest(H/'training_results.json')})
def process(day):
 local=now().astimezone(PT)
 if not (dt.date(2026,11,25)<=day<=dt.date(2026,12,8) and day==local.date() and dt.time(10,16)<=local.time().replace(tzinfo=None)<dt.time(10,45)):
  raise ValueError('outside fixed prediction window')
 model=check_frozen(); src=R/'round_191'/('forward_'+str(day)+'_results.json'); receipt=R/'round_191'/('forward_'+str(day)+'_receipts.json.gz')
 if not src.exists() or not receipt.exists():raise FileNotFoundError('R191 source not yet complete')
 source=json.loads(src.read_text())
 if source.get('day')!=str(day) or source.get('pilot') is not False or source.get('cohort') is not True or source.get('clock_valid') is not True: raise ValueError('invalid R191 run')
 if source.get('receipt_sha256')!=digest(receipt):raise ValueError('R191 receipt mismatch')
 r191_manifest=json.loads((R/'round_191/manifest.json').read_text())
 if source.get('hashes')!=r191_manifest['hashes']:raise ValueError('R191 capture hashes mismatch')
 started=now();m=time.monotonic(); predictions=[];excluded=[];seen=set()
 for pair in source.get('selection',[]):
  try:
   game=str(pair['game']); start=parse(pair['start']); book_end=parse(pair['book_end']);legs=pair['legs']
   if game in seen or len(legs)!=2 or len({x['ticker'] for x in legs})!=2:raise ValueError('duplicate/invalid pair')
   seen.add(game)
   if not book_end<start or not started<start:raise ValueError('book or forecast after start')
   a,b=[float(x['no_ask']) for x in legs]
   if not all(.75<=p<=.98 for p in [a,b]) or not all(float(x['no_ask_size'])>=1 for x in legs): raise ValueError('price or depth')
   forecasts=pair['forecast']; beta=model['training']['challenger_coefficients']
   predictions.append({'game':game,'start':pair['start'],'tickers':[x['ticker'] for x in legs],'asks':[a,b], 'book_end':pair['book_end'],'r191_forecast':forecasts,'challenger':prob(a,b,beta)})
  except (KeyError,ValueError,TypeError,OverflowError) as e:excluded.append({'game':pair.get('game'),'reason':str(e)})
 finished=now()
 if abs((finished-started).total_seconds()-(time.monotonic()-m))>2:raise ValueError('forecast clock discontinuity')
 valid=[]
 for p in predictions:
  if finished>=parse(p['start']):excluded.append({'game':p['game'],'reason':'forecast output reached game start'})
  else:valid.append(p)
 out={'protocol':'R202-NHL-PAIR-HETEROGENEITY','day':str(day),'created_utc':finished.isoformat(),'source_sha256':digest(src),'receipt_sha256':digest(receipt),'model_sha256':digest(H/'training_results.json'),'predictions':valid,'excluded':excluded,'source_errors':source.get('errors',[]),'source_coverage':source.get('coverage',[]),'settlement_read':False}
 write_new(H/('forward_'+str(day)+'.json'),out)
 print(json.dumps({'day':str(day),'predictions':len(valid),'exclusions':len(excluded)}),flush=True)
def daemon():
 check_frozen();print('R202 companion started '+now().isoformat(),flush=True)
 while True:
  local=now().astimezone(PT);day=local.date();t=local.time().replace(tzinfo=None)
  if day>dt.date(2026,12,8):break
  if dt.date(2026,11,25)<=day<=dt.date(2026,12,8) and dt.time(10,16)<=t<dt.time(10,45):
   dest=H/('forward_'+str(day)+'.json');claim=H/('forward_'+str(day)+'.claim');src=R/'round_191'/('forward_'+str(day)+'_results.json')
   if not dest.exists() and not claim.exists() and src.exists():
    with claim.open('x') as f:f.write(now().isoformat()+'\n')
    try:process(day)
    except Exception as e:print('FORECAST_FAILURE '+str(day)+' '+repr(e),flush=True)
  time.sleep(20)
 print('R202 window complete '+now().isoformat(),flush=True)
if __name__=='__main__':
 commands={'train':train,'init':init,'daemon':daemon}
 if len(sys.argv)!=2 or sys.argv[1] not in commands:raise SystemExit('usage: study.py train|init|daemon')
 commands[sys.argv[1]]()
