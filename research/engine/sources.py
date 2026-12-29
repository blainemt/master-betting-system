"""Local read-only adapters and date-batched strength/playing-time state.

Only earlier results enter features. Actual participants are labels, never the
roster selector. Historical inferred rosters are explicitly uncertified.
"""
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from itertools import groupby
from pathlib import Path
import gzip
import hashlib
import json
import math
import sqlite3
import numpy as np
import pandas as pd

from .types import Game, Player, timestamp

ROOT = Path(__file__).resolve().parents[2]
ALIASES = {'GS':'GSW', 'NY':'NYK', 'NO':'NOP', 'SA':'SAS', 'WAS':'WSH',
           'LA':'LAK', 'NJ':'NJD', 'SJ':'SJS', 'TB':'TBL', 'UTAH':'UTA'}
STAT = {'player_points':'points', 'player_rebounds':'rebounds', 'player_assists':'assists',
        'player_threes':'threes', 'player_points_rebounds_assists':'pra', 'player_shots_on_goal':'sog',
        'player_goals':'goals', 'player_saves':'saves', 'player_receptions':'receptions',
        'player_reception_yds':'reception_yds', 'player_receiving_yards':'reception_yds',
        'player_pass_yds':'pass_yds', 'player_rush_yds':'rush_yds', 'player_pass_tds':'pass_tds',
        'player_pass_completions':'pass_completions', 'player_anytime_td':'touchdowns'}


def canon(x):
    return ALIASES.get(str(x), str(x))


def norm(x):
    import unicodedata
    return ''.join(c.lower() for c in unicodedata.normalize('NFKD', str(x)) if c.isalnum())


def read_db(path):
    c = sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA query_only=ON')
    return c


