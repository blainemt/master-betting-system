"""Read-only subscriber record and signal-only parlays."""
import json
from collections import defaultdict
from datetime import datetime, timezone
from urllib.parse import quote
import entitlements
import ui_product as product
import ui_public as public
from ui_kit import E, pct, pt_time, flt, table, chip, empty, stat_name, line_txt, load_json


def instant(value):
    try:
        d = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError): return None


def history(a):
    c = product._ro(a.DB)
    out = []
    try:
        for s in product._q(c, "SELECT id,list_date,created_at,rows_json FROM list_snapshots WHERE tag='list:best20' AND version=1 ORDER BY list_date,created_at,id"):
            try: rows = json.loads(s['rows_json'] or '[]')
            except ValueError: continue
            grades = {g['idx']: g['result'] for g in product._q(c, 'SELECT idx,result FROM list_grades WHERE snapshot_id=?', (s['id'],))}
            for i, r in enumerate(rows):
                start, freeze = instant(r.get('start_utc')), instant(s['created_at'])
                out.append(dict(r, day=s['list_date'], published=s['created_at'], pregame=bool(start and freeze and start > freeze),
                                late=bool(start and freeze and start <= freeze), result=grades.get(i) if grades.get(i) in ('win', 'loss', 'push') else 'pending', index=i))
    finally:
        if c: c.close()
    return out


def stats(rows):
    graded = [r for r in rows if r['pregame'] and r['result'] in ('win', 'loss')]
    w = sum(r['result'] == 'win' for r in graded)
    probs = [flt(r.get('honest_prob')) for r in graded]
    expected = sum(probs) / len(probs) if probs and all(p is not None for p in probs) else None
    return w, len(graded) - w, expected


def publication(r):
    return f'published {pt_time(r.get("published"), "%Y-%m-%d %-I:%M %p")}, before lock {pt_time(r.get("start_utc"), "%Y-%m-%d %-I:%M %p")}'


def pick_text(r):
    return f'{r.get("selection") or "—"} {stat_name(r.get("market"))}'


def record(a):
    rows = history(a)
    w, l, expected = stats(rows)
    body = '<section class=hero2><h1>Every published pick.</h1><p>Best 20 frozen v1. Wins, losses, pushes and pending results. Late publications stay visible and are excluded from all statistics. Unknown start times are also excluded. Pushes are excluded from hit rates.</p></section>'
    body += f'<section class=card><h2>Running W-L: {w}-{l}</h2><p>Hit rate {pct(w/(w+l) if w+l else None, 1)} · expected {pct(expected, 1)} (mean Honest % of graded picks)</p></section>'
    if not w+l: body += empty('Nothing graded yet — pending results will appear here.')
    for key, title in [('league', 'By sport'), ('day', 'By day')]:
        groups = defaultdict(list)
        for r in rows: groups[r.get(key) or '—'].append(r)
        trs = []
        for name, group in sorted(groups.items()):
            gw, gl, ge = stats(group)
            trs.append([E(name), f'{gw}-{gl}', pct(gw/(gw+gl) if gw+gl else None, 1), pct(ge, 1)])
        body += f'<section class=card><h2>{title}</h2>' + table(['Group', 'W-L', 'Hit rate', 'Expected'], trs) + '</section>'
    buckets = defaultdict(list)
    for r in rows:
        p = flt(r.get('honest_prob'))
        if r['pregame'] and r['result'] in ('win', 'loss') and p is not None:
            buckets[min(9, max(0, int(p*10)))].append(r)
    bs = [(f'{b*10}–{(b+1)*10}%', len(g), sum(r['result']=='win' for r in g), sum(float(r['honest_prob']) for r in g)) for b,g in sorted(buckets.items())]
    body += '<section class=card><h2>Calibration</h2>' + product.calib_svg(bs) + table(['Honest bucket', 'Predicted', 'Actual', 'n'], [[E(b), pct(s/n,1), pct(h/n,1), str(n)] for b,n,h,s in bs]) + '</section>'
    days = defaultdict(list)
    for r in rows: days[r['day']].append(r)
    for day, group in sorted(days.items(), reverse=True):
        body += f'<section class=card><h2>{E(day)}</h2>'
        for r in group:
            flag = ' · not pregame' if r['late'] else ' · pregame timing unknown' if not r['pregame'] else ''
            body += (f'<article class=record-pick><p class=fine>{E(publication(r) + flag)}</p><b>{E(r.get("player") or "—")}</b> · {E(str(r.get("league") or "—").upper())}'
                     f'<p>{E(pick_text(r))} · line {E(line_txt(r.get("dabble_line", r.get("line"))))} · Honest {pct(r.get("honest_prob"),1)} {chip(r["result"])}</p></article>')
        body += '</section>'
    return public.shell('Public record', body, 'record')


def parlays(a):
    head = '<section class=hero2><h1>Member parlays</h1><p>You place your own bets on Kalshi. We never place bets or hold funds for you.</p><p>Signals only · our Model % is not a guarantee.</p></section>'
    if not entitlements.is_member():
        return public.shell('Member parlays', head + '<section class=card><h2>Members only</h2><p>Start a $1 first week, then choose $9.99/month or $99/year.</p><a class="btn primary" href=/pricing>See plans</a></section>', 'parlays')
    day = product.today_pt().isoformat()
    plan = load_json(product.ROOT / 'research' / 'plans' / f'plan_{day}.json', {})
    cards = []
    for key, combo in plan.items():
        if not key.startswith('combo_') or not isinstance(combo, dict) or not combo.get('legs'): continue
        from engine.leg_floor import check_slip
        if check_slip(combo['legs'], 'kalshi'): continue
        legs = []
        for leg in combo['legs']:
            ticker = str(leg.get('event') or leg.get('ticker') or '')
            series = ticker.split('-')[0].lower()
            href = 'https://kalshi.com/markets/' + quote(series, safe='')
            legs.append(f'<li><b>{E(leg.get("player") or "—")}</b> · {E(leg.get("strike") or leg.get("desc") or "—")}<p>Our Model {pct(leg.get("model"),1)} · <a href="{E(href)}" rel=noopener>View on Kalshi</a></p></li>')
        cards.append(f'<article class=card><h2>{E(key.replace("combo_", "").replace("_", " ").title())}</h2><ul class=signal-legs>{"".join(legs)}</ul></article>')
    return public.shell('Member parlays', head + f'<p class=fine>{E(day)} · Today’s published plan signals. Links open the Kalshi series; select the game and leg there.</p>' + (''.join(cards) or empty('No published combos today — pending.')), 'parlays')


def legal(name):
    text = {'terms': 'Proposed terms: picks provide information only. No outcomes are promised. No bets are placed or funds held. Subscription terms require legal review before launch.',
            'privacy': 'Proposed privacy notice: account, payment and retention practices must be documented before launch. Sign-in and billing are placeholders and do not collect account or payment information.',
            'refunds': 'Proposed refund policy: eligibility, cancellation and refund procedures require owner and legal approval before any subscription is sold. No payments are currently accepted.',
            'responsible': '21+ only. Set limits, take breaks, and never wager money you cannot afford to lose. For support call 1-800-GAMBLER. Picks are information, not guarantees.'}
    return public.shell(name.title(), f'<section class=card><h1>{E(name.title())}</h1><p><strong>DRAFT — for lawyer review, not in effect</strong></p><p>{E(text[name])}</p></section>')
