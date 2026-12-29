"""Read-only HC paper scanner page."""
from datetime import datetime
from html import escape as E
import json

import hc_scanner
from engine.pregame import pregame


def view(a, qs, flash=''):
    day = qs.get('date', [datetime.now(a.PT).date().isoformat()])[0]
    try:
        rows, sources = hc_scanner.load_frozen(a.DB, day)
    except ValueError:
        return a.page('HC paper scanner', '<p>Invalid date; use YYYY-MM-DD.</p>', 'picks')
    placeable_n = sum(str(r.get('hc_source', {}).get('tag', '')).startswith('list:placeable') for r in rows)
    result = hc_scanner.scan([r for r in rows if pregame(r)])
    from ui_status import confident_picks_card, latest_rebuild
    snapshot_at = max((s.get('created_at', '') for s in sources if isinstance(s, dict)), default='') or None
    saved = latest_rebuild(day, snapshot_at)
    if saved is not None:
        result = hc_scanner.scan([r for r in saved['placeable']['rows'] if pregame(r)])
    body = flash + '<h1>High-confidence paper scanner</h1><p>PAPER / not placed · paper:hc_scan · no orders or ticket logging. Model % ≥89% (our model probability); ask ≤90¢; gap ≤15 points. Shared parlay safety gates also apply.</p>'
    body += confident_picks_card(a, day)
    body += '<form method="get" action="/hc"><label>Date <input type="date" name="date" value="' + E(day) + '"></label><button>Scan frozen lists</button></form>'
    body += '<p>' + E(result['message']) + f". Considered {result['considered']}; admitted {result['admitted']}; searched {result['searched']}.</p>"
    if saved is not None:
        body += '<p>HC results use the latest offline rebuild · ' + E(saved['generated_at']) + '. Frozen-source counts below describe inputs.</p>'
    body += f'<p>Scanned placeable {placeable_n} frozen rows. <a href="/placeable?date={E(day)}">Inspect placeable snapshot</a>. Missing snapshots are not evidence of a completed scan.</p>'
    body += '<p><a href="#hc-rules">HC admission and combo rules</a></p>'
    if not result['combos']:
        body += '<h2>No paper combo available</h2><p>No ticket was created. Failure counts overlap; a row can fail several rules.</p>'
        body += '<h2>Leg failure counts</h2><ul>'
        for reason, count in sorted(result['failures'].items(), key=lambda item: (-item[1], item[0])):
            body += '<li><strong>' + str(count) + '</strong> · ' + E(reason) + '</li>'
        body += '</ul>'
        if not rows:
            body += '<p>No supported frozen rows exist for this date.</p>'
    body += '<p>Independent joint Model estimates are unproven; correlation can reduce actual hit chance. Highest joint chance wins at each size. Search uses the top 24 admitted legs; truncated: ' + str(result['truncated']) + '.</p>'
    body += '<p>Kalshi-style estimates include fitted markup and 7% fee; no executable quote. All returns include the $10 stake. Dabble figures are standard-table comparisons only: adjusted picks, same-game reductions, eligibility, and current payouts are unverified.</p>'
    body += paper_tickets(result)
    body += '<h2 id="hc-rules">HC rules</h2><p>Model % 89–100%; Kalshi YES ask above 0 and at most 90¢; Model minus ask at most 15 points. Props require frozen starter and confirmed lineup evidence; bench, back-to-back and blowout exclusions apply. At most one leg per player and two per game; joint probability at least 10%; estimated EV at least zero. Thresholds are enforced by engine/parlay_rules.py.</p>'
    for title, values in [('Frozen sources', sources), ('Leg rule failures (overlap allowed)', result['failures']), ('Ticket rule failures', result['ticket_failures'])]:
        body += '<h2>' + title + '</h2><pre>' + E(json.dumps(values, indent=2)) + '</pre>'
    return a.page('HC paper scanner', body, 'picks')


def paper_tickets(result):
    """Render offline ticket estimates shared by HC and the placeable page."""
    body = ''
    if result['combos']:
        body += '<h2>Paper tradeoffs at $10 stake</h2><table><tr><th>Legs</th><th>Joint Model</th><th>Kalshi decimal</th><th>Kalshi return / profit</th><th>Dabble reference returns by misses</th></tr>'
    for c in result['combos']:
        body += f"<tr><td>{c['n_legs']}</td><td>{c['joint_p']:.1%}</td><td>{c['kalshi_decimal']:.2f}×</td><td>${c['kalshi_return_10']:.2f} / ${c['kalshi_profit_10']:.2f}</td><td>{E(json.dumps(c['dabble_reference']))}</td></tr>"
    if result['combos']:
        body += '</table>'
    for c in result['combos']:
        body += f"<h3>{c['n_legs']}-leg PAPER ticket / not placed</h3><p>joint_p: {c['joint_p']:.1%} · Estimated $10 return: ${c['kalshi_return_10']:.2f} (includes stake)</p><ul>"
        for r in c['legs']:
            label = ' · '.join(str(r.get(k) or '') for k in ('game', 'player', 'market', 'selection', 'line'))
            body += '<li>' + E(label) + f" · Model % {r['p']:.1%} · ask {r['ask']:.0%}</li>"
        body += '</ul>'
    return body
