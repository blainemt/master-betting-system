"""/top50 page: per-sport Props 50 / All 100 lists (default) and the legacy combined Daily Top 50. PAPER."""
from engine import blowout
from datetime import datetime, timedelta, timezone
from html import escape as E
import daily_top50 as d
import top_lists as t
from urllib.parse import urlencode
from ui_home import tbl, probcell, percent, clock


def freeze_guidance(a, date, snap=None):
    """Explain stored exclusions and health without refreshing sources."""
    import os
    import sqlite3
    from pathlib import Path
    from scripts.freeze_status import report
    folder = Path(os.environ.get('MB_DATA_DIR', Path(a.DB).parent))
    try:
        status = report(date, folder, timeout=.05, master_path=a.DB,
                        snapshot_path=os.environ.get('MB_SNAPSHOT_DB', str(folder / 'snapshots.db')))
    except (OSError, sqlite3.Error, ValueError, TypeError):
        return '<p class=empty>Freeze health unavailable. Inspect <a href="/status">Status</a> before refreshing or rebuilding.</p>'
    params = (snap or {}).get('params') or {}
    excluded = params.get('excluded') or {}
    reason = (params.get('rules') or {}).get('empty_reason') or params.get('empty_reason')
    readiness = (params.get('rules') or {}).get('readiness_counts')
    if readiness:
        import json
        reason = (reason or '') + ' Readiness: ' + json.dumps(readiness, sort_keys=True)
    detail = (' '.join(str(x) for x in (reason,) if x) + ' ' +
              '; '.join(f'{k}: {v}' for k, v in excluded.items())).strip()
    wait = ' Wait for backoff to expire before running the command.' if status.get('backoff_active') else ''
    return ('<div class=empty>' + (E(detail) + '<br>' if detail else '') + E(status['reason'] + wait) +
            '<p>Next action (manual): <code>' + E(status['next_action']) +
            '</code></p><a href="/status?date=' + E(date) + '">Inspect freeze status →</a></div>')


