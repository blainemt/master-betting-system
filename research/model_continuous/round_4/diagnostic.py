"""Exposed retrospective diagnostic, NOT an independent OOS or ticket replay."""
import collections
import datetime as dt
import gzip
import hashlib
import json
import math
from pathlib import Path
import random

from engine.alt_ladder import load_params
from research.model_continuous.round_4.policy import score, eligible, number

ROOT = Path(__file__).resolve().parents[3]
DAYS = ROOT / 'data/paper_trial_2026-11-06_to_2026-12-05/days'
OUT = Path(__file__).with_name('diagnostic.json')
PARAMS = load_params()
EPS = 1e-6


def ts(s):
    try:
        d = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
        return d if d.tzinfo else None
    except (AttributeError, ValueError, TypeError):
        return None


def read(path):
    with gzip.open(path, 'rt') as f:
        return json.load(f)


def loss(p, y):
    p = max(EPS, min(1 - EPS, p))
    return -math.log(p if y else 1 - p)


def summarize(rows):
    dates = sorted({r['date'] for r in rows})
    metrics = {}
    for method in ('legacy', 'challenger', 'ask'):
        metrics[method] = {
            'brier': sum((r[method] - r['y']) ** 2 for r in rows) / len(rows),
            'logloss': sum(loss(r[method], r['y']) for r in rows) / len(rows)}
    groups = {d: [r for r in rows if r['date'] == d] for d in dates}
    deltas = {}
    for metric in ('brier', 'logloss'):
        def value(r, method):
            return (r[method] - r['y']) ** 2 if metric == 'brier' else loss(r[method], r['y'])
        totals = [(len(groups[d]), sum(value(r, 'challenger') - value(r, 'ask') for r in groups[d])) for d in dates]
        ci = None
        if len(dates) >= 2:
            rng = random.Random(20261128)
            draws = []
            for _ in range(2000):
                sampled = [rng.choice(totals) for _ in dates]
                draws.append(sum(x[1] for x in sampled) / sum(x[0] for x in sampled))
            draws.sort()
            ci = [draws[49], draws[1949]]
        deltas[metric + '_challenger_minus_ask_ci95'] = ci
    return {'n': len(rows), 'events': len({(r['sport'], r['event']) for r in rows}),
            'dates': len(dates), 'scores': metrics, **deltas}


def main():
    counts = collections.Counter()
    rows, inputs = [], []
    for daydir in sorted(DAYS.glob('2026-11-*')):
        if daydir.name > '2026-11-27':
            continue
        grades = sorted(daydir.glob('leg_grades_*.json.gz'))
        candidates = daydir / 'candidates.json.gz'
        if not grades or not candidates.exists():
            counts['days_without_both_files'] += 1
            continue
        gradepath = grades[-1]
        for f in (gradepath, candidates):
            inputs.append({'path': str(f.relative_to(ROOT)), 'sha256': hashlib.sha256(f.read_bytes()).hexdigest()})
        doc = read(candidates)
        bykey = collections.defaultdict(list)
        for c in doc['candidates_included']:
            bykey[(c.get('ticker'), c.get('side'))].append(c)
        seen = set()
        for g in read(gradepath):
            counts['grade_rows'] += 1
            key = (g.get('ticker'), g.get('side'))
            if key in seen:
                counts['duplicate_grade_key'] += 1
                continue
            seen.add(key)
            matches = bykey.get(key, [])
            if len(matches) != 1:
                counts['missing_or_ambiguous_candidate'] += 1
                continue
            c = matches[0]
            p, a = number(c.get('model_p')), number(c.get('ask'))
            if (g.get('grade') not in ('win', 'loss') or p is None or a is None or
                number(g.get('model_p')) != p or number(g.get('ask')) != a or
                g.get('league') != c.get('league') or g.get('market') != c.get('market')):
                counts['ungraded_or_mismatched'] += 1
                continue
            source, frozen, start = ts(c.get('source_fetched_at')), ts(doc.get('frozen_at_pt')), ts(c.get('start_utc'))
            if not (source and frozen and start and source <= frozen < start):
                counts['missing_or_invalid_chronology'] += 1
                continue
            side_ask = number(c.get(str(c.get('side')) + '_ask'))
            if side_ask is None:
                counts['side_ask_field_missing'] += 1
            elif abs(side_ask - a) > 1e-8:
                counts['side_ask_mismatch_excluded'] += 1
                continue
            else:
                counts['side_ask_field_matches'] += 1
            sport, market = c.get('league'), c.get('market')
            proposed = score(p, a, sport, market, PARAMS, 'leg_prob')
            legacy = score(p, a, sport, market, PARAMS, 'legacy')
            if proposed is None or legacy is None or not c.get('event_id'):
                counts['invalid_policy_or_event'] += 1
                continue
            rows.append(dict(date=daydir.name, sport=sport, market='prop' if market.startswith('PROP') else 'game',
                             event=str(c['event_id']), legacy=legacy['probability'], challenger=proposed['probability'],
                             ask=a, y=int(g['grade'] == 'win'), inclusion=c.get('inclusion', 'include')))
            counts['matched_rows'] += 1
            if proposed['source'] == 'ask_only':
                counts['ask_only_rows'] += 1
    cells = {}
    for key in sorted({(r['sport'], r['market']) for r in rows}):
        cell = [r for r in rows if (r['sport'], r['market']) == key]
        for group in ('all_matched', 'old_eligible', 'new_eligible'):
            subset = [r for r in cell if group == 'all_matched' or eligible(r['legacy' if group == 'old_eligible' else 'challenger'], r['ask'], r['inclusion'])]
            cells['|'.join(key) + '|' + group] = summarize(subset) if subset else {'n': 0, 'events': 0, 'dates': 0}
    OUT.write_text(json.dumps({'description': 'EXPOSED retrospective diagnostic; not OOS; prices not proven fills; not a ticket or selected-policy replay',
                               'logloss_clip': EPS, 'bootstrap': '2000 date resamples, seed 20261128, percentile indices 49 and 1949',
                               'counts': dict(counts), 'matched_total': {'n': len(rows), 'events': len({(r['sport'], r['event']) for r in rows}), 'dates': len({r['date'] for r in rows})},
                               'cells': cells, 'inputs': inputs}, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'counts': dict(counts), 'cells': cells}, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
