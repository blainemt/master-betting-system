"""R5 fixed earlier-season market-residual experiments. Offline; databases read-only.
Run: python3 research/edge_lab/r5_run.py
No production imports with side effects; no network, cache writes, or runtime hooks.
"""
from __future__ import annotations
import csv
import hashlib
import json
import math
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.optimize import minimize
from scipy.special import expit, logit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from odds_hist import eval as ev
from edge_lab.stats import bh

OUT = Path(__file__).resolve().parent
CONFIG = [(1, 'basketball_nba', 'player_points', None),
          (2, 'basketball_nba', 'player_assists', 'player_points'),
          (3, 'icehockey_nhl', 'player_points', 'player_shots_on_goal')]
REPS = 9999
OUTCOME_EXCLUSIONS = []
REGULAR_METADATA_FILES = set()
ORIGINAL_OUTCOMES = ev.outcomes


def safe_outcomes(root, league):
    """Same NHL outcome semantics as eval; reject cached error envelopes lacking id."""
    if league != 'nhl':
        return ORIGINAL_OUTCOMES(root, league)
    names = {}
    for folder in ('nhl_v2/stats', 'nhl_v2/complete_stats'):
        for path in (root/'raw'/folder).glob('*.json'):
            for r in json.loads(path.read_text()).get('data', []):
                if r.get('skaterFullName'):
                    names[str(r['playerId'])] = r['skaterFullName']
    path = root/'raw/nhl_names.json'
    if path.exists():
        for k, v in json.loads(path.read_text()).items():
            names.setdefault(k, v)
    for path in (root/'raw/nhl_v2/rosters').glob('*.json'):
        for group in json.loads(path.read_text()).values():
            if isinstance(group, list):
                for p in group:
                    names.setdefault(str(p['id']), p['firstName']['default']+' '+p['lastName']['default'])
    rows, seen = [], set()
    for folder in ('nhl_v2/box', 'nhl_box'):
        for path in sorted((root/'raw'/folder).glob('*.json')):
            d = json.loads(path.read_text())
            if 'id' not in d:
                OUTCOME_EXCLUSIONS.append(dict(path=str(path.relative_to(ROOT)), reason='cached envelope lacks game id'))
                continue
            gid = str(d['id'])
            if gid in seen or not ev.nhl_regular(d) or d.get('gameState') not in ('OFF', 'FINAL'):
                continue
            seen.add(gid)
            for side in ('homeTeam', 'awayTeam'):
                for group in ('forwards', 'defense'):
                    for p in d.get('playerByGameStats', {}).get(side, {}).get(group, []):
                        if p.get('toi') in (None, '0:00', '00:00', '0:00:00'):
                            continue
                        pid = str(p['playerId'])
                        rows.append(dict(gid=gid, pid=pid, name=names.get(pid, p.get('name', {}).get('default', '')),
                                         start=d['startTimeUTC'], date=d['gameDate'], sog=p.get('sog', 0),
                                         points=p.get('points', p.get('goals', 0)+p.get('assists', 0))))
    return rows


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def season(date):
    return int(date[:4]) - (int(date[5:7]) < 7)


def half(x):
    return math.isfinite(x) and abs(x % 1 - .5) < 1e-9


def valid(q):
    return all(math.isfinite(q[k]) and abs(q[k]) >= 100 for k in ('over_price', 'under_price')) and q['book'].lower() not in {
        'kalshi', 'dabble', 'underdog', 'prizepicks', 'draftkings_pick6', 'pick6'}


