from pathlib import Path
from datetime import datetime,timezone,timedelta
from decimal import Decimal,ROUND_CEILING
import hashlib,json,subprocess
p=Path(__file__).resolve().parent; src=p.parent/'round_125/prospective_forecast_manifest.json'
a=json.loads(src.read_text()); r=json.loads((p/'capture_results.json').read_text()); old={x['event']['id']:x for x in a['games']}
assert len(r['games'])==6 and len(old)==6
checks=0
for row in r['games']:
 x=old[row['id']]; kickoff=datetime.fromisoformat(row['kickoff'].replace('Z','+00:00'))
 for key in ['point_receipt','hourly_receipt','market_receipt','book_receipt']:
  if key not in row:continue
  q=row[key]; assert q['status']==200 and hashlib.sha256((p/q['file']).read_bytes()).hexdigest()==q['sha256']; checks+=1
  assert datetime.fromisoformat(q['received_utc'])<kickoff-timedelta(hours=3)
 h=json.loads((p/row['hourly_receipt']['file']).read_text())['properties']
 ps=[v for v in h['periods'] if datetime.fromisoformat(v['startTime'])<=kickoff<datetime.fromisoformat(v['endTime'])]
 assert len(ps)==1 and ps[0]['windSpeed']==f"{int(row['wind_mph'])} mph"
 assert row['first_mph']==x['wind_mph'] and row['change_mph']==row['wind_mph']-x['wind_mph']
 assert row['threshold_flip']==((row['wind_mph']>=10)!=(x['wind_mph']>=10))
changes=[x['change_mph'] for x in r['games']]; assert changes==[0]*6
high=[x for x in r['games'] if x['status']=='valid_high']; assert len(high)==1
x=high[0]; data=json.loads((p/x['market_receipt']['file']).read_text())['markets']; active=sorted([(Decimal(str(m['floor_strike'])),m['ticker']) for m in data if m.get('status')=='active' and m.get('event_ticker')=='KXNFLTOTAL-26DEC06WASTEN' and m.get('floor_strike') is not None]); assert len(active)==19 and active[(len(active)-1)//2]==(Decimal('48.5'),x['chosen_market']['ticker'])
book=json.loads((p/x['book_receipt']['file']).read_text())['orderbook_fp']; prices={}
for side,opposite in [('under_NO','yes_dollars'),('over_YES','no_dollars')]:
 bid,depth=max((Decimal(a),Decimal(b)) for a,b in book[opposite] if Decimal(b)>0)
 ask=Decimal(1)-bid
 def f(v):return (Decimal('0.07')*v*(Decimal(1)-v)).quantize(Decimal('0.01'),rounding=ROUND_CEILING)
 prices[side]={'ask':str(ask),'depth':str(depth),'fee':str(f(ask)),'cost':str(ask+f(ask)),'stress_ask':str(ask+Decimal('.01')),'stress_fee':str(f(ask+Decimal('.01'))),'stress_cost':str(ask+Decimal('.01')+f(ask+Decimal('.01')))}
assert prices['under_NO']['ask']==prices['over_YES']['ask']=='0.5100'
assert prices['under_NO']['depth']=='1049.00' and prices['over_YES']['depth']=='2870.48'
commit=subprocess.check_output(['git','log','-1','--format=%cI','--',str(p/'PREREG.md')],text=True).strip()
assert datetime.fromisoformat(commit)<datetime.fromisoformat(r['created_utc'])
result={'ok':True,'receipt_hashes_verified':checks,'all_six_periods_recounted':True,'threshold_flips':0,'advanced_source_updates':sum(x['update_gap_hours']>0 for x in r['games']),'market_count':len(active),'sides':prices,'prereg_commit_time':commit,'first_capture_time':r['created_utc'],'limits':'Checks captured files, arithmetic and timing only; does not authenticate remote source publication, roof, quote persistence, execution or game settlement.'}
(p/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
