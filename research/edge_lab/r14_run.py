"""Frozen R14 exposure/rate dependence experiment. Offline, read-only sources."""
from pathlib import Path
from collections import defaultdict, Counter
from bisect import bisect_left
import gzip
import json
import math
import sqlite3
import subprocess
import sys

import numpy as np
from scipy.special import logit
from scipy.stats import poisson

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import r5_run as common
from edge_lab.stats import bh

ROOT = common.ROOT
RUN = ROOT / 'research/loop_runs/edge_r14_2026-11-02'
COMMIT = '65d4aab'
CONFIG = [(31, 'basketball_nba', 'player_points', None),
          (32, 'basketball_nba', 'player_points', None),
          (33, 'basketball_nba', 'player_rebounds', None),
          (34, 'basketball_nba', 'player_assists', None),
          (35, 'basketball_nba', 'player_threes', None),
          (36, 'icehockey_nhl', 'player_shots_on_goal', None)]


def hid(number):
    return f'R14-{number - 30:02}'


def exposure(value):
    parts = str(value).split(':')
    return sum(float(x) / 60 ** i for i, x in enumerate(parts))


def read_histories(files, sport):
    history = defaultdict(list)
    for (sp, gid), path in sorted(files.items()):
        if sp != sport:
            continue
        box = json.loads(path.read_text())
        start = box['date'] if sport == 'basketball_nba' else box['startTimeUTC']
        day = common.ev.utc(start).date().isoformat()
        if common.season(day) > 2025:
            continue
        if sport == 'basketball_nba':
            players = [a for t in box.get('players', [])
                       for group in t.get('statistics', [])[:1]
                       for a in group.get('athletes', [])]
            for team in box.get('players', []):
                for group in team.get('statistics', [])[:1]:
                    for a in group.get('athletes', []):
                        pid = str(a.get('athlete', {}).get('id', ''))
                        if not pid or a.get('didNotPlay'):
                            continue
                        v = dict(zip(group.get('keys', []), a.get('stats', [])))
                        try:
                            minutes = exposure(v.get('minutes'))
                        except (ValueError, TypeError):
                            continue
                        vals = {}
                        for stat in ('points', 'rebounds', 'assists', 'threes'):
                            raw = v.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted') if stat == 'threes' else v.get(stat)
                            try:
                                x = float(str(raw).split('-')[0]) if stat == 'threes' else float(raw)
                                if math.isfinite(x) and x >= 0 and x.is_integer():
                                    vals[stat] = x
                            except (ValueError, TypeError):
                                pass
                        if math.isfinite(minutes) and minutes > 0:
                            history[pid].append(dict(gid=gid, date=day, minutes=minutes,
                                starter=a.get('starter') if isinstance(a.get('starter'), bool) else None,
                                values=vals, path=str(path.relative_to(ROOT))))
        else:
            for side in ('homeTeam', 'awayTeam'):
                for group in ('forwards', 'defense'):
                    for a in box.get('playerByGameStats', {}).get(side, {}).get(group, []):
                        try:
                            minutes = exposure(a.get('toi'))
                            count = float(a['sog'])
                        except (ValueError, TypeError, KeyError):
                            continue
                        if math.isfinite(minutes) and minutes > 0 and math.isfinite(count) and count >= 0 and count.is_integer():
                            history[str(a['playerId'])].append(dict(gid=gid, date=day, minutes=minutes,
                                starter=None, values={'sog': count}, path=str(path.relative_to(ROOT))))
    duplicate_count = 0
    for pid, rows in history.items():
        counts = Counter(r['gid'] for r in rows)
        duplicate_count += sum(v for v in counts.values() if v > 1)
        history[pid] = sorted((r for r in rows if counts[r['gid']] == 1), key=lambda r: (r['date'], r['gid']))
    return history, duplicate_count


def mixtures(history, stat, line):
    m = np.array([r['minutes'] for r in history])
    c = np.array([r['values'][stat] for r in history])
    mu = float(c.mean())
    rate = (c + 60 * c.sum() / m.sum()) / (m + 60)
    joint = m * rate
    independent = np.outer(m, rate)
    if mu:
        joint *= mu / joint.mean()
        independent *= mu / independent.mean()
        pj = float(poisson.sf(math.floor(line), joint).mean())
        pi = float(poisson.sf(math.floor(line), independent).mean())
    else:
        pj = pi = 0.
    return dict(mu=mu, p_joint=float(np.clip(pj, 1e-6, 1-1e-6)),
                p_independent=float(np.clip(pi, 1e-6, 1-1e-6)),
                paired_intensity_mean=float(joint.mean()), independent_intensity_mean=float(independent.mean()))


