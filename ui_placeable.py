"""Read-only frozen placeable evidence; never rebuilds or revalidates quotes."""
from datetime import date, datetime
from html import escape as E
import json
from pathlib import Path
import sqlite3

from ui_read_data import read_db

import hc_scanner
from ui_hc_scanner import paper_tickets

from ui_home import tbl, percent
from engine.parlay_rules import model_probability
from engine.pregame import pregame


def view(a, qs, flash=''):
    day = qs.get('date', [datetime.now(a.PT).date().isoformat()])[0]
    try:
        date.fromisoformat(day)
    except ValueError:
        return a.page('Placeable', '<p>Invalid date; use YYYY-MM-DD.</p>', 'placeable')
    snap = None
    try:
        with read_db(a.DB) as c:
            c.row_factory = sqlite3.Row
            if c.execute("SELECT 1 FROM sqlite_master WHERE name='list_snapshots'").fetchone():
                snap = c.execute("SELECT * FROM list_snapshots WHERE tag='list:placeable' AND list_date=? ORDER BY version DESC LIMIT 1", (day,)).fetchone()
    except sqlite3.Error:
        flash += '<p>Stored snapshot unavailable: database missing, busy, or read budget exceeded.</p>'
    body = flash + '<h1>Placeable snapshot</h1><p>PAPER · list:placeable · frozen admission evidence, not a live executable quote. No orders are created.</p>'
    from ui_status import confident_picks_card, latest_rebuild
    body += confident_picks_card(a, day)
    body += '<form method=get><label>Date <input type=date name=date value="' + E(day) + '"></label><button>View snapshot</button></form>'
    saved = latest_rebuild(day, snap['created_at'] if snap is not None else None)
    if saved is not None:
        # Render the same evidence as the shared status card, including empty reports.
        snap = dict(rows_json=json.dumps(saved['placeable']['rows']),
                    params_json=json.dumps(saved['placeable']), version='rebuild',
                    created_at=saved['generated_at'])
    if snap is None:
        body += '<p class=empty>No saved placeable snapshot for this date. The status card above reports the latest available rebuild evidence; an absent snapshot alone does not establish a zero count.</p>'
    else:
        rows = [r for r in json.loads(snap['rows_json']) if pregame(r)]
        params = json.loads(snap['params_json'] or '{}')
        for key in ('rows', 'ranked_legs', 'candidate_rows', 'near_miss', 'near_misses'):
            if isinstance(params.get(key), list):
                params[key] = [r for r in params[key] if pregame(r)]
        body += f'<p>Version {snap["version"]} · frozen {E(snap["created_at"])} · {len(rows)} pregame legs · considered {E(str(params.get("considered", "unknown")))}</p>'
        def table(values):
            return tbl(['Game', 'Player', 'Market / selection / line', 'OUR Model %', 'Kalshi ask'], [[E(str(r.get('game') or r.get('event_id') or '—')), E(str(r.get('player') or '—')), E(' / '.join(str(r.get(k, '—')) for k in ('market', 'selection', 'line'))), percent(model_probability(r)), percent(r.get('ask'))] for r in values])
        ranked = sorted(params.get('ranked_legs', []), key=lambda r: model_probability(r) or 0, reverse=True)
        body += '<h2>Top confirmed pregame legs by OUR Model %</h2><p>Our model probability descending; no hard model or price gate. Paper research; cached asks require revalidation.</p>'
        body += table(ranked) if ranked else '<p>No confirmed pregame model legs available yet.</p>'
        body += '<h2>Legacy HC admission diagnostics</h2>'
        body += table(rows) if rows else '<p class=empty>No frozen legs passed admission. No ticket is available from this snapshot.</p>'
        candidates = [r for r in params.get('candidate_rows', []) if pregame(r)]
        if candidates is not None:
            body += '<h2>Tonight candidate evidence · excluded legs included</h2><p>Model % is OUR model_p (p_model/model_prob/hit_prob/p); never market mid. Cached evidence only; missing confirmation blocks admission.</p>'
            body += tbl(['Game / player', 'Market / selection / line', 'OUR Model %', 'Kalshi ask', 'Gap pp', 'Starter', 'Confirmed', 'Failures'], [
                [E(str(r.get('game') or r.get('event_id'))) + ' / ' + E(str(r.get('player'))),
                 E(' / '.join(str(r.get(k)) for k in ('market', 'selection', 'line'))),
                 percent(model_probability(r)), percent(r.get('ask')),
                 E(str(round(100 * (model_probability(r) - r['ask']), 4))) if model_probability(r) is not None and r.get('ask') is not None else 'unknown',
                 E(str(r.get('starter', r.get('pregame_starter')))), E(str(r.get('in_lineup'))),
                 E('; '.join(r.get('combo_rejection_reasons', [])))] for r in candidates])
        result = hc_scanner.scan(rows)
        body += '<h2>PAPER tickets / not placed</h2>'
        body += '<p>' + E(result['message']) + f". HC admitted {result['admitted']}; searched {result['searched']}; truncated: {result['truncated']}.</p>"
        body += '<p>Independent joint Model estimates; correlation can reduce actual hit chance. Estimated returns include the $10 stake, fitted markup and fee; no executable quote. Dabble returns are unverified standard-table references.</p>'
        body += paper_tickets(result)
        if not result['combos']:
            body += '<p>No paper ticket passed the shared admission, correlation, joint probability and EV gates.</p>'
        body += '<details><summary>Paper ticket rule failures</summary><pre>' + E(json.dumps(dict(legs=result['failures'], tickets=result['ticket_failures']), indent=2)) + '</pre></details>'
        body += '<h2>Frozen readiness and exclusions</h2><pre>' + E(json.dumps({k: v for k, v in params.items() if k != 'candidate_rows'}, indent=2)) + '</pre>'
        near = params.get('near_miss') or params.get('near_misses') or (params.get('rules') or {}).get('near_misses')
        body += '<h2>Near misses · excluded from admission</h2>'
        body += '<pre>' + E(json.dumps(near, indent=2)) + '</pre>' if near else '<p>No near-miss evidence was saved in this snapshot.</p>'
    body += '<p><a href="/hc?date=' + E(day) + '">HC paper scan →</a> · <a href=/status>Capture status →</a></p>'
    return a.page('Placeable', body, 'placeable')
