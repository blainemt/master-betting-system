#!/usr/bin/env python3
"""Optional future Dec 1-only descriptive grader; never fetch before cutoff."""
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import urllib.parse
import urllib.request

H=Path(__file__).resolve().parent
CUTOFF=dt.datetime(2026,12,2,12,tzinfo=dt.timezone.utc)

def stamp(): return dt.datetime.now(dt.timezone.utc).isoformat()

def main():
    if dt.datetime.now(dt.timezone.utc)<CUTOFF:
        raise SystemExit('settlement gate: wait until 2026-12-02 04:00 PT')
    target=H/'settlement_dec01.json'
    if target.exists(): raise SystemExit('refusing to overwrite settlement receipt')
    cohort=json.loads((H/'cohort_dec01.json').read_text())
    if cohort['summary']['errors']:
        raise SystemExit('capture incomplete; do not score')
    data=[]
    for row in cohort['rows']:
        entry={'event':row['event'],'markets':{}}
        for side in ('A','B'):
            ticker=row[side]['ticker']
            url='https://api.elections.kalshi.com/trade-api/v2/markets/'+urllib.parse.quote(ticker,safe='')
            receipt={'url':url,'start_utc':stamp()}
            try:
                req=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0','Accept':'application/json'})
                with urllib.request.urlopen(req,timeout=12) as response:
                    raw=response.read(1000001); receipt['status']=response.status
                if len(raw)>1000000: raise ValueError('body too large')
                receipt['sha256']=hashlib.sha256(raw).hexdigest(); receipt['body']=json.loads(raw)
            except Exception as exc:
                receipt['error']=type(exc).__name__+': '+str(exc)[:200]
            receipt['end_utc']=stamp(); entry['markets'][side]=receipt
        data.append(entry)
    settled={'captured_utc':stamp(),'cohort_sha256':hashlib.sha256((H/'cohort_dec01.json').read_bytes()).hexdigest(),'games':data}
    with target.open('x') as out:json.dump(settled,out,sort_keys=True,indent=2);out.write('\n')
    # Stop unless every market is final and the two observed winner labels agree.
    outcomes={}
    for game in data:
        results=[]
        for side in ('A','B'):
            r=game['markets'][side]
            market=r.get('body',{}).get('market',{})
            if 'error' in r or market.get('status') not in ('finalized','settled') or market.get('result') not in ('yes','no'):
                print('incomplete, void, or unsupported settlement: no binary summary');return
            results.append(market['result']=='yes')
        if sum(results)!=1:
            print('incompatible outcomes: no binary summary');return
        outcomes[game['event']]=int(results[0])
    scores=[]
    for row in cohort['rows']:
        y=outcomes[row['event']]
        for side in ('A','B'):
            ys=y if side=='A' else 1-y
            probs={'ask':row[side]['ask']}
            for label,key in (('baseline','p0_A'),('plus','pplus_A'),('minus','pminus_A')):
                probs[label]=row[key] if side=='A' else 1-row[key]
            for name,p in probs.items():
                p=max(1e-9,min(1-1e-9,p))
                scores.append({'side':side,'name':name,'y':ys,'p':p,'ll':-(ys*math.log(p)+(1-ys)*math.log(1-p)),'brier':(p-ys)**2})
    summary={'note':'one date only; conditional on binary settlement; no valid CI or inference, execution or rule parity', 'games':len(outcomes),'cells':{}}
    for side in ('A','B'):
        for name in ('ask','baseline','plus','minus'):
            v=[s for s in scores if s['side']==side and s['name']==name]
            if not v: continue
            summary['cells'][side+'_'+name]={'n':len(v),'mean_probability':sum(x['p'] for x in v)/len(v),
                'hit_rate':sum(x['y'] for x in v)/len(v),'log_loss':sum(x['ll'] for x in v)/len(v),
                'brier':sum(x['brier'] for x in v)/len(v)}
    print(json.dumps(summary,indent=2,sort_keys=True))
    (H/'settlement_summary_dec01.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')

if __name__=='__main__': main()
