"""Offline Wave11 sensitivity audit; never changes production admission policy."""
import hashlib
import itertools
import json
import sqlite3
from collections import defaultdict

from research.cal89.wave10_backtest import ROOT, build, load, load_live, market, numeric, summary, filters

SCENARIOS = tuple(itertools.product((.85, .87, .89), (.90, .92, .93), (.15, .20)))


def scenario_name(floor, cap, gap):
    return f'model{floor*100:.0f}_ask{cap*100:.0f}_gap{gap*100:.0f}'


def stress(rows, supply=False):
    """Keep sources/timing/markets separate; supply rows never become graded trials."""
    groups = defaultdict(list)
    for row in rows:
        if not supply and row.get('y') not in (0, 1):
            continue
        groups[(row.get('source', 'archived_supply'), row.get('timing', 'unknown'), market(row))].append(row)
    result = {}
    for cohort, rs in sorted(groups.items()):
        scenarios = {}
        for floor, cap, gap in SCENARIOS:
            selected = [r for r in rs if numeric(dict(r, p=r.get('p_model') if supply else r.get('p')), floor, cap, gap)]
            role = [r for r in selected if not r.get('player') or (r.get('starter') is True and r.get('in_lineup') is True)]
            scenarios[scenario_name(floor, cap, gap)] = (dict(n=len(selected), captured_role_n=len(role)) if supply else
                dict(**summary(selected), captured_role=summary(role)))
        result['/'.join(cohort)] = scenarios
    return result


def night_inventory(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[(r['source'], r['timing'], r['date'])].append(r)
    return {'/'.join(k): dict(captures=len(rs), binary=sum(r.get('y') in (0, 1) for r in rs),
                             ungraded_or_nonbinary=sum(r.get('y') not in (0, 1) for r in rs))
            for k, rs in sorted(groups.items())}


def night_filters(rows):
    groups = defaultdict(list)
    for r in rows:
        if r.get('y') in (0, 1):
            groups['/'.join((r['source'], r['timing'], r['date']))].append(r)
    return {k: filters(rs) for k, rs in sorted(groups.items())}


def comparison(old, new):
    return {k: dict(wave10=old.get('coverage', {}).get(k, 0), wave11=new.get('coverage', {}).get(k, 0))
            for k in sorted(set(old.get('coverage', {})) | set(new.get('coverage', {})))}


def pct(v):
    return '—' if v is None else f'{v:.1%}'


def main():
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True) as c:
        c.row_factory = sqlite3.Row
        c.execute('BEGIN')
        rows, conflicts = load(c)
    live, live_coverage = load_live()
    rows += live
    previous = json.loads((ROOT/'research/cal89/w10_backtest.json').read_text())
    supply_path = ROOT/'research/cal89/w10_supply_capture.json'
    supply = json.loads(supply_path.read_text())['rows']
    report = build(rows)
    report.update(status='NOT-READY', conflicts=conflicts, live_coverage=live_coverage,
                  night_inventory=night_inventory(rows), coverage_comparison=comparison(previous, report),
                  stress=stress(rows), archived_supply_stress=stress(supply, supply=True),
                  supply_sha256=hashlib.sha256(supply_path.read_bytes()).hexdigest(),
                  methodology=previous['methodology'], rows=rows)
    # Wave10 passed generators into filters; its all-night summaries were exhausted.
    # Compare audit rows rather than the defective night summary counts.
    old_nights = {'/'.join((r['source'], r['timing'], r['date']))
                  for r in previous['rows'] if r.get('y') in (0, 1)}
    report['new_binary_nights'] = sorted(k for k, v in report['night_inventory'].items() if v['binary'] and k not in old_nights)
    report['nights'] = night_filters(rows)
    (ROOT/'research/cal89/w11_backtest.json').write_text(json.dumps(report, indent=2)+'\n')
    lines = ['# Wave11 deep backtest — NOT-READY', '', report['methodology'], '',
             'All 18 floor/cap/gap combinations are counterfactual numeric filters. Captured-role counts are not full admissions. No policy constants are patched.', '',
             f"New binary source/timing nights since Wave10: {report['new_binary_nights'] or 'none available locally'}. No outcomes were invented to extend the calendar.", '',
             '| Source/timing/market | Filter | Wins/n | Hit | Wilson 95% | Mean model | Games |',
             '|---|---|---:|---:|---|---:|---:|']
    for cohort, fs in report['cohorts'].items():
        for name in ('model_ge89', 'joint_89_90_gap15', 'full_admit'):
            b = fs[name]; lo, hi = b['wilson95']
            lines.append(f"| {cohort} | {name} | {b['wins']}/{b['n']} | {pct(b['hit_rate'])} | {pct(lo)}–{pct(hi)} | {pct(b['mean_model'])} | {b['games']} |")
    lines += ['', '## Night inventory', '', '| Source/timing/PT night | Captures | Binary | Other |', '|---|---:|---:|---:|']
    for k, v in report['night_inventory'].items():
        lines.append(f"| {k} | {v['captures']} | {v['binary']} | {v['ungraded_or_nonbinary']} |")
    lines += ['', 'JSON includes all 18 scenarios per source/timing/market, role subsets, night filters, calibration buckets, Brier scores and audit rows. No pooling across sources or model versions. Descriptive Wilson intervals ignore within-game dependence; many scenario comparisons are exploratory, not independent validations.', '',
              'Reproduce: `python3 -m research.cal89.wave11_backtest`.']
    (ROOT/'research/cal89/W11_BACKTEST.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(new_binary_nights=report['new_binary_nights'], coverage=report['coverage'], conflicts=conflicts), indent=2))


if __name__ == '__main__':
    main()
