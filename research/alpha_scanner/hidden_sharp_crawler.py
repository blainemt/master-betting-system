#!/usr/bin/env python3
"""Hidden Sharp & Tool Discovery Crawler - 24/7 zero-Grok research engine.

Hunts two targets across free public feeds:
  1. Hidden / low-follower real sharps (anti-tout filter), core 6 sports only:
     NBA, NFL, NHL, NCAAB, NCAAF, MLB. Substance over clout scoring.
     Writes research/alpha_scanner/HIDDEN_SHARPS_PLAYBOOK.md and turns the
     best structural methods into backtestable hypothesis stubs for Devon + Marcus.
  2. Game-changing sports tools, APIs, datasets and libraries. Writes
     research/sandbox_league/TOOL_SCOUT.md split into (A) free/open-source
     (wire immediately queue) and (B) paid upgrades ranked by ROI-per-dollar.

HARD RULES: stdlib only, low RAM (< 60 MB), zero Grok / zero LLM calls, read-only
network research. Never opens *.db / WAL / SHM, never touches protected services,
recorders, live models, or Dec 27+ holdout data. Writes only new hidden_sharp_*
files / HIDDEN_SHARPS_PLAYBOOK.md in research/alpha_scanner/, and TOOL_SCOUT.md /
tool_scout_wiring_queue.json in research/sandbox_league/. No bets, no trading APIs,
no git commit/push. Never overwrites a git-tracked report.

Usage:
  python3 hidden_sharp_crawler.py --once                # one cycle
  python3 hidden_sharp_crawler.py --once --max-jobs 16  # wider cycle
  python3 hidden_sharp_crawler.py --dry-run             # fetch + score, no writes
  python3 hidden_sharp_crawler.py --daemon --interval 1800
"""
import argparse
import datetime as dt
import email.utils
import fcntl
import gzip
import hashlib
import html
import json
import math
import os
import re
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

BASE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(BASE, "..", ".."))
SANDBOX = os.path.join(REPO, "research", "sandbox_league")
PT = ZoneInfo("America/Los_Angeles")

PLAYBOOK = os.path.join(BASE, "HIDDEN_SHARPS_PLAYBOOK.md")
TOOL_SCOUT = os.path.join(SANDBOX, "TOOL_SCOUT.md")
WIRING_QUEUE = os.path.join(SANDBOX, "tool_scout_wiring_queue.json")
STATE = os.path.join(BASE, "hidden_sharp_state.json")
SEEN = os.path.join(BASE, "hidden_sharp_seen.jsonl")
CAND_DIR = os.path.join(BASE, "hidden_sharp_candidates")
CAND_INDEX = os.path.join(CAND_DIR, "index.jsonl")
LOG = os.path.join(BASE, "hidden_sharp_crawler.log")
LOCK = os.path.join(BASE, ".hidden_sharp.lock")
EXISTING_ODDS_REPORT = os.path.join(REPO, "research", "FREE_ODDS_SOURCES.md")

os.makedirs(CAND_DIR, exist_ok=True)
os.makedirs(SANDBOX, exist_ok=True)

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
MAX_BYTES = 1_500_000
REQUEST_SPACING = {
    "gnews": 0.5, "arxiv": 3.0, "github": 6.5, "hn": 0.5, "pullpush": 3.5,
    "reddit_direct": 2.0, "pypi": 0.5, "hf_datasets": 1.0, "hf_models": 1.0,
    "kalshi_series": 1.0, "polymarket_gamma": 1.0, "x_mirror": 1.0,
    "baseline_probe": 0.5, "pm_leaderboard": 1.0, "kalshi_leaderboard": 1.0,
}
_LAST_FETCH = {}

# ------------------------------------------------------------------ tunables
DEFAULT_MAX_JOBS = 12
MAX_JOBS_CAP = 40
SHARP_REPORT_MIN = 4.2
SHARP_ELIGIBLE_MIN = 3.6
TOOL_REPORT_MIN = 4.8
TOOL_ELIGIBLE_MIN = 4.0
HYP_SCORE_MIN = 4.6
MAX_HYPS_PER_CYCLE = 4
MAX_FOLLOWUPS_ADD = 3
MAX_FOLLOWUPS_RUN = 2
MAX_GITHUB_README_PER_CYCLE = 3
MAX_EVIDENCE_PER_CAND = 4
MAX_CANDIDATES = 220
MAX_TOOLS = 320

# ------------------------------------------------------------------ job catalogs
GNEWS_SHARP_QUERIES = [
    'site:x.com ("closing line value" OR CLV) (NBA OR NFL OR NHL OR MLB OR NCAAB OR NCAAF)',
    'site:x.com (backtest OR calibration OR "tracked record") (NBA OR NFL OR NHL OR MLB) betting model',
    'site:x.com ("backup goalie" OR "injury report" OR "lineup") (NHL OR NBA OR NFL OR MLB) model',
    'site:twitter.com ("closing line value" OR CLV) (NBA OR NFL OR NHL OR MLB)',
    'site:substack.com sports betting ("closing line" OR CLV OR calibration OR backtest)',
    'site:substack.com ("backup goalie" OR "goalie fatigue" OR "foul trouble" OR umpire) model',
    'site:substack.com ("market microstructure" OR "no-vig" OR "alternate lines" OR "positive correlation") sports',
    'site:reddit.com/r/algobetting ("closing line" OR CLV OR calibration OR "open source" OR backtest)',
    'site:reddit.com/r/sportsbook ("closing line" OR "closing line value" OR sharp)',
    'site:medium.com sports betting model calibration backtest (NBA OR NFL OR NHL OR MLB)',
    '"beat the closing line" (NBA OR NFL OR NHL OR MLB) (model OR backtest OR "open source")',
    '"market microstructure" (sportsbook OR Kalshi OR Polymarket) (NBA OR NFL OR NHL OR MLB)',
    '("foul trouble" OR "backup goalie" OR "goalie fatigue" OR umpire) (NBA OR NHL OR MLB) betting model',
    '("first quarter" OR "first half" OR "1Q" OR "1H") betting model (NBA OR NFL OR NCAAB OR NCAAF)',
    '"same game parlay" ("positive correlation" OR copula OR correlation) model',
    '"player props" model calibration (NBA OR NFL OR NHL OR MLB) backtest',
    '("injury report" OR "lineup") early betting model "closing line"',
    'site:x.com (verified OR tracked) (NBA OR NFL OR NHL OR MLB) "closing line"',
    'site:x.com ("minutes prediction" OR "injury report") (NBA OR NHL OR MLB) model',
    'site:x.com ("same game parlay" OR correlation) (NBA OR NFL OR NCAAB OR NCAAF) model',
    'site:substack.com ("closing line value" OR "backtest" OR "calibration") (NBA OR NFL OR NHL OR MLB) model',
    'site:substack.com ("goalie" OR "umpire" OR "player props") model (NHL OR MLB OR NBA)',
]

GNEWS_TOOL_QUERIES = [
    'site:github.com (NBA OR NFL OR NHL OR MLB) "play-by-play" dataset scraper',
    'site:huggingface.co datasets sports play-by-play',
    'site:pypi.org (sports OR copula OR "monte carlo") python library',
    '"play-by-play data" (NFL OR NBA OR NHL OR MLB) open dataset 2026',
    '("odds API" OR "injury feed") (free tier OR pricing) sports',
    'site:github.com (sportsbook OR odds) API python scraper (NBA OR NFL OR NHL OR MLB)',
    'new python library copula "vine copula" monte carlo 2026',
    'sports injury API free (NBA OR NFL OR NHL OR MLB)',
]

ARXIV_QUERIES = [
    'all:"sports betting"',
    'all:"closing line" AND all:sports',
    'all:"player prop" AND all:basketball',
    'all:"prediction market" AND all:sports',
    'all:copula AND all:sports',
    'all:injury AND all:sports AND all:prediction',
    'all:"market microstructure" AND all:betting',
    'all:"Monte Carlo" AND all:sports',
]

GITHUB_SHARP_QUERIES = [
    "sports betting closing line value",
    "sports betting backtest calibration",
    "nba player props model backtest",
    "nfl betting model backtest",
    "nhl goalie model",
    "mlb betting model",
    "kalshi sports trading",
    "polymarket sports trading",
    "ncaab model",
    "sports betting model clv",
]

GITHUB_TOOL_QUERIES = [
    "sports play by play scraper",
    "sports odds api python",
    "nba api python",
    "nfl data python",
    "nhl api python",
    "baseball stats api python",
    "sports injury scraper",
    "copula python",
    "vine copula python",
    "monte carlo sports simulation",
    "kalshi api",
    "polymarket api",
    "sports simulator python",
]

PYPI_PACKAGES = [
    "nba_api", "pybaseball", "nfl_data_py", "statsbombpy", "sportsipy",
    "balldontlie", "copulas", "pyvinecopulib", "numba", "numpyro", "jax",
    "scipy", "pykalshi", "polymarket-apis",
]

HF_QUERIES = [
    ("datasets", "sports"), ("datasets", "play-by-play"), ("datasets", "nba"),
    ("datasets", "nfl"), ("datasets", "nhl"), ("datasets", "mlb"),
    ("datasets", "odds"), ("datasets", "injury"),
    ("models", "sports betting"), ("models", "sports prediction"),
]

PULLPUSH_JOBS = [
    ("algobetting", "closing line"), ("algobetting", "CLV"),
    ("algobetting", "calibration"), ("algobetting", "backtest"),
    ("algobetting", "open source"), ("algobetting", "player props"),
    ("algobetting", "parlay"), ("algobetting", "microstructure"),
    ("algobetting", "injury"), ("algobetting", "Kalshi"),
    ("algobetting", "Polymarket"), ("algobetting", "NBA"),
    ("algobetting", "NFL"), ("algobetting", "NHL"), ("algobetting", "MLB"),
    ("sportsbook", "closing line"), ("sportsbook", "sharp"),
    ("sportsbook", "model"), ("sportsbook", "injury"),
    ("Kalshi", "sports"), ("Polymarket", "sports"),
]

HN_QUERIES = ["kalshi", "polymarket", "sports betting", "sports analytics",
              "sports simulation", "copula"]

BASELINE_FEEDS = {
    "espn_nba": {
        "name": "ESPN public scoreboard/core API",
        "url": "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard",
        "category": "odds_feed", "note": "Free scores and event IDs; some books' game lines via core odds route; no validated broad prop board."},
    "mlb_statsapi": {
        "name": "MLB Stats API",
        "url": "https://statsapi.mlb.com/api/v1/schedule?sportId=1",
        "category": "pbp_data", "note": "Free official schedules, box scores, play-by-play and player stats."},
    "nhl_api": {
        "name": "NHL public web API (api-web.nhle.com)",
        "url": "https://api-web.nhle.com/v1/schedule/now",
        "category": "pbp_data", "note": "Free NHL schedule, box score, play-by-play and goalie data."},
    "bovada_nba": {
        "name": "Bovada coupon JSON (NBA)",
        "url": "https://www.bovada.lv/services/sports/event/coupon/events/A/description/basketball/nba?marketFilterId=all&preMatchOnly=true&lang=en",
        "category": "odds_feed", "note": "Free single-book lines plus props; one offshore book; undocumented schema."},
    "draftkings_nba": {
        "name": "DraftKings sportscontent JSON (NBA)",
        "url": "https://sportsbook-nash.draftkings.com/api/sportscontent/dkusnj/v1/leagues/42648",
        "category": "odds_feed", "note": "Free mainstream game lines and categories; legacy v5 routes 403."},
    "pinnacle_nba": {
        "name": "Pinnacle guest Arcadia matchups (NBA)",
        "url": "https://guest.api.arcadia.pinnacle.com/0.1/leagues/487/matchups",
        "category": "odds_feed", "note": "Free benchmark game prices; guest access unsupported; pair with markets/straight."},
    "kalshi_nba": {
        "name": "Kalshi public trade API (NBA markets)",
        "url": "https://api.elections.kalshi.com/trade-api/v2/markets?status=open&limit=5&series_ticker=KXNBAGAME",
        "category": "prediction_market", "note": "Free public sports market data + orderbook; documented API."},
    "polymarket_sports": {
        "name": "Polymarket Gamma API (sports events)",
        "url": "https://gamma-api.polymarket.com/events?limit=20&active=true&closed=false&order=volume24hr&ascending=false",
        "category": "prediction_market", "note": "Free public sports event/market metadata; leaderboard endpoints 410."},
}


def build_jobs():
    seqs = [
        [{"engine": "gnews", "query": q, "tag": "sharp"} for q in GNEWS_SHARP_QUERIES],
        [{"engine": "gnews", "query": q, "tag": "tool"} for q in GNEWS_TOOL_QUERIES],
        [{"engine": "arxiv", "query": q, "tag": "method"} for q in ARXIV_QUERIES],
        [{"engine": "github", "query": q, "tag": "sharp", "sort": "updated"} for q in GITHUB_SHARP_QUERIES],
        [{"engine": "github", "query": q, "tag": "tool", "sort": "stars"} for q in GITHUB_TOOL_QUERIES],
        [{"engine": "pypi", "query": p, "tag": "tool"} for p in PYPI_PACKAGES],
        [{"engine": "hf", "kind": k, "query": q, "tag": "tool"} for k, q in HF_QUERIES],
        [{"engine": "pullpush", "sub": s, "query": q, "tag": "sharp"} for s, q in PULLPUSH_JOBS],
        [{"engine": "hn", "query": q, "tag": "both"} for q in HN_QUERIES],
        [{"engine": "kalshi_series", "query": "sports", "tag": "tool"}],
        [{"engine": "polymarket_gamma", "query": "sports", "tag": "tool"}],
        [{"engine": "x_mirror", "query": "CLV sports betting (NBA OR NFL OR NHL OR MLB)", "tag": "sharp"}],
        [{"engine": "reddit_direct", "sub": "algobetting", "tag": "sharp"}],
        [{"engine": "baseline_probe", "query": k, "tag": "tool"} for k in BASELINE_FEEDS],
        [{"engine": "pm_leaderboard", "query": "sports", "tag": "probe"}],
        [{"engine": "kalshi_leaderboard", "query": "sports", "tag": "probe"}],
    ]
    out, i = [], 0
    while any(i < len(s) for s in seqs):
        for s in seqs:
            if i < len(s):
                out.append(s[i])
        i += 1
    return out


JOBS = build_jobs()

# ------------------------------------------------------------------ lexicons
CORE_SPORTS = ("NBA", "NFL", "NHL", "MLB", "NCAAB", "NCAAF")
OFF_SPORT_RE = re.compile(
    r"\b(soccer|premier league|la liga|serie a|bundesliga|champions league|europa league|"
    r"world cup|tennis|atp|wta|wimbledon|roland garros|ufc|mma|boxing|cricket|ipl|golf|pga|"
    r"nascar|formula 1|formula one|f1|darts|snooker|esports|cs:go|csgo|valorant|league of legends|"
    r"rugby|cycling|tour de france|olympics?|horse racing|greyhound|table tennis|badminton|"
    r"volleyball|pickleball|wnba|nwsl|mls|british basketball|euroleague|eurobasket|nbl|"
    r"g league|gleague|liga acb|ligat|pba|kbl|cba|b.league|premier league|epl|championship|"
    r"kbo|npb|cpbl|nrl|afl|cfl|xfl|usfl|college baseball|college hockey|ncaa hockey|softball|"
    r"xg|expected goals|soccer|futbol|football\s*/\s*soccer)\b", re.I)
