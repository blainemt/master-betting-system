#!/usr/bin/env python3
"""Small sensitivity checks on frozen extracts; no model refit or orders."""
from collections import Counter
import json
import math
import sqlite3
from common import HERE,ROOT,read_rows,save,cost
from analyze import summary


def run():
    selected=read_rows(HERE/'selected_singles.jsonl.gz');out={}
    for key in ['all_age15_haircut5','main_age15_haircut5','main_age1440_haircut5','all_age1440_haircut5']:
        rs=[r for r in selected if r['strategy']==key]
        out[key]={}
        for quantum in ['.01','.0001']:
            for extra in [0.,.01,.02]:
                modified=[dict(r,cost=cost(r['ask'],quantum=quantum)+extra) for r in rs]
                out[key][f'quantum{quantum}_slippage{extra}']=summary(modified)
    save('fee_slippage_sensitivity.json',out)
    runs=[]
    for db in ['data/live_snipe/shadow/ledger.sqlite3','data/live_snipe/shadow/wave16.sqlite3']:
        c=sqlite3.connect(f'file:{ROOT}/{db}?mode=ro',uri=True)
        rows=[json.loads(x[0]) for x in c.execute('select payload from shadow_runs')];c.close()
        tickers=set();obs=0;reasons=Counter()
        for r in rows:
            for x in r.get('observations',r.get('admitted_legs',[])):
                obs+=1
                if x.get('ticker'):tickers.add(x['ticker'])
                reasons.update(x.get('evidence_reasons',[]))
        runs.append(dict(path=db,runs=len(rows),nights=dict(Counter(r['night'] for r in rows)),
            repeated_observations=obs,unique_tickers=len(tickers),orders_placed=sum(r.get('orders_placed') is True for r in rows),
            evidence_rejections=dict(reasons),
            note='Replayed same-night observations, not additional independent nights. Missing quote/model/live timestamps and lineup evidence preclude execution claims.'))
    save('shadow_inventory.json',runs)
    sim=json.loads((HERE/'portfolio_simulation.json').read_text())
    for key,v in sim['jackpot_parametric_stress'].items():
        p=float(key.split('_')[0][1:]);f=float(key.split('_')[1].removeprefix('stake'))
        v['analytic_expected_final_bankroll']=10*(1+f*(750*p-1))**100
        v['finite_Monte_Carlo_mean_warning']='At large stakes extremely rare multi-win paths dominate the mean; sample mean is not a stable EV estimate.'
    save('portfolio_simulation.json',sim)
    print('Fee/slippage, shadow-ledger and analytic jackpot sensitivity complete')


if __name__=='__main__':
    run()
