from pathlib import Path
from datetime import datetime,timezone,timedelta
from collections import Counter
import hashlib,json,subprocess
p=Path(__file__).resolve().parent
parse=lambda s:datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(timezone.utc)
s=json.loads((p/'schedule_receipt.json').read_text()); f=json.loads((p/'forecast_receipt.json').read_text()); raw=json.loads((p/'nws_hourly.json').read_text()); event=s['events'][0]; kickoff=parse(event['kickoff']); periods=raw['properties']['periods']; check={}
check['one_scheduled_event']=len(s['events'])==1
check['event_identity']=event['id']==f['event_id']=='401873108' and event['status']=='pre' and event['indoor'] is False and event['neutral'] is False
check['schedule_sha256']=hashlib.sha256((p/'schedule_raw.json').read_bytes()).hexdigest()==s['sha256']
for key in ('point_receipt','hourly_receipt'):
 r=f[key];check[key+'_sha256']=hashlib.sha256((p/r['file']).read_bytes()).hexdigest()==r['sha256']
check['candidate_commit_precedes_nws']=int(subprocess.check_output(['git','show','-s','--format=%ct','57052ca9f'],text=True).strip())<=int(parse(f['point_receipt']['start_utc']).timestamp())
check['prereg_commit_precedes_nws']=int(subprocess.check_output(['git','show','-s','--format=%ct','f4810f2a3'],text=True).strip())<=int(parse(f['point_receipt']['start_utc']).timestamp())
check['nws_received_over_3h_before_kickoff']=parse(f['hourly_receipt']['received_utc'])<=kickoff-timedelta(hours=3)
cover=[x for x in periods if parse(x['startTime'])<=kickoff<parse(x['endTime'])]
check['no_covering_period']=len(cover)==0
check['forecast_correctly_marked_missing']=f['status']=='missing' and f.get('wind_mph') is None
last=max(parse(x['endTime']) for x in periods)
check['latest_end_before_kickoff']=last<kickoff
out={'checks':check,'all_pass':all(check.values()),'kickoff_utc':kickoff.isoformat(),'last_period_end_utc':last.isoformat(),'hours_from_last_end_to_kickoff':round((kickoff-last).total_seconds()/3600,2),'n_schedule_games':len(s['events']),'n_kickoff_hour_periods':len(cover),'n_valid_forecasts':0,'n_new_unique_games':0,'n_market_books':0,'n_scored_outcomes':0}
(p/'verification.json').open('x').write(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
