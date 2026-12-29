"""Dabble full-game player markets allowed by Blaine, 2026-11-25."""
RAW = {
    'nba': {'points': ('points','pts'), 'rebounds': ('rebounds','reb'), 'assists': ('assists','ast'), 'assists_points_rebounds': ('points_rebounds_assists','pts'), 'assists_points': ('points_assists','pts'), 'assists_rebounds': ('rebounds_assists','reb'), 'points_rebounds': ('points_rebounds','pts'), 'three-made': ('threes','pts'), 'double-double': ('double_double','dd'), 'triple-double': ('triple_double','dd'), 'steals': ('steals','stl'), 'blocks': ('blocks','blk'), 'blocks_steals': ('blocks_steals','stl')},
    'nhl': {'shots': ('shots_on_goal','shots'), 'points': ('points','score'), 'assists': ('assists','score'), 'goals': ('goals','score'), 'saves': ('saves','goalie'), 'blocked-shots': ('blocks','bs')},
    'nfl': {'receiving-yards': ('reception_yds','receiving'), 'rushing-yards': ('rush_yds','rushing'), 'receptions': ('receptions','receiving'), 'passing-yards': ('pass_yds','passing'), 'rushing-yards_receiving-yards': ('rush_rec_yds','rushing'), 'passing-yards_rushing-yards': ('pass_rush_yds','passing'), 'sacks': ('sacks','defense'), 'passing-touchdowns': ('pass_tds','passing'), 'rushing-touchdowns': ('rush_tds','rushing'), 'receiving-touchdowns': ('rec_tds','receiving'), 'anytime-touchdown': ('anytime_td','td')},
}
RAW['cfb'] = RAW['nfl']
STATS = {league: {v[0] for v in markets.values()} for league, markets in RAW.items()}

def allowed(league, stat, period=None):
    return period in (None, '', 'full_game') and stat in STATS.get(str(league).lower(), set())
