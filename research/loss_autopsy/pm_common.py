"""Shared deterministic I/O and normalization for the local post-mortem pipeline."""
import os, sys, json, re, csv, math, hashlib, unicodedata, datetime as dt, statistics, collections
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')) + '/'
LA = ROOT + 'research/loss_autopsy/'
CACHE = LA + 'cache/postmortem/'
PT = ZoneInfo('America/Los_Angeles')
UTC = dt.timezone.utc
WARNINGS = []
MON = {m: i + 1 for i, m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}

def path(p):
    return p if os.path.isabs(p) else ROOT + p

def rel(p):
    return p[len(ROOT):] if p.startswith(ROOT) else p

def num(x):
    if x is None or isinstance(x, (bool, dict, list, tuple)): return None
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (ValueError, TypeError):
        return None

def prob(x):
    v = num(x)
    return v if v is not None and 0 <= v <= 1 else None

def first(*xs):
    for x in xs:
        if x is not None and x != '' and not (isinstance(x, (list, dict)) and not x):
            return x
    return None

def rnd(x, n=6):
    return round(x, n) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None

def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None

def cov(a, b):
    return dict(n=a, total=b, pct=round(100.0 * a / b, 2) if b else None)

def ts(s):
    if not s or not isinstance(s, str): return None
    try:
        d = dt.datetime.fromisoformat(s.strip().removesuffix(' PT').replace('Z', '+00:00'))
        return d if d.tzinfo else d.replace(tzinfo=PT)
    except ValueError:
        return None

def ptdate(s):
    if not s: return None
    if isinstance(s, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', s): return s
    d = ts(s)
    return d.astimezone(PT).date().isoformat() if d else None

def today():
    return dt.datetime.now(PT).date().isoformat()

def read_json(p, default=None):
    p = path(p)
    try:
        with open(p) as f: return json.load(f)
    except FileNotFoundError:
        return default
    except (ValueError, OSError) as e:
        WARNINGS.append(f'unreadable JSON {rel(p)}: {type(e).__name__}')
        return default

def read_jsonl(p):
    p = path(p)
    out = []
    if not os.path.exists(p): return out
    bad = 0
    with open(p, errors='replace') as f:
        for line in f:
            if not line.strip(): continue
            try:
                x = json.loads(line)
                if isinstance(x, dict): out.append(x)
            except ValueError:
                bad += 1
    if bad: WARNINGS.append(f'{rel(p)}: skipped {bad} malformed JSONL rows')
    return out

def read_csv(p):
    p = path(p)
    if not os.path.exists(p): return []
    with open(p, newline='') as f: return list(csv.DictReader(f))

def clean(x):
    if isinstance(x, float):
        if not math.isfinite(x): return None
        return round(x, 8)
    if isinstance(x, dict): return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [clean(v) for v in x]
    if isinstance(x, set): return sorted(clean(v) for v in x)
    return x

def dumps(x):
    return json.dumps(clean(x), ensure_ascii=False, separators=(',', ':'), default=str, allow_nan=False)

def write_text(p, text):
    p = path(p)
    if not os.path.abspath(p).startswith(LA):
        raise ValueError('post-mortem writes are restricted to research/loss_autopsy/')
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p):
        with open(p) as f:
            if f.read() == text: return
    tmp = p + f'.tmp.{os.getpid()}'
    with open(tmp, 'w') as f: f.write(text)
    os.replace(tmp, p)

def write_json(p, x):
    write_text(p, dumps(x) + '\n')

def write_jsonl(p, rows):
    write_text(p, ''.join(dumps(r) + '\n' for r in rows))

import functools

def norm(s):
    if isinstance(s,str):return _norm_str(s)
    return _norm_str(str(s or ''))