def load_games(root=ROOT):
    games = {s:{} for s in ('nba', 'nhl', 'ncaab', 'nfl', 'cfb')}
    manifest = {}
    def remember(p):
        manifest[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    p = root/'data/nba_factors/team_games.pkl'; remember(p)
    for r in pd.read_pickle(p).itertuples(index=False):
        if not r.home:
            continue
        games['nba'][str(r.gid)] = dict(gid=str(r.gid), sport='nba', date=str(r.date)[:10],
            season=int(r.season), home=canon(r.team), away=canon(r.opp),
            home_score=float(r.pts), away_score=float(r.opp_pts), pace=float(r.pace),
            neutral=bool(r.neutral))
    for directory in ('nhl_box', 'nhl_v2/box'):
        for p in sorted((root/'data/raw'/directory).glob('*.json')):
            d = json.loads(p.read_text())
            if d.get('gameState') not in ('OFF','FINAL') or d.get('gameType') != 2:
                continue
            remember(p)
            games['nhl'][str(d['id'])] = dict(gid=str(d['id']), sport='nhl', date=d['gameDate'],
                season=int(str(d['season'])[:4]), home=canon(d['homeTeam']['abbrev']),
                away=canon(d['awayTeam']['abbrev']), home_score=float(d['homeTeam']['score']),
                away_score=float(d['awayTeam']['score']), start_utc=d['startTimeUTC'])
    # Older boxes were pruned from this workspace; official PBP still has finals.
    for p in sorted((root/'data/raw/nhl_pbp').glob('*.json.gz')):
        with gzip.open(p,'rt') as f:
            d=json.load(f)
        if d.get('gameState') not in ('OFF','FINAL'):
            continue
        remember(p)
        games['nhl'][str(d['id'])]=dict(gid=str(d['id']),sport='nhl',date=d['gameDate'],
            season=int(str(d['season'])[:4]),home=canon(d['homeTeam']['abbrev']),away=canon(d['awayTeam']['abbrev']),
            home_score=float(d['homeTeam']['score']),away_score=float(d['awayTeam']['score']),start_utc=d['startTimeUTC'])
    p = root/'data/cbb/features.parquet'; remember(p)
    for r in pd.read_parquet(p).itertuples(index=False):
        games['ncaab'][str(r.game_id)] = dict(gid=str(r.game_id), sport='ncaab', date=str(r.game_day),
            season=int(r.season), home=str(r.home_id), away=str(r.away_id),
            home_abbr=str(r.home_abbr),away_abbr=str(r.away_abbr),
            home_score=float(r.home_score) if r.final else None, away_score=float(r.away_score) if r.final else None,
            start_utc=r.start_utc.isoformat(), neutral=bool(r.neutral),
            raw_home=(r.raw_total+r.raw_margin)/2, raw_away=(r.raw_total-r.raw_margin)/2,
            predicted_pace=float(r.predicted_tempo), min_games=int(r.min_games))
    p = root/'data/raw/nfl_games.csv'; remember(p)
    for r in pd.read_csv(p).itertuples(index=False):
        if int(r.season) < 2020:
            continue
        games['nfl'][r.game_id] = dict(gid=r.game_id, sport='nfl', date=r.gameday, season=int(r.season),
            home=r.home_team, away=r.away_team,
            home_score=float(r.home_score) if pd.notna(r.home_score) else None,
            away_score=float(r.away_score) if pd.notna(r.away_score) else None,
            neutral=r.location == 'Neutral', posted_spread=float(-r.spread_line) if pd.notna(r.spread_line) else None,
            posted_total=float(r.total_line) if pd.notna(r.total_line) else None)
    p = root/'data/raw/cfb/games.jsonl'; remember(p)
    for line in p.open():
        d = json.loads(line)
        if len(d['teams']) != 2:
            continue
        h = next((t for t in d['teams'] if t['home']), d['teams'][0]); a = next(t for t in d['teams'] if t['id'] != h['id'])
        games['cfb'][d['event']] = dict(gid=d['event'], sport='cfb', date=d['date'], season=d['season'],
            home=str(h['id']), away=str(a['id']), home_score=h['score'] if d['completed'] else None,
            away_score=a['score'] if d['completed'] else None, neutral=d['neutral'], start_utc=d['kickoff'])
    # Recent official finals and schedules are read as labels; never features for their date.
    db = read_db(root/'data/master.db')
    for r in db.execute("SELECT * FROM events WHERE league IN ('nba','nhl')"):
        old = games[r['league']].get(str(r['event_id']), {})
        start = r['start_utc']; day = timestamp(start).astimezone(__import__('zoneinfo').ZoneInfo('America/Los_Angeles')).date().isoformat()
        games[r['league']][str(r['event_id'])] = dict(old, gid=str(r['event_id']), sport=r['league'], date=day,
            season=int(day[:4])-(int(day[5:7])<8), home=canon(r['home_abbr']), away=canon(r['away_abbr']),
            start_utc=start, home_score=r['home_score'] if r['completed'] else None,
            away_score=r['away_score'] if r['completed'] else None)
    db.close()
    for p in sorted((root/'research/gamelines_rebuild_2026_11_04/finals').glob('*nov4.json')):
        sport = {'cbb':'ncaab'}.get(p.stem.split('_')[0], p.stem.split('_')[0]); remember(p)
        for e in json.loads(p.read_text()).get('events', []):
            c = e['competitions'][0]
            if not e['status']['type'].get('completed'):
                continue
            t = {t['homeAway']:t for t in c['competitors']}; gid = str(e['id'])
            if sport == 'ncaab' and gid not in games[sport]:
                continue
            old = games[sport].get(gid, {})
            games[sport][gid] = dict(old, sport=sport, gid=gid, date='2026-11-04', start_utc=e['date'],
                season=int(e['season']['year'])-(sport != 'ncaab'),
                home=str(t['home']['team']['id']) if sport=='ncaab' else canon(t['home']['team']['abbreviation']),
                away=str(t['away']['team']['id']) if sport=='ncaab' else canon(t['away']['team']['abbreviation']),
                home_score=float(t['home']['score']), away_score=float(t['away']['score']))
    return {s:sorted(d.values(), key=lambda g:(g['date'],g['gid'])) for s,d in games.items()}, manifest


def load_players(root=ROOT, college=True, sports=None):
    # Read one sport per evaluator pass; never hold all college/pro panels together.
    sports = set(sports or ('nba', 'nhl', 'ncaab', 'nfl', 'cfb'))
    manifest, records = {}, []
    if sports & {'nba', 'nhl'}:
        from models.props_round_1.data import boxes
        frame, manifest, _ = boxes(root)
        frame = frame[frame.sport.isin(sports)]
    else:
        frame = pd.DataFrame()
    for r in frame.to_dict('records'):
        s = r['sport']; stats = ('points','rebounds','assists','threes') if s=='nba' else ('sog','points')
        rates = {k:float(r[k]) for k in stats if r.get(k) is not None and pd.notna(r[k])}
        records.append(dict(sport=s, gid=str(r['gid']), pid=str(r['pid']), team=canon(r['team_abbr']),
            name=r['name'], date=r['date'], opportunity=r['opportunity'], stats=rates,
            position=r['position'], starter=r['starter']))
    del frame
    # Retained NHL OOF outcome panel supplies SOG/points after box pruning. PBP
    # supplies game/player/team identity. Actual TOI is unavailable here, so the
    # retained prior-only TOI estimate is carried explicitly as an imputation.
    p=root/'models/v2/nhl/artifacts/p0/features.pkl.gz'
    if 'nhl' in sports and p.exists():
        manifest[str(p.relative_to(root))]=hashlib.sha256(p.read_bytes()).hexdigest()
        kept=pd.read_pickle(p)[['gid','pid','date','sog','points','toi_10','asof','defense']]
        lookup={(str(r.gid),str(r.pid)):r for r in kept.itertuples(index=False)}
        existing={(r['sport'],r['gid'],r['pid']) for r in records}
        for path in sorted((root/'data/raw/nhl_pbp').glob('*.json.gz')):
            with gzip.open(path,'rt') as f:
                d=json.load(f)
            teams={d[k]['id']:canon(d[k]['abbrev']) for k in ('homeTeam','awayTeam')}
            for person in d.get('rosterSpots',[]):
                gid,pid=str(d['id']),str(person['playerId']);r=lookup.get((gid,pid))
                if r is None or ('nhl',gid,pid) in existing or r.asof>=r.date:
                    continue
                name=person['firstName']['default']+' '+person['lastName']['default']
                records.append(dict(sport='nhl',gid=gid,pid=pid,team=teams[person['teamId']],name=name,date=r.date,
                    opportunity=float(r.toi_10),stats=dict(sog=float(r.sog),points=float(r.points)),
                    position='D' if r.defense else 'F',starter=False))
                existing.add(('nhl',gid,pid))
    if college and 'ncaab' in sports:
        for p in sorted((root/'data/cbb').glob('player_box_*.parquet')):
            manifest[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
            d = pd.read_parquet(p,columns=['game_id','athlete_id','team_id','athlete_display_name','game_date',
                'minutes','points','rebounds','assists','three_point_field_goals_made','athlete_position_abbreviation','starter'])
            for r in d[(d.minutes>0)&d.athlete_id.notna()].itertuples(index=False):
                stats = {s:float(getattr(r,c)) if pd.notna(getattr(r,c)) else 0. for s,c in
                         [('points','points'),('rebounds','rebounds'),('assists','assists'),('threes','three_point_field_goals_made')]}
                records.append(dict(sport='ncaab', gid=str(r.game_id), pid=str(int(r.athlete_id)), team=str(int(r.team_id)),
                    name=r.athlete_display_name, date=str(r.game_date), opportunity=float(r.minutes), stats=stats,
                    position=str(r.athlete_position_abbreviation), starter=bool(r.starter)))
    for p in sorted((root/'data/raw').glob('nfl_week_*.csv')) if 'nfl' in sports else ():
        manifest[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
        columns=['game_id','player_id','team','player_display_name','position','passing_yards','receiving_yards',
                 'rushing_yards','receptions','passing_tds']
        d = pd.read_csv(p,usecols=lambda c:c in columns,low_memory=False)
        for r in d.to_dict('records'):
            stats = {s:max(0.,float(r.get(c,0) or 0)) for s,c in [('pass_yds','passing_yards'),('reception_yds','receiving_yards'),
                ('rush_yds','rushing_yards'),('receptions','receptions'),('pass_tds','passing_tds')] if pd.notna(r.get(c,0))}
            # Gameday is joined independently from the schedule below.
            records.append(dict(sport='nfl', gid=r['game_id'], pid=r['player_id'], team=r['team'], name=r['player_display_name'],
                date=None, opportunity=60., stats=stats, position=r['position'], starter=r['position']=='QB'))
    # Historical weekly outcome panel: labels only. Do not reuse its market features.
    p = root/'models/v2/nfl/artifacts/p0/features.pkl.gz'
    if 'nfl' in sports and p.exists():
        manifest[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
        assembled = {}
        for r in pd.read_pickle(p).itertuples(index=False):
            key = (str(r.game_id),str(r.player_id))
            value = assembled.setdefault(key, dict(sport='nfl',gid=str(r.game_id),pid=str(r.player_id),
                team=r.team,name=r.player_display_name,date=r.date,opportunity=60.,stats={},position=r.position,starter=r.position=='QB'))
            if r.market in STAT:
                value['stats'][STAT[r.market]] = max(0.,float(r.y))
        existing = {(r['sport'],r['gid'],r['pid']) for r in records}
        records.extend(r for r in assembled.values() if ('nfl',r['gid'],r['pid']) not in existing)
    p = root/'data/raw/cfb/players.jsonl'
    if 'cfb' in sports:
        manifest[str(p.relative_to(root))] = hashlib.sha256(p.read_bytes()).hexdigest()
    for line in p.open() if 'cfb' in sports else ():
        r = json.loads(line)
        stats = {STAT[k]:max(0.,float(v)) for k,v in r.items() if k in STAT and v is not None}
        records.append(dict(sport='cfb', gid=r['event'], pid=r['player_id'], team=str(r['team']), name=r['display'],
            date=r['date'], opportunity=65., stats=stats, position=r['position'], starter=r['position']=='QB'))
    cleaned=[]
    rejected=0
    for r in records:
        # CSVs contain anonymous aggregate/special-team rows with NaN identities.
        if pd.isna(r['pid']) or pd.isna(r['team']) or not str(r['pid']).strip():
            rejected+=1
            continue
        r['pid']=str(r['pid']);r['team']=str(r['team'])
        r['name']='' if pd.isna(r['name']) else str(r['name'])
        cleaned.append(r)
    if rejected:
        print('player labels rejected: missing identity',rejected,flush=True)
    return cleaned, manifest


DEFAULT = {'nba':(100.,112.,11.5,3.), 'nhl':(1.,3.,1.8,.35),
           'ncaab':(68.,105.,11.,5.), 'nfl':(65.,22.,10.,2.), 'cfb':(68.,28.,13.,5.)}
PRIOR_RATES = {'nba':dict(points=.46,rebounds=.18,assists=.11,threes=.05),
               'ncaab':dict(points=.35,rebounds=.16,assists=.075,threes=.04),
               'nhl':dict(sog=.10,points=.025), 'nfl':{}, 'cfb':{}}


class PriorState:
    def __init__(self, sport):
        self.sport = sport; self.teams = defaultdict(lambda: deque(maxlen=60)); self.players = defaultdict(lambda: deque(maxlen=25))
        self.members = defaultdict(set)

    def build(self, row):
        sport = self.sport; pace0, eff0, sd, rating = DEFAULT[sport]
        day = row['date']; previous = []
        states = []
        for team in (row['home'], row['away']):
            h = [r for r in self.teams[team] if r['date'] < day][-60:]
            current = [r for r in h if r['season']==row['season']][-30:]
            old = [r for r in h if r['season']<row['season']][-40:]
            state = {}
            for k,default in [('off',eff0),('def',eff0),('pace',pace0)]:
                vals = [r[k] for r in old if r.get(k) is not None]
                prior = (sum(vals)+20*default)/(len(vals)+20)
                vals = [r[k] for r in current if r.get(k) is not None]
                state[k] = (sum(vals)+20*prior)/(len(vals)+20)
            state['n'] = len(current); states.append(state)
            if h:
                previous.append(h[-1]['date'])
        h,a = states; pace = (h['pace']+a['pace'])/2
        scale = pace/100 if sport in ('nba','ncaab') else 1.
        hca = (1.25 if sport=='nba' else .1 if sport=='nhl' else 1.5)* (not row.get('neutral',False))
        home_mean = max(.2, scale*(h['off']+a['def']-eff0)+hca)
        away_mean = max(.2, scale*(a['off']+h['def']-eff0)-hca)
        if sport == 'ncaab':
            home_mean, away_mean, pace = row['raw_home'], row['raw_away'], row['predicted_pace']
        n = min(h['n'],a['n'])
        players = []
        for team in (row['home'],row['away']):
            for pid in sorted(self.members[team]):
                hh = [r for r in self.players[pid] if r['date'] < day]
                if not hh or hh[-1]['team'] != team or (datetime.fromisoformat(day)-datetime.fromisoformat(hh[-1]['date'])).days > 220:
                    continue
                hist = hh[-25:]; recent = hist[-10:]
                exposure = sum(r['opportunity'] for r in hist)
                opportunity = float(np.mean([r['opportunity'] for r in recent]))
                rates = {k:(sum(r['stats'].get(k,0.) for r in hist)+150*v)/(exposure+150)
                         for k,v in PRIOR_RATES[sport].items()}
                if sport in ('nfl','cfb'):
                    rates = {k:float(np.mean([r['stats'].get(k,0.) for r in recent]))/opportunity
                             for k in ('pass_yds','reception_yds','receptions','rush_yds','pass_tds')}
                starter = np.mean([r['starter'] for r in recent]) > .5
                players.append(Player(str(pid),team,hh[-1]['name'],opportunity,rates,
                    opportunity_sd=max(3.,float(np.std([r['opportunity'] for r in recent]))),
                    rate_cv=max(.08, .45/math.sqrt(len(hist))), starter=bool(starter), position=hh[-1]['position']))
                previous.append(hh[-1]['date'])
        start = row.get('start_utc') or day+'T23:59:00+00:00'
        asof = (timestamp(start)-timedelta(hours=12)).isoformat()
        return Game(str(row['gid']),sport,row['home'],row['away'],start,asof,
            max(previous,default='1900-01-01'),max(.2,float(home_mean)),max(.2,float(away_mean)),tuple(players),
            pace=pace, pace_cv=.035 if sport=='nba' else .07 if sport=='ncaab' else .08,
            rating_sd=rating*(1+10/(n+10)),score_sd=sd,
            context=dict(roster_source='inferred from earlier boxes; unknown scratches; not certified',min_team_games=n,
                         home_abbr=row.get('home_abbr',row['home']),away_abbr=row.get('away_abbr',row['away'])))

    def update(self, row, players):
        if row.get('home_score') is None or row.get('away_score') is None:
            return
        pace = row.get('pace', row.get('predicted_pace'))
        for side,other in [('home','away'),('away','home')]:
            scale = max(pace,1)/100 if pace and self.sport in ('nba','ncaab') else 1.
            self.teams[row[side]].append(dict(date=row['date'],season=row['season'],off=row[side+'_score']/scale,
                **{'def':row[other+'_score']/scale},pace=pace))
        for p in players:
            # Schedule date is authoritative (NBA raw boxes use UTC dates).
            p = dict(p,date=row['date'])
            self.players[p['pid']].append(p); self.members[p['team']].add(p['pid'])


def with_projection(game, payload, as_of=None):
    """Reuse archived production means, keeping prices/calibrated p separate.

    Caller must supply an archive issued by forecast time; never today's roster
    for a past slate. Missing players stay absent from the archived roster.
    """
    as_of = as_of or game.as_of
    if timestamp(payload['generated']) > timestamp(as_of) or payload['date'] != game.start_utc[:10] and payload['date'] != timestamp(game.start_utc).astimezone(__import__('zoneinfo').ZoneInfo('America/Los_Angeles')).date().isoformat():
        raise ValueError('projection not available at issuance or wrong slate')
    original = {p.player_id:p for p in game.players}; players=[]
    for r in payload.get('players',{}).values():
        if str(r.get('event_id')) not in {game.game_id,*game.context.get('event_aliases',[])}:
            continue
        team = canon(r['team'])
        if team not in (game.home,game.away):
            continue
        pid = str(r.get('athlete_id') or r.get('player_id')); old = original.get(pid)
        opportunity = float(r.get('projected_minutes_adjusted') or r.get('projected_minutes') or (old.opportunity if old else 24 if game.sport=='nba' else 18))
        rates={}
        for market,m in r.get('markets',{}).items():
            if market not in STAT:
                continue
            if not m.get('training_cutoff') or m['training_cutoff'] >= game.start_utc[:10]:
                raise ValueError('projection missing prior-only training cutoff')
            if m.get('features_asof') and m['features_asof'] >= game.start_utc[:10]:
                raise ValueError('projection feature leakage')
            rates[STAT[market]] = max(0.,float(m['mean']))/max(opportunity,.01)
        status = r.get('injury_status','').lower()
        prob = 0. if status=='out' else .6 if status=='doubtful' else .85 if status=='questionable' else 1.
        players.append(Player(pid,team,r.get('display',pid),opportunity,rates,
            opportunity_sd=old.opportunity_sd if old else 6.,rate_cv=old.rate_cv if old else .25,
            play_probability=prob,starter=old.starter if old else opportunity>=28,
            position=old.position if old else '',source='timestamped production mean + explicit opportunity uncertainty'))
    if not players:
        raise ValueError('no matching archived players')
    d=game.to_dict(); d['players']=[p.__dict__ for p in players]; d['as_of']=as_of
    d['context']=dict(game.context,projection_asof=payload['generated'],roster_source='archived production roster; heuristic injury play probabilities')
    return Game.from_dict(d)
