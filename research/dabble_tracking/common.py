import re
MARKETS = [
    (r'anytime td', 'anytime_td'), (r'rush tds?', 'rush_tds'), (r'pass tds?', 'pass_tds'), (r'rec(eiving)? tds?', 'rec_tds'),
    (r'^pra$|points_rebounds_assists|pts\+reb\+ast', 'points_rebounds_assists'),
    (r'3pm|threes', 'threes'), (r'^sog$|shots[ _]on[ _]goal', 'shots_on_goal'),
    (r'rush(ing)?[ _]y(ar)?ds', 'rush_yds'), (r'rec(eption|eiving)?[ _]y(ar)?ds', 'reception_yds'), (r'pass(ing)?[ _]y(ar)?ds', 'pass_yds'),
    (r'receptions', 'receptions'), (r'^reb|rebounds', 'rebounds'), (r'^ast|assists', 'assists'),
    (r'^pts$|^points$', 'points'), (r'blocks', 'blocks'), (r'steals', 'steals'), (r'saves', 'saves'), (r'goals', 'goals'),
]
def norm_market(s):
    s = s.strip().lower().removeprefix('prop:').removeprefix('player_')
    canonical = {name for _, name in MARKETS} | {'points_assists', 'points_rebounds', 'rebounds_assists', 'blocks_steals', 'rush_rec_yds', 'pass_rush_yds'}
    if s in canonical: return s
    # 2026-11-15: full-board Dabble slips log raw Dabble market keys (e.g. PROP:player_sacks,
    # PROP:player_anytime_touchdown); without these aliases enrich() raised ValueError and the
    # nightly Dabble grade stage crashed on the whole slips/ directory.
    alias = {'anytime_touchdown': 'anytime_td', 'rushing_touchdowns': 'rush_tds', 'receiving_touchdowns': 'rec_tds',
             'passing_touchdowns': 'pass_tds', 'sacks': 'sacks', 'double_double': 'double_double',
             'triple_double': 'triple_double'}
    if s.replace('-', '_') in alias: return alias[s.replace('-', '_')]
    # CoS-034 (Bugs, Dec 16 2026): Dec 11 slip files 1142_A/1142_B store the Dabble feed stat keys
    # 'shots' (NHL, stat_label 'shots on goal'), 'three-made' (NBA), 'assists_points' and
    # 'assists_rebounds'. The nightly grader turns stat into 'PROP:player_<stat>'; 'shots' and
    # 'three-made' raised ValueError and aborted the whole run, while the assists_* combos fell
    # through to the single-stat regexes ('assists' / 'rebounds') and would grade the wrong stat.
    feed_alias = {'shots': 'shots_on_goal', 'three_made': 'threes',
                  'assists_points': 'points_assists', 'assists_rebounds': 'rebounds_assists'}
    if s.replace('-', '_') in feed_alias: return feed_alias[s.replace('-', '_')]
    for pat, name in MARKETS:
        if re.search(pat, s): return name
    raise ValueError(f'unknown market {s!r}')
def side_of(s):
    s = s.strip().lower()
    if s in ('less', 'under', 'no'): return 'less'
    if s in ('more', 'over', 'yes'): return 'more'
    raise ValueError(s)
