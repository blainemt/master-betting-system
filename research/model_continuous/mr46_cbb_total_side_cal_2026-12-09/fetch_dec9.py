import json,sys
sys.path.insert(0,'/workspace/master-betting/research/forward_tracker')
import ft_common as C
rows=[json.loads(l) for l in open('/workspace/master-betting/research/forward_tracker/log.jsonl')]
ev=sorted({r['event'] for r in rows if r['sport']=='ncaab' and r['market']=='total' and r['tip'][:10] in ('2026-12-09','2026-12-10')})
cache={json.loads(l)['ticker'] for l in open('/workspace/master-betting/research/forward_tracker/results.jsonl')}
out=[]
for e in ev:
    for m in C.kalshi_markets(event=e,status=None):
        if m['ticker'] in cache: continue
        out.append(dict(ticker=m['ticker'],result=m.get('result'),status=m.get('status'),settled=m.get('settlement_ts') or m.get('close_time')))
json.dump(out,open('results_dec9_fetch.json','w'))
print(len(ev),'events',len(out),'markets',sum(1 for o in out if o['result'] in('yes','no')),'settled yes/no')
