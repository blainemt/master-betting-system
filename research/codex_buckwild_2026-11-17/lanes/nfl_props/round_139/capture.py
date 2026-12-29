#!/usr/bin/env python3
"""Manual one-shot prospective capture: public GETs only, no settlement."""
import base64, collections, datetime as dt, gzip, hashlib, importlib.util, json, math, os, re, sys, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent
ROOT=H.parents[2]
spec=importlib.util.spec_from_file_location('capture62', ROOT/'round_62/capture.py')
c=importlib.util.module_from_spec(spec); spec.loader.exec_module(c); w=c.w
w.ALIASES['nfl']={x:[x] for x in 'ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET HOU IND JAX KC LAC LAR LV MIA MIN NE NO NYG NYJ PHI PIT SEA SF TB TEN WAS GB'.split()}
w.ALIASES['nfl'].update({'JAX':['JAX','JAC'],'LV':['LV','LVR'],'WSH':['WAS','WSH'],'WAS':['WAS','WSH'],'LA':['LAR','LA'],'LAR':['LAR','LA'],'ARZ':['ARI'],'NE':['NE','NEP'],'NO':['NO','NOR'],'GB':['GB','GBP'],'SF':['SF','SFO'],'TB':['TB','TBB'],'KC':['KC','KCC']})
PT=ZoneInfo('America/Los_Angeles')
BLOCKS={'discovery':(dt.date(2026,12,3),dt.date(2026,12,28)), 'validation':(dt.date(2027,1,3),dt.date(2027,2,14))}
reads=[]
def fetch(url):
 r={'url':url,'start':w.stamp(w.now())}; reads.append(r)
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'})
  with urllib.request.urlopen(req,timeout=15) as response:
   raw=response.read(16000001);r['http_status']=response.status
  if len(raw)>16000000:raise ValueError('response cap')
  r.update(body_b64=base64.b64encode(raw).decode(),sha256=hashlib.sha256(raw).hexdigest())
 except Exception as exc:r['error']=type(exc).__name__
 r['end']=w.stamp(w.now())
 return c.dec(r)
def norm(s):return re.sub(r'\brecords \d+\+ receptions\b','records N+ receptions',s)
def select(e,game):
 groups=collections.defaultdict(list)
 for m in e.get('markets',[]):
  a=re.fullmatch(re.escape(e['event_ticker'])+r'-([A-Z0-9]+)-(\d+)',m.get('ticker','')); b=re.fullmatch(r'(.+?):\s*(\d+)\+',m.get('yes_sub_title') or '')
  if a and b and a[2]==b[2] and m.get('event_ticker') in (None,e['event_ticker']):groups[a[1]].append((int(a[2]),b[1],m))
 rows=[]; rejected=collections.Counter()
 for token,rs in sorted(groups.items()):
  if len({x[1] for x in rs})!=1 or len({x[0] for x in rs})!=len(rs):rejected['identity']+=1;continue
  by={x[0]:x[2] for x in rs};pairs=sorted(k for k in by if k+1 in by)
  if not pairs:rejected['no_structural_pair']+=1;continue
  k=pairs[0]; ms=[by[k],by[k+1]]
  try:
   qs=[]
   for m in ms:
    bid=w.numeric(m,'yes_bid');ask=w.numeric(m,'yes_ask');bs=float(m.get('yes_bid_size_fp',m.get('yes_bid_size'))); az=float(m.get('yes_ask_size_fp',m.get('yes_ask_size')))
    if m.get('status') not in ('open','active') or not all(math.isfinite(v) for v in (bid,ask,bs,az)) or not 0<bid<=ask<1 or min(bs,az)<1:raise ValueError('quote')
    qs.append({'ticker':m['ticker'],'yes_bid':bid,'yes_ask':ask,'bid_size':bs,'ask_size':az})
   primary=[norm(m.get('rules_primary','')) for m in ms]; secondary=[m.get('rules_secondary','') for m in ms]
   if not primary[0] or len(set(primary))!=1 or not secondary[0] or len(set(secondary))!=1:raise ValueError('rules')
   mid=(qs[0]['yes_bid']+qs[0]['yes_ask'])/2
   if not .05<=mid<=.95:raise ValueError('mid')
   p=.8*mid
   rows.append({'game':game['event_id'],'start':game['start'],'player':rs[0][1],'player_token':token,'k':k,'quotes':qs,'yes_p':p,'no_p':1-p,'yes_ask':qs[1]['yes_ask'],'no_ask':1-qs[1]['yes_bid']})
  except (ValueError,TypeError,KeyError,OverflowError):rejected['screen']+=1
 return rows,dict(rejected)
