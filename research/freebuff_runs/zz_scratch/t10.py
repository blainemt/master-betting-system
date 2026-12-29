import json
base='/workspace/master-betting/'
rows=[]
with open(base+'data/real_kalshi_combos.jsonl') as f:
    for line in f:
        try: rows.append(json.loads(line))
        except: pass
sel=[r for r in rows if 'posted_mult' in r and 'fair_mult_model' in r]
for r in sel:
    print(r['ticket_id'], sorted([k for k in r.keys()]))
    break
import glob, os
print([os.path.basename(x) for x in glob.glob(base+'data/real_bets/*legs*.json')][:20])
