"""Home dashboard: read-only view over frozen pregame picks, paper angles and captured evidence.

Cheap by design: SQL + JSON only. Never calls the candidate/ticket pipeline. Every number shown comes
from a stored column or file; missing values render as an em dash.
"""
import json
import os
import sqlite3
import time
from pathlib import Path
from datetime import datetime, timedelta, timezone
from html import escape as E
from zoneinfo import ZoneInfo
import picks_view as pv
from ui_read_data import read_db

PT = ZoneInfo('America/Los_Angeles')
_cache = {}
LG = {'nfl': 'NFL', 'nba': 'NBA', 'nhl': 'NHL', 'mlb': 'MLB'}


def percent(v, digits=1):
    return '—' if v is None else f'{v*100:.{digits}f}%'


def signed(v):
    return '—' if v is None else f'{v*100:+.1f}%'


def interval(v):
    return '—' if not v else f'{v[0]*100:.1f}% to {v[1]*100:.1f}%'


def num(v, fmt='{:,}'):
    return '—' if v is None else fmt.format(v)


def clock(iso):
    if not iso: return '—'
    try: d = datetime.fromisoformat(iso.replace('Z', '+00:00')).astimezone(PT)
    except (ValueError, TypeError): return '—'
    return d.strftime('%-I:%M %p PT')


def stamp(iso):
    if not iso: return '—'
    try: d = datetime.fromisoformat(iso.replace('Z', '+00:00')).astimezone(PT)
    except (ValueError, TypeError): return '—'
    return d.strftime('%a %-I:%M %p PT')


def price(p):
    if p is None: return '—'
    try: p = float(p)
    except (TypeError, ValueError): return '—'
    if abs(p) < 100: return '—'  # not an American price (e.g. Kalshi cents)
    return f'{p:+.0f}'


def line_txt(v):
    return '' if v is None else f'{v:g}'


def tbl(heads, rows, cls='tbl sortable', tid=None, num_cols=(), hide_sm=()):
    """heads: list of names; rows: list of lists of (already escaped) html cells."""
    k = lambda i: ' class="' + ' '.join(x for x in ('n' if i in num_cols else '', 'hide-sm' if i in hide_sm else '') if x) + '"' if (i in num_cols or i in hide_sm) else ''
    h = ''.join(f'<th{k(i)}>{E(x)}</th>' for i, x in enumerate(heads))
    b = ''.join('<tr>' + ''.join(f'<td{k(i)}>{c}</td>' for i, c in enumerate(r)) + '</tr>' for r in rows)
    return f'<div class=tw><table class="{cls}"{f" id={tid}" if tid else ""}><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def probcell(p):
    if p is None: return '—'
    w = max(0, min(100, p * 100))
    return f'{p*100:.1f}%<span class=prob-bar><i style="width:{w:.0f}%"></i></span>'


def leg_label(r, games):
    m = r.get('market') or ''
    sel = str(r.get('selection') or '')
    if r.get('player'):
        return f"<b>{E(r['player'])}</b> <span class=muted>{E(pv.market_name(m))}</span> {E(sel.title())} {E(line_txt(r.get('line')))}"
    g = games.get(r.get('event_id'))
    side = (g['home'] if sel == 'home' else g['away'] if sel == 'away' else sel.title()) if g else sel.title()
    return f"<b>{E(str(side))}</b> <span class=muted>{E(pv.market_name(m))}</span> {E(line_txt(r.get('line')))}"


