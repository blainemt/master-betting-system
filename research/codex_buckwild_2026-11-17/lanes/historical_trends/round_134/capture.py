from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib,json,urllib.request,urllib.error,re,math
P=Path(__file__).resolve().parent
PRIOR=P.parent/'round_133'/'capture_results.json'
def now():return datetime.now(timezone.utc)
def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00'))
def get(url,name):
 t=now(); req=urllib.request.Request(url,headers={'User-Agent':'HistoricalTrendsResearch/1.0 (paper research)','Accept':'application/json'})
 try:
  with urllib.request.urlopen(req,timeout=20) as r: data=r.read();status=r.status
 except urllib.error.HTTPError as e:data=e.read();status=e.code
 except Exception as e:return {'url':url,'request_utc':t.isoformat(),'received_utc':now().isoformat(),'error':str(e)},None
 done=now();(P/name).write_bytes(data); receipt={'url':url,'request_utc':t.isoformat(),'received_utc':done.isoformat(),'status':status,'file':name,'sha256':hashlib.sha256(data).hexdigest()}
 try:return receipt,json.loads(data)
 except (ValueError,UnicodeError):return receipt,None
r={'prereg_commit':'96b476ed5','created_utc':now().isoformat(),'economic_enrollment':False}
try:
 prior=json.loads(PRIOR.read_text());matches=[e for e in prior['events'] if e.get('home')=='SEA' and e.get('away')=='DAL']
 if len(matches)!=1:raise ValueError('prior Seattle schedule identity not unique')
 ev=matches[0];r['previous_schedule_event']=ev;kick=dt(ev['kickoff_utc'])
 if ev.get('state')!='pre' or ev.get('neutral') is not False or ev.get('indoor') is not False or kick<=now()+timedelta(hours=3):raise ValueError('invalid status, venue or lead')
 receipt,point=get('https://api.weather.gov/points/47.5952,-122.3316','seattle_point.json');r['point']=receipt
 if not point or receipt.get('status')!=200:raise ValueError('point unavailable')
 url=point.get('properties',{}).get('forecastHourly','')
 if not url.startswith('https://api.weather.gov/'):raise ValueError('invalid forecast URL')
 receipt,hourly=get(url,'seattle_hourly.json');r['hourly']=receipt
 if not hourly or receipt.get('status')!=200:raise ValueError('hourly unavailable')
 prop=hourly['properties'];periods=[p for p in prop['periods'] if dt(p['startTime'])<=kick<dt(p['endTime'])]
 r['last_period_end']=prop['periods'][-1]['endTime'] if prop['periods'] else None
 if len(periods)!=1:raise ValueError('forecast horizon does not uniquely cover kickoff')
 forecast=periods[0];r['period']=forecast;raw=forecast['windSpeed'];m=re.fullmatch(r'(\d+(?:\.\d+)?)(?:\s+to\s+(\d+(?:\.\d+)?))? mph',raw)
 if not m:raise ValueError('wind units or range invalid')
 receipt_time=dt(receipt['received_utc']);gen=dt(prop['generatedAt']);update=dt(prop['updateTime'])
 if max(gen,update,receipt_time)>kick-timedelta(hours=3) or max(gen,update)>receipt_time:raise ValueError('invalid forecast timing')
 speed=(float(m[1])+float(m[2] or m[1]))/2;r.update(wind_mph=speed,generated_at=prop['generatedAt'],updated_at=prop['updateTime'],status='valid_high' if speed>=10 else 'valid_low')
 if speed>=10:
  event='KXNFLTOTAL-'+kick.strftime('%y%b%d').upper()+'DALSEA'
  mr,markets=get('https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker='+event+'&limit=1000','seattle_markets.json');r['markets_receipt']=mr
  if not markets or mr.get('status')!=200:raise ValueError('market list unavailable')
  choices=[]
  for x in markets.get('markets',[]):
   try:
    strike=float(x['floor_strike'])
    if x.get('status')=='active' and x.get('event_ticker')==event and math.isfinite(strike):choices.append((strike,x['ticker'],x))
   except (ValueError,TypeError,KeyError):pass
  choices.sort(key=lambda x:(x[0],x[1]));r['active_numeric_market_count']=len(choices)
  if not choices:raise ValueError('no active exact event numerical market')
  strike,ticker,mkt=choices[(len(choices)-1)//2];r['selected_market']=mkt
  br,book=get('https://api.elections.kalshi.com/trade-api/v2/markets/'+ticker+'/orderbook','seattle_book.json');r['book_receipt']=br
  if not book or br.get('status')!=200 or dt(br['received_utc'])>kick-timedelta(hours=3):raise ValueError('book unavailable or late')
  r['book_status']='captured; exact under terms, size, event and quote require independent verification before enrollment'
except Exception as e:r['status']='unavailable';r['reason']=type(e).__name__+': '+str(e)
(P/'capture_results.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n');print(json.dumps(r,indent=2,allow_nan=False))
