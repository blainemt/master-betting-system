"""Tracked accounts (ids resolved 2026-10-21 via X get_users_by_usernames)."""
ACCOUNTS = {
    # NBA
    'UnderdogNBA': ('1448762998840074240', 'nba', 'aggregator'),
    'ShamsCharania': ('178580925', 'nba', 'insider'),
    'ChrisBHaynes': ('57710919', 'nba', 'insider'),
    'TheSteinLine': ('48488561', 'nba', 'insider'),
    'JakeLFischer': ('45425971', 'nba', 'insider'),
    'KeithSmithNBA': ('143629311', 'nba', 'insider'),
    'RotoWireNBA': ('2291803664', 'nba', 'aggregator'),
    'FantasyLabsNBA': ('3444040513', 'nba', 'aggregator'),
    # NHL
    'RotoWireNHL': ('2434140744', 'nhl', 'aggregator'),
    'DailyFaceoff': ('3097954854', 'nhl', 'aggregator'),
    'FantasyLabsNHL': ('3608105233', 'nhl', 'aggregator'),
    'NHLInjuryNews': ('1705644570', 'nhl', 'aggregator'),
    'FriedgeHNIC': ('194439261', 'nhl', 'insider'),
    'PierreVLeBrun': ('119106683', 'nhl', 'insider'),
    # NFL
    'UnderdogNFL': ('1449054490062110725', 'nfl', 'aggregator'),
    'AdamSchefter': ('51263592', 'nfl', 'insider'),
    'RapSheet': ('16403943', 'nfl', 'insider'),
    'TomPelissero': ('36089053', 'nfl', 'insider'),
    'RotoWireNFL': ('2542083714', 'nfl', 'aggregator'),
    'rotoworld_fb': ('20950232', 'nfl', 'aggregator'),
}
BY_ID = {v[0]: (k, v[1], v[2]) for k, v in ACCOUNTS.items()}


def query(sport_group):
    """Search query for one poll; ``sport_group`` is 'nba' or 'nhl_nfl'."""
    sports = ('nba',) if sport_group == 'nba' else ('nhl', 'nfl')
    names = [h for h, (_, s, _) in ACCOUNTS.items() if s in sports]
    return '(' + ' OR '.join('from:' + h for h in names) + ') -is:retweet'
