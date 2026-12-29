"""Read-only operator health surface. Never refreshes feeds or grades picks."""
import fcntl
from engine.pregame import pregame
import json
import os
import socket
import sqlite3
from datetime import datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.freeze_status import report
from ui_read_data import read_db, saved_json

ROOT = Path(__file__).resolve().parent
PT = ZoneInfo('America/Los_Angeles')
UTC = ZoneInfo('UTC')


def tip_countdown(tip, now):
    """Elapsed minutes use instants, including across Pacific DST changes."""
    seconds = (tip.astimezone(UTC) - now.astimezone(UTC)).total_seconds()
    minutes = int(abs(seconds) // 60)
    return f'{minutes} minutes ' + ('to tip' if seconds >= 0 else 'since tip')


def lock_state(path):
    """Probe an existing lifetime lock without creating a file."""
    try:
        with Path(path).open('r') as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return 'running (lifetime lock held)'
            fcntl.flock(handle, fcntl.LOCK_UN)
            return 'stopped (lock free)'
    except FileNotFoundError:
        return 'unknown (no lock file)'
    except OSError:
        return 'unknown (lock unavailable)'


def process_status(folder, port, snapshot):
    pid_state = 'unknown (no valid PID file)'
    try:
        pid = int((folder / 'app.pid').read_text().strip())
        if pid > 0:
            os.kill(pid, 0)
            pid_state = 'alive (PID file; identity unverified)'
    except ProcessLookupError:
        pid_state = 'stopped (stale PID file)'
    except (OSError, ValueError):
        pass
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=.15):
            port_state = 'listening'
    except OSError:
        port_state = 'unavailable'
    return {'App': 'up (serving this page)', 'App PID': pid_state,
            'App port': f'{port}: {port_state}',
            'Recorder': lock_state(str(snapshot) + '.lock'),
            'Kalshi refresh loop': lock_state(folder / 'kalshi_refresh_loop.lock')}


def query(path, sql):
    with read_db(path) as conn:
        return conn.execute(sql).fetchall()


def latest_rebuild(day, snapshot_at=None):
    """Return the canonical rebuild only when it supersedes a frozen snapshot."""
    candidates = [ROOT / 'research/cal89' / f'confident_board_{day}.json']
    candidates.extend((ROOT / 'research/loop_runs').glob(f'confident_picks_wave*/confident_board_{day}.json'))
    valid = []
    for path in candidates:
        try:
            saved = saved_json(path)
            generated = datetime.fromisoformat(saved['generated_at'].replace('Z', '+00:00'))
            if (saved['date'] == day and saved.get('paper') is True and saved.get('offline') is True
                    and isinstance(saved['placeable']['rows'], list) and isinstance(saved['paper_tickets'], list)
                    and (snapshot_at is None or generated >= datetime.fromisoformat(snapshot_at.replace('Z', '+00:00')))):
                valid.append((generated, saved))
        except (OSError, ValueError, TypeError, KeyError):
            continue
    if not valid:
        return None
    saved = max(valid, key=lambda item: item[0])[1]
    saved['placeable']['rows'] = [r for r in saved['placeable']['rows'] if pregame(r)]
    saved['paper_tickets'] = [t for t in saved['paper_tickets'] if t.get('legs') and all(pregame(r) for r in t['legs'])]
    return saved



def section_a_evidence(day):
    """Count confirmation-only observations in the latest saved W4 candidate audit."""
    reports = []
    for path in (ROOT / 'research/loop_runs').glob('confident_picks_wave*/W4_CANDIDATES.json'):
        try:
            saved = saved_json(path)
            if (saved['date'] != day or saved.get('paper') is not True
                    or saved.get('offline') is not True or not isinstance(saved['candidates'], list)):
                continue
            observed = datetime.fromisoformat(saved['generated_at'].replace('Z', '+00:00'))
            reason = 'Prop requires a starter in the confirmed lineup'
            count = sum(pregame(row) and row.get('combo_rejection_reasons') == [reason]
                        and row.get('starter', row.get('pregame_starter')) is not False
                        and row.get('in_lineup') is not False
                        for row in saved['candidates'])
            reports.append((observed, count, saved['generated_at']))
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            continue
    if not reports:
        return '<p>Section A candidates (PAPER / not admitted): <b>unmeasured</b>. No saved candidate audit for this PT date.</p>'
    _, count, captured = max(reports, key=lambda item: item[0])
    return ('<p>Section A candidates (PAPER / not admitted): <b>' + str(count)
            + '</b> · fail ONLY starter / confirmed lineup evidence. Saved evaluation: '
            + escape(captured) + '. Cached source observations, including repeated contracts; '
            'not live confirmation or admitted legs. Model % = OUR model probability. '
            'Confirmation and fresh quotes still require revalidation.</p>')


