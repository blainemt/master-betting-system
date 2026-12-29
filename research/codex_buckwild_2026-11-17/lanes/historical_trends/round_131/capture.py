from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib,json,re,urllib.request,urllib.error,math
P=Path(__file__).resolve().parent
src=P.parent/'round_125/prospective_forecast_manifest.json'
old=json.loads(src.read_text())['games']
codes={'401873100':'JAXCHI','401873102':'WASTEN','401873095':'SFNYG','401873103':'MIADEN','401873105':'BUFNE','401873107':'HOUPIT'}
assert len(old)==6 and {x['event']['id'] for x in old}==set(codes)
def now(): return datetime.now(timezone.utc)
def ts(d): return d.isoformat()
def dt(s): return datetime.fromisoformat(s.replace('Z','+00:00'))
def get(url,name):
 start=now(); req=urllib.request.Request(url,headers={'User-Agent':'HistoricalTrendsResearch/1.0 (paper, contact research@example.org)','Accept':'application/json'})
 try:
  with urllib.request.urlopen(req, timeout=15) as resp: body=resp.read(); status=resp.status
 except urllib.error.HTTPError as e: body=e.read(); status=e.code
 except Exception as e: return {'url':url,'request_utc':ts(start),'received_utc':ts(now()),'error':type(e).__name__+': '+str(e)} ,None
 end=now(); (P/name).write_bytes(body)
 receipt={'url':url,'request_utc':ts(start),'received_utc':ts(end),'status':status,'file':name,'sha256':hashlib.sha256(body).hexdigest()}
 try: data=json.loads(body)
 except Exception: data=None
 return receipt,data
def fee(p): return math.ceil((.07*p*(1-p)-1e-12)*100)/100
out={'created_utc':ts(now()),'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'games':[],'tests_run':0,'economic_enrollment':False}
for x in old:
 e=x['event']; ident=e['id']; kickoff=dt(e['kickoff']); row={'id':ident,'name':e['name'],'kickoff':e['kickoff'],'coordinate':x['coordinate'],'first_mph':x['wind_mph'],'first_received_utc':x['hourly_receipt']['received_utc'],'first_updated_at':x['updated_at']}; out['games'].append(row)
 if e['indoor'] or e['neutral'] or e['status']!='pre': row['status']='original_schedule_ineligible'; continue
 pr,p=get('https://api.weather.gov/points/'+x['coordinate'],ident+'_point.json'); row['point_receipt']=pr
 if not p or pr.get('status')!=200: row['status']='point_unavailable'; continue
 url=p.get('properties',{}).get('forecastHourly')
 if not url or not url.startswith('https://api.weather.gov/'): row['status']='hourly_url_invalid'; continue
 hr,h=get(url,ident+'_hourly.json'); row['hourly_receipt']=hr
 if not h or hr.get('status')!=200: row['status']='hourly_unavailable'; continue
 try:
  prop=h['properties']; generated=dt(prop['generatedAt']); updated=dt(prop['updateTime']); received=dt(hr['received_utc'])
  periods=[q for q in prop['periods'] if dt(q['startTime'])<=kickoff<dt(q['endTime'])]
  assert len(periods)==1
  w=periods[0]['windSpeed']; match=re.fullmatch(r'(\d+(?:\.\d+)?)(?:\s+to\s+(\d+(?:\.\d+)?))? mph',w)
  assert match
  speed=(float(match[1])+float(match[2] or match[1]))/2
  row.update(generated_at=ts(generated),updated_at=ts(updated),period_start=periods[0]['startTime'],period_end=periods[0]['endTime'],wind_raw=w,wind_mph=speed,change_mph=speed-float(x['wind_mph']),threshold_flip=(speed>=10)!=(float(x['wind_mph'])>=10),elapsed_hours=(received-dt(row['first_received_utc'])).total_seconds()/3600,update_gap_hours=(updated-dt(x['updated_at'])).total_seconds()/3600)
  assert generated<=received and updated<=received and max(generated,updated,received)<=kickoff-timedelta(hours=3)
 except Exception as ex: row['status']='invalid_period_speed_or_timing'; row['detail']=type(ex).__name__+': '+str(ex); continue
 row['status']='valid_high' if speed>=10 else 'valid_low'
 if speed<10: continue
 event='KXNFLTOTAL-26DEC06'+codes[ident] # all six are December 6 local date
 lr,l=get('https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker='+event+'&limit=1000',ident+'_markets.json'); row['market_receipt']=lr
 if not l or lr.get('status')!=200: row['book_status']='market_list_unavailable'; continue
 markets=[]
 for m in l.get('markets',[]):
  if m.get('status')!='active' or m.get('event_ticker')!=event: continue
  try: strike=float(m['floor_strike'])
  except (KeyError,ValueError,TypeError): continue
  if not math.isfinite(strike): continue
  markets.append((strike,m['ticker'],m))
 markets.sort(key=lambda y:(y[0],y[1])); row['active_numeric_market_count']=len(markets)
 if not markets: row['book_status']='no_active_numeric_markets';continue
 chosen=markets[(len(markets)-1)//2]; m=chosen[2]; row['chosen_market']={'ticker':chosen[1],'strike':chosen[0],'rules_primary':m.get('rules_primary'),'rules_secondary':m.get('rules_secondary'),'title':m.get('title'),'yes_sub_title':m.get('yes_sub_title'),'floor_strike':m.get('floor_strike')}
 br,b=get('https://api.elections.kalshi.com/trade-api/v2/markets/'+chosen[1]+'/orderbook',ident+'_book.json');row['book_receipt']=br
 if not b or br.get('status')!=200 or dt(br['received_utc'])>kickoff-timedelta(hours=3): row['book_status']='book_unavailable_or_late'; continue
 row['book_status']='captured_terms_and_mapping_need_verification'
 row['orderbook']=b.get('orderbook_fp',b.get('orderbook'))
(P/'capture_results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2,allow_nan=False))
