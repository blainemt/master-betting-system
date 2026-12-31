"""Product pages on the v4 design system: Best 20, Kalshi plans, Tracking, Line moves, and the home dashboard block.

Presentation only. Reads frozen lists, plan JSON, real-bet records and SQLite read-only; never writes.
"""
import json
import os
import sqlite3
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ui_kit import (E, PT, chip, empty, flt, kpi, line_txt, load_json, pct, pick_card, pt_time, pts, segmented,
                    side_pill, sparkline, sport_nav, stat_name, table, usd)

ROOT = Path(__file__).resolve().parent
_cache = {}


def data_dir():
    return Path(os.environ.get('MB_DATA_DIR', ROOT / 'data'))


def today_pt():
    return datetime.now(PT).date()


def _ro(db, budget=1.5):
    """Read-only connection with a short lock wait and a bounded VM budget (pages never hang on a busy writer)."""
    p = Path(db)
    if not p.exists(): return None
    try: c = sqlite3.connect(p.resolve().as_uri() + '?mode=ro', uri=True, timeout=.05)
    except sqlite3.Error: return None
    deadline = time.monotonic() + budget
    c.set_progress_handler(lambda: time.monotonic() >= deadline, 1000)
    c.row_factory = sqlite3.Row
    return c


def _q(c, sql, args=()):
    if c is None: return []
    try: return [dict(r) for r in c.execute(sql, args)]
    except sqlite3.Error: return []


# ---------------------------------------------------------------- Best 20 ----
LISTS = [('best20', 'list:best20', 'Best 20'), ('slip2', 'list:dabble_slip2', 'Slip 2')]


def best20_rows(a, day=None, which='best20', budget=1.0):
    """Frozen Dabble list rows normalised for pick cards. Returns (date, rows, meta)."""
    tag = dict((k, t) for k, t, _ in LISTS).get(which, 'list:best20')
    day = day or today_pt().isoformat()
    c = _ro(a.DB, budget)
    try:
        snap = _q(c, 'SELECT id,list_date,version,created_at,rows_json FROM list_snapshots WHERE tag=? AND list_date<=? ORDER BY list_date DESC,version ASC LIMIT 1', (tag, day))
        rows, meta = [], {}
        if snap:
            s = snap[0]; meta = dict(date=s['list_date'], snapshot=s['id'], version=s['version'], created_at=s['created_at'])
            try: rows = json.loads(s['rows_json'] or '[]')
            except ValueError: rows = []
            grades = {g['idx']: g['result'] for g in _q(c, 'SELECT idx,result FROM list_grades WHERE snapshot_id=?', (s['id'],))}
        else:
            f = load_json(data_dir() / 'lists' / f'best20_{day}.json', {}) if which == 'best20' else {}
            rows, grades = f.get('rows', []), {}
            if rows: meta = dict(date=f.get('date'), snapshot=f.get('snapshot_id'), version=f.get('version'), created_at=f.get('generated_at'))
    finally:
        if c: c.close()
    now = datetime.now(timezone.utc).isoformat()
    out = []
    for i, r in enumerate(rows):
        from research.calibration_registry.adapters import observe
        audit = observe(r, 'best20', 'model_prob')
        res = grades.get(i) or r.get('result')
        status = res if res else ('live' if str(r.get('start_utc') or '9') <= now else 'pending')
        model, book = flt(r.get('model_prob')), flt(r.get('market_nv'))
        out.append(dict(rank=r.get('rank') or i + 1, player=r.get('player'), league=r.get('league'), game=r.get('game_label'),
                        start_utc=r.get('start_utc'), market=r.get('market'), line=r.get('dabble_line', r.get('line')), selection=r.get('selection'),
                        raw_probability=audit['raw_probability'], registry_calibrated_probability=audit['registry_calibrated_probability'], registry_source_version=audit['registry_source_version'], registry_uncertainty=audit['registry_uncertainty'], registry_reasons=audit['registry_reasons'], primary=audit['registry_calibrated_probability'] if audit['registry_certified'] else r.get('honest_prob'), primary_label='Certified' if audit['registry_certified'] else 'Diagnostic (uncertified)', model=model, book=book,
                        gap=(model - book) if model is not None and book is not None else None, status=status,
                        venue=r.get('venue'), price=r.get('price_text')))
    return meta.get('date'), out, meta


