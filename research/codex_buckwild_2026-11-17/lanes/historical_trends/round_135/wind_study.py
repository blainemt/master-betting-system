from pathlib import Path
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from concurrent.futures import ThreadPoolExecutor
import csv,io,json,gzip,hashlib,random,math
P=Path(__file__).resolve().parent
ST={'BUF':'KBUF','CHI':'KMDW','CIN':'KCVG','GB':'KGRB','KC':'KMCI','NE':'KBOS','PHI':'KPHL','PIT':'KPIT'}
now=lambda:datetime.now(timezone.utc).isoformat()
def fetch(pair):
 season,team=pair;station=ST[team];params={'station':station,'model':'NBS','sts':f'{season}-09-01T00:00Z','ets':f'{season+1}-02-15T00:00Z','format':'csv'}
 url='https://mesonet.agron.iastate.edu/cgi-bin/request/mos.py?'+urlencode(params);r={'season':season,'team':team,'station':station,'url':url,'request_utc':now()}; rows=[]
 try:
  with urlopen(Request(url,headers={'User-Agent':'HistoricalTrendsResearch/1.0','Accept':'text/csv'}),timeout=60) as response: status=response.status;body=response.read(20000001)
  if len(body)>20000000:raise ValueError('20 MB response limit')
  name=f'mos_{station}_{season}.csv.gz';(P/name).write_bytes(gzip.compress(body,mtime=0));r.update(status=status,received_utc=now(),bytes=len(body),sha256=hashlib.sha256(body).hexdigest(),file=name)
  for row in csv.DictReader(io.StringIO(body.decode())):
   try:
    rt=datetime.fromisoformat(row['runtime']).replace(tzinfo=timezone.utc);ft=datetime.fromisoformat(row['ftime']).replace(tzinfo=timezone.utc);w=float(row['wsp'])
    if math.isfinite(w) and w>=0:rows.append((rt,ft,w))
   except (ValueError,TypeError,KeyError):pass
  r['valid_forecasts']=len(rows)
 except Exception as e:r.update(error=str(e),received_utc=now())
 print(json.dumps({'season':season,'team':team,'status':r.get('status'),'error':r.get('error')}),flush=True)
 return pair,r,rows
pairs=[(s,t) for s in (2021,2022,2023,2024) for t in ST]
with ThreadPoolExecutor(max_workers=2) as ex: entries=list(ex.map(fetch,pairs))
receipts=[x[1] for x in entries]; forecasts={p:r for p,_,r in entries};(P/'receipts.json').write_text(json.dumps(receipts,indent=2)+'\n')
source=Path('research/historical_trends/raw/nflverse_games.csv');games=[];seen=set();counts={'matched':0,'invalid':0,'no_forecast':0,'conflict':0,'low_wind':0,'high_wind':0}
with source.open(newline='') as f:
 header=next(csv.reader([next(f)]))
 for raw in f:
  prefix=raw.split(',',2)
  if len(prefix)<3 or prefix[1] not in {'2021','2022','2023','2024'}:continue
  row=dict(zip(header,next(csv.reader([raw]))))
  if row['home_team'] not in ST or row['game_type']!='REG' or row['location']!='Home':continue
  counts['matched']+=1
  try:
   gid=row['game_id'];h=float(row['home_score']);a=float(row['away_score']);line=float(row['total_line']);u=float(row['under_odds']);o=float(row['over_odds'])
   if not gid or gid in seen or not all(map(math.isfinite,[h,a,line,u,o])) or h==a or line<=0 or abs(u)<100 or abs(o)<100:raise ValueError('invalid')
   seen.add(gid);ko=datetime.fromisoformat(row['gameday']+'T'+row['gametime']).replace(tzinfo=ZoneInfo('America/New_York')).astimezone(timezone.utc)
  except (KeyError,ValueError,TypeError):counts['invalid']+=1;continue
  opts=[v for v in forecasts[(int(row['season']),row['home_team'])] if v[0]<=ko-timedelta(hours=5) and abs((v[1]-ko).total_seconds())<=5400]
  if not opts:counts['no_forecast']+=1;continue
  latest=max(v[0] for v in opts);opts=[v for v in opts if v[0]==latest];d=min(abs((v[1]-ko).total_seconds()) for v in opts);opts=[v for v in opts if abs((v[1]-ko).total_seconds())==d];valid=min(v[1] for v in opts);opts=[v for v in opts if v[1]==valid]
  if len({v[2] for v in opts})>1:counts['conflict']+=1;continue
  wind=opts[0][2]*1.150779448
  if wind<10:counts['low_wind']+=1;continue
  counts['high_wind']+=1;imp=lambda x:100/(100+x) if x>0 else -x/(100-x);profit=lambda x:x/100 if x>0 else 100/-x
  y=1 if h+a<line else 0 if h+a>line else None
  games.append({'game_id':gid,'date':row['gameday'],'season':int(row['season']),'home':row['home_team'],'kickoff_utc':ko.isoformat(),'runtime_utc':latest.isoformat(),'valid_utc':valid.isoformat(),'forecast_wind_mph':wind,'total':line,'score':h+a,'under_odds':u,'over_odds':o,'y':y,'p_under_fair':imp(u)/(imp(u)+imp(o)),'under_profit':0 if y is None else profit(u) if y==1 else -1,'over_profit':0 if y is None else profit(o) if y==0 else -1})
