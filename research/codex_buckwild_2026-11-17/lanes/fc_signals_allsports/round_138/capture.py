#!/usr/bin/env python3
"""One GET-only CBB rest/total price snapshot. Never parse game scores."""
import collections, datetime as dt, hashlib, importlib.util, json, math, re, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
import pyarrow.dataset as ds
P=Path(__file__).resolve().parent
ROOT=P.parents[4]
# Import identity functions only; module has no network or file side effects.
spec=importlib.util.spec_from_file_location('selector',P.parents[2]/'round_223'/'selector.py')
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
ET=ZoneInfo('America/New_York'); TARGET=dt.date(2026,12,1)
BASE='https://api.elections.kalshi.com/trade-api/v2/'
def now():return dt.datetime.now(dt.timezone.utc)
def iso(x):return x.isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def get(url):
 start=now(); out={'url':url,'start_utc':iso(start),'monotonic_start_ns':time.monotonic_ns()}
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'},method='GET')
  with urllib.request.urlopen(req,timeout=20) as r:
   out['http_status']=r.status; data=r.read(16*1024*1024+1)
  if len(data)>16*1024*1024:raise ValueError('response too large')
  out['sha256']=sha(data);out['bytes']=len(data);body=json.loads(data)
 except Exception as e:out['error']=f'{type(e).__name__}: {str(e)[:160]}';body=None
 out['end_utc']=iso(now());out['monotonic_end_ns']=time.monotonic_ns();receipts.append(out)
 return body,out

def fetch_series(series):
 result=[];cursor='';seen=set()
 for _ in range(20):
  args={'series_ticker':series,'status':'open','with_nested_markets':'true','limit':200}
  if cursor:args['cursor']=cursor
  body,_=get(BASE+'events?'+urllib.parse.urlencode(args))
  if body is None or not isinstance(body.get('events'),list):raise ValueError('incomplete '+series)
  prefix=series+'-'+TARGET.strftime('%y%b%d').upper()
  result.extend(e for e in body['events'] if e.get('event_ticker','').startswith(prefix))
  cursor=body.get('cursor') or ''
  if not cursor:return result
  if cursor in seen:raise ValueError('cursor loop')
  seen.add(cursor)
 raise ValueError('pagination limit')
def shift(p,x):return 1/(1+math.exp(-(math.log(p/(1-p))+x)))
def listing_quote(m):
 try:
  def price(k):return float(m[k+'_dollars']) if m.get(k+'_dollars') is not None else float(m[k])/100
  y,n,b=price('yes_ask'),price('no_ask'),price('yes_bid')
  if not(all(math.isfinite(x) for x in (y,n,b)) and 0<b<=y<1 and 0<n<1 and y+n>=1-1e-9):return None
  return y,n,b
 except (KeyError,TypeError,ValueError):return None

def book_side(book,side):
 levels=book.get(side+'_dollars') or []
 parsed=[]
 for level in levels:
  if len(level)!=2:raise ValueError('bad level')
  p,sz=map(float,level)
  if math.isfinite(p) and math.isfinite(sz) and 0<p<1 and sz>=1:parsed.append((p,sz))
 if not parsed:raise ValueError('no whole-contract depth '+side)
 # Do not skip a better fractional best bid: best bid must itself have >=1.
 alllevels=[tuple(map(float,z)) for z in levels]
 best=max(alllevels,key=lambda x:x[0])
 if not (math.isfinite(best[0]) and math.isfinite(best[1]) and 0<best[0]<1 and best[1]>=1):raise ValueError('best level too small or invalid')
 return best

