#!/usr/bin/env python3
"""One-shot, unauthenticated GET capture; no settlement, orders or RFQs."""
import base64,collections,datetime as dt,gzip,hashlib,importlib.util,json,math,re,urllib.request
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
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'}),timeout=15) as resp:raw=resp.read(16000001);r['http_status']=resp.status
  if len(raw)>16000000:raise ValueError('response cap')
  r.update(body_b64=base64.b64encode(raw).decode(),sha256=hashlib.sha256(raw).hexdigest())
 except Exception as exc:r['error']=type(exc).__name__
 r['end']=w.stamp(w.now());reads.append(r);return c.dec(r)
def normalize(s):return re.sub(r'\brecords \d+\+ receptions\b','records N+ receptions',s)
def main():
 out={'prereg_sha256':w.sha(H/'PREREG.md'),'code_sha256':w.sha(H/'capture.py'),'errors':[],'games':[],'candidates':[]};games=[]
 for day in range(3,29):
  try:
   data=fetch(f'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=202612{day:02d}&limit=100')
   good,rejects=w.eligible_games(data,'nfl',w.parse(reads[-1]['end']));games.extend(g for g in good if dt.date(2026,12,3)<=w.parse(g['start']).astimezone(ZoneInfo('America/Los_Angeles')).date()<=dt.date(2026,12,28))
  except Exception as exc:out['errors'].append({'scope':f'schedule_dec_{day:02d}','type':type(exc).__name__})
 try:
  events,pages=w.pages('KXNFLREC',fetch);end=w.parse(reads[-1]['end']);out['pages']=pages
  for g in games:
   found=[e for e in events if w.match(e,g,'KXNFLREC')];status={'game':g,'event_matches':len(found),'reason':'unmatched'};out['games'].append(status)
   if len(found)!=1 or end+dt.timedelta(minutes=10)>=w.parse(g['start']):continue
   e=found[0];status['reason']='inspected';groups=collections.defaultdict(list)
   for m in e.get('markets',[]):
    t=m.get('ticker','');sub=m.get('yes_sub_title') or '';a=re.fullmatch(re.escape(e['event_ticker'])+r'-([A-Z0-9]+)-(\d+)',t);b=re.fullmatch(r'(.+?):\s*(\d+)\+',sub)
    if a and b and a[2]==b[2] and m.get('event_ticker') in (None,e['event_ticker']):groups[a[1]].append((int(a[2]),b[1],m))
   for token,rs in sorted(groups.items()):
    if len({x[1] for x in rs})!=1 or len({x[0] for x in rs})!=len(rs):continue
    by={x[0]:x[2] for x in rs};ks=sorted(k for k in by if k-1 in by and k+1 in by)
    if not ks:continue
    k=ks[0]; ms=[by[k-1],by[k],by[k+1]]
    try:
     quotes=[]
     for m in ms:
      bid=w.numeric(m,'yes_bid');ask=w.numeric(m,'yes_ask');bs=float(m.get('yes_bid_size_fp',m.get('yes_bid_size')));az=float(m.get('yes_ask_size_fp',m.get('yes_ask_size')))
      if m.get('status') not in ('open','active') or not all(math.isfinite(v) for v in (bid,ask,bs,az)) or not 0<bid<=ask<1 or min(bs,az)<1:raise ValueError('quote')
      quotes.append({'ticker':m['ticker'],'yes_bid':bid,'yes_ask':ask,'bid_size':bs,'ask_size':az})
     primary=[normalize(m.get('rules_primary','')) for m in ms];secondary=[m.get('rules_secondary','') for m in ms]
     if not primary[0] or len(set(primary))!=1 or not secondary[0] or len(set(secondary))!=1:raise ValueError('rules')
     lo=(quotes[0]['yes_bid']+quotes[0]['yes_ask'])/2;hi=(quotes[2]['yes_bid']+quotes[2]['yes_ask'])/2
     if not (.05<=hi<=lo<=.95):raise ValueError('endpoints')
     p=1/(1+math.exp(-(math.log(lo/(1-lo))+math.log(hi/(1-hi)))/2))
     out['candidates'].append({'game':g['event_id'],'start':g['start'],'player':rs[0][1],'player_token':token,'k':k,'quotes':quotes,'yes_p':p,'no_p':1-p,'yes_ask':quotes[1]['yes_ask'],'no_ask':1-quotes[1]['yes_bid'],'rule_compatibility':'same normalized text; final settlement unresolved'})
    except (ValueError,TypeError,KeyError,OverflowError):continue
 except Exception as exc:out['errors'].append({'scope':'listings','type':type(exc).__name__})
 with (H/'receipt.json.gz').open('xb') as f:
  with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(json.dumps({'reads':reads},separators=(',',':'),sort_keys=True).encode())
 out['receipt_sha256']=w.sha(H/'receipt.json.gz')
 with (H/'summary.json').open('x') as f:json.dump(out,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
 print(json.dumps({'schedule_games':len(games),'matched':sum(x['reason']=='inspected' for x in out['games']),'candidates':len(out['candidates']),'errors':out['errors']}))
if __name__=='__main__':main()