NONCORE_LEAGUE_RE = re.compile(
    r"\b(british basketball|euroleague|eurobasket|nbl|g league|gleague|liga acb|ligat|pba|kbl|"
    r"b.league|kbo|npb|cpbl|nrl|afl|cfl|xfl|usfl|college baseball|college hockey|ncaa hockey|softball|"
    r"soccer|futbol|xg|expected goals|wnba|nwsl|mls|premier league|epl)\b", re.I)

TOUT_RE = re.compile(
    r"(promo code|bonus code|free bet|welcome offer|no[- ]deposit|sign[- ]up bonus|risk[- ]free|"
    r"vip (picks|group|discord)|discord\.gg|t\.me/|telegram (channel|group)|paid picks|premium picks|"
    r"buy picks|lock of the day|guaranteed (win|picks?|locks?)|best bets?|daily picks|expert picks|"
    r"picks and predictions|parlay picks|player prop picks|prediction picks|dfs picks|core plays|"
    r"sportsbook review|betting app review|casino|slot machine|jackpot|link in bio|dm me|dm for|"
    r"mentorship|masterclass|affiliate|sponsored|promo code|odds boost|prizepicks|underdog fantasy|"
    r"draftkings picks|fanduel picks|lineup optimizer|betting promo|sign[- ]up)", re.I)

WEAK_PROMO_RE = re.compile(r"\b(subscribe|newsletter|premium|membership|course|discount|referral)\b", re.I)
GENERIC_RE = re.compile(
    r"\b(preview|recap|highlights|rumors?|how to watch|live stream|tv channel|streaming info|"
    r"injury report today|projected lineups?|starting lineups?|dfs|legal|law|bill|legislation|"
    r"court|lawsuit|ban|regulation|tax|recruiting|transfer portal)\b", re.I)
MAINSTREAM_BRANDS = re.compile(
    r"(espn|si\.com|sports illustrated|bleacher report|action network|covers\.com|oddsshark|"
    r"vegasinsider|dk network|draftkings|fanduel|caesars|betmgm|nbc|cbs|fox sports|yahoo|"
    r"the athletic|new york times|washington post|usa today|newsweek|forbes|cnn|reuters|"
    r"bloomberg|sporting news|athlonsports|yardsbarker|sportsbookreview|youtube)\b", re.I)

SIGNAL_GROUPS = {
    "evidence_math": [
        ("closing line value", 1.4), ("closing-line value", 1.4), ("closing line", 1.0),
        ("closing-line", 1.0), ("clv", 1.1), ("beat the close", 1.2), ("closing price", 0.8),
        ("opening line", 0.4), ("line movement", 0.6), ("steam", 0.4), ("stale line", 0.8),
        ("calibration", 1.0), ("calibrated", 0.7), ("brier", 0.9), ("log loss", 0.9),
        ("closing odds", 0.9), ("closing prices", 0.9), ("closing price", 0.9),
        ("closing lines", 0.9), ("closing odds", 0.9),
        ("de-vig", 0.9), ("devig", 0.9), ("devigging", 0.9), ("devigged", 0.9),
        ("bookmaker margin", 0.8), ("line shopping", 0.7),
        ("moneyline", 0.4), ("projected totals", 0.4), ("projections", 0.4), ("hit rate", 0.6),
        ("probabilities", 0.5), ("reliability", 0.5), ("implied probability", 0.7), ("expected value", 0.7),
        ("kelly", 0.6), ("bayesian", 0.7), ("copula", 0.9), ("joint distribution", 0.9),
        ("correlation", 0.7), ("correlations", 0.7), ("monte carlo", 0.8), ("regression", 0.5),
        ("poisson", 0.5), ("simulation", 0.5), ("simulations", 0.5), ("simulated", 0.5),
        ("t-stat", 0.6), ("sample size", 0.7),
        ("backtested", 1.0), ("backtests", 0.9), ("closing", 0.3),
    ],
    "verification_code": [
        ("open source", 0.9), ("open-source", 0.9), ("github", 0.5), ("repo", 0.4),
        ("notebook", 0.5), ("dataset", 0.5), ("script", 0.3), ("backtest", 1.0),
        ("backtesting", 1.0), ("walk-forward", 1.1), ("walk forward", 1.1),
        ("out-of-sample", 1.0), ("out of sample", 1.0), ("oos", 0.4),
        ("tracked record", 1.2), ("ledger", 0.8), ("timestamped", 0.8),
        ("verified", 0.5), ("proof", 0.4), ("paper trading", 0.8), ("paper bets", 0.8),
        ("public ledger", 1.0), ("graded bets", 0.9), ("public predictions", 0.6),
        ("audited", 0.7), ("audit", 0.5), ("open-source repo", 1.0), ("public code", 0.8),
        ("roi", 0.4), ("units", 0.4), ("bankroll", 0.4),
    ],
    "micro_mechanics": [
        ("market microstructure", 1.2), ("microstructure", 1.0), ("order book", 0.8),
        ("orderbook", 0.8), ("no-vig", 0.9), ("no vig", 0.9), ("overround", 0.6),
        ("limits", 0.3), ("liquidity", 0.5), ("maker", 0.5), ("taker", 0.4),
        ("latency", 0.6), ("arbitrage", 0.7), ("injury", 0.7), ("injuries", 0.7),
        ("lineup", 0.7), ("lineups", 0.7), ("goalie", 0.8), ("goalies", 0.8),
        ("backup goalie", 1.1), ("goalie fatigue", 1.1),
        ("bullpen", 0.7), ("rotation", 0.5), ("minutes", 0.5), ("usage", 0.5),
        ("umpires", 0.9), ("referees", 0.8),
        ("foul trouble", 1.0), ("referee", 0.8), ("umpire", 0.9), ("weather", 0.5),
        ("travel", 0.5), ("back-to-back", 0.6),
    ],
    "market_exploit": [
        ("alt line", 0.9), ("alternate line", 0.9), ("alternate lines", 0.9),
        ("alt lines", 0.9), ("alt-line", 0.9), ("first quarter", 0.7), ("first-quarter", 0.7),
        ("1q", 0.3), ("first half", 0.7), ("first-half", 0.7),
        ("1h", 0.3), ("first 5 innings", 0.8), ("f5", 0.5), ("player prop", 0.5),
        ("player props", 0.5), ("same game parlay", 1.0), ("same-game parlay", 1.0),
        ("positive correlation", 1.0),
        ("cash out", 0.7), ("live betting", 0.5), ("in-game", 0.3),
        ("early line", 0.6), ("before lock", 0.5), ("pregame", 0.3),
    ],
}
GROUP_CAPS = {"evidence_math": 2.2, "verification_code": 2.0,
              "micro_mechanics": 2.2, "market_exploit": 1.4}

METHOD_BUCKETS = {
    "clv_timing": ["closing line", "closing-line", "clv", "beat the close", "line movement",
                   "steam", "stale line", "early line", "opening line", "closing price"],
    "alt_lines_periods": ["alt line", "alternate line", "alt lines", "alternate lines",
                          "first quarter", "1q", "first half", "1h", "player prop", "period"],
    "positive_correlation": ["positive correlation", "correlation", "same game parlay", "sgp",
                             "copula", "joint distribution", "parlay"],
    "mechanics_injury_goalie": ["injury", "lineup", "goalie", "backup goalie", "goalie fatigue",
                                "bullpen", "rotation", "foul trouble", "umpire", "referee", "usage"],
    "market_microstructure": ["market microstructure", "microstructure", "order book", "no-vig",
                              "overround", "maker", "taker", "limits", "liquidity", "kalshi",
                              "polymarket", "latency", "arbitrage"],
    "verification_quant": ["calibration", "brier", "log loss", "backtest", "out-of-sample", "oos",
                           "walk-forward", "tracked record", "ledger", "timestamped", "expected value",
                           "kelly", "bayesian", "monte carlo", "simulation"],
    "cash_out_hedging": ["cash out", "hedge", "hedging", "live betting", "in-game"],
}

TOOL_CATS = [
    ("prediction_market", ["kalshi", "polymarket", "prediction market", "orderbook", "order book"]),
    ("simulation_math", ["copula", "vine copula", "monte carlo", "simulation", "numba", "numpyro",
                         "jax", "probabilistic", "bayesian", "distribution"]),
    ("pbp_data", ["play-by-play", "play by play", "pbp", "box score", "boxscore", "statsapi",
                  "nba_api", "nfl_data", "pybaseball", "statsbomb", "balldontlie", "sports-reference",
                  "sportsipy", "nhl api", "mlb api"]),
    ("odds_feed", ["odds", "sportsbook", "betting lines", "bovada", "draftkings", "fanduel",
                   "pinnacle", "the-odds-api", "the odds api", "lines api", "espn"]),
    ("injury_feed", ["injury", "lineup", "beat writer", "roster", "depth chart", "status"]),
    ("scraper", ["scraper", "scrape", "crawler", "api wrapper", "client", "fetch"]),
    ("dataset", ["dataset", "huggingface", "parquet", "data dump", "historical data", "corpus"]),
    ("model_backtest", ["betting model", "prediction model", "backtest", "calibration", "clv",
                        "closing line", "player props", "expected value", "kelly"]),
]
PAID_HINTS_RE = re.compile(r"(pricing|paid|subscription|enterprise|per month|/month|monthly|\$\s?\d+|api key|commercial license|premium tier)", re.I)
FREE_HINTS_RE = re.compile(r"(free tier|free plan|free api|free data|free dataset|free access|free tool|free to use|free and open|open[- ]source|mit license|apache|bsd|gpl|public api|no api key)", re.I)
GNEWS_TOOL_TERMS_RE = re.compile(r"\b(api|library|package|dataset|data set|repo|repository|github|pypi|huggingface|sdk|scraper|framework|python|open[- ]source|endpoint|feed|play-by-play|engine|toolkit|tool|clone|wrapper|parser)\b", re.I)
GNEWS_TOOL_NOISE_RE = re.compile(r"\b(injury update|injury news|injury report|free agent|free agency|signing|waiver|trade|recap|preview|odds, picks|best bets|how to watch|projected lineups?|depth chart)\b", re.I)


def gnews_tool_ok(text):
    if GNEWS_TOOL_NOISE_RE.search(text or ""):
        return False
    return GNEWS_TOOL_TERMS_RE.search(text or "") is not None
PRICE_RE = re.compile(r"\$\s?(\d+(?:\.\d+)?)\s*(?:/|per\s*)?(?:mo|month|monthly)", re.I)


# ------------------------------------------------------------------ utilities
def now_pt():
    return dt.datetime.now(PT)


def log(msg):
    line = "%s %s" % (now_pt().strftime("%Y-%m-%d %H:%M:%S %Z"), msg)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    print(line, flush=True)


def sha1(s):
    return hashlib.sha1((s or "").encode("utf-8", "replace")).hexdigest()


def clean_text(s, limit=600):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def append_jsonl(path, rec):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")


def has_term(text_lower, term):
    return re.search(r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])", text_lower) is not None


def slugify(text, max_words=6):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return "-".join(words[:max_words])[:56] or "item"


def parse_ts(s):
    if not s:
        return 0.0
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).strip()
    try:
        return float(s)
    except Exception:
        pass
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        pass
    try:
        return email.utils.parsedate_to_datetime(s).timestamp()
    except Exception:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(s, fmt).timestamp()
        except Exception:
            continue
    return 0.0


def canon_url(url):
    u = (url or "").strip()
    u = re.sub(r"([?&])(utm_[^=&]+|fbclid|gclid)=[^&]*", r"\1", u)
    u = re.sub(r"[?&]+", "?", u).rstrip("?&")
    return u[:500]


def norm_title_hash(title):
    t = re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()
    return sha1(t[:160])


def detect_sports(text):
    tl = re.sub(r"[_]+", " ", (text or "").lower())
    if NONCORE_LEAGUE_RE.search(tl) and not re.search(r"\b(nba|nfl|nhl|mlb|ncaab|ncaaf)\b", tl):
        return []
    out = []
    if re.search(r"\b(ncaab|college basketball|march madness|ncaa basketball)\b", tl):
        out.append("NCAAB")
    elif re.search(r"\b(nba|basketball)\b", tl):
        out.append("NBA")
    if re.search(r"\b(ncaaf|college football|cfb)\b", tl):
        out.append("NCAAF")
    elif re.search(r"\b(nfl|super bowl|american football)\b", tl):
        out.append("NFL")
    if re.search(r"\b(nhl|hockey|stanley cup)\b", tl):
        out.append("NHL")
    if re.search(r"\b(mlb|baseball|world series)\b", tl):
        out.append("MLB")
    return list(dict.fromkeys(out))


def detect_query_sports(q):
    ql = (q or "").lower()
    out = []
    for code, pat in (("NBA", r"\bnba\b"), ("NFL", r"\bnfl\b"), ("NHL", r"\bnhl\b"),
                      ("MLB", r"\bmlb\b"), ("NCAAB", r"\bncaab\b"), ("NCAAF", r"\bncaaf\b")):
        if re.search(pat, ql):
            out.append(code)
    return out


def infer_item_sports(text, meta):
    core = detect_sports(text)
    if core:
        return core
    if OFF_SPORT_RE.search(text or ""):
        return []
    return detect_query_sports((meta or {}).get("query", ""))


# ------------------------------------------------------------------ HTTP

def http_get(url, timeout=15, headers=None, max_bytes=MAX_BYTES):
    hdrs = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "en-US,en;q=0.8",
            "Accept-Encoding": "gzip"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                data = gzip.GzipFile(fileobj=r).read(max_bytes)
            else:
                data = r.read(max_bytes)
            return getattr(r, "status", 200), data, time.time() - t0
    except urllib.error.HTTPError as e:
        try:
            body = e.read(200_000)
        except Exception:
            body = b""
        return e.code, body, time.time() - t0
    except Exception as e:
        return 0, str(e).encode("utf-8", "replace"), time.time() - t0


def pace(engine):
    spacing = REQUEST_SPACING.get(engine, 0.4)
    last = _LAST_FETCH.get(engine, 0.0)
    wait = spacing - (time.time() - last)
    if wait > 0:
        time.sleep(wait)
    _LAST_FETCH[engine] = time.time()


# ------------------------------------------------------------------ feed parsing

def _local(tag):
    return str(tag).split("}")[-1].lower()


def _child_text(elem, name):
    for c in elem:
        if _local(c.tag) == name:
            return (c.text or "").strip()
    return ""