def best20_view(a, qs, flash=''):
    which = (qs.get('list') or ['best20'])[0]
    sport = (qs.get('sport') or ['all'])[0]
    day, rows, meta = best20_rows(a, which=which)
    counts = defaultdict(int)
    for r in rows: counts[str(r['league'])] += 1
    shown = [r for r in rows if sport == 'all' or r['league'] == sport]
    graded = [r for r in rows if r['status'] in ('win', 'loss')]
    hits = sum(r['status'] == 'win' for r in graded)
    exp = sum(flt(r['primary']) or 0 for r in graded)
    head = (f'<div class=pagehead><div><div class=eyebrow>Dabble · frozen diagnostic forecasts · uncertified</div><h1>{E(dict((k, l) for k, _, l in LISTS).get(which, "Best 20"))}</h1>'
            f'<div class=muted>{E(day or "no frozen list")} · frozen v{E(meta.get("version") or "—")} {E(pt_time(meta.get("created_at")))} · paper, not placed</div></div></div>')
    seg = segmented([(k, f'/best20?list={k}', l) for k, _, l in LISTS], which)
    tiles = ('<div class=tiles>' + kpi('Picks', str(len(rows)), 'on the frozen list')
             + kpi('Graded', f'{hits}-{len(graded) - hits}' if graded else '—', f'hit {pct(hits / len(graded))} vs exp {pct(exp / len(graded))}' if graded else 'grading runs 8 AM PT', 'pos' if graded and hits >= exp else 'neg' if graded else '')
             + kpi('Avg diagnostic', pct(sum(flt(r['primary']) or 0 for r in rows) / len(rows), 1) if rows else '—', 'uncertified historical diagnostic')
             + kpi('Live / pending', str(sum(r['status'] in ('live', 'pending') for r in rows)), 'not yet graded') + '</div>')
    cards = '<div class=cards>' + ''.join(pick_card(r, r['rank']) for r in shown) + '</div>' if shown else empty('No frozen Best 20 list yet for today. It is built from Dabble main lines after the morning capture.')
    body = head + seg + sport_nav(f'/best20?list={which}', sport, dict(counts, all=len(rows))) + tiles + cards
    body += '<p class=fine>Historical diagnostic rates do not certify selected offers. Shared registry requires independent current normal-offer and payout evidence. No certificate means no admitted ticket.</p>'
    body += '<section class=card><h2>Share</h2><p>Owner posting tools · <a href=/share/pick.png?rank=1>Pick PNG</a> · <a href=/share/top.png>Top 5 PNG</a> · <a href="/share/receipt.png?date=' + E(day or '') + '">Results receipt PNG</a> · <a href=/share/pick.svg?rank=1>SVG fallback</a></p></section>'
    return a.page('Best 20', flash + body, 'best20')


# ------------------------------------------------------------ Kalshi plans ----
def _plan(day):
    for d in (day, day - timedelta(days=1)):
        p = load_json(ROOT / 'research' / 'plans' / f'plan_{d.isoformat()}.json')
        if p: return p
    return {}


