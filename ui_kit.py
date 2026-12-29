"""Design-system helpers (presentation only). See docs/DESIGN.md.

Every helper escapes text and renders "—" for missing numbers; nothing here computes model values.
"""
import html
import json
from datetime import datetime
from zoneinfo import ZoneInfo

PT = ZoneInfo('America/Los_Angeles')
E = lambda s: html.escape('' if s is None else str(s), quote=True)
SPORTS = [('all', 'All'), ('nba', 'NBA'), ('nhl', 'NHL'), ('nfl', 'NFL'), ('mlb', 'MLB')]
STAT = {'player_points': 'Points', 'player_rebounds': 'Rebounds', 'player_assists': 'Assists', 'player_threes': '3PM',
        'player_shots_on_goal': 'Shots on goal', 'player_points_rebounds_assists': 'Pts+Reb+Ast', 'player_blocked_shots': 'Blocked shots',
        'player_goals': 'Goals', 'player_receptions': 'Receptions', 'player_reception_yds': 'Receiving yds', 'player_rush_yds': 'Rushing yds',
        'player_pass_yds': 'Passing yds', 'player_pass_tds': 'Passing TDs', 'player_rush_attempts': 'Rush attempts', 'player_steals': 'Steals',
        'player_blocks': 'Blocks', 'player_turnovers': 'Turnovers', 'player_power_play_points': 'PP points', 'player_saves': 'Saves',
        'player_hits': 'Hits', 'player_strikeouts': 'Strikeouts', 'pitcher_strikeouts': 'Pitcher Ks', 'batter_total_bases': 'Total bases'}


def stat_name(market):
    m = str(market or '')
    m = m.split(':', 1)[1] if m.startswith('PROP:') else m
    return STAT.get(m, m.replace('player_', '').replace('_', ' ').title() or '—')


def pct(v, digits=0):
    try: return f'{float(v) * 100:.{digits}f}%'
    except (TypeError, ValueError): return '—'


def pts(v, digits=1):
    """Signed percentage-point difference (0.052 -> +5.2)."""
    try: return f'{float(v) * 100:+.{digits}f}'
    except (TypeError, ValueError): return '—'


def usd(v, cents=True):
    try: v = float(v)
    except (TypeError, ValueError): return '—'
    s = f'${abs(v):,.2f}' if cents else f'${abs(v):,.0f}'
    return ('-' if v < 0 else '') + s


def line_txt(v):
    try: return f'{float(v):g}'
    except (TypeError, ValueError): return '—'


def pt_time(iso, fmt='%-I:%M %p'):
    try: return datetime.fromisoformat(str(iso).replace('Z', '+00:00')).astimezone(PT).strftime(fmt) + ' PT'
    except (TypeError, ValueError): return '—'


def flt(v):
    try: return float(v)
    except (TypeError, ValueError): return None


STATUS = {'win': ('Hit', 'hit'), 'hit': ('Hit', 'hit'), 'won': ('Hit', 'hit'), 'loss': ('Miss', 'miss'), 'miss': ('Miss', 'miss'),
          'lost': ('Lost', 'miss'), 'push': ('Push', 'push'), 'void': ('Void', 'push'), 'pending': ('Pending', 'pend'),
          'live': ('Live', 'live'), 'ungraded': ('Not graded', 'warn'), 'graded': ('Graded', 'push'), 'off': ('Off board', 'warn'), 'open': ('Open', 'pend')}


def chip(status):
    label, cls = STATUS.get(str(status or 'pending').lower(), (str(status).title(), 'pend'))
    return f'<span class="st-chip {cls}">{E(label)}</span>'


def side_pill(sel):
    s = str(sel or '').lower()
    if s in ('under', 'less', 'no'): return '<span class="side less">Less</span>' if s != 'no' else '<span class="side less">NO</span>'
    if s in ('over', 'more', 'yes'): return '<span class="side more">More</span>' if s != 'yes' else '<span class="side more">YES</span>'
    return f'<span class="side">{E(sel or "—")}</span>'


def meter(p, label=''):
    v = flt(p)
    if v is None: return '<div class=meter><b>—</b></div>'
    tone = 'hi' if v >= .8 else 'mid' if v >= .65 else 'lo'
    return (f'<div class="meter {tone}" title="{E(label)}"><b>{pct(v, 1)}</b>'
            f'<span class=mbar><i style="width:{max(0, min(100, v * 100)):.0f}%"></i></span></div>')


def stat_cell(k, v, tone=''):
    return f'<div class="kv-cell {tone}"><span>{E(k)}</span><b>{v}</b></div>'


