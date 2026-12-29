"""Evidence-linked hypothetical 100x/16-leg stress, never a ticket forecast.

Each synthetic ticket draws one uncertain hit rate, then independent physical
game outcomes given that rate. Empirical selected packets are incomplete and
mixed-version; this is sensitivity analysis, not calibrated future hit chance.
"""
import argparse
from collections import defaultdict
import math
from pathlib import Path
import sys
import numpy as np
from scipy.special import betaln

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import ROOT,digest,now,read,wilson,write

SOURCE=ROOT/'research/overnight_nov3/megaparlay_round_2/offered_selection_final/selected.json.gz'
POLICIES=('challenger_max_p','challenger_max_log_edge','challenger_guarded_log_edge','challenger_stable_low_rung')


def stress(rows,legs,seed,simulations=100_000):
    if simulations < 100_000:raise ValueError('At least 100,000 parameter/outcome simulations required')
    if not rows or not 1<=legs<=101:raise ValueError('Nonempty evidence and 1..101 legs required')
    n=len(rows);w=sum(r['y'] for r in rows)
    p=w/n;model_geo=math.exp(sum(math.log(r['p']) for r in rows)/n)
    rng=np.random.default_rng(seed)
    # Jeffreys is a stated scenario prior, never a substitute for date-cluster
    # certification. Sharing one p across all legs retains parameter uncertainty.
    alpha,beta=w+.5,n-w+.5
    rates=rng.beta(alpha,beta,size=simulations)
    cash=rng.binomial(legs,rates)==legs
    analytic=math.exp(betaln(alpha+legs,beta)-betaln(alpha,beta))
    groups=defaultdict(lambda:[0,0])
    for r in rows:
        groups[r['date']][0]+=r['y'];groups[r['date']][1]+=1
    dates=np.array(list(groups.values()),dtype=np.float64)
    indices=rng.integers(0,len(dates),size=(10_000,len(dates)))
    draws=dates[indices].sum(1)
    date_rates=draws[:,0]/draws[:,1]
    lo,hi=wilson(w,n)
    return dict(legs=legs,games_in_reference=n,wins_in_reference=w,reference_dates=len(dates),
        stated_geometric_mean=model_geo,observed_rate=p,wilson95=[lo,hi],
        raw_model_independence_scenario=model_geo**legs,
        observed_rate_independence_scenario=p**legs,
        wilson_endpoint_power_sensitivity=[lo**legs,hi**legs],
        date_bootstrap_power_sensitivity=np.quantile(date_rates**legs,[.025,.5,.975]).tolist(),
        date_bootstrap_warning='Whole dates resampled; not a future ticket confidence interval. All-win or few-date samples can collapse.',
        jeffreys_shared_parameter=dict(simulations=simulations,seed=seed,alpha=alpha,beta=beta,
            simulated_cash_rate=float(cash.mean()),analytic_cash_rate=analytic,
            conditional_probability_quantiles=np.quantile(rates**legs,[.025,.5,.975]).tolist(),
            interpretation='Hypothetical exchangeable new games conditional on one shared uncertain rate. IID Bernoulli likelihood ignores date dependence; this prior-dependent result is not deployment evidence.'),
        p_per_leg_needed_for_90_percent_ticket=.9**(1/legs),certified=False)


def run(out,source=SOURCE):
    write(Path(out)/'protocol.json',dict(marker='megaparlay_round_3',recorded_at=now(),
        policies=list(POLICIES),scope='NBA both sides, separately by venue and policy. Never pool overlapping policies.',
        target=100,retention=.70,maximum_legs=101,simulations_per_cell=100_000,
        price='Geometric mean of actual selected asks, replicated across hypothetical independent games. No actual offered ticket or maker quote.',
        dabble='16 hypothetical legs; no payout, same-player/team feasibility or entry structure inferred.',
        promotion='No model fitting or promotion. Reference data are already inspected and mixed-version.',
        source_sha256=digest(source),code_sha256=digest(__file__)))
    source_rows=read(source);cells=[]
    for venue in ('Kalshi','Dabble'):
        for i,policy in enumerate(POLICIES):
            rr=[r for r in source_rows if (r['venue'],r['sport'],r['side_scope'],r['policy'])==(venue,'nba','both',policy)]
            if not rr:continue
            if len({r['gid'] for r in rr})!=len(rr):raise ValueError('Repeated physical game in reference cell')
            ask=None;legs=16
            if venue=='Kalshi':
                ask=math.exp(sum(math.log(r['price']) for r in rr)/len(rr))
                legs=math.ceil(math.log(100/.70)/(-math.log(ask)))
            cell=dict(venue=venue,policy=policy,reference_source=str(source),geometric_ask=ask,
                target_feasible_with_101_legs=legs<=101)
            if legs<=101:
                cell.update(stress(rr,legs,20261105+100*(venue=='Dabble')+i))
                if ask is not None:
                    cell.update(posted_multiple=ask**(-legs),retention70_multiple=.70*ask**(-legs),
                        observed_rate_gross_return_scenario=.70*(sum(r['y'] for r in rr)/len(rr)/ask)**legs,
                        raw_model_gross_return_scenario=.70*math.exp(sum(math.log(r['p']/r['price']) for r in rr)/len(rr)*legs))
            cells.append(cell)
    result=dict(marker='megaparlay_round_3',cells=cells,promoted=False,certified=0,orders=0,rfqs=0,
        interpretation='All probabilities are conditional sensitivity scenarios. No honest current-ticket chance, measured ROI or independent-policy sample is claimed.')
    write(Path(out)/'results.json',result)
    for c in cells:
        print({k:c[k] for k in ('venue','policy','legs','games_in_reference','observed_rate','raw_model_independence_scenario','observed_rate_independence_scenario') if k in c},flush=True)
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',required=True)
    a=ap.parse_args();run(a.out)