def parse_feed(text):
    out = []
    try:
        root = ET.fromstring(text)
    except Exception:
        try:
            root = ET.fromstring(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text))
        except Exception:
            return out
    for it in [e for e in root.iter() if _local(e.tag) == "item"]:
        src_el = None
        for c in it:
            if _local(c.tag) == "source":
                src_el = c
                break
        publisher = clean_text(src_el.text or "", 120) if src_el is not None else ""
        src_url = (src_el.attrib.get("url", "") if src_el is not None else "") or ""
        out.append({"title": clean_text(_child_text(it, "title"), 300),
                    "url": _child_text(it, "link"), "snippet": clean_text(_child_text(it, "description"), 700),
                    "published": _child_text(it, "pubdate"), "publisher": publisher,
                    "publisher_url": src_url, "authors": [], "entry_id": ""})
    if out:
        return out
    for en in [e for e in root.iter() if _local(e.tag) == "entry"]:
        link = ""
        for c in en:
            if _local(c.tag) == "link" and c.attrib.get("rel", "alternate") == "alternate":
                link = c.attrib.get("href", "")
                break
        if not link:
            for c in en:
                if _local(c.tag) == "link" and c.attrib.get("href"):
                    link = c.attrib["href"]
                    break
        authors = []
        for c in en:
            if _local(c.tag) == "author":
                nm = _child_text(c, "name")
                if nm:
                    authors.append(clean_text(nm, 80))
        out.append({"title": clean_text(_child_text(en, "title"), 300), "url": link,
                    "snippet": clean_text(_child_text(en, "summary"), 700),
                    "published": _child_text(en, "published") or _child_text(en, "updated"),
                    "publisher": "", "publisher_url": "", "authors": authors,
                    "entry_id": _child_text(en, "id")})
    return out


# ------------------------------------------------------------------ engines

def fetch_gnews(query, limit=25):
    params = urllib.parse.urlencode({"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"})
    url = "https://news.google.com/rss/search?" + params
    status, data = 0, b""
    for attempt in range(2):
        status, data, lat = http_get(url, timeout=20)
        if status == 200:
            break
        if status in (0, 429, 500, 502, 503, 504):
            time.sleep(1.0 + attempt)
            continue
        break
    if status != 200:
        return [], {"ok": False, "status": status, "error": data[:140].decode("utf-8", "replace")}
    feed = parse_feed(data.decode("utf-8", "replace"))
    items = []
    for r in feed[:limit]:
        title, pub = r.get("title", ""), r.get("publisher", "")
        if pub and title.endswith(" - " + pub):
            title = title[: -(len(pub) + 3)].strip()
        if not title or not r.get("url"):
            continue
        items.append({"title": title, "url": r["url"], "snippet": r.get("snippet", ""),
                      "published": r.get("published", ""), "publisher": pub or "",
                      "publisher_url": r.get("publisher_url", ""), "authors": [],
                      "source": "gnews", "meta": {"query": query}})
    return items, {"ok": True, "status": 200, "raw": len(feed)}


def fetch_arxiv(query, limit=12):
    params = urllib.parse.urlencode({"search_query": query, "start": 0, "max_results": limit,
                                     "sortBy": "submittedDate", "sortOrder": "descending"})
    status, data, lat = http_get("https://export.arxiv.org/api/query?" + params, timeout=20)
    if status != 200:
        return [], {"ok": False, "status": status, "error": data[:140].decode("utf-8", "replace")}
    feed = parse_feed(data.decode("utf-8", "replace"))
    items = []
    for r in feed:
        if not r.get("title"):
            continue
        items.append({"title": r["title"], "url": r.get("url", ""), "snippet": r.get("snippet", ""),
                      "published": r.get("published", ""), "publisher": "arXiv",
                      "authors": r.get("authors", []), "source": "arxiv",
                      "meta": {"arxiv_id": r.get("entry_id", ""), "query": query}})
    return items, {"ok": True, "status": 200, "raw": len(feed)}


def fetch_github(query, per_page=10, sort="stars"):
    params = urllib.parse.urlencode({"q": query, "sort": sort, "order": "desc", "per_page": per_page})
    status, data, lat = http_get("https://api.github.com/search/repositories?" + params, timeout=20,
                                 headers={"Accept": "application/vnd.github+json"})
    if status != 200:
        return [], {"ok": False, "status": status, "error": data[:140].decode("utf-8", "replace")}
    try:
        j = json.loads(data.decode("utf-8", "replace"))
    except Exception:
        return [], {"ok": False, "status": status, "error": "bad json"}
    items = []
    for it in j.get("items", []):
        if it.get("fork"):
            continue
        lic = it.get("license") or {}
        owner = (it.get("owner") or {}).get("login", "")
        topics = ", ".join(it.get("topics") or [])
        desc = clean_text(it.get("description") or "", 420)
        items.append({
            "title": it.get("full_name") or it.get("name") or "", "url": it.get("html_url") or "",
            "snippet": (desc + ((" | topics: " + topics) if topics else ""))[:650],
            "published": it.get("pushed_at") or it.get("created_at") or "",
            "publisher": "github.com", "authors": [owner] if owner else [], "source": "github",
            "meta": {"full_name": it.get("full_name", ""), "stars": it.get("stargazers_count", 0),
                     "forks": it.get("forks_count", 0), "language": it.get("language"),
                     "license": lic.get("spdx_id") or ("proprietary" if lic.get("name") else "none"),
                     "pushed_at": it.get("pushed_at"), "created_at": it.get("created_at"),
                     "archived": it.get("archived", False), "topics": topics,
                     "description": desc, "query": query},
        })
    return items, {"ok": True, "status": 200, "raw": len(j.get("items", []))}


def fetch_hn(query, hits=15):
    params = urllib.parse.urlencode({"query": query, "tags": "story", "hitsPerPage": hits})
    status, data, lat = http_get("https://hn.algolia.com/api/v1/search?" + params, timeout=15)
    if status != 200:
        return [], {"ok": False, "status": status, "error": data[:140].decode("utf-8", "replace")}
    try:
        j = json.loads(data.decode("utf-8", "replace"))
    except Exception:
        return [], {"ok": False, "status": status, "error": "bad json"}
    items = []
    for h in j.get("hits", []):
        title = clean_text(h.get("title") or "", 300)
        if not title:
            continue
        link = h.get("url") or ("https://news.ycombinator.com/item?id=%s" % h.get("objectID", ""))
        items.append({"title": title, "url": link, "snippet": clean_text(h.get("story_text") or "", 500),
                      "published": h.get("created_at") or "", "publisher": "news.ycombinator.com",
                      "authors": [h.get("author")] if h.get("author") else [], "source": "hn",
                      "meta": {"points": h.get("points", 0), "comments": h.get("num_comments", 0), "query": query}})
    return items, {"ok": True, "status": 200, "raw": len(j.get("hits", []))}


def fetch_pullpush(sub=None, query=None, size=15, author=None):
    params = {"size": size, "sort": "desc", "sort_type": "created_utc"}
    if author:
        params["author"] = author
    elif sub:
        params["subreddit"] = sub
    if query:
        params["q"] = query
    url = "https://api.pullpush.io/reddit/search/submission/?" + urllib.parse.urlencode(params)
    last_status, data = 0, b""
    for attempt in range(2):
        status, data, lat = http_get(url, timeout=22)
        last_status = status
        if status == 200:
            break
        if status in (429, 0, 502, 503, 504):
            time.sleep(1.0 + 1.0 * attempt)
            continue
        break
    if last_status != 200:
        return [], {"ok": False, "status": last_status, "error": data[:140].decode("utf-8", "replace")}
    try:
        j = json.loads(data.decode("utf-8", "replace"))
    except Exception:
        return [], {"ok": False, "status": last_status, "error": "bad json"}
    items = []
    for p in j.get("data", []) or []:
        if not isinstance(p, dict):
            continue
        au = p.get("author") or ""
        if au == "AutoModerator":
            continue
        title = clean_text(p.get("title") or "", 300)
        if not title:
            continue
        permalink = p.get("permalink") or ""
        link = ("https://www.reddit.com" + permalink) if permalink.startswith("/") else (p.get("url") or "")
        items.append({"title": title, "url": link,
                      "snippet": clean_text(p.get("selftext") or p.get("url") or "", 700),
                      "published": str(p.get("created_utc") or ""),
                      "publisher": "reddit.com/r/" + (p.get("subreddit") or sub or ""),
                      "authors": [au] if au else [], "source": "reddit",
                      "meta": {"subreddit": p.get("subreddit") or sub, "score": p.get("score"),
                               "comments": p.get("num_comments"), "author": au, "query": query}})
    return items, {"ok": True, "status": 200, "raw": len(j.get("data", []) or [])}


def fetch_reddit_direct(sub="algobetting"):
    status, data, lat = http_get("https://www.reddit.com/r/%s/hot.json?limit=20&raw_json=1" % sub,
                                 timeout=10, headers={"Accept": "application/json"})
    if status != 200:
        return [], {"ok": False, "status": status, "error": clean_text(data.decode("utf-8", "replace"), 140)}
    return [], {"ok": True, "status": 200, "raw": 0}


def fetch_pypi(pkg):
    status, data, lat = http_get("https://pypi.org/pypi/%s/json" % urllib.parse.quote(pkg), timeout=12)
    if status != 200:
        return [], {"ok": False, "status": status, "error": "pypi lookup failed: " + data[:100].decode("utf-8", "replace")}
    try:
        j = json.loads(data.decode("utf-8", "replace"))
    except Exception:
        return [], {"ok": False, "status": status, "error": "bad json"}
    info = j.get("info") or {}
    lic = info.get("license") or ""
    if not lic:
        for c in info.get("classifiers") or []:
            if c.startswith("License ::"):
                lic = c.split("::")[-1].strip()
                break
    uploads = j.get("urls") or []
    up = uploads[0].get("upload_time_iso_8601") or uploads[0].get("upload_time") if uploads else ""
    proj = info.get("project_urls") or {}
    home = info.get("home_page") or proj.get("Homepage") or proj.get("Source") or proj.get("Repository") or "https://pypi.org/project/%s/" % pkg
    name = info.get("name") or pkg
    items = [{"title": name, "url": home, "snippet": clean_text(info.get("summary") or "", 420),
              "published": up, "publisher": "pypi.org", "authors": [], "source": "pypi",
              "meta": {"package": name, "version": info.get("version"), "license": lic or "unknown",
                       "requires_python": info.get("requires_python"), "upload_time": up,
                       "home": home, "query": pkg}}]
    return items, {"ok": True, "status": 200, "raw": 1}


def fetch_hf(kind, query, limit=8):
    kind = "datasets" if kind == "datasets" else "models"
    params = urllib.parse.urlencode({"search": query, "limit": limit})
    status, data, lat = http_get("https://huggingface.co/api/%s?%s" % (kind, params), timeout=15)
    if status != 200:
        return [], {"ok": False, "status": status, "error": data[:140].decode("utf-8", "replace")}
    try:
        arr = json.loads(data.decode("utf-8", "replace"))
    except Exception:
        return [], {"ok": False, "status": status, "error": "bad json"}
    items = []
    for x in arr if isinstance(arr, list) else []:
        if x.get("private"):
            continue
        rid = x.get("id") or ""
        if not rid:
            continue
        tags = x.get("tags") or []
        blob = (rid + " " + " ".join(str(t) for t in tags)).lower()
        if kind == "models":
            if not any(k in blob for k in ("betting", "odds", "prediction", "predict", "simulation",
                                           "calibrat", "copula", "forecast", "sportsbook", "kalshi",
                                           "polymarket", "sports")):
                continue
        else:
            if not any(k in blob for k in ("play-by-play", "playbyplay", "play by play", "odds", "betting",
                                           "injury", "box score", "boxscore", "kalshi", "polymarket",
                                           "player prop", "game log", "sports", "nba", "nfl", "nhl", "mlb")):
                continue
            if NONCORE_LEAGUE_RE.search(blob) and not re.search(r"\b(nba|nfl|nhl|mlb|ncaab|ncaaf)\b", blob):
                continue
        lic = next((t.split(":", 1)[1] for t in tags if str(t).startswith("license:")), "unknown")
        items.append({"title": rid,
                      "url": "https://huggingface.co/%s/%s" % (kind, rid),
                      "snippet": clean_text(" | ".join([str(t) for t in tags[:10]]), 420),
                      "published": x.get("lastModified") or "", "publisher": "huggingface.co",
                      "authors": [x.get("author")] if x.get("author") else [],
                      "source": "hf_datasets" if kind == "datasets" else "hf_models",
                      "meta": {"kind": kind, "id": rid, "downloads": x.get("downloads") or 0,
                               "likes": x.get("likes") or 0, "gated": x.get("gated") or False,
                               "license": lic, "last_modified": x.get("lastModified"),
                               "pipeline_tag": x.get("pipeline_tag"), "query": query}})
    return items, {"ok": True, "status": 200, "raw": len(arr) if isinstance(arr, list) else 0}


def fetch_kalshi_series():
    url = "https://api.elections.kalshi.com/trade-api/v2/series?category=Sports"
    status, data, lat = http_get(url, timeout=25, max_bytes=9_000_000)
    if status != 200:
        return [], {"ok": False, "status": status, "error": data[:140].decode("utf-8", "replace")}
    try:
        arr = (json.loads(data.decode("utf-8", "replace")) or {}).get("series") or []
    except Exception as e:
        return [], {"ok": False, "status": status, "error": "bad json: %s" % str(e)[:80]}
    core = []
    for s in arr:
        txt = "%s %s" % (s.get("ticker", ""), s.get("title", ""))
        if detect_sports(txt):
            core.append(s)
    examples = "; ".join("%s (%s)" % (s.get("ticker"), clean_text(s.get("title"), 60)) for s in core[:6])
    items = [{"title": "Kalshi sports series feed (core-6 inventory)", "url": url,
              "snippet": "Active Kalshi Sports series matching core-6 sports: %d of %d. Examples: %s" % (len(core), len(arr), examples),
              "published": now_pt().isoformat(timespec="seconds"), "publisher": "kalshi.com",
              "authors": [], "source": "kalshi_series",
              "meta": {"category": "prediction_market", "core6_series": len(core), "total_series": len(arr),
                       "live_status": "HTTP 200"}}]
    return items, {"ok": True, "status": 200, "raw": len(arr)}


def fetch_polymarket_sports():
    url = ("https://gamma-api.polymarket.com/events?limit=20&active=true&closed=false"
           "&order=volume24hr&ascending=false")
    status, data, lat = http_get(url, timeout=20, max_bytes=5_000_000)
    if status != 200:
        return [], {"ok": False, "status": status, "error": data[:140].decode("utf-8", "replace")}
    try:
        arr = json.loads(data.decode("utf-8", "replace"))
    except Exception:
        return [], {"ok": False, "status": status, "error": "bad json"}
    core = [e for e in arr if isinstance(e, dict) and detect_sports("%s %s" % (e.get("title", ""), e.get("slug", "")))]
    examples = "; ".join(clean_text(e.get("title"), 60) for e in core[:6])
    items = [{"title": "Polymarket Gamma sports events feed (core-6 inventory)", "url": url,
              "snippet": "Active Polymarket events matching core-6 sports: %d of %d recent high-volume events. Examples: %s" % (len(core), len(arr), examples),
              "published": now_pt().isoformat(timespec="seconds"), "publisher": "polymarket.com",
              "authors": [], "source": "polymarket_gamma",
              "meta": {"category": "prediction_market", "core6_events": len(core), "total_events": len(arr),
                       "live_status": "HTTP 200"}}]
    return items, {"ok": True, "status": 200, "raw": len(arr)}