def placed_bets():
    """Real placed bets (Dabble entries + Kalshi combos) merged with graded status from data/iteration."""
    base = data_dir()
    graded = {}
    for f in ('real_kalshi.json', 'real_entries.json'):
        for r in load_json(base / 'iteration' / f, []) or []:
            if isinstance(r, dict) and r.get('id'): graded[r['id']] = r
    # Morning grader output (research/model_v2/bets_<date>.json): outcome per Kalshi combo name.
    outcomes = {}
    for f in sorted((ROOT / 'research' / 'model_v2').glob('bets_*.json')):
        for k in (load_json(f, {}) or {}).get('kalshi', []) or []:
            if k.get('outcome') in ('WIN', 'LOSS'): outcomes[k.get('name')] = 'won' if k['outcome'] == 'WIN' else 'lost'
    out, seen = [], set()
    yday = (today_pt() - timedelta(days=1)).isoformat()
    for f in ('real_entries.jsonl', 'real_kalshi_combos.jsonl'):
        try: lines = (base / f).read_text().splitlines()
        except OSError: lines = []
        for ln in lines:
            try: r = json.loads(ln)
            except ValueError: continue
            g = graded.get(r.get('id'), {})
            status = (g.get('status') or r.get('status') or '').lower() or None
            legs = g.get('legs') if isinstance(g.get('legs'), list) else r.get('legs') if isinstance(r.get('legs'), list) else []
            lres = [str(l.get('result') or '').lower() for l in legs if isinstance(l, dict)]
            if not status and lres and all(lres):
                status = 'won' if all(x in ('win', 'push', 'void') for x in lres) else 'lost'
            payout = g.get('payout', r.get('payout'))
            stake = flt(r.get('stake')) or flt(r.get('cost'))
            potential = flt(r.get('potential')) or flt(r.get('max_payout'))
            _nm = r.get('legs_file') or r.get('tag') or ''
            if isinstance(_nm, (list, tuple)): _nm = '+'.join(str(x) for x in _nm if x)  # shared-position close/correction rows carry a list tag
            name = str(_nm).split('/')[-1].replace('_legs.json', '').replace('kalshi_', '')
            placed = r.get('placed_at') or r.get('placed_pt') or r.get('fill_pt') or r.get('fill_ts_utc') or r.get('date')
            if not status:
                short = name.rsplit('_20', 1)[0]
                status = outcomes.get(short) or ('open' if str(placed or '')[:10] >= yday else 'ungraded')
            if status == 'graded_payout_unknown': status = 'graded'
            stake = stake if stake is not None else flt(r.get('total_cost'))
            sig = (name, round(stake or 0, 2), str(placed)[:16])
            if sig in seen: continue  # superseded duplicate receipt for the same bet
            seen.add(sig)
            out.append(dict(id=r.get('id'), venue=r.get('venue') or ('Kalshi' if 'kalshi' in f else 'Dabble'), placed_at=placed, stake=stake, potential=potential,
                            legs=r.get('size') or len(legs) or '—', status=status, payout=flt(payout),
                            hit_legs=sum(x == 'win' for x in lres), graded_legs=sum(x in ('win', 'loss') for x in lres),
                            name=name, live=bool(r.get('in_game') or r.get('in_game_legs') or r.get('kind') == 'in-game')))
    out.sort(key=lambda r: str(r['placed_at']), reverse=True)
    return out


def kalshi_view(a, qs, flash=''):
    day = today_pt()
    plan = _plan(day)
    soft = plan.get('list_a_soft') or []
    sport = (qs.get('sport') or ['all'])[0]
    counts = defaultdict(int)
    for r in soft: counts[str(r.get('league'))] += 1
    rows = [r for r in soft if sport == 'all' or r.get('league') == sport]
    rows.sort(key=lambda r: flt(r.get('model')) or 0, reverse=True)
    trs, now = [], datetime.now(timezone.utc).isoformat()
    for r in rows:
        m, ask = flt(r.get('model')), flt(r.get('yes_ask'))
        pre = r.get('model_incumbent', r.get('model'))
        trs.append([f"<b>{E(r.get('player'))}</b><div class=sub>{E(str(r.get('league') or '').upper())} · {E(r.get('game'))} · {E(r.get('start_pt'))}</div>",
                    f"{E(r.get('strike'))}", f'<span class=pnum>{pct(m, 1)}</span>', pct(pre, 1), f'{ask * 100:.0f}¢' if ask is not None else '—',
                    f'<span class="{"pos" if m and ask and m > ask else "neg"}">{pts((m - ask) if m is not None and ask is not None else None)}</span>',
                    chip('off' if r.get('injury_blocked') else 'live' if str(r.get('start_utc') or '9') <= now else 'pending')])
    head = (f'<div class=pagehead><div><div class=eyebrow>Kalshi · private ops</div><h1>Kalshi plan</h1><div class=muted>{E(plan.get("date") or "no plan yet")} · generated {E(pt_time(plan.get("generated_at")))} · '
            f'Model % = live book-blend; Pre-blend = model before the blend</div></div></div>')
    body = head + sport_nav('/kalshi', sport, dict(counts, all=len(soft)))
    body += '<p>Shared registry: historical model percentages are diagnostics. Certified selected-policy probability, executable combo price and joint hit chance are unknown until supported.</p>'
    body += '<section class=card><div class=sec><h2>Soft legs</h2><span class=muted>' + str(len(rows)) + ' historical diagnostic legs · certified eligibility unknown</span></div>'
    body += (table(['Leg', 'Strike', 'Model %', 'Pre-blend', 'Ask', 'Gap pts', 'Status'], trs, num=(2, 3, 4, 5)) if trs else empty('No Kalshi soft legs in today\'s plan yet.')) + '</section>'
    combos = []
    for key, label in (('combo_best_ev', 'Best EV stack'), ('combo_max_legs', 'Max legs stack'), ('combo_max_hit', 'Max hit stack')):
        cb = plan.get(key)
        if not isinstance(cb, dict) or not cb.get('legs'): continue
        combos.append(combo_card(label, cb))
    body += '<section class=card><div class=sec><h2>Combo plans</h2><span class=muted>paper until you say go</span></div>' + ('<div class=cards>' + ''.join(combos) + '</div>' if combos else empty(plan.get('combo_policy_note') or 'No combo plan.')) + '</section>'
    bets = [b for b in placed_bets() if b['venue'] == 'Kalshi'][:12]
    body += '<section class=card><div class=sec><h2>Placed Kalshi combos</h2><a href=/track>All tracking →</a></div>' + bets_table(bets) + '</section>'
    return a.page('Kalshi', flash + body, 'kalshi')


