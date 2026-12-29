#!/usr/bin/env python3
"""GET-only NWS horizon check; no game outcome or trade request."""
import datetime as dt,hashlib,json,urllib.request
from pathlib import Path
P=Path(__file__).resolve().parent
now=lambda:dt.datetime.now(dt.timezone.utc)
def get(url,name):
    rec={'url':url,'request_utc':now().isoformat()}
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'historical-trends-paper/1.0','Accept':'application/json'},method='GET'),timeout=20) as response:
            raw=response.read(4*1024*1024+1);rec['status']=response.status
        if len(raw)>4*1024*1024:raise ValueError('response too large')
        (P/name).write_bytes(raw);rec.update(file=name,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
        return rec,json.loads(raw)
    except Exception as e:rec['error']=f'{type(e).__name__}: {str(e)[:160]}';return rec,None
    finally:rec['received_utc']=now().isoformat()
r={'created_utc':now().isoformat(),'prospective_only':True,'economic_enrollment':False,'kickoff_source':'round_133 prior schedule; NOT freshly reverified'}
try:
    previous=json.loads((P.parent/'round_133'/'capture_results.json').read_text())
    match=[x for x in previous['events'] if x.get('home')=='SEA' and x.get('away')=='DAL'];assert len(match)==1
    kickoff=dt.datetime.fromisoformat(match[0]['kickoff_utc'].replace('Z','+00:00'));r['kickoff_utc']=kickoff.isoformat()
    r['point'],point=get('https://api.weather.gov/points/47.5952,-122.3316','nws_point.json')
    if not point:raise ValueError('NWS point unavailable')
    url=point['properties']['forecastHourly']
    if not url.startswith('https://api.weather.gov/'):raise ValueError('unexpected NWS host')
    r['hourly'],hourly=get(url,'nws_hourly.json')
    if not hourly:raise ValueError('NWS hourly unavailable')
    props=hourly['properties'];periods=props['periods'];r['generated_at']=props.get('generatedAt');r['last_period_end']=periods[-1]['endTime'] if periods else None
    matches=[x for x in periods if dt.datetime.fromisoformat(x['startTime'])<=kickoff<dt.datetime.fromisoformat(x['endTime'])]
    if len(matches)!=1:raise ValueError('kickoff outside unique forecast horizon')
    r['status']='forecast_only_pending_fresh_schedule_venue_price_and_timing';r['period']=matches[0]
except Exception as e:r.update(status='unavailable',reason=str(e))
(P/'wind_check.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:r.get(k) for k in ('status','reason','kickoff_utc','last_period_end','economic_enrollment')}))