def build(db, sport, regular, files, receipt):
    cfg = [c for c in CONFIG if c[1] == sport]
    common.CONFIG = CONFIG
    original = common.ev.contracts
    quotes = {}

    def capture(*args, **kwargs):
        contracts, modal, cov = original(*args, **kwargs)
        for r in modal:
            quotes[r['event_id'], r['market'], r['pid']] = [q for q in r['quotes'] if common.valid(q)]
        return contracts, modal, cov

    common.ev.contracts = capture
    try:
        panels, exclusions, cov = common.panel(db, sport, sorted({c[2] for c in cfg}), [], regular)
    finally:
        common.ev.contracts = original
    histories, duplicates = read_histories(files, sport)
    cov['duplicate_history_rows_excluded'] = duplicates
    for number, _, target, _ in cfg:
        stat = common.ev.STATS[common.ev.SPORTS[sport]][target]
        kept = []
        exc = Counter(exclusions.get(str(number), {}))
        for r in panels.get(number, []):
            qs = quotes[r['event_id'], target, r['pid']]
            cutoff = min([common.ev.utc(r['commence']).date().isoformat()] +
                         [common.ev.utc(q['snapshot_ts']).date().isoformat() for q in qs])
            history = [v for v in histories.get(r['pid'], []) if stat in v['values']]
            stop = bisect_left([v['date'] for v in history], cutoff)
            history = history[max(0, stop-25):stop]
            if len(history) < 10:
                exc['fewer_than_ten_prior_valid_appearances'] += 1
                continue
            if number in (31, 32):
                starts = [v['starter'] for v in history[-10:]]
                if any(v is None for v in starts):
                    exc['unknown_prior_starter'] += 1
                    continue
                if (sum(starts) >= 5) != (number == 31):
                    exc['other_preregistered_points_population'] += 1
                    continue
            assert max(v['date'] for v in history) < cutoff
            r.update(mixtures(history, stat, r['line']))
            r['features'] = [math.log(r['line']+.5), float(logit(r['p_independent'])-logit(r['p0'])),
                             float(logit(r['p_joint'])-logit(r['p_independent']))]
            r['history_cutoff'] = cutoff
            receipt.write(json.dumps(dict(hypothesis=hid(number), event_id=r['event_id'], pid=r['pid'],
                line=r['line'], cutoff=cutoff, history=history, quotes=qs))+'\n')
            kept.append(r)
        panels[number] = kept
        exclusions[str(number)] = dict(exc)
    return panels, exclusions, cov


def scores(rows, field):
    if not rows:
        return dict(n=0, games=0, brier=None, logloss=None)
    y = np.array([r['y'] for r in rows])
    p = np.array([r[field] for r in rows])
    return dict(n=len(rows), games=len({r['event_id'] for r in rows}),
                brier=float(np.mean((p-y)**2)), logloss=float(np.mean(common.loss(y, p))))


