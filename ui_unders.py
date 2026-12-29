"""/unders page: forward-tracked unders (Model % vs actual hit rate). Read-only."""
from html import escape as E
import unders_tracking as u
import unders_list
import daily_top50 as d
from datetime import datetime
from ui_home import tbl, percent
from engine.gap_trust import gap_trust


def trust_display(row):
    """Derive diagnostics for older frozen rows without changing the freeze."""
    diagnostic = row.get("gap_trust") or gap_trust(
        row["hit_prob"], row.get("market_nv_used", row.get("market_nv", row.get("fair_prob"))), row.get("cal_p"))
    return E(diagnostic["tier"]) + " · " + percent(diagnostic["adjusted_prob"])


def _table(groups, label):
    rows = [[E(str(k)), str(s['n']), str(s['hits']), percent(s['hit_rate']), percent(s['model']),
             ('—' if s['gap'] is None else f"{s['gap']*100:+.1f}"),
             '—' if s['lo'] is None else f"{s['lo']*100:.0f}–{s['hi']*100:.0f}%"] for k, s in groups.items()]
    return tbl([label, 'N', 'Hits', 'Hit rate', 'Mean Model %', 'Hit − Model (pts)', 'Wilson 95%'], rows, num_cols=(1, 2, 3, 4, 5))


def view(a, qs, flash=''):
    with a.db() as c:
        r = u.report(c)
        today = datetime.now(d.PT).date().isoformat()
        snapshots = d.snapshots(c, today, tag=unders_list.TAG)
    o = r['overall']
    body = flash + '<div class=hero><div><div class=eyebrow>forward tracking · pregame only</div><h1>Unders tracker</h1></div></div>'
    body += ('<div class="card warnbox"><span class="badge paper">PAPER</span> Every graded pregame UNDER we showed (pick log + official lists), '
             'one row per exact contract at its earliest capture. Model % is what we displayed then; hit rate is what happened. '
             f'A market joins an unders-only list only after ≥{u.QUALIFY_N} forward legs with a Wilson lower bound ≥{u.QUALIFY_LO:.0%}.</div>')
    body += (f'<p><b>All unders:</b> {o["hits"]}/{o["n"]} hit ({percent(o["hit_rate"])}) vs mean Model {percent(o["model"])}'
             + ('' if o['lo'] is None else f' · Wilson {o["lo"]*100:.0f}–{o["hi"]*100:.0f}%') + '</p>')
    q = r['qualifies']
    body += '<p><a href="/unders?list=1#frozen-unders">Today’s frozen unders-only list</a></p>'
    body += '<h2 id="frozen-unders">Today’s frozen unders-only list</h2>'
    snap = unders_list.display_snapshot(snapshots)
    if snap and snap['rows']:
        replay = snap.get('params', {}).get('rules', {}).get('replay_at')
        if replay:
            body += '<p>Historical cached pregame replay at ' + E(replay) + '; availability is not reverified.</p>'
        if snapshots[0] is not snap:
            body += '<p>Historical pregame freeze retained; latest readiness is empty. Availability is not reverified.</p>'
            body += '<p>' + E(snapshots[0].get('params', {}).get('rules', {}).get('empty_reason') or '') + '</p>'
        body += f'<p>PAPER · {E(today)} · v{snap["version"]} · captured prices; availability may change.</p>'
        body += tbl(['Player', 'Market', 'Under line', 'Venue', 'Lineup', 'Model %', 'Calibrated %', 'Market / break-even', 'Model − market', 'Gap trust · display only', 'Start (UTC)'],
                    [[E(str(x.get('player') or x.get('event_id'))), E(unders_list.market_key(x)),
                      E(str(x.get('line'))), E(x['venue_label']), E(x.get('lineup_status', 'unknown') + (' · ' + '; '.join(x['injury_flags']) if x.get('injury_flags') else '')), percent(x['hit_prob']), percent(x.get('cal_p')), percent(x.get('break_even') if x.get('break_even') is not None else x.get('market_implied')),
                      ('—' if x.get('gap') is None else f"{x['gap']*100:+.1f} pts" + (' · LARGE GAP' if x['gap'] >= .15 else '')),
                      trust_display(x), E(x['start_utc'])] for x in snap['rows']], num_cols=(2, 5, 6, 7, 8))
    else:
        body += ('<p>Markets qualify but no ranked pregame freeze yet.</p>' if r['qualifies'] else
                 '<p>No rows in today’s frozen unders list.</p>')
        reason = (snapshots[0]['params'].get('rules', {}).get('empty_reason') if snapshots else None)
        if reason:
            body += '<p>' + E(reason) + '</p>'
        readiness = snapshots[0]['params'].get('rules', {}).get('readiness_counts', {}) if snapshots else {}
        if readiness:
            import json
            body += '<p>Frozen readiness: ' + E(json.dumps(readiness, sort_keys=True)) + '</p>'
    body += '<p>Gap trust is display-only. Its probability uses the existing calibration; unvalidated large gaps are FADE. Missing no-vig is MILD, not agreement.</p>'
    body += '<p>Offline builds only. Dabble rows are frozen paper references using reference-partner payouts; joint probability and EV are estimates.</p>'
    body += '<h2>Unders-only list candidates</h2>' + ('<p>None yet: no market has enough forward evidence.</p>' if not q else _table(q, 'Market'))
    if not o['n']:
        body += '<p>No graded pregame unders. Collect snapshots and grade completed picks, then reload. Run python3 -m unders_list to freeze eligible rows; insufficient evidence produces an empty list.</p>'
    body += '<p>Model 80–89% is historically overconfident; large gaps are disagreements, not calibrated confidence. Calibrated % blends our Model % with the books’ no-vig price using weights learned walk-forward on graded nights (Wave27); it is the honest hit-rate estimate and the ranking key.</p>'
    try:
        from ui_top50 import diagnostic_section
        body += diagnostic_section('unders', 'nba', today)
    except Exception:
        pass
    body += '<h2>By Model % bucket</h2>' + _table(r['buckets'], 'Model %')
    body += '<h2>By market</h2>' + _table(r['markets'], 'Market')
    body += '<h2>By venue</h2>' + _table(r['venues'], 'Venue')
    body += '<h2>By game date (UTC)</h2>' + _table(r['dates'], 'Date')
    return a.page('Unders', body, 'unders')