def pick_card(r, rank=None, locked=False):
    """One pick card. r keys: player, league, game, start_utc, market, line, selection, primary(%), primary_label,
    model, book, gap, status, venue. When locked, no real values are rendered (server-side paywall)."""
    if locked:
        return ('<article class="pcard locked" aria-label="Locked pick"><div class=pc-top><span class=rank>#' + E(rank or '') + '</span>'
                '<div><div class=pc-name>Member pick</div><div class=pc-sub>•••• · ••:•• PT</div></div><span class="side">••••</span></div>'
                '<div class=pc-line>•••• ••.•</div><div class=pc-stats>' + stat_cell('Honest', '••%') + stat_cell('Model', '••%') + stat_cell('Book', '••%') + '</div>'
                '<div class=lock-badge>🔒 Members only</div></article>')
    gap = flt(r.get('gap'))
    gtone = 'pos' if gap is not None and gap > 0 else 'neg' if gap is not None and gap < 0 else ''
    lg = str(r.get('league') or '').upper()
    head = (f'<div class=pc-top>{f"<span class=rank>#{E(rank)}</span>" if rank is not None else ""}'
            f'<div class=pc-who><div class=pc-name>{E(r.get("player") or "—")}</div>'
            f'<div class=pc-sub><span class=lg>{E(lg)}</span> {E(r.get("game") or "")} · {E(pt_time(r.get("start_utc")))}</div></div>{chip(r.get("status"))}</div>')
    line = (f'<div class=pc-line><span class=pc-stat>{E(stat_name(r.get("market")))}</span> <b>{E(line_txt(r.get("line")))}</b>'
            f'{side_pill(r.get("selection"))}</div>')
    stats = ('<div class=pc-stats>' + f'<div class="kv-cell main"><span>{E(r.get("primary_label") or "Honest")}</span>{meter(r.get("primary"))}</div>'
             + stat_cell('Model', pct(r.get('model'), 1)) + stat_cell('Book', pct(r.get('book'), 1)) + stat_cell('Gap pts', pts(gap), gtone) + '</div>')
    foot = f'<div class=pc-foot>{E(r.get("venue") or "")}{" · " + E(r.get("note")) if r.get("note") else ""}</div>' if (r.get('venue') or r.get('note')) else ''
    return f'<article class=pcard>{head}{line}{stats}{foot}</article>'


def sport_nav(base, current, counts=None, extra=''):
    counts = counts or {}
    items = []
    for key, label in SPORTS:
        n = counts.get(key)
        if key != 'all' and counts and not n: continue
        sep = '&' if '?' in base else '?'
        href = base if key == 'all' else f'{base}{sep}sport={key}'
        items.append(f'<a class="{"on" if current == key else ""}" href="{E(href + extra)}">{E(label)}{f" <span>{n}</span>" if n else ""}</a>')
    return '<nav class=sportnav aria-label="Sport">' + ''.join(items) + '</nav>'


def segmented(options, current):
    return '<nav class=segment>' + ''.join(f'<a class="{"on" if k == current else ""}" href="{E(h)}">{E(t)}</a>' for k, h, t in options) + '</nav>'


def kpi(label, value, sub='', tone=''):
    return f'<div class="tile {tone}"><div class=tl>{E(label)}</div><div class=tv>{value}</div><div class=ts>{E(sub)}</div></div>'


def table(heads, rows, num=(), cls='dtable'):
    """Readable table: horizontal scroll with sticky first column on phones."""
    th = ''.join(f'<th class="{"n" if i in num else ""}">{E(h)}</th>' for i, h in enumerate(heads))
    body = ''.join('<tr>' + ''.join(f'<td class="{"n" if i in num else ""}">{c}</td>' for i, c in enumerate(r)) + '</tr>' for r in rows)
    return f'<div class=tw><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def empty(msg):
    return f'<div class="empty">{E(msg)}</div>'


def sparkline(values, w=80, h=22):
    vals = [v for v in (flt(x) for x in values) if v is not None]
    if len(vals) < 2: return ''
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    pts_ = ' '.join(f'{i * (w - 2) / (len(vals) - 1) + 1:.1f},{h - 1 - (v - lo) / span * (h - 2):.1f}' for i, v in enumerate(vals))
    tone = 'up' if vals[-1] > vals[0] else 'down' if vals[-1] < vals[0] else 'flat'
    return f'<svg class="spark {tone}" viewBox="0 0 {w} {h}" width="{w}" height="{h}" aria-hidden=true><polyline points="{pts_}"/></svg>'


def load_json(path, default=None):
    try:
        with open(path) as f: return json.load(f)
    except (OSError, ValueError): return default
