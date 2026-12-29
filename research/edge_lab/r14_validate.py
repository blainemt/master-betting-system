"""Independent R14 validation; never imports the R14 runner or its predictors."""
from pathlib import Path
from collections import defaultdict, Counter
import gzip
import json
import math
import sqlite3
import subprocess
import sys

import numpy as np
from scipy.special import expit, logit, gammainc

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r5_run as source

ROOT = source.ROOT
RUN = ROOT/'research/loop_runs/edge_r14_2026-11-02'


def read_rows(name):
    with gzip.open(RUN/(name+'.jsonl.gz'), 'rt') as f:
        return [json.loads(line) for line in f]


def independent_history(files, sport):
    hist = defaultdict(list)
    for (sp, gid), path in files.items():
        if sp != sport:
            continue
        box = json.loads(path.read_text())
        start = box['date'] if sport == 'basketball_nba' else box['startTimeUTC']
        day = source.ev.utc(start).date().isoformat()
        if int(day[:4])-(int(day[5:7]) < 7) > 2025:
            continue
        if sport == 'basketball_nba':
            for team in box.get('players', []):
                for group in team.get('statistics', [])[:1]:
                    for a in group.get('athletes', []):
                        pid = a.get('athlete', {}).get('id')
                        if not pid or a.get('didNotPlay'):
                            continue
                        v = dict(zip(group.get('keys', []), a.get('stats', [])))
                        parts = str(v.get('minutes')).split(':')
                        try:
                            minutes = float(parts[0]) + (float(parts[1])/60 if len(parts) > 1 else 0)
                        except ValueError:
                            continue
                        if not math.isfinite(minutes) or minutes <= 0:
                            continue
                        values = {}
                        for key in ('points', 'rebounds', 'assists', 'threes'):
                            try:
                                raw = str(v['threePointFieldGoalsMade-threePointFieldGoalsAttempted']).split('-')[0] if key == 'threes' else v[key]
                                count = float(raw)
                            except (KeyError, ValueError, TypeError):
                                continue
                            if math.isfinite(count) and count >= 0 and int(count) == count:
                                values[key] = count
                        hist[str(pid)].append(dict(gid=gid, date=day, minutes=minutes, values=values,
                            starter=a.get('starter') if type(a.get('starter')) is bool else None, path=str(path.relative_to(ROOT))))
        else:
            for side in ['awayTeam', 'homeTeam']:
                for group in ['defense', 'forwards']:
                    for a in box.get('playerByGameStats', {}).get(side, {}).get(group, []):
                        try:
                            parts = str(a['toi']).split(':')
                            minutes = float(parts[0])+float(parts[1])/60
                            count = float(a['sog'])
                        except (KeyError, ValueError, TypeError, IndexError):
                            continue
                        if math.isfinite(minutes) and minutes > 0 and math.isfinite(count) and count >= 0 and count == int(count):
                            hist[str(a['playerId'])].append(dict(gid=gid, date=day, minutes=minutes, values={'sog': count},
                                starter=None, path=str(path.relative_to(ROOT))))
    for pid, rows in hist.items():
        counts = Counter(r['gid'] for r in rows)
        hist[pid] = sorted([r for r in rows if counts[r['gid']] == 1], key=lambda r: (r['date'], r['gid']))
    return hist


def valid_quote(q):
    return (q['book'].lower() not in {'kalshi', 'dabble', 'underdog', 'prizepicks', 'draftkings_pick6', 'pick6'}
            and all(math.isfinite(q[k]) and abs(q[k]) >= 100 for k in ('over_price', 'under_price')))


def decimal(value):
    return 1+value/100 if value > 0 else 1-100/value


def independent_tail(hist, stat, line):
    minutes = np.asarray([r['minutes'] for r in hist], float)
    counts = np.asarray([r['values'][stat] for r in hist], float)
    mu = sum(counts)/len(counts)
    rates = (counts+60*sum(counts)/sum(minutes))/(minutes+60)
    paired = np.array([m*r for m, r in zip(minutes, rates)])
    product = np.array([m*r for m in minutes for r in rates])
    if mu > 0:
        paired = paired*mu/np.average(paired)
        product = product*mu/np.average(product)
        # Poisson survival via the incomplete gamma, independent of runner's sf.
        pj = np.average(gammainc(math.floor(line)+1, paired))
        pi = np.average(gammainc(math.floor(line)+1, product))
    else:
        pj = pi = 0.
    assert np.isclose(paired.mean(), mu, atol=1e-12)
    assert np.isclose(product.mean(), mu, atol=1e-12)
    return float(mu), float(np.clip(pi, 1e-6, 1-1e-6)), float(np.clip(pj, 1e-6, 1-1e-6))


