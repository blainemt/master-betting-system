"""Pure live-game rendering: caller supplies ESPN state and cached candidates only."""
from html import escape
import math
import time
from engine import parlay_rules as rules
from research.live_snipe.live_state import estimate_live_prop, player_state, number


def badge(label, reason=None, ok=False):
    return f'<span class="badge {"ok" if ok else "warn"}" title="{escape(str(reason or label), quote=True)}">{escape(str(label))}</span>'


def failure_chips(reasons):
    labels = [('Model probability', 'Model ≥89%'), ('yes ask', 'Ask ≤90¢'),
              ('exceeds Kalshi', 'Gap ≤15pt'), ('Kalshi mid', 'Mid ≥85%'),
              ('confirmed lineup', 'Starter / lineup'), ('back-to-back', 'Core / rest'),
              ('fouls', 'Fouls ≥4'), ('blowout', 'Blowout'),
              ('one leg per player', '≤1/player'), ('two legs per game', '≤2/game'),
              ('Joint probability', 'Joint ≥10%'), ('EV below', 'EV ≥0')]
    return ' '.join(badge(next((label for key, label in labels if key.lower() in reason.lower()), reason), reason)
                    for reason in dict.fromkeys(reasons))


def fresh(ts, now):
    return number(ts) is not None and 0 <= now - float(ts) <= 60


def rebuild_candidate(row, state, now):
    """Use current state, never a saved scan probability. Stale evidence fails closed."""
    from research.live_snipe.select_combo import to_leg
    ps = player_state(row, state)
    r = dict(row, margin=state.get('margin'), period=state.get('period'),
             blowout_high=state.get('blowout_high'), garbage_time=state.get('garbage_time'),
             fouls=ps.get('fouls'), starter=ps.get('starter'))
    flags = []
    p = None
    try:
        if row.get('kind') == 'game_line':
            r.update(rem_game=state.get('rem_game'), cur=state.get('total') if row.get('stat') == 'KXNBATOTAL' else state.get('lead_home'))
            p = to_leg(r)['p']
        else:
            p, flags = estimate_live_prop(r, state)
    except (ValueError, KeyError, TypeError, ZeroDivisionError):
        flags.append('missing_live_inputs')
    reasons = []
    if not fresh(state.get('fetched_at'), now) or state.get('state') != 'in':
        reasons.append('Live state stale or unavailable'); p = None
    if not fresh(row.get('quote_ts', row.get('scan_ts')), now):
        reasons.append('Cached quote stale or unavailable'); p = None
    ask, bid = number(row.get('ask')), number(row.get('bid'))
    gl = row.get('kind') == 'game_line'
    kind = {'KXNBATOTAL': 'total', 'KXNBASPREAD': 'spread', 'KXNBAGAME': 'ml'}.get(row.get('stat'), 'ml') if gl else 'prop'
    leg = dict(r, live=True, live_p=p, p_model=p, kind=kind, league='nba',
               player=None if gl else row.get('player') or row.get('who'),
               in_lineup=ps.get('starter'), ask=ask,
               mid=(ask + bid) / 2 if ask is not None and bid is not None and 0 <= bid <= ask <= 1 else None,
               total_anchor=gl and kind == 'total')
    reasons += rules.admit(leg)[1]
    reasons += [f'Live risk: {flag}' for flag in flags]
    return leg, reasons


def render_game_context(state):
    """Render optional source evidence without inferring plays or rotations."""
    out = []
    fouls = state.get('team_fouls') or {}
    foul_text = ' · '.join(f'{team}: {fouls[team]:g}' if number(fouls.get(team)) is not None
                           else f'{team}: unavailable' for team in state.get('scores', {}))
    out.append('<div class=gf>Team fouls (box score totals, not quarter bonus): ' + escape(foul_text or 'unavailable') + '</div>')
    out.append('<details open><summary>On-floor unit · reported by feed</summary>')
    players = state.get('players') or {}
    for team in state.get('scores', {}):
        roster = [(name, ps) for name, ps in players.items() if ps.get('team') == team]
        active = [name for name, ps in roster if ps.get('on_floor') is True]
        unknown = any(ps.get('on_floor') is None for _, ps in roster)
        unit = ', '.join(active) if active else 'unavailable; no on-floor players reported'
        if active and (unknown or len(active) != 5):
            unit += ' (partial feed; full unit unavailable)'
        out.append('<div class=gf>' + escape(f'{team}: {unit}') + '</div>')
    out.append('</details>')
    events = state.get('recent_events') or []
    out.append('<details open><summary>Recent scoring / foul / substitution events · newest first</summary>')
    if events:
        out.append('<ol>')
        for event in events:
            period = event.get('period')
            stamp = f'Q{period}' if period is not None and period <= 4 else f'OT{period - 4}' if period is not None else 'Period unavailable'
            stamp += ' ' + str(event.get('clock') or 'clock unavailable')
            out.append('<li>' + escape(f'{stamp} · {event["category"]}: {event["text"]}') + '</li>')
        out.append('</ol>')
    else:
        message = ('No scoring, foul, or substitution events in supplied play-by-play.'
                   if state.get('pbp_available') else 'Play-by-play unavailable in cached ESPN summary; no plays inferred.')
        out.append('<div class="empty sm">' + message + '</div>')
    out.append('</details>')
    return ''.join(out)


