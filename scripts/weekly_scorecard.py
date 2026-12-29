#!/usr/bin/env python3
"""Summarize existing artifacts for the Monday ending the preceding PT week.

Read-only inputs; never invokes grading, list generation, or betting code. Current
cumulative artifacts are labeled as such and are not reconstructed as-of the week.
"""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
import sqlite3
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ITER = ROOT / 'data/iteration'
PT = ZoneInfo('America/Los_Angeles')
SPORTS = ('nba', 'nfl', 'nhl', 'mlb')


def read_json(path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise ValueError(f'Cannot read {path}: {exc}') from exc


def pct(value, digits=1):
    return f'{value * 100:.{digits}f}%' if isinstance(value, (int, float)) else 'missing'


def local_date(value):
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt.astimezone(PT).date() if dt.tzinfo else None
    except (ValueError, AttributeError):
        return None


def money(value):
    try:
        return Decimal(str(value)) if value is not None else None
    except InvalidOperation:
        return None


def lists(start, end):
    db = ROOT / 'data/master.db'
    if not db.exists():
        return ['**Official frozen v1 lists**: missing database (`data/master.db`).']
    rows = {}
    try:
        with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True) as c:
            snapshots = c.execute('SELECT id, list_date, tag, n FROM list_snapshots WHERE version=1 AND list_date BETWEEN ? AND ?', (str(start), str(end))).fetchall()
            for sid, day, tag, n in snapshots:
                results = dict(c.execute('SELECT idx, result FROM list_grades WHERE snapshot_id=?', (sid,)))
                for (idx,) in c.execute('SELECT row_key FROM list_row_voids WHERE snapshot_id=?', (sid,)):
                    results[int(idx)] = 'void'
                counts = Counter(results.values())
                rows[(day, tag)] = (n, counts, n - len(results))
    except sqlite3.Error as exc:
        return [f'**Official frozen v1 lists**: missing/unreadable grades ({exc}).']
    tags = [f'list:top100_all:{s}' for s in SPORTS] + [f'list:top50_props:{s}' for s in SPORTS] + [f'list:alt50:{s}' for s in ('all', 'nba', 'nfl', 'nhl')] + ['list:daily_top50', 'list:best20', 'list:unders']
    names = [f'All100 {s.upper()}' for s in SPORTS] + [f'Props50 {s.upper()}' for s in SPORTS] + ['Alt50 all', 'Alt50 NBA', 'Alt50 NFL', 'Alt50 NHL', 'Daily50', 'Best20', 'Unders']
    out = ['**Official frozen v1 lists (W–L; pending, push, void)**', '', '| Date | ' + ' | '.join(names) + ' |', '|' + '---|' * (len(tags) + 1)]
    for i in range(7):
        day = str(start + timedelta(days=i)); cells = []
        for tag in tags:
            row = rows.get((day, tag))
            if row is None:
                cells.append('missing')
            elif row[0] == 0:
                cells.append('empty')
            else:
                n, count, pending = row
                extra = ', '.join(f'{count[k]} {k}' for k in ('push', 'void') if count[k])
                if pending: extra = ', '.join(filter(None, (extra, f'{pending} pending')))
                cells.append(f"{count['win']}–{count['loss']}" + (f' ({extra})' if extra else ''))
        out.append('| ' + day + ' | ' + ' | '.join(cells) + ' |')
    out += ['', 'Source: `data/master.db` v1 snapshots and daily_top50 grades/voids; missing means no v1 snapshot, empty means a recorded zero-row snapshot.']
    return out


