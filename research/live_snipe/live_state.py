"""Read-only ESPN NBA state and heuristic live props; no order or news requests.

Cache is process-local, serialized, and limited to one summary/event/15 seconds.
Pace uses box possessions vs a supplied season baseline (100 fallback), not scoring pace.
Injury evidence is accepted only from an already cached caller snapshot.
"""
import json
import math
import threading
import time
import unicodedata
import urllib.request
from statistics import NormalDist
from research.model_v2.live_v2 import prop_v2

FIX = {'GS': 'GSW', 'SA': 'SAS', 'NY': 'NYK', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS'}
_CACHE = {}
_LOCK = threading.Lock()


def number(value):
    try:
        n = float(value)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError):
        return None


def name(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value)).casefold() if c.isalnum())


def minutes(value):
    if ':' in str(value):
        m, s = str(value).split(':')
        return float(m) + float(s) / 60
    return number(value)


def recent_events(plays, limit=12):
    """Keep source text only; ESPN summary plays are in chronological order."""
    events = []
    for play in plays:
        text = str(play.get('text') or '').strip()
        kind = str((play.get('type') or {}).get('text') or '').lower()
        if not text:
            continue
        category = ('scoring' if play.get('scoringPlay') is True else
                    'foul' if 'foul' in kind or 'foul' in text.lower() else
                    'substitution' if 'substitution' in kind or 'enters the game' in text.lower()
                    or 'substitution' in text.lower() else None)
        if category:
            events.append(dict(text=text, category=category,
                               period=(play.get('period') or {}).get('number'),
                               clock=(play.get('clock') or {}).get('displayValue'),
                               home_score=number(play.get('homeScore')),
                               away_score=number(play.get('awayScore'))))
    return events[-limit:][::-1]


def parse_summary(data, fetched_at, season_pace=100, cached_injuries=None):
    comp = data['header']['competitions'][0]
    status = comp['status']
    period = int(status.get('period') or 0)
    clock = status.get('displayClock') or '0:00'
    left = minutes(clock)
    if left is None or period < 1:
        raise ValueError('Missing live clock')
    elapsed = (period - 1) * 12 + 12 - left if period <= 4 else 48 + (period - 5) * 5 + 5 - left
    remaining = max(0, (4 - period) * 12 + left) if period <= 4 else left
    scores = {FIX.get(c['team']['abbreviation'], c['team']['abbreviation']): int(c.get('score') or 0) for c in comp['competitors']}
    home = next(FIX.get(c['team']['abbreviation'], c['team']['abbreviation']) for c in comp['competitors'] if c['homeAway'] == 'home')
    lead = scores[home] * 2 - sum(scores.values())
    players = {}
    aliases = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'steals': 'stl', 'blocks': 'blk', 'turnovers': 'tov'}
    for team in data.get('boxscore', {}).get('players', []):
        abbreviation = team.get('team', {}).get('abbreviation')
        team_name = FIX.get(abbreviation, abbreviation)
        for group in team.get('statistics', []):
            for athlete in group.get('athletes', []):
                raw = dict(zip(group.get('keys', []), athlete.get('stats', [])))
                stats = {alias: number(raw.get(key)) for key, alias in aliases.items()}
                threes = raw.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted', '')
                stats.update(team=team_name, tpm=number(str(threes).split('-')[0]), mins=minutes(raw.get('minutes')),
                             fouls=number(raw.get('fouls')), starter=athlete.get('starter'),
                             on_floor=athlete.get('active') if isinstance(athlete.get('active'), bool) else None)
                stats['pra'] = sum(stats[k] for k in ('pts', 'reb', 'ast')) if all(stats[k] is not None for k in ('pts', 'reb', 'ast')) else None
                players[athlete['athlete']['displayName']] = stats
    possessions = []
    team_fouls = {}
    for team in data.get('boxscore', {}).get('teams', []):
        raw = {s['name']: s.get('displayValue') for s in team.get('statistics', [])}
        abbreviation = team.get('team', {}).get('abbreviation')
        if abbreviation:
            team_fouls[FIX.get(abbreviation, abbreviation)] = number(raw.get('fouls'))
        def attempts(k):
            return number(str(raw.get(k, '')).split('-')[-1])
        vals = [attempts('fieldGoalsMade-fieldGoalsAttempted'), attempts('freeThrowsMade-freeThrowsAttempted'), number(raw.get('offensiveRebounds')), number(raw.get('turnovers'))]
        if all(v is not None for v in vals):
            possessions.append(vals[0] + .44 * vals[1] - vals[2] + vals[3])
    pace = sum(possessions) / len(possessions) * 48 / elapsed if possessions and elapsed > 0 else None
    late_plays = [p for p in data.get('plays', []) if (p.get('period') or {}).get('number', 0) >= 4]
    sustained = len(late_plays) >= 5 and all(abs((number(p.get('homeScore')) or 0) - (number(p.get('awayScore')) or 0)) >= 20 for p in late_plays[-5:])
    blowout = abs(lead) >= 20 or (period >= 3 and abs(lead) >= 15)
    garbage = period >= 4 and remaining <= 6 and abs(lead) >= 20 and sustained
    return dict(fetched_at=fetched_at, state=status['type']['state'], period=period, clock=clock,
                scores=scores, lead_home=lead, margin=abs(lead), total=sum(scores.values()),
                rem_game=remaining, elapsed=elapsed, players=players, pace=pace,
                season_pace=season_pace, pace_ratio=pace / season_pace if pace and season_pace else None,
                blowout_high=blowout, garbage_time=garbage, injuries=cached_injuries or {},
                team_fouls=team_fouls, recent_events=recent_events(data.get('plays') or []),
                pbp_available=bool(data.get('plays')))