def nhl_waiting_evidence(a, day, now=None):
    """Read saved lineup counts and cached tips; never poll a provider."""
    now = now or datetime.now(PT)
    parts = []
    if day == '2026-10-28':
        tip = datetime(2026, 10, 28, 16, 30, tzinfo=PT)
        countdown = tip_countdown(tip, now)
        eligibility = 'PREGAME · timing gate only' if now < tip else 'STARTED · excluded from confident picks'
        parts.append(f'PHI@WSH · 4:30 PM PT · {countdown} · {eligibility}. Countdown uses the clock at page render; evidence below is saved.')
    parts.append('Near-tip collector: ' + lock_state(ROOT / 'data/nhl_neartip_capture.lock'))
    for lock in sorted((ROOT / 'research/loop_runs').glob('confident_picks_wave*/watchdog.lock')):
        parts.append(f'Tip watchdog ({lock.parent.name}): ' + lock_state(lock))
    try:
        receipts = []
        for path in (ROOT / 'research/loop_runs').glob('confident_picks_wave*/**/neartip_last.json'):
            try:
                receipt = saved_json(path)
                if receipt.get('day') == day:
                    receipts.append((datetime.fromisoformat(receipt['at'].replace('Z', '+00:00')), receipt))
            except (OSError, ValueError, KeyError, TypeError):
                continue
        if receipts:
            observed, receipt = max(receipts, key=lambda item: item[0])
            age = max(0, int((now - observed).total_seconds() // 60))
            parts.append(f'Near-tip receipt age: {age} minutes. Lineup counts cover the saved NHL slate and may include repeated source observations, not unique players.')
            parts.append(f"Saved NHL lineup rows: confirmed_in {receipt.get('confirmed_in', 'unknown')} · projected {receipt.get('projected', 'unknown')} · observed {receipt['at']}. Counts are saved evidence, not live confirmation.")
        else:
            parts.append('Saved NHL lineup rows: confirmed_in unknown · projected unknown · no receipt for this PT date. No confirmation claimed.')
    except OSError:
        pass
    try:
        tips = []
        for away, home, start in query(a.DB, "SELECT away_abbr,home_abbr,start_utc FROM events WHERE league='nhl' ORDER BY start_utc"):
            tip = datetime.fromisoformat(start.replace('Z', '+00:00'))
            local = tip.astimezone(PT)
            if local.date().isoformat() != day:
                continue
            countdown = tip_countdown(tip, now)
            eligibility = 'PREGAME · timing gate only' if now < tip else 'STARTED · excluded from confident picks'
            tips.append(f"{away} @ {home}: {local.strftime('%I:%M %p')} PT ({countdown}) · {eligibility}")
        parts.append('NHL tips: ' + ('; '.join(tips) if tips else 'no cached events for this PT date.'))
    except (OSError, sqlite3.Error, ValueError, TypeError, AttributeError):
        parts.append('NHL tip countdown unavailable from cached events.')
    return ''.join('<p>' + escape(part) + '</p>' for part in parts)


def confident_picks_card(a, day):
    """Current ranking policy; saved evidence only, filtered again at render."""
    from engine.placeable import ranked_confident
    from engine.parlay_rules import model_probability, admit
    from ui_home import tbl, percent
    now = datetime.now(PT)
    saved = latest_rebuild(day)
    board = saved['placeable'] if saved else {}
    if not saved:
        try:
            with read_db(a.DB) as conn:
                row = conn.execute("SELECT rows_json,params_json FROM list_snapshots WHERE tag='list:placeable' AND list_date=? ORDER BY version DESC LIMIT 1", (day,)).fetchone()
            if row:
                board = json.loads(row[1] or '{}')
                board.setdefault('rows', json.loads(row[0]))
        except (OSError, sqlite3.Error, ValueError, TypeError):
            pass
    candidates = board.get('candidate_rows') or board.get('ranked_legs') or (saved or {}).get('ranked_legs') or board.get('rows', [])
    candidates = [r for r in candidates if pregame(r, now)]
    ranked = ranked_confident(candidates, now)
    body = ('<section class=card aria-label="Confident picks status"><h2>Confident pregame picks · ranked by OUR Model %</h2>'
            '<p><b>PAPER / not placed.</b> No orders without Blaine’s exact-leg yes.</p>'
            '<p>Model % = OUR model probability (model_p), never Kalshi implied probability or mid. Kalshi ask is price only.</p>'
            '<p>Rank by our model probability descending. No hard model probability or ask-price admission threshold. '
            'Model % is the leg’s confidence grade; calibration remains separate.</p>'
            '<p>Pregame only: live, in-progress and tip-passed games are excluded; missing start times block eligibility. '
            'Props still require confirmed participation and starter evidence.</p>')
    body += '<p>Ranked pregame legs: <b>' + str(len(ranked)) + '</b> · saved evidence: ' + escape(str((saved or {}).get('generated_at', 'snapshot / unavailable'))) + '</p>'
    if ranked:
        body += tbl(['Rank', 'Game / player', 'Market / selection / line', 'Model % grade (ours)', 'Tip countdown', 'Kalshi ask (price)'], [
            [str(i), escape(str(r.get('game') or r.get('event_id') or '—')) + ' / ' + escape(str(r.get('player') or '—')),
             escape(' / '.join(str(r.get(k, '—')) for k in ('market', 'selection', 'line'))),
             percent(model_probability(r)), escape(tip_countdown(datetime.fromisoformat(r['start_utc'].replace('Z', '+00:00')), now)),
             percent(r.get('ask'))] for i, r in enumerate(ranked, 1)])
    else:
        body += '<p>No confirmed pregame model picks available in saved evidence. Inspect participation, model coverage and tip timing below; refresh evidence to reassess the remaining slate.</p>'
    blocked = []
    for r in candidates:
        ok, reasons = admit(r, ranked=True)
        if not ok:
            blocked.append(escape(str(r.get('player') or r.get('game') or r.get('event_id') or 'Leg')) + ': ' + escape('; '.join(reasons)))
    body += '<h3>Blockers / missing evidence</h3>'
    body += '<ul>' + ''.join('<li>' + r + '</li>' for r in blocked[:20]) + '</ul>' if blocked else '<p>No candidate safety failures saved, or candidate evidence unavailable. Cached asks require fresh quote revalidation before any decision.</p>'
    body += nhl_waiting_evidence(a, day, now)
    return body + '</section><details><summary>Legacy HC diagnostics · separate from current ranking</summary>' + legacy_confident_picks_card(a, day) + '</details>'


def legacy_confident_picks_card(a, day):
    """Read frozen evidence only; no model building, feed refresh, or orders."""
    import hc_scanner
    blockers = []
    waiting = False
    snap = None
    system = 'SYSTEM UNMEASURED'
    review_tickets = []
    admitted = tickets = 'unmeasured'
    detail = 'No saved placeable snapshot; admission is unmeasured.'
    try:
        with read_db(a.DB) as c:
            c.row_factory = sqlite3.Row
            snap = c.execute("SELECT * FROM list_snapshots WHERE tag='list:placeable' AND list_date=? ORDER BY version DESC LIMIT 1", (day,)).fetchone()
        if snap is not None:
            rows = [r for r in json.loads(snap['rows_json']) if pregame(r)]
            params = json.loads(snap['params_json'] or '{}')
            if not isinstance(rows, list) or not isinstance(params, dict):
                raise ValueError('Invalid snapshot')
            admitted = str(len(rows))
            detail = f"Frozen v{snap['version']} · {snap['created_at']}"
            rules = params.get('rules') or {}
            counts = params.get('counts') or rules.get('readiness_counts') or {}
            if not rows:
                blockers.append(params.get('empty_reason') or rules.get('empty_reason') or 'No frozen legs passed admission.')
            for key, value in (params.get('excluded') or {}).items():
                if value:
                    blockers.append(f'{key}: {value} (saved exclusions; counts may overlap)')
            near = params.get('near_misses') or rules.get('near_misses') or []
            nhl = [r for r in rows + near if r.get('league') == 'nhl' and r.get('player')]
            if nhl and not any(r.get('in_lineup') is True for r in nhl):
                blockers.append('No NHL confirmed lineups in saved candidate evidence; NHL prop readiness is blocked.')
        else:
            blockers.append(detail)
        # A canonical rebuild already contains readiness and paper tickets.
        # Do not load all frozen sources or enumerate combos just to overwrite them.
        saved = latest_rebuild(day, snap['created_at'] if snap is not None else None)
        frozen, sources = ([], []) if saved is not None else hc_scanner.load_frozen(a.DB, day)
        if sources:
            result = hc_scanner.scan([r for r in frozen if pregame(r)])
            review_tickets = result['combos']
            tickets = str(len(review_tickets))
            if not result['combos']:
                blockers.append(result['message'])
        else:
            blockers.append('No supported frozen HC sources; paper ticket count is unmeasured.')
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, AttributeError):
        blockers.append('Frozen readiness unavailable: missing, locked, or invalid stored data.')
    # Empty rebuilds deliberately do not append snapshots. Prefer their newer
    # report so an older nonempty freeze cannot advertise tickets for tonight.
    try:
        saved = latest_rebuild(day, snap['created_at'] if snap is not None else None)
        if saved is not None:
            generated = saved['generated_at']
            board = saved['placeable']
            admitted = str(len(board['rows']))
            review_tickets = saved['paper_tickets']
            tickets = str(len(review_tickets))
            detail = 'Offline rebuild · ' + generated
            detail += ' · Paper only; quote freshness reevaluated at page render'
            system = 'SYSTEM READY (offline rebuild completed)'
            blockers = [f'{key}: {value} (saved rebuild exclusions; counts may overlap)'
                        for key, value in board.get('excluded', {}).items() if value]
            lineup_reason = 'Prop requires a starter in the confirmed lineup'
            numeric = board.get('counts', {}).get('numeric_admitted', 0)
            lineup_only = sum(pregame(r) and r.get('combo_rejection_reasons') == [lineup_reason]
                              for r in board.get('near_misses', []))
            waiting = not board['rows'] and numeric > 0 and lineup_only == numeric
            if not board['rows']:
                blockers.insert(0, board.get('empty_reason') or 'No legs passed the latest offline rebuild.')
    except (OSError, ValueError, TypeError, KeyError):
        pass
    availability = ('TONIGHT EMPTY' if admitted == '0' else
                    'PLACEABLE ' + admitted if admitted != 'unmeasured' else
                    'TONIGHT UNMEASURED')
    from engine.quote_freshness import ticket_freshness
    freshness = ticket_freshness(review_tickets)
    if freshness['status'] == 'READY':
        availability = 'TICKETS READY (PAPER) · ' + availability
    elif tickets not in ('0', 'unmeasured'):
        availability = 'TICKETS NOT-READY (quote freshness) · ' + availability
    detail += ' · Quote freshness: every ask must be captured within 5 minutes; missing, invalid, future or stale timestamps block READY.'
    for index, ages in enumerate(freshness['legs'], 1):
        detail += f' Ticket {index} quote ages: ' + ', '.join(
            (f"{age['age_minutes']:.2f} min" if age['age_minutes'] is not None else 'unknown')
            + ' (' + age['reason'] + ')' for age in ages)
    verdict = 'NOT-READY · saved cal89 verdict unavailable'
    try:
        audits = (ROOT / 'research/cal89').glob('w*_*.json')
        for path in sorted(audits, key=lambda p: p.stat().st_mtime, reverse=True):
            audit = saved_json(path)
            if audit.get('status') not in ('READY', 'NOT-READY'):
                continue
            verdict = audit['status'] + ' · ' + path.name
            verdict += ' · saved ' + str(audit.get('generated_at') or datetime.fromtimestamp(path.stat().st_mtime, ZoneInfo('UTC')).isoformat())
            break
    except (OSError, ValueError, AttributeError):
        pass
    body = ('<section class=card aria-label="Confident picks status"><h2>Confident picks status</h2>'
            '<p><b>PAPER / not placed.</b> Read-only frozen evidence; no orders are created.</p>'
            '<p><b>' + escape(system) + '</b> · <b>' + escape(availability) + '</b>. Live service health and calibration are reported separately.</p>'
            '<p>Model % is our model probability (p_model / hit_prob). Kalshi ask is price only; Kalshi implied probability or mid is never Model % or confidence.</p>'
            '<p>Historical HC diagnostics only; these do not control current model ranking. '
            'props require starter and confirmed lineup evidence. Shared safety gates apply.</p>'
            '<p>Pregame only: live, in-progress and tip-passed games are excluded from placeable legs and HC tickets. Missing start time blocks admission. A future tip alone does not establish admission.</p>'
            '<p>Snapshot date (PT): ' + escape(day) + '</p>'
            '<p>Placeable admitted count: <b>' + admitted + '</b> · HC paper ticket count: <b>' + tickets + '</b>'
            ' (best available by size, 2–4 legs; bounded offline scan).</p>'
            '<p>' + escape(detail) + '</p><p>cal89: <b>' + escape(verdict) + '</b>. '
            'Saved audit verdict; ticket availability does not establish calibrated confidence.</p>')
    body += section_a_evidence(day)
    body += nhl_waiting_evidence(a, day)
    if waiting:
        body += '<p><b>Waiting on confirmed skaters.</b> Confirmed participation is the sole saved admission blocker; quotes still require live revalidation.</p>'
    if blockers:
        body += '<h3>Blockers / missing evidence</h3><ul>' + ''.join('<li>' + escape(str(x)) + '</li>' for x in blockers) + '</ul>'
    else:
        body += '<p>No admission or ticket blockers found in saved evidence; calibration verdict still applies.</p>'
    body += ('<h3>Next evidence / decision pointers</h3>'
             '<p>Near-tip: scripts/nhl_neartip_capture.py waits for genuine confirmed skaters, '
             'then guards the canonical rebuild. Inspect its receipt and the rebuild timestamp; '
             'projected lines do not establish admission. Quotes still require live revalidation.</p>'
             '<p><a href="/status?doc=w6_calibration">W6 calibration / shrink</a> · '
             '<a href="/status?doc=w12_decision">W12 decision card</a> · '
             '<a href="/status?doc=w12_counterfactuals">W12 scarcity counterfactuals</a>. '
             'Historical numeric supply and fixture tickets do not establish calibrated readiness.</p>')
    return body + '<p><a href="/placeable?date=' + escape(day) + '">Placeable</a> · <a href="/hc?date=' + escape(day) + '">HC paper scan</a> · <a href="/calibration">Calibration</a></p></section>'


def view(a, qs, flash=''):
    documents = {'nfl_pending': ROOT / 'research/grading/NFL_PENDING_2026-10-23.md',
                 'nfl_apply': ROOT / 'research/grading/NFL_PENDING_APPLY.md',
                 'w6_calibration': ROOT / 'research/cal89/W6_CALIBRATION_2026-10-28.md',
                 'w12_decision': ROOT / 'research/loop_runs/confident_picks_wave12_2026-10-28/BLAINE_DECISION.md',
                 'w12_counterfactuals': ROOT / 'research/cal89/W12_COUNTERFACTUALS.md'}
    doc = documents.get(qs.get('doc', [''])[0])
    if doc is not None:
        try:
            content = doc.read_text()
        except OSError:
            content = 'Saved evidence document unavailable.'
        return ('<!doctype html><html lang=en><meta charset=utf-8><title>Saved operator evidence</title>'
                '<a href=/status>Back to status</a><pre style="white-space:pre-wrap">' + escape(content) + '</pre></html>')
    folder = Path(os.environ.get('MB_DATA_DIR', Path(a.DB).parent))
    snapshot = Path(os.environ.get('MB_SNAPSHOT_DB', folder / 'snapshots.db'))
    date = qs.get('date', [datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat()])[0]
    try:
        date = datetime.strptime(date, '%Y-%m-%d').date().isoformat()
    except ValueError:
        date = datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat()
    sections = [confident_picks_card(a, date)]

    def section(title, value):
        sections.append(f'<section class=card><h2>{escape(title)}</h2><pre style="white-space:pre-wrap">{escape(json.dumps(value, indent=2))}</pre></section>')

    section('Processes', process_status(folder, a.PORT, snapshot))
    try:
        section('Freeze status · ' + date, report(date, folder, timeout=.15, master_path=a.DB, snapshot_path=snapshot))
    except (OSError, sqlite3.Error, ValueError, TypeError):
        section('Freeze status', 'Unavailable: missing, locked, or invalid stored data')
    try:
        registry = json.loads((folder / 'iteration/registry.json').read_text())
        section('Model registry current', registry.get('current', 'unknown'))
    except (OSError, ValueError, AttributeError):
        section('Model registry current', 'Unavailable')
    try:
        rows = query(a.DB, "SELECT v FROM meta WHERE k='oddsapi_quota'")
        quota = json.loads(rows[0][0]) if rows else {}
        section('Odds API remaining · cached metadata only', {k: quota.get(k) for k in ('remaining', 'at')})
    except (sqlite3.Error, ValueError, TypeError, AttributeError):
        section('Odds API remaining', 'Unavailable: metadata missing, invalid, or database locked')
    try:
        rows = query(a.DB, "SELECT league, substr(start_utc,1,10), count(*) FROM pick_log WHERE result IS NULL OR result='' OR result='pending' GROUP BY 1,2 ORDER BY 2,1")
        section('Pending pick_log rows by league / event date (UTC)',
                [dict(league=lg, date=day or 'unknown', count=n) for lg, day, n in rows] or 'No pending picks')
    except sqlite3.Error:
        section('Pending picks', 'Unavailable: table missing or database locked')
    try:
        from scripts.classify_nfl_pending import report as nfl_report
        classified = nfl_report(a.DB)
        section('NFL pending classification · Oct 23 audit cohort',
                dict(counts=classified['counts'], proposed_grades=classified['proposed_grades']))
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError):
        section('NFL pending classification', 'Unavailable: local audit or database missing/invalid')
    sections.append('<p><a href="/status?doc=nfl_pending">NFL pending evidence</a> · '
                    '<a href="/status?doc=nfl_apply">NFL grading apply plan</a></p>')
    section('What to run next · offline evidence', {
        'Calibration': 'After verified grading: python3 scripts/model_reliability.py',
        '89% buckets': 'After verified grading: python3 research/cal89/refresh.py',
        'CLV': 'After closing quotes are stored: python3 scripts/clv_report.py',
        'Pending': 'Review research/grading/PENDING_CLASSIFY_2026-10-28.md; confirm final status and exact market before grading. Never mass-void missing stats.',
    })
    body = ''.join(sections)
    return ('<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">'
            '<title>Health / Status</title><link rel=stylesheet href=/static/app.css><body><main>'
            '<nav><a href=/>Home</a> · <a href=/status>Health / Status</a></nav><h1>Health / Status</h1>'
            '<p>Stored data only. Process liveness does not guarantee successful captures. '
            'Pending counts are logged pick rows, including repeated sightings, not unique bets.</p>' + body +
            '<p>Status note: MLB pending entries dated 2026-10-29 require schedule and settlement review; '
            'season completion is unverified. No automatic voiding without grading rules.</p></main></body></html>')
