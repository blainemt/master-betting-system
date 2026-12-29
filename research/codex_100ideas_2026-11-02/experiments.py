"""Prespecified prequential calibration and selection experiments.

Selection filters are evaluated for coverage and hit rate; their scores on the
retained rows are paired with baseline scores on those same rows. They are not
allowed to earn a forecast promotion by discarding difficult outcomes.
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
from lab import *
from collections import Counter, defaultdict
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.isotonic import IsotonicRegression

CALIBRATORS = [
    ('C01', 'logit_temperature', 'Flatten log odds by a fixed 0.8 temperature weight'),
    ('C02', 'linear_shrink', 'Shrink selected-side probability 20% toward 0.5'),
    ('C03', 'tail_cap', 'Cap only extreme selected-side probabilities at 0.95'),
    ('C04', 'tail_winsor', 'Winsor both probability tails to [0.02,0.98]'),
    ('C05', 'platt', 'Fit a pooled monotone logistic recalibration'),
    ('C06', 'temperature', 'Fit slope only, retaining the model 50% crossing'),
    ('C07', 'intercept', 'Fit calibration intercept with log-odds slope fixed to one'),
    ('C08', 'beta', 'Fit separate low-tail and high-tail beta calibration slopes'),
    ('C09', 'isotonic', 'Fit monotone nonparametric isotonic calibration'),
    ('C10', 'sport', 'Fit sport-specific logistic calibrators with pooled fallback'),
    ('C11', 'market', 'Fit statistic-specific logistic calibrators with pooled fallback'),
    ('C12', 'sport_market', 'Fit sport-by-statistic logistic calibrators'),
    ('C13', 'side', 'Fit separate More and Less calibration'),
    ('C14', 'venue', 'Fit venue-specific selected-side calibration'),
    ('C15', 'sport_side', 'Fit sport-by-side calibration'),
    ('C16', 'market_side', 'Fit statistic-by-side calibration'),
    ('C17', 'piecewise_logit', 'Fit a continuous two-slope map at probability 0.8'),
    ('C18', 'quadratic', 'Fit logit plus a quadratic logit correction'),
    ('C19', 'event_balanced', 'Equalize total training weight per event'),
    ('C20', 'date_balanced', 'Equalize total training weight per outcome date'),
    ('C21', 'recency', 'Exponentially downweight old training grades by a seven-day half-life'),
    ('C22', 'game_bag', 'Average calibrators from five event-bootstrap training resamples'),
    ('C23', 'bucket_beta', 'Shrink empirical decile outcomes toward the mean model forecast'),
    ('C24', 'sport_bucket', 'Estimate partially pooled sport-by-decile bias'),
    ('C25', 'market_bucket', 'Estimate partially pooled stat-by-decile bias'),
    ('C26', 'over_coherent', 'Calibrate Over probabilities then complement for Less'),
    ('C27', 'market_linear', 'Blend 25% exact-strike book no-vig with 75% model probability'),
    ('C28', 'market_geometric', 'Blend 25% book no-vig in log-odds space'),
    ('C29', 'market_benchmark', 'Use exact-strike book no-vig as a diagnostic benchmark'),
    ('C30', 'learned_blend', 'Learn a nonnegative model/book logistic blend'),
    ('C31', 'book_gap', 'Fit a model logit plus a model/book disagreement correction'),
    ('C32', 'history', 'Fit separate sparse and established-history calibration'),
    ('C33', 'availability', 'Fit separate known versus unknown history coverage maps'),
    ('C34', 'book_count', 'Fit separate single-book and multi-book calibration'),
    ('C35', 'freshness', 'Fit separate fresh, stale, and missing-quote-time calibration'),
    ('C36', 'leadtime', 'Fit separate near-start and early-board calibration'),
    ('C37', 'normal_alt', 'Fit separate book-central and high-certainty rung calibration'),
    ('C38', 'median_ensemble', 'Take the median of Platt, beta and identity forecasts'),
    ('C39', 'mean_ensemble', 'Average isotonic, beta and Platt forecasts'),
    ('C40', 'brier_fit', 'Fit a logistic map minimizing Brier rather than log loss'),
]

FILTERS = [
    ('S01', 'p80', 'Require raw selected-side probability >=80%'),
    ('S02', 'p85', 'Require raw selected-side probability >=85%'),
    ('S03', 'p90', 'Require raw selected-side probability >=90%'),
    ('S04', 'no_discrete_scorers', 'Remove goals, touchdown and three-pointer legs'),
    ('S05', 'no_sum_props', 'Remove multi-stat summed props'),
    ('S06', 'multi_book', 'Require two independent quoted books'),
    ('S07', 'no_news_flags', 'Exclude stored stale-line, injury and news-warning flags'),
    ('S08', 'history10', 'Require at least ten documented prior appearances'),
    ('S09', 'known_history', 'Require documented prior-history coverage'),
    ('S10', 'quote15', 'Require exact matching quote no older than fifteen minutes'),
    ('S11', 'quote5', 'Require exact matching quote no older than five minutes'),
    ('S12', 'gap10', 'Remove model/book gaps exceeding ten percentage points'),
    ('S13', 'gap20', 'Remove model/book gaps exceeding twenty percentage points'),
    ('S14', 'book55', 'Require the book to give the selected side at least 55%'),
    ('S15', 'edge3', 'Require model minus recorded contract cost >=3 percentage points'),
    ('S16', 'bounded_edge', 'Require model/cost gap between 3 and 15 percentage points'),
    ('S17', 'same_direction', 'Require model and no-vig book to favor the selected side'),
    ('S18', 'normal_book', 'Require book probability between 35% and 65% for normal-line research'),
    ('S19', 'alt_book80', 'Use only recorded high-certainty rungs with book probability >=80%'),
    ('S20', 'no_low_counts', 'Remove half-point and one-and-half-point count props'),
    ('S21', 'no_inflated_mean', 'Require line within one documented forecast SD of its mean'),
    ('S22', 'near_start', 'Issue only within two hours before scheduled start'),
    ('S23', 'not_too_early', 'Reject forecasts issued more than twenty-four hours before start'),
    ('S24', 'over_only', 'Use More only; do not silently reverse the archived selected side'),
    ('S25', 'under_only', 'Use Less only; report coverage and fixed-side outcomes'),
    ('S26', 'no_nhl_goals', 'Remove NHL goal contracts while retaining other NHL markets'),
    ('S27', 'no_nba_points', 'Remove NBA points contracts while retaining other NBA markets'),
    ('S28', 'no_nba_threes', 'Remove NBA three-pointer contracts while retaining other NBA markets'),
    ('S29', 'past_stat_gap', 'Require past sport/stat overprediction <=5 percentage points'),
    ('S30', 'past_bucket80', 'Require a past sport/stat 80% bucket Wilson lower bound >=80%'),
    ('S31', 'past_venue_gap', 'Require past venue overprediction <=5 percentage points'),
    ('S32', 'past_player_gap', 'Exclude players with documented repeated excess busts in past grades'),
    ('S33', 'top_event', 'Keep one highest-probability contract per game-date'),
    ('S34', 'top_player', 'Keep one highest-probability contract per player/game'),
    ('S35', 'two_event', 'Cap exposure at two contracts per game-date'),
    ('S36', 'diverse_stat', 'Keep one contract per statistic/game-date'),
    ('S37', 'cost_below_p', 'Require positive raw edge after assumed general Kalshi taker fee'),
    ('S38', 'price_sanity', 'Require a captured price and model/price discrepancy <=20 points'),
    ('S39', 'no_unsupported_td', 'Remove all touchdown markets pending certified distribution tests'),
    ('S40', 'calibration_lcb', 'Require trailing decile empirical success lower bound above 80%'),
]

SPEC = dict(
    frozen_design='2026-11-02; before reading any experiment outcome',
    seed=SEED, strict_gate='contracts.jsonl.gz; exact captured line, pregame issue, binary grade consistent with actual',
    split=dict(development_through='2026-10-26', validation='2026-10-27 through 2026-10-29',
               final='2026-10-30 through 2026-11-01', exclude='all Nov 2 incident outcomes'),
    fitting='For each UTC issuance day, use only issues and grades strictly before its midnight. No same-day results.',
    candidate_minimum_training=dict(rows=100, events=10),
    selection='Nominate ONE portable forecast candidate on validation Brier+logloss; evaluate final once.',
    multiplicity='Final selected-candidate CI plus 80-way Bonferroni sensitivity; no claim of pristine unseen history.',
    promotion=dict(final_n=300, final_events=30, final_dates=3,
                   brier_delta_lt=0, logloss_delta_lt=0, ece_max=.05,
                   date_cluster_logloss_ci_upper_lt=0,
                   game_cluster_logloss_ci_upper_lt=0,
                   material_sport_regression_max=.005,
                   portable_only=True, no_market_only=True),
    filter_policy='Diagnostic retention policies; score baseline on identical retained rows; never promote a forecaster by censoring its errors.',
    calibrators=CALIBRATORS, filters=FILTERS)


def features(p, mode, market=None):
    p = np.clip(np.asarray(p, float), 1e-6, 1-1e-6)
    z = logit(p)
    if mode == 'beta':
        return np.column_stack([np.ones(len(p)), np.log(p), -np.log1p(-p)])
    if mode == 'piecewise_logit':
        return np.column_stack([np.ones(len(p)), z, np.maximum(0, z-logit(.8))])
    if mode == 'quadratic':
        return np.column_stack([np.ones(len(p)), z, z*z])
    if mode in ('learned_blend', 'book_gap'):
        m = np.asarray(market, float)
        m = np.where(np.isfinite(m), m, p)
        m = logit(np.clip(m, 1e-6, 1-1e-6))
        return np.column_stack([np.ones(len(p)), z, m if mode == 'learned_blend' else m-z])
    return np.column_stack([np.ones(len(p)), z])


def logistic(p, y, mode='platt', weights=None, market=None):
    x = features(p, mode, market)
    y = np.asarray(y)
    weights = np.ones(len(y)) if weights is None else np.asarray(weights, float)
    weights = weights / weights.mean()
    initial = np.array([0., 1.] + ([0.] if x.shape[1] == 3 else []))
    if mode == 'beta':
        initial = np.array([0., 1., 1.])
    bounds = [(-4, 4)] + [(0, 3)] * (x.shape[1]-1)
    if mode in ('quadratic', 'piecewise_logit', 'book_gap'):
        bounds[-1] = (-2, 2)
    if mode == 'temperature':
        bounds[0] = (0, 0)
    if mode == 'intercept':
        bounds[1] = (1, 1)

    def objective(b):
        z = x @ b
        v = (expit(z)-y)**2 if mode == 'brier_fit' else np.logaddexp(0, z)-y*z
        return float(np.mean(v*weights) + .002*np.sum((b-initial)**2))
    fit = minimize(objective, initial, bounds=bounds, method='L-BFGS-B')
    return dict(mode=mode, coef=fit.x.tolist(), n=len(y), fit_success=bool(fit.success))


def apply_fit(art, p, market=None):
    return expit(features(p, art['mode'], market) @ np.array(art['coef']))


def group_key(r, mode):
    if mode in {'sport', 'market', 'side', 'venue'}:
        return str(r[mode])
    if mode in {'sport_market', 'sport_side', 'market_side'}:
        return '|'.join(str(r[k]) for k in mode.split('_'))
    if mode == 'history':
        n = r.get('history_n')
        return 'unknown' if n is None else 'sparse' if n < 10 else 'established'
    if mode == 'availability':
        return 'unknown' if r.get('history_n') is None else 'known'
    if mode == 'book_count':
        return 'multi' if r['n_books'] >= 2 else 'single'
    if mode == 'freshness':
        a = r['quote_age_minutes']
        return 'unknown' if a is None else 'fresh' if a <= 15 else 'stale'
    if mode == 'leadtime':
        return 'near' if (stamp(r['start'])-stamp(r['issued'])).total_seconds() <= 7200 else 'early'
    if mode == 'normal_alt':
        return 'alt' if r['market_p'] is not None and r['market_p'] >= .8 else 'normal'
    return 'all'


def calibrate(train, test, mode):
    p, y = np.array([r['p'] for r in train]), np.array([r['y'] for r in train])
    pt = np.array([r['p'] for r in test])
    m, mt = [np.array([r['market_p'] if r['market_p'] is not None else np.nan for r in a]) for a in (train, test)]
    if mode == 'logit_temperature':
        return expit(.8*logit(np.clip(pt, 1e-6, 1-1e-6))), None
    if mode == 'linear_shrink':
        return .5+.8*(pt-.5), None
    if mode == 'tail_cap':
        return np.minimum(pt, .95), None
    if mode == 'tail_winsor':
        return np.clip(pt, .02, .98), None
    if mode.startswith('market_') and mode in {'market_linear', 'market_geometric', 'market_benchmark'}:
        mt = np.where(np.isfinite(mt), mt, pt)
        if mode == 'market_linear':
            return .75*pt+.25*mt, None
        if mode == 'market_geometric':
            return expit(.75*logit(np.clip(pt, 1e-6, 1-1e-6))+.25*logit(np.clip(mt, 1e-6, 1-1e-6))), None
        return mt, None
    if len(train) < 100 or len({r['event'] for r in train}) < 10:
        return pt.copy(), None
    if mode == 'isotonic':
        model = IsotonicRegression(y_min=.01, y_max=.99, out_of_bounds='clip').fit(p, y)
        return model.predict(pt), dict(mode=mode, x=model.X_thresholds_.tolist(), y=model.y_thresholds_.tolist())
    if mode in {'bucket_beta', 'sport_bucket', 'market_bucket'}:
        keys = lambda r: (r['sport'] if mode == 'sport_bucket' else r['market'] if mode == 'market_bucket' else 'all', min(9, int(r['p']*10)))
        pools = defaultdict(list)
        for r in train:
            pools[keys(r)].append(r)
        q = []
        for r in test:
            h = pools[keys(r)]
            # Correct probability bias, not decile center: p within bin survives.
            gap = sum(s['y']-s['p'] for s in h)/(len(h)+50)
            q.append(np.clip(r['p']+gap, .01, .99))
        return np.asarray(q), None
    if mode == 'over_coherent':
        po = np.array([r['p'] if r['side'] == 'over' else 1-r['p'] for r in train])
        yo = np.array([r['y'] if r['side'] == 'over' else 1-r['y'] for r in train])
        art = logistic(po, yo)
        t = np.array([r['p'] if r['side'] == 'over' else 1-r['p'] for r in test])
        q = apply_fit(art, t)
        return np.array([v if r['side'] == 'over' else 1-v for r,v in zip(test,q)]), dict(mode=mode, base=art)
    if mode in {'mean_ensemble', 'median_ensemble'}:
        a = [calibrate(train, test, s)[0] for s in (['platt', 'beta', 'isotonic'] if mode == 'mean_ensemble' else ['platt', 'beta'])]
        if mode == 'median_ensemble':
            a.append(pt)
        return (np.mean(a, axis=0) if mode == 'mean_ensemble' else np.median(a, axis=0)), None
    if mode == 'game_bag':
        rng = np.random.default_rng(SEED)
        events = sorted({r['event'] for r in train})
        predictions = []
        for _ in range(5):
            counts = Counter(rng.choice(events, len(events), replace=True))
            w = [counts[r['event']] for r in train]
            art = logistic(p, y, weights=w)
            predictions.append(apply_fit(art, pt))
        return np.mean(predictions, axis=0), None
    grouped = {'sport', 'market', 'sport_market', 'side', 'venue', 'sport_side', 'market_side',
               'history', 'availability', 'book_count', 'freshness', 'leadtime', 'normal_alt'}
    if mode in grouped:
        art = logistic(p, y)
        q = apply_fit(art, pt)
        groups = defaultdict(list)
        for r in train:
            groups[group_key(r, mode)].append(r)
        coeffs = {}
        for k, h in groups.items():
            if len(h) < 100 or len({r['event'] for r in h}) < 10:
                continue
            a = logistic([r['p'] for r in h], [r['y'] for r in h])
            coeffs[k] = a
            ix = [i for i,r in enumerate(test) if group_key(r, mode) == k]
            if ix:
                q[ix] = apply_fit(a, pt[ix])
        return q, dict(mode=mode, fallback=art, groups=coeffs)
    weights = None
    if mode in {'event_balanced', 'date_balanced'}:
        key = 'event' if mode == 'event_balanced' else 'day'
        counts = Counter(r[key] for r in train)
        weights = [1/counts[r[key]] for r in train]
    if mode == 'recency':
        latest = max(stamp(r['graded']) for r in train)
        weights = [2**(-(latest-stamp(r['graded'])).total_seconds()/(7*86400)) for r in train]
    fitting = mode if mode in {'temperature', 'intercept', 'beta', 'piecewise_logit', 'quadratic', 'learned_blend', 'book_gap', 'brier_fit'} else 'platt'
    art = logistic(p, y, fitting, weights, m)
    return apply_fit(art, pt, mt), art


def mask(train, test, mode):
    def scalar(r):
        p, m, c = r['p'], r['market_p'], r['cost']
        flags = ' '.join(map(str, r['flags'])).lower()
        mk, lg = r['market'], r['sport']
        age, hn = r['quote_age_minutes'], r.get('history_n')
        lead = (stamp(r['start'])-stamp(r['issued'])).total_seconds()/3600
        if mode in {'p80', 'p85', 'p90'}:
            return p >= int(mode[1:])/100
        if mode == 'no_discrete_scorers':
            return not any(s in mk for s in ('goals', 'td', 'threes', 'touchdown'))
        if mode == 'no_sum_props':
            return mk not in {'player_points_assists', 'player_points_rebounds', 'player_points_rebounds_assists', 'player_rebounds_assists', 'player_blocks_steals'}
        if mode == 'multi_book':
            return r['n_books'] >= 2
        if mode == 'no_news_flags':
            return not any(s in flags for s in ('stale', 'news', 'injur', 'questionable', 'doubtful'))
        if mode == 'history10':
            return hn is not None and hn >= 10
        if mode == 'known_history':
            return hn is not None
        if mode in {'quote15', 'quote5'}:
            return age is not None and 0 <= age <= int(mode[5:])
        if mode in {'gap10', 'gap20'}:
            return m is not None and abs(p-m) <= int(mode[3:])/100
        if mode == 'book55':
            return m is not None and m >= .55
        if mode == 'edge3':
            return c is not None and p-c >= .03
        if mode == 'bounded_edge':
            return c is not None and .03 <= p-c <= .15
        if mode == 'same_direction':
            return m is not None and p >= .5 and m >= .5
        if mode == 'normal_book':
            return m is not None and .35 <= m <= .65
        if mode == 'alt_book80':
            return m is not None and m >= .8
        if mode == 'no_low_counts':
            return r['line'] > 1.5
        if mode == 'no_inflated_mean':
            return number(r['mean']) and number(r['sd']) and r['sd'] > 0 and abs(r['mean']-r['line'])/r['sd'] <= 1
        if mode == 'near_start':
            return lead <= 2
        if mode == 'not_too_early':
            return lead <= 24
        if mode in {'over_only', 'under_only'}:
            return r['side'] == mode.split('_')[0]
        if mode in {'no_nhl_goals', 'no_nba_points', 'no_nba_threes'}:
            _, sport, stat = mode.split('_')
            return not (lg == sport and mk == 'player_'+stat)
        if mode == 'cost_below_p':
            fee = .07*c*(1-c) if r['venue'] == 'Kalshi' and c is not None else 0
            return c is not None and p > c+fee
        if mode == 'price_sanity':
            return c is not None and abs(p-c) <= .2
        if mode == 'no_unsupported_td':
            return not any(s in mk for s in ('td', 'touchdown'))
        return True
    chosen = np.array([bool(scalar(r)) for r in test])
    if mode.startswith('past_') or mode == 'calibration_lcb':
        def key(r):
            if mode in {'past_stat_gap', 'past_bucket80'}:
                return (r['sport'], r['market'], int(r['p'] >= .8) if mode == 'past_bucket80' else 0)
            if mode == 'past_venue_gap':
                return (r['venue'],)
            if mode == 'past_player_gap':
                return (r['sport'], r['player_key'])
            return (min(9, int(r['p']*10)),)
        groups = defaultdict(list)
        for r in train:
            groups[key(r)].append(r)
        for i, r in enumerate(test):
            h = groups[key(r)]
            if mode == 'past_player_gap':
                chosen[i] = len(h) < 10 or np.mean([a['p']-a['y'] for a in h]) <= .1
            elif mode in {'past_bucket80', 'calibration_lcb'}:
                bound = wilson(sum(a['y'] for a in h), len(h))
                chosen[i] = len(h) >= 50 and bound[0] >= .8
            else:
                chosen[i] = len(h) >= 50 and np.mean([a['p']-a['y'] for a in h]) <= .05
    if mode in {'top_event', 'top_player', 'two_event', 'diverse_stat'}:
        # Decisions are made by issuance batch, not by looking ahead to the best
        # quote or highest prediction later in the game-date's capture stream.
        pools = defaultdict(list)
        for i, r in enumerate(test):
            k = (r['issued'], r['sport'], r['event'])
            if mode == 'top_player':
                k += (r['player_key'],)
            if mode == 'diverse_stat':
                k += (r['market'],)
            pools[k].append(i)
        chosen[:] = False
        for ix in pools.values():
            for i in sorted(ix, key=lambda i: (-test[i]['p'], test[i]['id']))[:2 if mode == 'two_event' else 1]:
                chosen[i] = True
    return chosen


def slices(rows, p):
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        for k in [('all', 'all'), ('sport', r['sport']), ('market', r['sport']+':'+r['market']),
                  ('side', r['side']), ('venue', r['venue']), ('day', r['day']),
                  ('bucket', str(min(9, int(p[i]*10))))]:
            groups[k].append(i)
    y = np.array([r['y'] for r in rows])
    return [dict(dimension=k[0], value=k[1], **metrics(p[ix], y[ix])) for k,ix in sorted(groups.items())]


def run(prefix='', input_name='contracts.jsonl.gz'):
    def output(name, obj):
        save(prefix+name, obj)
    # Written before outcomes of any candidate are calculated.
    output('experiment_spec.json', SPEC)
    rows = read_rows(input_name)
    rows.sort(key=lambda r: (r['issued'], r['id']))
    p, y = np.array([r['p'] for r in rows]), np.array([r['y'] for r in rows])
    stage = np.array(['development' if r['day'] <= '2026-10-26' else 'validation' if r['day'] <= '2026-10-29' else 'final' for r in rows])
    issued_days = sorted({r['issued'][:10] for r in rows})
    q = {ident:p.copy() for ident,_,_ in CALIBRATORS}
    masks = {ident:np.zeros(len(rows), bool) for ident,_,_ in FILTERS}
    folds = []
    for day in issued_days:
        cutoff = stamp(day+'T00:00:00+00:00')
        tr = [r for r in rows if stamp(r['issued']) < cutoff and stamp(r['graded']) < cutoff]
        ix = np.array([i for i,r in enumerate(rows) if r['issued'][:10] == day])
        te = [rows[i] for i in ix]
        folds.append(dict(issued_day=day, train_n=len(tr), train_events=len({r['event'] for r in tr}), test_n=len(te),
                          max_grade=max((r['graded'] for r in tr), default=None), cutoff=cutoff.isoformat()))
        for ident,mode,_ in CALIBRATORS:
            q[ident][ix] = calibrate(tr, te, mode)[0]
        for ident,mode,_ in FILTERS:
            masks[ident][ix] = mask(tr, te, mode)
        print('fold', day, 'train', len(tr), 'test', len(te), flush=True)
    output('folds.json', folds)
    results, bucket_rows = [], []
    for ident, mode, desc in CALIBRATORS:
        result = dict(id=ident, type='forecast', mode=mode, idea=desc, stages={})
        for s in ['development', 'validation', 'final', 'all']:
            ix = np.flatnonzero(stage == s) if s != 'all' else np.arange(len(rows))
            baseline, after = metrics(p[ix], y[ix]), metrics(q[ident][ix], y[ix])
            result['stages'][s] = dict(before=baseline, after=after,
                brier_delta=after.get('brier',0)-baseline.get('brier',0),
                logloss_delta=after.get('logloss',0)-baseline.get('logloss',0))
        result['buckets'] = slices(rows, q[ident])
        results.append(result)
        for s in ['validation','final','all']:
            ix = np.flatnonzero(stage == s) if s != 'all' else np.arange(len(rows))
            rr = [rows[i] for i in ix]
            for method,pp in [('before',p[ix]),('after',q[ident][ix])]:
                bucket_rows += [dict(experiment=ident,stage=s,method=method,**b) for b in slices(rr,pp)]
    # Only nominate portable, market-independent forecasters with context
    # available at the existing calibration serving boundary.
    portable = {'C01','C02','C03','C04','C05','C06','C07','C08','C10','C13','C15','C17','C18','C19','C20','C21','C26','C40'}
    candidates = [r for r in results if r['id'] in portable and r['stages']['validation']['brier_delta'] < 0
                  and r['stages']['validation']['logloss_delta'] < 0]
    chosen = min(candidates, key=lambda r: r['stages']['validation']['logloss_delta']) if candidates else None
    promotion = dict(promote=False, candidate=chosen['id'] if chosen else None,
                     explanation='No final outcome can nominate a different candidate.', failures=[])
    if chosen:
        ident = chosen['id']
        ix = np.flatnonzero(stage == 'final')
        final_rows = [rows[i] for i in ix]
        delta = losses(q[ident][ix], y[ix])-losses(p[ix], y[ix])
        game = [r['sport']+':'+r['event'] for r in final_rows]
        dates = [r['day'] for r in final_rows]
        promotion.update(final_n=len(ix), final_games=len(set(game)), final_dates=len(set(dates)),
            date_logloss_95=interval(delta, dates),
            game_logloss_95=interval(delta, game),
            game_logloss_80way_bonferroni=interval(delta, game, draws=20000, alpha=.05/80),
            metrics=chosen['stages']['final'])
        for label, passed in [
            ('final_sample_size',len(ix)>=300 and len(set(game))>=30 and len(set(dates))>=3),
            ('both_proper_scores',chosen['stages']['final']['brier_delta']<0 and chosen['stages']['final']['logloss_delta']<0),
            ('ece',chosen['stages']['final']['after'].get('ece',1)<=.05),
            ('date_cluster',bool(promotion['date_logloss_95'] and promotion['date_logloss_95'][1]<0)),
            ('game_cluster',bool(promotion['game_logloss_95'] and promotion['game_logloss_95'][1]<0))]:
            if not passed:
                promotion['failures'].append(label)
        for sport in sorted({r['sport'] for r in final_rows}):
            jj = np.array([i for i in ix if rows[i]['sport'] == sport])
            if len(jj)>=100 and metrics(q[ident][jj], y[jj])['logloss']-metrics(p[jj],y[jj])['logloss']>.005:
                promotion['failures'].append('sport_regression:'+sport)
        promotion['promote'] = not promotion['failures']
        # Final serving artifact fitted to only information actually settled by
        # the end of this task's historical horizon; future updates require a
        # new immutable version and another promotion review.
        tr = [r for r in rows if stamp(r['graded']) < stamp('2026-11-03T00:00:00+00:00')]
        _, artifact = calibrate(tr, rows[:1], chosen['mode'])
        output('candidate_artifact.json', dict(schema='ideas-calibration-v1', version='ideas-oos-2026-11-02-v1',
            experiment=ident, mode=chosen['mode'], artifact=artifact, fitted_rows=len(tr),
            valid_after='2026-11-03T00:00:00+00:00', promote=promotion['promote'],
            scope=dict(sports=sorted({r['sport'] for r in tr}), markets='player props only', state='pregame'),
            source_sha256=digest(OUT/input_name)))
    for r in results:
        r['decision'] = 'KEEP' if promotion['promote'] and r['id'] == promotion['candidate'] else 'DROP'
        r['decision_reason'] = 'single validation-selected candidate passed final gate' if r['decision']=='KEEP' else 'not nominated or failed final gate'
    for ident, mode, desc in FILTERS:
        mask_all = masks[ident]
        result = dict(id=ident, type='selection', mode=mode, idea=desc, stages={},
                      decision='PAPER_ONLY' if mask_all.any() else 'BLOCKED_NO_ELIGIBLE_ROWS',
                      decision_reason='Coverage-changing policy; no paired forecast improvement or execution proof.')
        for s in ['development','validation','final','all']:
            ix = np.flatnonzero(stage == s) if s != 'all' else np.arange(len(rows))
            take = ix[mask_all[ix]]
            # On identical retained contracts unchanged probabilities have zero
            # paired score delta. Full-pool change is an allocation diagnostic.
            result['stages'][s] = dict(eligible=len(ix), retained=len(take),
                coverage=len(take)/len(ix) if len(ix) else 0,
                before=metrics(p[ix], y[ix]), after=metrics(p[take], y[take]),
                paired_brier_delta=0. if len(take) else None,
                paired_logloss_delta=0. if len(take) else None)
        results.append(result)
    output('experiment_results.json', results)
    output('promotion.json', promotion)
    table_csv(prefix+'calibration_buckets.csv', bucket_rows)
    table_csv(prefix+'tested_ideas.csv', [dict(id=r['id'], type=r['type'], idea=r['idea'], decision=r['decision'],
        n=r['stages']['final']['after'].get('n',0),
        final_brier_delta=r['stages']['final'].get('brier_delta'),
        final_logloss_delta=r['stages']['final'].get('logloss_delta'),
        final_ece=r['stages']['final']['after'].get('ece'),
        final_hit=r['stages']['final']['after'].get('hit'),
        final_coverage=r['stages']['final'].get('coverage')) for r in results])
    # Compact prediction matrix permits independent checks without refitting.
    np.savez_compressed(OUT/(prefix+'experiment_predictions.npz'), ids=np.array([r['id'] for r in rows]),
        baseline=p, y=y, stage=stage, **q, **{k:v.astype(np.int8) for k,v in masks.items()})
    print(json.dumps(promotion, indent=2), flush=True)


if __name__ == '__main__':
    run()
