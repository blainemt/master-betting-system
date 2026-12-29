import json
base='/workspace/master-betting/'
rows=[]
with open(base+'data/real_kalshi_combos.jsonl') as f:
    for line in f:
        try: rows.append(json.loads(line))
        except: pass
sel=[r for r in rows if 'posted_mult' in r and 'fair_mult_model' in r]
r=sel[0]
print(json.dumps(r.get('legs'), indent=1)[:1500])
r2=[x for x in sel if x['ticket_id']=='D26_80_500X'][0]
print(json.dumps(r2.get('legs'), indent=1)[:1200])
