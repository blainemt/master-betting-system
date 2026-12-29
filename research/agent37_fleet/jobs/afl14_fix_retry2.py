
from pathlib import Path
import json
F=Path('/workspace/master-betting/research/agent37_fleet')
p=F/'jobs/afl14_worker.py'
s=p.read_text()
a="same=same[np.isclose(same.line,same.ref_line)]"
assert a in s
s=s.replace(a,"same=same[np.isclose(pd.to_numeric(same.line,errors='coerce').to_numpy(float),pd.to_numeric(same.ref_line,errors='coerce').to_numpy(float))]")
p.write_text(s)
d=json.load(open(F/'outputs/afl14_opening_lines_and_clv/batch_retry1/summary.json'))
jobs=json.load(open(F/'jobs/afl14_retry_manifest.json'))['jobs']
failed=[jobs[j['index']] for j in d['jobs'] if j['status']!='succeeded']
json.dump({'jobs':failed},open(F/'jobs/afl14_retry2_manifest.json','w'),indent=1)
print([j['name'] for j in failed])