def fetch_x_mirror(query):
    instances = ["https://nitter.net", "https://xcancel.com", "https://nitter.poast.org"]
    last_status, last_err = 0, ""
    for base in instances:
        status, data, lat = http_get(base + "/search?f=tweets&q=" + urllib.parse.quote(query), timeout=10)
        last_status = status
        if status != 200:
            last_err = "%s HTTP %s" % (base, status)
            continue
        text = data.decode("utf-8", "replace")
        blocks = re.findall(r'<div class="tweet-content[^"]*"[^>]*>(.*?)</div>', text, re.S)
        if not blocks:
            last_err = "%s HTTP 200 but no timeline items (challenge/blocked)" % base
            continue
        items = []
        for b in blocks[:15]:
            snip = clean_text(b, 400)
            um = re.search(r'href="/([A-Za-z0-9_]+)/status/(\d+)"', text)
            items.append({"title": snip[:120] or "x post", "url": base, "snippet": snip,
                          "published": "", "publisher": "x.com/mirror", "authors": [],
                          "source": "x_mirror", "meta": {"query": query}})
        return items, {"ok": True, "status": 200, "raw": len(blocks)}
    return [], {"ok": False, "status": last_status, "error": last_err or "all mirrors failed"}


def fetch_baseline(key):
    spec = BASELINE_FEEDS.get(key)
    if not spec:
        return [], {"ok": False, "status": 0, "error": "unknown baseline feed"}
    status, data, lat = http_get(spec["url"], timeout=10, max_bytes=2048)
    ok = status == 200 and len(data) > 20
    ts = now_pt().strftime("%Y-%m-%d %H:%M %Z")
    item = {"title": spec["name"], "url": spec["url"],
            "snippet": spec["note"] + " | live probe: HTTP %s at %s" % (status, ts),
            "published": ts, "publisher": "live probe", "authors": ["existing repo audit + live probe"],
            "source": "baseline_probe",
            "meta": {"category": spec["category"], "license": "public endpoint (terms apply)",
                     "live_status": "HTTP %s at %s" % (status, ts), "cost_class": "free",
                     "query": key, "probe_ok": ok}}
    return ([item] if ok else []), {"ok": ok, "status": status,
                                    "error": "" if ok else clean_text(data.decode("utf-8", "replace"), 100)}


def fetch_leaderboard_probe(engine):
    urls = {
        "pm_leaderboard": ["https://lb-api.polymarket.com/rank?window=all&limit=5",
                           "https://data-api.polymarket.com/leaderboard?limit=5"],
        "kalshi_leaderboard": ["https://api.elections.kalshi.com/trade-api/v2/leaderboard?limit=5"],
    }.get(engine, [])
    last_status = 0
    for u in urls:
        status, data, lat = http_get(u, timeout=8)
        last_status = status
        if status == 200:
            return [], {"ok": True, "status": 200, "raw": 1}
    return [], {"ok": False, "status": last_status, "error": "leaderboard endpoint unavailable"}


def fetch_job(job):
    eng = job["engine"]
    pace(eng)
    if eng == "gnews":
        return fetch_gnews(job["query"])
    if eng == "arxiv":
        return fetch_arxiv(job["query"])
    if eng == "github":
        return fetch_github(job["query"], sort=job.get("sort", "stars"))
    if eng == "hn":
        return fetch_hn(job["query"])
    if eng == "pullpush":
        return fetch_pullpush(job.get("sub", "algobetting"), job.get("query"))
    if eng == "pullpush_author":
        return fetch_pullpush(None, None, author=job.get("query", ""))
    if eng == "reddit_direct":
        return fetch_reddit_direct(job.get("sub", "algobetting"))
    if eng == "pypi":
        return fetch_pypi(job["query"])
    if eng == "hf":
        return fetch_hf(job.get("kind", "datasets"), job["query"])
    if eng == "kalshi_series":
        return fetch_kalshi_series()
    if eng == "polymarket_gamma":
        return fetch_polymarket_sports()
    if eng == "x_mirror":
        return fetch_x_mirror(job["query"])
    if eng == "baseline_probe":
        return fetch_baseline(job["query"])
    if eng in ("pm_leaderboard", "kalshi_leaderboard"):
        return fetch_leaderboard_probe(eng)
    return [], {"ok": False, "status": 0, "error": "unknown engine"}


# ------------------------------------------------------------------ normalization / identity

def normalize_item(raw, job):
    src = raw.get("source") or job.get("engine") or "web"
    if src == "hf_datasets" or src == "hf_models":
        pass
    meta = dict(raw.get("meta") or {})
    meta["query"] = job.get("query", meta.get("query", ""))
    meta["tag"] = job.get("tag", "")
    title = clean_text(raw.get("title") or "", 300)
    snippet = clean_text(raw.get("snippet") or "", 700)
    item = {"title": title, "url": canon_url(raw.get("url") or ""), "snippet": snippet,
            "published": raw.get("published") or "", "publisher": clean_text(raw.get("publisher") or "", 120),
            "publisher_url": raw.get("publisher_url") or "",
            "authors": [clean_text(a, 80) for a in (raw.get("authors") or []) if a],
            "source": src, "meta": meta}
    if job.get("identity_override"):
        item["identity_override"] = job["identity_override"]
    return item


def platform_identity(item):
    if item.get("identity_override"):
        pl, hd, disp = item["identity_override"]
        return pl, hd, disp, "%s:%s" % (pl, hd.lower())
    src = item.get("source", "")
    meta = item.get("meta") or {}
    title, pub = item.get("title", ""), item.get("publisher", "")
    if src == "github":
        owner = (item.get("authors") or [""])[0] or (meta.get("full_name", "").split("/")[0])
        return "github", owner, owner, "github:" + owner.lower()
    if src == "reddit":
        au = (item.get("authors") or [meta.get("author", "")])[0] or "unknown"
        if au == "unknown":
            return "reddit", "unknown", "unknown reddit author", "reddit:unknown"
        return "reddit", au, "u/" + au, "reddit:" + au.lower()
    if src == "arxiv":
        au = (item.get("authors") or ["unknown"])[0]
        return "arxiv", au, au, "arxiv:" + slugify(au, 5)
    if src == "pypi":
        p = meta.get("package") or title
        return "pypi", p, p, "pypi:" + p.lower()
    if src in ("hf_datasets", "hf_models"):
        rid = meta.get("id") or title
        return src, rid, rid, src + ":" + rid.lower()
    if src in ("kalshi_series", "polymarket_gamma", "baseline_probe"):
        return "feed", title, title, "feed:" + slugify(title, 6)
    if src == "hn":
        au = (item.get("authors") or ["hn"])[0]
        return "hn", au, au, "hn:" + au.lower()
    # Google News / web / X / Substack / Medium
    m = re.search(r"\(@([A-Za-z0-9_]{2,20})\)", title) or re.search(r"@([A-Za-z0-9_]{2,20})\b", pub)
    is_x = pub.lower() in ("x", "twitter", "x.com", "twitter.com") or title.rstrip().lower().endswith(" - x") or "twitter" in pub.lower()
    if m and is_x:
        hd = m.group(1)
        return "x", hd, "@" + hd, "x:" + hd.lower()
    if "substack" in pub.lower():
        disp = re.sub(r"\s*\|\s*substack.*$", "", pub, flags=re.I).strip() or "Substack author"
        return "substack", slugify(disp, 5), disp, "substack:" + slugify(disp, 5)
    if "medium" in pub.lower():
        disp = re.sub(r"\s*-\s*medium.*$", "", pub, flags=re.I).strip() or "Medium author"
        return "medium", slugify(disp, 5), disp, "medium:" + slugify(disp, 5)
    if "reddit" in pub.lower():
        return "community", "reddit", "Reddit thread (author not in feed)", "community:reddit"
    disp = pub.strip()
    if not disp:
        try:
            disp = urllib.parse.urlparse(item.get("url", "")).netloc or "unknown"
        except Exception:
            disp = "unknown"
    if is_x and not m:
        return "x", "unknown", "X post (handle not parsed)", "x:unknown"
    return "web", slugify(disp, 5), disp, "web:" + slugify(disp, 5)


def hard_reject_sharp(item):
    text = "%s %s %s" % (item.get("title", ""), item.get("snippet", ""), item.get("publisher", ""))
    tl = text.lower()
    url = (item.get("url") or "").lower()
    if item.get("source") in ("youtube",) or "youtube.com" in url:
        return "video_clout"
    if TOUT_RE.search(text):
        return "promo_or_tout"
    sports = infer_item_sports(text, item.get("meta"))
    off = OFF_SPORT_RE.search(text)
    title_tl = (item.get("title", "") + " " + item.get("publisher", "")).lower()
    if off and not re.search(r"\b(nba|nfl|nhl|mlb|ncaab|ncaaf)\b", title_tl):
        return "off_sport"
    if not sports:
        return "no_core_sport"
    if MAINSTREAM_BRANDS.search(item.get("publisher", "")) or MAINSTREAM_BRANDS.search(url):
        return "mainstream_clout"
    if re.search(r"\bvs\.?\b", tl) and re.search(r"\b(odds|prediction|preview|picks|how to watch)\b", tl):
        if not re.search(r"\b(model|study|correlation|calibrat|backtest|microstructure|algorithm|statistic|research|regression|dataset)\b", tl):
            return "game_preview"
    if re.search(r"(sports betting|kalshi|betting)", tl) and re.search(r"(legal|law|bill|legislation|court|lawsuit|ban|regulation|tax)", tl):
        if not re.search(r"\b(model|strategy|edge|ev|market microstructure|correlation|calibration|dataset)\b", tl):
            return "regulation_news"
    if re.search(r"(looking for.{0,40}(help|person|partner|developer|collaborator)|seeking.{0,30}(partner|developer)|looking to (collaborate|collab)|collaboration request|hiring|join my|dm me|help me build)", tl):
        return "recruiting_collab"
    if "reddit.com" in url and re.search(r"(daily thread|weekly thread|simple questions|megathread)", tl):
        return "reddit_megathread"
    return ""


def _group_scores(tl):
    out = {}
    for g, terms in SIGNAL_GROUPS.items():
        s = 0.0
        for term, w in terms:
            if has_term(tl, term):
                s += w
        out[g] = min(GROUP_CAPS[g], s)
    return out


def sharp_eval(item):
    text = "%s %s" % (item.get("title", ""), item.get("snippet", ""))
    tl = text.lower()
    sports = infer_item_sports(text + " " + item.get("publisher", ""), item.get("meta"))
    groups = _group_scores(tl)
    norms = {g: groups[g] / GROUP_CAPS[g] for g in groups}
    score = 10.0 * (0.30 * norms["evidence_math"] + 0.25 * norms["verification_code"] +
                    0.25 * norms["micro_mechanics"] + 0.20 * norms["market_exploit"])
    # clout / hidden bonus
    pl, hd, disp, key = platform_identity(item)
    meta = item.get("meta") or {}
    bonus, clout, clout_note, followers = 0.0, "unknown", "follower count not exposed by public feed", None
    if pl == "github":
        stars = meta.get("stars") or 0
        followers = stars
        if stars <= 150:
            bonus += 0.5
            clout, clout_note = "low", "GitHub stars %d (quiet builder)" % stars
        elif stars >= 800:
            bonus -= 0.8
            clout, clout_note = "high", "GitHub stars %d" % stars
        else:
            clout, clout_note = "mid", "GitHub stars %d" % stars
    elif pl == "reddit":
        sc = meta.get("score") or 0
        cm = meta.get("comments") or 0
        followers = sc
        if sc <= 30:
            bonus += 0.4
            clout, clout_note = "low", "quiet post (upvotes %s, comments %s)" % (sc, cm)
        elif sc >= 300:
            bonus -= 0.7
            clout, clout_note = "high", "popular post (upvotes %s, comments %s)" % (sc, cm)
        else:
            clout, clout_note = "mid", "upvotes %s, comments %s" % (sc, cm)
        if cm >= 120:
            bonus -= 0.3
    elif pl in ("x", "substack", "medium"):
        bonus += 0.4
        clout, clout_note = "low/unknown", "indie platform %s; follower count not exposed by public feed" % pl
    elif pl in ("web", "community"):
        bonus += 0.2
        clout, clout_note = "low/unknown", "indie blog/community source; follower data not in feed"
    elif pl == "arxiv":
        clout, clout_note = "low/unknown", "researcher; citation count not fetched"
    # penalties
    pen = 0.0
    if WEAK_PROMO_RE.search(text):
        pen += 0.7
    if GENERIC_RE.search(text):
        pen += 0.8
    score = max(0.0, min(10.0, score + bonus - pen))
    raw_total = sum(groups.values())
    tags = []
    for b, terms in METHOD_BUCKETS.items():
        if any(has_term(tl, t) for t in terms):
            tags.append(b)
    eligible = (not hard_reject_sharp(item)) and raw_total >= 1.4 and score >= SHARP_ELIGIBLE_MIN and bool(sports)
    return {"score": round(score, 2), "groups": {k: round(v, 2) for k, v in groups.items()},
            "raw_total": round(raw_total, 2), "tags": tags, "sports": sports,
            "clout": clout, "clout_note": clout_note, "clout_metric": followers,
            "hidden_bonus": round(bonus, 2), "penalty": round(pen, 2), "eligible": eligible,
            "identity": key, "platform": pl, "handle": hd, "display": disp}


def detect_tool_cats(text):
    tl = (text or "").lower()
    cats = []
    for cat, terms in TOOL_CATS:
        if any(has_term(tl, t) for t in terms):
            cats.append(cat)
    return cats


def classify_cost(item, text, cats):
    tl = text.lower()
    src = item.get("source", "")
    m = PRICE_RE.search(text)
    price = float(m.group(1)) if m else None
    if src in ("github", "pypi", "hf_datasets", "hf_models"):
        if src in ("hf_datasets", "hf_models") and (item.get("meta") or {}).get("gated"):
            return "free_tier", "gated (free with HF login/approval)", 0.0
        if PAID_HINTS_RE.search(tl) and not FREE_HINTS_RE.search(tl):
            return "free", "code/package free; linked data/API may be paid (verify before wiring)", 0.0
        return "free", "open source/package/dataset", 0.0
    if src in ("kalshi_series", "polymarket_gamma", "baseline_probe"):
        return "free", "public feed/endpoint (terms apply)", 0.0
    if price is not None or (PAID_HINTS_RE.search(tl) and not FREE_HINTS_RE.search(tl)):
        return "paid", (m.group(0) if m else "pricing mentioned; verify quote"), price
    if FREE_HINTS_RE.search(tl):
        return "free_tier", "free tier mentioned", 0.0
    return "unknown", "cost not stated in snippet", None


PYPI_CAT_HINTS = {
    "simulation_math": ["copula", "copulas", "pyvinecopulib", "numba", "numpyro", "jax", "scipy", "statsmodels", "pymc"],
    "prediction_market": ["pykalshi", "kalshi", "polymarket"],
    "pbp_data": ["nba_api", "pybaseball", "nfl_data_py", "statsbombpy", "sportsipy", "balldontlie"],
}


def default_pypi_cat(item):
    pkg = ((item.get("meta") or {}).get("package") or item.get("title", "")).lower()
    for cat, names in PYPI_CAT_HINTS.items():
        if pkg in names:
            return cat
    return "scraper"


