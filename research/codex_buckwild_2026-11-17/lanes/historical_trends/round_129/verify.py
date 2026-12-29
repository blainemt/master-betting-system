import csv,json,math
from pathlib import Path
P=Path(__file__).resolve().parent
r=json.loads((P/'results.json').read_text())
with (P.parent/'round_125/joined_forecasts.csv').open(newline='') as f:
    rows=list(csv.DictReader(f))
train=[]; valid=[]
for row in rows:
    if row['season'] not in ('2021','2022','2023','2024') or row['reason']:
        continue
    try: wind=float(row['wind']); forecast=float(row['wind_mph'])
    except ValueError: continue
    if not math.isfinite(wind) or not math.isfinite(forecast): continue
    (train if row['season'] in ('2021','2022') else valid).append((forecast>=10,wind>=10))
assert len(train)==52 and len(valid)==52
base=(sum(y for _,y in train)+1)/(len(train)+2)
probs={v:(sum(y for h,y in train if h==v)+1)/(sum(h==v for h,y in train)+2) for v in (False,True)}
brier0=sum((y-base)**2 for _,y in valid)/len(valid)
brier1=sum((y-probs[h])**2 for h,y in valid)/len(valid)
ll=lambda y,p:-(y*math.log(p)+(1-y)*math.log(1-p))
log0=sum(ll(y,base) for _,y in valid)/len(valid)
log1=sum(ll(y,probs[h]) for h,y in valid)/len(valid)
assert math.isclose(r['metrics']['brier']['gain'],brier0-brier1,abs_tol=1e-14)
assert math.isclose(r['metrics']['log_loss']['gain'],log0-log1,abs_tol=1e-14)
confusion={f'forecast_{int(h)}_observed_{int(y)}':sum(a==h and b==y for a,b in valid) for h in (False,True) for y in (False,True)}
out={'status':'pass','checks':'independent csv count, probability smoothing, confusion, Brier and log loss; bootstrap, raw timestamp authentication and recorded-wind source not independently verified','validation_confusion':confusion,'n_train':len(train),'n_validation':len(valid)}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