def _get(url):
    with urllib.request.urlopen(url, timeout=10) as response:
        return json.load(response)


def fetch_live_state(event_id, get=None, clock=time.time):
    event_id = str(event_id)
    if not event_id.isdigit():
        raise ValueError('ESPN event ID must be numeric')
    getter = get or _get
    key = (event_id, getter)
    with _LOCK:
        saved = _CACHE.get(key)
        now = clock()
        if saved and 0 <= now - saved['fetched_at'] < 15:
            return saved
        # Stamp request start, so a slow response cannot look newer than its inputs.
        result = parse_summary(getter('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=' + event_id), now)
        _CACHE[key] = result
        return result


def player_state(row, state):
    wanted = name(row.get('player') or row.get('who'))
    return next((p for n, p in state.get('players', {}).items() if name(n) == wanted), {})


def estimate_live_prop(row, state):
    """Return (selected-side probability, flags). Missing evidence returns None.

    Remaining minutes follow observed rotation share, optionally anchored by expected_minutes.
    Rates shrink toward supplied per-minute prior; without one use current box rate.
    This heuristic is not a newly calibrated model; retain every parlay admission gate.
    """
    flags = [k for k in ('blowout_high', 'garbage_time') if state.get(k)]
    p = player_state(row, state)
    stat = {'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'threes': 'tpm'}.get(row.get('stat'), row.get('stat'))
    cur, strike, played = p.get(stat), number(row.get('strike')), p.get('mins')
    if state.get('state') != 'in' or cur is None or strike is None or played is None or not state.get('elapsed'):
        return None, flags + ['missing_live_inputs']
    if p.get('fouls') is None or p.get('starter') is None:
        return None, flags + ['missing_lineup_or_fouls']
    if p['fouls'] >= 4:
        flags.append('foul_trouble')
    injury = state.get('injuries', {}).get(row.get('player') or row.get('who'))
    if injury:
        flags.append('cached_injury')
    elapsed, remaining = state['elapsed'], state['rem_game']
    expected = number(row.get('expected_minutes'))
    rem_minutes = min(remaining, max(0, expected - played) if expected is not None else remaining * min(1, played / elapsed))
    if flags:
        rem_minutes *= .5
    prior = number(row.get('rate_per_min'))
    if played <= 0 and prior is None:
        return None, flags + ['missing_rate']
    rate = (cur + 8 * prior) / (played + 8) if prior is not None else cur / played
    rate *= min(1.15, max(.85, state.get('pace_ratio') or 1))
    mu = max(0, rate * rem_minutes)
    # Integer counting stats: YES means >= ceil(strike), matching scan market strikes.
    need = math.ceil(strike) - cur
    yes = 1.0 if need <= 0 else (0.0 if mu == 0 else 1 - NormalDist().cdf((need - .5 - mu) / math.sqrt(max(1, mu * 1.3))))
    selected = 1 - yes if row.get('side') == 'no' else yes
    ask, bid = number(row.get('ask')), number(row.get('bid'))
    if ask is None or bid is None or not 0 <= bid <= ask <= 1:
        return None, flags + ['missing_live_mid']
    return prop_v2(selected, (ask + bid) / 2), flags