def observed_median(qs, side):
    qs = sorted(qs, key=lambda q: (ev.decimal(q[side + '_price']), q['book']))
    q = qs[(len(qs) - 1) // 2]
    return ev.decimal(q[side + '_price']), q['book'], q['snapshot_ts']


def regular_games():
    good = set()
    files = {}
    nba_regular = set()
    for path in sorted((ROOT/'data/raw/nba_v2/scoreboard').glob('*.json')):
        d = json.loads(path.read_text())
        REGULAR_METADATA_FILES.add(path)
        for event in d.get('events', []):
            if event.get('season', {}).get('type') == 2:
                nba_regular.add(str(event['id']))
    for sport, folders in [('basketball_nba', ('nba_v2/box', 'nba_box')),
                           ('icehockey_nhl', ('nhl_v2/box', 'nhl_box'))]:
        seen = set()
        for folder in folders:
            for p in sorted((ROOT / 'data/raw' / folder).glob('*.json')):
                d = json.loads(p.read_text())
                gid = str(d.get('id', ''))
                if not gid or gid in seen:
                    continue
                seen.add(gid)
                if sport == 'basketball_nba':
                    typ = d.get('season_type', d.get('header', {}).get('season', {}).get('type'))
                    names = [t.get('team', {}).get('displayName', '').lower() for t in d.get('teams', [])]
                    # The neutral Cup final is not a regular-season statistical game.
                    date = d.get('date', '')[:10]
                    cup_final = date in {'2023-12-09', '2024-12-17', '2025-12-16'}
                    ok = (typ == 2 or (typ is None and gid in nba_regular)) and not cup_final and not any('all-star' in n or 'team ' in n for n in names)
                else:
                    ok = ev.nhl_regular(d) and d.get('gameState') in ('OFF', 'FINAL')
                if ok:
                    good.add((sport, gid))
                    files[sport, gid] = p
    return good, files


def quote_metadata(db, sport, markets):
    """No outcomes: latest safe book quotes and pre-outcome modal auxiliary strikes."""
    latest = {}
    counters = Counter()
    for row in db.execute('SELECT * FROM prop_lines WHERE sport=?', (sport,)):
        q = dict(row)
        if q['market'] not in markets:
            continue
        if not valid(q):
            counters['invalid_price_or_venue'] += 1
            continue
        if (ev.utc(q['commence_time']) - ev.utc(q['snapshot_ts'])).total_seconds() < 300:
            counters['unsafe_timestamp'] += 1
            continue
        k = (q['event_id'], q['market'], ev.norm(q['player']), q['book'])
        if k not in latest or q['snapshot_ts'] > latest[k]['snapshot_ts']:
            latest[k] = q
    groups = defaultdict(list)
    for (eid, mk, name, _), q in latest.items():
        groups[eid, mk, name, q['line']].append(q)
    modal = {}
    for (eid, mk, name, line), qs in groups.items():
        rank = (-len(qs), abs(np.mean([ev.devig(q['over_price'], q['under_price']) for q in qs]) - .5), line)
        k = (eid, mk, name)
        if k not in modal or rank < modal[k][0]:
            modal[k] = (rank, qs)
    return modal, dict(counters)


def panel(db, sport, targets, auxiliary, regular):
    _, modal, cov = ev.contracts(db, ROOT / 'data', sport, sorted(set(targets + auxiliary)), include_quotes=True)
    metadata, quote_audit = quote_metadata(db, sport, set(targets + auxiliary))
    rows = defaultdict(list)
    exclusions = defaultdict(Counter)
    for number, sp, target, aux in CONFIG:
        if sp != sport:
            continue
        for r in modal:
            if r['market'] != target or season(r['date']) not in (2023, 2024, 2025):
                continue
            reason = None
            if (sport, r['gid']) not in regular:
                reason = 'not_certified_regular'
            elif not half(r['line']):
                reason = 'non_half_target'
            qs = [q for q in r['quotes'] if valid(q)]
            if not reason and len(qs) < 2:
                reason = 'fewer_than_two_target_books'
            aux_qs = None
            if not reason and aux:
                # Only source-name identity agreement is used for auxiliary quotes.
                # This does not require an auxiliary outcome or its successful box join.
                names = {ev.norm(q['player']) for q in qs}
                choices = [metadata[r['event_id'], aux, name][1] for name in sorted(names)
                           if (r['event_id'], aux, name) in metadata]
                if len(choices) != 1:
                    reason = 'missing_or_ambiguous_auxiliary_modal'
                else:
                    aux_qs = choices[0]
                    by = {q['book']: q for q in aux_qs}
                    qs = [q for q in qs if q['book'] in by and q['snapshot_ts'] == by[q['book']]['snapshot_ts']]
                    if len(qs) < 2:
                        reason = 'fewer_than_two_synchronized_common_books'
                    else:
                        aux_qs = [by[q['book']] for q in qs]
            if reason:
                exclusions[number][reason] += 1
                continue
            p0 = float(np.median([ev.devig(q['over_price'], q['under_price']) for q in qs]))
            z = {k: r[k] for k in ('event_id', 'gid', 'pid', 'date', 'player', 'line', 'actual', 'y')}
            z.update(sport=sport, season=season(r['date']), p0=p0, books=len(qs),
                     min_snapshot=min(q['snapshot_ts'] for q in qs), max_snapshot=max(q['snapshot_ts'] for q in qs),
                     commence=qs[0]['commence_time'])
            for side in ('over', 'under'):
                z[side + '_decimal'], z[side + '_book'], z[side + '_snapshot'] = observed_median(qs, side)
            z['features'] = [math.log(r['line'] + .5)]
            if aux:
                line = aux_qs[0]['line']
                ap = float(np.median([ev.devig(q['over_price'], q['under_price']) for q in aux_qs]))
                z.update(aux_line=line, aux_p0=ap)
                z['features'] += [math.log((line + .5) / (r['line'] + .5)), float(logit(ap))]
            assert z['actual'] != z['line']
            assert all((ev.utc(q['commence_time']) - ev.utc(q['snapshot_ts'])).total_seconds() >= 300 for q in qs)
            rows[number].append(z)
    clean_cov = {k: v for k, v in cov.items() if k not in ('unmatched', 'push_modal_references', 'push_contracts')}
    clean_cov['unmatched_reasons'] = dict(Counter(r['reason'] for r in cov['unmatched']))
    return rows, {str(k): dict(v) for k, v in exclusions.items()}, {'joins': clean_cov, 'quotes': quote_audit}


def design(rows, means, scales, width, players=None):
    raw = np.array([r['features'][:width] for r in rows])
    x = np.column_stack([np.ones(len(rows)), np.clip((raw - means) / scales, -5, 5)])
    x = sparse.csr_matrix(x)
    if players is not None:
        rr, cc = [], []
        for i, r in enumerate(rows):
            if r['pid'] in players:
                rr.append(i); cc.append(players[r['pid']])
        x = sparse.hstack([x, sparse.csr_matrix((np.ones(len(rr)), (rr, cc)), shape=(len(rows), len(players)))], format='csr')
    return x


def fit_predict(train, test, number, candidate):
    width = len(train[0]['features']) if candidate else 1
    a = np.array([r['features'][:width] for r in train])
    means = a.mean(axis=0); scales = np.maximum(a.std(axis=0), 1e-6)
    players = {p: i for i, p in enumerate(sorted({r['pid'] for r in train}))} if candidate and number == 1 else None
    x = design(train, means, scales, width, players)
    y = np.array([r['y'] for r in train]); offset = logit([r['p0'] for r in train])
    def fun(beta):
        eta = offset + x @ beta
        return float(np.sum(np.logaddexp(0, eta) - y * eta) + 10 * (beta @ beta)), np.asarray(x.T @ (expit(eta) - y)).ravel() + 20 * beta
    fit = minimize(fun, np.zeros(x.shape[1]), jac=True, method='L-BFGS-B', options={'maxiter': 2000, 'ftol': 1e-12, 'gtol': 1e-7})
    if not fit.success:
        raise RuntimeError(f'Failed frozen fit {number}/{candidate}: {fit.message}')
    xt = design(test, means, scales, width, players)
    p = np.clip(expit(logit([r['p0'] for r in test]) + xt @ fit.x), 1e-6, 1-1e-6)
    coef = dict(success=bool(fit.success), objective=float(fit.fun), max_abs_gradient=float(np.max(np.abs(fit.jac))),
                means=means.tolist(), scales=scales.tolist(), coefficients=fit.x[:width+1].tolist(),
                player_coefficients={k: float(fit.x[width+1+i]) for k, i in players.items()} if players is not None else {},
                unseen_test_player_rows=sum(r['pid'] not in players for r in test) if players is not None else None)
    return p, coef


def infer(values, events, seed):
    values = np.asarray(values, float)
    games = sorted(set(events)); n = len(values)
    if not n:
        return dict(n=0, games=0, effect=None, ci=[None, None], p=1., reason='empty')
    ix = {e: i for i, e in enumerate(games)}
    idx = np.array([ix[e] for e in events]); counts = np.bincount(idx); sums = np.bincount(idx, weights=values)
    obs = float(values.mean()); rng = np.random.Generator(np.random.PCG64(seed)); means = []
    for start in range(0, REPS, 128):
        draw = rng.integers(0, len(games), (min(128, REPS-start), len(games)))
        means.extend((sums[draw].sum(axis=1) / counts[draw].sum(axis=1)).tolist())
    means = np.array(means)
    reason = 'underpowered' if len(games) < 30 else 'constant' if np.ptp(values) <= 1e-15 else 'measured'
    p = (1 + int(np.sum(means - obs >= obs))) / (REPS + 1) if reason == 'measured' else 1.
    return dict(n=n, games=len(games), effect=obs, ci=np.quantile(means, [.025, .975]).tolist(), p=p, reason=reason)


def loss(y, p):
    p = np.clip(p, 1e-6, 1-1e-6)
    return -(y * np.log(p) + (1-y) * np.log1p(-p))


def evaluate(number, rows):
    rows = sorted(rows, key=lambda r: (r['date'], r['event_id'], r['pid']))
    train = [r for r in rows if r['season'] in (2023, 2024)]
    test = [r for r in rows if r['season'] == 2025]
    train_games = len({r['event_id'] for r in train})
    result = dict(id=f'R5-{number:02}', train_n=len(train), train_games=train_games,
                  train_dates=[min((r['date'] for r in train), default=None), max((r['date'] for r in train), default=None)],
                  test_dates=[min((r['date'] for r in test), default=None), max((r['date'] for r in test), default=None)])
    if len(train) < 500 or train_games < 50 or not test:
        result['unavailable'] = 'insufficient earlier-season fit or test data'
        result['endpoints'] = {k: dict(infer([], [], 0), q=1.) for k in 'ABC'}
        return result, []
    assert max(r['date'] for r in train) < min(r['date'] for r in test)
    base, basefit = fit_predict(train, test, number, False)
    cand, candfit = fit_predict(train, test, number, True)
    result['basefit'] = basefit; result['candidatefit'] = candfit
    y = np.array([r['y'] for r in test]); p0 = np.array([r['p0'] for r in test]); events = [r['event_id'] for r in test]
    gains = [loss(y, p0)-loss(y, cand), loss(y, base)-loss(y, cand)]
    result['endpoints'] = {k: infer(gains[j], events, 20261029+100*number+j+1) for j, k in enumerate('AB')}
    result['scores'] = {name: dict(brier=float(np.mean((p-y)**2)), logloss=float(np.mean(loss(y, p)))) for name, p in [('median_nv', p0), ('base', base), ('candidate', cand)]}
    result['brier_gains'] = {name: float(np.mean((p-y)**2-(cand-y)**2)) for name, p in [('median_nv', p0), ('base', base)]}
    bets, bevents, profits = [], [], []
    for i, r in enumerate(test):
        overev = cand[i] * r['over_decimal']-1; underev = (1-cand[i])*r['under_decimal']-1
        side = 'over' if overev >= underev else 'under'
        selected = max(overev, underev) >= .03 and abs(cand[i]-p0[i]) >= .03
        profit = (r[side+'_decimal']-1 if bool(y[i]) == (side == 'over') else -1.) if selected else None
        if selected:
            profits.append(profit); bevents.append(r['event_id']); bets.append((int(profit > 0), side))
        r.update(base=float(base[i]), candidate=float(cand[i]), ll_gain_nv=float(gains[0][i]), ll_gain_base=float(gains[1][i]),
                 selected=selected, selected_side=side if selected else '', profit=profit)
    result['endpoints']['C'] = infer(profits, bevents, 20261029+100*number+3)
    result['bet_summary'] = dict(wins=sum(x[0] for x in bets), losses=sum(1-x[0] for x in bets), sides=dict(Counter(x[1] for x in bets)))
    return result, test


def self_checks():
    # Deterministic research invariants, including whole-game resampling.
    qs = [dict(book=b, snapshot_ts='2025-01-01', over_price=p) for b, p in [('a', -110), ('b', -120), ('c', 100), ('d', 110)]]
    assert observed_median(qs, 'over')[:2] == (ev.decimal(-110), 'a')
    assert half(.5) and half(22.5) and not half(2.)
    assert season('2025-06-30') == 2024 and season('2025-07-01') == 2025
    a = infer([1., -1., 1., -1.], ['a','a','b','b'], 1)
    assert a['ci'] == [0., 0.] and a['p'] == 1.
    assert bh([.01, .04, 1.]) == [.03, .06, 1.]


def main():
    self_checks()
    ev.outcomes = safe_outcomes
    regular, raw_files = regular_games()
    print('Regular-game metadata loaded', flush=True)
    db = sqlite3.connect(f'file:{ROOT / "data/odds_hist.db"}?mode=ro', uri=True); db.row_factory = sqlite3.Row
    result = dict(prereg_commit='383a68f', protocol_sha256=digest(OUT/'HYPOTHESES_R5.md'),
                  source_db_sha256=digest(ROOT/'data/odds_hist.db'), bootstrap_reps=REPS,
                  family_size=9, bh_level=.10, coverage={}, hypotheses=[], limitations=[
                      'Previously examined historical seasons: chronological OOS, not blind confirmation.',
                      'Archived pregame prices are closing proxies; no later independent closes or measured CLV.',
                      'Fixed-fit game bootstrap does not incorporate training-parameter uncertainty.',
                      'Historical box-cache retrieval vintage is not certified; outcomes only, no box predictor features.',
                      'No evidence of live cal_blend superiority; no runtime promotion.'])
    panels = {}; exclusions = {}
    for sport in ('basketball_nba', 'icehockey_nhl'):
        cfg = [c for c in CONFIG if c[1] == sport]
        rows, exc, cov = panel(db, sport, [c[2] for c in cfg], [c[3] for c in cfg if c[3]], regular)
        panels.update(rows); exclusions.update(exc); result['coverage'][sport] = cov
        print(sport, {k: len(v) for k, v in rows.items()}, flush=True)
    db.close()
    predictions = []
    used = set()
    for num, sport, target, aux in CONFIG:
        h, rows = evaluate(num, panels.get(num, []))
        h.update(sport=sport, target=target, auxiliary=aux, exclusions=exclusions.get(str(num), {}))
        result['hypotheses'].append(h)
        for r in panels.get(num, []):
            used.add((sport, r['gid']))
        for r in rows:
            predictions.append(dict(hypothesis=h['id'], **{k: v for k, v in r.items() if k != 'features'}))
        print(h['id'], h['endpoints'], flush=True)
    endpoints = [h['endpoints'][k] for h in result['hypotheses'] for k in 'ABC']
    for e, q in zip(endpoints, bh([e['p'] for e in endpoints])):
        e['q'] = q
    for h in result['hypotheses']:
        a,b,c = [h['endpoints'][k] for k in 'ABC']
        h['proper_score_survivor'] = bool(a['n']>=500 and a['games']>=100 and all(e['q']<=.1 and e['ci'][0] is not None and e['ci'][0]>0 for e in (a,b)) and all(g>0 for g in h.get('brier_gains', {}).values()) and h.get('brier_gains'))
        h['roi_survivor'] = bool(c['n']>=200 and c['games']>=100 and c['q']<=.1 and c['ci'][0] is not None and c['ci'][0]>0 and all(e['effect'] is not None and e['effect']>0 for e in (a,b)))
        h['survivor'] = h['proper_score_survivor'] or h['roi_survivor']
    result['survivors'] = [h['id'] for h in result['hypotheses'] if h['survivor']]
    result['fdr_discoveries'] = [dict(hypothesis=h['id'], endpoint=k, **e)
                               for h in result['hypotheses'] for k, e in h['endpoints'].items()
                               if e['q'] <= .10 and e['effect'] is not None and e['effect'] > 0]
    result['raw_outcome_files'] = [{'path': str(raw_files[k].relative_to(ROOT)), 'sha256': digest(raw_files[k])} for k in sorted(used)]
    result['regular_metadata_files'] = [{'path': str(p.relative_to(ROOT)), 'sha256': digest(p)} for p in sorted(REGULAR_METADATA_FILES)]
    fields = sorted(set().union(*(r.keys() for r in predictions)))
    with (OUT/'r5_predictions.csv').open('w') as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(predictions)
    result['predictions_sha256'] = digest(OUT/'r5_predictions.csv')
    result['outcome_adapter_exclusions'] = OUTCOME_EXCLUSIONS
    (OUT/'results_r5.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print('Survivors:', result['survivors'], flush=True)


if __name__ == '__main__':
    main()