def bootstrap(values, events, seed):
    values = np.array(values, dtype=float)
    games = sorted(set(events))
    if not len(values):
        return dict(n=0, games=0, effect=None, ci=[None, None], p=1., reason='empty')
    buckets = {g: [] for g in games}
    for event, value in zip(events, values):
        buckets[event].append(value)
    numerators = np.array([sum(buckets[g]) for g in games])
    denominators = np.array([len(buckets[g]) for g in games])
    rng = np.random.Generator(np.random.PCG64(seed))
    samples = []
    for first in range(0, 9999, 128):
        draws = rng.integers(0, len(games), size=(min(128, 9999-first), len(games)))
        samples.extend(np.sum(numerators[draws], axis=1)/np.sum(denominators[draws], axis=1))
    mean = float(values.mean())
    samples = np.array(samples)
    reason = 'underpowered' if len(games) < 30 else 'constant' if max(values)-min(values) <= 1e-15 else 'measured'
    p = float((1+np.count_nonzero(samples-mean >= mean))/10000) if reason == 'measured' else 1.
    return dict(n=len(values), games=len(games), effect=mean, ci=np.percentile(samples, [2.5, 97.5]).tolist(), p=p, reason=reason)


def design(rows, fit, width):
    raw = np.array([r['features'][:width] for r in rows])
    return np.column_stack([np.ones(len(rows)), np.clip((raw-np.array(fit['means']))/np.array(fit['scales']), -5, 5)])


