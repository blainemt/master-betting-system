"""/gaps page: live sharp-vs-soft gap scanner (paper:gap_scan). PAPER, read-only over stored quotes."""
from html import escape as E
import gap_scan as g
from ui_home import tbl, percent, clock

CAUSE_TXT = {'stale-after-news': 'Stale after news', 'venue-disagreement': 'Venue vs sharp', 'ladder-interpolation': 'Ladder interpolation'}


def _price(r):
    if r['venue'] == 'Kalshi': return f"{r['venue_price']*100:.0f}¢"
    p = int(round(float(r['venue_price']))); return f'{p:+d}'


def _mins(m):
    if m is None: return '—'
    return f'{m:.0f}m' if m < 90 else f'{m/60:.1f}h'


def _market(m):
    return (m[12:] if m.startswith('PROP:player_') else m).replace('_', ' ')


def view(a, qs, flash=''):
    master = str(getattr(a, 'DB', '') or '') or None
    data = g.read_latest(max_age_s=600, master=master)
    if data is None:
        res = g.scan(data=g.load(master=master), overlay=g.model_overlay(master=master)); g.write_latest(res, master)
        data = g.read_latest(max_age_s=10 ** 9, master=master)
    rows = data.get('gaps', [])
    with a.db() as c:
        try:
            frozen = {(r[0], r[1]): r[2] for r in c.execute("SELECT leg_key,venue,min(shown_at) FROM pick_log WHERE flags LIKE ? GROUP BY 1,2", ('%"' + g.TAG + '"%',))}
        except Exception: frozen = {}
    dist = data.get('distribution') or g.distribution(rows)
    clean = sum(1 for r in rows if not r['artifacts'])
    body = flash + '<div class=hero><div><div class=eyebrow>' + E(g.TAG) + ' · scanned ' + E(clock(data['at'])) + '</div><h1>Gap scanner</h1></div></div>'
    body += ('<div class="card warnbox"><span class="badge paper">PAPER</span> Sharp fair probability at the exact strike (Pinnacle de-vig; '
             'nearest-Pinnacle-line distribution when the strike isn\'t listed) minus the venue break-even (Dabble/Underdog shown price; Kalshi ask + fee). '
             'Gaps ≥ 5 pts freeze once as paper:gap_scan. Most big gaps are data artifacts until tracking proves otherwise — rows with ⚠ carry an artifact flag. '
             'Rules: research/edge_lab/PREREG_GAP_SCAN.md.</div>')
    kp = [('Legs compared', str(data.get('compared', '—')), 'venue legs with a sharp fair'),
          ('Gaps ≥ 5 pts', str(len(rows)), f'{clean} without artifact flags'),
          ('By size', ' · '.join(f'{k} {v}' for k, v in dist.get('bucket', {}).items()) or '—', 'points'),
          ('By cause', ' · '.join(f'{CAUSE_TXT.get(k, k)} {v}' for k, v in dist.get('cause', {}).items()) or '—', ''),
          ('Frozen (paper)', str(len(frozen)), 'first ≥5-pt sighting per leg/venue')]
    body += '<div class=kpis>' + ''.join(f'<div class=kpi><div class=kl>{E(l)}</div><div class=kv>{E(v)}</div><div class=ks>{E(s)}</div></div>' for l, v, s in kp) + '</div>'
    if not rows:
        return a.page('Gaps', body + '<p class=empty>No gaps ≥ 5 pts on games that have not started. Check Models for feed/backoff status and Top 50 for frozen inputs; retry after the next recorder capture.</p>', 'gaps')
    chips = ''
    for col, label, values in ((1, 'Sport', sorted({r['league'].upper() for r in rows})), (4, 'Venue', sorted({r['venue'] for r in rows})),
                               (8, 'Cause', sorted({CAUSE_TXT.get(r['cause'], r['cause']) for r in rows}))):
        chips += (f'<div class=filter-chips data-chipfilter=gapTbl data-col={col}><span class=muted>{label}</span><a class="chip on" data-value="" href=#>All</a>'
                  + ''.join(f'<a class=chip data-value="{E(x)}" href=#>{E(x)}</a>' for x in values) + '</div>')
    trs = []
    for r in rows:
        warn = ' ⚠' if r['artifacts'] else ''
        side = r['selection'].title() + ('' if r['line'] is None else f" {r['line']:g}")
        fair_sub = f"{r['ref']} {r['method']}" + (f" from {r['anchor_line']:g} ({r['distance_sd']:.1f} sd)" if r.get('anchor_line') is not None else '')
        refq = ', '.join(f"{q['selection'][0].upper()}{'' if q['line'] is None else format(q['line'], 'g')} {int(q['price']):+d}" for q in r['ref_quotes'])
        cause = E(CAUSE_TXT.get(r['cause'], r['cause']))
        news = ('<div class=sub>News: ' + E('; '.join(r['news'])) + '</div>') if r['news'] else ''
        moved = f"<div class=sub>Venue unmoved {_mins(r['venue_unmoved_min'])} after sharp move</div>" if r.get('venue_unmoved_min') is not None else ''
        state = 'frozen ' + clock(frozen[(r['leg_key'], r['venue'])]) if (r['leg_key'], r['venue']) in frozen else 'not frozen'
        trs.append([f'<b>{r["gap"]*100:+.1f}</b>{warn}', E(r['league'].upper()),
                    f"<b>{E(r['who'])}</b><div class=sub>{E(r['game'])} · {E(clock(r['start_utc']))}</div>{news}",
                    E(_market(r['market'])) + f'<div class=sub>{E(side)}</div>', E(r['venue']),
                    f"{E(_price(r))}<div class=sub>BE {percent(r['venue_break_even'])}</div>" + (f"<div class=sub>vs 2-pick 57.7%: {r['gap_vs_dabble_2leg']*100:+.1f}</div>" if r.get('gap_vs_dabble_2leg') is not None else ''),
                    f"{percent(r['fair'])}<div class=sub>{E(fair_sub)}</div><div class=sub>{E(refq)}</div>",
                    cause,
                    f"{_mins(r['age_min'])}<div class=sub>ref {_mins(r['ref_age_min'])} · skew {_mins(r['skew_min'])}</div>",
                    E(', '.join(x.replace('artifact:', '') for x in r['artifacts']) or '—') + moved + f'<div class=sub>{E(state)}</div>'])
    body += ('<section class=card><div class=sec><h2>Gaps, biggest first</h2><span class=muted>tap a column to sort</span></div>' + chips +
             '<input class=search data-search-for=gapTbl placeholder="Search player, team or market…" aria-label="Search gaps">' +
             tbl(['Gap (pts)', 'Sport', 'Player / team · game', 'Market · side', 'Venue', 'Venue price', 'Sharp fair', 'Cause', 'Quote age', 'Flags · paper'],
                 trs, tid='gapTbl', num_cols=(0, 6), hide_sm=(1, 9)) + '</section>')
    return a.page('Gaps', body, 'gaps')
