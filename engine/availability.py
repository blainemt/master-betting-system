"""Injury / availability adjustments for game-line models (NBA players, NHL goalies).

NBA: a player's 'value' is his mean points over his last <=10 appearances in the team's last 15 games, counted only
if he played >=3 of the team's last 10 games with mean minutes >=12 (i.e. he is baked into the team's recent form).
Lost value L(team) = sum of values of absent players. Mean adjustment (points):
    home_mu += a*L_home + b*L_away ;  away_mu += a*L_away + b*L_home
with (a, b) fitted on past seasons (data/engine/availability_v1.json). Absent = official report Out/Doubtful pregame.

NHL: goalie adjustment. Starter quality q = shrunk (prior save% - league save%) * 28 shots (goals saved per game).
Team baseline = shots-weighted mean q of the team's starters over its last 10 games. Opponent mean goals
    += k * (baseline_q - starter_q)   with k fitted on past seasons.
Pure functions + loaders; no network, no betting."""
import glob, json, re, unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARAMS = ROOT / 'data/engine/availability_v1.json'
WINDOW_DAYS = 40  # same-season recency; stops last season's departed players counting as absent
NBA_ALIAS = {'NY': 'NYK', 'SA': 'SAS', 'NO': 'NOP', 'GS': 'GSW', 'UTAH': 'UTA', 'WAS': 'WSH'}
NHL_ALIAS = {'LA': 'LAK', 'SJ': 'SJS', 'NJ': 'NJD', 'TB': 'TBL', 'UTAH': 'UTA'}


def norm(name):
    s = ''.join(c for c in unicodedata.normalize('NFKD', name or '') if not unicodedata.combining(c)).lower()
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b\.?', '', s)
    return ''.join(c for c in s if c.isalnum())


def nba_team(abbr):
    return NBA_ALIAS.get(abbr, abbr)


# ---------------- NBA ----------------
def nba_box_logs(paths=None):
    """gid -> {date, teams: {TEAM: {player_norm: (minutes, points)}}} for players with minutes > 0."""
    paths = paths or sorted(glob.glob(str(ROOT / 'data/raw/nba_v2/box/*.json'))) + sorted(glob.glob(str(ROOT / 'data/raw/nba_box/*.json')))
    games = {}
    for p in paths:
        d = json.load(open(p)); gid = str(d.get('id'))
        if gid in games or not d.get('date'): continue
        teams = {}
        for t in d.get('players', []):
            ab = nba_team((t.get('team') or {}).get('abbreviation'))
            pl = {}
            for st in t.get('statistics', [])[:1]:
                keys = st.get('keys', [])
                for a in st.get('athletes', []):
                    v = dict(zip(keys, a.get('stats') or []))
                    try: mins = float(str(v.get('minutes') or '0').split(':')[0]); pts = float(v.get('points') or 0)
                    except ValueError: continue
                    if not a.get('didNotPlay') and mins > 0:
                        pl[norm((a.get('athlete') or {}).get('displayName', ''))] = (mins, pts)
            teams[ab] = pl
        if len(teams) == 2: games[gid] = dict(date=d['date'][:10], teams=teams)
    return games


