"""As-of feature feed for the gated matchup terms (engine/matchup_terms.py). NBA only.
Definitions are copied from Matchup Engineer's research/matchup_features (p2_form.form_feats, features.schedule, features.build):
  f_ewm3  = last value of an EWM (halflife=3 games, adjust=False) of the market's stat over the player's PRIOR box scores
            (game date strictly < the pick's game date; DNP/zero-minute games are not in the logs; combo stats need every
            component; needs >= 3 prior games, else None). Stat map: points->pts, rebounds->reb, assists->ast, threes->tpm,
            steals->stl, blocks->blk, and PRA/PR/PA/RA sums.
  b2b     = 1 if the player's team's previous scheduled game was the previous calendar day (rest_days == 0), else 0.
  opp_b2b = same flag for the opponent. Schedule = every ESPN scoreboard event dated >= 2026-10-20 (played or not).
Game date = the ESPN scoreboard file date the event appears in. The player's team = team of his latest prior box score, and must
be one of the event's two teams (else b2b/opp_b2b are None). Nothing here reads a game on or after the pick's game date, and no
database is touched: inputs are the cached files under data/raw/nba_v2 (scoreboard, box, summary) and data/raw/nba_box."""
import glob, json, math, os, time
from datetime import datetime, timedelta

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
RAW = os.path.join(ROOT, 'data', 'raw')
SEASON_START = '2026-10-20'   # features.schedule / p2 filter: regular season only
BOX_START = '2026-10-15'      # build_logs.py: events earlier than this are skipped
HALFLIFE = 3.0
MIN_FORM_GAMES = 3
STAT = {'player_points': ['pts'], 'player_rebounds': ['reb'], 'player_assists': ['ast'], 'player_threes': ['tpm'],
        'player_points_rebounds_assists': ['pts', 'reb', 'ast'], 'player_points_rebounds': ['pts', 'reb'],
        'player_points_assists': ['pts', 'ast'], 'player_rebounds_assists': ['reb', 'ast'],
        'player_steals': ['stl'], 'player_blocks': ['blk']}
FEATURE_KEYS = ('f_ewm3', 'b2b', 'opp_b2b')

def _mk(v):
    try: return float(v)
    except Exception: return None

def _box_players(raw, eid):
    for p in (f'{raw}/nba_v2/box/{eid}.json', f'{raw}/nba_box/{eid}.json'):
        if os.path.exists(p):
            try: return json.load(open(p))['players']
            except Exception: pass
    p = f'{raw}/nba_v2/summary/{eid}.json'
    if os.path.exists(p):
        try: return json.load(open(p)).get('boxscore', {}).get('players')
        except Exception: pass
    return None

class Logs:
    """Parsed schedule + player game logs. Build once per process (see get_logs)."""
    def __init__(self, raw=RAW):
        self.raw = raw; self.events = {}; self.player_games = {}; self.team_games = {}; self.box_events = set()
        for f in sorted(glob.glob(f'{raw}/nba_v2/scoreboard/2026-*.json')):
            d = os.path.basename(f)[:10]
            try: s = json.load(open(f))
            except Exception: continue
            for e in s.get('events', []):
                try:
                    comp = e['competitions'][0]
                    teams = {c['homeAway']: c['team']['abbreviation'] for c in comp['competitors']}
                    self.events[str(e['id'])] = dict(date=d, start=e.get('date'), home=teams.get('home'), away=teams.get('away'))
                except Exception: pass
        for eid, m in self.events.items():
            if m['date'] < BOX_START: continue
            pl = _box_players(raw, eid)
            if not pl: continue
            for tb in pl:
                team = tb['team']['abbreviation']
                st = tb['statistics'][0]; keys = st['keys']
                for a in st['athletes']:
                    if a.get('didNotPlay') or not a.get('stats'): continue
                    s = dict(zip(keys, a['stats']))
                    if not _mk(s.get('minutes')): continue
                    fg3 = s.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted', '0-0').split('-')
                    g = dict(date=m['date'], event_id=eid, team=team, pts=_mk(s.get('points')), reb=_mk(s.get('rebounds')),
                             ast=_mk(s.get('assists')), tpm=_mk(fg3[0]), stl=_mk(s.get('steals')), blk=_mk(s.get('blocks')))
                    self.player_games.setdefault(a['athlete']['displayName'], []).append(g)
                    self.box_events.add(eid)
        for v in self.player_games.values(): v.sort(key=lambda g: g['date'])
        for eid, m in self.events.items():
            if m['date'] < SEASON_START: continue
            for t in (m['home'], m['away']):
                self.team_games.setdefault(t, []).append((m['date'], eid))
        for v in self.team_games.values(): v.sort()

    def prior_team_date(self, team, eid):
        """Date of the team's scheduled game immediately before event eid (None if first game of the schedule)."""
        gl = self.team_games.get(team) or []
        for i, (d, e) in enumerate(gl):
            if e == eid: return gl[i - 1][0] if i else None
        return None

    def is_b2b(self, team, eid):
        d0 = self.events[eid]['date']; p = self.prior_team_date(team, eid)
        if p is None: return 0
        days = (datetime.strptime(d0, '%Y-%m-%d') - datetime.strptime(p, '%Y-%m-%d')).days
        return int(days - 1 == 0)  # rest_days == 0 (features.schedule); first game of the schedule -> rest 3 -> 0