def combo_card(label, cb):
    from research.calibration_registry.adapters import review
    admitted, rejected = review(cb.get('legs') or [], 'daily_plan')
    if rejected or not admitted:
        return empty('No certified combo: joint chance, executable price and EV unknown. Historical forecasts remain diagnostic.')
    from engine.leg_floor import check_slip
    legs = cb.get('legs') or []
    if check_slip(legs,'kalshi'): return empty('No combo meets the leg probability floor.')
    mult = flt(cb.get('multiplier'))
    stats = ''.join(f'<div class=kv-cell><span>{E(k)}</span><b>{v}</b></div>' for k, v in (
        ('Stake', usd(cb.get('stake'))), ('Max payout', usd(cb.get('max_payout'))),
        ('Est EV', (pts(cb.get('est_ev_pct'), 0) + '%') if cb.get('est_ev_pct') is not None else '—')))
    items = ''.join(f"<li>{E(l.get('player'))} {E(l.get('strike'))} <span class=muted>{pct(l.get('model'), 0)}</span></li>" for l in legs)
    return (f'<article class=combo><div class=pc-top><div class=pc-who><div class=pc-name>{E(label)}</div>'
            f'<div class=pc-sub>{len(legs)} legs · joint model {pct(cb.get("joint_model"), 2)}</div></div>'
            f'<span class="st-chip pend">{f"{mult:,.0f}×" if mult else "—"}</span></div><div class=pc-stats>{stats}</div>'
            f'<details><summary>Legs</summary><ul class=leglist>{items}</ul></details></article>')


def bets_table(bets):
    if not bets: return empty('No placed bets recorded.')
    rows = []
    for b in bets:
        st = {'won': 'win', 'lost': 'loss'}.get(b['status'], b['status'])
        pl = (b['payout'] or 0) - (b['stake'] or 0) if b['status'] in ('won', 'lost') and b['stake'] is not None else None
        rows.append([f"<b>{E(b['name'] or b['venue'])}</b><div class=sub>{E(b['venue'])} · {E(pt_time(b['placed_at'], '%b %-d %-I:%M %p'))}{' · live legs' if b['live'] else ''}</div>",
                     E(b['legs']), usd(b['stake']), usd(b['potential'], False), f"{b['hit_legs']}/{b['graded_legs']}" if b['graded_legs'] else '—',
                     f'<span class="{"pos" if (pl or 0) > 0 else "neg" if pl else ""}">{usd(pl) if pl is not None else "—"}</span>', chip(st)])
    return table(['Bet', 'Legs', 'Stake', 'To win', 'Legs hit', 'P/L', 'Status'], rows, num=(1, 2, 3, 4, 5))


# ---------------------------------------------------------------- Tracking ----
def calibration_buckets():
    d = load_json(data_dir() / 'iteration' / 'model_calibration.json', {}) or {}
    agg = defaultdict(lambda: [0, 0, 0.0])
    for r in d.get('by_sport') or []:
        n = r.get('n') or 0
        if not n or r.get('pred_mean') is None: continue
        a_ = agg[r.get('bucket')]; a_[0] += n; a_[1] += r.get('wins') or 0; a_[2] += (r.get('pred_mean') or 0) * n
    order = ['<50', '50-60', '60-70', '70-80', '80-90', '90-95', '95+']
    return d.get('generated'), [(b, *agg[b]) for b in order if b in agg]


