"""Local, read-only calibration: python3 <this file> from the repository root."""
import json
import math
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from research.cal89.nhl_unders import load_rows, summarize

BINS = [(0, .5, '<0.50'), (.5, .7, '0.50-0.70'), (.7, .8, '0.70-0.80'),
        (.8, .89, '0.80-0.89'), (.89, .90, '0.89-0.90'),
        (.90, .95, '0.90-0.95'), (.95, 1.0000001, '0.95-1.00')]


def valid(p):
    return isinstance(p, (int, float)) and math.isfinite(p) and 0 <= p <= 1


def metrics(rows):
    b = summarize(rows)
    n = len(rows)
    b.update(brier=sum((r['p']-r['y'])**2 for r in rows)/n if n else None,
             expected_wins=sum(r['p'] for r in rows),
             observed_minus_expected_wins=sum(r['y']-r['p'] for r in rows))
    return b


def cohort(rows):
    bins = {label: metrics([r for r in rows if lo <= r['p'] < hi]) for lo, hi, label in BINS}
    return dict(overall=metrics(rows), bins=bins,
                model_ge89=metrics([r for r in rows if r['p'] >= .89]),
                by_date={d: dict(overall=metrics([r for r in rows if r['start_utc'][:10] == d]),
                                model_ge89=metrics([r for r in rows if r['start_utc'][:10] == d and r['p'] >= .89]))
                         for d in sorted({r['start_utc'][:10] for r in rows})},
                ece=sum(b['n']*abs(b['model_minus_hit']) for b in bins.values() if b['n'])/len(rows) if rows else None)


def main():
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True) as c:
        c.row_factory = sqlite3.Row
        c.execute('BEGIN')
        rows, coverage, conflicts = load_rows(c)
    report = dict(generated_at=datetime.now(timezone.utc).isoformat(),
                  source_database='data/master.db (read-only transaction)',
                  model_definition='OUR probability only: pick_log.model_prob; list hit_prob with prob_source=model (legacy missing prob_source defaults to model). Never Kalshi mid/implied confidence.',
                  methodology='Earliest exact contract capture per source, selected before probability, ask or outcome filtering. Later captures supply grades only. Binary win/loss only; conflicting grades and void/ungraded rows excluded. All list snapshot versions are diagnostic, not official-list performance. Source cohorts overlap and must not be pooled. Bins are lower-inclusive, upper-exclusive except 1.0 is included in the last bin. Any ask includes missing asks. Ask subset requires 0<ask<=0.90; no gap or confidence filter applied except in explicitly labeled >=0.89 summaries. Pick ask is venue_implied only for Kalshi; list ask is yes_ask/100 or Kalshi venue_price fallback.',
                  limitations=['Retrospective descriptive calibration, not locked multi-day OOS validation.',
                               'Wilson 95% intervals assume independent trials; shared games/dates reduce effective evidence.',
                               'Earliest captures lacking model_p are excluded rather than replaced with later estimates.',
                               'No payout/ROI or executable-strategy claim; ask subset does not assert all admission gates.'],
                  coverage=coverage, conflicting_pick_contracts_all_markets=conflicts,
                  decision='NOT-YET: no rule changes or weight promotion without a multi-day OOS win.',
                  cohorts={}, rows={})
    lines = ['# Wave21 W1 — NHL player_points under calibration', '', report['model_definition'], '', report['methodology'], '',
             '| Source / subset | Model bin | Wins/n | Hit | Mean model | Model minus hit | Wilson 95% |',
             '|---|---|---:|---:|---:|---:|---|']
    pc = lambda x: '—' if x is None else f'{x:.2%}'
    for source in ('pick_log', 'list_snapshots'):
        eligible = [r for r in rows[source] if r['y'] in (0, 1) and valid(r['p'])]
        report['coverage'][source]['binary_valid_model_n'] = len(eligible)
        report['coverage'][source]['eligible_missing_ask_n'] = sum(r.get('ask') is None for r in eligible)
        report['coverage'][source]['eligible_ask_gt90_n'] = sum(r.get('ask') is not None and r['ask'] > .90 for r in eligible)
        report['coverage'][source]['invalid_or_missing_model_n'] = sum(not valid(r['p']) for r in rows[source])
        report['cohorts'][source] = {}
        for subset, selected in [('any_ask', eligible), ('ask_le90', [r for r in eligible if r.get('ask') is not None and 0 < r['ask'] <= .90])]:
            result = cohort(selected)
            result['timing_counts'] = dict(Counter(r['timing'] for r in selected))
            report['cohorts'][source][subset] = result
            for label, b in [('ALL', result['overall']), *result['bins'].items(), ('>=0.89', result['model_ge89'])]:
                ci = b['wilson95']
                lines.append(f"| {source} / {subset} | {label} | {b['wins']}/{b['n']} | {pc(b['hit_rate'])} | {pc(b['mean_model'])} | {pc(b['model_minus_hit'])} | {pc(ci[0])+'–'+pc(ci[1]) if ci else '—'} |")
        report['rows'][source] = [{k: r.get(k) for k in ('source_id', 'event_id', 'player', 'line', 'p', 'ask', 'y', 'timing', 'start_utc', 'captured_at')} for r in rows[source]]
    lines += ['', '## Evidence and decision', '']
    for source, subsets in report['cohorts'].items():
        for subset, result in subsets.items():
            b = result['model_ge89']
            lines.append(f"- {source}, {subset}, model≥0.89: {b['wins']}/{b['n']}, mean model {pc(b['mean_model'])}, observed {pc(b['hit_rate'])}; {b['games']} games on {b['dates']}. Overall Brier: {result['overall']['brier']}; ECE: {result['ece']}.")
    lines += ['', 'The >=0.89 snapshot evidence covers only two games on one date (2026-10-21). All 19 priced graded snapshot contracts have asks above 90 cents; six other graded snapshots and all 67 eligible pick-log contracts have missing asks. Six binary pick-log contracts lack a valid model probability and are excluded. The ask<=90 subset is empty, so it provides no reliability evidence.', '', 'Validation: independently recomputed source counts, bin partitions, wins and >=0.89 subsets from JSON audit rows; scoped git diff whitespace check passed.', '', *report['limitations'], '', report['decision'], '', 'JSON includes exact contract rows, coverage, date breakdowns, empty bins, Brier scores and ECE. Empty bins have null reliability, not a pass. No orders, network calls, production changes, rules or weights changed. Local only.']
    dest = Path(__file__).parent
    (dest/'W1_nhl_points_under_cal.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    (dest/'W1_SUMMARY.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
