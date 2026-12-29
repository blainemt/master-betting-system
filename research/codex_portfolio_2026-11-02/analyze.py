#!/usr/bin/env python3
"""Deterministic equal-outlay mechanical replay; writes only this research folder."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import itertools
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import ndtr, ndtri

from build_portfolio import (build, calibrate, coverage_certificate, game_key,
                             historical_rows, identity, latent_outcomes, matrix_for,
                             measure, modeled_multipliers, player_key, stamp, wheel)

HERE = Path(__file__).resolve().parent
BUDGET, BANKROLL, SEED = 4.5, 100., 20261102


def save(name, value):
    (HERE/name).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def seed_for(s):
    return SEED + int(hashlib.sha256(s.encode()).hexdigest()[:7], 16)


def unique(legs):
    out = {}
    for l in legs:
        out.setdefault(identity(l), l)
    return list(out.values())


def fit_rho(tickets, cutoff):
    """Past-only same-game residual moment, excluding same-player pairs.

    Gaussian quadrature maps binary residual covariance to latent rho. The
    nonnegative estimate shrinks by independent game count/(count+20).
    This selected-leg sample cannot identify all signed or tail correlations.
    """
    past = historical_rows(tickets, cutoff)
    past = calibrate(past, [], cutoff)  # prior-only residuals avoid in-sample fitting
    groups = defaultdict(list)
    for l in past:
        groups[(game_key(l), l['mode'])].append(l)
    pairs, moments = [], []
    for group in groups.values():
        for a, b in itertools.combinations(group, 2):
            if player_key(a) == player_key(b) or a['ticker'] == b['ticker']:
                continue
            pairs.append((a['p_cal'], b['p_cal']))
            moments.append((a['y']-a['p_cal'])*(b['y']-b['p_cal']))
    if not pairs:
        return dict(rho=.15, raw_rho=None, games=0, pairs=0, method='untrained_stress_prior')
    probabilities = np.asarray(pairs)
    target = float(np.mean(moments))
    x, w = np.polynomial.hermite.hermgauss(16)
    threshold = ndtri(probabilities)
    def cov(rho):
        q = ndtr((threshold[:, :, None]-math.sqrt(2*rho)*x)/math.sqrt(1-rho))
        joint = (q[:, 0, :]*q[:, 1, :] @ w)/math.sqrt(math.pi)
        return float(np.mean(joint-probabilities.prod(axis=1)))
    fit = minimize_scalar(lambda r: (cov(r)-target)**2,
                          bounds=(0., .6), method='bounded', options=dict(xatol=1e-4))
    games = len(groups)
    raw = float(fit.x) if target > 0 else 0.
    shrunk = raw*games/(games+20)
    return dict(rho=shrunk, raw_rho=raw, games=games, pairs=len(pairs),
                observed_residual_covariance=target, method='shrunk_positive_gaussian_game_moment')


def symmetric(values, k):
    """Elementary symmetric polynomial of each row, O(samples*N*k)."""
    e = np.zeros((len(values), k+1))
    e[:, 0] = 1.
    for i in range(values.shape[1]):
        v = values[:, i]
        for j in range(min(k, i+1), 0, -1):
            e[:, j] += e[:, j-1]*v
    return e[:, k]


def rr_returns(asks, outcomes, k, ratio=.8, fee=.07):
    """All C(N,k) equal-stake tickets, fee-inclusive, without huge ticket arrays.

    Geometric expansion through 16 terms has relative remainder below 1e-12
    for all tested ratios >= .4 and fee .07. It prices every subset separately.
    """
    count = math.comb(len(asks), k)
    winnings = np.zeros(len(outcomes))
    c = fee/((1+fee)*ratio)
    for power in range(16):
        values = outcomes*asks**(power-1)
        winnings += ratio/(1+fee)*c**power*symmetric(values, k)/count
    # Match the 99.99-cent economic price bound in modeled_multipliers.
    # Correct only the subsets whose unbounded haircut price would exceed it.
    subsets = np.array(list(itertools.combinations(range(len(asks)), k)))
    products = asks[subsets].prod(axis=1)
    invalid = products/ratio > .9999
    subsets, products = subsets[invalid], products[invalid]
    if len(subsets):
        unbounded_price = products/ratio
        old = 1/(unbounded_price + fee*unbounded_price*(1-unbounded_price))
        bounded = 1/(.9999 + fee*.9999*(1-.9999))
        adjustment = bounded-old
        for start in range(0, len(subsets), 256):
            selected = subsets[start:start+256]
            hit = outcomes[:, selected].all(axis=2)
            winnings += hit@adjustment[start:start+256]/count
    return winnings-1


def empirical_metric(returns, any_hit):
    return dict(p_any=float(np.mean(any_hit)), p_profit=float(np.mean(returns > 0)),
                expected_roi=float(np.mean(returns)),
                expected_log_growth=float(np.log1p(BUDGET/BANKROLL*returns).mean()),
                p_full_loss=float(np.mean(returns <= -1+1e-9)))


def actual_bounds(legs, tickets, multiples):
    lo = np.array([l['y'] if l['y'] is not None else 0 for l in legs], dtype=bool)
    hi = np.array([l['y'] if l['y'] is not None else 1 for l in legs], dtype=bool)
    low_hits = np.array([lo[list(t)].all() for t in tickets])
    high_hits = np.array([hi[list(t)].all() for t in tickets])
    return dict(roi_lower=float((low_hits*multiples).mean()-1),
                roi_upper=float((high_hits*multiples).mean()-1),
                cash_lower=bool(low_hits.any()), cash_upper=bool(high_hits.any()),
                winning_tickets_lower=int(low_hits.sum()), winning_tickets_upper=int(high_hits.sum()))


def bootstrap(values, clusters, samples=10000):
    keys = sorted(set(clusters))
    rng = np.random.default_rng(SEED)
    groups = [np.asarray([v for v, c in zip(values, clusters) if c == key]) for key in keys]
    sums = np.array([a.sum() for a in groups])
    counts = np.array([len(a) for a in groups])
    indices = rng.integers(0, len(keys), (samples, len(keys)))
    means = sums[indices].sum(axis=1)/counts[indices].sum(axis=1)
    return [float(x) for x in np.quantile(means, [.025, .975])]


def connected_date_clusters(tickets):
    """Join source dates sharing the same event; Nov 1/Nov 2 are dependent."""
    dates = sorted({t['date'] for t in tickets})
    parent = {d: d for d in dates}
    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x
    events = defaultdict(set)
    for t in tickets:
        for l in t['legs']:
            events[game_key(l)].add(t['date'])
    for ds in events.values():
        ds = sorted(ds)
        for d in ds[1:]:
            parent[find(d)] = find(ds[0])
    return {d: find(d) for d in dates}


def summarize(rows, clusters):
    grouped = defaultdict(list)
    for r in rows:
        grouped[r['strategy']].append(r)
    out = {}
    for strategy, rs in grouped.items():
        low = [r['actual']['roi_lower'] for r in rs]
        high = [r['actual']['roi_upper'] for r in rs]
        out[strategy] = dict(n=len(rs), budget_per_parent=BUDGET, outlay=BUDGET*len(rs),
                            pnl_lower=BUDGET*sum(low), pnl_upper=BUDGET*sum(high),
                            roi_lower=float(np.mean(low)), roi_upper=float(np.mean(high)),
                            cash_lower=sum(r['actual']['cash_lower'] for r in rs),
                            cash_upper=sum(r['actual']['cash_upper'] for r in rs),
                            profit_lower=sum(r['actual']['roi_lower'] > 0 for r in rs),
                            mean_ticket_count=float(np.mean([r['ticket_count'] for r in rs])),
                            mean_legs=float(np.mean([r['legs_per_ticket'] for r in rs])),
                            mean_max_leg_exposure=float(np.mean([r['max_leg_exposure'] for r in rs])),
                            roi_cluster_bootstrap95=bootstrap(low, [clusters[r['date']] for r in rs]),
                            modeled_mean_p_any=float(np.mean([r['model']['p_any'] for r in rs])),
                            modeled_mean_log_growth=float(np.mean([r['model']['expected_log_growth'] for r in rs])))
    return out


def inventory(tickets):
    all_legs = [l for t in tickets for l in t['legs']]
    ul = unique(all_legs)
    cohorts = {}
    for name, ls in [('all_occurrences', all_legs), ('unique_ticker_side', ul)]:
        binary = [l for l in ls if l['y'] is not None]
        cohorts[name] = dict(n=len(ls), binary=len(binary), wins=sum(l['y'] for l in binary),
                             hit_rate=sum(l['y'] for l in binary)/len(binary),
                             scalar=sum(l['api_result'] == 'scalar' for l in ls),
                             pending=sum(l['api_result'] not in ('scalar', 'yes', 'no') for l in ls))
    per = {}
    for date, mode in sorted({(t['date'], t['mode']) for t in tickets}):
        ts = [t for t in tickets if t['date'] == date and t['mode'] == mode]
        ls = [l for t in ts for l in t['legs']]
        binary = [l for l in ls if l['y'] is not None]
        us = unique(ls)
        predictions = [l['model_p'] for l in ls if l['model_p'] is not None]
        per[date+' '+mode] = dict(tickets=len(ts), appearances=len(ls),
                                  wins=sum(l['y'] for l in binary), binary=len(binary),
                                  unknown=len(ls)-len(binary), unique=len(us),
                                  unique_wins=sum(l['y'] == 1 for l in us),
                                  mean_model_p=float(np.mean(predictions)) if predictions else None)
    return dict(tickets=len(tickets), dates=len({t['date'] for t in tickets}),
                cohorts=cohorts, per_date_mode=per,
                by_sport=dict(Counter(l['league'] for l in ul)),
                missing_models=sum(l['model_p'] is None for l in all_legs),
                unknown_legs=[{k: l.get(k) for k in ['ticker', 'side', 'source', 'api_result', 'api_status', 'yes_settlement_value']}
                              for l in all_legs if l['y'] is None])


def execution(tickets):
    matched, unmatched = [], []
    for t in tickets:
        if t['yes_price'] is None:
            continue
        pa = math.prod(l['ask'] for l in t['legs']) if all(l['ask'] for l in t['legs']) else None
        prod = t.get('prod_ask') or pa
        r = dict(id=t['id'], market=t['market'], date=t['date'], n=len(t['legs']),
                 leg_match=t['combo_legs_match'], price=t['yes_price'], stake=t['stake'],
                 quote_ratio=prod/t['yes_price'] if prod else None,
                 fill_net_multiple=t['contracts']/t['stake'] if t['contracts'] and t['stake'] else None,
                 settlement=t['combo_value'])
        if t['combo_legs_match']:
            matched.append(r)
        else:
            unmatched.append(r)
    ratios = [r['quote_ratio'] for r in matched if r['quote_ratio'] is not None]
    settled = [r for r in matched if r['settlement'] is not None and r['fill_net_multiple'] is not None]
    stake = sum(r['stake'] for r in settled)
    payout = sum(r['stake']*r['fill_net_multiple']*r['settlement'] for r in settled)
    return dict(matched=matched, mismatched_or_unverified=unmatched,
                quote_ratio_n=len(ratios),
                quote_ratio_quantiles={str(q): float(np.quantile(ratios, q)) for q in [0, .1, .25, .5, .75, .9, 1]},
                verified_settled_tickets=len(settled), actual_outlay=stake, actual_payout=payout,
                actual_roi=payout/stake-1 if stake else None)


def main():
    tickets = json.loads((HERE/'tickets.json').read_text())
    save('inventory.json', inventory(tickets))
    fills = execution(tickets)
    save('execution.json', fills)
    clusters = connected_date_clusters(tickets)
    rows, designs, calibration_rows, sensitivity = [], {}, [], []
    correlation, rho_cache = {}, {}
    for date in sorted({t['date'] for t in tickets}):
        # October / Nov 1 midnight Pacific was PDT, unlike Nov 2. Use zoneinfo.
        from zoneinfo import ZoneInfo
        cutoff = datetime.fromisoformat(date).replace(tzinfo=ZoneInfo('America/Los_Angeles')).astimezone(timezone.utc)
        correlation[date] = fit_rho(tickets, cutoff)
        for t in [t for t in tickets if t['date'] == date]:
            # Some Nov 1 NFL packets were placed Oct 31. Never train through
            # source-date midnight if that is later than their actual fill.
            placed = stamp(t.get('placed_at'))
            decision_cutoff = min(cutoff, placed) if placed else cutoff
            ck = decision_cutoff.isoformat()
            if ck not in rho_cache:
                rho_cache[ck] = fit_rho(tickets, decision_cutoff)
            legs = calibrate(unique(t['legs']), tickets, decision_cutoff)
            for l in legs:
                if l['y'] is not None and l['model_p'] is not None:
                    calibration_rows.append(dict(key=identity(l), date=date, mode=l['mode'], y=l['y'],
                                                 raw=l['model_p'], calibrated=l['p_cal'],
                                                 series=l['series']))
            # Missing model is NOT an eligible leg in build(); mechanical replay
            # still retains every leg. Probability summaries label market fallback.
            for l in legs:
                if l['p_cal'] is None:
                    l['p_cal'] = float(np.clip(l['ask']-.03, .01, .97))
            n = len(legs)
            if not all(l['ask'] is not None and 0 < l['ask'] < 1 for l in legs):
                raise ValueError('No historical price for '+t['id'])
            draws = latent_outcomes(legs, 5000, rho_cache[ck]['rho'], seed_for(t['id']))
            fixed = {'giant_same_pool': [tuple(range(n))],
                     'disjoint_3': [tuple(int(i) for i in chunk) for chunk in np.array_split(np.random.default_rng(seed_for(t['id'])).permutation(n), min(n, 3))],
                     'wheel_6_third': wheel(n, 6, max(1, n//3), seed_for(t['id'])),
                     'wheel_12_third': wheel(n, 12, max(1, n//3), seed_for(t['id'])),
                     'wheel_12_quarter': wheel(n, 12, max(1, n//4), seed_for(t['id']))}
            designs[t['id']] = dict(legs=[identity(l) for l in legs], designs=fixed)
            for strategy, ts in fixed.items():
                posted, multiples = modeled_multipliers(legs, ts)
                model = measure(legs, ts, np.ones(len(ts))/len(ts), multiples, draws, BUDGET, BANKROLL)
                row = dict(parent=t['id'], date=date, mode=t['mode'], strategy=strategy,
                           n=n, ticket_count=len(ts), legs_per_ticket=float(np.mean([len(x) for x in ts])),
                           calibration_cutoff=ck,
                           min_net_multiple=float(multiples.min()), max_net_multiple=float(multiples.max()),
                           stake_per_ticket=BUDGET/len(ts),
                           max_leg_exposure=float(matrix_for(ts, n).mean(axis=0).max()),
                           actual=actual_bounds(legs, ts, multiples), model=model)
                rows.append(row)
                # Every strategy replayed under 40/60/80/90% of posted, and fees.
                for ratio in [.4, .6, .8, .9]:
                    _, mult = modeled_multipliers(legs, ts, ratio)
                    actual = actual_bounds(legs, ts, mult)
                    sensitivity.append(dict(parent=t['id'], date=date, strategy=strategy, ratio=ratio, **actual))
                if date == '2026-11-02' and t['mode'] == 'pregame':
                    row['coverage'] = coverage_certificate(ts, n)
            asks = np.array([l['ask'] for l in legs])
            low = np.array([[l['y'] if l['y'] is not None else 0 for l in legs]])
            high = np.array([[l['y'] if l['y'] is not None else 1 for l in legs]])
            for k in [2, 3]:
                if n < k:
                    continue
                returns = rr_returns(asks, draws, k)
                lo, hi = float(rr_returns(asks, low, k)[0]), float(rr_returns(asks, high, k)[0])
                rows.append(dict(parent=t['id'], date=date, mode=t['mode'], strategy='full_RR'+str(k),
                                 n=n, ticket_count=math.comb(n, k), legs_per_ticket=k,
                                 stake_per_ticket=BUDGET/math.comb(n, k), max_leg_exposure=k/n,
                                 actual=dict(roi_lower=lo, roi_upper=hi, cash_lower=bool(low.sum() >= k),
                                             cash_upper=bool(high.sum() >= k)),
                                 model=empirical_metric(returns, draws.sum(axis=1) >= k)))
            # Actual quote comparison only for an exactly verified original combo.
            if t['combo_legs_match'] and t['contracts'] and t['stake'] and t['combo_value'] is not None:
                original = t['combo_value']*t['contracts']/t['stake']-1
                rows.append(dict(parent=t['id'], date=date, mode=t['mode'], strategy='original_actual_fill',
                                 n=n, ticket_count=1, legs_per_ticket=n, max_leg_exposure=1.,
                                 actual=dict(roi_lower=original, roi_upper=original,
                                             cash_lower=t['combo_value'] > 0, cash_upper=t['combo_value'] > 0),
                                 model=dict(p_any=float(draws.all(axis=1).mean()),
                                            expected_log_growth=float(np.log1p(BUDGET/BANKROLL*
                                                (draws.all(axis=1)*t['contracts']/t['stake']-1)).mean()))))
        print('replayed', date, flush=True)
    save('backtest_rows.json', rows)
    save('ticket_designs.json', designs)
    save('price_sensitivity.json', sensitivity)
    save('correlation.json', correlation)
    save('decision_correlation.json', rho_cache)
    save('summary_all.json', summarize(rows, clusters))
    save('summary_pregame.json', summarize([r for r in rows if r['mode'] == 'pregame'], clusters))
    save('summary_live.json', summarize([r for r in rows if r['mode'] == 'live'], clusters))
    save('summary_nov2.json', summarize([r for r in rows if r['date'] == '2026-11-02' and r['mode'] == 'pregame'], clusters))
    large_ids = {r['parent'] for r in rows if r['strategy'] == 'original_actual_fill'
                 and next(x for x in tickets if x['id'] == r['parent'])['contracts'] /
                 next(x for x in tickets if x['id'] == r['parent'])['stake'] >= 250}
    save('summary_large.json', summarize([r for r in rows if r['parent'] in large_ids], clusters))
    verified_ids = {t['id'] for t in tickets if t['combo_legs_match']}
    save('summary_verified_fills.json', summarize([r for r in rows if r['parent'] in verified_ids], clusters))
    by_key = {}
    for r in sorted(calibration_rows, key=lambda r: r['date']):
        by_key.setdefault((r['key'], r['mode']), r)
    cs = list(by_key.values())
    cal_summary = {}
    for mode in ['pregame', 'live']:
        rs = [r for r in cs if r['mode'] == mode]
        y = np.array([r['y'] for r in rs])
        cal_summary[mode] = dict(n=len(rs), hit_rate=float(y.mean()),
                                raw_mean=float(np.mean([r['raw'] for r in rs])),
                                calibrated_mean=float(np.mean([r['calibrated'] for r in rs])),
                                raw_brier=float(np.mean((np.array([r['raw'] for r in rs])-y)**2)),
                                calibrated_brier=float(np.mean((np.array([r['calibrated'] for r in rs])-y)**2)))
    save('calibration.json', dict(summary=cal_summary, rows=cs,
                                  independent_source_event_clusters=len(set(clusters.values()))))
    # Pooled same-date candidates: a breadth illustration, not time-verified OOS.
    pools = {}
    for date in ['2026-10-29', '2026-10-31', '2026-11-02']:
        ts = [t for t in tickets if t['date'] == date and t['mode'] == 'pregame']
        ls = unique([l for t in ts for l in t['legs']])
        cutoff = datetime.fromisoformat(date).replace(tzinfo=ZoneInfo('America/Los_Angeles')).astimezone(timezone.utc)
        calibrated = calibrate(ls, tickets, cutoff)
        pkey = [l for l in calibrated if l['p_cal'] is not None]
        # Save outcome-free candidate schema for the user's offline builder.
        if date == '2026-11-02':
            fields = ['ticker', 'side', 'ask', 'model_p', 'mode', 'league', 'series',
                      'game', 'player', 'participant', 'team']
            save('example_candidates.json', dict(legs=[{k: l.get(k) for k in fields} for l in ls],
                                                 note='Historical Nov 2 breadth illustration; NOT tomorrow picks.'))
        pools[date] = dict(union_legs=len(ls), eligible_p85=sum(l['p_cal'] >= .85 for l in pkey),
                           designs={})
        qualified = [l for l in pkey if l['p_cal'] >= .85 and l['p_cal'] >= l['ask']-.1]
        families = defaultdict(list)
        for l in qualified:
            families[player_key(l)].append(l['ask'])
        cheapest = sorted(min(v) for v in families.values())
        max_average_k = .4*len(families)
        max_uniform_k = math.floor(max_average_k)
        bounds = {}
        for ratio in [.8, .9]:
            best_gross = ratio/math.prod(cheapest[:max_uniform_k]) if max_uniform_k else 0
            need = next((k for k in range(1, len(cheapest)+1)
                         if ratio/math.prod(cheapest[:k]) >= 250), None)
            bounds[str(ratio)] = dict(max_optimistic_gross_at_stake_cap=best_gross,
                                     minimum_legs_for_250_gross_even_using_cheapest=need)
        pools[date]['breadth_bound'] = dict(qualified_legs=len(qualified), player_or_game_line_families=len(families),
                                            average_legs_upper_bound=max_average_k,
                                            max_equal_length=max_uniform_k, ratios=bounds)
        for size in [8, 12, 16, 20, 24, 28]:
            result = build(calibrated, budget=BUDGET, bankroll=BANKROLL, count=12, size=size,
                           cap=.4, p_floor=.85, min_multiple=250, rho=correlation[date]['rho'],
                           samples=5000, seed=SEED)
            pools[date]['designs'][str(size)] = result
        # Relaxed payout branch quantifies the tradeoff; not an authorized preference change.
        result = build(calibrated, budget=BUDGET, bankroll=BANKROLL, count=12, size=12,
                       cap=.4, p_floor=.85, min_multiple=1.01, rho=correlation[date]['rho'],
                       samples=5000, seed=SEED)
        pools[date]['smaller_payout_diagnostic'] = result
        if result.get('tickets'):
            lookup = {identity(l): l for l in calibrated}
            actual = []
            for ticket in result['tickets']:
                values = [lookup[identity(l)]['y'] for l in ticket['legs']]
                actual.append(dict(stake=ticket['stake'], net_multiple=ticket['net_multiple'],
                                   cash_lower=all(y == 1 for y in values),
                                   cash_upper=all(y != 0 for y in values)))
            pools[date]['diagnostic_actual'] = dict(
                cashes_lower=sum(t['cash_lower'] for t in actual),
                cashes_upper=sum(t['cash_upper'] for t in actual),
                roi_lower=sum(t['stake']*t['net_multiple']*t['cash_lower'] for t in actual)/BUDGET-1,
                roi_upper=sum(t['stake']*t['net_multiple']*t['cash_upper'] for t in actual)/BUDGET-1)
        print('optimized pooled illustration', date, flush=True)
    save('pooled_feasibility.json', pools)
    # Exact insight example: original A/B/C at their original combined budget.
    abc = [t for t in tickets if t['id'] in ['kalshi_nov2_a_2026-11-02',
                                            'kalshi_nov2_b_2026-11-02', 'kalshi_nov2_c_2026-11-02']]
    abclegs = unique([l for t in abc for l in t['legs']])
    examples = {}
    for name, ts in [('giant_union', [tuple(range(len(abclegs)))]),
                     ('wheel12_union_third', wheel(len(abclegs), 12, len(abclegs)//3, SEED)),
                     ('wheel12_union_quarter', wheel(len(abclegs), 12, len(abclegs)//4, SEED))]:
        posted, mult = modeled_multipliers(abclegs, ts)
        examples[name] = dict(n=len(abclegs), ticket_count=len(ts),
                             legs_per_ticket=len(ts[0]), min_net_multiple=float(mult.min()),
                             max_net_multiple=float(mult.max()),
                             actual=actual_bounds(abclegs, ts, mult),
                             coverage=coverage_certificate(ts, len(abclegs)))
    save('abc_case.json', dict(original_budget=sum(t['stake'] for t in abc),
                              original_total_appearances=sum(len(t['legs']) for t in abc),
                              original_winning_appearances=sum(l['y'] == 1 for t in abc for l in t['legs']),
                              unique_legs=len(abclegs),
                              unique_failures=[dict(ticker=l['ticker'], player=l['player'], description=l['description'])
                                               for l in abclegs if l['y'] == 0], examples=examples))
    # Probability sensitivity on the three Nov 2 near-miss packets; no raw-p independence shortcut.
    stress = []
    for t in tickets:
        if t['id'] not in ['kalshi_nov2_a_2026-11-02', 'kalshi_nov2_b_2026-11-02', 'kalshi_nov2_c_2026-11-02']:
            continue
        cutoff = stamp('2026-11-02T08:00:00Z')
        legs = calibrate(unique(t['legs']), tickets, cutoff)
        n = len(legs)
        for rho in [0., .15, .35]:
            for damage in [0., .05, .10]:
                ls = [dict(l, p_cal=max(.01, l['p_cal']-damage)) for l in legs]
                draws = latent_outcomes(ls, 20000, rho, SEED,
                                        rho_player=0. if rho == 0 else .25,
                                        rho_slate=0. if rho == 0 else .02)
                for name, ts in [('giant', [tuple(range(n))]),
                                 ('wheel12', wheel(n, 12, n//3, seed_for(t['id'])))]:
                    _, mult = modeled_multipliers(ls, ts)
                    stress.append(dict(parent=t['id'], rho=rho, damage=damage, strategy=name,
                                       **measure(ls, ts, np.ones(len(ts))/len(ts), mult, draws)))
    save('joint_stress.json', stress)
    print(json.dumps({'summary': json.loads((HERE/'summary_all.json').read_text()),
                      'execution_ratio': fills['quote_ratio_quantiles']}, indent=2))


if __name__ == '__main__':
    main()
