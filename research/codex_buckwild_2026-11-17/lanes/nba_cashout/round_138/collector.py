#!/usr/bin/env python3
"""Fixed-roster public GET snapshots. Does not authenticate or create orders/RFQs."""
import argparse,concurrent.futures,datetime as dt,gzip,hashlib,json,re,subprocess,urllib.parse
from pathlib import Path
import discover
R=Path(__file__).resolve().parent
REL='research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_138/'
SLOTS={'NBA':'2026-12-02T03:00:00+00:00','NFL':'2026-12-07T00:30:00+00:00'}
def now(): return dt.datetime.now(dt.timezone.utc)
def parse(t): return dt.datetime.fromisoformat(t.replace('Z','+00:00')).astimezone(dt.timezone.utc)
def get_at(commit,name):
 if not re.fullmatch(r'[0-9a-f]{40}',commit): raise ValueError('full commit hash required')
 return subprocess.check_output(['git','show',commit+':'+REL+name],cwd=R,stderr=subprocess.DEVNULL)
def main():
 a=argparse.ArgumentParser();a.add_argument('--sport',choices=SLOTS,required=True);a.add_argument('--phase',choices=['baseline','slot'],required=True);a.add_argument('--roster-commit',required=True);args=a.parse_args()
 dest=R/('capture_'+args.phase+'_'+args.sport.lower()+'.json.gz')
 if dest.exists(): raise ValueError('no overwrite')
 current=now(); slot=parse(SLOTS[args.sport])
 if args.phase=='slot' and current<slot: raise ValueError('too early; no requests')
 if args.phase=='slot' and current>slot+dt.timedelta(seconds=10):
  data={'phase':'slot','sport':args.sport,'status':'missed','started_utc':current.isoformat(),'reads':[]}
 else:
  roster_raw=get_at(args.roster_commit,'forward_roster.json'); candidates_raw=get_at(args.roster_commit,'candidate_roster.json'); get_at(args.roster_commit,'PREREG.md')
  plan=json.loads(roster_raw); candidates=json.loads(candidates_raw)['candidates'][args.sport]; rows=plan['candidates'][args.sport]
  originals={x['ticker']:x for x in candidates}; tickers=set(); starts=[]
  if not 1<=len(rows)<=5: raise ValueError('bad roster count')
  for x in rows:
   c=originals.get(x['ticker'])
   if not c or c['legs']!=x['legs'] or set(x['leg_start_utc'])!={p['ticker'] for p in c['legs']}: raise ValueError('candidate mismatch')
   tickers.add(x['ticker']);tickers.update(p['ticker'] for p in c['legs']);starts.extend(parse(v) for v in x['leg_start_utc'].values())
  stamp=subprocess.check_output(['git','show','-s','--format=%cI',args.roster_commit],cwd=R,text=True).strip()
  if parse(stamp)>=min(starts): raise ValueError('roster committed after first start')
  if args.phase=='baseline' and now()>=min(starts): raise ValueError('baseline is late; no requests')
  if args.phase=='slot' and now()>slot+dt.timedelta(seconds=10): raise ValueError('slot expired during validation')
  if len(tickers)>80 or any(not re.fullmatch(r'[A-Z0-9-]{1,150}',t) for t in tickers): raise ValueError('bad ticker')
  tasks=[(t,s) for t in sorted(tickers) for s in ('','/orderbook')]
  def fetch(pair):
   t,s=pair; result,_=discover.fetch(discover.BASE+'/'+urllib.parse.quote(t,safe='')+s)
   return {'ticker':t,'endpoint':s or 'market','response':result}
  data={'phase':args.phase,'sport':args.sport,'status':'raw_capture','started_utc':now().isoformat(),'roster_commit':args.roster_commit,'roster_sha256':hashlib.sha256(roster_raw).hexdigest(),'eligibility':'unverified: timing, scheduled starts, book units, void rules, finality and actual fill require review','reads':[]}
  with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
   data['reads']=list(pool.map(fetch,tasks))
  data['ended_utc']=now().isoformat()
  times=[parse(x['response'][k]) for x in data['reads'] for k in ('started_utc','ended_utc')]
  data['whole_set_skew_seconds']=(max(times)-min(times)).total_seconds()
  data['all_before_first_game']=max(times)<min(starts)
 with dest.open('xb') as f:
  with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(json.dumps(data,sort_keys=True,separators=(',',':')).encode())
 print(json.dumps({'sport':args.sport,'phase':args.phase,'status':data['status'],'reads':len(data['reads']),'whole_set_skew_seconds':data.get('whole_set_skew_seconds'),'http_200':sum(x['response'].get('http_status')==200 for x in data['reads']),'path':str(dest)}))
if __name__=='__main__': main()
