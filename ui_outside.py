"""Read-only outside-model evidence from the offline backtest artifact."""
import json
import math
import os
import sqlite3
from datetime import datetime
from html import escape
from pathlib import Path


def text(value):
    return escape(str(value))


def table(headers, rows):
    return '<div style="overflow-x:auto"><table><thead><tr>' + ''.join('<th>'+text(h)+'</th>' for h in headers) + '</tr></thead><tbody>' + ''.join('<tr>'+''.join('<td>'+text(v)+'</td>' for v in row)+'</tr>' for row in rows) + '</tbody></table></div>'


def gap(row):
    """Compare recorded lines only when every observation has the same side."""
    obs = row.get('observations', [])
    if len(obs) < 2 or len({str(o.get('selection')) for o in obs}) != 1:
        return None
    lines = [o.get('line') for o in obs]
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in lines):
        return None
    return max(lines) - min(lines)


def forward_evidence(a):
    body = '<section class=card><h2>Latest collector status</h2>'
    states, outside, ours = [], [], []
    if hasattr(a, 'db'):
        try:
            with a.db() as c:
                states = [(r[0].split(':', 1)[1], json.loads(r[1])) for r in c.execute("SELECT k,v FROM meta WHERE k LIKE 'outside_models:%' ORDER BY k")]
                outside = [dict(r) for r in c.execute("SELECT * FROM capper_picks WHERE capper IN ('sam','sasser') AND market='SPREAD' ORDER BY created_at DESC,id DESC") if 'live first-seen capture' in (r['notes'] or '')]
                ours = [dict(r) for r in c.execute("SELECT p.*,e.start_utc AS event_start FROM pick_log p JOIN events e ON p.event_id=e.event_id AND p.league=e.league WHERE p.market='SPREAD' AND p.selection IN ('home','away') AND COALESCE(p.ranking_source,'') NOT LIKE 'capper:%' AND COALESCE(p.venue,'') NOT LIKE 'capper:%' ORDER BY p.shown_at DESC,p.id DESC")]
        except (sqlite3.Error, ValueError, TypeError):
            body += '<p>Stored forward evidence unavailable.</p>'
    rows = [(key, s.get('status', 'unknown'), s.get('last_run', 'never'), s.get('last_success', 'never'), s.get('frozen_total', 0), s.get('error') or 'none', s.get('retry_after') or 'none') for key, s in states if isinstance(s, dict)]
    body += table(['Board', 'Status', 'Last attempt (UTC)', 'Last success (UTC)', 'Frozen total', 'Error', 'Retry after'], rows) if rows else '<p>No collector runs recorded.</p>'
    body += '</section><section class=card><h2>Outside vs our frozen spreads</h2><p>Latest saved pregame observations per source/event. Lines normalized to home handicap; gap = outside minus ours. These are selected spread lines, not independent margin forecasts or executable edges. Both capture times are shown; no live lines fetched.</p>'
    def stamp(value):
        d = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        if d.tzinfo is None:
            raise ValueError('Missing timezone')
        return d
    def line(row):
        value = row.get('line')
        return value if row.get('selection') == 'home' else -value
    latest = {}
    for r in ours:
        try:
            if stamp(r['shown_at']) >= stamp(r['event_start']): continue
            if r['selection'] not in ('home','away') or not math.isfinite(line(r)): continue
        except (ValueError, TypeError): continue
        latest.setdefault((r['league'], r['event_id']), r)
    rows, seen = [], set()
    for r in outside:
        key = (r['capper'], r['league'], r['event_id'])
        if key in seen: continue
        seen.add(key)
        own = latest.get((r['league'], r['event_id']))
        if own is None: continue
        try:
            if stamp(r['created_at']) >= stamp(own['event_start']): continue
            if r['selection'] not in ('home','away') or not math.isfinite(line(r)): continue
            delta = line(r) - line(own)
        except (ValueError, TypeError): continue
        rows.append((r['capper'], r['league'], r['event_id'], r['created_at'], f"{line(r):+g}", own['shown_at'], f"{line(own):+g}", f"{delta:+g} points", 'Same side' if r['selection'] == own['selection'] else 'Opposing sides'))
    rows.sort(key=lambda r: abs(float(r[7].split()[0])), reverse=True)
    body += table(['Source', 'League', 'Event', 'Outside first seen', 'Outside home line', 'Our freeze', 'Our home line', 'Gap', 'Selection agreement'], rows) if rows else '<p>No comparable overlap between outside captures and our frozen pregame spreads. Gaps unavailable.</p>'
    return body + '</section>'