def legacy_view(a, qs, flash=''):
    today = datetime.now(d.PT).date()
    date = qs.get('date', [today.isoformat()])[0]
    try: datetime.fromisoformat(date)
    except ValueError: date = today.isoformat()
    note = ''
    with a.db() as c:
        d.ensure(c)
        snaps = d.snapshots(c, date)
        if not snaps and date >= today.isoformat():
            data = d.build(c, date)
            if data['rows']:
                # First view of the day freezes v1 (append-only) so the list is graded as first published.
                d.freeze(c, data); snaps = d.snapshots(c, date)
            else:
                note = '<p class=empty>No eligible pregame-frozen picks for games that have not started.</p>'
        want = qs.get('v', [''])[0]
        snap = next((s for s in snaps if str(s['version']) == want), snaps[0] if snaps else None)
        grades = d.grades(c, snap['id']) if snap else {}
        score = d.scorecard(c)
        dates = [r[0] for r in c.execute('SELECT DISTINCT list_date FROM list_snapshots WHERE tag=? ORDER BY list_date DESC LIMIT 10', (d.TAG,))]
    chips = '<div class=filter-chips>' + ''.join(f'<a class="chip {"on" if x == date else ""}" href="/top50?list=legacy&date={x}">{lbl}</a>' for x, lbl in
            [(today.isoformat(), 'Today'), ((today + timedelta(days=1)).isoformat(), 'Tomorrow')] + [(x, x[5:]) for x in dates if x not in (today.isoformat(), (today + timedelta(days=1)).isoformat())]) + '</div>'
    body = flash + '<div class=hero><div><div class=eyebrow>' + E(d.TAG) + ' · ' + E(date) + '</div><h1>Daily Top 50</h1></div></div>' + tabs(date, 'legacy', 'nba', {})
    body += f'<div class="card warnbox"><span class="badge paper">PAPER</span> {E(d.PAPER)}. Sorted by our blended (calibrated) hit probability, most to least likely. One bet per player-market; at most 2 markets per player and 6 legs per game; Dabble = player props only; rows where the model strongly disagrees with the market are excluded.</div>' + chips
    rows = snap['rows'] if snap else []
    graded = [(r, grades.get(r.get('_snapshot_index', i))) for i, r in enumerate(rows) if grades.get(r.get('_snapshot_index', i)) in ('win', 'loss')]
    w = sum(g == 'win' for _, g in graded)
    kp = [('Legs', str(len(rows)), (f"v{snap['version']} frozen {clock(snap['created_at'])}" if snap else 'not frozen')),
          ('Model %', percent(sum(r['hit_prob'] for r in rows) / len(rows)) if rows else '—', 'frozen blended probability'),
          ('Expected hits', f"{sum(r['hit_prob'] for r in rows):.1f}" if rows else '—', f"of {len(rows)} if calibrated"),
          ('This list graded', f"{w}/{len(graded)}" if graded else '—', (f"expected {sum(r['hit_prob'] for r, _ in graded):.1f}" if graded else 'grades after finals')),
          ('Running hit rate', percent(score['hit_rate']), f"vs expected {percent(score['expected'])} · {score['graded']} graded legs (v1 lists)")]
    body += '<div class=kpis>' + ''.join(f'<div class=kpi><div class=kl>{E(l)}</div><div class=kv>{E(v)}</div><div class=ks>{E(s)}</div></div>' for l, v, s in kp) + '</div>'
    if len(snaps) > 1:
        body += '<div class=filter-chips><span class=muted>Versions</span>' + ''.join(f'<a class="chip {"on" if s is snap else ""}" href="/top50?list=legacy&date={E(date)}&v={s["version"]}">v{s["version"]} · {E(clock(s["created_at"]))} · {s["n"]}</a>' for s in snaps) + '<span class=muted>v1 is the graded list</span></div>'
    lgs = sorted({r['league'].upper() for r in rows})
    if rows:
        body += ('<section class=card><div class=sec><h2>List</h2><span class=muted>tap a column to sort</span></div>'
                 '<div class=filter-chips data-chipfilter=top50Tbl data-col=1><a class="chip on" data-value="" href=#>All</a>' + ''.join(f'<a class=chip data-value="{x}" href=#>{x}</a>' for x in lgs) + '</div>'
                 '<input class=search data-search-for=top50Tbl placeholder="Search player, team or market…" aria-label="Search list">')
        trs = []
        for i, r in enumerate(rows):
            res = grades.get(r.get('_snapshot_index', i))
            best = (E(r['best_book']) + ' ' + E(d.fmt_price(r['best_price']))) if r.get('best_book') else '—'
            if r.get('kalshi_alts'): best += '<div class=sub>Kalshi alts: ' + E(', '.join(f"{x['line']:+g} {d.fmt_price(x['price'])}" for x in r['kalshi_alts'])) + '</div>'
            side = r['selection'].title() + ('' if r['line'] is None else f" {r['line']:g}")
            trs.append([str(r['rank']), E(r['league'].upper()), f"<b>{E(r['who'])}</b><div class=sub>{E(r['game'])} · {E(r['start_pt'])}</div><div class=sub>{E(r['reason'])}</div>",
                        E(r['market_label']), E(side), E(r['venue_text']), best, probcell(r['hit_prob']), E(percent(r['market_prob'])),
                        f'<span class="{"pos" if r["edge"] > 0 else "neg"}">{r["edge"]*100:+.1f}</span>',
                        f'<span class="badge {"ok" if res == "win" else "bad" if res == "loss" else "muted"}">{E(res or "pending")}</span>', E(blowout.label(r))])
        body += tbl(['#', 'Sport', 'Player / team · game · reason', 'Market', 'Side', 'Venue', 'Best book price', 'Model %', 'No-vig', 'Edge (pts)', 'Result', 'Blowout risk'], trs, tid='top50Tbl', num_cols=(0, 7, 8, 9), hide_sm=(1, 5, 6, 8)) + '</section>'
        ex = (snap.get('params') or {}).get('excluded', {})
        body += '<details><summary>How this list was built</summary><p>' + E(f"Considered {(snap.get('params') or {}).get('considered', '—')} frozen legs. Excluded: " + ('; '.join(f'{k}: {v}' for k, v in sorted(ex.items(), key=lambda x: -x[1])) or 'none')) + '.</p><p>Edge = hit probability − no-vig market probability (unproven). Best book price = best captured price at the exact line and side when the pick was frozen. CLI: <code>python3 -m daily_top50 --date ' + E(date) + ' --format md</code> writes data/lists/top50_' + E(date) + '.md; <code>--grade</code> grades v1 lists from finals.</p></details>'
    body += note
    if not rows:
        body += freeze_guidance(a, date, snap)
    body += diagnostic_section('legacy', 'nba', date)
    if score['days']:
        body += '<section class=card><div class=sec><h2>Running scorecard</h2><span class="badge paper">PAPER</span></div>' + tbl(['Date', 'Legs', 'Graded', 'W-L-P', 'Hit rate', 'Expected'], [[E(x['date']), str(x['n']), str(x['graded']), f"{x['wins']}-{x['losses']}-{x['pushes']}", E(percent(x['hit_rate'])), E(percent(x['expected']))] for x in score['days']], num_cols=(1, 2, 4, 5)) + '</section>'
    return a.page('Top 50', body, 'top50')


