"""Frozen NBA news opportunity model. Box-score absences are a DNP proxy."""
import hashlib
import json
from collections import defaultdict
from datetime import date as Date
from itertools import groupby
from pathlib import Path

import numpy as np
from models.lab import vacated

ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = ROOT / 'models/lab/artifacts/news_opp_beta.json'
REPORT = ROOT / 'research/engine/NEWS_OPP.md'
STATS = ('points', 'rebounds', 'assists', 'threes')


def position(value):
    value = str(value).upper()
    return 'G' if 'G' in value else 'F' if 'F' in value else 'C' if 'C' in value else None


def prior(team_history, date):
    """Rotation and numeric features strictly before the decision's calendar date."""
    rows = [r for r in team_history if str(r['date'])[:10] < str(date)[:10]]
    games = list(dict.fromkeys(r['gid'] for r in sorted(rows, key=lambda r: (r['date'], r['gid']))))
    histories = defaultdict(list)
    for r in sorted(rows, key=lambda r: (r['date'], r['gid'])):
        histories[str(r['pid'])].append(r)
    players = []
    for pid, h in histories.items():
        if (Date.fromisoformat(str(date)[:10])-Date.fromisoformat(str(h[-1]['date'])[:10])).days > 90:
            continue
        if not vacated.rotation(h, games, 'minutes', 15) or position(h[-1]['position']) is None:
            continue
        p = {s: float(np.mean([x.get(s, 0) for x in h[-5:]])) for s in ('minutes', *STATS)}
        p.update(pid=pid, position=position(h[-1]['position']), name=h[-1]['name'], history=h[-10:])
        players.append(p)
    return players


def allocations(players, absent_ids):
    absent_ids = set(map(str, absent_ids))
    absent = [p for p in players if p['pid'] in absent_ids]
    peers = [p for p in players if p['pid'] not in absent_ids]
    return {p['pid']: min(max(0., 42-p['minutes']), sum(vacated.allocation(p, peers, a, 'minutes') for a in absent)) for p in peers}


def load_beta():
    payload = json.loads(ARTIFACT.read_text())
    digest = payload.pop('sha256')
    if hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest() != digest:
        raise ValueError('beta artifact checksum')
    return payload['beta']


def project(team_history, absent_ids, date, beta=None):
    beta = load_beta() if beta is None else beta
    players = prior(team_history, date)
    allocated = allocations(players, absent_ids)
    pool = defaultdict(lambda: defaultdict(float))
    # Position mean uses only the available prior-10 histories, including absentees.
    for p in players:
        for r in p['history']:
            pool[p['position']]['minutes'] += r['minutes']
            for s in STATS:
                pool[p['position']][s] += r.get(s, 0)
    out = {}
    for p in players:
        if p['pid'] not in allocated:
            continue
        group = p['position']; minutes = sum(r['minutes'] for r in p['history'])
        rates = {s: (sum(r.get(s, 0) for r in p['history']) + 100*pool[group][s]/max(pool[group]['minutes'], .01))/(minutes+100) for s in STATS}
        dm = float(beta[group])*allocated[p['pid']]
        out[p['pid']] = dict(delta_minutes=dm, rate=rates, delta={s: dm*rates[s] for s in STATS}, beta=float(beta[group]), allocation=allocated[p['pid']], baseline={s: p[s] for s in ('minutes', *STATS)}, name=p['name'], position=group)
    return out


def absence_games(rows):
    """Date-batched replay: current participant IDs identify DNPs; features are prior."""
    history = defaultdict(list)
    for day, batch in groupby(sorted(rows, key=lambda r: (r['date'], r['gid'])), key=lambda r: r['date']):
        batch = list(batch)
        for (gid, team), current in groupby(sorted(batch, key=lambda r: (r['gid'], r['team'])), key=lambda r: (r['gid'], r['team'])):
            current = list(current); players = prior(history[team], day)
            active = {str(r['pid']) for r in current}
            absent = [p['pid'] for p in players if p['pid'] not in active]
            if absent:
                yield day, gid, history[team], players, absent, current
        for r in batch:
            history[r['team']].append(r)