def hf_dataset_ok(text, tl):
    if re.search(r"\b(audio|speech|image-classification|object-detection|classification|table-to-text|summarization|question-answering|nli|synthetic|multiply|remove|coach|conversation|drug|mortality|hospital|health|opioid|news|narrative)\b", tl):
        if not re.search(r"\b(play-by-plays?|playbyplay|play by play|oddsportal|sportsbook|boxscores?|bets_scores|statcast)\b", tl):
            return False
    has_core = re.search(r"\b(nba|nfl|nhl|mlb|ncaab|ncaaf)\b", tl) is not None
    has_data = re.search(r"\b(play-by-plays?|playbyplay|play by play|pbp|box ?scores?|oddsportal|sportsbook|bets?_scores|statcast|odds|betting|player props?|skaters|game logs?|schedules?|rosters?|depth chart|db|database|stats|scores?)\b", tl) is not None
    return has_core and has_data


def tool_eval(item):
    text = "%s %s %s" % (item.get("title", ""), item.get("snippet", ""), item.get("publisher", ""))
    tl = re.sub(r"[_]+", " ", text.lower())
    meta = item.get("meta") or {}
    src = item.get("source", "")
    cats = detect_tool_cats(text.replace("_", " "))
    if src == "github":
        if meta.get("archived"):
            return None
    if src == "gnews" and not gnews_tool_ok(text):
        return None
    if src == "hf_datasets" and not hf_dataset_ok(text, tl):
        return None
    if src == "hf_models":
        if not re.search(r"\b(betting|odds|prediction|predict|simulation|calibrat|copula|sportsbook|kalshi|polymarket)\b", tl):
            return None
    if re.search(r"\b(fantasy (sports|football|hockey|baseball|basketball)|fantasy-leagues)\b", tl) and not re.search(r"\b(odds|betting|sportsbook|play-by-plays?)\b", tl):
        return None
    if src == "pypi" and not cats:
        cats = [default_pypi_cat(item)]
    sports = infer_item_sports(text, meta)
    if OFF_SPORT_RE.search(text) and not re.search(r"\b(nba|nfl|nhl|mlb|ncaab|ncaaf)\b", tl):
        return None
    need_terms = ["play-by-play", "play by play", "dataset", "scraper", "odds", "injury", "lineup",
                  "copula", "monte carlo", "simulation", "kalshi", "polymarket", "prediction market",
                  "player props", "backtest", "calibration", "closing line", "nfl", "nba", "nhl", "mlb",
                  "ncaab", "ncaaf", "sports", "betting", "sportsbook", "api", "library"]
    need_hits = sum(1 for t in need_terms if has_term(tl, t))
    if src in ("github", "pypi", "hf_datasets", "hf_models", "baseline_probe", "kalshi_series", "polymarket_gamma") or meta.get("tag") == "tool":
        if not cats and src not in ("pypi", "baseline_probe", "kalshi_series", "polymarket_gamma"):
            return None
        if not sports and not any(t in tl for t in ("sports", "betting", "odds", "copula", "copulas", "vine copula", "monte carlo", "simulation", "injury", "play-by-play", "kalshi", "polymarket")):
            if src != "pypi":
                return None
        if OFF_SPORT_RE.search(text) and not sports:
            return None
    else:
        return None
    relevance = min(1.0, 0.45 * min(1.0, len(sports) / 2.0) + 0.35 * min(1.0, need_hits / 4.0) + 0.20 * min(1.0, len(cats) / 2.0))
    ts = parse_ts(item.get("published"))
    age_days = (time.time() - ts) / 86400.0 if ts > 0 else 9999
    if age_days <= 365:
        recency = 1.0
    elif age_days <= 730:
        recency = 0.7
    elif age_days <= 1095:
        recency = 0.5
    else:
        recency = 0.3
    if src == "github":
        stars = meta.get("stars") or 0
        adoption = min(1.0, math.log10(stars + 1) / 3.3)
    elif src in ("hf_datasets", "hf_models"):
        dl = meta.get("downloads") or 0
        adoption = max(0.25, min(1.0, math.log10(dl + 1) / 4.5)) if dl else 0.25
    elif src == "pypi":
        adoption = 0.55
    elif src == "baseline_probe":
        adoption = 0.75
    elif src in ("kalshi_series", "polymarket_gamma"):
        adoption = 0.75
    else:
        adoption = 0.35
    cost_class, cost_hint, price = classify_cost(item, text, cats)
    openness = 1.0 if cost_class == "free" else (0.7 if cost_class == "free_tier" else 0.45)
    if meta.get("gated"):
        openness = 0.4
    score = 10.0 * (0.35 * relevance + 0.25 * recency + 0.20 * adoption + 0.20 * openness)
    if src == "baseline_probe" and not meta.get("probe_ok"):
        score -= 2.0
    if src == "github" and (meta.get("license") in ("none", "NOASSERTION", "")):
        score -= 0.4
    if src == "gnews" and meta.get("tag") != "tool":
        return None
    if re.search(r"\b(mod tools?|video game|playoff pool|lineup optimizer|dfs picks|fantasy football|fantasy hockey|fantasy baseball)\b", tl):
        score -= 2.0
    score = max(0.0, min(10.0, score))
    eligible = score >= TOOL_ELIGIBLE_MIN and bool(cats or src in ("pypi", "baseline_probe"))
    return {"score": round(score, 2), "cats": cats[:3], "sports": sports,
            "cost_class": cost_class, "cost_hint": cost_hint, "price_usd": price,
            "relevance": round(relevance, 2), "recency": recency, "adoption": round(adoption, 2),
            "openness": openness, "eligible": eligible}


# ------------------------------------------------------------------ enrichment / merging

def fetch_readme_excerpt(full_name):
    if not full_name or "/" not in full_name:
        return ""
    url = "https://raw.githubusercontent.com/%s/HEAD/README.md" % full_name
    status, data, lat = http_get(url, timeout=8, max_bytes=60000)
    if status != 200:
        return ""
    txt = data.decode("utf-8", "replace")
    txt = re.sub(r"```.*?```", " ", txt, flags=re.S)
    txt = re.sub(r"!\[[^\]]*\]\([^\)]*\)", " ", txt)
    txt = re.sub(r"https?://\S+", " ", txt)
    return clean_text(txt, 520)


def infer_method_profile(tags, tl):
    has = lambda b: b in tags
    timing = "unknown"
    if has("clv_timing"):
        timing = "early/pre-lock or closing-line timing (line movement / CLV focus)"
    elif has("market_microstructure") and "live" in tl:
        timing = "in-game / live"
    elif has("mechanics_injury_goalie"):
        timing = "early news window (injury/lineup/goalie before line adjusts)"
    market = "unknown"
    if has("alt_lines_periods"):
        market = "alt-line ladders and/or 1Q/1H/period or player-prop markets"
    elif has("market_microstructure"):
        market = "sportsbook/Kalshi/Polymarket microstructure (no-vig, order book, limits)"
    elif has("positive_correlation"):
        market = "parlay / same-game stack"
    corr = "uses positive-correlation / joint-distribution framing" if has("positive_correlation") else "no correlation angle in snippet"
    cash = "cash-out / hedge / live angle mentioned" if has("cash_out_hedging") else "no cash-out habit stated in snippet"
    parts = []
    if has("clv_timing"):
        parts.append("tracks CLV / closing-line timing")
    if has("alt_lines_periods"):
        parts.append("works alternate lines or 1Q/1H/period/prop markets")
    if has("positive_correlation"):
        parts.append("exploits positive correlation / joint distribution")
    if has("mechanics_injury_goalie"):
        parts.append("attacks injury/lineup/goalie/umpire mechanics early")
    if has("market_microstructure"):
        parts.append("focuses on market microstructure / no-vig / order-book / limits")
    if has("verification_quant"):
        parts.append("publishes calibration/backtest/tracked-record evidence")
    if has("cash_out_hedging"):
        parts.append("uses cash-out / hedging / live moves")
    if not parts:
        parts.append("substance signal present but method not yet clear; needs follow-up")
    return {"timing_window": timing, "market_type": market, "correlation_use": corr,
            "cash_out_habit": cash, "summary": "; ".join(parts)}


def fmt_pub(s):
    ts = parse_ts(s)
    if ts > 0:
        try:
            return dt.datetime.fromtimestamp(ts, PT).strftime("%Y-%m-%d %H:%M %Z")
        except Exception:
            pass
    return str(s or "")[:24]


def snippet_quote(item, limit=300):
    q = item.get("snippet") or item.get("title") or ""
    return clean_text(q, limit)


def merge_candidate(state, item, ev):
    key = ev["identity"]
    cands = state.setdefault("candidates", {})
    cand = cands.get(key)
    now = now_pt().isoformat(timespec="seconds")
    if not cand:
        cand = {"key": key, "platform": ev["platform"], "handle": ev["handle"],
                "display": ev["display"], "sports": [], "tags": {}, "evidence": [],
                "posts": 0, "best_score": 0.0, "first_seen": now, "last_seen": now,
                "hypothesis_id": "", "hypothesis_file": "", "followup_queued": False}
        cands[key] = cand
    old = cand.get("best_score", 0.0)
    cand["platform"] = ev["platform"]
    cand["handle"] = ev["handle"]
    cand["display"] = ev["display"]
    cand["best_score"] = max(old, ev["score"])
    cand["last_seen"] = now
    cand["sports"] = list(dict.fromkeys((cand.get("sports") or []) + ev["sports"]))[:6]
    tags = cand.setdefault("tags", {})
    for t in ev["tags"]:
        tags[t] = tags.get(t, 0) + 1
    if ev["score"] >= old or not cand.get("best_snippet"):
        cand["best_snippet"] = snippet_quote(item, 340)
        cand["best_url"] = item.get("url", "")
        cand["best_title"] = item.get("title", "")
        cand["clout"] = ev.get("clout", "unknown")
        cand["clout_note"] = ev.get("clout_note", "")
        cand["clout_metric"] = ev.get("clout_metric")
        cand["best_publisher"] = item.get("publisher", "")
        cand["best_published"] = item.get("published", "")
    evid = cand.setdefault("evidence", [])
    if not any(e.get("url") == item.get("url") for e in evid):
        evid.append({"title": item.get("title", "")[:180], "url": item.get("url", ""),
                     "snippet": snippet_quote(item, 260), "publisher": item.get("publisher", ""),
                     "published": str(item.get("published") or ""), "score": ev["score"],
                     "source": item.get("source", "")})
        evid.sort(key=lambda x: -x.get("score", 0))
        del evid[MAX_EVIDENCE_PER_CAND:]
        cand["posts"] = len(evid)
    cand["tags_sorted"] = [k for k, v in sorted(tags.items(), key=lambda kv: (-kv[1], kv[0]))]
    tl = ("%s %s" % (cand.get("best_snippet", ""), item.get("snippet", ""))).lower()
    cand["profile"] = infer_method_profile(cand["tags_sorted"], tl)
    return cand


def tool_key(item):
    src = item.get("source", "")
    meta = item.get("meta") or {}
    if src == "github":
        return "github:" + (meta.get("full_name") or item.get("title", "")).lower()
    if src == "pypi":
        return "pypi:" + (meta.get("package") or item.get("title", "")).lower()
    if src in ("hf_datasets", "hf_models"):
        return src + ":" + (meta.get("id") or item.get("title", "")).lower()
    if src in ("baseline_probe", "kalshi_series", "polymarket_gamma"):
        return "feed:" + slugify(item.get("title", ""), 5)
    return "web:" + slugify(item.get("publisher", "") + " " + item.get("title", ""), 5)


def merge_tool(state, item, te):
    key = tool_key(item)
    tools = state.setdefault("tools", {})
    meta = item.get("meta") or {}
    t = tools.get(key)
    now = now_pt().isoformat(timespec="seconds")
    src = item.get("source", "")
    if src == "github":
        ttype = "github_repo"
        lic = meta.get("license") or "none"
        adoption = meta.get("stars", 0)
    elif src == "pypi":
        ttype = "pypi_package"
        lic = meta.get("license") or "unknown"
        adoption = meta.get("version") or ""
    elif src in ("hf_datasets", "hf_models"):
        ttype = "hf_" + meta.get("kind", "dataset")
        lic = meta.get("license") or "unknown"
        adoption = meta.get("downloads", 0)
    elif src in ("baseline_probe", "kalshi_series", "polymarket_gamma"):
        ttype = "free_feed"
        lic = meta.get("license") or "public endpoint (terms apply)"
        adoption = "live"
    else:
        ttype = "blog_or_feed"
        lic = "unknown"
        adoption = ""
    if not t:
        t = {"key": key, "name": item.get("title", ""), "url": item.get("url", ""), "type": ttype,
             "source": src, "first_seen": now}
        tools[key] = t
    t["last_seen"] = now
    t["name"] = item.get("title", t.get("name", ""))[:160]
    t["url"] = item.get("url", t.get("url", ""))
    t["type"] = ttype
    t["category"] = (te.get("cats") or [t.get("category") or "other"])[0]
    t["categories"] = te.get("cats") or t.get("categories") or []
    t["snippet"] = clean_text(item.get("snippet", t.get("snippet", "")), 360)
    t["license"] = lic
    t["adoption"] = adoption
    t["language"] = meta.get("language") or t.get("language") or ""
    t["version"] = meta.get("version") or t.get("version") or ""
    t["published"] = str(item.get("published") or t.get("published") or "")
    t["last_modified"] = meta.get("pushed_at") or meta.get("last_modified") or meta.get("upload_time") or t.get("last_modified") or ""
    t["sports"] = list(dict.fromkeys((t.get("sports") or []) + te.get("sports", [])))[:6]
    t["best_score"] = max(t.get("best_score", 0.0), te["score"])
    t["score"] = round(t["best_score"], 2)
    t["cost_class"] = te["cost_class"]
    t["cost_hint"] = te["cost_hint"]
    t["price_usd"] = te.get("price_usd")
    t["live_status"] = meta.get("live_status") or t.get("live_status") or ""
    t["core6_count"] = meta.get("core6_series", meta.get("core6_events", t.get("core6_count")))
    t["stars"] = meta.get("stars") if src == "github" else t.get("stars")
    t["downloads"] = meta.get("downloads") if src in ("hf_datasets", "hf_models") else t.get("downloads")
    return t


def prune_tools(state):
    tools = state.get("tools") or {}
    drop = []
    for k, t in tools.items():
        blob = (t.get("name", "") + " " + t.get("snippet", "")).lower()
        blob_u = re.sub(r"[_]+", " ", blob)
        if t.get("source") == "gnews" and not gnews_tool_ok(blob):
            drop.append(k)
        elif OFF_SPORT_RE.search(blob) and not re.search(r"\b(nba|nfl|nhl|mlb|ncaab|ncaaf)\b", blob_u):
            drop.append(k)
        elif t.get("source") == "hf_models":
            if not re.search(r"\b(betting|odds|prediction|predict|simulation|calibrat|copula|sportsbook|kalshi|polymarket)\b", blob_u):
                drop.append(k)
        elif t.get("source") == "hf_datasets" and not hf_dataset_ok(blob, blob_u):
            drop.append(k)
        elif re.search(r"\b(mod tools?|video game|playoff pool|lineup optimizer|dfs picks|siriusxm|channel database)\b", blob_u):
            drop.append(k)
        elif re.search(r"\b(fantasy sports|fantasy-leagues|fantasy football|fantasy hockey|fantasy baseball)\b", blob_u) and not re.search(r"\b(odds|betting|sportsbook|play-by-plays?)\b", blob_u):
            drop.append(k)
    for k in drop:
        tools.pop(k, None)
    cands = state.get("candidates") or {}
    cd = []
    for k, c in cands.items():
        title = (c.get("best_title") or "").lower()
        blob = title + " " + (c.get("best_snippet") or "").lower()
        if OFF_SPORT_RE.search(blob) and not re.search(r"\b(nba|nfl|nhl|mlb|ncaab|ncaaf)\b", title):
            if not detect_sports(title):
                cd.append(k)
    for k in cd:
        cands.pop(k, None)
    hyps = state.get("hypotheses") or []
    if hyps:
        state["hypotheses"] = [h for h in hyps if h.get("identity_key") in cands]


