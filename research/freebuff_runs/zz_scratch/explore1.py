import json, glob, os, sys
import pyarrow.parquet as pq
import pandas as pd
base='/workspace/master-betting/'
def show(x, n=5):
    print(x)
    try:
        print(x.head(n).to_string())
    except Exception as e:
        print('head err', e)

# 1) real_kalshi_combos rows with posted_mult & fair_mult_model
rows=[]
with open(base+'data/real_kalshi_combos.jsonl') as f:
    for line in f:
        try: rows.append(json.loads(line))
        except: pass
print('total rows', len(rows))
sel=[r for r in rows if 'posted_mult' in r and 'fair_mult_model' in r]
print('posted+fair rows:', len(sel))
for r in sel:
    print({k:r.get(k) for k in ['ticket_id','tag','slate_date','placed_at','posted_mult','fair_mult_model','model_p','side_ask','target_multiple','n_legs','model_floor','ask_joint','fair_mult','filled_mult','cal_joint'] if k in r})
