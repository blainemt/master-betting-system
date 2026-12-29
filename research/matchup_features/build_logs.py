"""Build 2026-27 NBA player-game and team-game logs from cached ESPN box/summary JSON (no network).
Game date = the ESPN scoreboard file the event appears in (US calendar date)."""
import json, os, glob
import pandas as pd
R = '/workspace/master-betting/data/raw'
OUT = '/workspace/master-betting/research/matchup_features'
# event -> date, home/away, start
ev = {}
for f in sorted(glob.glob(f'{R}/nba_v2/scoreboard/2026-*.json')):
    d = os.path.basename(f)[:10]
    try: s = json.load(open(f))
    except Exception: continue
    for e in s.get('events', []):
        try:
            comp = e['competitions'][0]
            st = comp.get('status', {}).get('type', {}).get('completed')
            teams = {c['homeAway']: c['team']['abbreviation'] for c in comp['competitors']}
            venue = comp.get('venue', {}).get('address', {}).get('city')
            stype = e.get('season', {}).get('type')
            ev[e['id']] = dict(date=d, start=e['date'], home=teams.get('home'), away=teams.get('away'), city=venue, stype=stype)
        except Exception: pass
def box_players(eid):
    for p in (f'{R}/nba_v2/box/{eid}.json', f'{R}/nba_box/{eid}.json'):
        if os.path.exists(p):
            try: return json.load(open(p))['players']
            except Exception: pass
    p = f'{R}/nba_v2/summary/{eid}.json'
    if os.path.exists(p):
        try:
            d = json.load(open(p)); return d.get('boxscore', {}).get('players')
        except Exception: pass
    return None
def mk(v):
    try: return float(v)
    except Exception: return None
rows = []
for eid, m in ev.items():
    if m['date'] < '2026-10-15': continue  # regular season only (preseason excluded)
    pl = box_players(eid)
    if not pl: continue
    for tb in pl:
        team = tb['team']['abbreviation']
        opp = m['away'] if team == m['home'] else m['home']
        st = tb['statistics'][0]; keys = st['keys']
        for a in st['athletes']:
            if a.get('didNotPlay') or not a.get('stats'): continue
            s = dict(zip(keys, a['stats']))
            mins = mk(s.get('minutes'))
            if not mins: continue
            fg3 = s.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted', '0-0').split('-')
            fg = s.get('fieldGoalsMade-fieldGoalsAttempted', '0-0').split('-')
            ft = s.get('freeThrowsMade-freeThrowsAttempted', '0-0').split('-')
            rows.append(dict(event_id=eid, date=m['date'], start=m['start'], team=team, opp=opp, home=int(team == m['home']),
                city=m['city'], pid=a['athlete']['id'], name=a['athlete']['displayName'],
                pos=(a['athlete'].get('position') or {}).get('abbreviation'), starter=int(bool(a.get('starter'))),
                min=mins, pts=mk(s.get('points')), reb=mk(s.get('rebounds')), ast=mk(s.get('assists')),
                tpm=mk(fg3[0]), tpa=mk(fg3[1]), fgm=mk(fg[0]), fga=mk(fg[1]), ftm=mk(ft[0]), fta=mk(ft[1]),
                oreb=mk(s.get('offensiveRebounds')), tov=mk(s.get('turnovers')), stl=mk(s.get('steals')), blk=mk(s.get('blocks'))))
pg = pd.DataFrame(rows)
pg.to_pickle(f'{OUT}/scratch_player_games.pkl')
evdf = pd.DataFrame([dict(event_id=k, **v) for k, v in ev.items()])
evdf.to_pickle(f'{OUT}/scratch_events.pkl')
print('events', len(evdf), 'with box', pg.event_id.nunique(), 'player-games', len(pg), pg.date.min(), pg.date.max())
print(pg.pos.value_counts())