CSS = ('<style>#topListTbl td{padding:4px 8px;height:auto;vertical-align:top}#topListTbl td:nth-child(2){white-space:normal;min-width:240px;max-width:340px}'
       '#topListTbl .why{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:330px;font-size:11px}'
       'details.ladder{display:inline-block;margin:2px 0 0;padding:0 6px;border:0;background:none;font-size:11px}details.ladder[open]{display:block}details.ladder summary{font-weight:500;color:var(--mu)}details.ladder td{height:22px;padding:2px 6px}'
       'ul.changes{margin:0;padding-left:18px;font-size:12px;columns:2}</style>')


LIST_NAMES = {'props50': 'Props 50', 'all100': 'All 100', 'alt50': 'Alt 50', 'legacy': 'Combined (legacy)'}



def diagnostic_section(kind, sport, date):
    """Render a saved uncertified list from disk. Official snapshots stay untouched."""
    try:
        import diagnostic_lists as dl
        data = dl.load_saved(kind, sport, date)
    except (OSError, ValueError, TypeError, ImportError):
        return ''
    if not data or not data.get('rows'):
        return ''
    label = E(data.get('uncertified_label') or data.get('banner') or 'UNCERTIFIED — diagnostic, not proven edge')
    rows = data['rows']
    trs = []
    for r in rows:
        side = r.get('selection') or ''
        if r.get('line') is not None:
            side = f"{side} {r['line']}".strip()
        who = r.get('who') or r.get('player') or r.get('event_id') or ''
        start = r.get('start_pt') or r.get('start_utc') or ''
        prob = r.get('hit_prob') if r.get('hit_prob') is not None else r.get('cal_p') or r.get('model_prob')
        trs.append([
            str(r.get('rank') or ''),
            f"<b>{E(str(who))}</b><div class=sub>{E(str(r.get('game') or ''))} · {E(str(start))}</div>",
            E(str(r.get('market_label') or r.get('market') or r.get('strike') or '')),
            E(str(side or r.get('strike') or '')),
            E(str(r.get('venue') or r.get('venue_label') or '')),
            E('' if prob is None else f'{prob:.1%}'),
            E(label),
        ])
    return (
        '<section class="card warnbox" id="diagnostic-list">'
        f'<h2>{label}</h2>'
        '<p>This board is a diagnostic view of current model output. It is not certified, '
        'not a proven edge, and is not the official frozen list. The probability registry was not used.</p>'
        f'<p class=muted>{E(data.get("tag") or "")} · {len(rows)} rows · generated {E(str(data.get("generated_at") or ""))}</p>'
        + tbl(['#', 'Player / team · game', 'Market', 'Side & line', 'Venue', 'Model %', 'Status'], trs,
              tid='diagnosticListTbl', num_cols=(0, 5))
        + '</section>'
    )


def link(**q): return '/top50?' + urlencode({k: v for k, v in q.items() if v not in (None, '')})


