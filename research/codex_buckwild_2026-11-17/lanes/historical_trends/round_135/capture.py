from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.request import Request,urlopen
import json,hashlib,re
P=Path(__file__).resolve().parent
now=lambda:datetime.now(timezone.utc)
dt=lambda x:datetime.fromisoformat(x.replace('Z','+00:00'))
def get(url,name):
 r={'url':url,'request_utc':now().isoformat()}
 try:
  with urlopen(Request(url,headers={'User-Agent':'HistoricalTrendsResearch/1.0 (paper study)','Accept':'application/json'}),timeout=20) as resp: body=resp.read();r['http_status']=resp.status
  r.update(received_utc=now().isoformat(),file=name,sha256=hashlib.sha256(body).hexdigest());(P/name).write_bytes(body);return r,json.loads(body)
 except Exception as e:r.update(received_utc=now().isoformat(),error=str(e));return r,None
r={'prereg_commit':'3939fab99','created_utc':now().isoformat(),'economic_enrollment':False}
try:
 prior=json.loads((P.parent/'round_133'/'capture_results.json').read_text());ev=[x for x in prior['events'] if x.get('home')=='SEA' and x.get('away')=='DAL'];assert len(ev)==1
 r['prior_event']=ev[0];kick=dt(ev[0]['kickoff_utc']);rec,point=get('https://api.weather.gov/points/47.5952,-122.3316','seattle_point.json');r['point']=rec
 if not point or rec.get('http_status')!=200:raise ValueError('point unavailable')
 url=point['properties']['forecastHourly']
 if not url.startswith('https://api.weather.gov/'):raise ValueError('unexpected forecast host')
 rec,hourly=get(url,'seattle_hourly.json');r['hourly']=rec
 if not hourly or rec.get('http_status')!=200:raise ValueError('hourly unavailable')
 prop=hourly['properties'];r['generated_at']=prop.get('generatedAt');r['updated_at']=prop.get('updateTime');r['last_period_end']=prop['periods'][-1]['endTime'] if prop['periods'] else None
 periods=[x for x in prop['periods'] if dt(x['startTime'])<=kick<dt(x['endTime'])]
 if len(periods)!=1:raise ValueError('kickoff outside unique forecast horizon')
 if max(dt(rec['received_utc']),dt(prop['generatedAt']),dt(prop['updateTime']))>kick-timedelta(hours=3) or max(dt(prop['generatedAt']),dt(prop['updateTime']))>dt(rec['received_utc']):raise ValueError('forecast timing invalid')
 forecast=periods[0];m=re.fullmatch(r'(\d+(?:\.\d+)?)(?:\s+to\s+(\d+(?:\.\d+)?))? mph',forecast['windSpeed'])
 if not m:raise ValueError('unrecognized wind')
 r.update(status='forecast_only',period=forecast,wind_mph=(float(m[1])+float(m[2] or m[1]))/2)
except Exception as e:r.update(status='unavailable',reason=str(e))
(P/'capture_results.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
