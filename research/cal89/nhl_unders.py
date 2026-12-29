"""Offline NHL points-under calibration. Run: python3 -m research.cal89.nhl_unders."""
import json
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from research.cal89.refresh import ROOT, contracts, timing
from scripts.cal89_report import stats


def target(r):
    return (str(r.get('league', '')).lower() == 'nhl'
            and r.get('market') in ('PROP:player_points', 'player_points')
            and r.get('selection') == 'under')


def key(r):
    return tuple(r.get(k) if r.get(k) is not None else ''
                 for k in ('league', 'event_id', 'player', 'market', 'selection', 'line'))


def joint_price(r):
    p, a = r.get('p'), r.get('ask')
    return p is not None and .89 <= p <= 1 and a is not None and 0 < a <= .90 and p-a <= .15+1e-12


def summarize(rows):
    rows = list(rows)
    b = stats(rows)
    priced = [r for r in rows if r.get('ask') is not None and 0 < r['ask'] <= 1]
    b.update(priced_n=len(priced), mean_ask=sum(r['ask'] for r in priced)/len(priced) if priced else None,
             priced_hit_rate=sum(r['y'] for r in priced)/len(priced) if priced else None,
             priced_mean_model=sum(r['p'] for r in priced)/len(priced) if priced else None,
             dates=sorted({r['start_utc'][:10] for r in rows}), games=len({r['event_id'] for r in rows}))
    b['model_minus_hit'] = b['mean_model']-b['hit_rate'] if rows else None
    b['overconfidence_point_estimate'] = b['model_minus_hit'] > 0 if rows else None
    b['mean_model_above_wilson_upper'] = b['mean_model'] > b['wilson95'][1] if rows else None
    b['hit_minus_ask'] = b['priced_hit_rate']-b['mean_ask'] if priced else None
    b['gap_gt15_n'] = sum(r['p']-r['ask'] > .15+1e-12 for r in priced)
    return b


def load_rows(c):
    result = defaultdict(list)
    coverage = defaultdict(Counter)
    picks, conflicts = contracts(c)
    for r in picks:
        raw = dict(c.execute('SELECT * FROM pick_log WHERE id=?', (r['source_id'],)).fetchone())
        if not target(raw):
            continue
        result['pick_log'].append(dict(raw, p=r['model_p'], ask=r['price'], y=r['y'],
                                      start_utc=r['start_utc'], timing=r['timing'], source_id=r['source_id']))
    # Include every freeze version; this is a diagnostic, not an official-list performance claim.
    captures = {}; outcomes = defaultdict(set)
    for snap in c.execute('SELECT * FROM list_snapshots ORDER BY created_at,id'):
        grades = dict(c.execute('SELECT idx,result FROM list_grades WHERE snapshot_id=?', (snap['id'],)))
        for i, r in enumerate(json.loads(snap['rows_json'])):
            if not target(r):
                continue
            k = key(r)
            if i in grades:
                outcomes[k].add(grades[i])
            cap = r.get('frozen_at') or r.get('shown_at') or snap['created_at']
            if k not in captures or cap < captures[k]['captured_at']:
                ask = r.get('yes_ask')
                ask = ask/100 if ask is not None else r.get('venue_price') if r.get('venue') == 'Kalshi' else None
                captures[k] = dict(r, p=r.get('hit_prob') if r.get('prob_source', 'model') == 'model' else None,
                                  ask=ask, captured_at=cap, timing=timing(cap, r.get('start_utc')),
                                  source_id=f"{snap['id']}:{i}")
    for k, r in captures.items():
        grades = outcomes[k]
        if len(grades) > 1:
            coverage['list_snapshots']['conflicting_contracts'] += 1
            continue
        result['list_snapshots'].append(dict(r, y=int(grades == {'win'}) if grades in ({'win'}, {'loss'}) else None))
    for source in ('pick_log', 'list_snapshots'):
        coverage[source]['unique_contracts'] = len(result[source])
        for r in result[source]:
            coverage[source][r['timing']] += 1
            if r['y'] is None:
                coverage[source]['nonbinary_or_ungraded'] += 1
    return result, {k: dict(v) for k, v in coverage.items()}, conflicts