def main():
    result = json.loads((HERE/'results_r14.json').read_text())
    assert result['round'] == 'R14' and result['family_size'] == 24
    assert subprocess.check_output(['git', 'show', result['prereg_commit']+':research/edge_lab/HYPOTHESES_R14.md'], cwd=ROOT) == (HERE/'HYPOTHESES_R14.md').read_bytes()
    assert result['protocol_sha256'] == source.digest(HERE/'HYPOTHESES_R14.md')
    assert result['runner_sha256'] == source.digest(HERE/'r14_run.py')
    assert result['adapter_sha256'] == source.digest(HERE/'r5_run.py')
    assert (RUN/'results_r13.json').read_bytes() == (HERE/'results_r14.json').read_bytes()
    for rec in result['raw_source_files']:
        assert source.digest(ROOT/rec['path']) == rec['sha256'], rec['path']
    for name, digest in result['artifact_sha256'].items():
        assert source.digest(RUN/name) == digest, name
    assert result['source_db_sha256'] == result['source_db_sha256_after'] == source.digest(ROOT/'data/odds_hist.db')
    panels, predictions = defaultdict(list), defaultdict(list)
    for row in read_rows('panels'):
        panels[row['hypothesis']].append(row)
    for row in read_rows('predictions'):
        predictions[row['hypothesis']].append(row)
    receipts = {(r['hypothesis'], r['event_id'], r['pid']): r for r in read_rows('quote_history_receipts')}
    assert len(receipts) == sum(map(len, panels.values()))
    regular, files = source.regular_games()
    source.ev.outcomes = source.safe_outcomes
    db = sqlite3.connect(f'file:{ROOT/"data/odds_hist.db"}?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    contracts, histories = {}, {}
    for sport in ('basketball_nba', 'icehockey_nhl'):
        targets = sorted({h['target'] for h in result['hypotheses'] if h['sport'] == sport})
        assert sport != 'icehockey_nhl' or targets == ['player_shots_on_goal']
        _, modal, _ = source.ev.contracts(db, ROOT/'data', sport, targets, include_quotes=True)
        contracts[sport] = modal
        histories[sport] = independent_history(files, sport)
    db.close()
    n_source = 0
    n_fits = 0
    for h in result['hypotheses']:
        number = int(h['id'][-2:])
        sport = h['sport']
        stat = {'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists', 'player_threes': 'threes', 'player_shots_on_goal': 'sog'}[h['target']]
        admitted = {}
        for contract in contracts[sport]:
            if contract['market'] != h['target']:
                continue
            season = int(contract['date'][:4])-(int(contract['date'][5:7]) < 7)
            if season not in (2023, 2024, 2025) or (sport, contract['gid']) not in regular or abs(contract['line'] % 1-.5) > 1e-9:
                continue
            quotes = [q for q in contract['quotes'] if valid_quote(q)]
            if len(quotes) < 2:
                continue
            cutoff = min([source.ev.utc(quotes[0]['commence_time']).date().isoformat()] + [source.ev.utc(q['snapshot_ts']).date().isoformat() for q in quotes])
            eligible = [r for r in histories[sport].get(contract['pid'], []) if r['date'] < cutoff and stat in r['values']][-25:]
            if len(eligible) < 10:
                continue
            if number in (1, 2):
                starters = [r['starter'] for r in eligible[-10:]]
                if None in starters or (sum(starters) >= 5) != (number == 1):
                    continue
            admitted[contract['event_id'], contract['pid']] = (contract, quotes, cutoff, eligible)
        cohort = panels[h['id']]
        assert len(admitted) == len(cohort) == len({(r['event_id'], r['pid']) for r in cohort}), h['id']
        assert set(admitted) == {(r['event_id'], r['pid']) for r in cohort}, h['id']
        for r in cohort:
            n_source += 1
            c, qs, cutoff, history = admitted[r['event_id'], r['pid']]
            receipt = receipts[h['id'], r['event_id'], r['pid']]
            assert receipt['quotes'] == qs and receipt['history'] == history
            assert receipt['cutoff'] == r['history_cutoff'] == cutoff
            for key in ('gid', 'line', 'actual', 'y', 'date', 'player'):
                assert c[key] == r[key], (h['id'], key)
            assert len({q['book'] for q in qs}) >= 2
            for q in qs:
                assert q['line'] == r['line'] and (source.ev.utc(q['commence_time'])-source.ev.utc(q['snapshot_ts'])).total_seconds() >= 300
            nv = []
            for q in qs:
                a, b = 1/decimal(q['over_price']), 1/decimal(q['under_price'])
                nv.append(a/(a+b))
            assert np.isclose(np.median(nv), r['p0'], atol=1e-14)
            for side in ('over', 'under'):
                ordered = sorted(qs, key=lambda q: (decimal(q[side+'_price']), q['book']))
                q = ordered[(len(ordered)-1)//2]
                assert decimal(q[side+'_price']) == r[side+'_decimal']
                assert q['book'] == r[side+'_book'] and q['snapshot_ts'] == r[side+'_snapshot']
            mu, pi, pj = independent_tail(history, stat, r['line'])
            assert np.allclose([mu, pi, pj], [r['mu'], r['p_independent'], r['p_joint']], atol=1e-13, rtol=1e-12)
            assert np.isclose(r['paired_intensity_mean'], mu) and np.isclose(r['independent_intensity_mean'], mu)
            expected = [math.log(r['line']+.5), logit(pi)-logit(r['p0']), logit(pj)-logit(pi)]
            assert np.allclose(expected, r['features'], atol=1e-11, rtol=1e-11)
        cohort = sorted(cohort, key=lambda r: (r['date'], r['event_id'], r['pid']))
        train = [r for r in cohort if r['season'] in (2023, 2024)]
        test = [r for r in cohort if r['season'] == 2025]
        rows = predictions[h['id']]
        assert h['train_n'] == len(train) and h['train_games'] == len({r['event_id'] for r in train})
        if rows:
            assert len(train) >= 500 and h['train_games'] >= 50
            assert max(r['date'] for r in train) < min(r['date'] for r in test)
            assert len(test) == len(rows)
            for a, b in zip(test, rows):
                assert all(b[k] == v for k, v in a.items())
            for label, width in [('base', 2), ('candidate', 3)]:
                fit = h[label+'fit']
                raw = np.array([r['features'][:width] for r in train])
                assert np.allclose(raw.mean(axis=0), fit['means'])
                assert np.allclose(np.maximum(raw.std(axis=0), 1e-6), fit['scales'])
                assert not fit['player_coefficients']
                beta = np.array(fit['coefficients'])
                x = design(train, fit, width)
                y = np.array([r['y'] for r in train])
                eta = logit([r['p0'] for r in train])+x@beta
                gradient = x.T@(expit(eta)-y)+20*beta
                objective = np.sum(np.logaddexp(0, eta)-eta*y)+10*np.dot(beta, beta)
                assert np.isclose(objective, fit['objective'], atol=1e-8)
                assert np.max(abs(gradient)) < .002, (h['id'], label, gradient)
                forecast = np.clip(expit(logit([r['p0'] for r in rows])+design(rows, fit, width)@beta), 1e-6, 1-1e-6)
                assert np.allclose(forecast, [r[label] for r in rows], atol=1e-12)
                n_fits += 1
            for r in rows:
                oe, ue = r['candidate']*r['over_decimal']-1, (1-r['candidate'])*r['under_decimal']-1
                side = 'over' if oe >= ue else 'under'
                selected = max(oe, ue) >= .03 and abs(r['candidate']-r['p0']) >= .03
                assert selected == r['selected']
                if selected:
                    assert r['selected_side'] == side
                    assert r['profit'] == r[side+'_decimal']*int(bool(r['y']) == (side == 'over'))-1
        else:
            assert len(train) < 500 or h['train_games'] < 50 or not test or 'unavailable' in h
        y = np.array([r['y'] for r in rows])
        probs = {key: np.array([r[key] for r in rows]) for key in ('p0', 'base', 'candidate')}
        losses = {key: -(y*np.log(p)+(1-y)*np.log1p(-p)) for key, p in probs.items()}
        brier = {key: (y-p)**2 for key, p in probs.items()}
        for key in probs:
            if rows:
                assert np.isclose(h['scores'][key]['logloss'], losses[key].mean())
                assert np.isclose(h['scores'][key]['brier'], brier[key].mean())
        values = dict(A=losses['p0']-losses['candidate'], B=losses['base']-losses['candidate'],
                      C=[r['profit'] for r in rows if r['selected']], D=brier['base']-brier['candidate'])
        for e, key in enumerate('ABCD', 1):
            endpoint = h['endpoints'][key]
            seed = 20261102+100*number+e
            assert seed == endpoint['seed']
            events = [r['sport']+'|'+r['event_id'] for r in rows if key != 'C' or r['selected']]
            rebuilt = bootstrap(values[key], events, seed)
            for k in ('n', 'games', 'p', 'reason'):
                assert endpoint[k] == rebuilt[k], (h['id'], key, k, rebuilt[k], endpoint[k])
            if rebuilt['effect'] is not None:
                assert np.isclose(rebuilt['effect'], endpoint['effect'], atol=1e-14)
                assert np.allclose(rebuilt['ci'], endpoint['ci'], atol=1e-12)
        print(h['id'], 'raw cohorts, mixtures, fits, prices, selection and bootstrap PASS', flush=True)
    endpoints = [h['endpoints'][k] for h in result['hypotheses'] for k in 'ABCD']
    assert len(endpoints) == 24
    p = np.array([e['p'] for e in endpoints])
    order = np.argsort(p)
    q = np.ones(24)
    running = 1.
    for rank in range(24, 0, -1):
        j = order[rank-1]
        running = min(running, p[j]*24/rank)
        q[j] = running
    assert np.allclose(q, [e['q'] for e in endpoints], atol=1e-14)
    for h in result['hypotheses']:
        c = h['endpoints']['C']
        go = c['n'] >= 200 and c['games'] >= 100 and all(e['q'] <= .1 and e['ci'][0] is not None and e['ci'][0] > 0 for e in h['endpoints'].values())
        assert go == h['go'] and not h['promoted']
    before = json.loads((RUN/'protected_before.json').read_text())
    assert source.digest(HERE/'results_r13.json') == before['research/edge_lab/results_r13.json']
    audit = dict(status='PASS', raw_history_quote_outcome_rows=n_source, oos_predictions=sum(map(len, predictions.values())),
        fit_gradient_forecast_checks=n_fits, endpoints=24, hashed_source_files=len(result['raw_source_files']),
        independent_cohort_completeness=True, independent_histories=True, independent_gamma_tails=True,
        independent_whole_game_bootstrap=True, independent_bh=True, preserved_canonical_r13=True)
    (RUN/'validation.json').write_text(json.dumps(audit, indent=2)+'\n')
    print(json.dumps(audit), flush=True)


if __name__ == '__main__':
    main()