def boards_card(a, date, now):
    """Stored board metadata only; never refreshes or builds picks."""
    from scripts.freeze_status import report
    folder = Path(os.environ.get('MB_DATA_DIR', Path(a.DB).parent))
    snapshot = Path(os.environ.get('MB_SNAPSHOT_DB', folder / 'snapshots.db'))
    try:
        status = report(date, folder, now, timeout=.05, master_path=a.DB, snapshot_path=snapshot)
    except (OSError, sqlite3.Error, ValueError, TypeError):
        status = {'lists': [], 'reason': 'Stored freeze status unavailable.',
                  'next_action': 'Open /status to inspect stored freeze health.'}
    lists = {r['tag']: r for r in status['lists']}
    def count(tag):
        r = lists.get(tag)
        return f"{r['n']:,} · v{r['version']}" if r else '0 · not frozen today'
    reason = 'No unders frozen today.'
    try:
        with read_db(a.DB) as c:
            row = c.execute("SELECT params_json FROM list_snapshots WHERE tag='list:unders' AND list_date=? ORDER BY version DESC LIMIT 1", (date,)).fetchone()
        params = json.loads(row[0] or '{}') if row else {}
        reason = params.get('rules', {}).get('empty_reason') or params.get('empty_reason') or reason
        counters = params.get('rules', {}).get('readiness_counts') or params.get('readiness')
        if counters:
            reason += ' Frozen readiness: ' + json.dumps(counters, sort_keys=True)
    except (OSError, sqlite3.Error, ValueError, TypeError, AttributeError):
        pass
    age = status.get('ladder_age_seconds')
    stale = age is None or age > 300 or status.get('backoff_active', False)
    health = 'Backoff active' if status.get('backoff_active') else 'Ladders unavailable' if age is None else f'Ladders {max(0, int(age))}s old'
    rows = [('Alt50', '/top50?list=alt50', count('list:alt50:all')),
            ('Top100 NBA', '/top50?list=all100&sport=nba', count('list:top100_all:nba')),
            ('Top100 NHL', '/top50?list=all100&sport=nhl', count('list:top100_all:nhl')),
            ('Unders', '/unders', count('list:unders'))]
    body = ('<section class=card><div class=sec><h2>Today’s boards</h2><span class="badge paper">PAPER</span>'
            f'<a class="chip {"warn" if stale else "ok"}" href="/status">Health · {E(health)}</a></div>')
    body += '<div class="kpis tight">' + ''.join(
        f'<div class=kpi><a href="{E(url)}">{name}</a><div class=kv>{E(value)}</div></div>'
        for name, url, value in rows) + '</div>'
    if not lists.get('list:unders', {}).get('n'):
        body += '<p class=muted>Unders: ' + E(reason) + '</p>'
    # Show saved board-specific exclusions; global capture health is not a cause.
    try:
        with read_db(a.DB) as c:
            for sport in ('nfl', 'nhl'):
                row = c.execute("SELECT n,params_json FROM list_snapshots WHERE tag=? AND list_date=? ORDER BY version DESC LIMIT 1", ('list:alt50:' + sport, date)).fetchone()
                if row and not row[0]:
                    params = json.loads(row[1] or '{}')
                    evidence = {key: params[key] for key in ('rules', 'excluded', 'verification') if key in params}
                    body += '<p class=muted>' + sport.upper() + ' Alt50 frozen evidence: ' + E(json.dumps(evidence, sort_keys=True) if evidence else 'Exclusion counters unavailable in saved freeze.') + '</p>'
    except (OSError, sqlite3.Error, ValueError, TypeError):
        pass
    missing = any(not lists.get(tag, {}).get('n') for tag in ('list:alt50:all', 'list:top100_all:nba', 'list:top100_all:nhl', 'list:unders'))
    if stale or missing:
        body += ('<p><b>Freeze attention needed.</b> ' + E(status['reason']) + '</p>' +
                 ('<p>Wait for backoff to expire before running this command.</p>' if status.get('backoff_active') else '') +
                 '<p>Next action (manual): <code>' + E(status['next_action']) + '</code></p>'
                 '<a class=btn href="/status">Inspect freeze status →</a>')
    return body + '</section>'


