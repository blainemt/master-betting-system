"""Conditional bankroll stress tests, never a claim of measured betting edge."""
from lab import *

POLICIES = ['quarter_kelly','tenth_kelly','half_kelly','full_kelly','one_percent',
            'fixed_dime','fixed_dollar','three_percent_day_cap',
            'uncertainty_lower','protect_half_winnings','halve_after_drawdown','evidence_gate']


def run():
    save('bankroll_spec.json',dict(
        starting_bankroll=10., nights=90, paths=10000, gross_multiple=500.,
        fee='Illustrative general taker: 0.07*C*P*(1-P); integer contracts; series-specific receipts still required.',
        true_probabilities='0.8x,1.0x,1.2x the fee-adjusted break-even probability. These are assumptions, not estimates.',
        sizing_estimate='1.2x fee-adjusted break-even, deliberately held fixed to expose estimation risk.',
        evidence_gate='Zero stake unless measured net-return/CLV lower bounds and joint calibration pass; they do not pass here.',
        ruin='Active cash plus protected winnings below $1; no new deposits.',
        independence='Hypothetical independent future tickets. Historical overlapping tickets are NOT resampled independently.'))
    gross = 500.
    price = 1/gross
    fee = .07*price*(1-price)
    unit_cost = math.ceil((price+fee)*10000-1e-10)/10000
    multiple = 1/unit_cost
    sizing_p = 1.2/multiple
    full = max(0.,(sizing_p*multiple-1)/(multiple-1))
    rng = np.random.default_rng(SEED)
    uniforms = rng.random((10000,90))
    output = []
    for edge in [.8,1.,1.2]:
        actual_p = edge/multiple
        hits = uniforms < actual_p
        for policy in POLICIES:
            cash = np.full(10000,10.)
            vault = np.zeros(10000)
            peak = cash.copy()
            drawdown = np.zeros(10000)
            placed = np.zeros(10000,int)
            for night in range(90):
                fraction = {'quarter_kelly':.25,'tenth_kelly':.1,'half_kelly':.5,
                            'full_kelly':1.}.get(policy,.25)
                stake = cash*full*fraction
                if policy=='one_percent':
                    stake = .01*cash
                if policy=='fixed_dime':
                    stake = np.full(10000,.1)
                if policy=='fixed_dollar':
                    stake = np.full(10000,1.)
                if policy=='three_percent_day_cap':
                    stake = np.minimum(stake,.03*cash)
                if policy=='uncertainty_lower':
                    lower = max(0.,sizing_p-.002)
                    stake = cash*.25*max(0.,(lower*multiple-1)/(multiple-1))
                if policy=='evidence_gate':
                    stake[:] = 0.
                if policy=='halve_after_drawdown':
                    stake *= np.where(cash+vault<.8*peak,.5,1.)
                # Floor to an affordable whole contract, never round up a
                # suggested stake past the strategy's risk allowance.
                quantity = np.floor(np.minimum(stake,cash)/unit_cost)
                cost = quantity*unit_cost
                cash -= cost
                payout = quantity*hits[:,night]
                cash += payout
                if policy=='protect_half_winnings':
                    protect = np.maximum(0,payout-cost)*.5
                    cash -= protect
                    vault += protect
                placed += quantity>0
                total = cash+vault
                peak = np.maximum(peak,total)
                drawdown = np.maximum(drawdown,1-total/peak)
            wealth = cash+vault
            output.append(dict(id='R'+str(POLICIES.index(policy)+1).zfill(2),
                policy=policy,true_edge_assumption=edge-1,actual_p=actual_p,
                fee_adjusted_multiple=multiple,starting_cash=10.,
                expected_final=float(wealth.mean()),median_final=float(np.median(wealth)),
                final_p05=float(np.quantile(wealth,.05)),final_p95=float(np.quantile(wealth,.95)),
                p_below_one=float(np.mean(wealth<1)),p_losing_half=float(np.mean(wealth<5)),
                mean_max_drawdown=float(drawdown.mean()),mean_tickets=float(placed.mean()),
                status='CONDITIONAL_SIMULATION',not_measured_edge=True))
    save('bankroll_results.json',dict(simulations=output,deployable_stake_now=0.,
        reason='No demonstrated positive net edge or calibrated joint model. No deposit, wager or order was made.',
        stake_ladder=[
            dict(level='start',bankroll=10,stake='0 until evidence gates pass'),
            dict(level='after $100-$200 hit',stake='protect half winnings; apply quarter Kelly with 1% ticket and 3% daily caps; do not auto-jump to $5-$10'),
            dict(level='$5 stake',minimum_bankroll_at_one_percent_cap=500),
            dict(level='$10 stake',minimum_bankroll_at_one_percent_cap=1000),
            dict(level='large stakes',stake='new liquidity/slippage capacity proof and independent net-return/CLV confidence bounds at every step')]))
    table_csv('bankroll_tests.csv',output)
    print('wrote',len(output),'conditional simulations; evidence-gated stake $0',flush=True)


if __name__=='__main__':
    run()
