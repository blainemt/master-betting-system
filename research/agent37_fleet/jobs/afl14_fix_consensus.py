
from pathlib import Path
import json,shutil
F=Path('/workspace/master-betting/research/agent37_fleet')
p=F/'jobs/afl14_worker.py'
shutil.copy2(p,F/'jobs/afl14_worker_initial_failed.py')
s=p.read_text()
a="m=Z.groupby(k,sort=False,observed=True).agg(m1=('p1','median'),m2=('p2','median'),fair=('fair','median')).reset_index()"
assert a in s
s=s.replace(a,a.replace("fair=('fair','median')","median_fair=('fair','median')"))
a=" a['p2']=a.price2;a['book1']=a.bookmaker"
assert a in s
s=s.replace(a,a+"\n a['fair']=a.median_fair")
p.write_text(s)
B=F/'outputs/afl14_opening_lines_and_clv/batch_main'
d=json.load(open(B/'summary.json'))
jobs=json.load(open(F/'jobs/afl14_manifest.json'))['jobs']
failed=[jobs[j['index']] for j in d['jobs'] if j['status']!='succeeded']
json.dump({'jobs':failed},open(F/'jobs/afl14_retry_manifest.json','w'),indent=1)
print('retry',len(failed))