def calib_svg(buckets):
    if not buckets: return ''
    W, H, P = 300, 220, 30
    sx = lambda v: P + (v - .4) / .6 * (W - P - 10)
    sy = lambda v: H - P - (v - .4) / .6 * (H - P - 10)
    dots = ''.join(f'<circle cx="{sx(min(1, max(.4, s / n))):.1f}" cy="{sy(min(1, max(.4, w / n))):.1f}" r="{3 + min(8, n ** .5 / 8):.1f}"><title>{E(b)}: predicted {pct(s / n)} · hit {pct(w / n)} · n={n}</title></circle>' for b, n, w, s in buckets if n)
    grid = ''.join(f'<line x1="{sx(v):.0f}" y1="10" x2="{sx(v):.0f}" y2="{H - P}"/><text x="{sx(v):.0f}" y="{H - 12}">{v * 100:.0f}</text>' for v in (.4, .6, .8, 1))
    grid += ''.join(f'<line x1="{P}" y1="{sy(v):.0f}" x2="{W - 10}" y2="{sy(v):.0f}"/><text x="4" y="{sy(v) + 3:.0f}">{v * 100:.0f}</text>' for v in (.4, .6, .8, 1))
    return (f'<svg class=calib viewBox="0 0 {W} {H}" role=img aria-label="Calibration: predicted vs actual hit rate"><g class=g>{grid}</g>'
            f'<line class=diag x1="{sx(.4)}" y1="{sy(.4)}" x2="{sx(1)}" y2="{sy(1)}"/><g class=d>{dots}</g></svg>')


def track_view(a, qs, flash=''):
    bets = placed_bets()
    settled = [b for b in bets if b['status'] in ('won', 'lost')]
    staked = sum(b['stake'] or 0 for b in settled)
    returned = sum(b['payout'] or 0 for b in settled)
    open_ = [b for b in bets if b['status'] == 'open']
    tiles = ('<div class=tiles>' + kpi('Open bets', str(len(open_)), f'{usd(sum(b["stake"] or 0 for b in open_))} at risk')
             + kpi('To win (open)', usd(sum(b['potential'] or 0 for b in open_), False), 'max payout if every leg hits')
             + kpi('Settled P/L', usd(returned - staked), f'{len(settled)} settled · {usd(staked)} staked', 'pos' if returned > staked else 'neg' if settled else '')
             + kpi('Legs hit', f"{sum(b['hit_legs'] for b in bets)}/{sum(b['graded_legs'] for b in bets)}", 'graded legs across placed bets') + '</div>')
    body = '<div class=pagehead><div><div class=eyebrow>Private · your money</div><h1>Tracking</h1><div class=muted>Placed bets in plain dollars, graded lists, and calibration</div></div></div>' + tiles
    body += '<section class=card><div class=sec><h2>Placed bets</h2><span class=muted>Dabble + Kalshi · newest first</span></div>' + bets_table(bets[:40]) + '</section>'
    # Graded list performance: hit rate vs expected.
    c = _ro(a.DB)
    lrows = []
    try:
        snaps = _q(c, '''SELECT s.id,s.tag,s.list_date,s.rows_json FROM list_snapshots s WHERE s.version=1 AND s.id IN (SELECT snapshot_id FROM list_grades)
                         ORDER BY s.list_date DESC,s.id DESC LIMIT 40''')
        for s in snaps:
            g = {r['idx']: r['result'] for r in _q(c, 'SELECT idx,result FROM list_grades WHERE snapshot_id=?', (s['id'],))}
            try: rows = json.loads(s['rows_json'] or '[]')
            except ValueError: rows = []
            hit = n = 0; exp = 0.0; have = 0
            for i, r in enumerate(rows):
                res = g.get(i)
                if res not in ('win', 'loss'): continue
                n += 1; hit += res == 'win'
                p = flt(r.get('honest_prob')) or flt(r.get('hit_prob')) or flt(r.get('model_prob'))
                if p is not None: exp += p; have += 1
            if n: lrows.append((s['list_date'], s['tag'].replace('list:', ''), n, hit, exp / have if have else None))
    finally:
        if c: c.close()
    trs = [[E(d), E(t), f'{h}-{n - h}', pct(h / n, 0), pct(e, 0), f'<span class="{"pos" if e is not None and h / n >= e else "neg"}">{pts(h / n - e, 0) if e is not None else "—"}</span>'] for d, t, n, h, e in lrows]
    body += ('<section class=card><div class=sec><h2>Graded lists</h2><span class=muted>first frozen version only · hit rate vs expected (mean pick %)</span></div>'
             + (table(['Date', 'List', 'W-L', 'Hit', 'Expected', 'Diff pts'], trs, num=(2, 3, 4, 5)) if trs else empty('No graded lists yet.')) + '</section>')
    gen, buckets = calibration_buckets()
    brows = [[E(b), f'{n:,}', pct(s / n, 1), pct(w / n, 1), f'<span class="{"pos" if w / n >= s / n else "neg"}">{pts(w / n - s / n)}</span>'] for b, n, w, s in buckets if n]
    body += ('<section class=card><div class=sec><h2>Calibration</h2><span class=muted>our model · all sports · updated ' + E(pt_time(gen, '%b %-d %-I:%M %p')) + '</span></div>'
             + ('<div class=calwrap>' + calib_svg(buckets) + table(['Model bucket', 'n', 'Predicted', 'Actual', 'Diff pts'], brows, num=(1, 2, 3, 4)) + '</div>' if brows else empty('Calibration report missing.')) + '</section>')
    return a.page('Tracking', flash + body, 'track')


