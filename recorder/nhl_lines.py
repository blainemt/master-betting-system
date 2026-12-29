"""Conservative parsing of published RotoWire NHL lineup lists.

Roster presence and projected lines are never confirmation. A list's explicit
confirmation label applies only to its named skaters, never to unlisted players.
"""
import re
from datetime import datetime
from html import unescape
from html.parser import HTMLParser
from zoneinfo import ZoneInfo
from .schedule import utc


def team_abbr(value):
    # RotoWire and ESPN use different abbreviations for these franchises.
    return {'NJD': 'NJ', 'LAK': 'LA', 'SJS': 'SJ', 'TBL': 'TB'}.get(value, value)


class _LineStatus(HTMLParser):
    """Read visible, explicitly scoped status labels, including nested markup."""

    def __init__(self, watch=False):
        super().__init__()
        self.watch = watch
        self.stack = []
        self.labels = []

    def handle_starttag(self, tag, attrs):
        if tag in ('br', 'hr', 'img', 'input', 'meta', 'link', 'wbr'):
            return
        classes = set(dict(attrs).get('class', '').split())
        self.stack.append((tag, classes, []))

    def handle_data(self, data):
        if any(tag in ('script', 'style') for tag, _, _ in self.stack):
            return
        for _, _, parts in self.stack:
            parts.append(data)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1][0] != tag:
            return  # Unbalanced status elements never authorize confirmation.
        _, classes, parts = self.stack.pop()
        if 'lineup__status' in classes or (self.watch and classes.intersection(
                {'is-confirmed', 'is-expected', 'is-projected', 'is-unconfirmed'})):
            self.labels.append((classes, ' '.join(''.join(parts).split())))


def status_markup(body):
    """Describe observed status labels for receipt comparison, not confirmation.

    Includes goalie labels deliberately: a changed fingerprint calls for review,
    while published_lines remains the authority for scoped skater evidence.
    """
    parser = _LineStatus(watch=True)
    parser.feed(body)
    return [dict(classes=sorted(classes), label=label)
            for classes, label in parser.labels]


def _active_heading(heading):
    return bool(re.fullmatch(
        r'POWER PLAY #\d+|FORWARDS|FORWARD LINES|DEFENSE|DEFENCE|'
        r'DEFENSIVE PAIRINGS|DEFENSE PAIRINGS|DEFENCE PAIRINGS', heading, re.I))


def _confirmed_skater_lines(listing, position=None):
    # A player-row marker cannot authorize team participation. Neither can a
    # label under injuries, scratches, bench, or an unknown section heading.
    inactive = False
    section_group = None
    player_group = 'defense' if position in ('D', 'LD', 'RD') else 'forward'

    def status_row(match):
        nonlocal inactive, section_group
        attrs, item = match.groups()
        if re.search(r'\blineup__title\b', attrs):
            heading = unescape(re.sub(r'<[^>]+>', '', item)).strip()
            inactive = not _active_heading(heading)
            section_group = ('forward' if heading.upper() in ('FORWARDS', 'FORWARD LINES')
                             else 'defense' if re.match(r'DEFEN', heading, re.I) else None)
        if section_group is not None and section_group != player_group:
            return ''
        if inactive or re.search(r'lineup__pos\b|/hockey/player/', item):
            return ''
        return match[0]
    listing = re.sub(r'<li\b([^>]*)>(.*?)</li>', status_row, listing, flags=re.S)
    parser = _LineStatus()
    parser.feed(listing)
    scopes = {
        'Lines': None, 'Lineup': None, 'Skater Lines': None,
        'Forward Lines': 'forward', 'Forwards': 'forward',
        'Defense Pairings': 'defense', 'Defence Pairings': 'defense',
        'Defensive Pairings': 'defense', 'Defense Lines': 'defense',
        'Defence Lines': 'defense',
    }
    relevant = []
    for classes, label in parser.labels:
        for scope, group in scopes.items():
            match = re.fullmatch(
                rf'(Confirmed|Expected|Projected|Unconfirmed) {scope}|'
                rf'{scope} (Confirmed|Expected|Projected|Unconfirmed)', label, re.I)
            if match and (group is None or group == player_group):
                relevant.append((classes, next(v for v in match.groups() if v).lower()))
    return bool(relevant) and all(
        status == 'confirmed' and 'is-confirmed' in classes
        and not classes.intersection({'is-expected', 'is-projected', 'is-unconfirmed'})
        for classes, status in relevant)


