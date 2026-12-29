import json, pandas as pd, numpy as np, glob, os
base='/workspace/master-betting/'
rows=[]
with open(base+'data/real_kalshi_combos.jsonl') as f:
    for line in f:
        try: rows.append(json.loads(line))
        except: pass
sel=[r for r in rows if 'posted_mult' in r and 'fair_mult_model' in r]
legs=pd.read_parquet(base+'research/freebuff_runs/zz_scratch/dec26_legs.parquet')
hitmap=dict(zip(legs['ticker'], legs['hit']))
ratios=[]
for r in sel:
    L=r.get('legs') or []
    n=len(L)
    nmodel=sum(1 for l in L if l.get('model_p') is not None)
    nask=sum(1 for l in L if l.get('side_ask') is not None)
    ratio=r['posted_mult']/r['fair_mult_model']
    # products
    asks=[l['side_ask'] for l in L if l.get('side_ask') is not None]
    mp=[l['model_p'] for l in L if l.get('model_p') is not None]
    prod_ask=1.0
    for a in asks: prod_ask*= (1.0/a)
    prod_model=1.0
    for p in mp: prod_model*= (1.0/p)
    # leg optimism
    opts=[(p/a) for l in L if l.get('model_p') is not None and l.get('side_ask') is not None for p,a in [(l['model_p'], l['side_ask'])]]
    # ticket leg hit
    hits=[]
    miss=0
    for l in L:
        t=l.get('ticker')
        h=hitmap.get(t)
        if h is None: miss+=1
    print(r['ticket_id'], 'ratio=%.4f'%ratio, 'n_legs=',n, 'n_model=',nmodel, 'n_ask=',nask,
          'prod_ask=%.4f'%prod_ask, 'prod_model=%.4f'%prod_model,
          'posted=%.4f'%r['posted_mult'], 'fair_model=%.4f'%r['fair_mult_model'],
          'cal_joint=%s'%(r.get('cal_joint')), 'ask_joint=%s'%(r.get('ask_joint')),
          'noleghit=', miss)
