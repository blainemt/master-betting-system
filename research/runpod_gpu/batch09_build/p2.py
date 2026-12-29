
# -----------------------------------------------------------------------------
AUDIT = {}

def _audit(name, df, datecol, before):
    d = pd.to_datetime(df[datecol], errors="coerce")
    AUDIT[name] = {"rows_before_filter": int(before), "rows_after_filter": int(len(df)),
                   "min_date": str(d.min().date()) if len(df) and pd.notna(d.min()) else None,
                   "max_date": str(d.max().date()) if len(df) and pd.notna(d.max()) else None}
    if len(df):
        assert d.notna().all(), f"{name}: unparsed dates"
        assert (d < CUTOFF).all(), f"{name}: holdout violation"

MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
EV_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})(\d{4})?([A-Z0-9]+)$")

def parse_ticker(mt):
    """-> (event_date, event_code, teams_code, selection, threshold_str)"""
    parts = str(mt).split("-")
    if len(parts) < 2:
        return pd.NaT, None, None, "", None
    sel = parts[2] if len(parts) > 2 else ""
    thr = parts[3] if len(parts) > 3 else None
    m = EV_RE.match(parts[1])
    if not m:
        return pd.NaT, parts[1], None, sel, thr
    yy, mon, dd, hhmm, teams = m.groups()
    try:
        d = pd.Timestamp(2000 + int(yy), MONTHS[mon], int(dd))
    except Exception:
        d = pd.NaT
    return d, parts[1], teams, sel, thr

def leg_kind(series):
    s = str(series).upper()
    if "TEAMTOTAL" in s: return "team_total"
    if "SPREAD" in s: return "spread"
    if "TOTAL" in s: return "total"
    if s.endswith("GAME") or s.endswith("ML"): return "moneyline"
    if "1H" in s or "1Q" in s or "2H" in s: return "period"
    return "player"

def name_tokens(n):
    s = unicodedata.normalize("NFKD", str(n)).encode("ascii", "ignore").decode().lower()
    s = s.replace("-", " ").replace(".", " ").replace("'", "")
    return [t for t in re.sub(r"[^a-z ]", " ", s).split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]

def player_key(n):
    t = name_tokens(n)
    if len(t) < 2: return None
    return t[0][0] + "".join(t[1:])