def published_lines(body, events, now, fetched_at):
    day = re.search(r'data-gamedate="(\d{4}-\d{2}-\d{2})"', body)
    eastern = ZoneInfo('America/New_York')
    if day:
        game_day = datetime.strptime(day[1], '%Y-%m-%d').date()
    elif re.search(r'<a\b[^>]*class="filter-link is-selected"[^>]*href="/hockey/nhl-lineups\.php"[^>]*data-val="Today"[^>]*>\s*Today\s*</a>', body):
        # The current page has no absolute date. Only its selected Today filter
        # authorizes using the receipt's Eastern date; never infer from events.
        game_day = utc(fetched_at).astimezone(eastern).date()
    else:
        return []
    rows = []
    for game in re.split(r'<div class="lineup is-nhl"[^>]*>', body)[1:]:
        abbr = re.findall(r'class="lineup__abbr">([^<]+)<', game)
        clock = re.search(r'class="lineup__time">(\d+:\d+ [AP]M) ET<', game)
        if len(abbr) != 2 or not clock:
            continue
        start = datetime.combine(game_day,
                                 datetime.strptime(clock[1], '%I:%M %p').time(),
                                 ZoneInfo('America/New_York'))
        matches = [e for e in events if e.get('league') == 'nhl'
                   and team_abbr(e.get('away_abbr')) == team_abbr(abbr[0])
                   and team_abbr(e.get('home_abbr')) == team_abbr(abbr[1])
                   and abs((utc(e['start_utc']) - start).total_seconds()) < 1800
                   and utc(e['start_utc']) > max(now, utc(fetched_at))]
        if len(matches) != 1:
            continue
        event = matches[0]
        for side, listing in re.findall(r'<ul class="lineup__list is-(visit|home)">(.*?)</ul>', game, re.S):
            # Confirmation is scoped to the named team and position group.
            statuses = {p: ('confirmed' if _confirmed_skater_lines(listing, p) else 'projected')
                        for p in ('C', 'D')}
            # Injury/bench sections are not the published active lines.
            players = {}
            inactive_section = False
            for attrs, item in re.findall(r'<li\b([^>]*)>(.*?)</li>', listing, re.S):
                if re.search(r'\blineup__title\b', attrs):
                    heading = unescape(re.sub(r'<[^>]+>', '', item)).strip()
                    # Only known active headings introduce published skater groups.
                    inactive_section = not _active_heading(heading)
                    continue
                if inactive_section or re.search(r'\blineup__inj\b', item):
                    continue
                position = re.search(r'class="lineup__pos">\s*([^<]+)', item)
                if not position or position[1].strip() not in ('C', 'LW', 'RW', 'W', 'F', 'D', 'LD', 'RD'):
                    continue
                names = re.findall(r'<a\b[^>]*title="([^"]+)"[^>]*href="/hockey/player/[^>]+>', item)
                if len(names) != 1:
                    continue
                name = unescape(names[0]).strip()
                status = statuses['D' if position[1].strip() in ('D', 'LD', 'RD') else 'C']
                if name:
                    players[name] = dict(event_id=event['event_id'],
                                         team=event['home' if side == 'home' else 'away'],
                                         player=name, starter=1, status=status)
            # Only an explicit scratch label is negative participation evidence;
            # injury labels such as out/questionable are not scratch confirmation.
            conflicts = set()
            for item in re.findall(r'<li\b[^>]*>(.*?)</li>', listing, re.S):
                if not re.search(r'lineup__inj[^>]*>\s*(?:Scratch|Scratched|Healthy Scratch)\s*<', item, re.I):
                    continue
                names = re.findall(r'<a\b[^>]*title="([^"]+)"[^>]*href="/hockey/player/[^>]+>', item)
                if len(names) == 1 and unescape(names[0]).strip():
                    name = unescape(names[0]).strip()
                    # Conflicting active/scratched evidence invalidates this player.
                    if name in players and players[name]['starter']:
                        players.pop(name)
                        conflicts.add(name)
                    elif name not in conflicts:
                        players[name] = dict(event_id=event['event_id'],
                                             team=event['home' if side == 'home' else 'away'],
                                             player=name, starter=0, status='confirmed')
            rows.extend(players.values())
    return rows
