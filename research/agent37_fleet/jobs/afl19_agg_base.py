
import json,csv,shutil,subprocess,math,collections,hashlib
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl17_doublelock_steam_and_pruning';I=F/'jobs/afl17_inputs'

def finite(x):
 try:return x is not None and math.isfinite(float(x))
 except:return False
def pct(x):return '—' if not finite(x) else f'{100*float(x):+.1f}%'
def num(x,d=2):return '—' if not finite(x) else f'{float(x):+.{d}f}'
def pv(x):return '—' if not finite(x) else f'{float(x):.4g}'
def usd(x):return '—' if not finite(x) else (f'-USD {-float(x):,.2f}' if float(x)<0 else f'USD {float(x):,.2f}')
def cl(s):return str(s).replace('|',' / ')
def dump(p,d):Path(p).write_text(json.dumps(d,indent=2,default=str,allow_nan=False))
def bh(p):
 n=len(p);order=sorted(range(n),key=lambda i:p[i]);q=[1.]*n;prev=1.
 for rank in range(n-1,-1,-1):
  i=order[rank];prev=min(prev,p[i]*n/(rank+1));q[i]=prev
 return q

pre=json.load(open(I/'preregistration.json'))
prehash=hashlib.sha256((I/'preregistration.json').read_bytes()).hexdigest()
R={};V={}
for b in [O/'batch_main']+sorted(O.glob('batch_retry*')):
 if not (b/'summary.json').exists():continue
 for j in json.load(open(b/'summary.json'))['jobs']:
  if j['status']!='succeeded':continue
  p=b/f"{j['index']:03d}"/'output'
  v=json.load(open(p/'verification.json'));s=int(v['shard'])
  assert v['preregistration_sha256']==prehash
  if s in R:raise RuntimeError(f'Duplicate successful shard {s}')
  V[s]=v;R[s]=dict(ledger=json.load(open(p/'ledger.json')),details=json.load(open(p/'details.json')))
  dest=O/'shards'/f'{s:03d}';dest.mkdir(parents=True,exist_ok=True)
  for e in p.iterdir():
   if e.is_file():shutil.copy2(e,dest/e.name)
assert set(R)==set(range(36)),sorted(set(range(36))-set(R))
rows=[r for s in sorted(R) for r in R[s]['ledger']]
keys=[r['hypothesis'] for r in rows]
assert len(keys)==len(set(keys)),[k for k,v in collections.Counter(keys).items() if v>1][:10]
P=sorted([r for r in rows if r['primary']],key=lambda r:r['primary_id'])
assert [r['primary_id'] for r in P]==[h['id'] for h in pre['primary_hypotheses']]

def pval(r):return float(r['p_conservative']) if finite(r.get('p_conservative')) else 1.
fullp=[pval(r) for r in rows];fq=bh(fullp)
pri=bh([pval(r) for r in P])
padj={r['hypothesis']:(pri[i],min(1.,pval(r)*len(P))) for i,r in enumerate(P)}
for i,r in enumerate(rows):
 r['ledger_id']=f'AFL17-{i+1:05d}'
 r['bh_q_primary'],r['bonferroni_p_primary']=padj.get(r['hypothesis'],(None,None))
 r['bh_q_full']=fq[i];r['bonferroni_p_full']=min(1.,fullp[i]*len(rows))
 why=[]
 if r.get('shadow') or r.get('sport')=='NCAAB':why.append('NCAAB shadow or mixed with NCAAB')
 if (r.get('games') or 0)<30:why.append('<30 forward games')
 if (r.get('dates') or 0)<5:why.append('<5 forward dates')
 if r['kind']=='ticket_intervention':
  if not finite(r.get('effect')) or r['effect']<=0:why.append('incremental improvement not positive')
  if not finite(r.get('retained_roi')) or r['retained_roi']<=0:why.append('resulting portfolio net ROI not positive')
  if not finite(r.get('portfolio_ex_top')) or r['portfolio_ex_top']<=0:why.append('portfolio not positive excluding top payout')
 elif not finite(r.get('roi')) or r['roi']<=0:why.append('net ROI not positive')
 if not finite(r.get('t_game')) or r['t_game']<3:why.append('game t < 3')
 if not finite(r.get('t_date')) or r['t_date']<3:why.append('date t < 3')
 if not finite(r.get('ex_top')) or r['ex_top']<=0:why.append('not positive excluding top payout')
 
 if not r.get('forward'):why.append('not a designated forward evaluation')
 base=list(why)
 r['passes_primary_family']=bool(r['primary'] and not base and r['bh_q_primary']<=.05 and r['bonferroni_p_primary']<=.05)
 r['passes_full_ledger']=bool(not base and r['bh_q_full']<=.05 and r['bonferroni_p_full']<=.05)
 if r['primary']:
  if r['bh_q_primary']>.05:why.append('primary BH q > 0.05')
  if r['bonferroni_p_primary']>.05:why.append('primary Bonferroni > 0.05')
 if r['bh_q_full']>.05:why.append('full BH q > 0.05')
 if r['bonferroni_p_full']>.05:why.append('full Bonferroni > 0.05')
 r['promoted']=bool(r['passes_primary_family'] and r['passes_full_ledger'])
 if not r['primary']:why.append('not in primary preregistered family')
 r['promotion_failure_reason']='; '.join(why)

