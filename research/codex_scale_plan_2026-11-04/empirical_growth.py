"""Empirical cash-growth and flat<redacted> loss stress; no assumed positive edge."""
import numpy as np
import pandas as pd
from common import HERE, load, save

def stress(returns,deposit,monthly,paths=4000,days=365):
    rng=np.random.default_rng(20261104)
    b=np.full(paths,.8936+deposit);ruin=b<1
    for day in range(days):
        if day>0 and day%30==0:b+=monthly
        for _ in range(10):
            active=b>=1
            draw=returns[rng.integers(0,len(returns),size=paths)]
            b+=active*draw # fixed $1 all-in stake, sampled dollars returned per dollar
            ruin|=b<1
    deposits=deposit+monthly*((days-1)//30)
    return dict(initial_deposit=deposit,monthly=monthly,total_deposits=deposits,
        final_p05_p50_p95=np.quantile(b,[.05,.5,.95]).tolist(),median_profit_ex_deposits=float(np.median(b)-.8936-deposits),
        probability_ever_below_one_dollar=float(ruin.mean()),paths=paths,days=days,attempted_tickets_per_day=10,
        note='Adverse historical resampling stress, not a future probability forecast. All tickets equally likely; correlated tickets and regime changes make iid resampling optimistic. Stops when cash cannot fund $1. Deposits can restart it.')

def main():
    tickets=load('kalshi_tickets.json');actual=np.array([t['pnl']/t['stake'] for t in tickets])
    models=pd.read_csv(HERE/'matched_model_decisions.csv.gz')
    summaries=[]
    populations=[('all_real_tickets',actual)]
    for threshold in [0,.02,.05]:
        r=models[(models.model_edge>=threshold)&models.y.isin([0,1])]
        populations.append((f'model_{threshold}',(r.y/r.allin-1).to_numpy()))
    for name,returns in populations:
        # E log(1+fR) is concave. A nonpositive derivative E[R] at zero
        # proves the nonnegative Kelly optimum is zero.
        mean=float(returns.mean());var=float(returns.var(ddof=1))
        summaries.append(dict(population=name,n=len(returns),mean_equal_dollar_return=mean,return_variance=var,
            measured_kelly=0 if mean<=0 else None,quarter_kelly=0 if mean<=0 else None,
            with_no_deposits_365_day_bankroll=.8936 if mean<=0 else None,
            risk_of_loss_if_hold_cash=0,reason='Concavity and nonpositive empirical E[R] imply cash is the empirical log-growth optimum.'))
    save('empirical_growth.json',dict(kelly_results=summaries,flat_one_dollar_repeat_loss_stress=[
        stress(actual,0,0),stress(actual,100,0),stress(actual,100,100),stress(actual,1000,0)]))

if __name__=='__main__':main()
