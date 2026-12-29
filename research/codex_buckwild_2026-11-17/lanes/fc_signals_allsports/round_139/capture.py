#!/usr/bin/env python3
"""GET-only early-tip CBB total pilot. No order, RFQ, bet or settlement calls."""
import collections, datetime as dt, gzip, hashlib, importlib.util, json, math, re, time, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('selector', P.parents[2]/'round_223'/'selector.py')
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
ET=ZoneInfo('America/New_York'); TARGET=dt.date(2026,12,1)
BASE='https://api.elections.kalshi.com/trade-api/v2/'
receipts=[]
def now(): return dt.datetime.now(dt.timezone.utc)
def sha(b): return hashlib.sha256(b).hexdigest()
def get(url):
 r={'url':url,'start_utc':now().isoformat(),'monotonic_start_ns':time.monotonic_ns()}
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'},method='GET')
  with urllib.request.urlopen(req,timeout=20) as f:
   r['http_status']=f.status; raw=f.read(12*1024*1024+1)
  if len(raw)>12*1024*1024: raise ValueError('response too large')
  name='receipt_%03d.json.gz'%len(receipts); r.update(file=name,sha256=sha(raw),bytes=len(raw))
  with (P/name).open('xb') as f:
   with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(raw)
  body=json.loads(raw)
 except Exception as e: r['error']=f'{type(e).__name__}: {e}'[:200];body=None
 r.update(end_utc=now().isoformat(),monotonic_end_ns=time.monotonic_ns());receipts.append(r)
 return body,r
def series(name):
 out=[];cursor='';seen=set()
 for i in range(20):
  query={'series_ticker':name,'status':'open','with_nested_markets':'true','limit':200}
  if cursor:query['cursor']=cursor
  body,_=get(BASE+'events?'+urllib.parse.urlencode(query))
  if body is None or not isinstance(body.get('events'),list):raise ValueError('series failed '+name)
  out.extend(body['events']);cursor=body.get('cursor') or ''
  if not cursor:return out
  if cursor in seen:raise ValueError('cursor loop')
  seen.add(cursor)
 raise ValueError('pagination limit')
def price(m,k):
 return float(m[k+'_dollars']) if m.get(k+'_dollars') is not None else float(m[k])/100
def best(book,side):
 levels=book.get(side+'_dollars') or []
 vals=[tuple(map(float,z)) for z in levels if len(z)==2]
 if not vals:raise ValueError('empty_book_'+side)
 p,n=max(vals,key=lambda z:z[0])
 if not all(map(math.isfinite,(p,n))) or not (0<p<1 and n>=1):raise ValueError('invalid_book_'+side)
 return p,n
