from pathlib import Path
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from urllib.parse import urlencode
from urllib.request import Request,urlopen
import csv,io,json,gzip,hashlib,random,math
P=Path(__file__).resolve().parent
now=lambda:datetime.now(timezone.utc).isoformat()
requests=[]; forecasts={}
for season in (2021,2022,2023,2024):
 for team,station in [('CLE','KCLE'),('DEN','KDEN')]:
  params={'station':station,'model':'NBS','sts':f'{season}-09-01T00:00Z','ets':f'{season+1}-02-15T00:00Z','format':'csv'}
  url='https://mesonet.agron.iastate.edu/cgi-bin/request/mos.py?'+urlencode(params);r={'season':season,'station':station,'url':url,'request_utc':now()}
  try:
   with urlopen(Request(url,headers={'User-Agent':'HistoricalTrendsResearch/1.0','Accept':'text/csv'}),timeout=45) as response:status=response.status;body=response.read(20000001)
   if len(body)>20000000:raise ValueError('response exceeds fixed 20MB cap')
   name=f'mos_{station}_{season}.csv.gz';(P/name).write_bytes(gzip.compress(body,mtime=0));r.update(status=status,received_utc=now(),bytes=len(body),sha256=hashlib.sha256(body).hexdigest(),file=name)
   parsed=[]
   for row in csv.DictReader(io.StringIO(body.decode('utf-8'))):
    try:
     rt=datetime.fromisoformat(row['runtime']).replace(tzinfo=timezone.utc);ft=datetime.fromisoformat(row['ftime']).replace(tzinfo=timezone.utc);w=float(row['wsp'])
     if math.isfinite(w) and w>=0:parsed.append((rt,ft,w))
    except (ValueError,TypeError,KeyError):continue
   forecasts[(season,team)]=parsed;r['valid_forecasts']=len(parsed)
  except Exception as e:r.update(error=str(e),received_utc=now());forecasts[(season,team)]=[]
  requests.append(r);print(json.dumps(r),flush=True)
(P/'mos_bulk_receipts.json').write_text(json.dumps(requests,indent=2)+'\n')
source=Path('research/historical_trends/raw/nflverse_games.csv');games=[];seen=set();counts={'matching_team_season_regular_home':0,'invalid_identity_or_price':0,'no_matching_forecast':0,'conflicting_tied_forecast':0,'low_wind':0,'high_wind':0}
with source.open(newline='') as f:
 header=next(csv.reader([next(f)]))
 # CSV starts with game_id, season; inspect the season before parsing any later fields.
 for line in f:
  prefix=line.split(',',2)
  if len(prefix)<3 or prefix[1] not in {'2021','2022','2023','2024'}:continue
  row=dict(zip(header,next(csv.reader([line]))))
  if row['home_team'] not in {'CLE','DEN'} or row['game_type']!='REG' or row['location']!='Home':continue
  counts['matching_team_season_regular_home']+=1
  try:
   gid=row['game_id'];score=float(row['home_score'])+float(row['away_score']);line_total=float(row['total_line']);under=float(row['under_odds']);over=float(row['over_odds']);
   if not gid or gid in seen or not all(map(math.isfinite,[score,line_total,under,over])) or line_total<=0 or abs(under)<100 or abs(over)<100:raise ValueError('invalid')
   seen.add(gid); kickoff=datetime.fromisoformat(row['gameday']+'T'+row['gametime']).replace(tzinfo=ZoneInfo('America/New_York')).astimezone(timezone.utc)
  except (KeyError,ValueError,TypeError):counts['invalid_identity_or_price']+=1;continue
  candidates=[(rt,ft,w) for rt,ft,w in forecasts[(int(row['season']),row['home_team'])] if rt<=kickoff-timedelta(hours=5) and abs((ft-kickoff).total_seconds())<=5400]
  if not candidates:counts['no_matching_forecast']+=1;continue
  latest=max(x[0] for x in candidates);candidates=[x for x in candidates if x[0]==latest];distance=min(abs((x[1]-kickoff).total_seconds()) for x in candidates);candidates=[x for x in candidates if abs((x[1]-kickoff).total_seconds())==distance];valid=min(x[1] for x in candidates);candidates=[x for x in candidates if x[1]==valid]
  if len({x[2] for x in candidates})>1:counts['conflicting_tied_forecast']+=1;continue
  wind=candidates[0][2]*1.150779448
  if wind<10:counts['low_wind']+=1;continue
  counts['high_wind']+=1
  imp=lambda a:100/(100+a) if a>0 else -a/(100-a)
  pu=imp(under)/(imp(under)+imp(over));y=1 if score<line_total else 0 if score>line_total else None
  profit=lambda odds:odds/100 if odds>0 else 100/-odds
  games.append({'game_id':gid,'season':int(row['season']),'home':row['home_team'],'kickoff_utc':kickoff.isoformat(),'runtime_utc':latest.isoformat(),'valid_utc':valid.isoformat(),'forecast_wind_mph':wind,'total':line_total,'score':score,'under_odds':under,'over_odds':over,'y':y,'p_under_fair':pu,'under_profit':0 if y is None else profit(under) if y==1 else -1,'over_profit':0 if y is None else profit(over) if y==0 else -1})
fields=['game_id','season','home','kickoff_utc','runtime_utc','valid_utc','forecast_wind_mph','total','score','under_odds','over_odds','y','p_under_fair','under_profit','over_profit']
with (P/'wind_games.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(games)
def summary(sub):
 non=[g for g in sub if g['y'] is not None];n=len(non);return {'games':len(sub),'nonpush':n,'pushes':len(sub)-n,'under_wins':sum(g['y']==1 for g in non),'under_hit_rate':sum(g['y'] for g in non)/n if n else None,'mean_fair_under':sum(g['p_under_fair'] for g in non)/n if n else None,'residual':sum(g['y']-g['p_under_fair'] for g in non)/n if n else None,'under_roi':sum(g['under_profit'] for g in sub)/len(sub) if sub else None,'over_roi':sum(g['over_profit'] for g in sub)/len(sub) if sub else None}
train=[g for g in games if g['season'] in (2021,2022)];val=[g for g in games if g['season'] in (2023,2024)];non=[g for g in val if g['y'] is not None];ci=None;p=1
if len(non)>=2:
 rng=random.Random(13402);res=[g['y']-g['p_under_fair'] for g in non];boot=sorted(sum(rng.choice(res) for _ in res)/len(res) for _ in range(10000));ci=[boot[249],boot[9749]];p=min(1,(2*min(sum(x<=0 for x in boot),sum(x>=0 for x in boot))+1)/(len(boot)+1))
result={'prereg_commit':'d2068fca7','counts':counts,'discovery':summary(train),'validation':summary(val),'validation_ci95':ci,'validation_p':p,'requests_ok':sum(r.get('status')==200 for r in requests),'requests_total':len(requests)}
(P/'wind_results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps(result,indent=2,allow_nan=False))