# -------------------------------------------------------------- Line moves ----
BOOKS = ('Dabble', 'Pinnacle', 'DraftKings', 'FanDuel', 'Underdog')


def line_moves(a, book='Dabble', sport='all'):
    key = ('moves', str(a.DB), book, sport, today_pt())
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < 120: return hit[1]
    t0 = datetime.combine(today_pt(), datetime.min.time(), PT)
    lo, hi = t0.astimezone(timezone.utc).isoformat(), (t0 + timedelta(days=1)).astimezone(timezone.utc).isoformat()
    c = _ro(a.DB)
    try:
        evs = {e['event_id']: e for e in _q(c, 'SELECT event_id,league,away,home,away_abbr,home_abbr,start_utc FROM events WHERE start_utc>=? AND start_utc<?' + ('' if sport == 'all' else ' AND league=?'), (lo, hi) + (() if sport == 'all' else (sport,)))}
        series = defaultdict(list)
        for eid in evs:
            for r in _q(c, "SELECT player,market,selection,line,price,fetched_at FROM quotes WHERE event_id=? AND book=? AND player IS NOT NULL AND selection IN ('over','under') ORDER BY fetched_at", (eid, book)):
                s = series[(eid, r['player'], r['market'], r['selection'])]
                if not s or (s[-1]['line'], s[-1]['price']) != (r['line'], r['price']): s.append(r)
    finally:
        if c: c.close()
    out = []
    for (eid, player, market, sel), s in series.items():
        if sel != 'over' or len(s) < 2: continue
        o, n = s[0], s[-1]
        lmove = (flt(n['line']) or 0) - (flt(o['line']) or 0)
        if not lmove and o['price'] == n['price']: continue
        e = evs[eid]
        out.append(dict(event=e, player=player, market=market, open=o, now=n, lmove=lmove, lines=[x['line'] for x in s], n=len(s)))
    out.sort(key=lambda r: (abs(r['lmove']), r['now']['fetched_at']), reverse=True)
    _cache[key] = (time.monotonic(), out)
    return out