def trim_state(state):
    prune_tools(state)
    cands = state.get("candidates", {})
    if len(cands) > MAX_CANDIDATES:
        keep = sorted(cands.items(), key=lambda kv: (-kv[1].get("best_score", 0), kv[0]))[:MAX_CANDIDATES]
        state["candidates"] = dict(keep)
    tools = state.get("tools", {})
    if len(tools) > MAX_TOOLS:
        keep = sorted(tools.items(), key=lambda kv: (-kv[1].get("score", 0), kv[0]))[:MAX_TOOLS]
        state["tools"] = dict(keep)
    auth = state.get("author_counts", {})
    if len(auth) > 500:
        state["author_counts"] = dict(sorted(auth.items(), key=lambda kv: -kv[1])[:500])
    fups = state.get("followups", [])
    if len(fups) > 200:
        state["followups"] = fups[-200:]


# ------------------------------------------------------------------ follow-ups

def queue_followup(state, cand):
    if cand.get("followup_queued"):
        return 0
    fups = state.setdefault("followups", [])
    pl, hd = cand.get("platform"), cand.get("handle")
    due = state.get("cycles", 0) + 1
    jobs = []
    override = (pl, hd, cand.get("display", hd))
    if pl == "x" and hd and hd != "unknown":
        jobs.append({"engine": "gnews", "query": 'site:x.com "%s" (NBA OR NFL OR NHL OR MLB OR NCAAB OR NCAAF)' % hd,
                     "tag": "sharp", "kind": "x_author"})
    elif pl == "reddit" and hd and hd != "unknown":
        jobs.append({"engine": "pullpush_author", "query": hd, "tag": "sharp", "kind": "reddit_author"})
    elif pl == "github" and hd:
        jobs.append({"engine": "github", "query": "user:%s (NBA OR NFL OR NHL OR MLB OR betting OR analytics)" % hd,
                     "tag": "sharp", "sort": "updated", "kind": "github_user"})
    elif pl == "arxiv" and hd and hd != "unknown":
        jobs.append({"engine": "arxiv", "query": 'au:"%s"' % hd, "tag": "method", "kind": "arxiv_author"})
    elif pl in ("substack", "medium", "web") and hd:
        jobs.append({"engine": "gnews", "query": '"%s" (NBA OR NFL OR NHL OR MLB) (model OR backtest OR CLV OR calibration)' % hd,
                     "tag": "sharp", "kind": "site_archive"})
    added = 0
    for jb in jobs[:1]:
        jb.update({"id": sha1("%s|%s|%s" % (cand["key"], jb["engine"], jb["query"]))[:12],
                   "identity_key": cand["key"], "identity_override": override,
                   "created": now_pt().isoformat(timespec="seconds"), "due_cycle": due, "done": False})
        if not any(x.get("id") == jb["id"] for x in fups):
            fups.append(jb)
            added += 1
    if added:
        cand["followup_queued"] = True
    return added


# ------------------------------------------------------------------ hypotheses

def build_hypothesis(primary_method, cand):
    title = cand.get("display") or cand.get("handle", "unknown")
    sports = ", ".join(cand.get("sports") or []) or "core-6"
    base = "Source candidate: %s (%s; hidden_sharp_score %.2f). Inferred from public text only - NOT verified P&L." % (
        title, cand.get("platform", ""), cand.get("best_score", 0.0))
    if primary_method == "clv_timing":
        h = ("Test a pre-lock CLV timing filter for %s: do legs selected in the inferred early/closing window earn positive "
             "CLV versus closing no-vig consensus and survive real-vig asks/fees?" % sports)
        test = ["Rebuild pregame line snapshots and ET slate dates from derived research parquets; never open protected DBs.",
                "Split by timing window (open -> pre-tip) and evaluate beat-the-close rate, calibration, then net ROI vs real-vig consensus and real Kalshi asks.",
                "Walk-forward folds; report date-clustered bootstrap CIs and BH correction across variants."]
    elif primary_method == "alt_lines_periods":
        h = ("Test alt-line ladder and 1Q/1H/period mispricing for %s: is calibration error larger on alternate lines "
             "and period markets than on full-game main lines?" % sports)
        test = ["Build period/alt-line outcome panels from public play-by-play/box-score derived files.",
                "Fit a period-aware model; compare fair probability vs real-vig consensus / real Kalshi ask; never use zero-vig translated_main_fair for ROI.",
                "Report calibration first, then net ROI with chronological folds and clustered CIs."]
    elif primary_method == "positive_correlation":
        h = ("Test positive-correlation / copula parlay stacks for %s: fit a joint distribution over legs and compare "
             "correlation-adjusted fair SGP price vs quoted parlay price." % sports)
        test = ["Fit Gaussian/vine copula on derived same-game leg outcomes (core-6); walk-forward calibration.",
                "Compare against independent-leg baseline and real quoted asks; include fees and leg-count cost map.",
                "If maker-priced, run research/freebuff_runs/maker_fill_simulator.py against fbq404_work/shadow_sim.parquet for adverse selection."]
    elif primary_method == "mechanics_injury_goalie":
        h = ("Test early injury/lineup/goalie/umpire shock capture for %s: does the first public news timestamp precede "
             "a full line move, leaving stale executable prices?" % sports)
        test = ["Timestamp public injury/lineup/goalie/umpire notices and join to pre-tip quotes on ET slate dates.",
                "Measure post-news price drift and whether pre-news quotes are still available and profitable after real vig/fees.",
                "Require full multi-date F3 quote coverage; clustered CIs across games."]
    elif primary_method == "market_microstructure":
        h = ("Test microstructure/maker-taker edge for %s: is no-vig consensus gap vs executable bid/ask large enough after "
             "fill-conditional adverse selection and fees?" % sports)
        test = ["Use real Kalshi asks/order book or real-vig consensus only; never claim ROI from fs_parlay_legs translated_main_fair.",
                "Run FBQ-400 maker_fill_simulator.py on fbq404_work/shadow_sim.parquet for fill-conditional adverse selection (strict min ask <= L at bid and bid+1c).",
                "Report net maker ROI after -0.81pp to -2.19pp adverse selection and date-clustered CIs."]
    elif primary_method == "cash_out_hedging":
        h = ("Test cash-out/hedge timing for %s: do live cash-out or hedge quotes lag fair in-game probability enough to "
             "beat fees and spread?" % sports)
        test = ["Requires a read-only live quote panel; do not touch recorders or live models.",
                "Compare cash-out quote to model fair live probability; include spread/fees and early-exit risk.",
                "Run as sandbox paper lane first; no real bets or trading APIs."]
    else:
        h = ("Reproduce the public calibration/backtest method from %s for %s and test whether it adds out-of-sample "
             "information beyond closing no-vig consensus." % (title, sports))
        test = ["Read the public post/code and rebuild features from derived core-6 panels; no protected DBs.",
                "Score calibration/Brier/log loss walk-forward, then net ROI vs real-vig asks; no synthetic-ask ROI.",
                "Report clustered CIs + BH correction; mark NO EDGE if it does not survive."]
    return h, test, base


HYP_ORDER = ["clv_timing", "mechanics_injury_goalie", "alt_lines_periods", "positive_correlation",
             "market_microstructure", "cash_out_hedging", "verification_quant"]


def write_hypothesis(cand, cycle):
    tags = [t for t in cand.get("tags_sorted", []) if t in HYP_ORDER]
    primary = tags[0] if tags else "verification_quant"
    h, test, base = build_hypothesis(primary, cand)
    date_compact = now_pt().strftime("%Y%m%d")
    slug = slugify((cand.get("display") or cand.get("handle") or "sharp") + " " + primary, 6)
    cid = "CAND-HS-%s-%s" % (date_compact, slug)
    path = os.path.join(CAND_DIR, cid + ".md")
    if os.path.exists(path):
        return cid, os.path.relpath(path, BASE), False
    lines = ["# %s - Hidden Sharp Backtest Hypothesis" % cid, "",
             "- **Created:** %s (crawler cycle %d)" % (now_pt().strftime("%Y-%m-%d %H:%M %Z"), cycle),
             "- **Assigned:** Devon (Alpha & Simulation backtest) + Marcus (Sandbox League paper lane)",
             "- **Status:** PENDING AUDIT - not backtested; do NOT treat as EDGE",
             "- **Source candidate:** %s (%s) - hidden_sharp_score %.2f" % (cand.get("display"), cand.get("platform"), cand.get("best_score", 0.0)),
             "- **Sport niche:** %s" % (", ".join(cand.get("sports") or []) or "core-6"),
             "- **Primary structural method:** `%s`" % primary,
             "- **All inferred method tags:** %s" % (", ".join(tags) or "n/a"),
             "- **Evidence note:** %s" % base, "",
             "## Evidence from public feed",
             "- Best title: %s" % (cand.get("best_title") or ""),
             "- Best URL: %s" % (cand.get("best_url") or ""),
             "- Quote: > %s" % (cand.get("best_snippet") or "")]
    for e in (cand.get("evidence") or [])[:3]:
        lines.append("- Other: [%s](%s) - %s" % ((e.get("title") or "")[:90], e.get("url") or "", e.get("publisher") or ""))
    lines += ["", "## Hypothesis", h, "", "## Test plan", ]
    for i, b in enumerate(test, 1):
        lines.append("%d. %s" % (i, b))
    lines += ["", "## Data & guardrails",
              "- Use derived public research parquets/JSONs only (ET slate-date joins, full multi-date F3 coverage); never open master.db / odds_hist.db / pm.db / snapshots.db.",
              "- Real-vig consensus or real Kalshi asks only; never claim taker/maker ROI from zero-vig translated_main_fair rows.",
              "- Maker-priced ROI must include maker_fill_simulator.py fill-conditional adverse selection.",
              "- No Dec 27+ holdout data; no bets or trading APIs; read-only research.", ""]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    rec = {"id": cid, "file": os.path.relpath(path, BASE), "identity_key": cand.get("key"),
           "display": cand.get("display"), "platform": cand.get("platform"), "sports": cand.get("sports"),
           "primary_method": primary, "score": cand.get("best_score", 0.0),
           "created": now_pt().isoformat(timespec="seconds"), "status": "PENDING_AUDIT"}
    append_jsonl(CAND_INDEX, rec)
    return cid, os.path.relpath(path, BASE), True


# ------------------------------------------------------------------ safe writes

