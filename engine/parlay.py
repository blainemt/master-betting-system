"""Conservative all-hit ticket construction; PARLAY_MATH_DEEP §§ T1,
Simultaneous-bet Kelly, Dabble / PrizePicks. All stakes and EVs are dollars.
"""
import math
import numpy as np
from scipy.optimize import minimize
from .sim import simulate, correlation_matrix
from .venue import parlay_payout


def size_portfolio(wins, payouts, bankroll, fractional_kelly=.25, day_exposure=0.):
    """Optimize joint scenario log wealth, then fraction and apply risk caps.

    wins: shared-scenario boolean matrix (draws, tickets). day_exposure is
    dollars already reserved; its unknown future payoff is not modeled.
    """
    wins = np.asarray(wins, bool); payouts = np.asarray(payouts, float)
    if (wins.ndim != 2 or not len(wins) or wins.shape[1] != len(payouts)
            or not np.isfinite(payouts).all() or np.any(payouts <= 1)
            or not math.isfinite(bankroll) or bankroll <= 0
            or not 0 < fractional_kelly <= 1 or not math.isfinite(day_exposure)
            or day_exposure < 0):
        raise ValueError('invalid joint sizing inputs')
    returns = wins*payouts-1
    # Aggregate identical win patterns to keep long-ticket optimization cheap.
    patterns, counts = np.unique(returns, axis=0, return_counts=True)
    weights = counts/len(returns)
    def objective(f):
        return -float(weights @ np.log1p(patterns@f))
    def gradient(f):
        return -(weights/(1+patterns@f)) @ patterns
    fit = minimize(objective, np.zeros(len(payouts)), jac=gradient,
                   bounds=[(0, .999)]*len(payouts), method='SLSQP',
                   constraints=[{'type': 'ineq', 'fun': lambda f: .999-f.sum(),
                                 'jac': lambda f: -np.ones_like(f)}],
                   options={'ftol': 1e-12, 'maxiter': 300})
    if not fit.success:
        raise RuntimeError(f'joint Kelly failed: {fit.message}')
    fractions = np.minimum(np.maximum(fit.x, 0)*fractional_kelly, .01)
    remaining = max(0., .03-day_exposure/bankroll)
    if fractions.sum() > remaining:
        fractions *= remaining/fractions.sum()
    stakes = bankroll*fractions
    return dict(stakes=stakes, expected_log_growth=-objective(fractions),
                expected_log_wealth=math.log(bankroll)-objective(fractions),
                expected_value_dollars=(returns@stakes).mean(),
                p_lose_all=float((~wins).all(axis=1).mean()))


def construct_ticket(candidates, bankroll, target_legs=10, k=1., fractional_kelly=.25,
                     day_exposure=0., n=200000, seed=0, correlations=None,
                     platform="kalshi", allow_longshot=False):
    """Greedy T1 additions ranked by feasible expected log dollar wealth.

    Candidates: dictionaries with calibrated p, uncertainty sd, decimal gross
    price, game/pid/team/opp/stat/sport and optional side. Prices must be actual
    multiplicative all-hit prices, not Dabble proxy decimals or Kalshi legs.
    Known correlation means a fitted rho exists for EVERY pair in a game
    once that game contributes >2 legs. Missing fits default to flagged zero.
    This is a greedy search, not a guarantee of global combinatorial optimum.
    """
    if target_legs not in (10, 12, 16):
        raise ValueError('target_legs must be 10, 12 or 16')
    if not math.isfinite(k) or k < 0:
        raise ValueError('nonnegative uncertainty haircut required')
    candidates = list(candidates)
    legs = [dict(l) for l in candidates]
    if not math.isfinite(bankroll) or bankroll <= 0 or not 0 < fractional_kelly <= 1 or not math.isfinite(day_exposure) or day_exposure < 0:
        raise ValueError('invalid bankroll/sizing inputs')
    def no_bet(reason):
        return dict(status='no bet', reason=reason, stake=0., expected_value_dollars=0., legs=[])
    if len(legs) < target_legs:
        return no_bet('insufficient candidates')
    for leg in legs:
        p, sd = float(leg['p']), float(leg['sd'])
        if not math.isfinite(p) or not 0 <= p <= 1 or not math.isfinite(sd) or sd < 0:
            raise ValueError('invalid calibrated probability/uncertainty')
        parlay_payout([leg['decimal']])
        if leg.get('game') is None:
            raise ValueError('game identity required')
        leg['p'] = max(0., p-k*sd)
    scenario = simulate(legs, n=n, seed=seed, correlations=correlations)
    stressed = simulate([dict(l, p=max(0., l['p']-.02)) for l in legs],
                         n=n, seed=seed, correlations=correlations)
    missing = {(i, j) for i, j, _ in scenario['missing_correlations']}
    chosen = []; remaining = set(range(len(legs)))
    active = np.ones(n, bool); payout = 1.; current_p = 1.
    for _ in range(target_legs):
        best = None
        for i in sorted(remaining):
            same = [j for j in chosen if legs[j]['game'] == legs[i]['game']]
            if len(same) >= 2:
                group = same+[i]
                if any((min(a,b), max(a,b)) in missing for a in group for b in group if a != b):
                    continue
            # A second representation of the same player/stat cannot be paid
            # as an independently priced extra leg without a combo quote.
            if any(legs[i].get('pid') is not None and legs[i].get('stat') is not None
                   and all(legs[i].get(c) == legs[j].get(c) for c in ('game', 'pid', 'stat')) for j in chosen):
                continue
            hit = active & scenario['hits'][:, i]
            prob = float(hit.mean()); new_payout = payout*legs[i]['decimal']
            if current_p <= 0 or prob/current_p * new_payout/payout <= 1:
                continue
            edge = prob*new_payout-1
            if edge <= 0:
                continue
            full = edge/(new_payout-1)
            fraction = min(full*fractional_kelly, .01, max(0., .03-day_exposure/bankroll))
            growth = prob*np.log1p(fraction*(new_payout-1)) + (1-prob)*np.log1p(-fraction)
            if best is None or growth > best[0]:
                best = (growth, i, hit, prob, new_payout)
        if best is None:
            return no_bet('no positive-EV T1 addition under p_lower')
        _, i, active, current_p, payout = best
        chosen.append(i); remaining.remove(i)
    from engine.leg_floor import check_slip
    # This API defines p as calibrated selected-outcome Model, before sd stress.
    if check_slip([dict(candidates[i],model_probability=candidates[i]['p']) for i in chosen],
                  platform,allow_longshot=allow_longshot):
        return no_bet('Leg floor guard')
    sizing = size_portfolio(active[:, None], [payout], bankroll, fractional_kelly, day_exposure)
    stake = float(sizing['stakes'][0])
    if stake <= 0 or current_p*payout <= 1:
        return no_bet('nonpositive EV or exhausted day exposure')
    stress_p = float(stressed['hits'][:, chosen].all(axis=1).mean())
    ev = stake*(current_p*payout-1)
    return dict(status='bet', legs=[candidates[i] for i in chosen],
                p_lower=[legs[i]['p'] for i in chosen], stake=stake, payout=payout,
                p_win=current_p, p_lose_all=1-current_p, expected_value_dollars=ev,
                expected_log_growth=sizing['expected_log_growth'],
                expected_log_wealth=sizing['expected_log_wealth'],
                stressed_p_win=stress_p, stressed_ev_dollars=stake*(stress_p*payout-1),
                ev_sensitivity_dollars=stake*(stress_p-current_p)*payout,
                missing_correlations=scenario['missing_correlations'],
                psd_repaired=scenario['psd_repaired'])
