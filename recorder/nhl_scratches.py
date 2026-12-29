"""NHL gamecenter explicit scratches only; never infer active participation.

The landing summary's gameInfo scratches must join by id to a same-team
play-by-play roster skater. Missing/changed schemas produce no evidence.
"""
from .schedule import utc
from .nhl_lines import team_abbr


def matched_event(game, events, now):
    try:
        start = utc(game['startTimeUTC'])
        matches = [e for e in events if e.get('league') == 'nhl'
                   and utc(e['start_utc']) > now
                   and abs((utc(e['start_utc']) - start).total_seconds()) < 60
                   and all(team_abbr(e.get(side + '_abbr')) ==
                           team_abbr(game.get(side + 'Team', {}).get('abbrev'))
                           and e.get(side + '_abbr') for side in ('home', 'away'))]
        return matches[0] if len(matches) == 1 else None
    except (KeyError, ValueError, TypeError):
        return None


def explicit_scratches(landing, roster, game, event, now, fetched_at):
    try:
        if matched_event(game, [event], max(now, utc(fetched_at))) is None:
            return []
        # A game response must identify the exact scheduled game and both teams.
        for data in (landing, roster):
            if data.get('id') != game.get('id') or data.get('gameState') not in ('FUT', 'PRE'):
                return []
            if any(data.get(side + 'Team', {}).get('id') != game.get(side + 'Team', {}).get('id')
                   for side in ('home', 'away')):
                return []
        info = landing.get('summary', {}).get('gameInfo', {})
        rows = []
        for side in ('home', 'away'):
            team_id = game[side + 'Team']['id']
            if team_id is None:
                continue
            for scratch in info.get(side + 'Team', {}).get('scratches', []):
                pid = scratch.get('id')
                players = [p for p in roster.get('rosterSpots', [])
                           if pid is not None and p.get('playerId') == pid]
                if len(players) != 1:
                    continue
                player = players[0]
                if player.get('teamId') != team_id or player.get('positionCode') not in ('C', 'L', 'R', 'LW', 'RW', 'D', 'F'):
                    continue
                names = [player.get(k, {}).get('default', '').strip() for k in ('firstName', 'lastName')]
                if not all(names):
                    continue
                rows.append(dict(event_id=event['event_id'], team=event[side],
                                 player=' '.join(names), starter=0, status='confirmed'))
        return list({(r['team'], r['player']): r for r in rows}.values())
    except (KeyError, ValueError, TypeError, AttributeError):
        return []