def tabs(date, kind, sport, counts):
    sp = '<div class=filter-chips role=tablist aria-label=Sport>' + ''.join(
        f'<a role=tab class="chip {"on" if kind != "legacy" and x == sport else ""}" href="{link(date=date, sport=x, list=kind if kind != "legacy" else "props50")}">{x.upper()}'
        + (f' · {counts[x]}' if counts.get(x) is not None else '') + '</a>' for x in t.SPORTS) + '</div>'
    ls = '<div class=filter-chips role=tablist aria-label=List>' + ''.join(
        f'<a role=tab class="chip {"on" if k == kind else ""}" href="{link(date=date, sport=sport, list=k)}">{E(n)}</a>' for k, n in LIST_NAMES.items()) + '</div>'
    return sp + ls


def gapcell(r):
    if r.get('gap') is None: return '<span class=muted>—</span>'
    g = f'<span class="{"pos" if r["gap"] > 0 else "neg"}">{r["gap"]*100:+.1f}</span>'
    if r.get('check'): g += f'<div><span class="badge warn" title="Gap this large is usually missing information (injury/news) or a stale line until tracking proves the bucket calibrated. {E(t.CHECK)}">⚠ check</span></div>'
    return g


def srccell(r):
    cls = {'model': 'badge test', 'market-implied': 'badge muted', 'market-derived': 'badge paper'}.get(r.get('prob_source'), 'badge')
    v = r.get('model_version') if r.get('pipeline_model_version', 0) != 0 or 'market_source' in r else None
    return f'<span class="{cls}" title="{E(r.get("prob_note") or "")}">{E(r.get("prob_source") or "?")}</span>' + (f'<div class=sub title="{E(v)}">{E(str(v).split(":")[0][:22])}</div>' if v else '')


def ladder_html(r):
    lad = [x for x in r.get('ladder') or [] if x.get('line') is not None]
    if not lad: return ''
    li = ''.join(f"<tr><td>{x['line']:g}</td><td>{E(t.venue_text(x))}</td><td>{E(percent(x.get('hit_prob')))}</td><td>{E(percent(x.get('break_even')))}</td><td>{'—' if x.get('gap') is None else format(x['gap']*100, '+.1f')}</td></tr>" for x in lad)
    return f'<details class=ladder><summary>Alt ladder · {len(lad)} strikes</summary><table class=tbl><thead><tr><th>Line</th><th>Price</th><th>Model %</th><th>Break-even</th><th>Gap</th></tr></thead><tbody>{li}</tbody></table></details>'


def changes_html(ch, prev_v):
    if ch is None: return ''
    n = len(ch['added']) + len(ch['dropped']) + len(ch['moved'])
    def nm(r): return E(f"{r['who']} {r['market_label']} {r['selection'].title()}" + ('' if r.get('line') is None else f" {r['line']:g}"))
    items = ([f'<li><span class="badge ok">new</span> {nm(r)} · {E(percent(r["hit_prob"]))}</li>' for r in ch['added'][:15]]
             + [f'<li><span class="badge bad">dropped</span> {nm(r)}</li>' for r in ch['dropped'][:15]]
             + [f'<li><span class="badge warn">moved</span> {nm(r)} · {E("; ".join(b))}</li>' for r, b in ch['moved'][:15]])
    return (f'<details {"open" if n else ""}><summary>What changed since v{prev_v} · {len(ch["added"])} new · {len(ch["dropped"])} dropped · {len(ch["moved"])} moved</summary>'
            + ('<ul class=changes>' + ''.join(items) + '</ul>' if items else '<p class=muted>No changes.</p>') + '</details>')