def put(path,data):
 with path.open('x') as f:json.dump(data,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
def main():
 if len(sys.argv)!=2 or sys.argv[1] not in BLOCKS:raise SystemExit('use capture.py discovery|validation')
 block=sys.argv[1]; start,end=BLOCKS[block]; today=dt.datetime.now(PT).date()
 if block=='validation' and today<dt.date(2026,12,30):raise SystemExit('validation capture embargo')
 if today>end:raise SystemExit('block ended; no retrospective capture')
 (H/'attempts').mkdir(exist_ok=True);(H/'manifests').mkdir(exist_ok=True)
 run=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'); games={};errors=[]
 day=start
 while day<=end+dt.timedelta(days=1):
  try:
   data=fetch(f'https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates={day:%Y%m%d}&limit=100')
   good,rejects=w.eligible_games(data,'nfl',w.parse(reads[-1]['end']))
   for g in good:
    if start<=w.parse(g['start']).astimezone(PT).date()<=end:games[g['event_id']]=g
  except Exception as exc:errors.append({'scope':f'schedule_{day}','type':type(exc).__name__})
  day+=dt.timedelta(days=1)
 try:events,pages=w.pages('KXNFLREC',fetch);listing_end=w.parse(reads[-1]['end']);success=True
 except Exception as exc:events=[];pages=[];listing_end=None;success=False;errors.append({'scope':'listing','type':type(exc).__name__})
 pending=[];attempt=[]
 for gid,g in sorted(games.items()):
  path=H/'manifests'/f'{block}-{gid}.json';matches=[e for e in events if w.match(e,g,'KXNFLREC')];reason='unmatched'
  if path.exists():reason='previously_enrolled'
  elif not success:reason='listing_failed'
  elif len(matches)!=1:reason='unmatched' if not matches else 'ambiguous'
  elif listing_end+dt.timedelta(minutes=10)>=w.parse(g['start']):reason='too_close'
  elif not isinstance(matches[0].get('markets'),list):reason='malformed_listing'
  else:
   rows,rejected=select(matches[0],g);pending.append((path,{'block':block,'game':g,'event_ticker':matches[0]['event_ticker'],'rows':rows,'rejected':rejected,'listing_end':w.stamp(listing_end)}));reason='enrolled'
  attempt.append({'game':g,'matches':len(matches),'reason':reason})
 receipt=H/'attempts'/f'{run}.json.gz'
 with receipt.open('xb') as raw:
  with gzip.GzipFile(fileobj=raw,mode='wb',mtime=0) as z:z.write(json.dumps({'reads':reads},sort_keys=True,separators=(',',':')).encode())
 receipt_hash=w.sha(receipt)
 for path,record in pending:
  record.update(receipt=str(receipt.relative_to(H)),receipt_sha256=receipt_hash,prereg_sha256=w.sha(H/'PREREG.md'),code_sha256=w.sha(H/'capture.py'))
  try:put(path,record)
  except FileExistsError:errors.append({'scope':path.name,'type':'duplicate_manifest'})
 summary={'block':block,'run':run,'receipt':str(receipt.relative_to(H)),'receipt_sha256':receipt_hash,'pages':pages,'errors':errors,'games':attempt,'new_games':len(pending),'new_rows':sum(len(x[1]['rows']) for x in pending)}
 put(H/'attempts'/f'{run}.summary.json',summary)
 print(json.dumps({k:summary[k] for k in ('block','run','errors','new_games','new_rows')}))
if __name__=='__main__':main()
