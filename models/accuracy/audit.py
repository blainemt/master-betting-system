"""Run with OPENBLAS_NUM_THREADS=1 python3 -m models.accuracy.audit.

All DB connections are read-only. Source frames are processed one at a time.
Outputs are restricted to research/accuracy_audit. No runtime promotion.
"""
import hashlib
import json
import math
import sqlite3
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.special import expit, gammaln
from scipy.stats import nbinom, poisson
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / 'research/accuracy_audit'
EPS = 1e-9


def metrics(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    if len(y) != len(p) or not np.isfinite(y).all() or not np.isfinite(p).all():
        raise ValueError('unaligned or nonfinite scoring inputs')
    if not np.isin(y, [0, 1]).all() or ((p < 0) | (p > 1)).any():
        raise ValueError('invalid binary outcome/probability')
    if not len(y):
        return dict(n=0, brier=None, log_loss=None, ece=None, reliability=[])
    pc = np.clip(p, EPS, 1-EPS)
    bins = []
    for k in range(10):
        ix = np.minimum((p*10).astype(int), 9) == k
        if ix.any():
            bins.append(dict(bucket=k, n=int(ix.sum()), predicted=float(p[ix].mean()),
                             actual=float(y[ix].mean()), gap=float(y[ix].mean()-p[ix].mean())))
    bcost = sum(b['n']*b['gap']**2 for b in bins)
    klcost = 0.
    for b in bins:
        a, q = b['actual'], np.clip(b['predicted'], EPS, 1-EPS)
        klcost += b['n']*((a*math.log(a/q) if a else 0)+((1-a)*math.log((1-a)/(1-q)) if a < 1 else 0))
    return dict(n=len(y), brier=float(np.mean((p-y)**2)),
                log_loss=float(np.mean(-y*np.log(pc)-(1-y)*np.log1p(-pc))),
                ece=sum(b['n']*abs(b['gap']) for b in bins)/len(y), reliability=bins,
                bucket_bias_squared_cost=bcost, bucket_kl_cost=klcost)


def chronological(d):
    dates = sorted(d.date.unique())
    if len(dates) < 5:
        return None
    a, b = int(len(dates)*.6), int(len(dates)*.8)
    return (d[d.date < dates[a]], d[(d.date >= dates[a]) & (d.date < dates[b])], d[d.date >= dates[b]])


def gate(before, after):
    old = {b['bucket']: abs(b['gap']) for b in before['reliability']}
    # A newly populated bucket has no reference reliability: conservatively fail.
    bucket_ok = all(b['bucket'] in old and abs(b['gap']) <= old[b['bucket']] for b in after['reliability'])
    return bool(before['n'] and after['n'] == before['n'] and
                after['brier'] < before['brier'] and after['log_loss'] < before['log_loss'] and
                after['ece'] <= before['ece'] and bucket_ok)


def beta_fit(p, y, weights=None):
    p = np.clip(np.asarray(p), EPS, 1-EPS)
    x = np.column_stack([np.log(p), -np.log1p(-p), np.ones(len(p))])
    w = np.ones(len(p)) if weights is None else np.asarray(weights)
    y = np.asarray(y)
    fit = minimize(lambda t: np.sum(w*(np.logaddexp(0, x@t)-y*(x@t)))/w.sum(),
                   [1., 1., 0.], jac=lambda t: x.T@(w*(expit(x@t)-y))/w.sum(),
                   bounds=[(0, None), (0, None), (None, None)], method='L-BFGS-B')
    if not fit.success:
        raise ValueError('beta optimizer failed')
    def predict(v):
        q = np.clip(np.asarray(v), EPS, 1-EPS)
        return expit(np.column_stack([np.log(q), -np.log1p(-q), np.ones(len(q))])@fit.x)
    return predict


def conditional(dist, line, zero=0.):
    """Binary resolved-only probability, excluding integer push mass."""
    line = np.asarray(line)
    over = (1-zero)*dist.sf(np.floor(line))
    under = (1-zero)*dist.cdf(np.ceil(line)-1)+zero*(line > 0)
    return np.clip(over/np.maximum(over+under, EPS), EPS, 1-EPS)


def experiments(d, low_count=False, exposure=False):
    split = chronological(d)
    if split is None:
        return dict(status='insufficient dates')
    tr, va, te = split
    sizes = [len(x) for x in split]
    out = dict(split={k:dict(n=len(x), dates=[str(x.date.min()), str(x.date.max())])
                      for k, x in zip(['train', 'validation', 'test'], split)})
    if any(n < minimum for n, minimum in zip(sizes, [200, 100, 100])) or tr.y.nunique() < 2:
        return dict(out, status='minimum N/class guard failed')
    candidates = {}
    beta = beta_fit(tr.p, tr.y)
    candidates['beta'] = (beta(va.p), beta(te.p))
    age = (pd.to_datetime(tr.date.max())-pd.to_datetime(tr.date)).dt.days.to_numpy()
    recent = beta_fit(tr.p, tr.y, np.exp(-np.log(2)*age/90))
    candidates['recency_beta'] = (recent(va.p), recent(te.p))
    iso = IsotonicRegression(out_of_bounds='clip', y_min=EPS, y_max=1-EPS).fit(tr.p, tr.y)
    candidates['isotonic'] = (iso.predict(va.p), iso.predict(te.p))
    if 'market_p' in d and np.isfinite(d.market_p).all():
        for w in [.25, .5, .75]:
            candidates[f'market_blend_{w}'] = tuple((1-w)*x.p.to_numpy()+w*x.market_p.to_numpy() for x in [va, te])
    for col in ['nb', 'poisson']:
        if col in d and np.isfinite(d[col]).all():
            candidates['cached_'+col] = (va[col].to_numpy(), te[col].to_numpy())
    if exposure:
        unique = tr.drop_duplicates(['gid', 'pid'])
        muo = np.maximum(unique.o_ewma5.to_numpy(), EPS)
        alpha = float(np.mean(((unique.opp.to_numpy()-muo)/muo)**2))
        pred = []
        for x in [va, te]:
            mu = np.maximum((x.o_ewma5*x.r_ewma).to_numpy(), EPS)
            pred.append(conditional(nbinom(1/max(alpha, EPS), 1/(1+max(alpha, EPS)*mu)), x.line))
        candidates['opportunity_gamma_mixture'] = tuple(pred)
        out['opportunity_variance_alpha'] = alpha
    if low_count:
        unique = tr.drop_duplicates(['gid', 'pid'])
        y, mu = unique.actual.to_numpy(), np.maximum(unique.mu.to_numpy(), EPS)
        def objective(z):
            m = mu/(1-z)
            ll = -m+y*np.log(m)-gammaln(y+1)+np.log1p(-z)
            ll = np.where(y == 0, np.logaddexp(np.log(max(z, EPS)), np.log1p(-z)-m), ll)
            return -ll.mean()
        fit = minimize_scalar(objective, bounds=(0., .9), method='bounded')
        if fit.success:
            z = float(fit.x)
            candidates['zero_inflated_poisson'] = tuple(conditional(poisson(np.maximum(x.mu, EPS)/(1-z)), x.line, z) for x in [va, te])
            out['structural_zero_fit'] = z
    # Pregame-context association correction, never current-game opportunity.
    if all(c in d for c in ['opp_ewm5', 'strength_differential']):
        cols = ['opp_ewm5', 'strength_differential']
        center = tr[cols].median().fillna(0)
        scale = tr[cols].std().replace(0, 1).fillna(1)
        def features(x):
            p = np.clip(x.p.to_numpy(), EPS, 1-EPS)
            return np.column_stack([np.log(p/(1-p)), ((x[cols].fillna(center)-center)/scale).to_numpy()])
        model = LogisticRegression(C=1., max_iter=300).fit(features(tr), tr.y)
        candidates['lagged_opponent_context'] = tuple(model.predict_proba(features(x))[:, 1] for x in [va, te])
    baseline = metrics(te.y, te.p)
    scored = {name:dict(validation=metrics(va.y, v), test=metrics(te.y, t)) for name, (v, t) in candidates.items()}
    chosen = min(scored, key=lambda k: (scored[k]['validation']['log_loss'], scored[k]['validation']['brier']))
    for name, r in scored.items():
        r['test_metric_gate'] = gate(baseline, r['test'])
    out.update(status='evaluated', baseline=baseline, market=metrics(te.y, te.market_p) if 'market_p' in te else None,
               chosen=chosen, candidates=scored, selected_metric_gate=scored[chosen]['test_metric_gate'],
               shipped=False, reason='Cached C1 is not the served Model % baseline; no production-equivalence evidence.')
    return out


def describe(d):
    return metrics(d.y, d.p)


def slices(d):
    out = {'all': describe(d), 'model_favored_side': metrics(np.where(d.p >= .5, d.y, 1-d.y), np.maximum(d.p, 1-d.p))}
    definitions = {}
    if 'modal' in d:
        definitions['line_kind'] = np.where(d.modal, 'modal_book_line', 'nonmodal_book_line')
    if all(c in d for c in ['line', 'mu', 'sigma']):
        depth = (d.line-d.mu)/d.sigma.clip(lower=EPS)
        definitions['signed_depth'] = pd.cut(depth, [-np.inf, -1, -.5, .5, 1, np.inf], right=False).astype(str)
        definitions['low_strike'] = np.where(d.line <= 1.5, 'at_most_1.5', 'above_1.5')
    if 'role_change' in d:
        definitions['role_change'] = np.where(d.role_change.abs() >= 3, 'absolute_change_at_least_3_exposure_units', 'smaller_or_missing')
    if 'player_rest' in d:
        definitions['stale_player_prior'] = np.where(d.player_rest >= 14, 'at_least_14_days', 'under_14_or_missing')
    if 'missed_previous' in d:
        definitions['missed_previous'] = d.missed_previous.fillna(-1).astype(str)
    if 'strength_differential' in d:
        definitions['prior_strength_gap'] = pd.cut(d.strength_differential, [-np.inf, 5, 10, np.inf], right=False).astype(str)
    if 'market' in d and 'line' in d:
        exact = ((d.market.eq('player_rebounds') & d.line.eq(1.5)) |
                 (d.market.eq('player_threes') & d.line.eq(.5)))
        if exact.any():
            out['requested_low_strike_over_2plus_rebounds_or_1plus_threes'] = describe(d[exact])
    definitions['month'] = d.date.str[:7]
    for name, values in definitions.items():
        for value in sorted(set(values)):
            out[f'{name}:{value}'] = describe(d[np.asarray(values) == value])
    return out


def frozen_picks():
    c = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True)
    d = pd.read_sql_query('SELECT p.id,p.shown_at,p.league,p.event_id,p.player,p.market,p.selection,p.line,p.venue,p.venue_implied,p.model_prob,p.blended_prob,p.market_nv,p.result,COALESCE(p.start_utc,e.start_utc) AS start_utc,p.model_version,p.flags FROM pick_log p LEFT JOIN events e USING(event_id) ORDER BY p.shown_at,p.id', c)
    counts = Counter(d.result.fillna('unresolved'))
    d = d.drop_duplicates(['league', 'event_id', 'player', 'market', 'selection', 'line'])
    binary = d[d.result.isin(['win', 'loss']) & d.model_prob.notna()].copy()
    binary['y'] = binary.result.eq('win').astype(int)
    binary['p'] = binary.model_prob
    out = dict(source='data/master.db:pick_log', raw_n=sum(counts.values()), result_counts=dict(counts), deduplicated_n=len(d),
               binary_scored_n=len(binary), groups={}, chronology_verified=False,
               warning='Pick-level start_utc is missing on legacy grades. Event-table starts recover timing: the scored legacy captures are post-start and cannot validate pregame probability calibration.')
    for cols in [['league'], ['league', 'market'], ['league', 'model_version']]:
        for keys, x in binary.groupby(cols, dropna=False):
            label = '|'.join(map(str, keys if isinstance(keys, tuple) else (keys,)))
            out['groups'][','.join(cols)+':'+label] = describe(x)
    out['overall'] = describe(binary)
    out['timing'] = dict(start_known_n=int(binary.start_utc.notna().sum()),
                         captured_after_start_n=int((binary.shown_at >= binary.start_utc).sum()),
                         shown_range=[binary.shown_at.min(), binary.shown_at.max()],
                         start_range=[binary.start_utc.min(), binary.start_utc.max()])
    out['probability_fields'] = {}
    for key in ['model_prob', 'blended_prob', 'market_nv']:
        x = binary[binary[key].notna() & binary[key].between(0, 1)]
        out['probability_fields'][key] = metrics(x.y, x[key])
    kalshi = binary[binary.venue.eq('Kalshi') & binary.venue_implied.between(0, 1)]
    out['kalshi_matched'] = dict(n=len(kalshi), model=describe(kalshi),
                                  ask_price=metrics(kalshi.y, kalshi.venue_implied),
                                  caveat='Ask is a tradable break-even price with spread, not a no-vig probability.')
    eligible = binary[binary.start_utc.notna() & (binary.shown_at < binary.start_utc)].copy()
    eligible['date'] = eligible.start_utc.str[:10]
    out['verified_pregame_n'] = len(eligible)
    out['frozen_experiments'] = {}
    for (lg, mk), x in eligible.groupby(['league', 'market']):
        if not x.market_nv.isna().any(): x = x.rename(columns={'market_nv': 'market_p'})
        out['frozen_experiments'][f'{lg}|{mk}'] = experiments(x)
    out['list_grade_n'] = c.execute('SELECT count(*) FROM list_grades').fetchone()[0]
    out['list_void_n'] = c.execute('SELECT count(*) FROM list_row_voids').fetchone()[0]
    out['ticket_results'] = [dict(result=r, n=n) for r, n in c.execute('SELECT result,count(*) FROM ticket_log GROUP BY result')]
    c.close()
    return out


