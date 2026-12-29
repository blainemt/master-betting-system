#!/usr/bin/env python3
"""Preregistered, offline game-line admission experiment. No operational writes.

prepare reads schedules, past official scores and prices, then seals selections.
grade is the only stage that reads target finals. Reruns reuse frozen extracts.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_CEILING
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from zoneinfo import ZoneInfo

import numpy as np
from scipy.stats import norm
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PT = ZoneInfo('America/Los_Angeles')
SEED = 20261103
SPORTS = ('nba', 'nhl', 'nfl', 'cfb')
DEFAULT = dict(nba=112., nhl=3., nfl=23., cfb=28.)
SOURCE = ROOT/'research/codex_100ideas_2026-11-02/official_score_history.json.gz'


def stamp(s):
    try:
        t = datetime.fromisoformat(s.replace('Z', '+00:00'))
        return t.astimezone(timezone.utc) if t.tzinfo else None
    except (ValueError, TypeError, AttributeError):
        return None


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(name, value):
    (HERE/name).write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def load(name):
    return json.loads((HERE/name).read_text())


def write_rows(name, rows):
    # mtime=0 makes frozen extract bytes reproducible.
    with (HERE/name).open('wb') as f:
        with gzip.GzipFile(fileobj=f, mode='wb', mtime=0) as z:
            for r in rows:
                z.write((json.dumps(r, sort_keys=True, allow_nan=False)+'\n').encode())


def read_rows(name):
    with gzip.open(HERE/name, 'rt') as f:
        return [json.loads(s) for s in f]


def ro(name):
    c = sqlite3.connect(f'file:{ROOT}/data/{name}.db?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    return c


def normal_name(s):
    return ''.join(c for c in str(s).lower() if c.isalnum()).replace('losangelesclippers', 'laclippers')


def canonical_team(team, sport):
    if sport == 'nba':
        return team.replace('LA Clippers', 'Los Angeles Clippers')
    aliases = {'nhl': {'SJ': 'SJS', 'LA': 'LAK', 'TB': 'TBL', 'NJ': 'NJD',
                       'MON': 'MTL', 'WAS': 'WSH'},
               'nfl': {'WSH': 'WAS', 'LAR': 'LA', 'JAC': 'JAX'}}
    return aliases.get(sport, {}).get(team, team)


def all_histories(scores, sport):
    h = defaultdict(list)
    for g in sorted(scores, key=lambda r: (r['date'], r['gid'])):
        for side, other in [('home', 'away'), ('away', 'home')]:
            h[canonical_team(g[side], sport)].append(dict(
                date=g['date'], season=g['season'], scored=g[side+'_score'], allowed=g[other+'_score']))
    return h


def features(histories, sport, day, season, home, away):
    """Exactly the six basic G01 features; whole target date is excluded."""
    x, used = [], []
    for team in [home, away]:
        h = [r for r in histories[canonical_team(team, sport)] if r['date'] < day]
        cur = [r for r in h if r['season'] == season][-10:]
        prev = [r for r in h if r['season'] == season-1][-40:]
        for field in ['scored', 'allowed']:
            prior = (sum(r[field] for r in prev)+5*DEFAULT[sport])/(len(prev)+5)
            x.append((sum(r[field] for r in cur)+5*prior)/(len(cur)+5))
        x.append(min(len(cur), 10))
        used.extend(cur+prev)
    return x, max((r['date'] for r in used), default='1900-01-01')


def fit_models(scores):
    models, artifacts, histories = {}, {}, {}
    for sport in SPORTS:
        games = scores[sport]
        h = histories[sport] = all_histories(games, sport)
        train = [g for g in games if g['season'] <= 2023]
        cal = [g for g in games if g['season'] in (2024, 2025)]
        if len(train) < 100 or len(cal) < 100:
            artifacts[sport] = dict(status='insufficient training history')
            continue
        def matrix(gs):
            return np.array([features(h, sport, g['date'], g['season'], g['home'], g['away'])[0] for g in gs])
        def target(gs):
            return np.array([[g['home_score'], g['away_score']] for g in gs])
        model = make_pipeline(StandardScaler(), Ridge(alpha=100.))
        model.fit(matrix(train), target(train))
        residuals = target(cal)-model.predict(matrix(cal))
        scales = dict(margin=max(float(np.std(residuals[:, 0]-residuals[:, 1])), .5),
                      total=max(float(np.std(residuals[:, 0]+residuals[:, 1])), .5))
        scaler, ridge = model.steps[0][1], model.steps[1][1]
        artifacts[sport] = dict(policy='G01-recipe-frozen-score-residuals', train_n=len(train),
            residual_n=len(cal), train_cutoff=max(g['date'] for g in train),
            residual_cutoff=max(g['date'] for g in cal), feature_mean=scaler.mean_.tolist(),
            feature_scale=scaler.scale_.tolist(), coef=ridge.coef_.tolist(), intercept=ridge.intercept_.tolist(),
            residual_covariance=np.cov(residuals.T).tolist(), residual_mean=residuals.mean(axis=0).tolist(),
            residual_sd=scales, current_score_fit=False, price_features=False)
        models[sport] = (model, scales)
    return models, histories, artifacts


def tail(center, sd, line):
    """G01 continuity/no-push convention. Only ML uses an integer line here."""
    if float(line).is_integer():
        win = norm.sf((line+.5-center)/sd)
        push = norm.sf((line-.5-center)/sd)-win
        p = win/max(1-push, 1e-9)
    else:
        p = norm.sf((line-center)/sd)
    return float(np.clip(p, 1e-6, 1-1e-6))


def unit_cost(ask, quantum='.01', slippage=0.):
    p, q = Decimal(str(ask)), Decimal(quantum)
    cost = ((p+Decimal('.07')*p*(1-p))/q).to_integral_value(rounding=ROUND_CEILING)*q
    return float(cost)+slippage


def constraint(q):
    """Normalize paired sides into the same strict margin/total constraint."""
    m, s, line = q['market'], q['selection'], q['line']
    if m == 'ML' and s in ('home', 'away'):
        return 0., s == 'home'
    if m == 'SPREAD' and s in ('home', 'away') and isinstance(line, (float, int)):
        return float(-line if s == 'home' else line), s == 'home'
    if m == 'TOTAL' and s in ('over', 'under') and isinstance(line, (float, int)):
        return float(line), s == 'over'
    return None


def pairs(quotes):
    """Pair only exact fixture/market/strike/time, never asynchronous closes."""
    grouped = defaultdict(dict)
    exclusions = Counter()
    for q in quotes:
        parsed = constraint(q)
        if parsed is None or stamp(q['fetched_at']) is None:
            exclusions['unsupported_constraint_or_time'] += 1
            continue
        line, upper = parsed
        if q['market'] != 'ML' and not abs(line % 1 - .5) < 1e-8:
            exclusions['integer_non_ml_semantics_unverified'] += 1
            continue
        ask = q['ask']
        if not isinstance(ask, (int, float)) or not 0 < ask < 1:
            exclusions['missing_or_invalid_actual_ask'] += 1
            continue
        key = q['event_id'], q['market'], line, q['fetched_at']
        old = grouped[key].get(upper)
        if old is None or q['id'] > old['id']:
            grouped[key][upper] = q
    out = defaultdict(list)
    for (eid, market, line, t), sides in grouped.items():
        if len(sides) != 2:
            exclusions['unpaired_exact_timestamp'] += 1
            continue
        a, b = sides[True], sides[False]
        if a['ask']+b['ask'] < 1-1e-9:
            exclusions['crossed_paired_asks'] += 1
            continue
        out[eid, market, line].append(dict(at=t, upper=a, lower=b))
    for v in out.values():
        v.sort(key=lambda r: (stamp(r['at']), r['upper']['id'], r['lower']['id']))
    return out, dict(exclusions)


def fixture_match(schedule, events):
    exact = [e for e in events if e['league'] == schedule['sport'] and
             str(e['event_id']) == str(schedule['source_event_id']) and
             stamp(e['start_utc']) == stamp(schedule['start'])]
    def teams(e):
        for side in ('home', 'away'):
            possible = {normal_name(e[side]), normal_name(e.get(side+'_abbr'))}
            possible |= {normal_name(canonical_team(e.get(side+'_abbr'), schedule['sport']))}
            possible |= {normal_name(canonical_team(e[side], schedule['sport']))}
            if normal_name(canonical_team(schedule[side], schedule['sport'])) not in possible:
                return False
        return True
    # Even a native ID must pass the team/orientation check.
    exact = [e for e in exact if teams(e)]
    if len(exact) == 1:
        return exact[0]
    matches = [e for e in events if e['league'] == schedule['sport'] and
               stamp(e['start_utc']) == stamp(schedule['start']) and teams(e)]
    return matches[0] if len(matches) == 1 else None


def extract_inputs():
    if (HERE/'input_schedule.jsonl.gz').exists():
        return read_rows('input_schedule.jsonl.gz'), read_rows('input_quotes.jsonl.gz'), read_rows('input_events.jsonl.gz')
    c = ro('game_lines')
    raw = [dict(r) for r in c.execute("""SELECT l.*,e.source_event_id
        FROM game_lines l JOIN game_events e USING(event_key)
        WHERE l.closing_status='observed_pregame' AND l.game_date>='2026-10-29'
        AND l.game_date<='2026-11-02' ORDER BY l.fetched_at,l.event_key,l.market""")]
    c.close()
    # Above l.* contains prices and metadata, never game_results or completed status.
    c = ro('master')
    events = [dict(r) for r in c.execute("""SELECT event_id,league,start_utc,home,away,home_abbr,away_abbr
        FROM events WHERE league IN ('nba','nhl','nfl','cfb')""")]
    event_ids = {str(r['source_event_id']) for r in raw}
    # NFL native IDs can differ; keep only games on the registered dates, using fixture joins later.
    eligible_events = [e for e in events if stamp(e['start_utc']) and
                       '2026-10-29' <= stamp(e['start_utc']).astimezone(PT).date().isoformat() <= '2026-11-02']
    event_ids.update(str(e['event_id']) for e in eligible_events)
    quotes = []
    for r in c.execute("""SELECT id,event_id,league,market,selection,line,ask,fetched_at,pregame,receipt_id,volume
        FROM quotes WHERE book='Kalshi' AND market IN ('ML','SPREAD','TOTAL') AND pregame=1
        AND fetched_at>='2026-10-28' AND fetched_at<'2026-11-04'"""):
        q = dict(r)
        if str(q['event_id']) in event_ids:
            quotes.append(q)
    c.close()
    write_rows('input_schedule.jsonl.gz', raw)
    write_rows('input_events.jsonl.gz', eligible_events)
    write_rows('input_quotes.jsonl.gz', quotes)
    return raw, quotes, eligible_events


def schedules(raw, events):
    grouped, exclusions = defaultdict(list), Counter()
    for r in raw:
        try:
            meta = json.loads(r['notes'])
        except (ValueError, TypeError):
            exclusions['bad_receipt_metadata'] += 1
            continue
        start, at = stamp(meta.get('start_utc')), stamp(r['fetched_at'])
        if not start or not at or at >= start or not r['source'].startswith('espn_game_capture:pregame:'):
            exclusions['unproved_pregame_receipt'] += 1
            continue
        if start.astimezone(PT).date().isoformat() != r['game_date']:
            exclusions['pt_date_conflict'] += 1
            continue
        grouped[r['event_key']].append(dict(r, start=start.isoformat(), sport=r['sport'].lower()))
    out = []
    for key, rr in grouped.items():
        if len({r['start'] for r in rr}) != 1:
            exclusions['conflicting_scheduled_start'] += 1
            continue
        r = rr[0]
        start = stamp(r['start'])
        decision = start-timedelta(minutes=30)
        if min(stamp(x['fetched_at']) for x in rr) > decision:
            exclusions['schedule_not_captured_by_decision'] += 1
            continue
        e = fixture_match(r, events)
        if not e:
            exclusions['no_unique_exact_fixture'] += 1
            continue
        # One fixture once even if two source systems use different event keys.
        out.append(dict(event_key=key, event_id=e['event_id'], sport=r['sport'], date=r['game_date'],
                        season=r['season'], home=r['home'], away=r['away'], home_name=e['home'],
                        away_name=e['away'], start=r['start'], decision=decision.isoformat(),
                        receipts=rr))
    dedup = {}
    for r in sorted(out, key=lambda r: r['event_key']):
        key = r['sport'], r['event_id'], r['start']
        if key in dedup:
            dedup[key]['receipts'].extend(r['receipts'])
            exclusions['duplicate_source_fixture'] += 1
        else:
            dedup[key] = r
    return list(dedup.values()), dict(exclusions)


def is_normal(s, market, threshold):
    if market == 'ML':
        return True
    for r in s['receipts']:
        if stamp(r['fetched_at']) > stamp(s['decision']):
            continue
        if r['market'] == ('spread' if market == 'SPREAD' else 'total') and r['line'] is not None:
            target = -r['line'] if market == 'SPREAD' else r['line']
            if abs(target-threshold) < 1e-8:
                return True
    return False


def admission(r, veto=True, normal=False):
    reasons = []
    if normal and not r['is_normal']:
        reasons.append('no_exact_prior_main_reference')
    if r['model_p'] < (.55 if normal else .85):
        reasons.append('below_probability_floor')
    if not .10 <= r['ask'] <= .97:
        reasons.append('price_outside_registered_range')
    if r['risk_p']-r['cost'] < .03-1e-12:
        reasons.append('insufficient_net_edge')
    if veto and abs(r['model_p']-r['market_p']) > .10+1e-12:
        reasons.append('model_market_disagreement')
    return reasons


def select_rows(rows, veto=True, normal=False):
    candidates = [r for r in rows if not admission(r, veto, normal)]
    candidates.sort(key=lambda r: (-(r['risk_p']-r['cost']), r['market'], r['selection'], r['line'] or 0, r['quote_id']))
    out, seen = [], set()
    for r in candidates:
        if r['event_id'] not in seen:
            seen.add(r['event_id'])
            out.append(r['row_key'])
    return out


def prepare():
    if (HERE/'forecast_lock.json').exists():
        verify_lock()
        print('Existing immutable forecast lock verified; not rebuilding selections.')
        return
    reg = load('registration.json')
    if digest(HERE/'PROMPT.md') != reg['prompt_sha256']:
        raise RuntimeError('Registration changed')
    if not (HERE/'input_scores.json.gz').exists():
        (HERE/'input_scores.json.gz').write_bytes(SOURCE.read_bytes())
    with gzip.open(HERE/'input_scores.json.gz', 'rt') as f:
        scores = json.load(f)
    raw, quotes, events = extract_inputs()
    schedule, sched_exclusions = schedules(raw, events)
    models, histories, artifacts = fit_models(scores)
    quote_pairs, quote_exclusions = pairs(quotes)
    predictions, closes, fixture_log = [], [], []
    for s in sorted(schedule, key=lambda r: (r['date'], r['sport'], r['event_id'])):
        sp = s['sport']
        model, scales = models[sp]
        x, asof = features(histories[sp], sp, s['date'], s['season'], s['home'], s['away'])
        assert asof < s['date'] and artifacts[sp]['residual_cutoff'] < s['date']
        means = model.predict([x])[0]
        n = Counter()
        for (eid, market, threshold), pp in quote_pairs.items():
            if eid != s['event_id']:
                continue
            entry = [p for p in pp if stamp(p['at']) <= stamp(s['decision'])]
            close = [p for p in pp if stamp(s['start'])-timedelta(minutes=15) <= stamp(p['at']) < stamp(s['start'])]
            if not entry:
                n['no_paired_quote_before_decision'] += 1
                continue
            entry = entry[-1]
            age = (stamp(s['decision'])-stamp(entry['at'])).total_seconds()/60
            if age > 1440:
                n['older_than_24h'] += 1
                continue
            center = means[0]+means[1] if market == 'TOTAL' else means[0]-means[1]
            sd = scales['total' if market == 'TOTAL' else 'margin']
            p_upper = tail(center, sd, threshold)
            for upper in (True, False):
                q, other = entry['upper' if upper else 'lower'], entry['lower' if upper else 'upper']
                key = f"{eid}:{market}:{threshold}:{int(upper)}"
                model_p = p_upper if upper else 1-p_upper
                row = dict(row_key=key, sport=sp, event_id=eid, event_key=s['event_key'], date=s['date'],
                    home=s['home'], away=s['away'], home_name=s['home_name'], away_name=s['away_name'],
                    market=market, selection=q['selection'], line=q['line'], threshold=threshold, upper=upper,
                    decision=s['decision'], start=s['start'], quote_at=entry['at'], quote_id=q['id'],
                    paired_quote_id=other['id'], receipt_id=q['receipt_id'], ask=q['ask'], other_ask=other['ask'],
                    quote_age_minutes=age, fresh=age <= 15, is_normal=is_normal(s, market, threshold),
                    model_p=float(model_p), market_p=q['ask']/(q['ask']+other['ask']), risk_p=max(.001, model_p-.05),
                    cost=unit_cost(q['ask']), features=x, features_asof=asof, means=means.tolist(),
                    ticker=None, historical_depth_verified=False, original_forecast_issued=False,
                    series_fees_verified=False, policy='G01-game-admission-round1')
                for veto, normal, label in [(False, False, 'control'), (True, False, 'veto'), (True, True, 'normal')]:
                    row[label+'_rejections'] = admission(row, veto, normal)
                predictions.append(row)
                n['fresh_side_rows' if age <= 15 else 'stale_side_rows'] += 1
                if close:
                    z = close[-1]
                    a, b = z['upper' if upper else 'lower'], z['lower' if upper else 'upper']
                    closes.append(dict(row_key=key, close_at=z['at'], close_quote_id=a['id'],
                        close_paired_quote_id=b['id'], close_ask=a['ask'], close_other_ask=b['ask'],
                        close_fair=a['ask']/(a['ask']+b['ask']), exact_numeric_contract=True,
                        exact_ticker_verified=False))
        fixture_log.append({k: v for k, v in s.items() if k != 'receipts'} | dict(counts=dict(n), features_asof=asof))
    selections = {}
    for age, suffix in [(15, 'fresh'), (1440, 'age24h')]:
        pool = [r for r in predictions if r['quote_age_minutes'] <= age]
        for veto, normal, label in [(False, False, 'control'), (True, False, 'veto'), (True, True, 'normal')]:
            selections[label+'_'+suffix] = select_rows(pool, veto, normal)
    save('model_artifacts.json', artifacts)
    save('coverage_pregrade.json', dict(schedule_receipt_rows=len(raw), raw_quote_rows=len(quotes),
        schedule_exclusions=sched_exclusions, quote_exclusions=quote_exclusions,
        fixtures=fixture_log, per_sport=dict(Counter(s['sport'] for s in schedule)),
        no_observed_team_totals=True, no_live_replay=True,
        cfb_missing=not any(s['sport'] == 'cfb' for s in schedule)))
    write_rows('forecasts.jsonl.gz', predictions)
    write_rows('closes.jsonl.gz', closes)
    save('selections.json', selections)
    names = ['PROMPT.md', 'registration.json', 'experiment.py', 'input_scores.json.gz',
             'input_schedule.jsonl.gz', 'input_events.jsonl.gz', 'input_quotes.jsonl.gz',
             'model_artifacts.json', 'forecasts.jsonl.gz', 'closes.jsonl.gz', 'selections.json', 'coverage_pregrade.json']
    save('forecast_lock.json', dict(locked_at=now(), outcome_stage_run=False,
        hashes={name: digest(HERE/name) for name in names}, rows=len(predictions),
        selection_counts={k: len(v) for k, v in selections.items()}))
    print(json.dumps(dict(forecasts=len(predictions), selected={k: len(v) for k, v in selections.items()},
                          fixtures=dict(Counter(s['sport'] for s in schedule))), indent=2))


def verify_lock():
    lock = load('forecast_lock.json')
    for name, sha in lock['hashes'].items():
        if digest(HERE/name) != sha:
            raise RuntimeError('Locked input/code changed: '+name)
    return lock


def extract_outcomes():
    if (HERE/'input_outcomes.json').exists():
        return load('input_outcomes.json')
    c = ro('game_lines')
    gl = [dict(r) for r in c.execute('SELECT * FROM game_results')]
    c.close()
    c = ro('master')
    master = [dict(r) for r in c.execute("""SELECT event_id,league,start_utc,home,away,completed,home_score,away_score
                                            FROM events WHERE league IN ('nba','nhl','nfl','cfb')""")]
    c.close()
    out = dict(extracted_at=now(), forecast_lock_sha256=digest(HERE/'forecast_lock.json'), game_lines=gl, master=master)
    save('input_outcomes.json', out)
    return out


def grade_row(row, outcomes):
    gl = outcomes['game_lines'].get(row['event_key'])
    e = outcomes['master'].get(row['event_id'])
    scores, sources = [], []
    if gl and gl['home_score'] is not None and gl['away_score'] is not None:
        scores.append((gl['home_score'], gl['away_score']))
        sources.append('game_lines.game_results')
    if e and e['completed'] and e['home_score'] is not None and e['away_score'] is not None:
        if stamp(e['start_utc']) == stamp(row['start']):
            scores.append((e['home_score'], e['away_score']))
            sources.append('master.events')
    if len(set(scores)) > 1:
        return dict(y=None, grade_status='conflicting_finals', final_sources=sources, finals=scores)
    if not scores:
        return dict(y=None, grade_status='unresolved_finals', final_sources=sources)
    h, a = scores[0]
    actual = h+a if row['market'] == 'TOTAL' else h-a
    if actual == row['threshold']:
        return dict(y=None, grade_status='push_or_tie_unverified_settlement', final_sources=sources,
                    home_score=h, away_score=a)
    y = int(actual > row['threshold']) if row['upper'] else int(actual < row['threshold'])
    return dict(y=y, grade_status='binary', independent_final_agreement=len(scores) >= 2,
                final_sources=sources, home_score=h, away_score=a)


def bootstrap(rows):
    dates = sorted({r['date'] for r in rows})
    if len(dates) < 2:
        return None
    # Each draw retains all outcomes/rungs/markets on the sampled dates.
    values = []
    for date in dates:
        rr = [r for r in rows if r['date'] == date]
        settled = [r for r in rr if r['y'] is not None]
        cl = [r for r in rr if r.get('close_fair') is not None]
        def ll(p, y):
            return -y*np.log(np.clip(p, 1e-8, 1-1e-8))-(1-y)*np.log(np.clip(1-p, 1e-8, 1-1e-8))
        values.append([len(settled), sum(r['cost'] for r in rr),
            sum(r['y'] or 0 for r in rr)-sum(r['cost'] for r in rr),
            sum(r['model_p']-r['y'] for r in settled),
            sum((r['market_p']-r['y'])**2-(r['model_p']-r['y'])**2 for r in settled),
            sum(ll(r['market_p'], r['y'])-ll(r['model_p'], r['y']) for r in settled),
            len(cl), sum(r['close_fair']-r['cost'] for r in cl)])
    a = np.array(values, float)
    rng = np.random.default_rng(SEED)
    sampled = a[rng.integers(0, len(dates), (10000, len(dates)))].sum(axis=1)
    out = {}
    for key, numerator, denom in [('roi_lower', 2, 1), ('calibration_gap', 3, 0),
                                   ('brier_gain', 4, 0), ('logloss_gain', 5, 0), ('net_close_value', 7, 6)]:
        valid = sampled[:, denom] > 0
        out[key] = np.quantile(sampled[valid, numerator]/sampled[valid, denom], [.025, .975]).tolist() if valid.any() else None
    out['dates'] = len(dates)
    out['descriptive_only'] = len(dates) < 60
    return out


def summary(rows):
    settled = [r for r in rows if r['y'] is not None]
    n, m = len(rows), len(settled)
    debit = sum(r['cost'] for r in rows)
    payout = sum(r['y'] for r in settled)
    p = np.array([r['model_p'] for r in settled])
    b = np.array([r['market_p'] for r in settled])
    y = np.array([r['y'] for r in settled])
    cl = [r for r in rows if r.get('close_fair') is not None]
    def mean(v):
        return float(np.mean(v)) if len(v) else None
    def ll(z):
        return mean(-y*np.log(np.clip(z, 1e-8, 1-1e-8))-(1-y)*np.log(np.clip(1-z, 1e-8, 1-1e-8)))
    return dict(n=n, settled=m, unresolved=n-m, events=len({r['event_id'] for r in rows}),
        dates=len({r['date'] for r in rows}), wins=payout, mean_p=mean(p), hit=mean(y),
        brier=mean((p-y)**2), market_brier=mean((b-y)**2), logloss=ll(p), market_logloss=ll(b),
        calibration_gap=mean(p-y), debit=debit, payout=payout,
        roi_bounds=[(payout-debit)/debit, (payout+n-m-debit)/debit] if debit else None,
        close_coverage=len(cl)/n if n else 0., close_n=len(cl),
        verified_ticker_close_coverage=0.,
        net_close_value=mean([r['close_fair']-r['cost'] for r in cl]),
        fair_close_movement=mean([r['close_fair']-r['market_p'] for r in cl]),
        independent_finals=sum(r.get('independent_final_agreement', False) for r in settled),
        interval=bootstrap(rows), status_counts=dict(Counter(r['grade_status'] for r in rows)))


def gates(s):
    ci = s['interval'] or {}
    def positive(key):
        return ci.get(key) is not None and ci[key][0] > 0
    cal = ci.get('calibration_gap')
    return dict(sample=s['settled'] >= 500 and s['events'] >= 200 and s['dates'] >= 60,
        positive_roi=positive('roi_lower'), positive_close_value=positive('net_close_value'),
        proper_scores=positive('brier_gain') and positive('logloss_gain'),
        selected_calibration=cal is not None and cal[0] >= -.03 and cal[1] <= .03,
        exact_close=s['verified_ticker_close_coverage'] >= .80,
        execution_evidence=False, original_probability_issuance=False,
        fresh_prospective_confirmation=False)


def grade():
    lock = verify_lock()
    raw_outcomes = extract_outcomes()
    assert raw_outcomes['forecast_lock_sha256'] == digest(HERE/'forecast_lock.json')
    outcomes = {'game_lines': {r['event_key']: r for r in raw_outcomes['game_lines']},
                'master': {r['event_id']: r for r in raw_outcomes['master']}}
    closes = {r['row_key']: r for r in read_rows('closes.jsonl.gz')}
    rows = []
    for r in read_rows('forecasts.jsonl.gz'):
        rows.append(r | closes.get(r['row_key'], {}) | grade_row(r, outcomes))
    write_rows('graded.jsonl.gz', rows)
    selected = load('selections.json')
    metrics = dict(locked_at=lock['locked_at'], graded_at=now(), periods={}, segments={}, fee_slippage={})
    for label, pred in [('primary_nov2', lambda r: r['date'] == '2026-11-02'),
                        ('diagnostic_oct29_nov1', lambda r: r['date'] < '2026-11-02'), ('all_descriptive', lambda r: True)]:
        block = metrics['periods'][label] = {}
        for name, keys in selected.items():
            keys = set(keys)
            rr = [r for r in rows if pred(r) and r['row_key'] in keys]
            block[name] = summary(rr)
            if name == 'veto_fresh':
                for r in rr:
                    segment = ':'.join([r['sport'], r['market'], r['selection'], 'normal' if r['is_normal'] else 'alt'])
                    metrics['segments'].setdefault(label, {}).setdefault(segment, []).append(r)
        for name, filt in [('all_fresh', lambda r: r['fresh']), ('p85_fresh', lambda r: r['fresh'] and r['model_p'] >= .85),
                           ('p90_fresh', lambda r: r['fresh'] and r['model_p'] >= .90),
                           ('p95_fresh', lambda r: r['fresh'] and r['model_p'] >= .95)]:
            block[name] = summary([r for r in rows if pred(r) and filt(r)])
        block['by_sport_market'] = {}
        for sport in SPORTS:
            for market in ('ML', 'SPREAD', 'TOTAL', 'TEAM_TOTAL'):
                rr = [r for r in rows if pred(r) and r['fresh'] and r['sport'] == sport and r['market'] == market]
                block['by_sport_market'][sport+':'+market] = summary(rr)
    for label, segments in metrics['segments'].items():
        for segment, rr in segments.items():
            s = summary(rr)
            segments[segment] = dict(summary=s, gates=gates(s), passed=all(gates(s).values()))
    for name, keys in selected.items():
        keys = set(keys)
        rr = [r for r in rows if r['date'] == '2026-11-02' and r['row_key'] in keys]
        metrics['fee_slippage'][name] = {}
        for quantum in ('.01', '.0001'):
            for extra in (0., .01, .02):
                sr = [r | dict(cost=unit_cost(r['ask'], quantum, extra)) for r in rr]
                metrics['fee_slippage'][name][f'{quantum}_plus{extra}'] = summary(sr)
    calibration = []
    for period, pred in [('primary_nov2', lambda r: r['date'] == '2026-11-02'),
                         ('diagnostic_oct29_nov1', lambda r: r['date'] < '2026-11-02')]:
        for sport in SPORTS:
            for market in ('ML', 'SPREAD', 'TOTAL'):
                for side in ('home', 'away', 'over', 'under'):
                    for lo in range(0, 100, 10):
                        rr = [r for r in rows if pred(r) and r['fresh'] and r['sport'] == sport and
                              r['market'] == market and r['selection'] == side and lo/100 <= r['model_p'] < (lo+10)/100]
                        if rr:
                            calibration.append(dict(period=period, sport=sport, market=market, side=side,
                                                    bucket=f'{lo}-{lo+10}', result=summary(rr)))
    save('calibration.json', calibration)
    save('metrics.json', metrics)
    save('promotion.json', dict(decision='REJECT', promoted_segments=[], model_changed=False,
        builders_changed=False, real_stake=0, reason='No segment satisfies all preregistered admission gates.',
        registration_sha256=digest(HERE/'PROMPT.md'), forecast_lock_sha256=digest(HERE/'forecast_lock.json')))
    print(json.dumps(metrics['periods']['primary_nov2'], indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['prepare', 'grade'])
    args = parser.parse_args()
    {'prepare': prepare, 'grade': grade}[args.stage]()
