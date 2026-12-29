#!/usr/bin/env python3
"""CoS-065 Track 1B: PBP autopsy of NHL busted legs. Read-only on research files; no DB access."""
import json, os, re, collections, unicodedata
import pandas as pd
R = '/workspace/master-betting/research'
PBP = R + '/nhl/cos050_cos051_2026-12-22/phys/pbp'
HERE = R + '/nhl_specialist'
MAP = {'LA':'LAK','SJ':'SJS','NJ':'NJD','TB':'TBL'}
def norm(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z]', '', s)

g = pd.read_pickle(R + '/nhl/goalie_features_cache/nhl_games.pkl')
g = g[g.gameId.astype(str).str.startswith('2026')].copy()
g['date'] = g['date'].astype(str).str[:10]
games = {}
for gid, d in g.groupby('gameId'):
    games[(d.date.iloc[0], frozenset(d.team.unique()))] = gid
name2id = {}
for _, r in g[['playerId','name']].drop_duplicates().iterrows():
    name2id.setdefault(norm(r['name']), set()).add(int(r['playerId']))

M = {'JAN':1,'FEB':2,'MAR':3,'APR':4,'MAY':5,'JUN':6,'JUL':7,'AUG':8,'SEP':9,'OCT':10,'NOV':11,'DEC':12}
def parse_event(t):
    p = t.split('-')
    m = re.match(r'(\d\d)([A-Z]{3})(\d\d)([A-Z]+)$', p[1])
    date = f'20{m[1]}-{M[m[2]]:02d}-{int(m[3]):02d}'
    teams = m[4]
    return date, teams

def find_game(date, teams):
    for (d, ts), gid in games.items():
        if d != date: continue
        tl = sorted(ts)
        for i in range(len(tl)):
            for j in range(len(tl)):
                if i == j: continue
                a, b = tl[i], tl[j]
                ka = [k for k,v in MAP.items() if v==a] + [a]
                kb = [k for k,v in MAP.items() if v==b] + [b]
                for x in ka:
                    for y in kb:
                        if x + y == teams: return gid, a, b
    return None, None, None

_cache = {}
def load(gid):
    if gid in _cache: return _cache[gid]
    d = json.load(open(f'{PBP}/{gid}.json'))
    home = d['homeTeam']['abbrev']; away = d['awayTeam']['abbrev']
    hid = d['homeTeam']['id']; aid = d['awayTeam']['id']
    ros = {r['playerId']: r for r in d.get('rosterSpots', [])}
    goals = []
    for p in d['plays']:
        if p.get('typeDescKey') != 'goal': continue
        det = p.get('details', {})
        goals.append(dict(period=p['periodDescriptor']['number'], ptype=p['periodDescriptor'].get('periodType'),
            t=p['timeInPeriod'], sit=p.get('situationCode',''), team=hid and (home if det.get('eventOwnerTeamId')==hid else away),
            scorer=det.get('scoringPlayerId'), a1=det.get('assist1PlayerId'), a2=det.get('assist2PlayerId'),
            goalie=det.get('goalieInNetId'), hs=det.get('homeScore'), as_=det.get('awayScore')))
    out = dict(home=home, away=away, goals=goals, ros=ros, final=(d['awayTeam'].get('score'), d['homeTeam'].get('score')),
               last=(d.get('gameOutcome') or {}).get('lastPeriodType') or d.get('periodDescriptor',{}).get('periodType'))
    _cache[gid] = out
    return out

def strength(goal, team_is_home):
    s = goal['sit']
    if len(s) != 4: return 'ev'
    ag, ask, hsk, hg = int(s[0]), int(s[1]), int(s[2]), int(s[3])
    own_sk, opp_sk = (hsk, ask) if team_is_home else (ask, hsk)
    own_g, opp_g = (hg, ag) if team_is_home else (ag, hg)
    if opp_g == 0: return 'eng_for'      # scored into empty net
    if own_g == 0: return 'eng_against'  # scored while own net empty (rare)
    if own_sk > opp_sk: return 'pp'
    if own_sk < opp_sk: return 'sh'
    return 'ev'

def player_events(G, pid):
    ev = []
    for gl in G['goals']:
        home = G['home']
        if gl['scorer'] == pid: role = 'G'
        elif gl['a1'] == pid: role = 'A1'
        elif gl['a2'] == pid: role = 'A2'
        else: continue
        st = strength(gl, gl['team'] == home)
        ev.append(dict(role=role, st=st, period=gl['period'], ptype=gl['ptype'], t=gl['t'], sit=gl['sit']))
    return ev

def resolve_pid(name, team_hint=None):
    n = norm(name)
    ids = name2id.get(n)
    if ids: return sorted(ids)[0]
    return None