def inventory():
    out = {}
    for name, table, timecol in [('snapshots', 'kalshi_ladder_snapshot', 'fetched_at'), ('odds_hist', 'prop_lines', 'snapshot_ts')]:
        c = sqlite3.connect(f'file:{ROOT}/data/{name}.db?mode=ro', uri=True)
        n, lo, hi = c.execute(f'SELECT count(*),min({timecol}),max({timecol}) FROM {table}').fetchone()
        out[table] = dict(n=n, dates=[lo, hi])
        c.close()
    c = sqlite3.connect(f'file:{ROOT}/data/pm.db?mode=ro', uri=True)
    out['pm_alt_markets_n'] = c.execute('SELECT count(*) FROM pm_alt_markets').fetchone()[0]
    out['pm_alt_prices_n'] = c.execute('SELECT count(*) FROM pm_alt_prices').fetchone()[0]
    out['pm_nba_nhl_prop_prefixes'] = [dict(prefix=p, n=n) for p, n in c.execute(
        "SELECT substr(market_id,1,instr(market_id,'-')-1),count(*) FROM pm_markets WHERE venue='kalshi' AND kind='prop' AND sport IN ('NBA','NHL') GROUP BY 1")]
    c.close()
    art = ROOT/'data/engine/tail_calibrator.json'
    body = json.loads(art.read_text())
    out['runtime_calibrator'] = dict(path=str(art.relative_to(ROOT)), sha256=hashlib.sha256(art.read_bytes()).hexdigest(),
                                      markets={k:dict(book_strike=bool(v.get('book_strike')), market_blend=bool(v.get('market_blend'))) for k, v in body.get('markets', {}).items()})
    out['prior_backtests'] = {}
    for sport in ['nba', 'nfl', 'nhl']:
        path = ROOT/f'models/backtest_{sport}.json'
        body = json.loads(path.read_text())
        out['prior_backtests'][sport] = {k:{key:v[key] for key in ['name', 'status', 'line', 'model', 'base', 'paired', 'calibration'] if key in v}
                                              for k,v in body['models'].items()}
    return out


