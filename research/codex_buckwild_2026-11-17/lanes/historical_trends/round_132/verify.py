import csv, hashlib, json, math
from pathlib import Path
P=Path(__file__).resolve().parent
rows=list(csv.DictReader((P/'sample.csv').open()))
res=json.loads((P/'results.json').read_text())
assert len(rows)==res['counts']['valid_both_moneylines']
def p(odds):
 x=float(odds)
 return 100/(100+x) if x>0 else -x/(100-x)
for row in rows:
 h,a=p(row['hml']),p(row['aml'])
 assert math.isclose(h/(h+a),float(row['p']),abs_tol=1e-12)
 assert int(float(row['hs'])>float(row['as_']))==int(row['y'])
t=[r for r in rows if r['season'] in ('2021','2022')]; v=[r for r in rows if r['season'] in ('2023','2024')]
r=sum(int(z['y'])-float(z['p']) for z in t)/len(t)
def losses(z):
 y=int(z['y']); b=min(.99,max(.01,float(z['p']))); a=min(.99,max(.01,b+r))
 return [(y-b)**2,(y-a)**2,-y*math.log(b)-(1-y)*math.log1p(-b),-y*math.log(a)-(1-y)*math.log1p(-a)]
means=[sum(losses(z)[i] for z in v)/len(v) for i in range(4)]
for got,k in zip(means,['baseline_brier','adjusted_brier','baseline_log_loss','adjusted_log_loss']): assert math.isclose(got,res[k],abs_tol=1e-12)
assert math.isclose(r,res['train_residual'],abs_tol=1e-12)
files=sorted(Path('research/codex_buckwild_2026-11-17').glob('round_*/REPORT.md'))
h=hashlib.sha256(); size=0
for f in files:
 data=f.read_bytes(); h.update(str(f).encode()+b'\0'+data); size+=len(data)
required=['research/self_loop/BLAINE.md','research/COACH_LOG.md','research/grok_work/2026-11-16_overnight.md','research/NEGATIVE_RESULTS.md','research/MODEL_VS_MARKET.md']
required_hashes={f:hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in required}
out={'sample_n':len(rows),'discovery_n':len(t),'validation_n':len(v),'verified':['moneyline conversion','outcome from displayed scores','train residual','Brier and log-loss means'],'not_verified':['original games and odds independently','prior-day schedule completeness','bootstrap','source publication and quote timing'],'prior_main_reports_programmatically_read':len(files),'prior_reports_bytes':size,'prior_reports_combined_sha256':h.hexdigest(),'required_read_sha256':required_hashes}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