def kalshi(start, end):
    ledger = read_json(ITER / 'real_kalshi.json')
    out = ['**Real Kalshi** (ledger by placement date; exact-ticker settlements separately by settlement date)']
    if not isinstance(ledger, list):
        out.append('- Ledger: missing.')
        ledger = []
    selected = [x for x in ledger if isinstance(x, dict) and (d := local_date(x.get('placed_at'))) is not None and start <= d <= end]
    # Settlement exports overlap: last snapshot wins for each exact ticker.
    settlements = {}
    files = sorted((ROOT / 'research/bankroll_scaling/runs').glob('*/settlements_raw.json'))
    for file in files:
        data = read_json(file)
        if not isinstance(data, list):
            continue
        for row in data:
            if isinstance(row, dict) and row.get('ticker'):
                settlements[row['ticker']] = row
    venue = {}
    for file in sorted(ITER.glob('venue_settlements_????-??-??.json')):
        data = read_json(file)
        if isinstance(data, dict) and isinstance(data.get('markets'), dict):
            venue.update(data['markets'])
    for d in sorted({local_date(x['placed_at']) for x in selected}):
        group = [x for x in selected if local_date(x['placed_at']) == d]
        statuses = Counter(str(x.get('status') or 'missing') for x in group)
        matched = []
        for ticket in group:
            ticker = ticket.get('market_ticker')
            raw = settlements.get(ticker)
            market = venue.get(ticker)
            if isinstance(raw, dict) and raw.get('market_result') in ('yes', 'no'):
                matched.append((ticker, raw['market_result']))
            elif isinstance(market, dict) and market.get('status') in ('finalized', 'settled') and market.get('result') in ('yes', 'no'):
                matched.append((ticker, market['result']))
        out.append(f"- {d}: {len(group)} ledger tickets; " + ', '.join(f'{k} {v}' for k, v in sorted(statuses.items())) + f'; {len(matched)} matched to finalized exact-ticker settlement records' + (': ' + ', '.join(f'{ticker}={result.upper()}' for ticker, result in matched) if matched else '') + '.')
    if not selected:
        out.append('- No matching placements recorded in the available ledger; complete placement coverage is unknown.')
    week = [x for x in settlements.values() if (d := local_date(x.get('settled_time'))) is not None and start <= d <= end]
    if not files:
        out.append('- Settlement exports: missing.')
    elif not week:
        out.append('- No matching settlement records in the available exports; coverage is unknown.')
    else:
        outcomes = Counter(str(x.get('market_result') or 'missing') for x in week)
        # Revenue is in cents in the settlement export; cost and fees are dollars.
        amounts = []
        for x in week:
            revenue, yes, no, fee = (money(x.get(k)) for k in ('revenue', 'yes_total_cost_dollars', 'no_total_cost_dollars', 'fee_cost'))
            if all(v is not None for v in (revenue, yes, no, fee)):
                amounts.append(revenue / 100 - yes - no - fee)
        known = sum(amounts, Decimal('0'))
        out.append(f"- Settlement exports: {len(week)} unique exact tickers settled in week; " + ', '.join(f'{k} {v}' for k, v in sorted(outcomes.items())) + f'; net for {len(amounts)} with complete amounts ${known:+.4f}.')
        out.append('- Settlement results include tickets absent from the ledger and can overlap ledger placements; they are not an additional placement cohort. Unexported settlements and week placement P&L: missing.')
    return out


def dabble(start, end):
    files = sorted(ITER.glob('dabble_*/dabble_slips_summary.json'))
    candidates = []
    for path in files:
        data = read_json(path)
        if isinstance(data, dict) and isinstance(data.get('slips'), list):
            through = data.get('window', {}).get('through', '')
            candidates.append((through, path, data))
    if not candidates:
        return ['**Dabble delivered slips**: missing grading summary.']
    # Earliest report that covers the week, else the latest available partial report.
    covered = [x for x in candidates if x[0] >= str(end)]
    through, path, data = min(covered) if covered else max(candidates)
    rows = [x for x in data['slips'] if str(start) <= str(x.get('date', '')) <= str(end) and str(x.get('cohort', '')).startswith('delivered')]
    out = [f"**Dabble delivered slips** (graded; source `{path.relative_to(ROOT)}`, through {through or 'missing'})"]
    for x in rows:
        counts = x.get('counts') or {}
        details = ', '.join(f'{counts[k]} {k}' for k in ('unresolved', 'push', 'void') if counts.get(k))
        out.append(f"- {x.get('slip_id', 'missing')} [{x.get('cohort', 'missing')}]: {x.get('hits', 'missing')}/{x.get('active_legs', 'missing')} active, full-hit status {x.get('status', 'missing')}" + (f' ({details})' if details else '') + '.')
    if not rows: out.append('- No delivered slips found in this report; coverage/placement is missing.')
    out.append('- Report placement basis: ' + str(data.get('placement_basis') or 'missing') + '. Status L means not a full hit; Hedge partial payouts and actual stake/return require receipts.')
    return out


def calibration():
    data = read_json(ITER / 'model_calibration.json')
    if not isinstance(data, dict): return ['**Model calibration**: missing.']
    out = [f"**Model calibration (cumulative, model-source only; generated {data.get('generated', 'missing')}, not a historical week-end snapshot)**: {data.get('n_rows', 'missing')} rows."]
    entries = data.get('notable_80plus')
    if not isinstance(entries, list): return out + ['- notable_80plus: missing.']
    if not entries: return out + ['- No notable_80plus entries in report.']
    for x in entries:
        ci = x.get('wilson95_priced')
        low = ci[0] if isinstance(ci, list) and ci else None
        dates = x.get('dates') or []
        out.append(f"- {x.get('source', 'missing')} {str(x.get('league', 'missing')).upper()} {x.get('mtype', 'all markets')} {x.get('bucket', 'missing')}: N={x.get('n', 'missing')}, priced N={x.get('n_priced', 'missing')}, priced hit {pct(x.get('hit_rate_priced'))}, priced Wilson lower {pct(low)} vs break-even {pct(x.get('break_even_mean'))}; pred {pct(x.get('pred_mean'))}; dates {', '.join(map(str, dates)) or 'missing'}.")
    log = ITER / 'daily_log.md'
    if log.exists() and re.search(r'Underdog.*flat-price.*artifact', log.read_text(), re.I):
        out.append('- The daily log flags an Underdog flat-price cohort as an artifact; a nominal comparison is not proof of an edge (`data/iteration/daily_log.md`).')
    return out


