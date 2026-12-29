"""Chronological, downward-only fat-tail correction and conservative certification.

No prices enter the probability fit. Prices define an independent evaluation
stratum afterwards. Unknown risk is an admission failure, never a zero risk.
"""
from collections import defaultdict
import math
import numpy as np
from scipy.special import ndtri
from scipy.stats import norm as gaussian, t

from common import distance_bin, prob_bin, stats, wilson

FIT_END = '2026-10-29'
VALID_END = '2026-11-02'
PARAMETERS = [(scale, df, risk) for scale in (1., 1.25, 1.5, 2., 3.)
              for df in (4, 8, 30) for risk in (.01, .03, .06)]


def corrected(p, params, elevated=False):
    """Student-t probability, inflated latent variance, adverse regime mixture.

    This is a score-level safety correction, not a fitted minutes/score process.
    The adverse regime is assigned zero success probability for this side.
    """
    z = ndtri(np.clip(np.asarray(p, dtype=float), .000001, .999999))
    core = t.cdf(z/params['scale'], params['df'])
    risk = max(params['risk'], .06) if elevated else params['risk']
    result = np.minimum(np.asarray(p), (1-risk)*core)
    return float(result) if result.ndim == 0 else result


def family(row):
    return '|'.join(str(row.get(k, 'unknown')) for k in ('sport', 'market', 'side', 'model_version', 'mode'))


def cell(row):
    return family(row)+'|'+row['distance_bin']+'|'+prob_bin(row.get('corrected_p', row['p']))


def unique_games(rows):
    """Prespecified deterministic representative per game, never selected by y."""
    seen = {}
    for r in sorted(rows, key=lambda r: (r['issued_at'], r['contract_key'])):
        seen.setdefault(r['game_key'], r)
    return list(seen.values())


def fit(rows):
    eligible = [r for r in rows if r.get('timing') == 'proven_pregame'
                and r.get('independent_model') and r.get('y') in (0, 1)]
    groups = defaultdict(list)
    for r in eligible:
        groups[family(r)].append(r)
    fits = {}
    for key, group in groups.items():
        train = unique_games([r for r in group if r['date'] < FIT_END])
        # Sparse cells get a declared conservative fallback, not fitted proof.
        params = dict(scale=2., df=4, risk=.06)
        fitted = len(train) >= 30 and len({r['date'] for r in train}) >= 3
        if fitted:
            p = np.array([r['p'] for r in train]); y = np.array([r['y'] for r in train])
            best = (float('inf'), None)
            for scale, df, risk in PARAMETERS:
                candidate = dict(scale=scale, df=df, risk=risk)
                q = np.clip(corrected(p, candidate), .000001, .999999)
                loss = float(np.mean(-y*np.log(q)-(1-y)*np.log(1-q)))
                if loss < best[0]:
                    best = loss, candidate
            params = best[1]
        fits[key] = dict(params=params, train=stats(train), fitted=fitted)
    summaries = []
    for r in eligible:
        f = fits[family(r)]
        r['corrected_p'] = corrected(r['p'], f['params'], r.get('elevated_risk', False))
        r['split'] = 'fit' if r['date'] < FIT_END else 'validation' if r['date'] < VALID_END else 'test'
    for split in ('fit', 'validation', 'test'):
        for cutoff in (.95, .97, .99):
            for version in ('raw', 'corrected'):
                subset = [r for r in eligible if r['split'] == split and
                          (r['p'] if version == 'raw' else r['corrected_p']) >= cutoff]
                s = stats(subset)
                s.update(split=split, cutoff=cutoff, version=version)
                s['mean_selected_probability'] = (sum(r['p'] if version == 'raw' else r['corrected_p'] for r in subset)/len(subset) if subset else None)
                summaries.append(s)
    return fits, summaries, eligible


def block_lower(rows, repetitions=1000):
    dates = defaultdict(list)
    for r in rows:
        dates[r['date']].append(r['y'])
    if len(dates) < 2:
        return 0.
    aggregates = np.array([(sum(v), len(v)) for _, v in sorted(dates.items())])
    rng = np.random.default_rng(997013)
    draws = aggregates[rng.integers(0, len(aggregates), (repetitions, len(aggregates)))].sum(axis=1)
    return float(np.quantile(draws[:, 0]/draws[:, 1], .025))


def certify(rows, fits):
    groups = defaultdict(list)
    for r in rows:
        # Certification requires untouched test outcomes and exact captured asks.
        if r.get('split') == 'test' and r.get('corrected_p', 0) >= .97 and r.get('exact_ask') is not None and .85 <= r['exact_ask'] <= .93:
            groups[cell(r)].append(r)
    certificates = {}
    z = float(gaussian.ppf(1-.05/(2*max(1, len(groups)))))
    for key, group in sorted(groups.items()):
        independent = unique_games(group)
        s = stats(group); independent_stats = stats(independent)
        lower = wilson(independent_stats['wins'], len(independent), z)[0]
        cluster_lower = block_lower(group)
        f = fits[family(group[0])]
        target = .99 if min(r['corrected_p'] for r in group) >= .99 else .97
        failures = []
        if not f['fitted']: failures.append('insufficient pre-test fit evidence')
        if independent_stats['dates'] < 30: failures.append('fewer than 30 held-out dates')
        if lower < target: failures.append('simultaneous game-level Wilson bound below target')
        if cluster_lower < target: failures.append('date-block lower bound below target')
        if group[0]['distance_bin'] == 'unknown': failures.append('unknown line distance')
        # A scalar transform does not certify missing context processes.
        if not all(r.get('context_certified') for r in group): failures.append('injury/minutes/game-script context unvalidated')
        if not all(r.get('event_mapping_certified') for r in group): failures.append('event mapping not certified')
        certificates[key] = dict(certified=not failures, target=target, leg_stats=s,
            game_stats=independent_stats, simultaneous_wilson_lower=lower,
            date_block_lower=cluster_lower, failures=failures, test_start=VALID_END,
            test_end=max(r['date'] for r in group), params=f['params'])
    return dict(schema=1, fit_before=FIT_END, validation_before=VALID_END,
                test_start=VALID_END, cells_tested=len(groups), cells=certificates,
                certified_count=sum(x['certified'] for x in certificates.values()),
                limits='Retrospective chronological test, not a newly blind prospective trial. No physical risk model is certified by a scalar correction.')
