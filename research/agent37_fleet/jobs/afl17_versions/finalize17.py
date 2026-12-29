
import json,csv,hashlib,subprocess
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet');O=F/'outputs/afl17_doublelock_steam_and_pruning'
s=json.load(open(O/'summary.json'))
old=s['recommendation']
new=("AFL-18: preregister one paper-only confirmation of pooled CORE5 totals and spreads with favorable full-point sharp-versus-soft line lag, "
 "excluding DraftKings, at the next snapshot and +30 minutes. This pooled approach uses the broader sportsbook signal, which remained positive outside DraftKings, "
 "and should verify executable depth. Stop pursuing the double-lock Kalshi entry and prefer whole-ticket skipping over leg pruning in paper ticket tests. "
 "Keep December 27 onward and the final holdout sealed.")
s['recommendation']=new
s['timing_amendment']=json.load(open(F/'jobs/afl17_versions/timing_amendment.json'))
(O/'summary.json').write_text(json.dumps(s,indent=2,allow_nan=False))
m=(O/'summary.md').read_text()
assert old in m
m=m.replace(old,new)
note='- The December 26 cohort includes every ticket containing a December 26 leg; those tickets span two evaluation dates.'
m=m.replace('## Limitations', '## Limitations'+chr(10)+chr(10)+note)
(O/'summary.md').write_text(m)
a=F/'jobs/afl17_aggregate.py'
t=a.read_text()
needle="summary=dict(version='AFL-17'"
replacement='md=[x.replace(rec,'+repr(new)+') for x in md]'+chr(10)+'rec='+repr(new)+chr(10)+needle
a.write_text(t.replace(needle,replacement,1))
(F/'jobs/afl17_versions/afl17_aggregate_v2.py').write_text(a.read_text())
for n in ['summary.md','summary.json','candidates.json','multiple_testing_ledger.csv','multiple_testing_ledger.jsonl']:
 p=O/n;assert p.exists() and p.stat().st_size>0;print(n,p.stat().st_size)
j=[json.loads(l) for l in open(O/'multiple_testing_ledger.jsonl')]
c=list(csv.DictReader(open(O/'multiple_testing_ledger.csv')))
assert len(j)==len(c)==1234
assert hashlib.sha256((O/'preregistration.json').read_bytes()).hexdigest()==s['verification']['preregistration_sha256']
ids={i for r in s['telemetry']['runs'] for i in r['instance_ids'] if i}
assert all(r['deleted']==sum(1 for i in r['instance_ids'] if i) for r in s['telemetry']['runs'])
st=json.loads(subprocess.check_output(['python3',str(F/'agent37_runner.py'),'status'],text=True))
print(json.dumps(st,indent=2))
print('orphans',[i['id'] for i in st['instances'] if i['id'] in ids])
