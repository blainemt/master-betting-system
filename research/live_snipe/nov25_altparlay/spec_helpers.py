"""Score exact YES strikes with existing repo models, without certification writes.

Game-only history readers stream one source file at a time to bound memory.
Prices never enter a probability computation. No order/RFQ/placement imports.
"""
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import csv
import gzip
import hashlib
import json
import math
import re
import sys
import unicodedata
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
ROOT = Path('/workspace/master-betting')
sys.path.insert(0, str(ROOT))
# Heavy game-history imports are lazy inside history() so prop-only runs can import helpers.
def calibrate(p,coef):
    a,b=coef;p=max(1e-6,min(1-1e-6,p))
    return 1/(1+math.exp(-(a+b*math.log(p/(1-p)))))

BASE = ROOT / 'research/codex_nov5_spec_alts'
CAP = BASE / 'capture'
DEST = ROOT / 'research/live_snipe/nov5/spec_alts'
PT = ZoneInfo('America/Los_Angeles')
PROPS = {'KXNBAPTS':'player_points', 'KXNBAREB':'player_rebounds',
         'KXNBAAST':'player_assists', 'KXNBA3PT':'player_threes',
         'KXNBAPRA':'player_points_rebounds_assists', 'KXNHLPTS':'player_points',
         'KXNHLSOG':'player_shots_on_goal', 'KXNHLSHOTS':'player_shots_on_goal',
         'KXNFLPASSYDS':'player_pass_yds', 'KXNFLRECYDS':'player_reception_yds',
         'KXNFLRSHYDS':'player_rush_yds', 'KXNFLREC':'player_receptions'}
GAME_SUFFIX = {'GAME':'ML', 'SPREAD':'SPREAD', 'TOTAL':'TOTAL', 'TEAMTOTAL':'TEAM_TOTAL'}

def read(p):
    if p.exists(): return json.loads(p.read_text())
    with gzip.open(str(p)+'.gz','rt') as f: return json.load(f)
def save(p, value):
    p.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')
def dt(x): return datetime.fromisoformat(x.replace('Z', '+00:00'))
def key(x): return ''.join(c.lower() for c in unicodedata.normalize('NFKD', x) if c.isalnum())
def canon(sport, team):
    aliases = {'nba':{'NY':'NYK','SA':'SAS','NO':'NOP','GS':'GSW','UTAH':'UTA','WAS':'WSH'},
               'nhl':{'LA':'LAK','SJ':'SJS','NJ':'NJD','TB':'TBL','UTAH':'UTA'},
               'nfl':{'JAC':'JAX','WSH':'WAS','LA':'LAR'}}
    return aliases[sport].get(team, team)
def kalshi(sport, team):
    return {'nba':{'WSH':'WAS'}, 'nhl':{'LAK':'LA','SJS':'SJ','NJD':'NJ','TBL':'TB'},
            'nfl':{'JAX':'JAC','WSH':'WAS'}}[sport].get(team, team)

def history(sport):
    if sport == 'nba':
        from research.catchup_recovery_2026_11_03.game_models import nba_games
        return nba_games()
    rows = {}
    if sport == 'nhl':
        for folder in ('data/raw/nhl_v2/box', 'data/raw/nhl_box'):
            for p in sorted((ROOT / folder).glob('*.json')):
                d = read(p)
                if d.get('playerByGameStats') and d.get('gameDate') and d.get('gameState') in ('OFF','FINAL'):
                    gid = str(d['id'])
                    rows[gid] = dict(gid=gid, date=d['gameDate'], season=int(gid[:4]),
                        home=d['homeTeam']['abbrev'], away=d['awayTeam']['abbrev'],
                        home_score=d['homeTeam']['score'], away_score=d['awayTeam']['score'])
    else:
        with (ROOT / 'data/raw/nfl_games.csv').open() as f:
            for g in csv.DictReader(f):
                if int(g['season']) < 2020 or not g['home_score'] or not g['away_score']: continue
                rows[g['game_id']] = dict(gid=g['game_id'],date=g['gameday'],season=int(g['season']),
                    home=g['home_team'],away=g['away_team'],home_score=float(g['home_score']),
                    away_score=float(g['away_score']))
    return list(rows.values())

