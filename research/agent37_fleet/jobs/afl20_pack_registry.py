import json,re,csv,shutil,gzip,collections
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
D=F/'jobs/afl20_registry_stage';D.mkdir(exist_ok=True)
old=json.load(open(F/'outputs/afl13_forensic_and_multiszn/master_afl1_to_12_registry.json'))
dirs={}
for b in old['batches']:
 for f in b['files']:
  p=F/f
  if p.parent.parent.name=='outputs' and p.name in ['summary.md','summary.json','multiple_testing_ledger.csv','candidates.json']:
   dirs.setdefault(int(b['batch']),p.parent)
for p in (F/'outputs').glob('afl*/summary.md'):
 m=re.match(r'afl(\d+)_',p.parent.name)
 if m and (p.parent/'summary.json').exists():
  n=int(m.group(1))
  if n==3 and 'priced_tail' in p.parent.name:n=4
  if n<=19:dirs[n]=p.parent
print('dirs',{k:v.name for k,v in sorted(dirs.items())})

def findruns(o,acc):
 if isinstance(o,dict):
  if 'batch_id' in o and isinstance(o.get('jobs'),list):
   js=o['jobs']
   acc[o['batch_id']]=dict(batch_id=o['batch_id'],shards=len(js),succeeded=sum(j.get('status')=='succeeded' for j in js),
    deleted=sum(bool(j.get('deleted')) for j in js),cost_usd=sum(float(j.get('estimated_cost_usd') or 0) for j in js),cleanup_errors=o.get('cleanup_errors',[]))
   return
  if 'batch_id' in o and 'cost_usd' in o and 'shards' in o:
   acc[o['batch_id']]={k:o.get(k) for k in ['batch_id','name','shards','succeeded','deleted','cost_usd','cleanup_errors']}
  for v in o.values():findruns(v,acc)
 elif isinstance(o,list):
  for v in o:findruns(v,acc)

def credits(o,path=''):
 out=[]
 if isinstance(o,dict):
  for k,v in o.items():
   if re.search('credit',k,re.I) and isinstance(v,(int,float)) and not isinstance(v,bool):out.append([path+'/'+k,v])
   elif isinstance(v,(dict,list)) and k not in ['tracks','details','primary','primary_results']:out+=credits(v,path+'/'+k)
 elif isinstance(o,list):
  for i,v in enumerate(o[:100]):
   if isinstance(v,dict):out+=credits(v,path+f'/{i}')
 return out

pack={'batches':[]}
for n in range(1,20):
 b=next((x for x in old['batches'] if int(x['batch'])==n),None)
 p=dirs.get(n)
 runs={}
 if b:findruns(b,runs)
 rec=dict(batch=n,title=b['title'] if b else '',source=str(p.relative_to(F)) if p else None,files=[])
 if p:
  for name in ['summary.json','summary.md']:
   q=p/name
   if q.exists():
    dst=D/f'afl{n}_{name}';shutil.copy2(q,dst);rec['files'].append(str(q.relative_to(F)))
  if (p/'summary.json').exists():
   x=json.load(open(p/'summary.json'))
   findruns(x.get('telemetry',{}),runs);findruns(x.get('batch',{}),runs)
   rec['credits']=credits(x)
   rec['verification']=x.get('verification')
   rec['summary_meta']={k:x[k] for k in ['version','tests','promoted','multiple_testing','odds_api'] if k in x and (not isinstance(x[k],list) or len(x[k])<10)}
  led=p/'multiple_testing_ledger.csv'
  if led.exists():
   with open(led,newline='') as f:
    rr=list(csv.DictReader(f))
   keys=set();names=set()
   for r in rr:
    h=r.get('hypothesis') or r.get('description') or ''
    keys.add((r.get('track',''),r.get('family',''),h));names.add(h)
   rec.update(logged_hypotheses=len(rr),unique_hypotheses=len(keys),hypothesis_source='ledger')
   with gzip.open(D/f'afl{n}_hypotheses.json.gz','wt') as w:json.dump(sorted(names),w)
 elif b:
  for f in b['files']:
   q=F/f
   if q.exists() and q.suffix in ['.md','.json'] and q.name!='summary.json' or (q.exists() and q.name.endswith('_summary.json')):
    dst=D/f'afl{n}_{q.name}';shutil.copy2(q,dst);rec['files'].append(str(q.relative_to(F)))
 if b:
  rec['previous']={k:v for k,v in b.items() if k not in ['runs']}
 for root in [F/'outputs']:
  for q in root.glob('afl*/summary.json'):
   m=re.match(r'afl(\d+)_',q.parent.name)
   if m and int(m.group(1))==n and q.parent!=p:
    x=json.load(open(q))
    if 'batch_id' in x and 'jobs' in x:findruns(x,runs)
  if p:
   for q in p.glob('*/summary.json'):
    try:x=json.load(open(q))
    except:continue
    if isinstance(x,dict) and 'batch_id' in x and 'jobs' in x:findruns(x,runs)
 rec['runs']=list(runs.values())
 pack['batches'].append(rec)
 print(n,rec['source'],len(runs),round(sum(float(r.get('cost_usd') or 0) for r in runs.values()),6),rec.get('logged_hypotheses'),rec.get('unique_hypotheses'),rec.get('credits'))
shutil.copy2(F/'outputs/afl13_forensic_and_multiszn/master_afl1_to_12_registry.md',D/'master_afl1_to_12_registry.md')
json.dump(pack,open(D/'registry_pack.json','w'),indent=2,default=str)