def render_live_game(state, candidates=(), now=None):
    now = time.time() if now is None else now
    score = ' · '.join(f'{team} {points}' for team, points in state.get('scores', {}).items())
    chips = [badge('Blowout risk' if state.get('blowout_high') else 'Competitive', ok=not state.get('blowout_high'))]
    if state.get('garbage_time'): chips.append(badge('Garbage time'))
    if not fresh(state.get('fetched_at'), now): chips.append(badge('State stale'))
    ratio = number(state.get('pace_ratio'))
    pace = f'{ratio:.2f}× normal ({(ratio-1)*100:+.1f}%)' if ratio else 'unavailable'
    out = [f'<div class=gf><b>{escape(score)}</b><span>Q{escape(str(state.get("period")))} {escape(str(state.get("clock")))}</span></div>',
           f'<div class=gf>Lead {escape(str(state.get("margin")))} · home lead {escape(str(state.get("lead_home")))} · Pace {pace} (baseline {escape(str(state.get("season_pace", 100)))} poss/48)</div>',
           '<div class=gf>' + ' '.join(chips) + '</div>']
    out.append(render_game_context(state))
    players = sorted(state.get('players', {}).items(), key=lambda item: -(number(item[1].get('mins')) or 0))
    rows = []
    for player, ps in players:
        role = 'Starter' if ps.get('starter') is True else 'Bench' if ps.get('starter') is False else 'Starter unknown'
        floor = 'On floor' if ps.get('on_floor') is True else 'Off floor' if ps.get('on_floor') is False else 'Floor unknown'
        mins = number(ps.get('mins'))
        fouls = ps.get('fouls')
        rows.append(f'<tr><td>{escape(player)}</td><td>{f"{mins:.1f}" if mins is not None else "—"}</td><td>{badge(fouls) if number(fouls) is not None and fouls >= 4 else escape(str(fouls if fouls is not None else "—"))}</td><td>{role} · {floor}</td></tr>')
    out.append('<details open><summary class=muted>Live player minutes / fouls · highest minutes first</summary><div class=tw><table><thead><tr><th>Player</th><th>Minutes</th><th>Fouls</th><th>Rotation</th></tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div>' + ('' if rows else '<div class="empty sm">Player minutes / fouls unavailable in cached box score.</div>') + '</details>')
    injuries = state.get('injuries') or {}
    out.append('<div class="muted tiny">Cached injury notes: ' + (escape(' · '.join(f'{p}: {v}' for p, v in injuries.items())) if injuries else 'none supplied; availability unknown') + '</div>')
    legs = []
    for row in candidates:
        leg, reasons = rebuild_candidate(row, state, now)
        legs.append(leg)
        p, ask = leg.get('live_p'), leg.get('ask')
        model = f'{p:.1%}' if p is not None else 'unavailable'
        price = f'{ask*100:.1f}¢' if ask is not None else 'unavailable'
        gap = f'{(p-ask)*100:+.1f}pt' if p is not None and ask is not None else '—'
        title = ' '.join(str(row.get(k) or '') for k in ('player', 'who', 'stat', 'strike', 'side'))
        out.append(f'<div class=gf><span>{escape(title)}</span><span>Model {model} · Kalshi ask {price} · gap {gap}</span></div><div class=gf>' + (failure_chips(reasons) if reasons else badge('Passes leg rules', ok=True)) + '</div>')
    if legs:
        reasons = rules.combo_reasons(legs)
        metrics = '<p>Joint Model unavailable: missing fresh Model % for one or more legs.</p>'
        if all(number(leg.get('live_p')) is not None for leg in legs):
            joint = math.prod(leg['live_p'] for leg in legs)
            metrics = f'<p>Joint Model {joint:.1%} (independent-product heuristic)</p>'
            if all(number(leg.get('ask')) is not None and 0 < leg['ask'] <= 1 for leg in legs):
                quote = rules.quote_estimate([leg['ask'] for leg in legs])['est_quote']
                metrics += f'<p>Estimated quote {quote:.1%} · EV/$ {joint/quote-1:+.3f}</p>'
        out.append('<details><summary>Paper combo preview · displayed candidates together · ticket rules</summary><p class="muted tiny">Hypothetical candidate set; not your selected slip. ≤1/player · ≤2/game · joint ≥10% · EV ≥0 at estimated quote. Metrics do not override failures; joint/EV rule gates run after leg gates pass.</p>' + metrics + (failure_chips(reasons) if reasons else badge('Passes ticket rules', ok=True)) + '</details>')
    else:
        out.append('<div class="empty sm">No cached live candidates for this game.</div>')
    out.append('<p class="muted tiny">Heuristic live Model %, not newly calibrated. Quotes cached; refresh before any decision.</p>')
    return ''.join(out)



def render_period_panel(league, quotes=()):
    """Cached quote evidence only; no full-game probability transformations."""
    from period_markets import period_availability
    periods = period_availability(league, quotes)
    chips = [badge(f"{row['period']} · {row['status']}",
                   f"{row['quote_count']} stored quote(s); period model unavailable; freshness unverified")
             for row in periods]
    return ('<details open><summary>Period markets · cached availability</summary><div class=gf>'
            + ' '.join(chips) + '</div><div class="empty sm">'
            + ('Period model probabilities unavailable; no validated full-game transform. '
               'Stored quotes are not verified current offers. MLB F5 is deferred to next season.'
               if periods else 'Unsupported league; no period markets configured.')
            + '</div></details>')


def game_detail(a, event_id):
    """On-demand stored lines and, only while in progress, the live panel."""
    import request_data
    @request_data.scoped
    def render():
        with a.db() as c:
            event = c.execute('SELECT * FROM events WHERE event_id=?', (event_id,)).fetchone()
            if event is None:
                return a.page('Game', '<div class=empty>Unknown game</div>')
            quotes = c.execute('SELECT market, price FROM quotes WHERE event_id=?', (event_id,)).fetchall()
            panel = render_period_panel(event['league'], quotes)
            return a.page('Game lines', a.game_card(c, event, full=True) + panel, 'games')
    return render()
