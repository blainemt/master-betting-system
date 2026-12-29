"""Public forecast-only chronology audit, not an economic test."""
import hashlib,json,re,urllib.request
from datetime import datetime,timezone,timedelta
from pathlib import Path
P=Path(__file__).resolve().parent

def dt(s):
    d=datetime.fromisoformat(s.replace('Z','+00:00'))
    if d.tzinfo is None or d.utcoffset() is None: raise ValueError('naive')
    return d.astimezone(timezone.utc)

def validate(kickoff,receipt,generated,updated,periods):
    try:
        k,r,g,u=map(dt,(kickoff,receipt,generated,updated))
        if not (u<=r and g<=r and r<=k-timedelta(hours=3) and u<=k-timedelta(hours=3) and g<=k-timedelta(hours=3)): return {'valid':False,'reason':'timing'}
        cover=[]
        for p in periods:
            s,e=dt(p['startTime']),dt(p['endTime'])
            if e<=s: return {'valid':False,'reason':'period_order'}
            if s<=k<e: cover.append(p)
        if len(cover)!=1: return {'valid':False,'reason':'coverage','count':len(cover)}
        wind=cover[0].get('windSpeed')
        if not isinstance(wind,str): return {'valid':False,'reason':'wind_missing'}
        m=re.fullmatch(r'\s*(\d+)(?:\s+to\s+(\d+))?\s+mph\s*',wind,re.I)
        if not m: return {'valid':False,'reason':'wind_format'}
        lo=int(m.group(1));hi=int(m.group(2) or lo)
        if lo>hi: return {'valid':False,'reason':'wind_range_order'}
        if lo<10<=hi: return {'valid':False,'reason':'wind_threshold_ambiguous','wind':wind}
        return {'valid':True,'wind':wind,'forecast_at_least_10_mph':lo>=10,'start':cover[0]['startTime'],'end':cover[0]['endTime']}
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError): return {'valid':False,'reason':'malformed'}

def now(): return datetime.now(timezone.utc).isoformat()
def get(url,name):
    rec={'url':url,'requested_utc':now()}
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'HistoricalTrendsResearch/1.0 (paper-only audit)','Accept':'application/json'})
        with urllib.request.urlopen(req,timeout=20) as response: raw=response.read();rec['status']=response.status
        rec['received_utc']=now();(P/name).write_bytes(raw);rec.update(file=name,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw));return rec,json.loads(raw)
    except Exception as exc:
        rec.update(received_utc=now(),error=type(exc).__name__);return rec,None

def main():
    out={'prereg_commit':'af25451df','economic_enrollment':False,'outcome_tests':0,'venue_evidence_url':'https://www.lumenfield.com/venue-info/stadium-history-facts','venue_note':'Official facts identify roof protection for 70% of seats, not exposure of playing field or atmospheric representativeness.'}
    sr,s=get('https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=20261207&limit=100','schedule.json');out['schedule_receipt']=sr
    if not s: out['status']='schedule_unavailable'
    else:
        matches=[]
        for event in s.get('events',[]):
            c=event['competitions'][0];teams={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}
            if teams=={'away':'DAL','home':'SEA'}: matches.append({'id':event['id'],'kickoff':event['date'],'state':event['status']['type']['state'],'neutral':c.get('neutralSite'),'venue':c.get('venue',{}).get('fullName'),'indoor':c.get('venue',{}).get('indoor')})
        out['schedule_matches']=matches
        if len(matches)!=1 or matches[0]['state']!='pre' or matches[0]['neutral'] is not False or matches[0]['venue']!='Lumen Field' or matches[0]['indoor'] is not False: out['status']='schedule_identity_or_venue_uncertain'
        else:
            pr,p=get('https://api.weather.gov/points/47.5952,-122.3316','point.json');out['point_receipt']=pr
            if not p: out['status']='point_unavailable'
            else:
                url=p.get('properties',{}).get('forecastHourly','')
                if not url.startswith('https://api.weather.gov/'): out['status']='unsafe_or_missing_forecast_url'
                else:
                    hr,h=get(url,'hourly.json');out['hourly_receipt']=hr
                    if not h: out['status']='hourly_unavailable'
                    else:
                        prop=h['properties'];periods=prop['periods'];out['generated_at']=prop.get('generatedAt');out['updated_at']=prop.get('updateTime');out['last_period_end']=periods[-1]['endTime'] if periods else None
                        out['validation']=validate(matches[0]['kickoff'],hr['received_utc'],prop.get('generatedAt'),prop.get('updateTime'),periods)
                        out['status']='forecast_check_only' if out['validation']['valid'] else 'forecast_not_eligible'
    (P/'weather_receipt.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