def build(c):
    rows, coverage, conflicts = load_rows(c)
    cohorts = {}
    for source in ('pick_log', 'list_snapshots'):
        cohorts[source] = {}
        for when in ('pregame', 'post_start', 'unknown'):
            eligible = [r for r in rows[source] if r['timing'] == when and r['y'] is not None
                        and r['p'] is not None and .89 <= r['p'] <= 1]
            cohorts[source][when] = dict(model_ge89=summarize(eligible),
                                         joint_89_90_15=summarize(filter(joint_price, eligible)))
    return dict(generated_at=datetime.now(timezone.utc).isoformat(), status='NOT-YET',
                reason='No independent forward calibration of surviving priced NHL points unders across multiple dates. Sparse or empty historical high-confidence cohorts cannot establish confident-leg reliability.',
                methodology='Read-only offline exact-contract audit. Earliest capture before threshold/outcome filtering; later grades supply outcomes only. Conflicting and nonbinary grades excluded. All list freeze versions are diagnostic; source cohorts overlap and are never pooled. Joint means numeric model>=.89, ask<=.90, model-ask<=.15 only; lineup and other placement gates are not asserted. Ask is execution price, not no-vig probability. Post-start logged pregame models do not validate a live estimator. Wilson 95% intervals ignore game/date correlation; no locked forward test is claimed.',
                coverage=coverage, conflicting_pick_contracts_all_markets=conflicts, cohorts=cohorts,
                rows={s:[{k:r.get(k) for k in ('source_id','event_id','player','line','p','ask','y','timing','start_utc')} for r in rs] for s,rs in rows.items()})


def main():
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True) as c:
        c.row_factory = sqlite3.Row
        c.execute('BEGIN')
        report = build(c)
    folder = ROOT/'data/live_snipe'
    files = sorted(folder.glob('finals_*.json'))
    scans = sorted(folder.glob('scans_*.jsonl'))
    report['live_local_coverage'] = dict(final_files=[str(p.relative_to(ROOT)) for p in files],
        final_games={p.name:list(json.loads(p.read_text())) for p in files},
        scan_stat_counts=dict(Counter(str(json.loads(line).get('stat')) for p in scans for line in p.read_text().splitlines() if line.strip())),
        nhl_points_under_n=0, reason='Available local scans/finals are NBA only; no NHL live outcomes imputed.')
    dest = ROOT/'research/cal89'
    (dest/'w7_nhl_unders.json').write_text(json.dumps(report, indent=2)+'\n')
    lines = ['# NHL points unders — NOT-YET', '', report['methodology'], '',
             '| Source | Timing | Filter | Wins/n | Hit | Wilson 95% | Mean model | Priced n | Mean ask |',
             '|---|---|---|---:|---:|---|---:|---:|---:|']
    pc = lambda x: '—' if x is None else f'{x:.1%}'
    for s, timings in report['cohorts'].items():
        for t, filters in timings.items():
            for f, b in filters.items():
                ci = b['wilson95']
                lines.append(f"| {s} | {t} | {f} | {b['wins']}/{b['n']} | {pc(b['hit_rate'])} | {pc(ci[0])+'–'+pc(ci[1]) if ci else '—'} | {pc(b['mean_model'])} | {b['priced_n']} | {pc(b['mean_ask'])} |")
    b = report['cohorts']['list_snapshots']['pregame']['model_ge89']
    lines += ['', f"List-freeze evidence spans {b['games']} games on {b['dates']}. Model minus observed hit: {pc(b['model_minus_hit'])}; observed hit minus paired ask: {pc(b['hit_minus_ask'])}. Point-estimate overconfidence flag: {b['overconfidence_point_estimate']}; mean model above Wilson upper: {b['mean_model_above_wilson_upper']}. Model–ask gaps >15 points: {b['gap_gt15_n']}."]
    lines += ['', report['reason'], '', 'Model overconfidence flags, paired priced hit-minus-ask, >15-point disagreement counts, exact rows and coverage are in the JSON. Null means insufficient evidence, not a calibration pass.', '', report['live_local_coverage']['reason'], '', 'No production settings, orders, or thresholds changed.']
    (dest/'W7_NHL_UNDERS.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
