from pathlib import Path
from datetime import datetime,timezone,timedelta
import json,hashlib,urllib.request,urllib.error,re,math,gzip
P=Path(__file__).resolve().parent
# Known fixed-roof indoor stadiums are deliberately absent; these are approximate open-air stadium coordinates.
VENUES={'ARI':None,'ATL':None,'BAL':'39.2780,-76.6227','BUF':'42.7738,-78.7867','CAR':'35.2258,-80.8528','CHI':'41.8623,-87.6167','CIN':'39.0954,-84.5160','CLE':'41.5061,-81.6995','DAL':None,'DEN':'39.7439,-105.0201','DET':None,'GB':'44.5013,-88.0622','HOU':None,'IND':None,'JAX':'30.3239,-81.6373','KC':'39.0489,-94.4839','LAC':None,'LAR':None,'LV':None,'MIA':'25.9580,-80.2389','MIN':None,'NE':'42.0909,-71.2643','NO':None,'NYG':'40.8135,-74.0745','NYJ':'40.8135,-74.0745','PHI':'39.9008,-75.1675','PIT':'40.4468,-80.0158','SEA':'47.5952,-122.3316','SF':'37.4030,-121.9694','TB':'27.9759,-82.5033','TEN':'36.1665,-86.7713','WSH':'38.9077,-76.8645'}
EXCLUDED={frozenset(x.split('-')) for x in ['JAX-CHI','WSH-TEN','SF-NYG','MIA-DEN','BUF-NE','HOU-PIT']}
def now():return datetime.now(timezone.utc)
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def get(url,name):
 start=now();request=urllib.request.Request(url,headers={'User-Agent':'HistoricalTrendsResearch/1.0 (paper research)','Accept':'application/json'})
 try:
  with urllib.request.urlopen(request,timeout=15) as response: body=response.read();status=response.status
 except urllib.error.HTTPError as e:body=e.read();status=e.code
 except Exception as e:return {'url':url,'request_utc':start.isoformat(),'received_utc':now().isoformat(),'error':str(e)},None
 received=now();(P/name).write_bytes(body);receipt={'url':url,'request_utc':start.isoformat(),'received_utc':received.isoformat(),'http_status':status,'file':name,'sha256':hashlib.sha256(body).hexdigest()}
 try: return receipt,json.loads(gzip.decompress(body) if body[:2]==b"\x1f\x8b" else body)
 except Exception:return receipt,None
out={'prereg_commit':'ed8e9360a','created_utc':now().isoformat(),'events':[],'n_inferential_tests':0,'economic_enrollment':False}
out['initial_schedule_failure']={'file':'schedule.json','http_status':400}
all_events=[];out['schedule_receipts']=[]
for day in ['20261205','20261206','20261207','20261208']:
 sr,s=get('https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates='+day+'&limit=100','schedule_'+day+'.json');out['schedule_receipts'].append(sr)
 if s and sr.get('http_status')==200: all_events.extend(s.get('events',[]))
