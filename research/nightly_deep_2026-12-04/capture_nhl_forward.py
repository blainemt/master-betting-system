#!/usr/bin/env python3
"""Two-stage, no-order NHL regime paper capture; no scheduler and no live DB writes.

prepare SCHEDULE.json creates all model/line predictions before observing a quote.
attach FORECAST.json QUOTES.json freezes later, sized exact-side asks next to them.
See FORWARD_CAPTURE.md for required JSON and custody limitations.
"""
import argparse,collections,datetime as dt,gzip,hashlib,json,math,re,sys,subprocess,time
import requests
from pathlib import Path
from zoneinfo import ZoneInfo
from nhl_pbp_common import blank,game_extract
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;sys.path.insert(0,str(R))
from models.serve_cap import serve_p_or_none
UTC=dt.timezone.utc;PT=ZoneInfo('America/Los_Angeles')
def parse(s):
 d=dt.datetime.fromisoformat(s.replace('Z','+00:00'))
 if d.tzinfo is None:raise ValueError('timezone required')
 return d.astimezone(UTC)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return dt.datetime.now(UTC)
def team_codes(abbrev):
 return {abbrev, {'LAK':'LA','NJD':'NJ','SJS':'SJ','TBL':'TB'}.get(abbrev,abbrev)}
def dump_new(p,x):
 with p.open('x') as f:json.dump(x,f,indent=2,allow_nan=False);f.write('\n')
def prepare(path):
 freeze=O/'frozen_nhl_regime.json';f=json.loads(freeze.read_text());raw=path.read_bytes();s=json.loads(raw);current=now();start=parse(s['startTimeUTC']);observed=parse(s['observed_at_utc']);target_day=start.astimezone(PT).date();assert s['gameType']==2 and observed<=current<start and parse(f['freeze_created_utc'])<=current
 rel=str(freeze.relative_to(R));committed=subprocess.check_output(['git','show','HEAD:'+rel],cwd=R);assert committed==freeze.read_bytes(), 'frozen coefficients must first be committed';freeze_time=subprocess.check_output(['git','log','-1','--format=%cI','--',rel],cwd=R,text=True).strip();assert freeze_time and parse(freeze_time)<=current
 assert (current-observed).total_seconds()<=6*3600, 'schedule receipt older than six hours'
 hid=int(s['homeTeam']['id']);aid=int(s['awayTeam']['id']);assert hid!=aid
 cutoff=(target_day-dt.timedelta(days=1)).isoformat();games=[];manifest=[]
 for p in sorted((O/'nhl_pbp_cache').glob('*.json.gz')):
  if dt.datetime.fromtimestamp(p.stat().st_mtime,UTC)>current:raise ValueError('future PBP cache mtime')
  g=game_extract(p,cutoff=cutoff)
  if not g:continue
  if parse(g['start'])>=current:raise ValueError('prior game is not earlier than forecast')
  games.append(g);manifest.append({'file':p.name,'sha256':sha(p),'mtime_utc':dt.datetime.fromtimestamp(p.stat().st_mtime,UTC).isoformat(),'game_date_pt':g['date']})
 hist=collections.defaultdict(blank);league=blank()
 for g in games:
  for tid,z in g['stats'].items():
   z['games']=1
   for k,v in z.items():hist[tid][k]+=v;league[k]+=v
 if hist[hid]['games']<10 or hist[aid]['games']<10 or not all(league[k]>0 for k in ('pulls','two_opp','own_secs','opp_secs')):raise ValueError('insufficient prior-only feature history')
 lt=league['pull_time']/league['pulls'];lr=league['two_pull']/league['two_opp'];la=league['against']/(league['own_secs']/60);lf=league['en_scored']/(league['opp_secs']/60)
 def par(q):return ((q['pull_time']+20*lt)/(q['pulls']+20),(q['two_pull']+20*lr)/(q['two_opp']+20),(q['against']+20*la)/(q['own_secs']/60+20),(q['en_scored']+20*lf)/(q['opp_secs']/60+20))
 def vec(t,o):
  a,b,c,_=par(hist[t]);oppf=par(hist[o])[3];return [a,b,c,oppf,a*oppf]
 hv=vec(hid,aid);av=vec(aid,hid);pred={}
 for market in ('spread','total'):
  m=f['models'][market];coef=m['coefficients'];intercept=coef['intercept']['coefficient'];mean=m['scaler_mean'];sd=m['scaler_sd'];features=['strike','pull_time','pull_two','own_EN_against','opp_EN_for','pull_time_x_opp_EN_for']
  for side in (('home','away') if market=='spread' else ('over',)):
   v=[hv[i]+av[i] if market=='total' else (hv[i]-av[i])*(1 if side=='home' else -1) for i in range(5)]
   lines=(1.5,2.5) if market=='spread' else tuple(i+.5 for i in range(1,11))
   for line in lines:
    x=[line,*v];z=intercept+sum(coef[k]['coefficient']*((x[i]-mean[i])/sd[i]) for i,k in enumerate(features))
    if market=='spread':z+=coef['selected_home']['coefficient']*int(side=='home')
    rawp=1/(1+math.exp(-z));served=serve_p_or_none(rawp);pred[f'{market}|{side}|{line}']={'raw_p':rawp,'served_p':served}
 out={'generated_utc':now().isoformat(),'game_id':str(s['id']),'game_start_utc':start.isoformat(),'game_date_pt':target_day.isoformat(),'home':s['homeTeam'],'away':s['awayTeam'],'schedule_receipt_sha256':hashlib.sha256(raw).hexdigest(),'schedule_observed_at':observed.isoformat(),'freeze_sha256':sha(freeze),'home_vector':hv,'away_vector':av,'prior_games':len(games),'home_prior_games':hist[hid]['games'],'away_prior_games':hist[aid]['games'],'pbp_manifest':manifest,'predictions':pred,'custody_note':'Files are hashed before forecast; local file mtime and provided schedule timestamp do not independently authenticate source receipt or completeness. Validate custody before a promotion.'}
 if now()>=start:raise ValueError('forecast computation finished after game start')
 out['freeze_commit_time']=freeze_time
 p=O/f'forecast_{s["id"]}.json';dump_new(p,out);print(p)
