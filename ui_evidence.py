"""Read-only evidence pages; never refresh, train, grade, or select on request."""
import json
import os
from pathlib import Path
from html import escape as E
from ui_home import tbl, percent, signed, interval as _interval

ROOT = Path(__file__).resolve().parent


def interval(value):
    return _interval(value) if value and all(v is not None for v in value) else '—'



def artifact(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def early_season_card():
    """Separate game-spread ledger: counts are exported first entries, never snapshots."""
    folder = ROOT / 'research/early_season_spreads'
    report = artifact(folder / 'paper_ledger.json')
    tonight = artifact(folder / 'tonight.json')
    body = '<section class=card><h2>Early-season spreads</h2><span class="badge paper">PAPER · COLLECTING</span>'
    body += '<p>Separate game-spread ledger · paper:early_season_spread. No automatic promotion; CLV and GO eligibility are unmeasured here.</p>'
    if report:
        grades = report.get('forward_grades') or {}
        rows = [[E(str(report.get('forward_first_entries', '—'))),
                 E(str(grades.get('win', '—'))), E(str(grades.get('loss', '—'))),
                 E(str(grades.get('push', '—')))]]
        body += tbl(['Forward first entries', 'Wins', 'Losses', 'Pushes'], rows)
    else:
        body += '<p>Not enough data: no readable saved paper ledger.</p>'
    latest = tonight.get('latest') or []
    rows = [[E(str(r.get(k) if r.get(k) is not None else '—')) for k in
             ('away', 'home', 'start_utc', 'handicap', 'timing', 'closing_status', 'captured_at')]
            for r in latest if isinstance(r, dict)]
    body += tbl(['Away', 'Home', 'Start UTC', 'Home spread', 'Timing', 'Quote basis', 'Captured UTC'], rows) if rows else '<p>No saved latest spread observations.</p>'
    body += '<p>Only first pregame entries enter forward results; repeated snapshots are not bets. Retro/post_start observations are excluded from forward counts. Scheduled quotes and ESPN closing proxies are not independently verified closes.</p>'
    return body + '<p>Saved sources: research/early_season_spreads/paper_ledger.json · tonight.json · <a href="/paper">Paper / CLV →</a></p></section>'


def model_tables(report):
    """Render either saved reliability schema without manufacturing empty rates."""
    body = '<section class=card><h2>Saved model reliability</h2>'
    body += '<p>Generated ' + E(str(report.get('generated', 'unknown'))) + ' · ' + E(str(report.get('rule', ''))) + '</p>'
    for key, title in [('buckets', 'Probability buckets'), ('by_sport', 'By source / sport'), ('detail', 'By source / sport / market')]:
        rows = []
        for s in report.get(key, []):
            if not isinstance(s, dict):
                continue
            label = s.get('bucket', f"{s.get('lo', 0):.0%}–{s.get('hi', 1):.0%}")
            rows.append([E(' / '.join(str(s[k]) for k in ('source', 'league', 'mtype') if k in s)) or 'All',
                         E(label), str(s.get('n', 0)), percent(s.get('pred_mean', s.get('mean_prob'))) if s.get('n') else '—',
                         percent(s.get('hit_rate')) if s.get('n') else 'Not enough data',
                         E(interval(s.get('wilson95', s.get('ci95'))))])
        body += '<h3>' + title + '</h3>'
        body += tbl(['Cohort', 'Bucket', 'N', 'Mean prediction', 'Hit rate', 'Wilson 95%'], rows) if rows else '<p>Not enough data: no saved graded cohorts.</p>'
    return body + '<p>Refresh offline: <code>python3 scripts/model_reliability.py</code>. Source cohorts may overlap; do not add their sample sizes. Wilson intervals do not adjust for correlated picks.</p></section>'


def calibration(a, flash=''):
    from ui_unders import _table
    import unders_tracking
    body = flash + '<h1>Calibration</h1><p>Model reliability: predicted probability versus observed frequency. Historical tests and forward evidence are separate samples.</p>'
    cards = []
    for key, m in a.load_backtests().items():
        if not m.get('calibration'):
            continue
        cards.append(f'<section class=card><h2>{E(m.get("name", key))}</h2><p>Backtest generated {E(str(m.get("generated") or "unknown"))}</p>{a.calib_svg(m["calibration"], m.get("calibration_base"))}<p>Model versus baseline · dot size = n</p></section>')
    body += ''.join(cards) or '<p>No saved reliability curves. Generate offline model backtests, then reload this page.</p>'
    data_dir = Path(os.environ.get('MB_DATA_DIR', ROOT / 'data'))
    body += model_tables(artifact(data_dir / 'iteration/model_calibration.json'))
    body += confidence_card()
    report = artifact(ROOT / 'research/cal89/results.json')
    body += '<section class=card><h2>89% buckets</h2>'
    if report:
        body += f'<p>Saved report: {E(str(report.get("generated_at", "unknown")))}</p><p>{E(report.get("methodology", ""))}</p>'
        rows = []
        for source, timings in report.get('calibration', {}).items():
            for timing, venues in timings.items():
                if not isinstance(venues, dict):
                    continue
                for venue, buckets in venues.items():
                    if not isinstance(buckets, dict):
                        continue
                    for bucket in ('model_ge89', 'market_ge89'):
                        s = buckets.get(bucket)
                        if isinstance(s, dict):
                            rows.append([E(f'{source} / {timing} / {venue}'), E(bucket), str(s.get('n', 0)), percent(s.get('mean_p')) if s.get('n') else '—', percent(s.get('hit_rate')) if s.get('n') else 'Not enough data', E(interval(s.get('wilson95')))])
        body += tbl(['Cohort (overlapping)', 'Bucket', 'N', 'Mean prediction', 'Hit rate', 'Wilson 95%'], rows) if rows else '<p>No eligible graded contracts in this saved report. Collect pregame snapshots and grade completed picks before refreshing the report.</p>'
    else:
        body += '<p>No readable 89% report. Run python3 research/cal89/refresh.py after grading, then reload.</p>'
    with a.db() as c:
        r = unders_tracking.report(c)
    body += '</section><section class=card><h2>Unders calibration</h2>'
    body += _table(r['buckets'], 'Model %') if r['n_rows'] else '<p>No graded pregame unders yet. Collect frozen under picks and grade completed games; no qualifying evidence is assumed.</p>'
    body += '<h3>By sport / market</h3>'
    body += _table(r['markets'], 'Sport / market') if r['markets'] else '<p>Not enough data: no graded pregame unders by market.</p>'
    body += f'<p>Eligibility: at least {unders_tracking.QUALIFY_N} forward legs per market and Wilson lower bound ≥{unders_tracking.QUALIFY_LO:.0%}. Qualified markets: {len(r["qualifies"])}.</p>'
    body += '<p><a href=/unders>Unders eligibility and frozen list →</a></p></section>'
    return a.page('Calibration', body, 'calibration')


def paper(a, flash=''):
    import paper_leads
    from models.pick_tracking import paper_review
    body = flash + '<h1>Paper tracking</h1><p>PAPER ONLY · recorded hypotheses and closing-line evidence; no real-money eligibility.</p>'
    with a.db() as c:
        picks = [dict(r) for r in c.execute("SELECT * FROM pick_log WHERE flags LIKE '%paper:%'")]
    rows = []
    for angle in paper_leads.ANGLES:
        subset = [r for r in picks if 'paper:' + angle in str(r.get('flags'))]
        s = paper_review(subset)
        rows.append([E(angle), str(len(subset)), str(s['n']), str(s['remaining']), str(s['clv_n']), str(s['clv_ties']), str(s['missing_clv']), percent(s['clv_win_rate']), E(interval(s['clv_ci95'])), E(interval(s['roi_ci95'])), E(s['status'])])
    body += tbl(['Angle', 'Logged rows', 'Graded', 'Remaining to 200', 'Directional CLV N', 'CLV ties', 'Missing CLV', 'CLV win rate', 'CLV 95%', 'ROI 95%', 'Status'], rows)
    body += '<p>GO review requires ≥200 settled unique entries, CLV win-rate lower 95% bound &gt;50%, ROI lower 95% bound &gt;0, and no integrity faults. Intervals need ≥10 game clusters; unavailable intervals mean not enough data. Ties are excluded from directional CLV N. Collection pauses at 200 or a stop condition; promotion is never automatic.</p><p>Implementation: <code>models/pick_tracking.py:paper_review</code> · <code>paper_leads.py</code> · scorecard: <code>python3 scripts/clv_report.py</code>. CLV is probability movement, not realized profit.</p>'
    if not picks:
        body += '<p>No paper entries yet. Keep the recorder running; the scheduler records only eligible prospective angles from captured quotes. Missing quotes, backoff, or angle filters can leave this empty. Check Models for scheduler health.</p>'
    body += early_season_card()
    body += paper_leads.render(a)
    path = Path(os.environ.get('MB_DATA_DIR', ROOT / 'data')) / 'iteration/clv_report.json'
    report = artifact(path)
    body += '<section class=card><h2>CLV scorecard</h2><p>Saved report from scripts/clv_report.py. CLV = last paired pregame close minus entry consensus at the same line; positive means the market moved toward the pick. Report includes app-surfaced picks beyond paper angles.</p>'
    rows = [[E(k), str(s['n']), str(s['games']), signed(s['mean_clv']), E(interval(s['clv_ci95'])), percent(s['pct_positive'])] for k, s in report.items()]
    body += tbl(['Cohort', 'N', 'Games', 'Mean CLV', '95% CI', 'Positive CLV'], rows) if rows else '<p>No saved CLV scorecard. Capture closing quotes and settle completed picks, then run python3 scripts/clv_report.py. Missing closes remain unmeasured.</p>'
    if report:
        from datetime import datetime, timezone
        body += f'<p>Artifact updated {datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()}</p>'
    return a.page('Paper', body + '</section>', 'paper')


def confidence_card():
    path = ROOT / 'research/cal89/w4_confidence_2026-10-28.json'
    try:
        report = json.loads(path.read_text())
    except (OSError, ValueError):
        report = {}
    body = '<section class=card><h2>cal89 confidence audit</h2>'
    if not report:
        return body + '<p>No readable saved confidence audit. Readiness is unmeasured.</p></section>'
    body += '<p>Status: <strong>' + E(str(report.get('status', 'unknown'))) + '</strong> · generated ' + E(str(report.get('generated_at', 'unknown'))) + '</p><p>' + E(str(report.get('methodology', ''))) + '</p>'
    rows = []
    for source, cohort in report.get('cohorts', {}).items():
        for bucket, value in cohort.get('buckets', {}).items():
            rows.append([E(source), E(bucket), str(value.get('n', 0)), percent(value.get('mean_model')), percent(value.get('hit_rate')) if value.get('n') else 'Not enough data', E(interval(value.get('wilson95')))])
    body += tbl(['Overlapping source', 'Model bucket', 'N', 'Mean model', 'Hit rate', 'Wilson 95%'], rows)
    for source, cohort in report.get('cohorts', {}).items():
        body += '<h3>' + E(source) + ' admission / joint counts</h3><pre>' + E(json.dumps({k: cohort.get(k) for k in ('joint', 'full_admission', 'missing_starter_ge89')}, indent=2)) + '</pre>'
    return body + '<p>Saved source: research/cal89/' + E(path.name) + '. Historical evidence does not establish forward readiness.</p></section>'
