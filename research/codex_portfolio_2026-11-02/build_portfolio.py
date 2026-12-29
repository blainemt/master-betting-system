#!/usr/bin/env python3
"""Offline, paper-only portfolio builder. No network, RFQs, orders or credentials.

Input JSON: {"legs": [...], "quotes": [...]}. Each leg needs ticker, side, ask,
model_p, game, player and preferably team/participant. Calibrate against tickets.json
strictly before --as-of, or provide calibrated_p and calibration_evidence per leg.
Quotes are optional actual quotes for EXACT selected ticker/side sets; without
them all prices and all suggested stakes are explicitly hypothetical.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import ndtr, ndtri

VERSION = 'portfolio-paper-v1'


def stamp(value):
    if not isinstance(value, str):
        return None
    try:
        d = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return d.astimezone(timezone.utc) if d.tzinfo else None
    except ValueError:
        return None


def identity(l):
    return l['ticker'] + ':' + l.get('side', 'yes')


def player_key(l):
    if any(token in l.get('series', l['ticker'].split('-')[0]) for token in ('GAME', 'SPREAD', 'TOTAL')):
        # A generic title such as "Over 3.5 goals" is not the same participant
        # across games. One game-line family also prevents opposite/nested rungs
        # on that same game being counted as distinct players in one ticket.
        return 'game-line:' + l['ticker'].rsplit('-', 1)[0]
    return str(l.get('participant') or l.get('player') or l['ticker'])


def game_key(l):
    # Include the ticker's event date: the same matchup on another day is distinct.
    part = l['ticker'].split('-')[1]
    return part


def valid_probability(value):
    return isinstance(value, (float, int)) and math.isfinite(value) and 0 <= value <= 1


def historical_rows(tickets, cutoff):
    """One outcome per ticker/side/mode, no duplicate ticket appearances."""
    rows = {}
    for t in sorted(tickets, key=lambda t: (t['date'], t['id'])):
        for l in t['legs']:
            settled = stamp(l.get('settlement_ts'))
            if l.get('y') not in (0, 1) or not settled or settled >= cutoff:
                continue
            if not valid_probability(l.get('model_p')):
                continue
            k = (identity(l), l['mode'])
            rows.setdefault(k, l)
    return list(rows.values())


def calibrate(legs, history, cutoff):
    """Past-only hierarchical residual shrinkage; not a claim of OOS validation.

    Start with raw p capped at .97, subtract a conservative 3pp prior bias.
    Sport/mode residual bias shrinks toward that prior (40 pseudo-observations);
    series bias shrinks toward sport/mode (30). No current-day labels are used.
    """
    past = historical_rows(history, cutoff)
    broad, narrow = defaultdict(list), defaultdict(list)
    for l in past:
        broad[(l['league'], l['mode'])].append(l)
        narrow[(l['series'], l['mode'])].append(l)
    out = []
    for source in legs:
        l = dict(source)
        if valid_probability(l.get('calibrated_p')) and l.get('calibration_evidence'):
            p = float(l['calibrated_p'])
            evidence = dict(method='supplied', reference=l['calibration_evidence'])
        elif valid_probability(l.get('model_p')):
            b = broad[(l['league'], l['mode'])]
            n = narrow[(l['series'], l['mode'])]
            bias = (1.2 + sum(x['model_p'] - x['y'] for x in b)) / (40 + len(b))
            bias = (30 * bias + sum(x['model_p'] - x['y'] for x in n)) / (30 + len(n))
            p = float(np.clip(min(l['model_p'], .97) - bias, .01, .98))
            evidence = dict(method='past_only_residual_shrinkage', cutoff=cutoff.isoformat(),
                            sport_mode_n=len(b), series_mode_n=len(n), bias=bias)
        else:
            l.update(p_cal=None, calibration=dict(method='missing_model'))
            out.append(l)
            continue
        l.update(p_cal=float(np.clip(p, .01, .98)), calibration=evidence)
        out.append(l)
    return out


def latent_outcomes(legs, samples=12000, rho_game=.15, seed=20261102,
                    rho_player=.25, rho_slate=.02):
    """Gaussian factor stress model, sharing each ticker across all tickets.

    YES/NO on one ticker are exact complements. All series on one player share
    a player factor. The model cannot establish causal correlation from 7 dates.
    The report fits a shrunk game moment and also runs independent/high-rho cases.
    """
    rng = np.random.default_rng(seed)
    games = {g: i for i, g in enumerate(sorted({game_key(l) for l in legs}))}
    players = {p: i for i, p in enumerate(sorted({player_key(l) for l in legs}))}
    tickers = {t: i for i, t in enumerate(sorted({l['ticker'] for l in legs}))}
    slate = rng.standard_normal((samples, 1))
    gf = rng.standard_normal((samples, len(games)))
    pf = rng.standard_normal((samples, len(players)))
    tf = rng.standard_normal((samples, len(tickers)))
    if rho_game + rho_player + rho_slate >= 1 or min(rho_game, rho_player, rho_slate) < 0:
        raise ValueError('Invalid factor variances')
    z = (math.sqrt(rho_slate)*slate
         + math.sqrt(rho_game)*gf[:, [games[game_key(l)] for l in legs]]
         + math.sqrt(rho_player)*pf[:, [players[player_key(l)] for l in legs]]
         + math.sqrt(1-rho_game-rho_player-rho_slate)*tf[:, [tickers[l['ticker']] for l in legs]])
    p_yes = np.array([l['p_cal'] if l.get('side', 'yes') == 'yes' else 1-l['p_cal'] for l in legs])
    yes = z < ndtri(p_yes)
    return np.column_stack([yes[:, i] if l.get('side', 'yes') == 'yes' else ~yes[:, i]
                            for i, l in enumerate(legs)])


def wheel(n, count, size, seed=20261102):
    """Balanced covering wheel: every leg occurs floor/ceil(T*k/N) times.

    Outcome-blind. T >= 2 and k <= N; duplicate tickets are suppressed.
    A single failure kills at most ceil(T*k/N) tickets. No perfect coverage
    is promised for more failures; coverage_certificate measures that.
    """
    if not 0 < size <= n or count <= 0:
        raise ValueError('Invalid wheel dimensions')
    if size == n:
        return [tuple(range(n))]
    count = min(count, math.comb(n, size))
    rng = np.random.default_rng(seed)
    total = count*size
    for _ in range(100):
        remaining = np.full(n, total//n)
        remaining[rng.permutation(n)[:total % n]] += 1
        tickets = []
        for _ in range(count):
            # Bipartite degree construction. Prefer highest remaining degree;
            # random ties avoid repeating a disjoint partition every third row.
            order = sorted(range(n), key=lambda i: (-remaining[i], rng.random()))
            ticket = tuple(sorted(order[:size]))
            if remaining[list(ticket)].min() <= 0 or ticket in tickets:
                break
            remaining[list(ticket)] -= 1
            tickets.append(ticket)
        if len(tickets) == count and remaining.sum() == 0:
            return tickets
    raise ValueError('Could not construct a distinct balanced wheel')


def matrix_for(tickets, n):
    a = np.zeros((len(tickets), n), dtype=float)
    for i, t in enumerate(tickets):
        a[i, list(t)] = 1
    return a


def coverage_certificate(tickets, n, max_failures=3):
    """Exact worst case over every 1/2/3 failed-leg subset (outcome-independent)."""
    masks = [sum(1 << i for i, t in enumerate(tickets) if l in t) for l in range(n)]
    full = (1 << len(tickets)) - 1
    answer = {}
    if not tickets:
        return answer
    for b in range(1, min(n, max_failures)+1):
        survivors = []
        for failed in itertools.combinations(range(n), b):
            dead = 0
            for l in failed:
                dead |= masks[l]
            survivors.append(len(tickets) - (dead & full).bit_count())
        answer[str(b)] = dict(min_survivors=min(survivors),
                              fraction_sets_with_a_survivor=sum(x > 0 for x in survivors)/len(survivors),
                              tested_failure_sets=len(survivors))
    return answer


def modeled_multipliers(legs, tickets, maker_ratio=.8, fee_rate=.07):
    """Posted=1/prod(selected asks), maker=ratio*posted; net fee approximation.

    Actual quote fields override this in quote_multipliers. The fee is a
    sensitivity, proportional for tiny fractional research stakes; not a fee
    schedule or executable unit-count/fee-rounding guarantee.
    """
    posted = np.array([1/math.prod(legs[i]['ask'] for i in t) for t in tickets])
    # A haircut on a 1.05x posted ticket can imply an impossible >$1 price.
    # Bound the conditional fill model at 99.99 cents; availability is unknown.
    # The effective haircut is consequently smaller on these very short combos.
    price = np.minimum(.9999, 1/(posted*maker_ratio))
    net = 1/(price + fee_rate*price*(1-price))
    return posted, net


def quote_multipliers(legs, tickets, quotes, maker_ratio=.8, fee_rate=.07):
    posted, net = modeled_multipliers(legs, tickets, maker_ratio, fee_rate)
    sources = ['modeled_maker_ratio']*len(tickets)
    mapping = {}
    for q in quotes:
        if q.get('legs') and q.get('yes_price'):
            mapping[frozenset(identity(l) for l in q['legs'])] = q
    for j, t in enumerate(tickets):
        q = mapping.get(frozenset(identity(legs[i]) for i in t))
        if not q:
            continue
        price = float(q['yes_price'])
        fee_per_contract = float(q.get('fee_per_contract', 0))
        if not (0 < price < 1 and fee_per_contract >= 0):
            raise ValueError('Invalid actual quote')
        if q.get('fee_per_contract') is None:
            # A quoted price alone does not establish fees: retain the stress fee.
            fee_per_contract = fee_rate*price*(1-price)
        net[j] = 1/(price+fee_per_contract)
        sources[j] = 'supplied_exact_quote'
    return posted, net, sources


def measure(legs, tickets, weights, multiples, scenarios, budget=4.5, bankroll=100):
    weights = np.asarray(weights)
    if not (0 < budget < bankroll):
        raise ValueError('Require 0 < budget < bankroll for finite log-growth')
    hit = np.column_stack([scenarios[:, list(t)].all(axis=1) for t in tickets])
    returns = hit*(weights*multiples)
    ret = returns.sum(axis=1)-weights.sum()
    used = weights > 1e-9
    a = matrix_for(tickets, len(legs))
    exposure = a.T @ weights
    return dict(p_any=float(hit[:, used].any(axis=1).mean()) if used.any() else 0.,
                p_profit=float((ret > 0).mean()), expected_roi=float(ret.mean()),
                expected_log_growth=float(np.log1p(budget/bankroll*ret).mean()),
                p_full_loss=float((ret <= -weights.sum()+1e-10).mean()),
                return_quantiles={str(q): float(np.quantile(ret, q)) for q in [.05, .5, .95]},
                max_leg_stake_exposure=float(exposure.max()) if len(exposure) else 0.,
                ticket_joint_probabilities=hit.mean(axis=0).tolist())


def optimize_weights(legs, tickets, multiples, scenarios, budget, bankroll, cap=.4):
    """Maximize scenario mean log wealth, enforcing dollar exposure constraints."""
    nt = len(tickets)
    hits = np.column_stack([scenarios[:, list(t)].all(axis=1) for t in tickets])
    returns = hits*multiples-1
    f = budget/bankroll
    a = matrix_for(tickets, len(legs))
    # Stake exposure is also capped per player across all of their markets.
    by_player = defaultdict(set)
    for j, t in enumerate(tickets):
        for i in t:
            by_player[player_key(legs[i])].add(j)
    pa = np.zeros((len(by_player), nt))
    for i, indices in enumerate(by_player.values()):
        pa[i, list(indices)] = 1
    constraints = [dict(type='eq', fun=lambda w: w.sum()-1),
                   dict(type='ineq', fun=lambda w: cap-a.T@w),
                   dict(type='ineq', fun=lambda w: cap-pa@w)]
    # Minimum ticket allocation makes P(any) meaningful; maximum avoids one anchor.
    low, high = .5/nt, min(.2, 2/nt)
    initial = np.ones(nt)/nt
    def objective(w):
        return -np.log1p(f*(returns@w)).mean()
    def jac(w):
        wealth = 1 + f*(returns@w)
        return -(f*returns/wealth[:, None]).mean(axis=0)
    result = minimize(objective, initial, jac=jac, method='SLSQP',
                      bounds=[(low, high)]*nt, constraints=constraints,
                      options=dict(maxiter=120, ftol=1e-10))
    w = result.x
    feasible = (result.success and abs(w.sum()-1) < 1e-6
                and (a.T@w <= cap+1e-6).all() and (pa@w <= cap+1e-6).all())
    return (w if feasible else None), dict(success=bool(feasible), message=str(result.message))


def safe_candidate_wheels(legs, count, size, cap=.4, trials=30, seed=20261102):
    """Sample balanced exposure designs; forbid repeated players in each ticket.

    Sampling is outcome-blind. Infeasible wheels are rejected, never relaxed.
    """
    n = len(legs)
    limit = math.floor(cap*count + 1e-9)
    players_in_pool = {player_key(l) for l in legs}
    if size*count > limit*n or size*count > limit*len(players_in_pool):
        return []
    rng = np.random.default_rng(seed)
    designs = []
    for trial in range(trials):
        uses = np.zeros(n, dtype=int)
        player_uses = Counter()
        tickets = []
        for _ in range(count):
            indices, players = [], set()
            # Prefer low exposure; random tie-breaking generates alternative wheels.
            order = sorted(range(n), key=lambda i: (player_uses[player_key(legs[i])], uses[i], rng.random()))
            for i in order:
                who = player_key(legs[i])
                if uses[i] >= limit or who in players or player_uses[who] >= limit:
                    continue
                indices.append(i)
                players.add(player_key(legs[i]))
                if len(indices) == size:
                    break
            if len(indices) != size:
                break
            t = tuple(sorted(indices))
            if t in tickets:
                break
            tickets.append(t)
            uses[indices] += 1
            player_uses.update(players)
        if len(tickets) == count:
            designs.append(tickets)
    return designs


def build(legs, quotes=(), budget=4.5, bankroll=100, count=12, size=12,
          cap=.4, p_floor=.85, min_multiple=250, maker_ratio=.8, fee_rate=.07,
          rho=.15, samples=12000, seed=20261102):
    """Jointly search log-growth/P(any), with honest cash/no-build outcomes."""
    if not 0 < budget < bankroll or count < 5 or size < 2 or not 0 < cap < 1:
        raise ValueError('Invalid budget/bankroll or construction dimensions')
    if not (0 < maker_ratio <= 1 and 0 <= fee_rate <= 1 and 0 < p_floor < 1):
        raise ValueError('Invalid pricing/probability inputs')
    seen, eligible, rejected = set(), [], Counter()
    for l in sorted(legs, key=lambda l: identity(l)):
        k = identity(l)
        if k in seen:
            rejected['duplicate'] += 1
            continue
        seen.add(k)
        if not valid_probability(l.get('p_cal')) or l['p_cal'] < p_floor:
            rejected['probability_below_floor_or_missing'] += 1
        elif not isinstance(l.get('ask'), (float, int)) or not 0 < l['ask'] < 1:
            rejected['missing_price'] += 1
        elif not l.get('team') and not player_key(l).startswith('game-line:'):
            rejected['missing_player_team'] += 1
        elif l['p_cal'] < l['ask']-.1:
            rejected['market_disagreement_over_10pp'] += 1
        else:
            eligible.append(l)
    base = dict(version=VERSION, paper_only=True, status='no_feasible_portfolio',
                budget=budget, bankroll=bankroll, eligible_legs=len(eligible),
                rejected=dict(rejected), count=count, size=size, exposure_cap=cap,
                min_net_multiple=min_multiple, seed=seed,
                pricing='hypothetical unless supplied_exact_quote',
                sample_selection='training scenarios; separate validation scenarios below',
                tickets=[], suggested_real_stake=0)
    if len(eligible) < size:
        base['reason'] = 'Insufficient eligible legs'
        return base
    designs = safe_candidate_wheels(eligible, count, size, cap, seed=seed)
    if not designs:
        base['reason'] = 'Insufficient independent player/leg breadth for exposure cap'
        base['minimum_unique_legs'] = math.ceil(count*size/math.floor(count*cap))
        return base
    training_base = latent_outcomes(eligible, samples, rho, seed)
    damaged = [dict(l, p_cal=max(.01, l['p_cal']-.05)) for l in eligible]
    stress_rho = max(.35, rho)
    training_stress = latent_outcomes(damaged, samples, stress_rho, seed+31)
    training = np.concatenate([training_base, training_stress])
    choices = []
    for tickets in designs:
        posted, net, sources = quote_multipliers(eligible, tickets, quotes, maker_ratio, fee_rate)
        if np.any(net < min_multiple) or np.any(net <= 1):
            continue
        w = np.ones(count)/count
        m = measure(eligible, tickets, w, net, training, budget, bankroll)
        choices.append((m['expected_log_growth'], m['p_any'], tickets, posted, net, sources))
    if not choices:
        base['reason'] = 'No balanced wheel meets the required net maker payout'
        return base
    # Pareto frontier preserves the cash-probability/log-growth tradeoff.
    pareto = [c for c in choices if not any((d[0] >= c[0] and d[1] >= c[1]
                                           and (d[0] > c[0] or d[1] > c[1])) for d in choices)]
    best = max(pareto, key=lambda c: (c[0], c[1]))
    _, _, tickets, posted, net, sources = best
    w, opt = optimize_weights(eligible, tickets, net, training, budget, bankroll, cap)
    if w is None:
        base['reason'] = 'Stake optimizer cannot satisfy all exposure caps'
        base['optimization'] = opt
        return base
    validation = latent_outcomes(eligible, max(samples, 20000), rho, seed+901)
    validation_stress = latent_outcomes(damaged, max(samples, 20000), stress_rho, seed+932)
    metrics = measure(eligible, tickets, w, net, validation, budget, bankroll)
    stress_metrics = measure(eligible, tickets, w, net, validation_stress, budget, bankroll)
    # Optimization can recommend CASH despite a requested fixed-stake comparison.
    fraction_grid = np.linspace(0, min(.1, budget/bankroll), 51)
    train_hits = [np.column_stack([draws[:, list(t)].all(axis=1) for t in tickets])
                  for draws in [training_base, training_stress]]
    train_returns = [(hits*(w*net)).sum(axis=1)-1 for hits in train_hits]
    growth = [min(float(np.log1p(f*r).mean()) for r in train_returns) for f in fraction_grid]
    fbest = float(fraction_grid[int(np.argmax(growth))])
    cents = np.floor(w*budget*100).astype(int)
    a = matrix_for(tickets, len(eligible))
    player_rows = defaultdict(set)
    for j, t in enumerate(tickets):
        for i in t:
            player_rows[player_key(eligible[i])].add(j)
    pa = np.zeros((len(player_rows), count))
    for i, indices in enumerate(player_rows.values()):
        pa[i, list(indices)] = 1
    max_cents = math.floor(cap*round(budget*100)+1e-9)
    remaining_cents = int(round(budget*100))-int(cents.sum())
    for _ in range(remaining_cents):
        candidates = []
        for i in range(count):
            trial = cents.copy()
            trial[i] += 1
            if (a.T@trial <= max_cents).all() and (pa@trial <= max_cents).all():
                candidates.append(i)
        if not candidates:
            # Equal cent stakes are always feasible for sampled count-capped
            # wheels at these dimensions; preserve this as an explicit fallback.
            cents = np.full(count, round(budget*100)//count)
            cents[:round(budget*100) % count] += 1
            break
        i = max(candidates, key=lambda i: w[i]*budget*100-cents[i])
        cents[i] += 1
    rounded = cents/(budget*100)
    if (a.T@rounded > cap+1e-9).any():
        base['reason'] = 'Cent rounding breaks a leg exposure cap'
        return base
    pe = defaultdict(float)
    ge = defaultdict(float)
    for j, t in enumerate(tickets):
        for who in {player_key(eligible[i]) for i in t}:
            pe[who] += rounded[j]
        for game in {game_key(eligible[i]) for i in t}:
            ge[game] += rounded[j]
    if max(pe.values()) > cap+1e-9:
        base['reason'] = 'Cent rounding breaks a player exposure cap'
        return base
    worst_growth = min(metrics['expected_log_growth'], stress_metrics['expected_log_growth'])
    base.update(status='paper_candidate' if worst_growth > 0 else 'cash_preferred',
                metrics=metrics, stress_metrics=stress_metrics,
                optimization_objective='mean log wealth, equal mixture of base and 5pp-down/rho>=.35',
                worst_validation_log_growth=worst_growth,
                quarter_kelly_budget=bankroll*fbest*.25 if worst_growth > 0 else 0.,
                optimization=opt, pareto_designs=len(pareto),
                max_player_stake_exposure=max(pe.values()),
                game_stake_exposures=dict(ge),
                coverage=coverage_certificate(tickets, len(eligible)),
                rounded_stake_metrics=measure(eligible, tickets, rounded, net, validation, budget, bankroll),
                leg_exposures={identity(l): float(x) for l, x in zip(eligible, a.T@rounded)},
                tickets=[dict(id=j+1, stake=float(cents[j]/100), weight=float(rounded[j]),
                              posted_multiple=float(posted[j]), net_multiple=float(net[j]),
                              price_source=sources[j],
                              legs=[{k: eligible[i].get(k) for k in
                                     ['ticker', 'side', 'player', 'team', 'game', 'ask', 'p_cal']}
                                    for i in t]) for j, t in enumerate(tickets)])
    return base


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--history', type=Path)
    p.add_argument('--as-of', required=True, help='Aware ISO timestamp; settlement cutoff')
    p.add_argument('--budget', type=float, default=4.5)
    p.add_argument('--bankroll', type=float, default=100)
    p.add_argument('--tickets', type=int, default=12)
    p.add_argument('--legs-per-ticket', type=int, default=12)
    p.add_argument('--exposure-cap', type=float, default=.4)
    p.add_argument('--p-floor', type=float, default=.85)
    p.add_argument('--min-multiple', type=float, default=250)
    p.add_argument('--maker-ratio', type=float, default=.8)
    p.add_argument('--fee-rate', type=float, default=.07)
    p.add_argument('--rho-game', type=float, default=.15)
    p.add_argument('--samples', type=int, default=12000)
    args = p.parse_args()
    # No overwrites: each review artifact is preserved. Protected paths forbidden.
    output = args.output.resolve()
    root = Path(__file__).resolve().parents[2]
    if output.is_relative_to(root/'data') or any('frozen' in part.lower() for part in output.parts):
        p.error('Protected output path')
    if output.exists():
        p.error('Output exists; choose a fresh artifact filename')
    cutoff = stamp(args.as_of)
    if cutoff is None:
        p.error('--as-of must include a timezone')
    data = json.loads(args.input.read_text())
    legs = data['legs'] if isinstance(data, dict) else data
    history = json.loads(args.history.read_text()) if args.history else []
    if not history and any(not l.get('calibration_evidence') for l in legs):
        p.error('Supply --history or calibrated_p plus calibration_evidence')
    normalized = []
    for row in legs:
        l = dict(row)
        l.setdefault('side', 'yes')
        l.setdefault('series', l['ticker'].split('-')[0])
        l.setdefault('mode', 'pregame')
        l.setdefault('league', next((s.lower() for s in ('NBA', 'NHL', 'NFL', 'CFB', 'MLB')
                                     if l['ticker'].startswith('KX'+s)), 'other'))
        if l['side'] not in ('yes', 'no'):
            p.error('Leg side must be yes/no')
        normalized.append(l)
    calibrated = calibrate(normalized, history, cutoff)
    result = build(calibrated, data.get('quotes', []) if isinstance(data, dict) else [],
                   args.budget, args.bankroll, args.tickets, args.legs_per_ticket,
                   args.exposure_cap, args.p_floor, args.min_multiple, args.maker_ratio,
                   args.fee_rate, args.rho_game, args.samples)
    result.update(as_of=cutoff.isoformat(), input_sha256=hashlib.sha256(args.input.read_bytes()).hexdigest(),
                  calibration_records=[dict(key=identity(l), p_cal=l['p_cal'],
                                            evidence=l['calibration']) for l in calibrated])
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x') as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write('\n')
    print(json.dumps({k: result.get(k) for k in
                      ['status', 'reason', 'eligible_legs', 'quarter_kelly_budget', 'metrics']}))


if __name__ == '__main__':
    main()