def norm_team(n):
    s = unicodedata.normalize("NFKD", str(n)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("'", "").replace(".", " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\bst\b", "state", s)
    s = re.sub(r"\buniv\b", "university", s)
    return re.sub(r"\s+", " ", s).strip()

PRO_TEAMS = {
 "NBA": {"ATL": "Atlanta Hawks", "BOS": "Boston Celtics", "BKN": "Brooklyn Nets", "CHA": "Charlotte Hornets", "CHI": "Chicago Bulls",
         "CLE": "Cleveland Cavaliers", "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets", "DET": "Detroit Pistons", "GSW": "Golden State Warriors",
         "HOU": "Houston Rockets", "IND": "Indiana Pacers", "LAC": "Los Angeles Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies",
         "MIA": "Miami Heat", "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves", "NOP": "New Orleans Pelicans", "NYK": "New York Knicks",
         "OKC": "Oklahoma City Thunder", "ORL": "Orlando Magic", "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns", "POR": "Portland Trail Blazers",
         "SAC": "Sacramento Kings", "SAS": "San Antonio Spurs", "TOR": "Toronto Raptors", "UTA": "Utah Jazz", "WAS": "Washington Wizards"},
 "NHL": {"ANA": "Anaheim Ducks", "BOS": "Boston Bruins", "BUF": "Buffalo Sabres", "CGY": "Calgary Flames", "CAR": "Carolina Hurricanes",
         "CHI": "Chicago Blackhawks", "COL": "Colorado Avalanche", "CBJ": "Columbus Blue Jackets", "DAL": "Dallas Stars", "DET": "Detroit Red Wings",
         "EDM": "Edmonton Oilers", "FLA": "Florida Panthers", "LA": "Los Angeles Kings", "LAK": "Los Angeles Kings", "MIN": "Minnesota Wild",
         "MTL": "Montreal Canadiens", "NSH": "Nashville Predators", "NJ": "New Jersey Devils", "NJD": "New Jersey Devils", "NYI": "New York Islanders",
         "NYR": "New York Rangers", "OTT": "Ottawa Senators", "PHI": "Philadelphia Flyers", "PIT": "Pittsburgh Penguins", "SJ": "San Jose Sharks",
         "SJS": "San Jose Sharks", "SEA": "Seattle Kraken", "STL": "St Louis Blues", "TB": "Tampa Bay Lightning", "TBL": "Tampa Bay Lightning",
         "TOR": "Toronto Maple Leafs", "UTA": "Utah Mammoth", "VAN": "Vancouver Canucks", "VGK": "Vegas Golden Knights", "WSH": "Washington Capitals",
         "WPG": "Winnipeg Jets"},
 "NFL": {"ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens", "BUF": "Buffalo Bills", "CAR": "Carolina Panthers",
         "CHI": "Chicago Bears", "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys", "DEN": "Denver Broncos",
         "DET": "Detroit Lions", "GB": "Green Bay Packers", "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAX": "Jacksonville Jaguars",
         "JAC": "Jacksonville Jaguars", "KC": "Kansas City Chiefs", "LV": "Las Vegas Raiders", "LAC": "Los Angeles Chargers", "LAR": "Los Angeles Rams",
         "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings", "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
         "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers", "SF": "San Francisco 49ers", "SEA": "Seattle Seahawks",
         "TB": "Tampa Bay Buccaneers", "TEN": "Tennessee Titans", "WAS": "Washington Commanders"},
}
TEAM_ALIAS = {"utah hockey club": "utah mammoth"}

def canon_team(n):
    t = norm_team(n)
    return TEAM_ALIAS.get(t, t)

PLAYER_MARKETS = {
 "KXNBAPTS": "player_points", "KXNBAPTSPROT": "player_points", "KXNBAREB": "player_rebounds", "KXNBAREBPROT": "player_rebounds",
 "KXNBAAST": "player_assists", "KXNBAASTPROT": "player_assists", "KXNBA3PT": "player_threes", "KXNBA3PTPROT": "player_threes",
 "KXNHLPTS": "player_points", "KXNHLGOAL": "player_goals", "KXNHLAST": "player_assists",
 "KXNFLRECYDS": "player_reception_yds", "KXNFLRECYDSPROT": "player_reception_yds", "KXNFLREC": "player_receptions", "KXNFLRECPROT": "player_receptions",
 "KXNFLRSHYDS": "player_rush_yds", "KXNFLRSHYDSPROT": "player_rush_yds", "KXNFLPASSYDS": "player_pass_yds", "KXNFLPASSYDSPROT": "player_pass_yds",
 "KXNFLPASSTDS": "player_pass_tds", "KXNFLPASSTDSPROT": "player_pass_tds", "KXNFLTD": "player_anytime_td", "KXNFLTDPROT": "player_anytime_td",
}
FWD_PLAYER_MARKETS = {("NBA", "points"): "player_points", ("NBA", "rebounds"): "player_rebounds", ("NBA", "assists"): "player_assists",
                      ("NBA", "threes"): "player_threes", ("NHL", "points"): "player_points", ("NHL", "goals"): "player_goals",
                      ("NHL", "assists"): "player_assists"}

def split_teams(teams, sport):
    """Split concatenated Kalshi team codes into (code_a, code_b)."""
    if not teams: return None, None
    if sport in PRO_TEAMS:
        codes = PRO_TEAMS[sport]
        for k in range(2, len(teams) - 1):
            a, b = teams[:k], teams[k:]
            if a in codes and b in codes:
                return a, b
    return None, None

def selection_team_code(sel, teams, sport):
    a, b = split_teams(teams, sport)
    if a and (sel.startswith(a) or sel.startswith(b)):
        cands = [c for c in (a, b) if sel.startswith(c)]
        return max(cands, key=len)
    m = re.match(r"([A-Z]+)", sel or "")
    return m.group(1) if m else None