cols=list(dict.fromkeys(k for r in rows for k in r))
with open(O/'multiple_testing_ledger.csv','w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=cols);w.writeheader()
 for r in rows:w.writerow({k:json.dumps(v) if isinstance(v,(dict,list)) else v for k,v in r.items()})
with open(O/'multiple_testing_ledger.jsonl','w') as f:
 for r in rows:f.write(json.dumps(r,allow_nan=False)+'\n')

status=json.loads(subprocess.check_output(['python3',str(F/'agent37_runner.py'),'status'],text=True))
runs=[]
for p in sorted((F/'outputs').glob('afl17_staging_*/summary.json'))+sorted(O.glob('batch_*/summary.json')):
 d=json.load(open(p));js=d['jobs']
 runs.append(dict(name=p.parent.name,batch_id=d['batch_id'],shards=len(js),
  succeeded=sum(j['status']=='succeeded' for j in js),deleted=sum(bool(j.get('deleted')) for j in js),
  runtime_seconds=d.get('runtime_seconds'),cost_usd=sum(float(j.get('estimated_cost_usd') or 0) for j in js),
  cleanup_errors=d.get('cleanup_errors',[]),instance_ids=[j.get('instance_id') for j in js]))
ids={i for r in runs for i in r['instance_ids']}
telemetry=dict(batch_ids=[r['batch_id'] for r in runs],
 main_batch_id=next(r['batch_id'] for r in runs if r['name']=='batch_main'),
 final_succeeded=len(R),final_shards=36,runs=runs,total_cost_usd=sum(r['cost_usd'] for r in runs),
 cleanup_errors=[e for r in runs for e in (r['cleanup_errors'] or [])],
 afl17_sandboxes_remaining=[i['id'] for i in status['instances'] if i['id'] in ids],
 balance_usd=status['billing']['balance_usd'],auto_top_up_enabled=status['billing'].get('auto_top_up_enabled'))
dates=[v['max_game_date'] for v in V.values() if v.get('max_game_date')]
bad=sum(v['rows_ge_2026_12_27'] for v in V.values())
stage={}
for n in ['sports17_audit.json','kalshi17_audit.json']:
 if (I/n).exists():stage[n]=json.load(open(I/n))
for a in stage.values():
 for c in a.get('checks',{}).values():
  bad+=int(c.get('rows_ge_2026_12_27',0))
  if c.get('max'):dates.append(c['max'])
wf=R[35]['details'].get('walkforward',{})
verification=dict(shards_verified=len(V),max_game_date=max(dates),rows_ge_2026_12_27=bad,final_holdout_rows=bad,
 walk_forward_daily_folds=len(wf.get('daily',[])),game_overlap=sum(f['game_overlap'] for f in wf.get('daily',[]))+R[27]['details']['cross_date_game_overlap'],
 protected_databases_staged=0,odds_api_credits_used=0,preregistration_sha256=prehash)
assert verification['max_game_date']<='2026-12-26' and bad==0

promoted=[r for r in rows if r['promoted']]
md=[]