_CACHE = {}

def get_logs(raw=RAW, ttl=300):
    """Process-level cache (rebuilt after ttl seconds or when the scoreboard/box directories change)."""
    sig = tuple(os.path.getmtime(p) if os.path.exists(p) else 0 for p in (f'{raw}/nba_v2/scoreboard', f'{raw}/nba_v2/box', f'{raw}/nba_box'))
    hit = _CACHE.get(raw)
    if hit and hit[1] == sig and time.time() - hit[0] < ttl: return hit[2]
    lg = Logs(raw); _CACHE[raw] = (time.time(), sig, lg); return lg

def ewm_last(values, halflife=HALFLIFE):
    """Last value of pandas Series.ewm(halflife=h, adjust=False).mean() (checked against pandas in tests)."""
    a = 1 - math.exp(math.log(0.5) / halflife); y = None
    for x in values: y = x if y is None else (1 - a) * y + a * x
    return y

def _pt_date(start_utc):
    try:
        t = datetime.fromisoformat(str(start_utc).replace('Z', '+00:00'))
        return (t - timedelta(hours=8)).strftime('%Y-%m-%d')  # only a fallback when the event is not in the schedule; PT ~ UTC-8
    except Exception: return None

def features(player, event_id=None, market=None, start_utc=None, logs=None):
    """As-of features for one NBA pick. Returns dict(f_ewm3, b2b, opp_b2b, n_form, team, opp, asof_date, status, missing_box_games).
    None values mean 'not computable'; matchup_terms treats a missing b2b as 0 and a missing f_ewm3 as 'term unavailable'."""
    lg = logs or get_logs()
    out = dict(f_ewm3=None, b2b=None, opp_b2b=None, n_form=0, team=None, opp=None, asof_date=None, status='ok', missing_box_games=None)
    ev = lg.events.get(str(event_id)) if event_id is not None else None
    asof = ev['date'] if ev else _pt_date(start_utc)
    out['asof_date'] = asof
    if asof is None: out['status'] = 'no game date'; return out
    mk = str(market or '').replace('PROP:', '', 1)
    prior = [g for g in lg.player_games.get(player, []) if g['date'] < asof]   # STRICTLY before the game date
    if mk in STAT and prior:
        cols = STAT[mk]; v = []
        for g in prior:
            xs = [g[c] for c in cols]
            if all(x is not None for x in xs): v.append(sum(xs))
        out['n_form'] = len(v)
        if len(v) >= MIN_FORM_GAMES: out['f_ewm3'] = ewm_last(v)
    if not prior: out['status'] = 'no prior box scores'
    elif mk not in STAT: out['status'] = 'market not in stat map'
    elif out['f_ewm3'] is None: out['status'] = f'form needs >= {MIN_FORM_GAMES} prior games'
    if ev and prior:
        team = prior[-1]['team']
        if team in (ev['home'], ev['away']):
            opp = ev['away'] if team == ev['home'] else ev['home']
            out.update(team=team, opp=opp, b2b=lg.is_b2b(team, str(event_id)), opp_b2b=lg.is_b2b(opp, str(event_id)))
            late = [e for d, e in lg.team_games.get(team, []) if d < asof and e not in lg.box_events]
            out['missing_box_games'] = len(late)
        else:
            out['status'] = (out['status'] + '; ' if out['status'] != 'ok' else '') + 'player team not in event'
    elif not ev:
        out['status'] = (out['status'] + '; ' if out['status'] != 'ok' else '') + 'event not in schedule'
    return out

def _get(row, k):
    try: return row[k]
    except (KeyError, IndexError, TypeError): return None

def features_for_row(row, logs=None):
    """Feature dict for a pick row (dict or sqlite3.Row); None unless it is an NBA player-prop row with a player name."""
    if str(_get(row, 'league') or '').lower() != 'nba' or not _get(row, 'player'): return None
    return features(_get(row, 'player'), _get(row, 'event_id'), _get(row, 'market'), _get(row, 'start_utc'), logs)

def enrich(row, logs=None):
    """Copy of row with f_ewm3 / b2b / opp_b2b filled in (existing non-None values on the row win). Never mutates row."""
    out = dict(row); f = features_for_row(row, logs) or {}
    for k in FEATURE_KEYS:
        if out.get(k) is None and f.get(k) is not None: out[k] = f[k]
    return out