def shift(q,x):return 1/(1+math.exp(-math.log(q/(1-q))-x))
def fee(a):return .07*a*(1-a)
def main():
 if (P/'capture_summary.json').exists():raise SystemExit('only one capture allowed')
 result={'start_utc':now().isoformat(),'target_et':str(TARGET),'counts':{},'selected':[],'errors':[],'receipts':receipts}
 counts=collections.Counter(); used=set()
 try:
  sched,_=get('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?'+urllib.parse.urlencode({'dates':'20261201','limit':1000,'groups':50}))
  if sched is None or not isinstance(sched.get('events'),list):raise ValueError('schedule failed')
  games=series('KXNCAAMBGAME');totals=series('KXNCAAMBTOTAL')
  es=s.schedule(sched['events'],TARGET);gm=s.event_map(games,'KXNCAAMBGAME',TARGET);tm=s.event_map(totals,'KXNCAAMBTOTAL',TARGET)
  listing_end=now();counts.update(schedule_pregame=len(es),game_events=len(gm),total_events=len(tm),shared_events=len(gm.keys()&tm.keys()))
  for key in sorted(gm.keys()&tm.keys()):
   try:
    names=list(s.rows(gm[key]))
    if len(names)!=2:raise ValueError('two_teams')
    matches=[e for e in es if s.same_teams(names,e['teams'])]
    if len(matches)!=1:raise ValueError('schedule_identity')
    game=matches[0]
    if game['id'] in used:raise ValueError('duplicate_game')
    if game['start'].astimezone(ET).time()>dt.time(18):raise ValueError('not_early_et')
    if (game['start']-now()).total_seconds()<95*60:raise ValueError('start_buffer')
    eligible=[];ev=tm[key]
    for m in ev.get('markets',[]):
     tick=m.get('ticker','');match=re.fullmatch(r'\s*[Oo]ver\s+(\d+\.5)\s*(?:points?)?\s*',m.get('yes_sub_title',''))
     try:y=price(m,'yes_ask')
     except (TypeError,KeyError,ValueError):continue
     if m.get('status') not in ('active','open') or not(match and math.isfinite(y) and 0<y<1 and tick.startswith(ev['event_ticker']+'-') and m.get('event_ticker',ev['event_ticker'])==ev['event_ticker']):continue
     eligible.append((abs(y-.5),tick,m))
    if not eligible:raise ValueError('no_total_listing')
    _,ticker,m=min(eligible,key=lambda x:(x[0],x[1]));counts['rung_selected']+=1
    body,rec=get(BASE+'markets/'+urllib.parse.quote(ticker,safe='')+'/orderbook?depth=1')
    if body is None or body.get('ticker') not in (None,ticker):raise ValueError('book_failed')
    end=dt.datetime.fromisoformat(rec['end_utc'])
    if (end-listing_end).total_seconds()>600 or (game['start']-end).total_seconds()<95*60:raise ValueError('book_timing')
    b=body.get('orderbook_fp')
    if not isinstance(b,dict):raise ValueError('no_fp_book')
    nb,ns=best(b,'no');yb,ys=best(b,'yes');a=1-nb;n=1-yb
    if not(0<a<1 and 0<n<1 and a+n>=1-1e-9):raise ValueError('crossed_book')
    q=a/(a+n);plus=shift(q,.1);minus=shift(q,-.1);used.add(game['id'])
    result['selected'].append({'game_id':game['id'],'team_keys':names,'start_utc':game['start'].isoformat(),'event_suffix':key,'ticker':ticker,'subtitle':m['yes_sub_title'],'rules_primary':m.get('rules_primary'),'rules_secondary':m.get('rules_secondary'),'listing_yes_ask':price(m,'yes_ask'),'book_receipt_file':rec['file'],'book_end_utc':rec['end_utc'],'yes_ask':a,'no_ask':n,'yes_ask_size':ns,'no_ask_size':ys,'market_q':q,'scenario_plus':plus,'scenario_minus':minus,'yes_screen':plus>a+fee(a),'no_screen':1-minus>n+fee(n),'yes_stress':plus>(a+.01)+fee(a+.01),'no_stress':1-minus>(n+.01)+fee(n+.01)})
   except (ValueError,KeyError,TypeError,IndexError) as e:counts['excluded_'+str(e)]+=1
  result['capture_complete']=True
 except Exception as e:result['errors'].append(f'{type(e).__name__}: {e}'[:200]);result['capture_complete']=False
 counts['priced_games']=len(result['selected']);counts['yes_fee_screens']=sum(x['yes_screen'] for x in result['selected']);counts['no_fee_screens']=sum(x['no_screen'] for x in result['selected']);counts['yes_stress_screens']=sum(x['yes_stress'] for x in result['selected']);counts['no_stress_screens']=sum(x['no_stress'] for x in result['selected'])
 result.update(counts=dict(counts),end_utc=now().isoformat(),prereg_sha256=sha((P/'PREREG.md').read_bytes()),code_sha256=sha((P/'capture.py').read_bytes()),selector_sha256=sha((P.parents[2]/'round_223'/'selector.py').read_bytes()))
 with (P/'capture_summary.json').open('x') as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
 print(json.dumps({'capture_complete':result['capture_complete'],'counts':result['counts'],'errors':result['errors']}))
if __name__=='__main__':main()