def render(a, flash='', path=None):
    path = Path(path) if path is not None else Path(os.environ.get('MB_DATA_DIR', Path(__file__).resolve().parent / 'data')) / 'iteration/outside_models.json'
    body = flash + '<h1>Outside models</h1><p><span class="badge paper">PAPER</span> · Unproven · <strong>NO-GO</strong>. Read-only historical evidence; no automatic promotion. The capper tracker remains separate.</p>'
    body += forward_evidence(a)
    try:
        report = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(report, dict):
            raise ValueError('Expected object')
    except (OSError, ValueError):
        return a.page('Outside models', body + '<section class=card><h2>No saved evidence</h2><p>No readable data/iteration/outside_models.json. N unavailable; accuracy and line gaps unavailable.</p></section>', 'outside')
    body += '<section class=card><h2>Saved evidence</h2><p>As of ' + text(report.get('as_of', 'unknown')) + ' · Canonical N: ' + text(report.get('canonical_rows', 'unavailable')) + '. Cohorts overlap; do not sum their N.</p>'
    statuses = report.get('go_status', {})
    body += table(['Source', 'Saved GO status'], statuses.items()) if isinstance(statuses, dict) and statuses else '<p>No saved GO status. NO-GO pending forward evidence.</p>'
    results = report.get('results', {})
    rows = [(k, v.get('n', 'unavailable'), v.get('value_add', {}).get('status', 'unavailable')) for k, v in results.items() if isinstance(v, dict)] if isinstance(results, dict) else []
    body += table(['Historical cohort / proof set', 'N', 'Value-add evidence'], rows) if rows else '<p>No saved cohort counts.</p>'
    body += '</section><section class=card><h2>Disagreements vs stored lines · biggest gaps</h2><p>These are source/reveal/priced-ticket disagreements, not live market edges or model-versus-market projections. Gaps use the same selection only; opposite sides are not comparable. No live lines fetched.</p>'
    disagreements = report.get('disagreements', [])
    disagreements = [r for r in disagreements if isinstance(r, dict) and isinstance(r.get('observations', []), list) and all(isinstance(o, dict) for o in r.get('observations', []))] if isinstance(disagreements, list) else []
    rows = []
    for r in sorted(disagreements, key=lambda r: gap(r) if gap(r) is not None else -1, reverse=True):
        delta = gap(r)
        observations = '; '.join(f"{o.get('source', 'unknown')}: {o.get('selection', 'unknown')} {o.get('line', 'unavailable')} ({o.get('proof_tier', 'unknown')})" for o in r.get('observations', []))
        rows.append((r.get('capper', 'unknown'), r.get('event_id', 'unknown'), f'{delta:g} points' if delta is not None else 'Not comparable / unavailable', observations))
    body += table(['Source', 'Event', 'Stored line gap', 'Observations / proof'], rows) if rows else '<p>No saved disagreements. Model-versus-market gaps unavailable.</p>'
    body += '</section><section class=card><h2>Proof-tier notes</h2><p>A_self_post: timestamped self-post before kickoff. A_third_party: qualifying third-party capture. B_week_announced: sensitivity only; announcements do not freeze contents. Excluded observations do not qualify. Historical evidence cannot establish forward accuracy; no accuracy is inferred here.</p>'
    tiers = report.get('tiers', {})
    body += table(['Proof tier', 'Canonical N'], tiers.items()) if isinstance(tiers, dict) and tiers else '<p>No saved proof-tier counts.</p>'
    return a.page('Outside models', body + '</section>', 'outside')