class NBAValues:
    """Chronological per-team logs; values(team, before_date) uses only games strictly earlier."""
    def __init__(self, logs):
        self.by_team = defaultdict(list)
        for gid, g in sorted(logs.items(), key=lambda kv: (kv[1]['date'], kv[0])):
            for team, pl in g['teams'].items(): self.by_team[team].append((g['date'], gid, pl))

    def values(self, team, before):
        from datetime import date, timedelta
        lo = (date.fromisoformat(before) - timedelta(days=WINDOW_DAYS)).isoformat()
        hist = [x for x in self.by_team.get(team, []) if lo <= x[0] < before][-15:]
        last10 = hist[-10:]
        if len(last10) < 3: return {}
        out = {}
        names = {n for _, _, pl in hist for n in pl}
        for n in names:
            apps = [pl[n] for _, _, pl in hist if n in pl][-10:]
            played10 = sum(n in pl for _, _, pl in last10)
            if played10 < 3: continue
            mins = sum(a[0] for a in apps) / len(apps)
            if mins < 12: continue
            out[n] = dict(value=sum(a[1] for a in apps) / len(apps), minutes=mins, played10=played10)
        return out

    def lost(self, team, before, absent_names):
        vals = self.values(team, before); absent = {norm(x) for x in absent_names}
        return sum(v['value'] for n, v in vals.items() if n in absent), sorted(n for n in vals if n in absent)

    def lost_proxy(self, team, before, played_names):
        """Training proxy: rotation players who did not appear in this game."""
        vals = self.values(team, before)
        return sum(v['value'] for n, v in vals.items() if n not in played_names)


def params(path=PARAMS):
    try: return json.loads(Path(path).read_text())
    except (OSError, ValueError): return None


def nba_adjust(mu_home, mu_away, lost_home, lost_away, P=None):
    P = P or (params() or {}).get('nba')
    if not P: return mu_home, mu_away
    a, b = P['a'], P['b']
    return mu_home + a * lost_home + b * lost_away, mu_away + a * lost_away + b * lost_home


# ---------------- NHL goalies ----------------
LEAGUE_SV = 0.900
SHOTS = 28.0
PRIOR_SA = 600.0  # shrink toward league save% with ~600 shots of prior


def nhl_goalie_logs(paths):
    """gid -> {date, teams: {TEAM: (starter_id, shots_against, saves)}} from NHL api boxscores."""
    out = {}
    for p in paths:
        try: d = json.load(open(p))
        except ValueError: continue
        if d.get('gameState') not in ('OFF', 'FINAL') or not d.get('playerByGameStats'): continue
        teams = {}
        for side in ('homeTeam', 'awayTeam'):
            ab = NHL_ALIAS.get(d[side]['abbrev'], d[side]['abbrev'])
            gs = d['playerByGameStats'][side].get('goalies') or []
            st = next((g for g in gs if g.get('starter')), None) or (max(gs, key=lambda g: g.get('shotsAgainst') or 0) if gs else None)
            if st is None: continue
            sa = sum(g.get('shotsAgainst') or 0 for g in gs if g['playerId'] == st['playerId'])
            sv = sum(g.get('saves') or 0 for g in gs if g['playerId'] == st['playerId'])
            teams[ab] = (st['playerId'], sa, sv)
        if len(teams) == 2: out[str(d['id'])] = dict(date=d['gameDate'], teams=teams)
    return out


class NHLGoalies:
    def __init__(self, logs):
        self.games = sorted(logs.items(), key=lambda kv: (kv[1]['date'], kv[0]))

    def _quality(self, before):
        sa = defaultdict(float); sv = defaultdict(float)
        for gid, g in self.games:
            if g['date'] >= before: break
            for pid, a, s in g['teams'].values(): sa[pid] += a; sv[pid] += s
        return lambda pid: ((sv[pid] + PRIOR_SA * LEAGUE_SV) / (sa[pid] + PRIOR_SA) - LEAGUE_SV) * SHOTS

    def delta(self, team, starter_id, before):
        """baseline_q - starter_q (goals per game; positive = starter worse than usual -> opponent scores more)."""
        q = self._quality(before)
        recent = [g['teams'][team] for _, g in self.games if g['date'] < before and team in g['teams']][-10:]
        if not recent: return 0.0
        base = sum(q(pid) for pid, _, _ in recent) / len(recent)
        return base - q(starter_id)


def nhl_adjust(mu_home, mu_away, delta_home_goalie, delta_away_goalie, P=None):
    P = P or (params() or {}).get('nhl')
    if not P: return mu_home, mu_away
    k = P['k']
    return mu_home + k * delta_away_goalie, mu_away + k * delta_home_goalie
