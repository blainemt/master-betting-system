from datetime import datetime, timezone, timedelta
from pathlib import Path
import hashlib, json, urllib.request, urllib.error
P=Path(__file__).resolve().parent
now=lambda: datetime.now(timezone.utc)
dt=lambda s: datetime.fromisoformat(s.replace('Z','+00:00'))
def get(url,name):
    t=now(); req=urllib.request.Request(url,headers={'User-Agent':'HistoricalTrendsResearch/1.0 (paper only)','Accept':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=20) as r: data=r.read(); status=r.status
        end=now(); (P/name).write_bytes(data)
        return {'url':url,'requested_utc':t.isoformat(),'received_utc':end.isoformat(),'status':status,'file':name,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)},json.loads(data)
    except Exception as e:
        return {'url':url,'requested_utc':t.isoformat(),'received_utc':now().isoformat(),'error':type(e).__name__},None
out={'prereg_commit':'77826039d','economic_enrollment':False,'new_tests_run':0,'limitations':['forecast only; no contract or price protocol committed','no previous or current game outcomes inspected']}
sr,s=get('https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=20261207&limit=100','schedule_dec07.json');out['schedule_receipt']=sr
if s:
    matches=[]
    for e in s.get('events',[]):
        c=e['competitions'][0]
        sides={v['homeAway']:v['team']['abbreviation'] for v in c['competitors']}
        if sides=={'away':'DAL','home':'SEA'}:
            matches.append({'id':e['id'],'kickoff':e['date'],'state':e['status']['type']['state'],'neutral':c.get('neutralSite'),'venue':c.get('venue',{}).get('fullName'),'indoor':c.get('venue',{}).get('indoor')})
    out['matches']=matches
    if len(matches)==1 and matches[0]['state']=='pre' and matches[0]['neutral'] is False and matches[0]['indoor'] is False and dt(matches[0]['kickoff'])>now()+timedelta(hours=3):
        kick=dt(matches[0]['kickoff'])
        pr,p=get('https://api.weather.gov/points/47.5952,-122.3316','nws_point.json');out['point_receipt']=pr
        if p:
            url=p.get('properties',{}).get('forecastHourly','')
            if url.startswith('https://api.weather.gov/'):
                hr,h=get(url,'nws_hourly.json');out['hourly_receipt']=hr
                if h:
                    prop=h['properties']; periods=prop['periods']; selected=[x for x in periods if dt(x['startTime'])<=kick<dt(x['endTime'])]
                    out['forecast_generated_at']=prop.get('generatedAt');out['forecast_updated_at']=prop.get('updateTime');out['last_period_end']=periods[-1]['endTime'] if periods else None
                    out['periods_covering_kickoff']=len(selected)
                    if len(selected)==1:
                        a=selected[0];out['forecast']={k:a.get(k) for k in ('startTime','endTime','windSpeed','windDirection')}
                        out['timing_valid']=all(dt(x)<=kick-timedelta(hours=3) for x in (prop['generatedAt'],prop['updateTime'],hr['received_utc'])) and all(dt(x)<=dt(hr['received_utc']) for x in (prop['generatedAt'],prop['updateTime']))
                        out['status']='covered_forecast_only' if out['timing_valid'] else 'invalid_forecast_timing'
                    else:out['status']='no_unique_covering_forecast'
    else:out['status']='schedule_identity_or_venue_uncertain'
else:out['status']='schedule_unavailable'
(P/'weather_check.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out,indent=2))
