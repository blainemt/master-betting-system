#!/usr/bin/env python3
"""One-shot public pregame capture; never fetches settlements or sends orders."""
import base64, collections, datetime as dt, gzip, hashlib, importlib.util, json, math, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent; B=H.parents[2]
s=importlib.util.spec_from_file_location('capture62',B/'round_62/capture.py'); c=importlib.util.module_from_spec(s); s.loader.exec_module(c); w=c.w
w.ALIASES['nfl']={x:[x] for x in 'ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET HOU IND JAX KC LAC LAR LV MIA MIN NE NO NYG NYJ PHI PIT SEA SF TB TEN WAS GB'.split()}
w.ALIASES['nfl'].update({'JAX':['JAX','JAC'],'LV':['LV','LVR'],'WSH':['WAS','WSH'],'WAS':['WAS','WSH'],'LA':['LAR','LA'],'LAR':['LAR','LA'],'ARZ':['ARI'],'NE':['NE','NEP'],'NO':['NO','NOR'],'GB':['GB','GBP'],'SF':['SF','SFO'],'TB':['TB','TBB'],'KC':['KC','KCC']})
reads=[]
def fetch(url):
 r={'url':url,'start':w.stamp(w.now())}
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'})
  with urllib.request.urlopen(req,timeout=15) as resp: raw=resp.read(16000001);r['http_status']=resp.status
  if len(raw)>16000000:raise ValueError('response cap')
  r.update(body_b64=base64.b64encode(raw).decode(),sha256=hashlib.sha256(raw).hexdigest())
 except Exception as e:r['error']=type(e).__name__
 r['end']=w.stamp(w.now());reads.append(r)
 return c.dec(r)
def main():
 out={'prereg_sha256':w.sha(H/'PREREG.md'),'code_sha256':w.sha(H/'capture_retry.py'),'errors':[],'schedule':{},'matched':0,'groups':0,'candidates':[],'enrolled':0,'enrollment_note':'Settlement rule compatibility is not authenticated; all provisional candidates fail closed.'}
 games=[]
 try:
  rejects=[]
  for day in range(3,8):
   data=fetch(f'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=202612{day:02d}&limit=100')
   day_games,day_rejects=w.eligible_games(data,'nfl',w.parse(reads[-1]['end']))
   games.extend(day_games);rejects.extend(day_rejects)
  games=[g for g in games if dt.date(2026,12,3)<=w.parse(g['start']).astimezone(ZoneInfo('America/Los_Angeles')).date()<=dt.date(2026,12,7)]
  out['schedule']={'eligible':len(games),'rejects':rejects,'received':reads[-1]['end']}
 except Exception as e:out['errors'].append({'scope':'schedule','error':type(e).__name__})
 if games:
  try:
   events,pages=w.pages('KXNFLREC',fetch); end=w.parse(reads[-1]['end']);out['pages']=pages
   for g in games:
    found=[e for e in events if w.match(e,g,'KXNFLREC')]
    if len(found)!=1 or end+dt.timedelta(minutes=10)>=w.parse(g['start']):continue
    event=found[0];out['matched']+=1; rows=c.fields(event,'KXNFLREC',g); raw={m.get('ticker'):m for m in event['markets']}; groups=collections.defaultdict(list)
    for x in rows:
     try:
      m=raw[x['ticker']];bid_size=float(m.get('yes_bid_size_fp',m.get('yes_bid_size')))
      if x['yes_bid']<=0 or bid_size<1 or not math.isfinite(bid_size):continue
      x['yes_bid_size']=bid_size;groups[x['player_token']].append(x)
     except (ValueError,TypeError,KeyError):continue
    for _,rs in sorted(groups.items()):
     if len({x['player'] for x in rs})!=1 or len({x['threshold'] for x in rs})!=len(rs):continue
     out['groups']+=1
     a=min(rs,key=lambda x:(abs((x['yes_bid']+x['yes_ask'])/2-.5),x['threshold'],x['ticker']))
     mid=(a['yes_bid']+a['yes_ask'])/2
     targets=[x for x in rs if x['threshold']==a['threshold']+2]
     if not .35<=mid<=.65 or len(targets)!=1:continue
     t=targets[0];p=1/(1+math.exp(-(math.log(mid/(1-mid))-.70)))
     out['candidates'].append({'game':g['event_id'],'start':g['start'],'anchor':a['ticker'],'target':t['ticker'],'mid':mid,'yes_p':p,'yes_ask':t['yes_ask'],'no_ask':1-t['yes_bid'],'yes_size':t['yes_ask_size'],'no_size':t['yes_bid_size'],'status':'provisional_rule_compatibility_unverified'})
  except Exception as e:out['errors'].append({'scope':'market_listing','error':type(e).__name__})
 with (H/'receipt_retry.json.gz').open('xb') as f:
  with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(json.dumps({'reads':reads},separators=(',',':'),sort_keys=True).encode())
 out['receipt_sha256']=w.sha(H/'receipt_retry.json.gz')
 with (H/'capture_retry_summary.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
 print(json.dumps({'schedule':out['schedule'],'matched':out['matched'],'groups':out['groups'],'provisional':len(out['candidates']),'enrolled':out['enrolled'],'errors':out['errors']}))
if __name__=='__main__':main()