def render(a, flash=''):
    now = datetime.now(timezone.utc)
    today = now.astimezone(a.PT).replace(hour=0, minute=0, second=0, microsecond=0)
    lo, hi, tomorrow = (d.astimezone(timezone.utc).isoformat() for d in (today, today + timedelta(days=1), today + timedelta(days=2)))
    root = Path(os.environ.get('MB_DATA_DIR', Path(__file__).parent / 'data')) / 'iteration'
    key = (str(a.DB), str(root), os.environ.get('MB_SNAPSHOT_DB'), today.date())
    # Render again so saved picks cannot remain eligible across tip via HTML cache.
    # The default 0.15 s VM budget is shared by every query below; the slate query
    # alone takes ~0.6 s on the live DB, so it was interrupted and "Games today" read 0.
    with read_db(a.DB, budget=2.5) as c:
        c.row_factory = sqlite3.Row
        def query(sql, args=()):
            try: return [dict(r) for r in c.execute(sql, args)]
            except sqlite3.OperationalError: return []
        games = query('''WITH counts AS (SELECT event_id,count(*) frozen FROM pick_log WHERE ranking_source='scheduled_pregame' AND start_utc>shown_at AND start_utc>=? AND start_utc<? GROUP BY event_id)
            SELECT e.*,coalesce(counts.frozen,0) frozen FROM events e LEFT JOIN counts USING(event_id) WHERE e.start_utc>=? AND e.start_utc<? ORDER BY e.start_utc''', (lo, hi, lo, hi))
        later = query('SELECT event_id,home,away,league,start_utc FROM events WHERE start_utc>=? AND start_utc<?', (hi, tomorrow))
        picks = query('''WITH ranked AS (SELECT id,event_id,player,market,selection,line,league,venue,venue_price,blended_prob,model_prob,fair_prob,rel_edge,abs_edge,confidence,shown_at,start_utc,
              row_number() OVER (PARTITION BY event_id,player,market,selection,line ORDER BY shown_at DESC,id DESC) rn
            FROM pick_log p WHERE ranking_source='scheduled_pregame' AND start_utc>shown_at AND start_utc>? AND start_utc>=? AND start_utc<?)
            SELECT * FROM ranked WHERE rn=1''', (now.isoformat(), lo, tomorrow))
        news = query('SELECT * FROM news_log WHERE first_seen>=? ORDER BY first_seen DESC,id DESC LIMIT 15', ((now - timedelta(hours=24)).isoformat(),))
        moves = query('''WITH distinct_quotes AS (
          SELECT q.id,q.event_id,q.book,q.market,q.player,q.selection,q.line,q.price,q.fetched_at, row_number() OVER (PARTITION BY q.event_id,book,market,player,selection,line,price ORDER BY fetched_at DESC,q.id DESC) same
          FROM quotes q JOIN events e ON e.event_id=q.event_id WHERE e.start_utc>=? AND e.start_utc<? AND fetched_at>=?),
          ranked AS (SELECT *, row_number() OVER (PARTITION BY event_id,book,market,player,selection ORDER BY fetched_at DESC,id DESC) rn FROM distinct_quotes WHERE same=1)
          SELECT n.*, o.line old_line,o.price old_price FROM ranked n JOIN ranked o ON n.event_id=o.event_id AND n.book=o.book AND n.market=o.market AND ifnull(n.player,'')=ifnull(o.player,'') AND n.selection=o.selection AND o.rn=2
          WHERE n.rn=1 ORDER BY n.fetched_at DESC LIMIT 15''', (lo, hi, (now - timedelta(hours=24)).isoformat()))
        from paper_leads import ANGLES
        from models.pick_tracking import paper_review
        angles = []
        paper_rows = query("SELECT id,event_id,player,market,selection,leg_key,venue,shown_at,graded_at,result,line_clv,prob_clv,profit,flags FROM pick_log WHERE flags LIKE '%paper:%'")
        for angle in (*ANGLES, 'news_lag'):
            rows = [r for r in paper_rows if 'paper:' + angle in str(r.get('flags'))]
            if angle == 'news_lag' and not rows: continue
            try: angles.append((angle, len(rows), paper_review(rows)))
            except Exception: angles.append((angle, len(rows), None))
    gmap = {g['event_id']: g for g in games + later}
    counts = {lg: sum(g['league'] == lg for g in games) for lg in a.LEAGUES}
    upcoming = [g for g in games if g['start_utc'] > now.isoformat()]
    live = sum(g.get('state') == 'in' for g in games)
    frozen_total = sum(g['frozen'] for g in games)

    import ui_product
    body = ui_product.dashboard_block(a)
    body += (f'<div class=hero><div><div class=eyebrow>{E(today.strftime("%A, %B %-d"))} · Pacific time</div><h1>Tonight’s slate</h1></div>'
            f'<div class=hero-actions><a class="btn primary" href="/picks">Open picks</a><a class=btn href="/top50">Top 50</a><a class=btn href="/picks?tickets=1&book=Dabble&mode=hedge&size=12">Build tickets</a></div></div>')
    body += '<nav class="hero-actions" aria-label="Home quick links"><a class=btn href="/placeable">Placeable snapshot</a><a class=btn href="/hc">High-confidence paper scan</a><a class=btn href="/bankroll">PAPER Bankroll</a><a class=btn href="/top50?list=alt50">Alt50</a><a class=btn href="/status">Status</a></nav>'
    kpis = [('Games today', str(len(games)), ' · '.join(f'{LG.get(lg, lg.upper())} {n}' for lg, n in counts.items() if n) or 'none scheduled'),
            ('Live now', str(live), f'{len(games) - len(upcoming) - live} final/started' if games else '—'),
            ('Next start', clock(upcoming[0]['start_utc']) if upcoming else '—', (f"{upcoming[0]['away']} @ {upcoming[0]['home']}" if upcoming else 'no more games today')),
            ('Pregame picks saved', f'{frozen_total:,}', 'frozen before start (T-6h/-2h/-60m)')]
    body += '<div class=kpis>' + ''.join(f'<div class=kpi><div class=kl>{E(l)}</div><div class=kv>{E(v)}</div><div class=ks>{E(s)}</div></div>' for l, v, s in kpis) + '</div>'

    from ui_status import confident_picks_card
    body += confident_picks_card(a, today.date().isoformat())
    body += boards_card(a, today.date().isoformat(), now)

    # Slate
    chips = '<div class=filter-chips data-chipfilter=slateTbl data-col=1><a class="chip on" data-value="" href=#>All</a>' + ''.join(f'<a class=chip data-value="{LG[lg]}" href=#>{LG[lg]} <span class=muted>{n}</span></a>' for lg, n in counts.items() if n and lg in LG) + '</div>'
    def state(g):
        if g.get('state') == 'in': return f'<span class="badge bad">LIVE</span> {E(g.get("status") or "")}'
        if g.get('completed'): return f'<span class="badge muted">FINAL</span> {E(str(g.get("away_score") or ""))}–{E(str(g.get("home_score") or ""))}'
        return '<span class="badge muted">PRE</span>'
    srows = [[E(clock(g['start_utc'])), E(LG.get(g['league'], g['league'].upper())), f"{E(g['away'])} <span class=muted>@</span> {E(g['home'])}<div class='sub show-sm'>{E(LG.get(g['league'], ''))}</div>", state(g),
              f'<a href="/picks?league={E(g["league"])}">{g["frozen"]:,}</a>' if g['frozen'] else '0', f'<a href="/props/{E(str(g["event_id"]))}">Props →</a>'] for g in games]
    body += ('<section class=card><div class=sec><h2>Slate</h2><span class=muted>' + str(len(games)) + ' games</span><a href=/games>All game lines →</a></div>' + chips
             + (tbl(['Time', 'Sport', 'Matchup', 'State', 'Picks saved', ''], srows, tid='slateTbl', num_cols=(4,), hide_sm=(1, 5)) if games else '<p class=empty>No stored games today. Check <a href="/status">Status</a> for capture health; an empty slate can mean no scheduled games or missing discovery.</p>') + '</section>')

    # Two rankings from frozen pregame picks; require both model and market probability (matches /picks default).
    prob = lambda r: r.get('model_prob')
    supported = [p for p in picks if p.get('model_prob') is not None and p.get('fair_prob') is not None and prob(p) is not None]
    likely = sorted(supported, key=prob, reverse=True)[:8]
    best = sorted([p for p in supported if p.get('rel_edge') is not None], key=lambda p: p['rel_edge'], reverse=True)[:8]
    both = {pv.identity(p) for p in likely} & {pv.identity(p) for p in best}
    body += '<div class="two rank2">'
    for title, rows, sub in [('Most likely to hit', likely, 'sorted by OUR model probability'), ('Best value', best, 'sorted by relative model edge (unproven)')]:
        body += f'<section class=card><div class=sec><h2>{title}</h2><span class="badge paper">PAPER</span><a href=/picks>See all →</a></div><p class=muted>{E(sub)} · {len(supported):,} model-backed pregame picks today/tomorrow</p>'
        if rows:
            body += tbl(['Leg', 'Price', 'Model %', 'No-vig', 'Rel. edge'], [[leg_label(p, gmap) + (' <span class="badge ok">both</span>' if pv.identity(p) in both else '') + f"<div class=sub>{E(LG.get(p['league'], str(p['league']).upper()))} · {E(p.get('venue') or '—')} · {E(stamp(p['start_utc']))} · saved {E(clock(p['shown_at']))}</div>", E(price(p.get('venue_price'))), probcell(prob(p)), E(percent(p['fair_prob'])),
                         f'<span class="{"pos" if (p.get("rel_edge") or 0) > 0 else "neg"}">{E(signed(p.get("rel_edge")))}</span>'] for p in rows], num_cols=(1, 2, 3, 4), hide_sm=(3,))
        else:
            body += ('<p class=empty>' + ('No pregame picks saved yet for today/tomorrow; scheduled freezes run at T-6h/-2h/-60m before start.' if not picks else 'Stored pregame picks lack the model probability or market benchmark required by this ranking.') + ' Started games are excluded. Inspect <a href="/status">Status</a> and the board guidance above for the next action.</p>')
        body += '</section>'
    body += '</div>'

    # Paper angles
    arows = []
    for angle, entries, r in angles:
        if r is None:
            arows.append([f'<code>{E(angle)}</code><div class=sub>{entries:,} entries</div>', '—', '—', '—', '<span class="badge warn">unavailable</span>']); continue
        badge = '<span class="badge ok">GO</span>' if r['go'] else '<span class="badge bad">STOP</span>' if str(r['status']).startswith('stop') else '<span class="badge paper">COLLECTING</span>'
        w = min(100, r['n'] / 2)
        arows.append([f'<code>{E(angle)}</code><div class=sub>{entries:,} entries · {r["clv_n"]} with CLV</div>', f'{r["n"]} / 200<span class=prob-bar><i style="width:{w:.0f}%"></i></span>',
                      E(percent(r['clv_win_rate'])) + f'<div class=sub>CI {E(interval(r["clv_ci95"]))}</div>', E(interval(r['roi_ci95'])), badge + f'<div class=sub>{E(r["status"])}</div>'])
    body += ('<div class=two><section class=card><div class=sec><h2>Paper angles</h2><span class="badge paper">PAPER</span></div>'
             '<p class=muted>Go rule (pre-registered): n ≥ 200 settled, CLV win-rate 95% CI above 50%, ROI 95% CI lower bound above 0. No automatic promotion.</p>'
             + tbl(['Angle', 'Settled', 'CLV win', 'ROI 95% CI', 'Status'], arows, num_cols=(1, 2, 3)) + '</section>')

    from ui_evidence import early_season_card
    body += early_season_card()

    # Scorecard
    try: score = json.loads((root / 'pick_scorecard.json').read_text())
    except (OSError, ValueError): score = {}
    o = score.get('overall', {})
    mdl, bl = o.get('model', {}) or {}, o.get('blend', {}) or {}
    sk = [('Settled picks', num(o.get('settled_n')), f"of {num(o.get('n'))} logged · {num(o.get('games'))} games"),
          ('Hit rate', percent(o.get('hit_rate')), 'settled only'),
          ('ROI', signed(o.get('roi')), 'CI ' + interval(o.get('roi_ci'))),
          ('Mean CLV', signed(o.get('mean_clv')), f"{num(o.get('no_close_captured'))} without a captured close"),
          ('Brier model / blend', f"{num(mdl.get('brier'), '{:.4f}')} / {num(bl.get('brier'), '{:.4f}')}", 'lower is better'),
          ('Unresolved', num(o.get('unresolved')), 'not yet gradable')]
    try:
        import daily_top50
        with read_db(a.DB) as c2:
            c2.row_factory = sqlite3.Row
            t50 = daily_top50.scorecard(c2) if c2.execute("SELECT 1 FROM sqlite_master WHERE name='list_snapshots'").fetchone() else None
    except sqlite3.Error:
        t50 = None
    if t50 is not None:
        sk.append(('Top 50 hit rate', percent(t50['hit_rate']), f"vs expected {percent(t50['expected'])} · {t50['graded']} graded"))
    body += ('<section class=card><div class=sec><h2>Scorecard</h2><span class=muted>updated ' + E(stamp(score.get('at'))) + '</span><a href=/lab>Models →</a></div>'
             '<div class="kpis tight">' + ''.join(f'<div class=kpi><div class=kl>{E(l)}</div><div class=kv>{E(v)}</div><div class=ks>{E(s)}</div></div>' for l, v, s in sk) + '</div>'
             + ('<ul class=caveats>' + ''.join('<li>' + E(str(x)) + '</li>' for x in score.get('limitations', [])) + '</ul>' if score.get('limitations') else ''))
    try: learning = (root / 'latest.md').read_text()
    except OSError: learning = 'missing'
    body += '<details><summary>Learning loop status</summary><pre>' + E(learning) + '</pre></details></section></div>'

    # What changed
    def mv(r):
        def one(l, p): return ' '.join(x for x in (line_txt(l), price(p) if p is not None and abs(p) >= 100 else (f'{p:g}' if p is not None else '')) if x) or '—'
        return f"{E(one(r['old_line'], r['old_price']))} <span class=muted>→</span> <b>{E(one(r['line'], r['price']))}</b>"
    ev_name = lambda eid: (lambda g: f"{g['away']} @ {g['home']}" if g else str(eid))(gmap.get(eid))
    nrows = [[E(clock(r['first_seen'])), E(LG.get(r['league'], str(r['league']).upper())), E(r.get('player') or r.get('team') or '—') + f"<div class=sub>{E(r.get('team') or '')}</div>",
              f'<span class="badge warn">{E(r.get("status") or "—")}</span>', E((r.get('detail') or '')[:120])] for r in news]
    mrows = [[E(clock(r['fetched_at'])), E(ev_name(r['event_id'])), E(r['book']), E(((r['player'] + ' · ') if r['player'] else '') + pv.market_name(r['market']) + ' ' + str(r['selection'])), mv(r)] for r in moves]
    body += ('<section class=card><div class=sec><h2>What changed since last update</h2><span class=muted>last 24h</span><a href=/picks>Full change log →</a></div><div class=two-inner>'
             '<div><h3>News &amp; injuries</h3>' + (tbl(['Seen', 'Sport', 'Player / team', 'Status', 'Detail'], nrows) if nrows else '<p class=empty>No status changes in the last 24h.</p>') + '</div>'
             '<div><h3>Line moves · today’s games</h3>' + (tbl(['Seen', 'Game', 'Book', 'Market', 'Old → new'], mrows, hide_sm=(2,)) if mrows else '<p class=empty>No line moves captured in the last 24h.</p>') + '</div></div></section>')
    body += ('<section class="card quicklinks"><div class=sec><h2>Tickets</h2><span class="badge paper">PAPER</span></div><div class=filter-chips>'
             + ''.join(f'<a class=chip href="/picks?tickets=1&book=Dabble&mode=hedge&size={n}">{n}-leg ticket + shared-risk analysis</a>' for n in (10, 12, 16))
             + '<a class=chip href=/cappers>Cappers scorecard</a><a class=chip href=/lab>Models &amp; learning</a></div></section>')
    _cache.clear(); _cache[key] = (time.monotonic(), body)
    return a.page('Home', flash + body, 'home')