if any(r.get('http_status')==200 for r in out['schedule_receipts']):
 for e in all_events:
  try:
   c=e['competitions'][0];teams={t['homeAway']:t['team']['abbreviation'] for t in c['competitors']};home=teams['home'];away=teams['away'];kickoff=dt(e['date']);state=e['status']['type']['state']
   row={'id':e['id'],'home':home,'away':away,'kickoff_utc':e['date'],'state':state,'neutral':c.get('neutralSite'),'indoor':c.get('venue',{}).get('indoor'),'venue_name':c.get('venue',{}).get('fullName')};out['events'].append(row)
   if state!='pre' or kickoff<=now()+timedelta(hours=3):row['status']='not_future_with_3h_lead';continue
   if frozenset([home,away]) in EXCLUDED:row['status']='previously_captured_excluded';continue
   if c.get('neutralSite') is not False or c.get('venue',{}).get('indoor') is not False:row['status']='neutral_or_venue_roof_uncertain';continue
   coord=VENUES.get(home)
   if not coord:row['status']='coordinate_or_open_roof_unavailable';continue
   row['coordinate']=coord
   pr,p=get('https://api.weather.gov/points/'+coord,e['id']+'_point.json');row['point_receipt']=pr
   if not p or pr.get('http_status')!=200:row['status']='point_unavailable';continue
   url=p.get('properties',{}).get('forecastHourly','')
   if not url.startswith('https://api.weather.gov/'):row['status']='invalid_hourly_url';continue
   hr,h=get(url,e['id']+'_hourly.json');row['hourly_receipt']=hr
   if not h or hr.get('http_status')!=200:row['status']='hourly_unavailable';continue
   prop=h['properties'];periods=[a for a in prop['periods'] if dt(a['startTime'])<=kickoff<dt(a['endTime'])];assert len(periods)==1
   w=periods[0]['windSpeed'];m=re.fullmatch(r'(\d+(?:\.\d+)?)(?:\s+to\s+(\d+(?:\.\d+)?))? mph',w);assert m
   speed=(float(m[1])+float(m[2] or m[1]))/2
   assert max(dt(prop['generatedAt']),dt(prop['updateTime']),dt(hr['received_utc']))<=kickoff-timedelta(hours=3)
   assert dt(prop['generatedAt'])<=dt(hr['received_utc']) and dt(prop['updateTime'])<=dt(hr['received_utc'])
   row.update(status='valid_high' if speed>=10 else 'valid_low',wind_raw=w,wind_mph=speed,generated_at=prop['generatedAt'],updated_at=prop['updateTime'],period_start=periods[0]['startTime'],period_end=periods[0]['endTime'])
   if speed<10:continue
   # Event spelling must be verified against exact team subtitles; ambiguous/absent metadata fails closed.
   code=away+home;event='KXNFLTOTAL-'+kickoff.strftime('%y%b%d').upper()+code
   mr,markets=get('https://api.elections.kalshi.com/trade-api/v2/markets?event_ticker='+event+'&limit=1000',e['id']+'_markets.json');row['markets_receipt']=mr
   if not markets or mr.get('http_status')!=200:row['book_status']='market_list_unavailable';continue
   choices=[]
   for mkt in markets.get('markets',[]):
    try:
     strike=float(mkt['floor_strike'])
     if mkt.get('status')=='active' and mkt.get('event_ticker')==event and math.isfinite(strike):choices.append((strike,mkt['ticker'],mkt))
    except (KeyError,ValueError,TypeError):pass
   choices.sort(key=lambda z:(z[0],z[1]));row['market_count']=len(choices)
   if not choices:row['book_status']='no_exact_event_markets';continue
   strike,ticker,mkt=choices[(len(choices)-1)//2];row['chosen_market']={'strike':strike,'ticker':ticker,'title':mkt.get('title'),'yes_sub_title':mkt.get('yes_sub_title'),'rules_primary':mkt.get('rules_primary'),'rules_secondary':mkt.get('rules_secondary')}
   br,book=get('https://api.elections.kalshi.com/trade-api/v2/markets/'+ticker+'/orderbook',e['id']+'_book.json');row['book_receipt']=br
   if not book or br.get('http_status')!=200 or dt(br['received_utc'])>kickoff-timedelta(hours=3):row['book_status']='book_unavailable_or_late';continue
   row['book_status']='captured_but_identity_and_terms_need_verification';row['orderbook']=book.get('orderbook_fp',book.get('orderbook'))
  except Exception as ex:
   if 'row' in locals():row['status']='error';row['error']=type(ex).__name__+': '+str(ex)
else:out['status']='schedule_unavailable'
(P/'capture_results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps({'events':len(out['events']),'statuses':{x:sum(1 for e in out['events'] if e.get('status')==x) for x in set(e.get('status','unknown') for e in out['events'])},'economic_enrollment':out['economic_enrollment']}))
