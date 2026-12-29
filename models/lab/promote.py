"""Materialize only BH survivors whose full confirmation model passes every gate.
Run after the lab: python3 -m models.lab.promote nba (then nfl).
"""
import json
import pickle
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from models.lab.run import correction
ROOT=Path(__file__).resolve().parents[2]


def run(lg):
    sys.path[:0]=[str(ROOT/'models/v2/market'),str(ROOT/f'models/v2/{lg}')]
    from v3_runner import market_frame
    if lg=='nba':
        import modeling
        modeling.FIXED['pra']=[19.5,29.5,39.5,49.5]
    report=json.loads((ROOT/'research/signal_lab_results.json').read_text())
    df=pd.read_pickle(ROOT/f'models/v2/{lg}/artifacts/p0/features.pkl.gz')
    destination=ROOT/'models/lab/artifacts';destination.mkdir(exist_ok=True)
    for m in report['models']:
        if m['sport']!=lg or not m['gate_passed']:continue
        mk=m['market']
        # Exactly the prespecified clues evaluated by the joint confirmation gate.
        mapping={'role/minutes trend':['min_mean3','min_mean10'], 'role/snap trend':['snap3','snap8']}
        cols=list(dict.fromkeys(c for clue in m['selected_clues'] for c in mapping[clue]))
        stat={'player_threes':'threes','player_reception_yds':'receiving_yards'}[mk]
        model=pickle.load((ROOT/f'models/v2/{lg}/artifacts/p0/{mk}.pkl').open('rb'))
        z=market_frame(df,lg,mk,stat);z=z[z.date<=model.train_max_date]
        x=z[cols].to_numpy(float);center=x.mean(0);scale=x.std(0);scale=np.where(scale>1e-8,scale,1.)
        _,b=correction(x,z.y.to_numpy()-model.mean(z),x[:1])
        payload=dict(league=lg,market=mk,base_family=model.family,base_train_max_date=model.train_max_date,train_max_date=str(z.date.max()),n_train=len(z),columns=cols,center=center.tolist(),scale=scale.tolist(),intercept=float(b[0]),coefficients=b[1:].tolist(),gate_metrics=m,clues=m['selected_clues'],confidence='low',paper_only=True)
        (destination/f'{lg}_{mk}.json').write_text(json.dumps(payload,indent=2,allow_nan=False)+'\n')
        print(lg,mk,'frozen correction',len(z),payload['train_max_date'])

if __name__=='__main__':run(sys.argv[1])