@functools.lru_cache(maxsize=200000)
def _norm_str(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b\.?', ' ', s)
    return re.sub(r'[^a-z0-9]', '', s)

def sport_norm(s):
    s = str(s or '').lower()
    return {'cbb':'ncaab','ncaamb':'ncaab','ncaaf':'ncaaf','college-football':'ncaaf','?':'other','':'other'}.get(s, s)

MARKETS = {
 'PTS':'PTS','REB':'REB','AST':'AST','3PT':'3PM','PRA':'PRA','STL':'STL','BLK':'BLK','STOCK':'STL+BLK',
 'GAME':'MONEYLINE','SPREAD':'SPREAD','TOTAL':'TOTAL','TEAMTOTAL':'TEAMTOTAL','GOAL':'GOALS','SOG':'SOG',
 'SAVES':'SAVES','TD':'TD','ANYTD':'TD','REC':'REC','RECYDS':'RECYDS','RSHYDS':'RSHYDS','PASSYDS':'PASSYDS',
 'PASSTDS':'PASSTDS','RRYDS':'RRYDS','2D':'DOUBLE_DOUBLE','PASSCOMP':'PASSCOMP','PASSINT':'PASSINT',
 '1H':'1H_MONEYLINE','1HTOTAL':'1H_TOTAL','1HSPREAD':'1H_SPREAD','1QSPREAD':'1Q_SPREAD','1QTOTAL':'1Q_TOTAL'
}
DABBLE_TO_K = {
 'points':'PTS','rebounds':'REB','assists':'AST','threes':'3PM','points_rebounds_assists':'PRA','steals':'STL',
 'blocks':'BLK','goals':'GOALS','shots_on_goal':'SOG','saves':'SAVES','anytime_td':'TD','receptions':'REC',
 'reception_yds':'RECYDS','rush_yds':'RSHYDS','pass_yds':'PASSYDS','pass_tds':'PASSTDS','double_double':'DOUBLE_DOUBLE'
}

def parse(t):
    t = str(t or '')
    parts = t.split('-')
    series = parts[0]
    m = re.match(r'KX(NCAAMB|NCAAWB|NCAAF|NCAAB|WNBA|NBA|NHL|NFL|MLB)(.*)', series)
    sport = sport_norm(m.group(1)) if m else 'other'
    rest = m.group(2) if m else series
    prot = rest.endswith('PROT')
    if prot: rest = rest[:-4]
    market = MARKETS.get(rest, rest or 'UNKNOWN')
    date = None
    game = parts[1] if len(parts) > 1 else ''
    dm = re.match(r'(\d\d)([A-Z]{3})(\d\d)(.*)', game)
    code = game
    if dm and dm.group(2) in MON:
        date = f'20{dm.group(1)}-{MON[dm.group(2)]:02d}-{dm.group(3)}'
        code = dm.group(4)
        if sport == 'mlb': code = re.sub(r'^\d{4}', '', code)
    line = None
    selection = parts[2] if len(parts) > 2 else ''
    if market in ('TOTAL','1H_TOTAL','1Q_TOTAL'):
        line = num(selection)
    elif market in ('SPREAD','1H_SPREAD','1Q_SPREAD','TEAMTOTAL'):
        mm = re.match(r'([A-Z]+?)(\d+(?:\.\d+)?)$', selection)
        if mm:
            selection, line = mm.group(1), float(mm.group(2))
    elif len(parts) > 3:
        line = num(parts[3])
    elif market == 'DOUBLE_DOUBLE':
        line = 1.0
    return dict(series=series, sport=sport, market=market, prot_status='PROT' if prot else 'non-PROT',
                date=date, game=game, code=code, selection=selection, line=line)

def is_game_market(m):
    return m in ('MONEYLINE','SPREAD','TOTAL','TEAMTOTAL','1H_MONEYLINE','1H_TOTAL','1H_SPREAD','1Q_SPREAD','1Q_TOTAL')

def margin(market, side, line, actual):
    """Signed winning margin. Negative means missed. Kalshi props: YES if actual >= line."""
    a, l = num(actual), num(line)
    if a is None: return None
    if market == 'MONEYLINE': return None
    if l is None: return None
    if market in ('SPREAD','TOTAL','TEAMTOTAL','1H_TOTAL','1H_SPREAD','1Q_SPREAD','1Q_TOTAL'):
        l -= 0.5
        return a - l if side == 'yes' else l - a
    return a - l if side == 'yes' else (l - 1) - a

def bucket(p):
    p = prob(p)
    if p is None: return 'missing'
    if p < .75: return '<0.75'
    for lo, hi in [(.75,.80),(.80,.85),(.85,.90),(.90,.95)]:
        if p < hi: return f'{lo:.2f}-{hi:.2f}'
    return '0.95-1.00'

def walk(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            if isinstance(v, (dict, list)): yield from walk(v)
    elif isinstance(x, list):
        for v in x:
            if isinstance(v, (dict, list)): yield from walk(v)

def dedupe(legs):
    """One observation per distinct leg; prefer the earliest recorded entry."""
    out = {}
    for l in legs:
        k = (l['platform'], l.get('ticker') or l.get('key'), l['side'])
        if k not in out:
            out[k] = l
        else:
            old = out[k]
            # Prefer a graded observation, then one with an entry price.
            score = lambda z: (z.get('result') in ('hit','miss'), z.get('ask') is not None, z.get('model_p') is not None)
            if score(l) > score(old): out[k] = l
    return list(out.values())

TEAM_ALIAS = {
 'GS':'GSW','UTAH':'UTA','NO':'NOP','SA':'SAS','NY':'NYK','WSH':'WAS','SJS':'SJ','NJD':'NJ','LAK':'LA',
 'TBL':'TB','LV':'VGK','JAC':'JAX','MON':'MTL','CAL':'CGY','CLB':'CBH','VEG':'VGK','NAS':'NSH','WIN':'WPG',
 'ARZ':'ARI','LVR':'VGK','BRK':'BKN','PHO':'PHX','CHO':'CHA'
}
def team(a):
    a = str(a or '').upper()
    return TEAM_ALIAS.get(a, a)

def team_variants(a):
    a = str(a or '').upper()
    c = team(a)
    out = {a, c}
    for k, v in TEAM_ALIAS.items():
        if v == c: out.add(k)
    return out

TEAMS = {
'nba': {
'ATL':'Atlanta Hawks','BOS':'Boston Celtics','BKN':'Brooklyn Nets','CHA':'Charlotte Hornets','CHI':'Chicago Bulls',
'DAL':'Dallas Mavericks','DEN':'Denver Nuggets','DET':'Detroit Pistons','GSW':'Golden State Warriors','HOU':'Houston Rockets',
'IND':'Indiana Pacers','LAC':'Los Angeles Clippers','LAL':'Los Angeles Lakers','MEM':'Memphis Grizzlies','MIA':'Miami Heat',
'MIL':'Milwaukee Bucks','MIN':'Minnesota Timberwolves','NOP':'New Orleans Pelicans','NYK':'New York Knicks',
'OKC':'Oklahoma City Thunder','ORL':'Orlando Magic','PHI':'Philadelphia 76ers','PHX':'Phoenix Suns','POR':'Portland Trail Blazers',
'SAC':'Sacramento Kings','SAS':'San Antonio Spurs','TOR':'Toronto Raptors','UTA':'Utah Jazz','WAS':'Washington Wizards'},
'nhl': {
'ANA':'Anaheim Ducks','BOS':'Boston Bruins','BUF':'Buffalo Sabres','CGY':'Calgary Flames','CAR':'Carolina Hurricanes',
'CHI':'Chicago Blackhawks','COL':'Colorado Avalanche','CBJ':'Columbus Blue Jackets','DAL':'Dallas Stars','DET':'Detroit Red Wings',
'EDM':'Edmonton Oilers','FLA':'Florida Panthers','LA':'Los Angeles Kings','MIN':'Minnesota Wild','MTL':'Montreal Canadiens',
'NSH':'Nashville Predators','NJ':'New Jersey Devils','NYI':'New York Islanders','NYR':'New York Rangers','OTT':'Ottawa Senators',
'PHI':'Philadelphia Flyers','PIT':'Pittsburgh Penguins','SJ':'San Jose Sharks','SEA':'Seattle Kraken','STL':'St. Louis Blues',
'TB':'Tampa Bay Lightning','TOR':'Toronto Maple Leafs','UTA':'Utah Mammoth','VAN':'Vancouver Canucks','VGK':'Vegas Golden Knights',
'WAS':'Washington Capitals','WPG':'Winnipeg Jets'},
'nfl': {
'ARI':'Arizona Cardinals','ATL':'Atlanta Falcons','BAL':'Baltimore Ravens','BUF':'Buffalo Bills','CAR':'Carolina Panthers',
'CHI':'Chicago Bears','CIN':'Cincinnati Bengals','CLE':'Cleveland Browns','DAL':'Dallas Cowboys','DEN':'Denver Broncos',
'DET':'Detroit Lions','GB':'Green Bay Packers','HOU':'Houston Texans','IND':'Indianapolis Colts','JAX':'Jacksonville Jaguars',
'KC':'Kansas City Chiefs','LAC':'Los Angeles Chargers','LAR':'Los Angeles Rams','LV':'Las Vegas Raiders','MIA':'Miami Dolphins',
'MIN':'Minnesota Vikings','NE':'New England Patriots','NO':'New Orleans Saints','NYG':'New York Giants','NYJ':'New York Jets',
'PHI':'Philadelphia Eagles','PIT':'Pittsburgh Steelers','SF':'San Francisco 49ers','SEA':'Seattle Seahawks','TB':'Tampa Bay Buccaneers',
'TEN':'Tennessee Titans','WAS':'Washington Commanders'}
}
# LV is Raiders in NFL; team() maps LV to VGK for NHL. Keep sport-specific matching below.
def pro_match(sport, code, away, home):
    mp = TEAMS.get(sport, {})
    aa = [k for k, v in mp.items() if norm(v) == norm(away)]
    hh = [k for k, v in mp.items() if norm(v) == norm(home)]
    if sport == 'nba':
        if norm(away) in ('laclippers',): aa = ['LAC']
        if norm(home) in ('laclippers',): hh = ['LAC']
    if not aa or not hh: return False
    av, hv = team_variants(aa[0]), team_variants(hh[0])
    return code in {x + y for x in av for y in hv}
