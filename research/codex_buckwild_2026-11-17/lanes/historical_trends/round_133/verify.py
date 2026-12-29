from pathlib import Path
from datetime import datetime,timezone,timedelta
import csv,math,json,hashlib,subprocess,gzip
P=Path(__file__).resolve().parent
rows=list(csv.DictReader((P/'sample.csv').open())); d=[x for x in rows if x['season']=='2021'];v=[x for x in rows if x['season'] in ('2023','2024')]
raw=json.loads((P/'results.json').read_text()); errors=[]
def implied(a):
 a=float(a);return 100/(a+100) if a>0 else -a/(-a+100)
def probability(row):
 a=implied(row['hml']);b=implied(row['aml']);return a/(a+b)
def mean(xs):
 xs=list(xs);return sum(xs)/len(xs)
for x in rows:
 p=probability(x);y=int(float(x['hs'])>float(x['as_']))
 if abs(p-float(x['p']))>1e-12 or y!=int(x['y']):errors.append('row calculation: '+x['gid'])
r=mean(int(x['y'])-probability(x) for x in d)
p=[max(.01,min(.99,probability(x))) for x in v];a=[max(.01,min(.99,x+r)) for x in p];y=[int(x['y']) for x in v]
brier=lambda ps:mean((yy-pp)**2 for yy,pp in zip(y,ps))
ll=lambda ps:mean(-yy*math.log(pp)-(1-yy)*math.log(1-pp) for yy,pp in zip(y,ps))
checks={'train_residual':r,'baseline_brier':brier(p),'adjusted_brier':brier(a),'baseline_log_loss':ll(p),'adjusted_log_loss':ll(a)}
for k,value in checks.items():
 if abs(raw[k]-value)>1e-12:errors.append('aggregate mismatch: '+k)
cap=json.loads((P/'capture_results.json').read_text());receipts=list(cap['schedule_receipts'])
for e in cap['events']:
 for key in ('point_receipt','hourly_receipt','markets_receipt','book_receipt'):
  if key in e:receipts.append(e[key])
for receipt in receipts:
 if 'file' in receipt and hashlib.sha256((P/receipt['file']).read_bytes()).hexdigest()!=receipt['sha256']:errors.append('receipt hash: '+receipt['file'])
valid=[e for e in cap['events'] if e['status'] in ('valid_high','valid_low')]
def date(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
for e in valid:
 assert date(e['hourly_receipt']['received_utc'])<=date(e['kickoff_utc'])-timedelta(hours=3)
 data=(P/e['hourly_receipt']['file']).read_bytes();dta=json.loads(gzip.decompress(data) if data[:2]==b'\x1f\x8b' else data);periods=[x for x in dta['properties']['periods'] if date(x['startTime'])<=date(e['kickoff_utc'])<date(x['endTime'])]
 if len(periods)!=1 or periods[0]['windSpeed']!=e['wind_raw']:errors.append('period mismatch: '+e['id'])
commit_time=int(subprocess.check_output(['git','show','-s','--format=%ct','8a15ee664'],text=True).strip()); first=min(date(x['request_utc']).timestamp() for x in receipts)
if commit_time>first:errors.append('commit timing')
verification={'status':'PASS' if not errors else 'FAIL','errors':errors,'rows_checked':len(rows),'training_rows':len(d),'validation_rows':len(v),'point_estimates_checked':checks,'receipt_hashes_checked':len(receipts),'valid_nws_forecasts_checked':len(valid),'prereg_commit_unix':commit_time,'first_successful_schedule_request_unix':first,'limits':'Arithmetic and receipt hashes only; not independent source authentication, team history completeness, sampling CIs, market execution or event settlement.'}
(P/'verification.json').write_text(json.dumps(verification,indent=2)+'\n');print(json.dumps(verification,indent=2))
if errors:raise SystemExit(1)