def main():
 if (P/'capture_summary.json').exists():raise SystemExit('one capture only')
 result={'target_et':str(TARGET),'start_utc':iso(now()),'counts':{},'selected':[],'errors':[],'receipts':receipts}
 counts=collections.Counter()
 try:
  # Only these five columns are loaded; the 2026-27 score and outcome columns are never read.
  prevday=TARGET-dt.timedelta(days=1);lo=dt.datetime.combine(prevday,dt.time.min,ET).astimezone(dt.timezone.utc);hi=lo+dt.timedelta(days=1)
  tab=ds.dataset(str(ROOT/'data/cbb/games.parquet'),format='parquet').to_table(columns=['game_id','start_utc','final','home_id','away_id'],filter=(ds.field('start_utc')>=lo)&(ds.field('start_utc')<hi)&(ds.field('final')==True))
  previous=tab.to_pylist();counts['previous_day_completed_games']=len(previous)
  schedule,_=get('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':'20261201','limit':1000,'groups':50}))
  if schedule is None or not isinstance(schedule.get('events'),list):raise ValueError('schedule incomplete')
  games=fetch_series('KXNCAAMBGAME');totals=fetch_series('KXNCAAMBTOTAL')
  es=s.schedule(schedule['events'],TARGET);gm=s.event_map(games,'KXNCAAMBGAME',TARGET);tm=s.event_map(totals,'KXNCAAMBTOTAL',TARGET)
  counts.update(schedule_pregame=len(es),game_events=len(gm),total_events=len(tm),shared_events=len(gm.keys()&tm.keys()))
  espn_by_id={str(e['id']):e for e in schedule['events'] if 'id'in e};used=set()
  for key in sorted(gm.keys()&tm.keys()):
   try:
    gr=s.rows(gm[key]); names=list(gr)
    if len(names)!=2:raise ValueError('two_teams')
    matches=[e for e in es if s.same_teams(names,e['teams'])]
    if len(matches)!=1:raise ValueError('schedule_identity')
    g=matches[0]
    if g['id'] in used:raise ValueError('duplicate_game')
    if (g['start']-now()).total_seconds()<95*60:raise ValueError('start_buffer')
    comps=espn_by_id[g['id']]['competitions'][0]['competitors'];ids=[int(c['team']['id']) for c in comps]
    if len(ids)!=2 or len(set(ids))!=2:raise ValueError('ambiguous_team_ids')
    rest=[]
    for team in ids:
     hits=[p for p in previous if team in (p['home_id'],p['away_id']) and 12*3600<=(g['start']-p['start_utc']).total_seconds()<=36*3600 and p['start_utc']<now()]
     if len(hits)>1:raise ValueError('multiple_prior_games')
     if hits:rest.append({'team_id':team,'previous_game_id':hits[0]['game_id'],'previous_start_utc':iso(hits[0]['start_utc'])})
    if not rest:raise ValueError('no_short_rest_team')
    possibilities=[];event=tm[key]
    for m in event.get('markets',[]):
     tick=m.get('ticker','');match=re.fullmatch(r'\s*[Oo]ver\s+(\d+\.5)\s*(?:points?)?\s*',m.get('yes_sub_title',''))
     q=listing_quote(m)
     if m.get('status') not in ('active','open') or not(match and q and tick.startswith(event['event_ticker']+'-') and m.get('event_ticker',event['event_ticker'])==event['event_ticker']):continue
     possibilities.append((abs(q[0]-.5),tick,m,match.group(1),q))
    if not possibilities:raise ValueError('no_eligible_total')
    _,ticker,m,line,lq=min(possibilities,key=lambda x:(x[0],x[1]));counts['rest_and_listing_eligible']+=1
    listing_end=dt.datetime.fromisoformat(receipts[-1]['end_utc'])
    body,rec=get(BASE+'markets/'+urllib.parse.quote(ticker,safe='')+'/orderbook?depth=1')
    if body is None:raise ValueError('book_error')
    if body.get('ticker') not in (None,ticker):raise ValueError('book_ticker_mismatch')
    if (dt.datetime.fromisoformat(rec['end_utc'])-listing_end).total_seconds()>600:raise ValueError('listing_too_old')
    if (g['start']-dt.datetime.fromisoformat(rec['end_utc'])).total_seconds()<95*60:raise ValueError('book_start_buffer')
    b=body.get('orderbook_fp')
    if not isinstance(b,dict):raise ValueError('no_fp_book')
    no_bid,no_size=book_side(b,'no');yes_bid,yes_size=book_side(b,'yes');a=1-no_bid;n=1-yes_bid
    if not(0<a<1 and 0<n<1 and a+n>=1-1e-9):raise ValueError('crossed_book')
    q=a/(a+n);used.add(g['id'])
    result['selected'].append({'game_id':g['id'],'team_ids':ids,'previous_games':rest,'start_utc':iso(g['start']),'event_suffix':key,'ticker':ticker,'subtitle':m['yes_sub_title'],'threshold':line,'listing_ask_yes':lq[0],'listing_ask_no':lq[1],'book_response':body,'book_receipt':rec,'ask_yes':a,'ask_no':n,'ask_yes_size':no_size,'ask_no_size':yes_size,'q':q,'forecast_plus':shift(q,.1),'forecast_minus':shift(q,-.1),'rules_primary':m.get('rules_primary'),'rules_secondary':m.get('rules_secondary')})
   except (ValueError,KeyError,TypeError,IndexError) as e:counts['excluded_'+str(e)]+=1
  result['capture_complete']=True
 except Exception as e:result['errors'].append(f'{type(e).__name__}: {str(e)[:200]}');result['capture_complete']=False
 counts['priced_candidates']=len(result['selected']);result['counts']=dict(counts);result['end_utc']=iso(now())
 result['prereg_sha256']=sha((P/'PREREG.md').read_bytes());result['code_sha256']=sha((P/'capture.py').read_bytes());result['selector_sha256']=sha((P.parents[2]/'round_223'/'selector.py').read_bytes())
 with (P/'capture_summary.json').open('x') as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
 print(json.dumps({'capture_complete':result['capture_complete'],'counts':result['counts'],'errors':result['errors']}))
receipts=[]
if __name__=='__main__':main()