def evaluate(number, rows):
    rows = sorted(rows, key=lambda r: (r['date'], r['event_id'], r['pid']))
    train = [r for r in rows if r['season'] in (2023, 2024)]
    test = [r for r in rows if r['season'] == 2025]
    result = dict(id=hid(number), train_n=len(train), train_games=len({r['event_id'] for r in train}),
        train_dates=[min((r['date'] for r in train), default=None), max((r['date'] for r in train), default=None)],
        test_dates=[min((r['date'] for r in test), default=None), max((r['date'] for r in test), default=None)])
    if len(train) < 500 or result['train_games'] < 50 or not test:
        result['unavailable'] = 'insufficient earlier training or OOS cohort'
        test = []
    else:
        assert max(r['date'] for r in train) < min(r['date'] for r in test)
        try:
            for label, width in [('base', 2), ('candidate', 3)]:
                tr = [dict(r, features=r['features'][:width]) for r in train]
                te = [dict(r, features=r['features'][:width]) for r in test]
                p, fit = common.fit_predict(tr, te, number, True)
                result[label+'fit'] = fit
                for r, value in zip(test, p):
                    r[label] = float(value)
        except RuntimeError as error:
            result['unavailable'] = str(error)
            test = []
    for r in test:
        cand = r['candidate']
        over_ev = cand*r['over_decimal']-1
        under_ev = (1-cand)*r['under_decimal']-1
        side = 'over' if over_ev >= under_ev else 'under'
        selected = max(over_ev, under_ev) >= .03 and abs(cand-r['p0']) >= .03
        profit = r[side+'_decimal']*int(bool(r['y']) == (side == 'over'))-1 if selected else None
        r.update(selected=selected, selected_side=side if selected else '', profit=profit)
    result['scores'] = {field: scores(test, field) for field in ('p0', 'base', 'candidate')}
    selected = [r for r in test if r['selected']]
    result['bet_summary'] = dict(wins=sum(r['profit'] > 0 for r in selected), losses=sum(r['profit'] < 0 for r in selected),
                                sides=dict(Counter(r['selected_side'] for r in selected)))
    vals = dict(A=[float(common.loss(r['y'], r['p0'])-common.loss(r['y'], r['candidate'])) for r in test],
                B=[float(common.loss(r['y'], r['base'])-common.loss(r['y'], r['candidate'])) for r in test],
                C=[r['profit'] for r in selected],
                D=[(r['y']-r['base'])**2-(r['y']-r['candidate'])**2 for r in test])
    result['endpoints'] = {}
    for e, key in enumerate('ABCD', 1):
        seed = 20261102+100*(number-30)+e
        events = [r['sport']+'|'+r['event_id'] for r in (selected if key == 'C' else test)]
        result['endpoints'][key] = dict(common.infer(vals[key], events, seed), seed=seed)
    return result, test


