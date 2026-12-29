"""Read-only historical joint calibration. Run python3 -m research.cal89.wave13_joint."""
import hashlib
import json
import sqlite3
from collections import Counter, defaultdict

from research.cal89.wave10_backtest import ROOT, date_of, load, load_live, numeric, summary

DEST = ROOT / 'research/loop_runs/confident_picks_wave13_2026-10-28'


def confirmed(row):
    """Require captured prop role evidence; never infer it from a final box."""
    return bool(row.get('player')) and row.get('starter') is True and row.get('in_lineup') is True


def cell(rows):
    graded = [r for r in rows if r.get('y') in (0, 1)]
    joint = [r for r in graded if numeric(r)]
    selected = [r for r in joint if confirmed(r)]
    stats = summary(selected)
    lo = stats['wilson95'][0]
    # Descriptive screening rule only; dependence and prospective validation still matter.
    stats['supports_ge89_descriptively'] = lo is not None and lo >= .89
    return dict(captures=len(rows), binary=summary(graded), numeric_joint=summary(joint),
                joint_confirmed=stats,
                numeric_role_exclusions=dict(Counter(
                    'team_market_not_applicable' if not r.get('player') else
                    'explicit_false' if r.get('starter') is False or r.get('in_lineup') is False else
                    'missing_or_nonboolean_confirmation' for r in joint if not confirmed(r))))


def build(rows):
    groups = defaultdict(list)
    for r in rows:
        if r.get('league') in ('nba', 'nhl'):
            groups[(r['league'], r['source'], r['timing'])].append(r)
    return {'/'.join(k): cell(rs) for k, rs in sorted(groups.items())}


def main():
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True) as c:
        c.row_factory = sqlite3.Row
        c.execute('BEGIN')
        rows, conflicts = load(c)
        tables = {t: dict(c.execute(f'SELECT result,count(*) FROM {t} GROUP BY result'))
                  for t in ('pick_log', 'list_grades')}
    live, live_coverage = load_live()
    rows += live
    archive = ROOT / 'research/cal89/results.json'
    for raw in json.loads(archive.read_text())['rows']:
        if raw['source'] == 'real_kalshi':
            rows.append(dict(raw, p=raw.get('model_p'), ask=raw.get('price'),
                             date=date_of(raw.get('start_utc'))))
    cohorts = build(rows)
    report = dict(status='NOT SUPPORTED', claim='Historical joint filter hit probability >=89%',
                  filters=dict(model_min=.89, ask_max=.90, model_minus_ask_max=.15,
                               starter=True, in_lineup=True, player_required=True),
                  cohorts=cohorts, conflicts=conflicts, raw_db_grade_inventory=tables,
                  live_coverage=live_coverage,
                  real_archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(), rows=rows)
    # All sources remain separate: no pooled headline or cross-source independent trials.
    report['status'] = ('DESCRIPTIVE SUPPORT IN SOME COHORTS; NOT PROSPECTIVELY VALIDATED'
                        if any(c['joint_confirmed']['supports_ge89_descriptively'] for c in cohorts.values())
                        else 'NOT SUPPORTED')
    (ROOT / 'research/cal89/wave13_joint.json').write_text(json.dumps(report, indent=2)+'\n')
    pct = lambda v: '—' if v is None else f'{v:.1%}'
    lines = ['# Wave13 historical starter-gated joint calibration', '',
             f"**≥89% claim: {report['status']}.**", '',
             'Joint = model probability ≥89%, captured Kalshi ask/proxy ≤90%, model minus ask ≤15 percentage points, player present, and captured starter=True AND in_lineup=True. Thresholds are unchanged. Team markets are excluded from the starter-confirmed cohort.', '',
             '| League/source/timing | Binary n | Numeric joint wins/n | Confirmed wins/n | Confirmed hit | Wilson 95% | Games |',
             '|---|---:|---:|---:|---:|---|---:|']
    for k, c in cohorts.items():
        a, b = c['numeric_joint'], c['joint_confirmed']
        lo, hi = b['wilson95']
        lines.append(f"| {k} | {c['binary']['n']} | {a['wins']}/{a['n']} | {b['wins']}/{b['n']} | {pct(b['hit_rate'])} | {pct(lo)}–{pct(hi)} | {b['games']} |")
    lines += ['', '## Evidence and limits', '',
              'All locally available pick_log and list_snapshots captures and grades are read in one read-only DB transaction, without a date cutoff. Live scan files with local finals and archived real Kalshi grades are included separately. Capper picks lack the captured model/ask/role inputs for this filter; ticket settlements are not additional leg trials. JSON preserves raw grade inventory, excluded conflicting contracts, all audit rows, role exclusions and missing live-final coverage.', '',
              'Earliest exact contract capture is selected before threshold or outcome filtering; later grades supply outcomes only. Conflicting outcomes and nonbinary/ungraded outcomes are excluded. No final-box starter inference or retrospective lineup enrichment. All list versions are diagnostic. Sources overlap and are never pooled; NBA and NHL and pregame/post-start/live/unknown timing remain separate. Real Kalshi archived grades are box-derived, not official settlement. pick_log price is a logged execution-price proxy, not a proven historical best ask. Missing asks fail closed.', '',
              'The descriptive support flag requires the two-sided Wilson 95% lower bound to reach 89%. Empty cohorts provide no evidence; lack of support does not prove the true hit probability is below 89%. Wilson assumes independent legs and understates uncertainty for correlated props; this is not prospective validation, ticket calibration, or an executable supply claim. Post-start captures of pregame probabilities do not validate a live model.', '',
              'Reproduce: `python3 -m research.cal89.wave13_joint`.',
              'Audit artifact: `research/cal89/wave13_joint.json`. No production constants or thresholds edited.']
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / 'JOINT_CAL.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines[:len(cohorts)+9]))


if __name__ == '__main__':
    main()