def view(a, qs, flash=''):
    kind = qs.get('list', ['props50'])[0]
    if kind == 'alt50': return alt50_view(a, qs, flash)
    if kind not in t.LISTS: return legacy_view(a, qs, flash)
    today = datetime.now(d.PT).date()
    date = qs.get('date', [today.isoformat()])[0]
    try: datetime.fromisoformat(date)
    except ValueError: date = today.isoformat()
    sport = qs.get('sport', [''])[0]
    sort = qs.get('sort', ['likely'])[0]
    mkt = qs.get('market', [''])[0]
    style = qs.get('style', [''])[0]
    with a.db() as c:
        d.ensure(c)
        counts = {s: (r[0] if r else None) for s in t.SPORTS for r in [c.execute('SELECT n FROM list_snapshots WHERE tag=? AND list_date=? ORDER BY version DESC LIMIT 1', (t.tag(kind, s), date)).fetchone()]}
        if sport not in t.SPORTS:
            sport = next((s for s in t.SPORTS if counts.get(s)), 'nba')
        tg = t.tag(kind, sport)
        snaps = d.snapshots(c, date, tg)
        if (not snaps or qs.get('refresh')) and date >= today.isoformat() and sport != 'mlb':
            data = t.build(c, date, sport, kind)
            if data['rows']:
                d.freeze(c, data); snaps = d.snapshots(c, date, tg)
                counts[sport] = snaps[0]['n']
        want = qs.get('v', [''])[0]
        snap = next((s for s in snaps if str(s['version']) == want), snaps[0] if snaps else None)
        prev = next((s for s in snaps if snap and s['version'] == snap['version'] - 1), None)
        grades = d.grades(c, snap['id']) if snap else {}
        score = d.scorecard(c, tg)
        cal = t.gap_calibration(c)
    title = f"{sport.upper()} {LIST_NAMES[kind]}"
    body = CSS + flash + f'<div class=hero><div><div class=eyebrow>{E(tg)} · {E(date)}</div><h1>{E(title)}</h1></div></div>' + tabs(date, kind, sport, counts)
    what = ('Dabble player props only (Dabble = props).' if kind == 'props50' else
            'Player props plus moneylines, spreads, totals and alt spreads/totals, priced at Kalshi where Kalshi lists the strike, else the median captured sportsbook price. Team totals: not captured by any feed yet.')
    body += (f'<div class="card warnbox"><span class="badge paper">PAPER</span> {E(d.PAPER)}. {E(what)} Default order: most to least likely; one entry per player-market / game-market-side '
             f'(most likely strike shown, alt ladder underneath). <b>Gap</b> = hit probability − break-even at the actual price. Rows with gap ≥ {t.BIG_GAP:.0%} carry <span class="badge warn">⚠ check</span> = “{E(t.CHECK)}” until that gap bucket proves calibrated in tracking. '
             '<b>Probability = our model only</b> (projection distribution for props, our game model for game lines; version shown under the source). '
             '<b>Market no-vig</b> is a comparison column only. Markets we have no model for are listed separately below, unranked.</div>')
    rows = snap['rows'] if snap else []
    for i, r in enumerate(rows): r['_i'] = r.get('_snapshot_index', i)
    rows = t.apply_proven(rows, cal)
    markets = sorted({r['market_label'] for r in rows})
    stys = sorted({s for r in rows for s in r.get('styles', [])})
    import dabble_payouts as dp
    chips = dp.chip_styles()
    stys = sorted(set(stys) - set(chips)) + [k for k in chips if k in stys or kind == 'props50']
    if 'Model 95%+' not in stys: stys = ['Model 95%+'] + stys
    if style in chips:
        # A Dabble entry-size style re-prices standard Dabble legs at that leg count's break-even.
        n_, m_, be_ = chips[style]
        rows = [dict(r, break_even=be_, gap=r['hit_prob'] - be_, break_even_source=dp.label(n_, m_) + ' per-leg break-even') if r.get('venue') == 'Dabble' and r.get('break_even') is not None else r for r in rows]
        shown = [r for r in rows if r.get('venue') == 'Dabble' and r.get('break_even') is not None and (not mkt or r['market_label'] == mkt)]
    else:
        shown = [r for r in rows if (not mkt or r['market_label'] == mkt) and (not style or style in r.get('styles', []))]
    shown = t.sort_rows(shown, sort)
    base = dict(date=date, sport=sport, list=kind, v=want, sort=sort, market=mkt, style=style)
    def ch(**k): return link(**dict(base, **k))
    graded = [(r, grades.get(r['_i'])) for r in rows if grades.get(r['_i']) in ('win', 'loss')]
    w = sum(g == 'win' for _, g in graded)
    srcs = {}
    for r in rows: srcs[r['prob_source']] = srcs.get(r['prob_source'], 0) + 1
    kp = [('Entries', str(len(rows)), (f"v{snap['version']} frozen {clock(snap['created_at'])}" if snap else 'not frozen')),
          ('Model %', percent(sum(r['hit_prob'] for r in rows) / len(rows)) if rows else '—', ' · '.join(f'{v} {k}' for k, v in srcs.items()) or '—'),
          ('Model 95%+', str(sum(1 for r in rows if r.get('prob_source') == 'model' and r['hit_prob'] >= .95)) if rows else '—', 'our model rates ≥95%'),
          ('Beat break-even', str(sum(1 for r in rows if (r.get('gap') or 0) > 0)) if rows else '—', f"{sum(1 for r in rows if r.get('check'))} flagged ‘check’"),
          ('This list graded', f"{w}/{len(graded)}" if graded else '—', (f"expected {sum(r['hit_prob'] for r, _ in graded):.1f}" if graded else 'grades after finals')),
          ('Running hit rate', percent(score['hit_rate']), f"vs expected {percent(score['expected'])} · {score['graded']} graded (v1 lists)")]
    body += '<div class=kpis>' + ''.join(f'<div class=kpi><div class=kl>{E(l)}</div><div class=kv>{E(v)}</div><div class=ks>{E(s)}</div></div>' for l, v, s in kp) + '</div>'
    if len(snaps) > 1:
        body += '<div class=filter-chips><span class=muted>Versions</span>' + ''.join(f'<a class="chip {"on" if s is snap else ""}" href="{ch(v=s["version"])}">v{s["version"]} · {E(clock(s["created_at"]))} · {s["n"]}</a>' for s in snaps[:8]) + '<span class=muted>v1 is the graded list</span></div>'
    if snap and date >= today.isoformat(): body += f'<p class=muted><a href="{ch(refresh=1, v="")}">Rebuild from the latest pregame freezes</a> (adds a version only if the list changed).</p>'
    if prev: body += changes_html(t.changes(prev['rows'], snap['rows']), prev['version'])
    if rows:
        body += ('<section class=card><div class=sec><h2>List</h2><span class=muted>' + E(f'{len(shown)} of {len(rows)}') + '</span></div>'
                 '<div class=filter-chips><span class=muted>Sort</span>' + ''.join(f'<a class="chip {"on" if sort == k else ""}" href="{ch(sort=k)}">{n}</a>' for k, n in (('likely', 'Most likely'), ('gap', 'Biggest gap'))) + '</div>'
                 '<div class=filter-chips><span class=muted>Market</span>' + f'<a class="chip {"on" if not mkt else ""}" href="{ch(market="")}">All</a>' + ''.join(f'<a class="chip {"on" if mkt == m else ""}" href="{ch(market=m)}">{E(m)}</a>' for m in markets) + '</div>'
                 '<div class=filter-chips><span class=muted>Ticket style</span>' + f'<a class="chip {"on" if not style else ""}" href="{ch(style="")}">All</a>' + ''.join(f'<a class="chip {"on" if style == x else ""}" href="{ch(style=x)}">{E(x)}</a>' for x in stys) + '</div>'
                 '<input class=search data-search-for=topListTbl placeholder="Search player, team or market…" aria-label="Search list">')
        trs = []
        for r in shown:
            res = grades.get(r['_i'])
            side = E(t.side_text(r)) + (' <span class="badge muted">alt</span>' if r.get('alt') else '')
            ref = ''
            if r.get('best_book') and r['venue'] != 'Sportsbook': ref = f"<div class=sub>best book {E(r['best_book'])} {E(d.fmt_price(r['best_price']))}</div>"
            trs.append([str(r['rank']), f"<b>{E(r['who'])}</b> <span class=sub>{E(r['game'])} · {E(r['start_pt'])}</span><div class=\"sub why\" title=\"{E(r['reason'])}\">{E(r['reason'])}</div>{ladder_html(r)}",
                        f"<span class=sub>{E(r['market_label'])}</span><div>{side}</div>", f"{E(t.venue_text(r))}{ref}", probcell(r['hit_prob']), srccell(r),
                        f"<span title=\"{E(r.get('break_even_source') or '')}\">{E(percent(r.get('break_even')))}</span>", gapcell(r),
                        '—' if r.get('market_prob') is None else f'<span title="{E(r.get("market_source") or "")}">{E(percent(r["market_prob"]))}</span><div class=sub>model {r["edge"]*100:+.1f}</div>',
                        f'<span class="badge {"ok" if res == "win" else "bad" if res == "loss" else "muted"}">{E(res or "pending")}</span>', E(blowout.label(r))])
        body += tbl(['#', 'Player / team · game · reason', 'Market · side', 'Venue / price', 'Model %', 'Source', 'Break-even', 'Gap (pts)', 'Market no-vig', 'Result', 'Blowout risk'], trs,
                    tid='topListTbl', num_cols=(0, 4, 6, 7, 8), hide_sm=(5, 8)) + '</section>'
        ex = (snap.get('params') or {}).get('excluded', {})
        body += ('<details><summary>How this list was built</summary><p>' + E(f"Considered {(snap.get('params') or {}).get('considered', '—')} pregame-frozen legs. Excluded: " + ('; '.join(f'{k}: {v}' for k, v in sorted(ex.items(), key=lambda x: -x[1])) or 'none')) + '.</p>'
                 f'<p>Break-even: Kalshi = ask + taker fee; Dabble = {t.DABBLE_REF[0]}-pick {E(t.DABBLE_REF[1].replace("_", "-"))} per-leg break-even from the payout table (* = Dabble price not captured, standard payout assumed); sportsbook = median captured price at that line. '
                 'Gap buckets: ' + E('; '.join(f"{b['bucket']}: n={b['n']}, hit {percent(b['hit_rate'])} vs break-even {percent(b['break_even'])}{' · proven' if b['proven'] else ' · unproven'}" for b in cal)) + '.</p>'
                 f'<p>CLI: <code>python3 -m daily_top50 --sport {E(sport)} --list {E(kind)} --date {E(date)}</code> writes data/lists/{E(kind)}_{E(sport)}_{E(date)}.md; <code>--grade</code> grades every v1 list from finals.</p></details>')
    mo = ((snap.get('params') or {}).get('market_only') or []) if snap else []
    if mo:
        mtr = [[f"<b>{E(r['who'])}</b> <span class=sub>{E(r['game'])} · {E(r['start_pt'])}</span>", f"<span class=sub>{E(r['market_label'])}</span><div>{E(t.side_text(r))}</div>",
                f"{E(t.venue_text(r))}", E(percent(r.get('break_even'))), '—' if r.get('market_prob') is None else E(percent(r['market_prob'])) + f"<div class=sub>{E(r.get('market_source') or '')}</div>", E(r.get('reason') or '')]
               for r in mo if (not mkt or r['market_label'] == mkt)]
        body += (f'<details class=card><summary>Market-only, no model of ours · {len(mtr)} market-sides · not ranked by probability</summary>'
                 '<p class=muted>Shown for reference: these are market numbers, not our confidence. Sorted by start time.</p>'
                 + tbl(['Player / team · game', 'Market · side', 'Venue / price', 'Break-even', 'Market prob', 'Why no model'], mtr[:300], tid='marketOnlyTbl', num_cols=(3, 4)) + '</details>')
    if not shown and rows:
        body += '<p class=empty>No rows match these market/style filters. Dabble styles require a captured Dabble line and supported payout. Clear filters to inspect the full frozen board.</p>'
    if not rows and sport != 'mlb':
        body += '<p class=muted>Rows require pregame freezes, supported model probabilities and eligible quotes; Props 50 additionally requires Dabble coverage. Missing inputs and failed gates are never padded.</p>' + freeze_guidance(a, date, snap)
    if not rows and sport == 'mlb':
        body += '<p class=empty>MLB lists start next season (no MLB feeds or models yet).</p>'
    elif not rows:
        body += '<p class=empty>No eligible pregame-frozen legs for games that have not started. Legs freeze at T-6h, T-2h and T-60m before each game.</p>'
    body += diagnostic_section(kind, sport, date)
    if score['days']:
        body += '<section class=card><div class=sec><h2>Running scorecard</h2><span class="badge paper">PAPER</span></div>' + tbl(['Date', 'Entries', 'Graded', 'W-L-P', 'Hit rate', 'Expected'], [[E(x['date']), str(x['n']), str(x['graded']), f"{x['wins']}-{x['losses']}-{x['pushes']}", E(percent(x['hit_rate'])), E(percent(x['expected']))] for x in score['days']], num_cols=(1, 2, 4, 5)) + '</section>'
    return a.page('Top lists', body, 'top50')


