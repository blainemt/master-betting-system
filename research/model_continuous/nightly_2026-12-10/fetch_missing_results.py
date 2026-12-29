import json,collections,time,subprocess,requests
from pathlib import Path
R=Path('/workspace/master-betting');O=Path('/workspace/overnight_dec10');known=set();latest={}
for l in (R/'research/forward_tracker/results.jsonl').open():
 try:
  x=json.loads(l)
  if x.get('result') in ('yes','no'):known.add(x['ticker'])
 except:pass
for l in (R/'data/real_kalshi_combos.jsonl').open():
 try:
  x=json.loads(l)
  if x.get('row_type')=='leg_grades':latest[x['ticker']]=x
 except:pass
for x in latest.values():
 for y in x.get('legs',[]):
  if y.get('result') in ('yes','no'):known.add(y['market_ticker'])
ticks=set()
for l in (R/'research/forward_tracker/log.jsonl').open():
 try:
  x=json.loads(l);d=x['tip'][:10]
  if '2026-12-02'<=d<='2026-12-09' and x.get('src')=='live' and x['ticker'] not in known:ticks.add(x['ticker'])
 except:pass
ticks=sorted(ticks);seen={};errors=[];s=requests.Session();calls=0
for i in range(0,len(ticks),40):
 try:
  r=s.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(ticks[i:i+40]),'limit':100},timeout=15);calls+=1
  if r.status_code in (403,429):errors.append({'batch':i//40,'status':r.status_code,'action':'stop'});break
  r.raise_for_status()
  for z in r.json().get('markets',[]):seen[z['ticker']]={k:z.get(k) for k in ('ticker','status','result','settlement_ts','close_time')}
 except Exception as e:errors.append({'batch':i//40,'error':type(e).__name__});break
 time.sleep(.15)
out={'checked_at':subprocess.check_output(['date','-Is'],text=True).strip(),'requested_tickers':len(ticks),'requests':calls,'returned':len(seen),'errors':errors,'markets':seen};(O/'native_results_refresh.json').write_text(json.dumps(out,separators=(',',':'))+'\n');print({k:v for k,v in out.items() if k!='markets'});print(collections.Counter((v['status'],v['result']) for v in seen.values()))