def clv():
    data = read_json(ITER / 'clv_report.json')
    if not isinstance(data, dict) or not isinstance(data.get('all'), dict): return ['**CLV**: missing.']
    x = data['all']; ci = x.get('clv_ci95')
    fmt = lambda v: f'{v * 100:+.2f}pp' if isinstance(v, (int, float)) else 'missing'
    ci_text = f'{fmt(ci[0])} to {fmt(ci[1])}' if isinstance(ci, list) and len(ci) == 2 else 'missing'
    return [f"**CLV** (current cumulative `clv_report.json`; report coverage date missing): N={x.get('n', 'missing')}, games={x.get('games', 'missing')}, mean {fmt(x.get('mean_clv'))}, 95% CI {ci_text}."]


def versions(start, end):
    out = ['**Versions**']
    path = ITER / 'CHANGELOG.md'
    lines = path.read_text().splitlines() if path.exists() else []
    selected = []
    for line in lines:
        match = re.match(r'^-?\s*(\d{4}-\d\d-\d\d)(?:T[^ ]+)?', line)
        if match and str(start) <= match.group(1) <= str(end) and re.search(r'promoted v\d|kept v\d|cal_blend_v\d', line, re.I):
            selected.append(line.strip().lstrip('- '))
    out += ['- Changelog: ' + line for line in selected] if selected else ['- Changelog model/version entries for this week: missing.']
    fits = []
    for i in range(7):
        d = start + timedelta(days=i)
        path = ROOT / f'research/daily_grading_{d}/fit_cal_blend.log'
        if path.exists():
            data = read_json(path)
            if isinstance(data, dict): fits.append(f"{d}: live={data.get('live', 'missing')}, N={data.get('n_rows', 'missing')}")
    out.append('- Fit logs: ' + ('; '.join(fits) if fits else 'missing') + '.')
    return out


def angles(end):
    paths = sorted(ITER.glob('angles_review_????-??-??.json'))
    paths = [p for p in paths if p.stem[-10:] <= str(end)]
    if not paths: return ['**Angles / paper status**: missing dated review.']
    path = paths[-1]; data = read_json(path)
    if not isinstance(data, dict): return ['**Angles / paper status**: missing dated review.']
    r14 = data.get('r14') or {}; fwd = data.get('forward') or {}; reviews = data.get('paper_reviews') or {}
    out = [f"**Angles / paper status** (latest review on or before week end: `{path.relative_to(ROOT)}`; may be stale)", f"- R14 go={r14.get('go', 'missing')}, promoted={r14.get('promoted', 'missing')}, flags={r14.get('flags', 'missing')}; forward status={fwd.get('status', 'missing')}, settled={fwd.get('settled', 'missing')}, pending={fwd.get('pending', 'missing')}."]
    for name, value in sorted(reviews.items()):
        if isinstance(value, dict): out.append(f"- {name}: {value.get('status', 'missing')}; N={value.get('n', 'missing')}, go={value.get('go', 'missing')}.")
    return out


def failures(start, end):
    out = ['**Grading run failures** (run dates in week and the following Monday; `status.txt`)']
    found = False; missing = []
    for i in range(8):
        d = start + timedelta(days=i); path = ROOT / f'research/daily_grading_{d}/status.txt'
        if not path.exists():
            missing.append(str(d)); continue
        status = path.read_text()
        matches = re.findall(r'^\s*([^\n]*?\brc\s*=\s*(-?\d+)[^\n]*)$', status, re.M)
        bad = [line.strip() for line, rc in matches if int(rc) != 0]
        if bad:
            found = True
            retry = ROOT / f'research/daily_grading_{d}/iterate_retry.log'
            note = '; retry log exists, outcome not inferred' if retry.exists() and any('iterate' in line for line in bad) else ''
            out.append(f"- {d}: " + '; '.join(bad) + note + (' (following Monday)' if d > end else '') + '.')
        if not matches: missing.append(str(d) + ' (no rc)')
    if not found: out.append('- No nonzero rc in available status files.')
    if missing: out.append('- Status missing or no rc: ' + ', '.join(missing) + '; absence is not a successful run.')
    return out


def main():
    now = datetime.now(PT).date()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--week-ending', type=date.fromisoformat, default=now - timedelta(days=now.weekday()), help='Monday after the Mon–Sun period (default: most recent Monday in Los Angeles)')
    args = parser.parse_args(); monday = args.week_ending
    if monday.weekday() != 0: parser.error('--week-ending must be a Monday')
    start, end = monday - timedelta(days=7), monday - timedelta(days=1)
    parts = [[f'# Weekly scorecard — {start} to {end} (due {monday} PT)', '', 'Missing data stays missing. Cumulative current reports may include later results.']]
    for section in (lists(start, end), kalshi(start, end), dabble(start, end), calibration(), clv(), versions(start, end), angles(end), failures(start, end)):
        parts.append(section)
    content = '\n\n'.join('\n'.join(s) for s in parts) + '\n'
    if len(content.encode()) >= 15000:
        raise ValueError('scorecard exceeds the 15 KB limit; refine the source summary')
    target = ITER / f'weekly_scorecard_{monday}.md'
    target.write_text(content)
    print(target.relative_to(ROOT), len(content.encode()), 'bytes')


if __name__ == '__main__':
    main()
