"""Deterministic finite-horizon simulations. Scenarios, never trade sizing advice.

Deposits are explicit hypothetical cash additions, never counted as profit.
Return draws include fees through the all-in cost. Capital is reserved for a
whole daily batch; proceeds cannot fund another unsettled bet in that batch.
"""
import math
import numpy as np
from common import save, load, csvout, cost, wilson

def simulate(p, entry, fraction, deposit=0, monthly=0, days=365, bets=10,
             paths=5000, cap=100, common_day_shock=False, per_bet_cap=.01,
             slate_cap=.10, stake_p=None):
    rng=np.random.default_rng(20261104)
    start=.8936+deposit
    b=np.full(paths,start);peak=b.copy();maxdd=np.zeros(paths)
    hit={v:np.full(paths,-1) for v in [1000,10000,100000,1000000]}
    ruin=np.zeros(paths,dtype=bool);trades=np.zeros(paths)
    estimate=p if stake_p is None else stake_p
    k=max(0,(estimate-entry)/(1-entry));f=k*fraction
    # Fraction is of bankroll cash at risk. At $0.89, a one-contract $0.90 bet
    # cannot fit; a minimum does not override the strategy's risk cap.
    for d in range(days):
        if monthly and d>0 and d%30==0:
            b+=monthly;peak+=monthly # deposits should not repair past drawdown
        dollars=np.minimum(np.minimum(b*f,per_bet_cap*b),cap)
        n=np.floor(dollars/entry)
        n=np.minimum(n,np.floor(slate_cap*b/(bets*entry)))
        n=np.maximum(n,0)
        if common_day_shock:
            # Fixed 2-state stress, probabilities adjusted to retain same p.
            bad=rng.random(paths)<.10
            low=max(0,p-.20);high=min(1,(p-.1*low)/.9)
            ps=np.where(bad,low,high)
        else:ps=p
        wins=rng.binomial(bets,ps,size=paths)
        b+=n*(wins-bets*entry)
        trades+=bets*(n>0)
        peak=np.maximum(peak,b)
        maxdd=np.maximum(maxdd,1-b/np.maximum(peak,1e-12))
        ruin|=b<entry
        for target,first in hit.items():first[(first<0)&(b>=target)]=d+1
    deposited=deposit+monthly*((days-1)//30)
    return dict(p=p,staking_probability_estimate=estimate,per_bet_cash_cap=per_bet_cap,slate_cash_cap=slate_cap,allin_cost=entry,roi_per_dollar=p/entry-1,return_variance=p*(1-p)/entry**2,
        kelly=f'quarter={fraction}' if fraction==.25 else f'fraction={fraction}',full_kelly_cash_fraction=k,
        initial_deposit=deposit,monthly_deposit=monthly,total_deposits=deposited,days=days,bets_per_day=bets,paths=paths,
        common_day_shock=common_day_shock,daily_market_dollar_cap_per_bet=cap,
        final_p05_p50_p95=np.quantile(b,[.05,.5,.95]).tolist(),median_profit_ex_deposits=float(np.median(b)-.8936-deposited),
        operational_ruin_probability=float(ruin.mean()),probability_50pct_drawdown=float((maxdd>=.5).mean()),
        median_max_drawdown=float(np.median(maxdd)),mean_placed_bets=float(trades.mean()),
        chance_ever_reach={str(t):float((v>=0).mean()) for t,v in hit.items()})

def main():
    lo=wilson(160,165)[0]
    # No promoted strategy has a measured positive executable edge. These
    # hypothetical prices price the measured marginal live outcomes explicitly.
    scenarios=[('live_point_at_90',160/165,cost(.90)),('live_lower_at_90',lo,cost(.90)),
               ('live_lower_at_95',lo,cost(.95)),('no_edge_at_55',cost(.55),cost(.55)),
               ('hypothetical_3pct_net',cost(.55)*1.03,cost(.55))]
    rows=[]
    for name,p,entry in scenarios:
        for dep,monthly in [(0,0),(100,0),(100,100),(1000,100)]:
            for frac in [.25,1.]:
                for shock in [False,True]:
                    # 165 selected rebound games / 42 historical dates ~=4/day
                    # before any exact price gate. Ten/day is only a hypothetical
                    # diversified ordinary-singles comparator.
                    rows.append(dict(scenario=name,**simulate(p,entry,frac,dep,monthly,bets=4 if name.startswith('live') else 10,common_day_shock=shock)))
    csvout('bankroll_scenarios.csv',rows);save('bankroll_scenarios.json',rows)
    misspec=[]
    for actual in [160/165,lo,.90,.88]:
        for frac in [.25,1.]:
            for perbet,slate in [(.01,.10),(1.,1.)]:
                misspec.append(dict(scenario='probability_estimation_error',**simulate(actual,cost(.9),frac,100,0,bets=4,
                    stake_p=160/165,per_bet_cap=perbet,slate_cap=slate,common_day_shock=True)))
    save('probability_error_stress.json',misspec)
    theory=[]
    for p in [.85,.90,.95,.97]:
        for n in [2,5,10,20,40]:
            theory.append(dict(leg_p=p,legs=n,independent_ticket_hit=p**n,expected_misses=n*(1-p)))
    parlay=dict(table=theory,per_leg_for_40_ticket_90=.90**(1/40),per_leg_for_40_ticket_95=.95**(1/40),
         fifty_pct_loss_run_1000x=math.log(.5)/math.log(1-.001),
         fair_max_payout_multiple_at_90pct_ticket=1/.90,
         explanation='A 90% winning 250x ticket would return 225 dollars per dollar in expectation. Such prices imply enormous mispricing, not a consequence of choosing many 90% legs.')
    save('parlay_math.json',parlay)
    # Required turnover, no compounding fairy tale. Stakes here mean total
    # bankroll, at 10% deployed/day and one completed settlement cycle/day.
    ceiling=[]
    for bankroll in [1000,10000,100000]:
        for roi in [.01,.03,.05]:
            for capacity in [0,100,1000,10000]:
                turn=min(.1*bankroll,capacity)
                ceiling.append(dict(bankroll=bankroll,net_roi=roi,proven_or_scenario_capacity_per_day=capacity,daily_stake=turn,
                    expected_daily_profit=roi*turn,expected_250_day_profit=250*roi*turn))
    csvout('scale_ceiling.csv',ceiling)
    targets=[]
    for profit in [1000,100000,1000000]:
        for roi in [.01,.03,.05]:targets.append(dict(target_profit=profit,net_roi=roi,required_cumulative_stake=profit/roi,daily_stake_for_250_days=profit/(roi*250)))
    csvout('required_turnover.csv',targets)
    save('bankroll_method.json',dict(seed=20261104,paths=5000,horizon=365,min_contracts=1,per_bet_cash_cap=.01,slate_cash_cap=.10,
        market_capacity_scenario=100,actual_current_cash=.8936,measured_profitable_executable_strategy=None,
        deposits_are_scenarios=True,promoted_allocation=0,note='Operational ruin means inability to buy one contract. Fractional contracts, if supported, could lower minimum size but do not create edge. No borrowing, no assumed same-slate capital recycling. Stress includes positive same-day dependence; real tail risk remains unknown.'))

if __name__=='__main__':main()
