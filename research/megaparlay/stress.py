"""Synthetic construction stress, clearly separate from observed OOS evidence."""
from collections import Counter
import argparse
from pathlib import Path
import sys
import math
import numpy as np
from scipy.special import ndtri

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import HERE,write,now
from research.megaparlay.build import SLOTS,solve,ticket_metrics


def run(out=None):
    rows=[dict(ticker='SYNTHETIC-'+str(i),game_id='SYNTHETIC-GAME-'+str(i),game=str(i),
          p=.95,price=.90,start_utc='2099-01-01T00:00:00Z') for i in range(140)]
    tickets=[];prior={};used=Counter()
    for tag,target,upper in SLOTS:
        pair=tag.split('_')[0];prev=prior.get(pair,[]) if tag.endswith('_B') else []
        legs,info=solve(rows,target,upper,prev,used)
        if legs is None:raise ValueError('Synthetic abundant-supply fixture unexpectedly infeasible')
        tickets.append((tag,legs));prior[pair]=[r['ticker'] for r in legs];used.update(prior[pair])
    rng=np.random.default_rng(20261105);n=100000;scenarios=[]
    ids={r['ticker']:i for i,r in enumerate(rows)}
    for true_p in (.95,.92,.87):
        for rho in (0.,.05):
            # Correlation of Gaussian latent game shocks, not binary correlation.
            hits=Counter();sizes=Counter();any_cash=0;profitable=0;net=0.
            for offset in range(0,n,5000):
                count=min(5000,n-offset);z=rng.standard_normal((count,len(rows)))
                if rho:z=math.sqrt(1-rho)*z+math.sqrt(rho)*rng.standard_normal((count,1))
                wins=z<ndtri(true_p);cash=[];pay=np.zeros(count)
                for tag,legs in tickets:
                    hit=np.all(wins[:,[ids[r['ticker']] for r in legs]],axis=1);cash.append(hit)
                    hits[tag]+=int(hit.sum());pay+=hit*.80/math.prod(r['price'] for r in legs)
                for size in (20,40,60,100):sizes[size]+=int(np.all(wins[:,:size],axis=1).sum())
                any_cash+=int(np.logical_or.reduce(cash).sum());profitable+=int((pay>4).sum());net+=float((pay/4-1).sum())
            scenarios.append(dict(true_leg_p=true_p,latent_common_shock_correlation=rho,simulations=n,
               ticket_hit_rates={tag:hits[tag]/n for tag,_ in tickets},
               fixed_length_hit_rates={str(size):sizes[size]/n for size in (20,40,60,100)},
               at_least_one_cash=any_cash/n,profitable_portfolio=profitable/n,average_net_roi=net/n))
    result=dict(created_at=now(),status='synthetic_only_not_observed_evidence',
        assumed_model_p=.95,assumed_native_ask=.90,assumed_execution_retention=.80,
        construction=[dict(tag=tag,**ticket_metrics(legs)) for tag,legs in tickets],scenarios=scenarios,
        interpretation='Tests abundant independent supply and shared misspecification. It does not create or certify a real opportunity.',
        note='Positive dependence can increase all-win tail mass while clustering losses; calibration and fees are still required.')
    write(Path(out) if out else HERE/'synthetic_stress.json',result)
    print('Synthetic construction',[(tag,len(legs)) for tag,legs in tickets],flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out');run(ap.parse_args().out)