def is_git_tracked(path):
    try:
        rel = os.path.relpath(path, REPO)
        r = subprocess.run(["git", "-C", REPO, "ls-files", "--error-unmatch", "--", rel],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        return r.returncode == 0
    except Exception:
        return False


def safe_write(path, text):
    target = path
    if os.path.exists(path) and is_git_tracked(path):
        base, ext = os.path.splitext(path)
        n = 2
        while os.path.exists("%s_v%d%s" % (base, n, ext)):
            n += 1
        target = "%s_v%d%s" % (base, n, ext)
    with open(target, "w", encoding="utf-8") as f:
        f.write(text)
    return target


# ------------------------------------------------------------------ paid baseline (existing verified report)

def parse_existing_odds_plans():
    plans = []
    if not os.path.exists(EXISTING_ODDS_REPORT):
        return plans
    try:
        with open(EXISTING_ODDS_REPORT, "r", encoding="utf-8", errors="ignore") as f:
            txt = f.read(120000)
    except Exception:
        return plans
    for m in re.finditer(r"\|\s*([A-Za-z0-9 ]+?)\s*\|\s*\**\$\s*(\d+)\**\s*\|\s*\**([\d,]+)\**\s*\|", txt):
        name, price, credits = m.group(1).strip(), int(m.group(2)), int(m.group(3).replace(",", ""))
        if name.lower() not in ("starter", "20k", "100k", "5m", "15m"):
            continue
        plans.append({"plan": "The Odds API - " + name, "price_usd": price, "credits": credits})
    val = {"Starter": 45.0, "20K": 90.0, "100K": 95.0, "5M": 98.0, "15M": 100.0}
    need_credits = 11764
    out = []
    for p in plans:
        short = p["plan"].split("- ")[-1].strip()
        v = val.get(short, 70.0)
        p["value"] = v
        p["roi"] = None if p["price_usd"] == 0 else round(v / p["price_usd"], 2)
        p["source"] = "research/FREE_ODDS_SOURCES.md (verified pricing; 11,764 credits/mo modeled need)"
        p["cover"] = "%d credits/mo; %s" % (p["credits"], "fits modeled 11,764/mo need" if p["credits"] >= need_credits else "evaluation only (< modeled need)")
        out.append(p)
    return out


# ------------------------------------------------------------------ report rendering

def report_candidates(state):
    cands = list((state.get("candidates") or {}).values())
    cands.sort(key=lambda c: (-c.get("best_score", 0), c.get("display", "")))
    good = [c for c in cands if c.get("best_score", 0) >= SHARP_REPORT_MIN]
    return good


def render_playbook(state):
    cyc = state.get("cycles", 0)
    now = now_pt().strftime("%Y-%m-%d %H:%M %Z")
    cands = report_candidates(state)
    lines = [
        "# Hidden Sharps Playbook - Zero-Grok Continuous Discovery", "",
        "- **Generated:** %s | **Crawl cycles:** %d" % (now, cyc),
        "- **Crawler:** `research/alpha_scanner/hidden_sharp_crawler.py` (stdlib only, zero Grok/LLM, read-only)",
        "- **Status:** READ-ONLY RESEARCH - every candidate and method here is **PENDING AUDIT / UNVERIFIED**. Nothing here is EDGE.",
        "- **Scope:** core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Zero non-sports. Anti-tout filter rejects promos, paid-pick sellers, VIP/Discord/Telegram, DFS pick'em promos, mainstream clout and generic picks.",
        "- **Clout rule:** public feeds do not expose follower counts. We score **substance over clout** and label a clout proxy (GitHub stars, Reddit upvotes, or indie-platform unknown). No follower number is invented.", "",
        "## How to read the hidden-sharp score",
        "`score = 10 x (0.30 evidence_math + 0.25 verification_code + 0.25 micro_mechanics + 0.20 market_exploit) + hidden_bonus - penalties`",
        "- evidence_math: CLV, calibration/Brier/log-loss, implied probability, copula/joint distribution, EV/Kelly, simulation.",
        "- verification_code: open code/repo/notebook, backtest/walk-forward/OOS, tracked record/ledger/timestamped proof.",
        "- micro_mechanics: microstructure/no-vig/order-book/limits + injury/lineup/goalie/bullpen/umpire/foul-trouble mechanics.",
        "- market_exploit: alt-line ladders, 1Q/1H/period markets, positive-correlation SGP, early/closing timing, cash-out/live.",
        "- hidden_bonus rewards quiet indie/low-star sources; main clout outlets and tout patterns are rejected or penalised.", "",
        "## Top discovered hidden-sharp candidates (ranked by substance)", "",
    ]
    if not cands:
        lines.append("No candidate cleared the score floor yet. Run more cycles (`--once --max-jobs 16`).")
    else:
        lines += ["| # | Score | Platform | Candidate | Sport niche | Inferred method tags | Clout proxy | Posts |",
                  "|---:|---:|---|---|---|---|---|---:|"]
        for i, c in enumerate(cands[:30], 1):
            tags = ", ".join((c.get("tags_sorted") or [])[:3]) or "-"
            lines.append("| %d | %.2f | %s | [%s](%s) | %s | %s | %s | %d |" % (
                i, c.get("best_score", 0), c.get("platform", ""), (c.get("display") or "").replace("|", "/"),
                c.get("best_url") or "", ", ".join(c.get("sports") or []) or "-", tags,
                c.get("clout", "unknown"), c.get("posts", 0)))
        lines.append("")
        lines.append("## Candidate cards (reverse-engineered methods - all UNVERIFIED)")
        lines.append("")
        for i, c in enumerate(cands[:15], 1):
            prof = c.get("profile") or {}
            lines.append("### %d. %s (%s) - hidden_sharp %.2f" % (i, c.get("display"), c.get("platform"), c.get("best_score", 0)))
            lines.append("- **Sport niche:** %s" % (", ".join(c.get("sports") or []) or "core-6 (unspecified)"))
            lines.append("- **Timing window:** %s" % prof.get("timing_window", "unknown"))
            lines.append("- **Market / alt-line vs 1Q-1H:** %s" % prof.get("market_type", "unknown"))
            lines.append("- **Positive-correlation use:** %s" % prof.get("correlation_use", "unknown"))
            lines.append("- **Cash-out habit:** %s" % prof.get("cash_out_habit", "unknown"))
            lines.append("- **Clout proxy:** %s - %s" % (c.get("clout", "unknown"), c.get("clout_note", "")))
            lines.append("- **Inferred method (UNVERIFIED):** %s" % prof.get("summary", "unknown"))
            if c.get("hypothesis_id"):
                lines.append("- **Backtest hypothesis:** `%s` (%s)" % (c.get("hypothesis_id"), c.get("hypothesis_file", "")))
            else:
                lines.append("- **Backtest hypothesis:** follow-up queued / below promotion floor")
            lines.append("- **Evidence (public posts):**")
            for e in (c.get("evidence") or []):
                lines.append("  - [%s](%s) - %s %s" % ((e.get("title") or "")[:110], e.get("url") or "", e.get("publisher") or "", fmt_pub(e.get("published"))))
                lines.append("    > %s" % (e.get("snippet") or "")[:260])
            lines.append("")
    # Method playbook aggregation
    lines += ["## Reverse-engineered structural method playbook", "",
              "Counts below use only discovered candidates that cleared the report floor. They describe public claims, not audited P&L.", ""]
    bucket_desc = {
        "clv_timing": "**CLV / timing window** - enter early or near close, measure beat-the-close; edge depends on timing information before lines move. Test: pre-lock snapshot CLV + real-vig net ROI.",
        "alt_lines_periods": "**Alt-line ladders and 1Q/1H/periods** - trade alternate lines or period/prop markets where calibration error is larger than main lines. Test: period-aware model vs real asks.",
        "positive_correlation": "**Positive-correlation stacks** - price same-game/parlay legs jointly (copula/joint distribution) instead of independent legs. Test: joint model vs quoted SGP price after fees.",
        "mechanics_injury_goalie": "**Early mechanics** - injury/lineup/goalie/bullpen/umpire/foul-trouble news before the line adjusts. Test: timestamp first public notice vs stale executable quote.",
        "market_microstructure": "**Microstructure** - no-vig consensus, order book, limits, maker/taker on sportsbook or Kalshi/Polymarket. Test: executable bid/ask + maker_fill_simulator adverse selection.",
        "verification_quant": "**Verifiable quant** - open code, calibration, walk-forward backtests and timestamped ledgers. Test: reproduce out-of-sample before believing any result.",
        "cash_out_hedging": "**Cash-out / hedging / live** - hedge or exit live when quote lags fair in-game probability. Test: read-only live quote panel; no recorder changes.",
    }
    for b in HYP_ORDER:
        members = [c for c in cands if b in (c.get("tags_sorted") or [])]
        if not members:
            continue
        lines.append("- %s - **%d candidate(s)**; avg score %.2f; top: %s" % (
            bucket_desc[b], len(members), sum(m.get("best_score", 0) for m in members) / len(members),
            "; ".join("%s (%.2f)" % (m.get("display"), m.get("best_score", 0)) for m in members[:3])))
    lines.append("")
    # distribution
    if cands:
        sport_ct, clout_ct = {}, {}
        for c in cands:
            for s in (c.get("sports") or []):
                sport_ct[s] = sport_ct.get(s, 0) + 1
            clout_ct[c.get("clout", "unknown")] = clout_ct.get(c.get("clout", "unknown"), 0) + 1
        lines.append("**Sport niche distribution:** " + ", ".join("%s=%d" % (k, v) for k, v in sorted(sport_ct.items(), key=lambda kv: -kv[1])))
        lines.append("")
        lines.append("**Clout-proxy distribution:** " + ", ".join("%s=%d" % (k, v) for k, v in sorted(clout_ct.items(), key=lambda kv: -kv[1])))
        lines.append("")
    # hypotheses
    lines += ["## Backtestable hypotheses for Devon + Marcus", "",
              "Auto-generated from discovered structural methods. Status: **PENDING AUDIT**; no result is EDGE.", ""]
    hyps = state.get("hypotheses") or []
    if hyps:
        lines += ["| ID | Primary method | Candidate | Sport | Score | Assignee | File |",
                  "|---|---|---|---|---:|---|---|"]
        for h in hyps[-40:]:
            lines.append("| %s | %s | %s | %s | %.2f | Devon + Marcus | `%s` |" % (
                h.get("id"), h.get("primary_method"), h.get("display", ""), ", ".join(h.get("sports") or []) or "-",
                h.get("score", 0), h.get("file", "")))
    else:
        lines.append("No hypothesis cleared the promotion floor yet; run more cycles.")
    lines.append("")
    # followups & health
    fups = state.get("followups") or []
    pending = [f for f in fups if not f.get("done")]
    done = [f for f in fups if f.get("done")]
    lines += ["## Rabbit-hole follow-up queue", "",
              "Pending: **%d** | Done: **%d** (author archive, public code/dataset, critique expansion)." % (len(pending), len(done)), ""]
    for f in pending[:8]:
        lines.append("- [%s] %s: `%s` (due cycle %s)" % (f.get("kind", "followup"), f.get("engine"), f.get("query", "")[:150], f.get("due_cycle")))
    lines.append("")
    lines += ["## Source health & hard-lock compliance", ""]
    health = state.get("source_health") or {}
    if health:
        lines += ["| Engine | OK | Fail | Last status | Last error |", "|---|---:|---:|---:|---|"]
        for eng, h in sorted(health.items()):
            lines.append("| %s | %s | %s | %s | %s |" % (eng, h.get("ok", 0), h.get("fail", 0),
                                                     h.get("last_status"), (h.get("last_error") or "")[:90].replace("|", "/")))
        lines.append("")
    lines += ["- Zero Grok / zero LLM tokens. No API keys. Read-only HTTP only.",
              "- Never opens `master.db`, `odds_hist.db`, `pm.db`, `snapshots.db`, WAL/SHM, protected services (:8787), recorders, live models or Dec 27+ holdout data.",
              "- No bets, no trading APIs, no git commit/push. New files only: `hidden_sharp_*`, `HIDDEN_SHARPS_PLAYBOOK.md`, `hidden_sharp_candidates/*`.",
              "- Kalshi/Polymarket leaderboard endpoints returned 404/410 on probe; trader discovery uses public posts + sports market feeds and is health-logged.", ""]
    return "\n".join(lines)


def wiring_action(cat, t):
    acts = {
        "pbp_data": "Wire read-only: pull official play-by-play/box-score features, cache derived parquet (offload heavy joins to Agent37); never write protected DBs.",
        "odds_feed": "Wire read-only into research odds collector rotation; validate live priced markets and terms before automation; no bets/trading APIs.",
        "injury_feed": "Add to read-only injury/lineup monitor; timestamp first public notice; join on ET slate_date before testing.",
        "simulation_math": "Benchmark in Agent37 sandbox on 6-sport joint/copula/MC leg simulation; adopt only if faster and better calibrated.",
        "prediction_market": "Use public read-only market/orderbook snapshots in research; no trading API calls; gate on real asks.",
        "dataset": "Audit license and core-6 coverage; convert to derived research parquet on Agent37; require ET slate-date joins + full multi-date F3 coverage.",
        "scraper": "Audit license/terms; adapt as read-only research collector; never touch recorders, kalshi_refresh_loop, stall_watchdog or live loops.",
        "model_backtest": "Audit repo/method and reproduce on derived core-6 panels (walk-forward, real-vig); status PENDING AUDIT.",
    }
    return acts.get(cat, "Audit license/terms and evaluate in research-only sandbox; PENDING WIRE.")


def render_tool_scout(state):
    cyc = state.get("cycles", 0)
    now = now_pt().strftime("%Y-%m-%d %H:%M %Z")
    tools = list((state.get("tools") or {}).values())
    free = [t for t in tools if t.get("cost_class") in ("free", "free_tier") and t.get("score", 0) >= TOOL_REPORT_MIN]
    free.sort(key=lambda t: (-t.get("score", 0), t.get("name", "")))
    paid_disc = [t for t in tools if t.get("cost_class") == "paid" and t.get("score", 0) >= TOOL_REPORT_MIN]
    paid_disc.sort(key=lambda t: -(t.get("score", 0)))
    watch = [t for t in tools if t.get("cost_class") == "unknown" or (TOOL_ELIGIBLE_MIN <= t.get("score", 0) < TOOL_REPORT_MIN)]
    watch.sort(key=lambda t: (-t.get("score", 0), t.get("name", "")))
    plans = parse_existing_odds_plans()
    lines = [
        "# Tool Scout - Game-Changing Sports Tools, APIs, Datasets & Libraries", "",
        "- **Generated:** %s | **Crawl cycles:** %d" % (now, cyc),
        "- **Crawler:** `research/alpha_scanner/hidden_sharp_crawler.py` (zero-Grok, stdlib-only, read-only)",
        "- **Status:** PENDING WIRE / PENDING AUDIT. No live model or production pipeline was modified; wiring items go to `tool_scout_wiring_queue.json` for owner approval.",
        "- **Scope:** core-6 sports-data scrapers, play-by-play datasets, fast copula/Monte Carlo libraries, free/cheap odds or injury feeds, prediction-market APIs.", "",
        "## (A) Free / Open-Source - wire immediately", "",
        "Ranked by crawler relevance x freshness x adoption x openness. Free feeds are live-probed read-only (HTTP status logged).", "",
    ]
    if free:
        lines += ["| # | Score | Tool | Type / Category | What it gives us | Verified signal | Wiring action |",
                  "|---:|---:|---|---|---|---|---|"]
        for i, t in enumerate(free[:30], 1):
            sig = []
            if t.get("license"):
                sig.append("lic=" + str(t.get("license"))[:24])
            if t.get("stars") is not None:
                sig.append("%s stars" % t.get("stars"))
            if t.get("version"):
                sig.append("v" + str(t.get("version")))
            if t.get("downloads"):
                sig.append("%s dl" % t.get("downloads"))
            if t.get("live_status"):
                sig.append(str(t.get("live_status"))[:42])
            if t.get("core6_count") is not None:
                sig.append("core6=%s" % t.get("core6_count"))
            lines.append("| %d | %.2f | [%s](%s) | %s / %s | %s | %s | %s |" % (
                i, t.get("score", 0), (t.get("name") or "")[:70].replace("|", "/"), t.get("url", ""),
                t.get("type", ""), t.get("category", ""), (t.get("snippet") or "")[:150].replace("|", "/"),
                "; ".join(sig)[:150].replace("|", "/"), wiring_action(t.get("category", ""), t)[:170].replace("|", "/")))
    else:
        lines.append("No free tool cleared the report floor yet; run more cycles.")
    lines.append("")
    # wiring queue top
    lines += ["### Immediate wiring queue (top free items; research-only actions)", ""]
    qitems = []
    for t in free[:12]:
        qitems.append({"tool": t.get("name"), "url": t.get("url"), "category": t.get("category"),
                       "type": t.get("type"), "score": t.get("score"), "license": t.get("license"),
                       "sports": t.get("sports"), "action": wiring_action(t.get("category", ""), t),
                       "live_status": t.get("live_status", "")})
    for i, q in enumerate(qitems, 1):
        lines.append("%d. **[%s](%s)** (%s) - %s" % (i, (q["tool"] or "")[:80], q["url"], q["category"], q["action"]))
    if not qitems:
        lines.append("Queue empty.")
    lines.append("")
    # Paid upgrades
    lines += ["## (B) Paid upgrades - ranked strictly by ROI-per-dollar (for when bankroll scales)", "",
              "ROI-per-dollar index = value_score (0-100, coverage for core-6 + props/1Q-1H + history/injury) / monthly USD. Heuristic, not a revenue forecast. Free starter tiers are shown as entry points and are not ranked by ROI.", ""]
    paid_rows = []
    for p in plans:
        if p.get("price_usd", 0) > 0:
            paid_rows.append({"name": p["plan"], "price": p["price_usd"], "value": p["value"],
                              "roi": p["roi"], "cover": p["cover"], "source": p["source"],
                              "trigger": "Buy when scaling: modeled 11.8k credits/mo fits 20K; step up only if snapshots/books grow." if p["credits"] >= 11764 else "Top-up tier for large multi-sport snapshot volume."})
    free_entry = [p for p in plans if p.get("price_usd", 0) == 0]
    for t in paid_disc:
        price = t.get("price_usd")
        val = round(min(100.0, t.get("score", 0) * 10.0), 1)
        if price and price > 0:
            paid_rows.append({"name": t.get("name"), "price": price, "value": val,
                              "roi": round(val / price, 2), "cover": (t.get("snippet") or "")[:120],
                              "source": "crawled %s" % t.get("url", ""),
                              "trigger": "Evaluate quote against open-source alternative before buying."})
        else:
            watch.append(t)
    paid_rows.sort(key=lambda r: -(r.get("roi") or 0))
    if free_entry:
        for p in free_entry:
            lines.append("- **Entry tier (free, not ROI-ranked):** %s - $%d, %s. %s" % (p["plan"], p["price_usd"], p["cover"], p["source"]))
        lines.append("")
    if paid_rows:
        lines += ["| Rank | Upgrade / plan | Monthly USD | Coverage / value | Value score | ROI-per-dollar | Buy trigger | Source |",
                  "|---:|---|---:|---|---:|---:|---|---|"]
        for i, r in enumerate(paid_rows[:20], 1):
            lines.append("| %d | %s | $%s | %s | %.0f | %s | %s | %s |" % (
                i, (r.get("name") or "")[:70].replace("|", "/"), r.get("price"),
                (r.get("cover") or "")[:140].replace("|", "/"), r.get("value", 0),
                r.get("roi"), (r.get("trigger") or "").replace("|", "/"), (r.get("source") or "")[:100].replace("|", "/")))
    else:
        lines.append("No paid upgrade ranked yet.")
    lines.append("")
    # Watchlist
    lines += ["## (C) Watchlist / unverified blog or feed discoveries", ""]
    if watch:
        lines += ["| Score | Item | Type | Cost hint | Note |", "|---:|---|---|---|---|"]
        for t in watch[:25]:
            lines.append("| %.2f | [%s](%s) | %s | %s | %s |" % (
                t.get("score", 0), (t.get("name") or "")[:80].replace("|", "/"), t.get("url", ""),
                t.get("type", ""), (t.get("cost_hint") or "")[:70].replace("|", "/"), (t.get("snippet") or "")[:150].replace("|", "/")))
    else:
        lines.append("None yet.")
    lines.append("")
    lines += ["## Coverage by discovery engine", ""]
    tools_by_src = {}
    for t in tools:
        tools_by_src[t.get("source", "?")] = tools_by_src.get(t.get("source", "?"), 0) + 1
    lines.append("Tracked tools by source: " + ", ".join("%s=%d" % (k, v) for k, v in sorted(tools_by_src.items(), key=lambda kv: -kv[1])))
    lines.append("")
    lines += ["## Source health & hard-lock compliance", ""]
    health = state.get("source_health") or {}
    if health:
        lines += ["| Engine | OK | Fail | Last status | Last error |", "|---|---:|---:|---:|---|"]
        for eng, h in sorted(health.items()):
            lines.append("| %s | %s | %s | %s | %s |" % (eng, h.get("ok", 0), h.get("fail", 0),
                                                     h.get("last_status"), (h.get("last_error") or "")[:90].replace("|", "/")))
        lines.append("")
    lines += ["- Crawled engines: GitHub repo search, PyPI JSON lookups, HuggingFace datasets/models API, Google News RSS (GitHub/PyPI/HF/blogs), arXiv, Hacker News, Reddit PullPush (+ direct health probe), X public via Google News/nitter probe, Kalshi sports series, Polymarket Gamma sports events, live free-feed probes.",
              "- PyPI HTML search is challenge-limited from this box; PyPI coverage uses JSON metadata lookups plus GitHub/GNews discovery. Leaderboard endpoints for Kalshi/Polymarket return 404/410 and are health-logged.",
              "- Zero Grok/LLM tokens; no protected DBs (master.db/odds_hist.db/pm.db/snapshots.db), no recorders/live models/:8787, no Dec 27+ holdout, no bets/trading APIs, no git commit/push.", ""]
    return "\n".join(lines)


# ------------------------------------------------------------------ state / cycle

def load_seen():
    urls, titles = set(), set()
    if not os.path.exists(SEEN):
        return urls, titles
    try:
        with open(SEEN, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if rec.get("url_hash"):
                    urls.add(rec["url_hash"])
                if rec.get("title_hash"):
                    titles.add(rec["title_hash"])
    except Exception:
        pass
    return urls, titles


def update_health(state, engine, res):
    h = state.setdefault("source_health", {}).setdefault(
        engine, {"ok": 0, "fail": 0, "last_status": 0, "last_error": "", "last_checked": ""})
    if res.get("ok"):
        h["ok"] = h.get("ok", 0) + 1
    else:
        h["fail"] = h.get("fail", 0) + 1
    h["last_status"] = res.get("status", 0)
    h["last_error"] = clean_text(str(res.get("error") or ""), 160)
    h["last_checked"] = now_pt().isoformat(timespec="seconds")


def build_wiring_queue(state):
    tools = list((state.get("tools") or {}).values())
    free = [t for t in tools if t.get("cost_class") in ("free", "free_tier") and t.get("score", 0) >= TOOL_REPORT_MIN]
    free.sort(key=lambda t: (-t.get("score", 0), t.get("name", "")))
    items = []
    for i, t in enumerate(free[:12], 1):
        items.append({"rank": i, "tool": t.get("name"), "url": t.get("url"), "type": t.get("type"),
                      "category": t.get("category"), "score": t.get("score"), "license": t.get("license"),
                      "sports": t.get("sports"), "live_status": t.get("live_status", ""),
                      "action": wiring_action(t.get("category", ""), t)})
    return {"generated": now_pt().isoformat(timespec="seconds"), "cycles": state.get("cycles", 0),
            "note": "Research-only wiring queue for owner approval. No live models, recorders, protected DBs, bets or trading APIs touched.",
            "items": items}


TOOL_ONLY_SOURCES = {"pypi", "hf_datasets", "hf_models", "kalshi_series", "polymarket_gamma", "baseline_probe"}
REFRESH_SOURCES = {"pypi", "hf_datasets", "hf_models", "kalshi_series", "polymarket_gamma", "baseline_probe"}


def run_cycle(args, lock_handle=None):
    t0 = time.time()
    dry = args.dry_run
    state = load_json(STATE, {}) or {}
    state.setdefault("version", 1)
    state.setdefault("cycles", 0)
    state.setdefault("job_cursor", 0)
    state.setdefault("source_health", {})
    state.setdefault("candidates", {})
    state.setdefault("tools", {})
    state.setdefault("hypotheses", [])
    state.setdefault("followups", [])
    state.setdefault("author_counts", {})
    state.setdefault("stats", {})
    cycle = state.get("cycles", 0) + 1
    urls_seen, titles_seen = load_seen()
    if dry:
        urls_seen, titles_seen = set(urls_seen), set(titles_seen)
    # due followups
    due = [f for f in state.get("followups", []) if not f.get("done") and f.get("due_cycle", 0) <= cycle]
    due = due[:max(0, args.max_followups)]
    jobs_run = []
    for f in due:
        jb = {"engine": f.get("engine"), "query": f.get("query", ""), "tag": f.get("tag", "sharp"),
              "sub": f.get("sub"), "sort": f.get("sort", "updated"),
              "identity_override": f.get("identity_override"), "kind": f.get("kind", "followup"),
              "followup_id": f.get("id")}
        jobs_run.append(jb)
    max_jobs = max(1, min(args.max_jobs, MAX_JOBS_CAP))
    budget = max(1, max_jobs - len(jobs_run))
    cursor = state.get("job_cursor", 0) % len(JOBS)
    for k in range(budget):
        jb = dict(JOBS[(cursor + k) % len(JOBS)])
        jb["kind"] = "baseline"
        jobs_run.append(jb)
    state["job_cursor"] = (cursor + budget) % len(JOBS)
    new_records = []
    sharp_merged = tool_merged = new_items = readme_fetches = 0
    followup_marks = {}
    top_cycle_cands = []
    top_cycle_tools = []
    for job in jobs_run:
        items, res = fetch_job(job)
        update_health(state, job["engine"], res)
        if job.get("followup_id"):
            followup_marks[job["followup_id"]] = {"done": True, "done_cycle": cycle, "hits": len(items)}
        for raw in items:
            item = normalize_item(raw, job)
            title, url = item.get("title"), item.get("url")
            if not title or not url:
                continue
            uh, th = sha1(url), norm_title_hash(title)
            src0 = item.get("source", "")
            if src0 not in REFRESH_SOURCES and (uh in urls_seen or th in titles_seen):
                continue
            urls_seen.add(uh)
            titles_seen.add(th)
            new_items += 1
            src = item.get("source", "")
            ev = sharp_eval(item)
            if (src == "github" and readme_fetches < MAX_GITHUB_README_PER_CYCLE and
                    not (item.get("meta") or {}).get("readme_fetched") and ev["groups"]["evidence_math"] + ev["groups"]["verification_code"] >= 0.8):
                excerpt = fetch_readme_excerpt((item.get("meta") or {}).get("full_name"))
                if excerpt:
                    item["snippet"] = (item.get("snippet", "") + " | README: " + excerpt)[:1200]
                    item["meta"]["readme_fetched"] = True
                    ev = sharp_eval(item)
                    readme_fetches += 1
            if src not in TOOL_ONLY_SOURCES and ev["eligible"]:
                cand = merge_candidate(state, item, ev)
                sharp_merged += 1
                if cand.get("best_score") == ev["score"]:
                    top_cycle_cands.append((ev["score"], cand.get("display"), cand.get("platform"), cand.get("key")))
                if ev["platform"] in ("x", "reddit", "github", "substack", "medium", "web", "community"):
                    ac = state["author_counts"]
                    ac[ev["identity"]] = ac.get(ev["identity"], 0) + 1
            te = tool_eval(item)
            if te and te["eligible"]:
                t = merge_tool(state, item, te)
                tool_merged += 1
                if t.get("score") == te["score"]:
                    top_cycle_tools.append((te["score"], t.get("name"), t.get("category"), t.get("cost_class")))
            new_records.append({"url_hash": uh, "title_hash": th, "ts": now_pt().isoformat(timespec="seconds"),
                                "source": src, "engine": job["engine"], "title": title[:140], "url": url[:200],
                                "sharp_eligible": bool(ev["eligible"]), "sharp_score": ev["score"],
                                "tool_eligible": bool(te and te["eligible"]),
                                "tool_score": te["score"] if te else None})
    for fid, mark in followup_marks.items():
        for f in state.get("followups", []):
            if f.get("id") == fid:
                f.update(mark)
    # hypotheses for Devon + Marcus
    hyps_new = 0
    if not dry:
        cands_sorted = sorted((state.get("candidates") or {}).values(),
                              key=lambda c: (-c.get("best_score", 0), c.get("key", "")))
        for c in cands_sorted:
            if hyps_new >= MAX_HYPS_PER_CYCLE:
                break
            if c.get("hypothesis_id") or c.get("best_score", 0) < HYP_SCORE_MIN or not c.get("tags_sorted"):
                continue
            cid, rel, created = write_hypothesis(c, cycle)
            c["hypothesis_id"] = cid
            c["hypothesis_file"] = rel
            if created:
                hyps_new += 1
                tags = [t for t in c.get("tags_sorted", []) if t in HYP_ORDER]
                state["hypotheses"].append({"id": cid, "file": rel, "identity_key": c.get("key"),
                                            "display": c.get("display"), "platform": c.get("platform"),
                                            "sports": c.get("sports"), "primary_method": tags[0] if tags else "verification_quant",
                                            "score": c.get("best_score", 0), "created": now_pt().isoformat(timespec="seconds"),
                                            "status": "PENDING_AUDIT"})
    # follow-ups for top candidates
    fup_added = 0
    if not dry:
        for c in sorted((state.get("candidates") or {}).values(),
                        key=lambda c: (-c.get("best_score", 0), c.get("key", ""))):
            if fup_added >= MAX_FOLLOWUPS_ADD:
                break
            if c.get("followup_queued") or c.get("best_score", 0) < 6.2:
                continue
            fup_added += queue_followup(state, c)
    # summary state
    elapsed = time.time() - t0
    state["cycles"] = cycle
    state["updated"] = now_pt().isoformat(timespec="seconds")
    state["stats"]["items_new_total"] = state["stats"].get("items_new_total", 0) + new_items
    state["stats"]["sharp_merged_total"] = state["stats"].get("sharp_merged_total", 0) + sharp_merged
    state["stats"]["tool_merged_total"] = state["stats"].get("tool_merged_total", 0) + tool_merged
    summary = {"cycle": cycle, "elapsed_s": round(elapsed, 1), "jobs": len(jobs_run),
               "items_new": new_items, "sharp_merged": sharp_merged, "tool_merged": tool_merged,
               "hypotheses_new": hyps_new, "followups_run": len(due), "followups_added": fup_added,
               "candidates_tracked": len(state.get("candidates") or {}),
               "tools_tracked": len(state.get("tools") or {}), "readme_fetches": readme_fetches}
    state["last_summary"] = summary
    trim_state(state)
    if not dry:
        save_json(STATE, state)
        with open(SEEN, "a", encoding="utf-8") as f:
            for rec in new_records:
                f.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
        pb = safe_write(PLAYBOOK, render_playbook(state))
        ts = safe_write(TOOL_SCOUT, render_tool_scout(state))
        wq = safe_write(WIRING_QUEUE, json.dumps(build_wiring_queue(state), ensure_ascii=False, indent=1) + "\n")
    else:
        pb = ts = wq = "(dry-run: no files written)"
    log("cycle %d done in %.1fs: jobs %d | new items %d | sharp merged %d | tools merged %d | hyps +%d | followups run %d add %d"
        % (cycle, elapsed, len(jobs_run), new_items, sharp_merged, tool_merged, hyps_new, len(due), fup_added))
    for s, disp, plat, key in sorted(top_cycle_cands, reverse=True)[:5]:
        log("  sharp %.2f %s [%s]" % (s, disp, plat))
    for s, name, cat, cc in sorted(top_cycle_tools, reverse=True)[:5]:
        log("  tool  %.2f %s [%s/%s]" % (s, (name or "")[:70], cat, cc))
    if dry:
        log("dry-run: %s" % pb)
    else:
        log("wrote %s | %s | %s" % (os.path.relpath(pb, REPO), os.path.relpath(ts, REPO), os.path.relpath(wq, REPO)))
    return state


def acquire_lock():
    f = open(LOCK, "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("hidden_sharp_crawler: another instance holds the lock; exiting", file=sys.stderr)
        sys.exit(0)
    f.write(str(os.getpid()))
    f.flush()
    return f


def main():
    ap = argparse.ArgumentParser(description="24/7 zero-Grok hidden sharp and tool discovery crawler")
    ap.add_argument("--once", action="store_true", help="run one cycle and exit (default)")
    ap.add_argument("--daemon", action="store_true", help="loop forever, sleeping --interval seconds between cycles")
    ap.add_argument("--dry-run", action="store_true", help="fetch + score only; write no files")
    ap.add_argument("--interval", type=int, default=1800, help="seconds between cycles in --daemon mode")
    ap.add_argument("--max-jobs", type=int, default=DEFAULT_MAX_JOBS, help="rotating jobs per cycle")
    ap.add_argument("--max-followups", type=int, default=MAX_FOLLOWUPS_RUN, help="due followups per cycle")
    ap.add_argument("--version", action="store_true")
    args = ap.parse_args()
    if args.version:
        print("hidden_sharp_crawler 1.0 (stdlib-only, zero-grok)")
        return 0
    if args.daemon and args.once:
        ap.error("choose --once or --daemon, not both")
    lock_handle = None if args.dry_run else acquire_lock()
    stop = {"flag": False}

    def _sig(signum, frame):
        stop["flag"] = True

    signal.signal(signal.SIGTERM, _sig)
    signal.signal(signal.SIGINT, _sig)
    if args.daemon:
        log("daemon start pid %d interval %ds max_jobs %d" % (os.getpid(), args.interval, args.max_jobs))
        while not stop["flag"]:
            try:
                run_cycle(args, lock_handle)
            except Exception as e:
                log("cycle error: %r" % (e,))
            slept = 0
            while slept < args.interval and not stop["flag"]:
                time.sleep(min(5, args.interval - slept))
                slept += 5
        log("daemon stop pid %d" % os.getpid())
    else:
        run_cycle(args, lock_handle)
    try:
        if lock_handle:
            lock_handle.close()
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())

