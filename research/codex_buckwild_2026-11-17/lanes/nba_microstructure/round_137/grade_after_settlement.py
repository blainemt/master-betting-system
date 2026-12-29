#!/usr/bin/env python3
"""One-shot, GET-only diagnostic settlement of this round's frozen Dec 1 pairs.

Run only after 2026-12-02 12:00 UTC. This does not verify compatible rules,
source clocks, actual fills, or produce a promotion. No retries or sealed data.
"""
import datetime as dt,gzip,hashlib,json,time,urllib.parse,urllib.request
from pathlib import Path
H=Path(__file__).resolve().parent
CUT=dt.datetime(2026,12,2,12,tzinfo=dt.timezone.utc)
def now():return dt.datetime.now(dt.timezone.utc)
def get(t):
    url='https://api.elections.kalshi.com/trade-api/v2/markets/'+urllib.parse.quote(t,safe='')
    item={'ticker':t,'start_utc':now().isoformat()}
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0'}),timeout=12) as f:
            raw=f.read(500001);item['http_status']=f.status
        if len(raw)>500000:raise ValueError('response exceeds limit')
        item['sha256']=hashlib.sha256(raw).hexdigest();item['body']=json.loads(raw)
    except Exception as e:item['error']=type(e).__name__+': '+str(e)[:160]
    item['end_utc']=now().isoformat();return item
if now()<CUT:raise SystemExit('Settlement collection is not permitted before the fixed cutoff.')
path=H/'settlement_receipts.json.gz'
if path.exists():raise SystemExit('Receipts already exist; no retry or overwrite.')
data=json.loads((H/'results.json').read_text());pairs=data['pairs'];tickers=sorted({p[k] for p in pairs for k in ('low','high')})
receipts=[]
for ticker in tickers:
    receipts.append(get(ticker));time.sleep(.15)
raw=json.dumps({'captured_utc':now().isoformat(),'results_sha256':hashlib.sha256((H/'results.json').read_bytes()).hexdigest(),'receipts':receipts},separators=(',',':'),sort_keys=True).encode()
with path.open('xb') as f:
    with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as g:g.write(raw)
lookup={x['ticker']:x.get('body',{}).get('market',{}) for x in receipts};summ={}
for direction in ('protective','reverse'):
 for phase in ('first','second'):
    nets=[];costs=[];stress_nets=[];stress_costs=[];inconsistent=0
    for p in pairs:
        lo=lookup[p['low']];hi=lookup[p['high']]
        if lo.get('status') not in ('settled','finalized') or hi.get('status') not in ('settled','finalized') or lo.get('result') not in ('yes','no') or hi.get('result') not in ('yes','no'):continue
        ly=int(lo['result']=='yes');hy=int(hi['result']=='yes')
        if hy>ly:inconsistent+=1;continue
        payout=(ly+1-hy) if direction=='protective' else (hy+1-ly)
        cost=1-p[direction+'_'+phase];nets.append(payout-cost);costs.append(cost)
        stressed=p[direction+'_'+phase+'_stress']
        if stressed is not None:
            stress_cost=1-stressed;stress_nets.append(payout-stress_cost);stress_costs.append(stress_cost)
    summ[direction+'_'+phase]={'n_scored_diagnostic':len(nets),'inconsistent_excluded':inconsistent,'unsettled_or_error':len(pairs)-len(nets)-inconsistent,'mean_net':sum(nets)/len(nets) if nets else None,'roi':sum(nets)/sum(costs) if costs and sum(costs)>0 else None,'stress_n':len(stress_nets),'stress_mean_net':sum(stress_nets)/len(stress_nets) if stress_nets else None,'stress_roi':sum(stress_nets)/sum(stress_costs) if stress_costs and sum(stress_costs)>0 else None}
output={'summary':summ,'warning':'Diagnostic only; observed REST listing is not a fill, rules and void parity unverified, and one date cannot meet the preregistered inference gate. Check missing and failed results.','receipts_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
(H/'settlement_diagnostic.json').write_text(json.dumps(output,indent=2,sort_keys=True)+'\n');print(json.dumps(output))