def moves_view(a, qs, flash=''):
    book = (qs.get('book') or ['Dabble'])[0]
    book = book if book in BOOKS else 'Dabble'
    sport = (qs.get('sport') or ['all'])[0]
    mv = line_moves(a, book, sport)
    def price(p):
        p = flt(p)
        return '—' if p is None else (f'{p:+.0f}' if abs(p) >= 100 else f'{p:g}')
    trs = [[f"<b>{E(r['player'])}</b><div class=sub>{E(stat_name(r['market']))} · {E(str(r['event']['league']).upper())} · {E(r['event'].get('away_abbr') or r['event']['away'])}@{E(r['event'].get('home_abbr') or r['event']['home'])} · {E(pt_time(r['event']['start_utc']))}</div>",
            f"{E(line_txt(r['open']['line']))} <span class=muted>{E(price(r['open']['price']))}</span>",
            f"<b>{E(line_txt(r['now']['line']))}</b> <span class=muted>{E(price(r['now']['price']))}</span>",
            f'<span class="mv {"up" if r["lmove"] > 0 else "down" if r["lmove"] < 0 else ""}">{"▲" if r["lmove"] > 0 else "▼" if r["lmove"] < 0 else "•"} {abs(r["lmove"]):g}</span>',
            sparkline(r['lines']), E(pt_time(r['now']['fetched_at']))] for r in mv[:150]]
    body = ('<div class=pagehead><div><div class=eyebrow>Today · player props · Over side</div><h1>Line movement</h1><div class=muted>Open = first captured line today · biggest line moves first</div></div></div>'
            + segmented([(b, f'/moves?book={b}' + ('' if sport == 'all' else f'&sport={sport}'), b) for b in BOOKS], book)
            + sport_nav(f'/moves?book={book}', sport)
            + '<section class=card>' + (table(['Player', 'Open', 'Now', 'Move', 'Trend', 'Updated'], trs, num=(1, 2, 3)) if trs else empty(f'No {book} line moves captured for today.')) + '</section>')
    return a.page('Line moves', flash + body, 'moves')


# --------------------------------------------------------- Home dashboard ----
def dashboard_block(a):
    """Top-of-home summary: today's best picks, open bets, yesterday's record. Cheap reads only."""
    key = ('dash', str(a.DB), str(data_dir()), today_pt())
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < 60: return hit[1]
    try:
        day, rows, meta = best20_rows(a, budget=.3)
    except Exception:
        day, rows, meta = None, [], {}
    bets = placed_bets()
    open_ = [b for b in bets if b['status'] == 'open']
    yday = (today_pt() - timedelta(days=1)).isoformat()
    c = _ro(a.DB, .3)
    w = l = 0
    try:
        for s in _q(c, "SELECT id FROM list_snapshots WHERE list_date=? AND version=1 AND tag IN ('list:best20','list:dabble_slip2','list:top50_props:nba','list:top50_props:nhl','list:top50_props:nfl')", (yday,)):
            for g in _q(c, 'SELECT result FROM list_grades WHERE snapshot_id=?', (s['id'],)):
                w += g['result'] == 'win'; l += g['result'] == 'loss'
    finally:
        if c: c.close()
    ybets = [b for b in bets if str(b['placed_at'] or '').startswith(yday) and b['status'] in ('won', 'lost')]
    ypl = sum((b['payout'] or 0) - (b['stake'] or 0) for b in ybets)
    tiles = ('<div class=tiles>'
             + kpi("Today's Best 20", str(len(rows)), f'{day or "not frozen yet"} · Dabble main lines')
             + kpi('Open bets', str(len(open_)), f'{usd(sum(b["stake"] or 0 for b in open_))} in · {usd(sum(b["potential"] or 0 for b in open_), False)} to win')
             + kpi("Yesterday's lists", f'{w}-{l}' if w + l else '—', f'hit {pct(w / (w + l))}' if w + l else 'not graded yet', 'pos' if w + l and w / (w + l) >= .6 else '')
             + kpi('Yesterday bets P/L', usd(ypl) if ybets else '—', f'{len(ybets)} settled' if ybets else 'nothing settled', 'pos' if ypl > 0 else 'neg' if ybets else '') + '</div>')
    cards = ''.join(pick_card(r, r['rank']) for r in rows[:6])
    out = ('<section class=dash><div class=sec><h2>Today’s best picks</h2><span class=muted>Best 20 · diagnostic forecasts</span><a href=/best20>All 20 →</a></div>' + tiles
           + ('<div class="cards scroller">' + cards + '</div>' if cards else empty('Best 20 not frozen yet today.'))
           + '<nav class=quick><a href=/best20>Best 20</a><a href=/kalshi>Kalshi plan</a><a href=/top50?list=props50>Props 50</a><a href=/top50?list=all100>All 100</a><a href=/top50?list=alt50>Alt 50</a><a href=/track>Tracking</a><a href=/moves>Line moves</a></nav></section>')
    _cache[key] = (time.monotonic(), out)
    return out
