from pathlib import Path
from collections import Counter
import csv, json, math
P=Path(__file__).resolve().parent
with (P.parent/'round_125/joined_forecasts.csv').open(newline='') as f:
    data=list(csv.DictReader(f))
assert all(int(r['season']) in (2021,2022,2023,2024) for r in data)
assert len({r['gid'] for r in data})==len(data)
def good(r):
    try: float(r['wind_mph'])
    except (ValueError,TypeError): return False
    return not r['reason'] and r['result'] in ('under','over')
tr=[r for r in data if int(r['season']) in (2021,2022) and good(r)]
va=[r for r in data if int(r['season']) in (2023,2024) and good(r)]
counts=lambda rows: Counter(('high' if float(r['wind_mph'])>=10 else 'low',r['result']) for r in rows)
c=counts(tr); v=counts(va)
base=(sum(r['result']=='under' for r in tr)+1)/(len(tr)+2)
prob={k:(c[k,'under']+1)/(c[k,'under']+c[k,'over']+2) for k in ('high','low')}
def score(p,r):
    y=int(r['result']=='under')
    return ((y-p)**2,-(y*math.log(p)+(1-y)*math.log(1-p)))
bs=[score(base,r) for r in va]
fs=[score(prob['high' if float(r['wind_mph'])>=10 else 'low'],r) for r in va]
res=json.loads((P/'results.json').read_text())
for i,key in enumerate(('brier','log_loss')):
    for name, rows in [('baseline',bs),('forecast',fs)]:
        actual=sum(row[i] for row in rows)/len(rows)
        assert abs(actual-res['metrics'][key][name])<1e-12
assert len(tr)==res['discovery']['eligible'] and len(va)==res['validation']['eligible']
for key,ct in [('low',v),('high',v)]:
    assert ct[key,'under']==res['validation']['groups'][key]['unders']
    assert ct[key,'over']==res['validation']['groups'][key]['overs']
report={'status':'PASS', 'train_n':len(tr), 'validation_n':len(va), 'train_counts':{str(k):val for k,val in c.items()}, 'validation_counts':{str(k):val for k,val in v.items()}, 'checked':'Independent standard-library recount, probabilities and Brier/log loss. Bootstrap, p/q, source authenticity and dates not independently reproduced.'}
(P/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