def alt50_view(a, qs, flash=''):
    import alt50
    import json
    date = qs.get('date', [datetime.now(d.PT).date().isoformat()])[0]
    try: datetime.fromisoformat(date)
    except ValueError: date = datetime.now(d.PT).date().isoformat()
    sport = qs.get('sport', ['all'])[0]
    if sport not in (*alt50.SPORTS, 'all'): sport = 'all'
    with a.db() as c:
        snaps = d.snapshots(c, date, alt50.tag(sport))
    snap = snaps[0] if snaps else None
    rows = snap['rows'] if snap else []
    params = snap['params'] if snap else {}
    body = flash + '<h1>Alt 50</h1>' + tabs(date, 'alt50', sport, {})
    body += '<a class=chip href="' + link(date=date, sport='all', list='alt50') + '">ALL</a>'
    body += '<p>As of ' + E(params.get('as_of') or 'unavailable') + '</p>'
    body += '<p>Verification: ' + E(json.dumps(params.get('verification') or {})) + '</p>'
    if (params.get('rules') or {}).get('price_check'):
        body += '<p>' + E(params['rules']['price_check']) + '</p>'
    body += '<p>Calibrated rows first, then UNCALIBRATED rows. Model % includes chance of playing. Prices verified at snapshot time. High blowout risk legs are excluded from parlays.</p>'
    from engine import parlay_rules
    selected = set(qs.get('leg', []))
    body += '<form method=get action=/top50>'
    for key, value in dict(list='alt50', date=date, sport=sport).items():
        body += f'<input type=hidden name="{key}" value="{E(value)}">'
    trs = []
    for i, r in enumerate(rows):
        ok, reasons = parlay_rules.admit(r)
        if not blowout.eligible(r):
            ok = False
            reasons.append('High blowout risk: excluded from parlays')
        disabled = '' if ok else ' disabled title="' + E('; '.join(reasons)) + '"'
        checked = ' checked' if str(i) in selected else ''
        pick = f'<input{disabled} type=checkbox class=alt-leg name=leg value="{i}"{checked} aria-label="Select rank {r["rank"]}">'
        trs.append([pick, str(r['rank']), E(r['league'].upper()), E(r['who']), E(r['strike']), E(r['game']), E(r['start_pt']),
                    E(f"{r['hit_prob']:.1%}"), E(f"{r['yes_ask']:g}"), E(f"{r['implied']:.1%}"), E(f"{r['gap']:+.1%}"), E(', '.join(r['flags'])), E(r['kalshi_ticker']), E(blowout.label(r))])
    body += tbl(['Select', '#', 'Sport', 'Player / market', 'Strike', 'Game', 'Start PT', 'Model %', 'Kalshi YES ask (¢)', 'Implied %', 'Gap', 'Flags', 'Kalshi ticker', 'Blowout risk'], trs, tid='alt50Tbl')
    body += '<button type=submit>Calculate parlay</button></form>'
    message = 'Select eligible legs to calculate a parlay.'
    if selected:
        try:
            if not selected <= {str(i) for i in range(len(rows))}:
                raise ValueError('Selection is unavailable in this frozen list. Select legs again.')
            result = alt50.parlay([r for i, r in enumerate(rows) if str(i) in selected])
            message = (f"Combined Model %: {result['model']:.2%} · Estimated combo quote: "
                       f"{result['est_quote']*100:.2f}¢ · Estimated payout per $1 including fee: ${result['est_payout']:.2f}")
        except ValueError as ex:
            message = 'Parlay excluded: ' + str(ex)
    body += '<p id=alt-parlay>' + E(message) + '</p><p>' + E(alt50.NOTE) + '</p>'
    if not rows:
        body += freeze_guidance(a, date, snap)
    if not snap:
        body += '<p class=empty>No frozen Alt 50 for ' + E(date) + '. A list has not been published for this date; no earlier list is substituted.</p>'
    elif not rows:
        body += '<p class=empty>The frozen Alt 50 for ' + E(date) + ' contains no eligible rows.</p>'
    body += diagnostic_section('alt50', sport, date)
    return a.page('Alt 50', body, 'top50')