def main():
    RUN.mkdir(parents=True, exist_ok=True)
    assert subprocess.check_output(['git', 'show', COMMIT+':research/edge_lab/HYPOTHESES_R14.md'], cwd=ROOT) == (HERE/'HYPOTHESES_R14.md').read_bytes()
    common.self_checks()
    common.ev.outcomes = common.safe_outcomes
    regular, files = common.regular_games()
    dbpath = ROOT/'data/odds_hist.db'
    before = common.digest(dbpath)
    db = sqlite3.connect(f'file:{dbpath}?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    db.execute('BEGIN')
    panels, exclusions, coverage = {}, {}, {}
    with gzip.open(RUN/'quote_history_receipts.jsonl.gz', 'wt', compresslevel=1) as receipt:
        for sport in sorted({c[1] for c in CONFIG}):
            p, e, c = build(db, sport, regular, files, receipt)
            panels.update(p)
            exclusions.update(e)
            coverage[sport] = c
            print(sport, {k: len(v) for k, v in p.items()}, flush=True)
    db.close()
    after = common.digest(dbpath)
    assert before == after, 'Historical source DB changed during extraction'
    with gzip.open(RUN/'panels.jsonl.gz', 'wt', compresslevel=6) as f:
        for number, rows in panels.items():
            for r in rows:
                f.write(json.dumps(dict(hypothesis=hid(number), **r))+'\n')
    result = dict(round='R14', prereg_commit=COMMIT, protocol_sha256=common.digest(HERE/'HYPOTHESES_R14.md'),
        runner_sha256=common.digest(Path(__file__)), adapter_sha256=common.digest(HERE/'r5_run.py'),
        source_db_sha256=before, source_db_sha256_after=after, bootstrap_reps=9999,
        family_size=24, bh_level=.1, coverage=coverage, hypotheses=[], flags='OFF', promoted=[],
        live_comparison='UNAVAILABLE: no timestamp-safe current-live forecasts for historical cohort',
        limitations=['Previously exposed history; chronological OOS, not blind confirmation.',
            'Historical box publication/revision vintage uncertified; features strictly earlier UTC dates.',
            'Paired and independent mixtures have equal means, not equal variance or higher moments.',
            'Count-derived rates remain noisy and endogenous; no causal exposure/rate interpretation.',
            'Conditional Poisson point counts approximate basketball scoring/rebounding mechanisms.',
            'Fixed-fit game bootstrap omits training parameter uncertainty.',
            'Closing proxies only, no independent later closing snapshot or measured CLV.',
            'Zero network/Odds API calls/spend; no live, frozen pick, bet or placement changes.'])
    predictions = []
    for number, sport, target, _ in CONFIG:
        h, rows = evaluate(number, panels.get(number, []))
        h.update(sport=sport, target=target, population='prior_starter' if number == 31 else 'prior_reserve' if number == 32 else 'all',
                 exclusions=exclusions.get(str(number), {}))
        easy = {31: [9.5], 32: [9.5], 33: [1.5, 3.5], 34: [1.5, 3.5], 35: [.5], 36: [.5, 1.5]}[number]
        h['descriptive'] = {}
        for name, subset in [('market_over_ge80', [r for r in rows if r['p0'] >= .8]),
                             ('easy_rungs', [r for r in rows if r['line'] in easy])]:
            chosen = [r for r in subset if r['selected'] and r['selected_side'] == 'over']
            h['descriptive'][name] = dict(scores={f: scores(subset, f) for f in ('p0', 'base', 'candidate')},
                over_bets=len(chosen), games=len({r['event_id'] for r in chosen}),
                over_roi=float(np.mean([r['profit'] for r in chosen])) if chosen else None)
        h['descriptive']['candidate_high_confidence'] = {}
        for side in ('over', 'under'):
            sub = [r for r in rows if (r['candidate'] if side == 'over' else 1-r['candidate']) >= .8]
            h['descriptive']['candidate_high_confidence'][side] = dict(n=len(sub), games=len({r['event_id'] for r in sub}),
                mean_claim=float(np.mean([r['candidate'] if side == 'over' else 1-r['candidate'] for r in sub])) if sub else None,
                hit=float(np.mean([r['y'] if side == 'over' else 1-r['y'] for r in sub])) if sub else None)
        result['hypotheses'].append(h)
        predictions.extend(dict(hypothesis=h['id'], **r) for r in rows)
        print(h['id'], {k: (e['n'], e['games'], e['effect'], e['p']) for k, e in h['endpoints'].items()}, flush=True)
    endpoints = [h['endpoints'][k] for h in result['hypotheses'] for k in 'ABCD']
    for e, q in zip(endpoints, bh([e['p'] for e in endpoints])):
        e['q'] = q
    for h in result['hypotheses']:
        c = h['endpoints']['C']
        h['roi_bh_discovery'] = bool(c['q'] <= .1 and c['effect'] is not None and c['effect'] > 0)
        h['go'] = bool(c['n'] >= 200 and c['games'] >= 100 and all(e['q'] <= .1 and e['ci'][0] is not None and e['ci'][0] > 0 for e in h['endpoints'].values()))
        h['promoted'] = False
    result['survivors'] = [h['id'] for h in result['hypotheses'] if h['roi_bh_discovery']]
    result['go'] = [h['id'] for h in result['hypotheses'] if h['go']]
    result['fdr_discoveries'] = [dict(hypothesis=h['id'], endpoint=k, **e) for h in result['hypotheses'] for k, e in h['endpoints'].items()
                               if e['q'] <= .1 and e['effect'] is not None and e['effect'] > 0]
    result['raw_source_files'] = [dict(path=str(p.relative_to(ROOT)), sha256=common.digest(p)) for p in sorted(set(files.values()) | common.REGULAR_METADATA_FILES)]
    result['outcome_adapter_exclusions'] = common.OUTCOME_EXCLUSIONS
    with gzip.open(RUN/'predictions.jsonl.gz', 'wt', compresslevel=6) as f:
        for r in predictions:
            f.write(json.dumps(r)+'\n')
    for name in ('quote_history_receipts.jsonl.gz', 'panels.jsonl.gz', 'predictions.jsonl.gz'):
        result.setdefault('artifact_sha256', {})[name] = common.digest(RUN/name)
    payload = json.dumps(result, indent=2, allow_nan=False)+'\n'
    (HERE/'results_r14.json').write_text(payload)
    (RUN/'results_r13.json').write_text(payload)
    print(json.dumps(dict(survivors=result['survivors'], go=result['go'], fdr_discoveries=result['fdr_discoveries'])), flush=True)


if __name__ == '__main__':
    main()