def run():
    if not (DEST/'PREREG.md').exists():
        raise RuntimeError('preregistration required')
    result = dict(prereg_sha256=hashlib.sha256((DEST/'PREREG.md').read_bytes()).hexdigest(),
                  promotion='none', frozen=frozen_picks(), inventory=inventory(), panels={}, ranking=[])
    all_test = []
    for path in sorted((ROOT/'data/projection_cache').glob('*_scored.pkl')):
        d = pd.read_pickle(path)
        original_n = len(d)
        d = d[d.block.eq('primary')].copy()
        d = d.drop_duplicates(['event_id', 'market', 'pid', 'line'])
        # Actual may only define the resolved binary target, never model features.
        pushes = d.actual.eq(d.line)
        invalid = (~d.y.isin([0, 1])) | ~np.isfinite(d.C1) | ~d.C1.between(0, 1)
        invalid |= d['asof'].isna() | (d['asof'] >= d.date)
        invalid |= d.team_asof.isna() | (d.team_asof >= d.date)
        kept = d[~pushes & ~invalid].copy()
        kept['p'] = kept.C1
        sport, stat = path.stem.removesuffix('_scored').split('_', 1)
        key = f'{sport}|{stat}'
        low = stat in ['threes', 'sog', 'points'] and (sport == 'nhl' or stat == 'threes')
        ex = experiments(kept, low_count=low, exposure=sport == 'nba')
        result['panels'][key] = dict(source=str(path.relative_to(ROOT)), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                   source_n=original_n, primary_n=len(d), pushes_excluded=int(pushes.sum()),
                                   invalid_or_asof_excluded=int(invalid.sum()), experiments=ex)
        split = chronological(kept)
        if split is not None:
            test = split[-1]
            diag = slices(test)
            result['panels'][key]['test_slices'] = diag
            for name, s in diag.items():
                result['ranking'].append(dict(sport_market=key, slice=name, **s))
            # Return only compact evidence needed for sport aggregates.
            all_test.append(test[['y', 'p', 'market_p']].assign(sport=sport))
        print(f'audited {key}', flush=True)
    agg = pd.concat(all_test, ignore_index=True)
    result['sport_test'] = {s:dict(model=describe(x), market=metrics(x.y, x.market_p)) for s, x in agg.groupby('sport')}
    result['ranking'].sort(key=lambda x: x.get('bucket_bias_squared_cost', 0), reverse=True)
    result['limitations'] = [
        'C1 cached projections are research forecasts, not historical served Model %. Primary-only split avoids reusing secondary recipe-selection rows; prior research already exposed these outcomes.',
        'Scored panels originate from odds_hist paired cached contracts and played-only outcome joins; missing DNP/scratch rows cause survivor bias.',
        'Pick-level timestamps are missing on legacy grades; joined event starts identify post-start captures. Those retrospective grades cannot establish pregame forecast skill.',
        'Bucket costs are descriptive oracle calibration diagnostics, overlap across slices, and cannot be summed as independent causal error sources.',
        'No possession pace, pregame injury-status history aligned to frozen graded rows, complete rookies/no-history cohort, or joint settled parlay cohort is available in these panels.',
        'Opponent opportunity and strength are lagged context proxies; they do not identify causal pace or garbage-time effects.',
        'Closing odds are captured proxies rather than guaranteed official closing markets. NFL closing-context features can postdate prop snapshots.',
        'No production changes: cache C1 differs from current served probabilities, and this retrospective audit cannot establish production-equivalent uplift.'
    ]
    (DEST/'results.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    write_report(result)
    return result


def write_report(r):
    lines = ['# Accuracy audit results', '', 'No change shipped. Results are retrospective and cached-only. Raw probabilities and the Model % label remain unchanged.', '',
             '## Frozen production evidence', '',
             f"Raw pick rows: {r['frozen']['raw_n']}; results: {r['frozen']['result_counts']}. After exact-contract earliest-capture deduplication: {r['frozen']['deduplicated_n']}; binary model-scored: {r['frozen']['binary_scored_n']}; verified pregame: {r['frozen']['verified_pregame_n']}.",
             f"List grades: {r['frozen']['list_grade_n']}; list-row void records: {r['frozen']['list_void_n']}. Ticket result counts: {r['frozen']['ticket_results']}.", '',
             r['frozen']['warning'], '',
             '| Cohort | N | Brier | Log-loss | ECE |', '|---|---:|---:|---:|---:|']
    def row(name, s):
        return f"| {name} | {s['n']} | {s['brier']} | {s['log_loss']} | {s['ece']} |"
    for name, s in r['frozen']['groups'].items(): lines.append(row(name, s))
    lines += ['', f"Timing after event-table join: {r['frozen']['timing']}. Frozen-pick reliability tables with bucket N are in results.json under frozen.groups; model/blended/market scores are under probability_fields. Post-start captures prevent a valid pregame promotion experiment.", '',
              '## Chronological research experiments', '',
              'Only primary scored-cache dates enter this audit. Earlier primary dates fit calibrators, middle dates select one candidate, and latest dates evaluate it. Cached recipe selection occurred in the earlier secondary block. Every market has its own split; rows sharing a date remain together. Inputs retain cached pregame/as-of guards. C1 is a research baseline, not the current served Model %. Candidate test tables are diagnostic; only the validation-selected candidate is eligible for consideration.', '',
              '| Sport / market | Test N | Baseline Brier | Selected Brier | Baseline log-loss | Selected log-loss | Baseline ECE | Selected ECE | Selected candidate | Metric gate |',
              '|---|---:|---:|---:|---:|---:|---:|---:|---|---|']
    for key, p in r['panels'].items():
        e = p['experiments']
        if e['status'] != 'evaluated':
            lines.append(f"| {key} | {e['status']} | | | | | | | | |")
            continue
        a, b = e['baseline'], e['candidates'][e['chosen']]['test']
        lines.append(f"| {key} | {a['n']} | {a['brier']:.6f} | {b['brier']:.6f} | {a['log_loss']:.6f} | {b['log_loss']:.6f} | {a['ece']:.6f} | {b['ece']:.6f} | {e['chosen']} | {e['selected_metric_gate']} |")
    lines += ['', 'Even a metric-gate pass is not a shipping decision: served-model equivalence is missing. Full train/validation/test dates, all candidate metrics, market no-vig comparisons and reliability buckets are in results.json.', '',
              '## Ranked descriptive error concentrations', '',
              'Market totals ranked by bucket squared-bias cost (N times within-decile squared mean bias). Log-loss cost is N times Bernoulli KL between realized bucket rate and mean prediction. These are optimistic bucket-constant oracle diagnostics; within-bucket variation prevents interpreting them as exact attainable score reductions. Slices overlap; do not add their costs.', '',
              '| Market | N | Brier | Log-loss | Squared-bias cost | KL cost |', '|---|---:|---:|---:|---:|---:|']
    for s in [x for x in r['ranking'] if x['slice'] == 'all']:
        lines.append(f"| {s['sport_market']} | {s['n']} | {s['brier']:.6f} | {s['log_loss']:.6f} | {s['bucket_bias_squared_cost']:.6f} | {s['bucket_kl_cost']:.6f} |")
    lines += ['', 'Market ranking by log-loss bucket KL cost: '+', '.join(x['sport_market'] for x in sorted([z for z in r['ranking'] if z['slice'] == 'all'], key=lambda z:z['bucket_kl_cost'], reverse=True))+'.', '', 'Largest non-total slices (diagnostic associations, not independent causes):', '',
              '| Market / slice | N | Squared-bias cost | KL cost |', '|---|---:|---:|---:|']
    for s in [x for x in r['ranking'] if x['slice'] != 'all'][:20]:
        lines.append(f"| {s['sport_market']} / {s['slice']} | {s['n']} | {s['bucket_bias_squared_cost']:.6f} | {s['bucket_kl_cost']:.6f} |")
    lines += ['', '## Existing cached backtests (separate evidence)', '',
              'These saved aggregate results were read from models/backtest files, not refit or promoted. They cover different probabilities and often pseudo lines or conditional-on-playing targets; they are not additional independent validation of the cache experiment.', '',
              '| Saved model | Target | N | Brier | Log-loss | Baseline Brier | Baseline log-loss |', '|---|---|---:|---:|---:|---:|---:|']
    for sport, models in r['inventory']['prior_backtests'].items():
        for name, v in models.items():
            a,b = v.get('model', {}),v.get('base', {})
            lines.append(f"| {name} | {v.get('line')} | {a.get('n')} | {a.get('brier')} | {a.get('logloss')} | {b.get('brier')} | {b.get('logloss')} |")
    lines += ['', '## Failed and blocked fixes', '']
    for key, p in r['panels'].items():
        e = p['experiments']
        if e['status'] != 'evaluated': continue
        failed = [name for name, c in e['candidates'].items() if not c['test_metric_gate']]
        passed = [name for name, c in e['candidates'].items() if c['test_metric_gate']]
        lines.append(f"- {key}: failed metric gate: {', '.join(failed) or 'none'}; diagnostic passes (not promoted): {', '.join(passed) or 'none'}.")
    lines += ['', 'Minutes/opportunity gamma mixtures fit pooled exposure variance on unique earlier training player-games; they do not model individual minute ceilings or role mixtures. Cached NB/Poisson and a fitted zero-inflated count candidate were tested where applicable. Recency-weighted beta is probability calibration, not a refitted player prior. Lagged opponent-context correction does not establish a true pace adjustment. A full recency-weighted player-prior refit and explicit possession-pace correction remain untested without rebuilding validated point-in-time panels.', '',
              '## Known weak spots and missing coverage', '',
              'NBA alt spreads, PRA, NFL TDs and other NFL markets outside the cached yardage/reception panels have no comparable scored panel here. They cannot inherit successful prop calibrations. NBA points/rebounds/assists/threes, NHL points/SOG and NFL receiving/rushing yards/receptions are reported individually above. Nonmodal book lines are not guaranteed deep alt lines; signed depth is measured relative to the cached projected mean, not a reconstructed main line.', '',
              'The user-supplied hung-line examples are not independently reproduced as exact matched cohorts. Test-slice reliability tables expose high-probability bins without claiming those exact figures. The existing tail-calibration builder was reviewed as code rather than rerun because it writes shared production artifacts.', '',
              f"Cached Kalshi ladder snapshots: {r['inventory']['kalshi_ladder_snapshot']['n']}, capture range {r['inventory']['kalshi_ladder_snapshot']['dates']}. Frozen matched settled Kalshi rows: {r['frozen']['kalshi_matched']['n']}. Full paired scores are in results.json. A current ladder price alone cannot answer whether low-strike Model % or Kalshi is better calibrated; an aligned historical settled cohort is required. Ask prices include spread and are not no-vig.", '',
              'Minutes/role: report pregame role-change, prior absence and stale-prior slices. Rookies with no prior history are filtered out by cache construction/as-of guards, so this is not a validated rookie cohort. Early-season month slices are present but may have no final-test overlap. Injury multiplier: current engine.tail_runtime.adjust returns prob = play_prob × p_if_plays. Resolved-only scoring excludes voids/DNPs, making that unconditional win probability a different estimand from P(win | plays). The audit does not silently relabel either. Missing graded injury histories prevent an outcome-based multiplier assessment.', '',
              'Blowout/garbage time: prior strength-gap slices are associations only; no possession-level garbage-time labels were available. Same-game parlays: multiplying marginal probabilities does not establish joint calibration. Ticket settlement coverage above limits any measured correlation claim. No parlay fix shipped.', '',
              f"The separate pm.db historical alt tables have {r['inventory']['pm_alt_markets_n']} markets and {r['inventory']['pm_alt_prices_n']} prices. Historical NBA/NHL tables classified as props contain these ticker families: {r['inventory']['pm_nba_nhl_prop_prefixes']}. These include series lengths, game high scorers and goals rather than an aligned NBA rebound/threes low-strike cohort. They cannot settle the requested low-strike calibration comparison.", '',
              '## Current production calibration path', '',
              f"Current fitted artifact coverage: {r['inventory']['runtime_calibrator']['markets']}. There is no fitted NFL map and no fitted NHL-points map in this artifact. NHL points and NFL remain raw under this artifact. A cross-market proxy would require a league book-strike map; the current NHL artifact has only a market-blend map. NBA alt spreads bypass the player-prop tail adjustment.", '',
              'top_lists.py and alt50.py call engine.tail_runtime.adjust. It applies an exact-market blend when available, a book-strike beta map otherwise, a cross-market closest-to-half proxy when the market has no fitted map, and a play-probability multiplier. A measured Kalshi far-over shift can replace the over-side book map. Unknown play probability falls back to conditional p_if_plays in top_lists.py. These code paths require separate frozen-forecast cohorts; cached C1 cannot validate them. engine.tailcal.run accepts actual-strike changes using log-loss alone and refits accepted maps using all act rows, including the examined season; that earlier promotion rule does not meet this task’s stricter untouched-test Brier/reliability requirement. No existing artifact was altered.', '',
              '## Per-sport readiness', '']
    for sport, scores in r['sport_test'].items():
        m, q = scores['model'], scores['market']
        lines.append(f"- {sport.upper()}: research-test N={m['n']}, C1 Brier={m['brier']:.6f}, log-loss={m['log_loss']:.6f}; matched market Brier={q['brier']:.6f}, log-loss={q['log_loss']:.6f}. Not ready for a new production promotion: served-path equivalence and independent frozen pregame validation are missing.")
    lines += ['', '## Reproduce', '',
              '`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m models.accuracy.audit`', '',
              '`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q models/accuracy/test_audit.py tests/test_tail_runtime.py tests/test_pick_tracking.py`', '',
              'Source caches and shared calibration artifacts are read-only. Live recorder tables can grow between runs; panel hashes and preregistration hash are recorded in results.json. Validation output is recorded separately in validation.json.', '',
              '## Limitations', '']+[f'- {v}' for v in r['limitations']]
    (DEST/'RESULTS.md').write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    run()
