from datetime import datetime, timezone, timedelta
from pathlib import Path
import hashlib, json, re, urllib.parse, urllib.request

P = Path(__file__).resolve().parent
kick = datetime.fromisoformat('2026-12-08T01:15:00+00:00')
now = lambda: datetime.now(timezone.utc)
def parse(t): return datetime.fromisoformat(t.replace('Z','+00:00')).astimezone(timezone.utc)
def get(url, filename):
    parts = urllib.parse.urlparse(url)
    if parts.scheme != 'https' or parts.hostname != 'api.weather.gov': raise ValueError('unapproved forecast host')
    start = now()
    req = urllib.request.Request(url, headers={'User-Agent':'historical-trends paper research (research@example.com)','Accept':'application/geo+json'})
    with urllib.request.urlopen(req,timeout=25) as response:
        final=urllib.parse.urlparse(response.geturl())
        if final.scheme!='https' or final.hostname!='api.weather.gov': raise ValueError('unexpected redirect')
        b=response.read(3000001); status=response.status
    end=now()
    if len(b)>3000000: raise ValueError('oversize response')
    (P/filename).open('xb').write(b)
    return json.loads(b), {'file':filename,'url':url,'start_utc':start.isoformat(),'received_utc':end.isoformat(),'status':status,'sha256':hashlib.sha256(b).hexdigest()}

out={'event_id':'401873108','kickoff_utc':kick.isoformat(),'repeated_game':True,'economic_enrollment':False,'status':'missing','created_utc':now().isoformat()}
try:
    point,prec=get('https://api.weather.gov/points/47.5952,-122.3316','nws_point.json');out['point_receipt']=prec
    hourly,hrec=get(point['properties']['forecastHourly'],'nws_hourly.json');out['hourly_receipt']=hrec
    prop=hourly['properties']; gen=parse(prop['generatedAt']); updated=parse(prop['updateTime']); rec=parse(hrec['received_utc'])
    out.update(generated_at=prop['generatedAt'],updated_at=prop['updateTime'],periods_available=len(prop.get('periods',[])))
    if max(gen,updated,rec)>kick-timedelta(hours=3) or max(gen,updated)>rec: raise ValueError('forecast timing invalid')
    periods=[v for v in prop['periods'] if parse(v['startTime']) <= kick < parse(v['endTime'])]
    if len(periods)!=1: raise ValueError('kickoff-covering hourly forecast unavailable or nonunique')
    period=periods[0];match=re.fullmatch(r'(\d+) mph',period['windSpeed'])
    if not match: raise ValueError('unparseable sustained wind speed')
    speed=int(match.group(1));out.update(wind_mph=speed,period_start=period['startTime'],period_end=period['endTime'],status='above_threshold' if speed>=10 else 'below_threshold')
except Exception as e:out['error']=type(e).__name__+': '+str(e)[:250]
out['finished_utc']=now().isoformat()
(P/'forecast_receipt.json').open('x').write(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