def fit_beta(rows=None, output=None):
    rows = vacated.raw('nba') if rows is None else rows
    training = [r for r in rows if '2023-07-01' <= str(r['date'])[:10] < '2025-07-01']
    samples = defaultdict(list); games = defaultdict(set); dates = []
    for day, gid, history, players, absent, current in absence_games(training):
        alloc = allocations(players, absent); own = {p['pid']: p for p in players}
        for r in current:
            pid = str(r['pid'])
            if pid not in alloc:
                continue
            group = own[pid]['position']
            samples[group].append((alloc[pid], r['minutes']-own[pid]['minutes']))
            games[group].add(gid); dates.append(str(day)[:10])
    beta = {}
    for group in ('G', 'F', 'C'):
        a = np.asarray(samples[group], float).reshape(-1, 2)
        denominator = float(a[:, 0] @ a[:, 0])
        if denominator <= 0:
            raise ValueError('no training allocation for '+group)
        beta[group] = float(a[:, 0] @ a[:, 1]/denominator)
    payload = dict(beta=beta, n={g: len(samples[g]) for g in beta}, games={g: len(games[g]) for g in beta}, seasons=['2023-24', '2024-25'], date_range=[min(dates), max(dates)], source='vacated.raw(nba); rotation DNP proxy; capped allocations; no intercept')
    payload['sha256'] = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    dest = Path(output or ARTIFACT); dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, indent=2, allow_nan=False)+'\n')
    return payload


def validate(rows=None, reps=5000):
    from models.methods_m1.core import bootstrap
    rows = vacated.raw('nba') if rows is None else rows
    beta = load_beta(); records = []
    for day, gid, history, players, absent, current in absence_games(rows):
        if str(day)[:10] < '2025-07-01':
            continue
        projections = project(history, absent, day, beta)
        for r in current:
            p = projections.get(str(r['pid']))
            if p:
                records.append((gid, r, p))
    results = {}
    for stat in ('minutes', *STATS):
        before = []; after = []; ids = []
        for gid, r, p in records:
            baseline = p['baseline'][stat]; delta = p['delta_minutes'] if stat == 'minutes' else p['delta'][stat]
            before.append(abs(r.get(stat, 0)-baseline)); after.append(abs(r.get(stat, 0)-baseline-delta)); ids.append(gid)
        lift = np.asarray(before)-np.asarray(after)
        boot = bootstrap(ids, lift, reps=reps)
        # core's p is a draw fraction; recover its count and apply the frozen +1 rule.
        pvalue = (1+round(boot['p']*reps))/(reps+1) if ids and len(set(ids)) >= 10 else None
        results[stat] = dict(n=len(ids), games=len(set(ids)), before=float(np.mean(before)) if ids else None, after=float(np.mean(after)) if ids else None, improvement=float(np.mean(lift)) if ids else None, ci=boot['ci'], p=pvalue)
    artifact = json.loads(ARTIFACT.read_text())
    lines = ['# News-conditioned opportunity (paper:news_opp)', '', '## What it does', '', 'Frozen PREREG_NEWS_OPP.md implementation. NBA rotation DNP proxy; date-batched prior-only features. Prior-5 means, same-position 2x allocations capped at 42 total minutes before pass-through; prior-10 per-minute rates shrunk with 100 position pseudo-minutes. No network. Snapshot reads use mode=ro; picks use edge_log.log_legs only.', '', '## Beta table', '', '| Position | Beta | Rows | Games |', '|---|---:|---:|---:|']
    for g in ('G', 'F', 'C'):
        lines.append(f"| {g} | {beta[g]:.6f} | {artifact['n'][g]} | {artifact['games'][g]} |")
    lines += ['', f"Seasons: {', '.join(artifact['seasons'])}; observed fit dates: {' through '.join(artifact['date_range'])}. SHA256: `{artifact['sha256']}` (canonical sorted JSON excluding checksum field).", '', '## Validation table', '', '2025-07-01 onward; descriptive DNP proxy, not a betting test. Game-clustered percentile 95% CI; 5,000 deterministic draws; p=(1+#draws<=0)/(reps+1), suppressed below 10 games.', '', '| Stat | Rows | Games | Prior-5 MAE | Adjusted MAE | Improvement [95% CI] | p |', '|---|---:|---:|---:|---:|---|---:|']
    for s, v in results.items():
        if v['n']:
            lines.append(f"| {s} | {v['n']} | {v['games']} | {v['before']:.4f} | {v['after']:.4f} | {v['improvement']:.4f} [{v['ci'][0]:.4f}, {v['ci'][1]:.4f}] | {v['p']} |")
        else:
            lines.append(f'| {s} | 0 | 0 | unavailable | unavailable | unavailable | — |')
    lines += ['', '## Recorder loop hook', '', 'After recorder.news.capture has committed, the one-line hook is `from engine.news_opp import scan; scan(now=now)` (same timestamp). Recorder files are unchanged. The scanner reads captured events, statuses and quotes; fails closed with reason counts; never fetches odds. One freeze per news event/player/market/line/venue, with pregame enforced again by log_legs.', '']
    REPORT.write_text('\n'.join(lines))
    return results
