import json
base='/workspace/master-betting/'
rows=[]
with open(base+'data/real_kalshi_combos.jsonl') as f:
    for line in f:
        try: rows.append(json.loads(line))
        except: pass
sel=[r for r in rows if 'posted_mult' in r and 'fair_mult_model' in r]
for r in sel:
    keys=[k for k in r.keys() if k not in ('tags','tag')]
    print(r['ticket_id'], 'ratio=%.4f'%(r['posted_mult']/r['fair_mult_model']))
    print('   ', {k:r[k] for k in keys if k in ('legs_file','model_p','side_ask','n_legs','model_floor','cal_joint','ask_joint','fair_mult','filled_mult','target_multiple','slate_date','placed_at')})