def attach(forecast_path,quote_path):
 forecast=json.loads(forecast_path.read_text());quotes=json.loads(quote_path.read_text());current=now();forecast_time=parse(forecast['generated_utc']);start=parse(forecast['game_start_utc']);assert forecast_time<current<start
 if dt.datetime.fromtimestamp(quote_path.stat().st_mtime,UTC)<forecast_time:raise ValueError('quote file predates forecast')
 event_date=start.astimezone(PT).strftime('%y%b%d').upper();away=team_codes(forecast['away']['abbrev']);home=team_codes(forecast['home']['abbrev']);events={event_date+a+h for a in away for h in home};records=[]
 for q in quotes:
  obs=parse(q['observed_at_utc']);ask=q['ask'];bid=q['bid'];size=q['ask_size'];market=q['market'];side=q['selection'];line=float(q['line']);ticker=q['ticker'];parts=ticker.split('-')
  if not forecast_time<obs<=current<start or q.get('side')!='yes' or not isinstance(ask,(int,float)) or not 0<ask<1 or not isinstance(bid,(int,float)) or not 0<bid<=ask or not isinstance(size,(int,float)) or size<1:raise ValueError('invalid timestamp, YES ask or size')
  if len(parts)!=3 or parts[1] not in events or parts[0]!=('KXNHLSPREAD' if market=='spread' else 'KXNHLTOTAL' if market=='total' else ''):raise ValueError('ticker/event identity mismatch')
  suffix=parts[-1]
  if market=='total':expected=str(int(line+.5))
  else:
   teams=team_codes(forecast[side]['abbrev']) if side in ('home','away') else set()
   expected={team+str(int(line+.5)) for team in teams}
  if suffix not in ({expected} if isinstance(expected,str) else expected):raise ValueError('ticker/selection/line mismatch')
  key=f'{market}|{side}|{line}'
  if key not in forecast['predictions']:raise ValueError('line not forecast')
  records.append({'quote':q,'forecast':forecast['predictions'][key]})
 out={'captured_utc':now().isoformat(),'game_id':forecast['game_id'],'forecast_sha256':sha(forecast_path),'quote_file_sha256':sha(quote_path),'records':records,'note':'Prediction created before provided quote timestamp; local provenance, exact market rules and native settlement still require independent audit. No order was made.'}
 stamp=now().strftime('%Y%m%dT%H%M%S%fZ');p=O/f'capture_{forecast["game_id"]}_{stamp}.json';dump_new(p,out);print(p)