with (P/'wind_games.csv').open('w',newline='') as f:
 fields=['game_id','date','season','home','kickoff_utc','runtime_utc','valid_utc','forecast_wind_mph','total','score','under_odds','over_odds','y','p_under_fair','under_profit','over_profit'];w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(games)
def summary(g):
 n=[x for x in g if x['y'] is not None];return {'games':len(g),'nonpush':len(n),'pushes':len(g)-len(n),'under_wins':sum(x['y'] for x in n),'hit':sum(x['y'] for x in n)/len(n) if n else None,'fair':sum(x['p_under_fair'] for x in n)/len(n) if n else None,'residual':sum(x['y']-x['p_under_fair'] for x in n)/len(n) if n else None,'under_roi':sum(x['under_profit'] for x in g)/len(g) if g else None,'over_roi':sum(x['over_profit'] for x in g)/len(g) if g else None,'dates':len(set(x['date'] for x in g))}
def boots(g,field,seed):
 groups={}
 for x in g:groups.setdefault(x['date'],[]).append(x[field] if field!='residual' else x['y']-x['p_under_fair'])
 dates=list(sorted(groups));rng=random.Random(seed);out=[]
 for _ in range(10000):
  selected=[rng.choice(dates) for _ in dates];total=sum(sum(groups[d]) for d in selected);n=sum(len(groups[d]) for d in selected);out.append(total/n)
 out.sort();return out
v=[x for x in games if x['season'] in (2023,2024)];n=[x for x in v if x['y'] is not None];p=1;ci=None;roi={}
if len(n)>=2 and len(set(x['date'] for x in n))>=2:
 b=boots(n,'residual',13501);ci=[b[249],b[9749]];p=min(1,(2*min(sum(x<=0 for x in b),sum(x>=0 for x in b))+1)/10001)
if len(set(x['date'] for x in v))>=2:
 for k in ('under_profit','over_profit'):
  b=boots(v,k,13502);roi[k]=[b[249],b[9749]]
result={'prereg_commit':'3939fab99','requests_ok':sum(x.get('status')==200 for x in receipts),'requests_total':len(receipts),'counts':counts,'discovery':summary([x for x in games if x['season'] in (2021,2022)]),'validation':summary(v),'validation_residual_ci95':ci,'validation_p_two_sided':p,'BH_q':p,'BY_q':p,'validation_roi_ci95':roi}
(P/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps(result,indent=2),flush=True)