def fetch_quotes(forecast_path,ticker_path):
 forecast=json.loads(forecast_path.read_text());start=parse(forecast['game_start_utc']);forecast_time=parse(forecast['generated_utc']);assert forecast_time<now()<start
 tickers=[x.strip() for x in ticker_path.read_text().splitlines() if x.strip()];session=requests.Session();session.headers['User-Agent']='MasterBettingResearch/1.0 (noncommercial paper research; no orders)';rows=[];rejected=[]
 for ticker in dict.fromkeys(tickers):
  try:
   response=session.get('https://api.elections.kalshi.com/trade-api/v2/markets/'+ticker,timeout=20);observed=now()
   if response.status_code in (403,429):rejected.append({'ticker':ticker,'http':response.status_code,'stop':True});break
   response.raise_for_status();m=response.json()['market'];parts=ticker.split('-');line=float(m['floor_strike']);suffix=parts[-1];series=parts[0];team_suffix=re.sub(r'\d+$','',suffix);selection='over' if series=='KXNHLTOTAL' else ('home' if team_suffix in team_codes(forecast['home']['abbrev']) else 'away' if team_suffix in team_codes(forecast['away']['abbrev']) else None);market='total' if series=='KXNHLTOTAL' else 'spread' if series=='KXNHLSPREAD' else None
   subtitle=str(m.get('yes_sub_title') or '').lower();rules=str(m.get('rules_primary') or '').lower()
   if m.get('ticker')!=ticker or m.get('status') not in ('active','open') or market is None or selection is None or (market=='spread' and not ('wins by over' in subtitle and 'wins by' in rules)) or (market=='total' and not ('over ' in subtitle and ('over ' in rules or 'more than ' in rules))):raise ValueError('inactive or unverified native market rules')
   ask=float(m['yes_ask_dollars']);size=float(m['yes_ask_size_fp']);bid=float(m['yes_bid_dollars']);
   if not 0<ask<1 or not 0<bid<=ask or size<1 or observed>=start:raise ValueError('invalid, empty or post-tip quote')
   rows.append({'ticker':ticker,'market':market,'selection':selection,'line':line,'side':'yes','ask':ask,'bid':bid,'ask_size':size,'observed_at_utc':observed.isoformat(),'source':'public Kalshi market GET','native_market':m})
  except (ValueError,KeyError,IndexError,TypeError,requests.RequestException) as exc:rejected.append({'ticker':ticker,'error':type(exc).__name__})
  time.sleep(.65)
 if not rows:raise ValueError('no eligible sized pre-tip quotes: '+json.dumps(rejected))
 stamp=now().strftime('%Y%m%dT%H%M%S%fZ');path=O/f'quotes_forward_{forecast["game_id"]}_{stamp}.json';dump_new(path,rows);reject_path=O/f'quote_rejections_{forecast["game_id"]}_{stamp}.json';dump_new(reject_path,rejected);attach(forecast_path,path)
if __name__=='__main__':
 ap=argparse.ArgumentParser();sp=ap.add_subparsers(dest='cmd',required=True);p=sp.add_parser('prepare');p.add_argument('schedule',type=Path);p=sp.add_parser('attach');p.add_argument('forecast',type=Path);p.add_argument('quotes',type=Path);p=sp.add_parser('fetch');p.add_argument('forecast',type=Path);p.add_argument('tickers',type=Path);args=ap.parse_args()
 if args.cmd=='prepare':prepare(args.schedule)
 elif args.cmd=='attach':attach(args.forecast,args.quotes)
 else:fetch_quotes(args.forecast,args.tickers)

