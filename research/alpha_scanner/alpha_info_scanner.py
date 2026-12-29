#!/usr/bin/env python3
"""Alpha Info Scanner - 24/7 zero-Grok-token edge discovery for master-betting.

Standalone, stdlib-only, low-RAM (< 50 MB target) scanner that continuously pulls
sports-betting / quant / prediction-market ideas from free public feeds:
  * Reddit (PullPush archive API + direct RSS/JSON fallback; direct Reddit is 403/429 from this box)
  * arXiv API (papers) and SSRN via Google News RSS
  * GitHub search API (repos) + Google News RSS site:github.com
  * Scribd and public quant PDFs via Google News RSS site:scribd.com
  * Substacks, blogs, YouTube, beat writers, market microstructure, referee/umpire/weather/travel
    mechanics, adjacent quant fields - rotating Google News RSS + HN Algolia queries
  * Rabbit-hole follow-ups: high-signal hits queue 2-3 targeted follow-up searches
    (author's other work, public code/datasets, critiques) processed in later cycles

Outputs (all under research/alpha_scanner/):
  ALPHA_DIGEST.md       append-only top-decile findings per cycle
  seen.jsonl            dedupe ledger (URL hash + normalized title hash)
  candidates/           hypothesis stubs promoted for Claude / Freebuff / DAEX audit
  followup_queue.json   rabbit-hole follow-up queue
  state.json            rotation cursor, source health, cycle counter
  novelty_corpus.json   compact term set from existing repo reports (novelty baseline)
  alpha_scanner.log     runtime log

HARD RULES obeyed: never opens *.db / *.db-wal / *.db-shm (master.db, odds_hist.db, pm.db,
snapshots.db), never touches recorders, scripts/kalshi_refresh_loop.sh, stall_watchdog,
port 8787, forever2.sh, live models, running processes, or the Dec 27+ holdout. No bets,
no trading APIs, no git commit/push. Writes only inside research/alpha_scanner/.

Usage:
  python3 alpha_info_scanner.py --once                 # one full scan cycle (writes outputs)
  python3 alpha_info_scanner.py --once --max-jobs 16   # wider first batch
  python3 alpha_info_scanner.py --dry-run              # fetch + score, print only, no writes
  python3 alpha_info_scanner.py --daemon --interval 1800
"""
import argparse
import datetime as dt
import fcntl
import glob
import hashlib
import html
import json
import math
import os
import re
import signal
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

BASE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(BASE, "..", ".."))
PT = ZoneInfo("America/Los_Angeles")

DIGEST = os.path.join(BASE, "ALPHA_DIGEST.md")
SEEN = os.path.join(BASE, "seen.jsonl")
CAND_DIR = os.path.join(BASE, "candidates")
CAND_INDEX = os.path.join(CAND_DIR, "index.jsonl")
FOLLOWUPS = os.path.join(BASE, "followup_queue.json")
STATE = os.path.join(BASE, "state.json")
CORPUS = os.path.join(BASE, "novelty_corpus.json")
LOG = os.path.join(BASE, "alpha_scanner.log")
LOCK = os.path.join(BASE, ".alpha_scanner.lock")

os.makedirs(CAND_DIR, exist_ok=True)

UA = "Mozilla/5.0 (compatible; master-betting-alpha-scanner/1.0; read-only research; zero-grok)"
MAX_BYTES = 1_500_000
REQUEST_SPACING = {"github": 6.5, "arxiv": 3.0, "pullpush": 4.0, "pullpush_author": 4.0,
                   "gnews": 0.5, "hn": 0.5, "reddit_direct": 2.0}
_LAST_FETCH = {}

# ------------------------------------------------------------------ tunables
DEFAULT_MAX_JOBS = 12
DEFAULT_MAX_FOLLOWUPS = 2
MAX_KEEP_PER_CYCLE = 12          # hard cap on digest rows per cycle
MIN_DIGEST_SCORE = 4.2           # sniper score floor for ALPHA_DIGEST.md
MIN_DIGEST_REL = 0.18            # must have some concrete sports/parlay relevance
CAND_MIN_SCORE = 5.8             # promote to candidates/ above this
CAND_MIN_TEST = 0.45
CAND_MIN_REL = 0.28
MAX_PROMOTE_PER_CYCLE = 3
MAX_NEW_FOLLOWUPS_PER_CYCLE = 6
NEAR_DUP_JACCARD = 0.78

# ------------------------------------------------------------------ job catalog
GNEWS_QUERIES = [
    # Scribd and public docs
    "site:scribd.com sports betting model",
    "site:scribd.com parlay correlation",
    "site:scribd.com player props",
    "site:scribd.com Kalshi",
    "site:scribd.com NBA prop model",
    "site:scribd.com betting research paper",
    # SSRN / scholar papers (SSRN direct is 403 from this box)
    "site:papers.ssrn.com sports betting",
    "site:papers.ssrn.com prediction market",
    "site:papers.ssrn.com parlay",
    "site:papers.ssrn.com NBA betting",
    # Substacks, blogs, sharp analytics
    "site:substack.com sports betting model",
    "site:substack.com parlay correlation",
    "site:substack.com NBA player props",
    "site:substack.com sports analytics betting",
    "site:medium.com sports betting model",
    "site:medium.com parlay correlation",
    # YouTube quant / betting podcasts
    "site:youtube.com sports betting model",
    "site:youtube.com NBA player prop model",
    "site:youtube.com parlay correlation",
    "site:youtube.com sports analytics sharp betting",
    # GitHub via news index (complements the GitHub API jobs)
    "site:github.com kalshi trading",
    "site:github.com sports betting model",
    "site:github.com polymarket sports",
    "site:github.com nba simulator",
    "site:github.com player props prediction",
    # Open-web sniper: sharp blogs, mechanics, microstructure
    "Pinnacle closing line value",
    "BetBash sports betting analytics",
    "Unabated sports betting research",
    "sharp sports analytics blog player props",
    "NBA prop model backtest",
    "NFL player props model regression",
    "hockey goalie fatigue model",
    "baseball umpire strike zone model",
    "NBA referee fouls study",
    "first quarter pace mismatch NBA",
    "Kalshi sports microstructure",
    "Polymarket sports market efficiency",
    "copula sports betting correlation",
    "Bayesian updating sports prediction",
    "options tail pricing market maker inventory",
    "closing line value betting research",
    "injury report lineup projection NBA model",
    "weather travel rest NFL betting",
    "same game parlay correlation research",
    "sports betting model filetype:pdf",
    "player prop distribution paper filetype:pdf",
    "parlay correlation study filetype:pdf",
    "university sports analytics paper player props",
    "prediction market calibration research",
    "sports betting exchange microstructure writeup",
    "backup goalie fatigue NHL",
    "umpire tendency baseball betting",
    "referee tendency basketball betting",
    "positive correlation player props same game",
    "Monte Carlo sports simulation parlay",
    "beat writer injury report projection model",
]

SPORT_CLAUSE = '(all:sports OR all:betting OR all:sportsbook OR all:basketball OR all:football OR all:hockey OR all:baseball)'

ARXIV_QUERIES = [
    'all:"sports betting"',
    'all:"prediction markets"',
    'all:"prediction market" AND all:calibration',
    'all:"player prop" OR all:"player props"',
    'all:"fantasy sports" AND all:predict',
    'all:parlay AND all:betting',
    'all:basketball AND all:prediction',
    'all:football AND all:"win probability"',
    'all:hockey AND all:prediction',
    'all:baseball AND all:prediction',
    'all:"market microstructure" AND all:betting',
    'all:copula AND all:sports',
    'all:"in-game" AND all:"win probability"',
    'all:"closing line" AND ' + SPORT_CLAUSE,
    'all:calibration AND all:sports',
    'all:kalshi OR all:polymarket',
    'all:injury AND all:sports AND all:prediction',
    'all:Bayesian AND all:sports AND all:prediction',
    'all:"Monte Carlo" AND all:sports',
    'all:betting AND all:"market efficiency"',
]

GITHUB_QUERIES = [
    "sports betting model", "nba prediction model", "nba player props", "nfl betting model",
    "nhl analytics", "baseball analytics", "play by play sports data", "kalshi api",
    "polymarket bot", "prediction market arbitrage", "parlay correlation", "sports simulator",
    "injury report nba", "umpire analytics", "referee basketball", "sports betting backtest",
    "kalshi trading", "polymarket sports", "player props prediction", "ncaab model",
]

REDDIT_JOBS = [
    ("algobetting", "model"), ("algobetting", "parlay"), ("algobetting", "closing line"),
    ("algobetting", "player props"), ("algobetting", "backtest"),
    ("sportsbook", "player props model"), ("sportsbook", "closing line"), ("sportsbook", "sharp"),
    ("Kalshi", "sports"), ("Kalshi", "arbitrage"), ("Kalshi", "microstructure"),
    ("Polymarket", "sports"), ("Polymarket", "arbitrage"),
    ("nba", "player props model"), ("nba", "pace"), ("nba", "injury minutes"),
    ("nfl", "player props model"), ("nfl", "injury"),
    ("hockey", "goalie"), ("hockey", "player props"),
    ("baseball", "umpire"), ("baseball", "player props"),
]

HN_QUERIES = ["kalshi", "polymarket", "prediction market", "sports betting", "sports analytics",
              "player props"]


def build_jobs():
    """Interleave engines so every cycle slice covers all source families."""
    seqs = [
        [{"engine": "gnews", "query": q, "tag": "gnews"} for q in GNEWS_QUERIES],
        [{"engine": "arxiv", "query": q, "tag": "arxiv"} for q in ARXIV_QUERIES],
        [{"engine": "github", "query": q, "tag": "github"} for q in GITHUB_QUERIES],
        [{"engine": "pullpush", "sub": s, "query": q, "tag": "reddit"} for s, q in REDDIT_JOBS],
        [{"engine": "hn", "query": q, "tag": "hn"} for q in HN_QUERIES],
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
STOPWORDS = set(
    "the a an and or of to in for on with by from at as is are was were be been being this that these those "
    "it its into over under about more most than then so such can could may might will would should do does "
    "did not no but if also their there they them we our you your his her he she who what when where which "
    "while how all any each some only own same very just too much many new using used use via per vs etc "
    "after before between during through without within against among across up down out off again further "
    "once here both few other others why".split()
)

# Direct relevance to 85-95%+ parlay legs, positive-correlation stacks, 1Q/1H, market microstructure.
RELEVANCE_TERMS = [
    ("same game parlay", 1.30), ("same-game parlay", 1.30), ("same game", 0.35),
    ("parlay", 0.95), ("parlay leg", 1.10), ("sgp", 0.95),
    ("positive correlation", 1.25), ("correlation", 0.90), ("correlated", 0.75),
    ("joint distribution", 1.05), ("joint probability", 0.95), ("copula", 0.95),
    ("first quarter", 1.05), ("1q", 0.55), ("first half", 1.05), ("1h", 0.45),
    ("first-quarter", 1.05), ("first-half", 1.05),
    ("player prop", 1.10), ("player props", 1.10), ("prop bet", 0.95), ("props", 0.55),
    ("closing line", 0.95), ("closing-line", 0.95), ("clv", 0.80), ("line movement", 0.70),
    ("steam", 0.45), ("sharp money", 0.80), ("sharp", 0.35),
    ("market microstructure", 1.05), ("microstructure", 0.85), ("order book", 0.85),
    ("orderbook", 0.85), ("kalshi", 0.85), ("polymarket", 0.85), ("prediction market", 0.85),
    ("market efficiency", 0.80), ("no-vig", 0.85), ("no vig", 0.85), ("vig", 0.45),
    ("overround", 0.65), ("calibration", 0.80), ("calibrated", 0.70),
    ("injury", 0.65), ("lineup", 0.65), ("minutes", 0.55), ("usage", 0.55),
    ("pace", 0.60), ("foul trouble", 1.05), ("goalie", 0.70), ("backup goalie", 1.05),
    ("goalie fatigue", 1.05), ("bullpen", 0.65), ("umpire", 0.85), ("referee", 0.85),
    ("weather", 0.60), ("travel", 0.60), ("rest", 0.35), ("back-to-back", 0.60),
    ("rotation", 0.50), ("substitution", 0.50), ("alternate lines", 0.95), ("alt lines", 0.95),
    ("leg count", 0.85), ("stack", 0.75), ("maker", 0.40), ("taker", 0.40),
    ("spread", 0.20), ("win probability", 0.70), ("expected value", 0.55), ("ev", 0.15),
    ("mispricing", 0.95), ("mispriced", 0.95), ("inefficiency", 0.70), ("arbitrage", 0.80),
    ("in-game", 0.55), ("live betting", 0.65), ("prop", 0.25),
    ("sports betting", 0.65), ("betting", 0.35), ("sportsbook", 0.45), ("bookmaker", 0.45),
    ("wagering", 0.40), ("odds", 0.25), ("sports analytics", 0.60), ("sports prediction", 0.60),
    ("sports model", 0.60), ("point spread", 0.50), ("moneyline", 0.50), ("win total", 0.50),
    ("fantasy", 0.30), ("score prediction", 0.45), ("betting model", 0.70),
    ("tail pricing", 0.90), ("market making", 0.75), ("market-maker", 0.75),
    ("bayesian updating", 0.60), ("conformal", 0.40), ("options market", 0.45),
]

TESTABILITY_TERMS = [
    ("dataset", 1.00), ("data", 0.45), ("github", 0.90), ("open source", 0.90),
    ("open-source", 0.90), ("code", 0.55), ("repository", 0.65), ("repo", 0.55),
    ("api", 0.45), ("play-by-play", 0.95), ("play by play", 0.95), ("statcast", 0.80),
    ("csv", 0.50), ("parquet", 0.50), ("json", 0.25),
    ("model", 0.60), ("modelling", 0.60), ("modeling", 0.60), ("regression", 0.80),
    ("simulation", 0.80), ("simulate", 0.70), ("monte carlo", 0.95), ("backtest", 0.95),
    ("back-test", 0.95), ("walk-forward", 0.95), ("out-of-sample", 0.95),
    ("formula", 0.80), ("method", 0.45), ("methodology", 0.65), ("algorithm", 0.65),
    ("distribution", 0.60), ("poisson", 0.70), ("negative binomial", 0.85),
    ("bayesian", 0.80), ("gradient boosting", 0.85), ("neural", 0.60), ("logistic", 0.70),
    ("estimation", 0.50), ("statistical", 0.60), ("statistics", 0.50), ("empirical", 0.55),
    ("paper", 0.55), ("arxiv", 0.70), ("ssrn", 0.70), ("study", 0.45), ("pdf", 0.50),
    ("university", 0.40), ("research", 0.35), ("feature", 0.55), ("features", 0.55),
    ("predict", 0.55), ("prediction", 0.55), ("estimate", 0.45), ("measure", 0.35),
    ("framework", 0.55), ("library", 0.60), ("tool", 0.40), ("script", 0.50),
]

CORE_SPORT_RE = re.compile(
    r"\b(nba|nfl|nhl|ncaab|ncaaf|mlb|wnba|basketball|baseball|hockey|college basketball|"
    r"college football|march madness|fantasy football|fantasy basketball|fantasy hockey|"
    r"fantasy baseball|quarterback|touchdowns?|pitcher|strikeouts?|goalie|rebounds?|assists?|"
    r"three-pointers?|3-point|home runs?|batting|pitching)\b", re.I)

# Scope gate: the item must touch core-6 sports / betting / prediction markets, or be an
# adjacent quant method explicitly named by the sniper directive (options tail pricing,
# market-making, copulas, Bayesian updating) *in a market/pricing context*.
SCOPE_RE = re.compile(
    r"\b(nba|nfl|nhl|ncaab|ncaaf|mlb|wnba|basketball|baseball|hockey|american football|"
    r"box score|parlay|parlays|player props?|prop bet|betting|sportsbook|bookmaker|wager|odds|"
    r"kalshi|polymarket|prediction market|closing line|clv|vig|sports analytics|win probability|"
    r"fantasy sports|fantasy football|fantasy basketball|umpire|referee|goalie|pitcher|"
    r"quarterback|touchdown|strikeout|march madness)\b", re.I)
ADJACENT_CONCEPTS_RE = re.compile(
    r"\b(tail pricing|option pricing|market making|market-maker|inventory risk|liquidity provision|"
    r"conformal prediction|copula|bayesian updating|hierarchical bayes|order book|microstructure)\b", re.I)
MARKET_CONTEXT_RE = re.compile(
    r"\b(market|markets|trading|trader|price|pricing|order book|options|inventory|liquidity|odds|"
    r"betting|bookmaker|sportsbook|contract|contracts|exchange|auction|probability)\b", re.I)


def in_scope(text):
    if SCOPE_RE.search(text):
        return True
    return bool(ADJACENT_CONCEPTS_RE.search(text)) and bool(MARKET_CONTEXT_RE.search(text))

OFF_SPORT_RE = re.compile(
    r"\b(soccer|premier league|la liga|serie a|bundesliga|ligue 1|champions league|europa league|"
    r"world cup|tennis|atp|wta|wimbledon|roland garros|ufc|mma|boxing|cricket|ipl|golf|pga|"
    r"nascar|formula 1|formula one|f1|darts|snooker|esports|cs:go|csgo|valorant|league of legends|"
    r"rugby|cycling|tour de france|olympics?|horse racing|greyhound|table tennis|badminton|"
    r"volleyball)\b", re.I)

PROMO_RE = re.compile(
    r"(promo code|bonus code|free bet|odds boost|welcome offer|no[- ]deposit|sign[- ]up bonus|risk[- ]free bet|"
    r"betting app review|sportsbook review|how to watch|live stream|tv channel|streaming info|"
    r"best bets?|expert picks|picks and predictions|betting picks|daily picks|top picks|picks today|"
    r"odds (and|&) picks|parlay picks|player prop picks|prediction picks|dfs picks|core plays|"
    r"lineup optimizer|draftkings picks|fanduel picks|prizepicks|underdog fantasy|"
    r"betting promo|casino|slot machine|jackpot)", re.I)

PENALTIES = [
    (r"\b(promo|bonus|offer|review|app download|sportsbook app|betting app)\b", -1.2),
    (r"\b(picks|best bets|expert picks|preview|odds revealed)\b", -1.0),
    (r"\b(how to watch|live stream|starting lineups?|projected lineups?|injury report today|dfs)\b", -1.4),
    (r"\b(crypto|bitcoin|solana|token|airdrop|nft)\b", -0.8),
    (r"\b(advertisement|sponsored|partner content|affiliate)\b", -1.5),
]

CONCEPT_PHRASES = [
    ("foul trouble", "foul trouble"), ("backup goalie", "backup goalie"),
    ("goalie fatigue", "goalie fatigue"), ("pace mismatch", "pace mismatch"),
    ("first quarter", "first quarter"), ("first-half", "first half"), ("first half", "first half"),
    ("1q", "first quarter"), ("1h", "first half"),
    ("closing line", "closing line"), ("closing-line", "closing line"), ("clv", "closing line value"),
    ("market microstructure", "market microstructure"), ("microstructure", "market microstructure"),
    ("order book", "order book"), ("orderbook", "order book"), ("copula", "copula"),
    ("joint distribution", "joint distribution"), ("positive correlation", "positive correlation"),
    ("correlation", "correlation"), ("same game parlay", "same game parlay"),
    ("same-game parlay", "same game parlay"), ("player prop", "player props"),
    ("player props", "player props"), ("injury", "injury"), ("lineup", "lineup"),
    ("umpire", "umpire"), ("referee", "referee"), ("weather", "weather"), ("travel", "travel"),
    ("bayesian", "bayesian updating"), ("market making", "market making"),
    ("tail pricing", "tail pricing"), ("calibration", "calibration"), ("no-vig", "no-vig"),
    ("steam", "steam"), ("sharp money", "sharp money"), ("alternate lines", "alternate lines"),
    ("alt lines", "alternate lines"), ("usage", "usage"), ("minutes", "minutes"),
    ("rest", "rest"), ("win probability", "win probability"), ("arbitrage", "arbitrage"),
]

# ------------------------------------------------------------------ utilities


def now_pt():
    return dt.datetime.now(PT)


def log(msg):
    line = now_pt().strftime("%Y-%m-%d %H:%M:%S %Z") + " " + msg
    print(line, flush=True)
    try:
        with open(LOG, "a") as f:
            f.write(line + "\n")
    except Exception:
        pass


def sha1(s):
    return hashlib.sha1(s.encode("utf-8", "replace")).hexdigest()


def clean_text(s, limit=800):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def append_jsonl(path, rec):
    with open(path, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def key_tokens(text):
    words = re.findall(r"[a-z0-9][a-z0-9'\-]{2,}", (text or "").lower())
    out = set()
    for w in words:
        w = w.strip("-'")
        if len(w) >= 4 and w not in STOPWORDS and not w.isdigit():
            out.add(w)
    return out


def norm_title_hash(title):
    t = re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()
    return sha1(t)


def canon_url(url):
    url = (url or "").strip()
    if not url:
        return ""
    try:
        p = urllib.parse.urlsplit(url)
        q = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True)
             if not k.lower().startswith(("utm_", "fbclid", "gclid", "mc_", "igshid"))]
        path = p.path.rstrip("/") or "/"
        netloc = p.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        return urllib.parse.urlunsplit((p.scheme.lower(), netloc, path, urllib.parse.urlencode(q), ""))
    except Exception:
        return url


def slugify(text, max_words=6):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    words = [w for w in words if w not in STOPWORDS][:max_words]
    return "-".join(words)[:52] or "finding"


def has_term(text_lower, term):
    return re.search(r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])", text_lower) is not None


# ------------------------------------------------------------------ HTTP


def http_get(url, timeout=20, headers=None, max_bytes=MAX_BYTES):
    hdrs = {
        "User-Agent": UA,
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.8",
    }
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(max_bytes)
            return getattr(r, "status", 200), data
    except urllib.error.HTTPError as e:
        try:
            body = e.read(200_000)
        except Exception:
            body = b""
        return e.code, body
    except Exception as e:
        return 0, str(e).encode("utf-8", "replace")


def pace(engine):
    """Polite spacing per engine; keeps unauthenticated APIs inside rate limits."""
    spacing = REQUEST_SPACING.get(engine, 0.4)
    last = _LAST_FETCH.get(engine, 0.0)
    wait = spacing - (time.time() - last)
    if wait > 0:
        time.sleep(wait)
    _LAST_FETCH[engine] = time.time()


# ------------------------------------------------------------------ feed parsing


def _local(tag):
    return str(tag).split("}")[-1].lower()


def _child(elem, name):
    for c in elem:
        if _local(c.tag) == name:
            return c
    return None


def _child_text(elem, name):
    c = _child(elem, name)
    return (c.text or "").strip() if c is not None else ""


def parse_feed(text):
    """Parse RSS (item) or Atom (entry) into raw dicts. Returns [] on bad XML."""
    out = []
    try:
        root = ET.fromstring(text)
    except Exception:
        try:
            root = ET.fromstring(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text))
        except Exception:
            return out
    rss_items = [e for e in root.iter() if _local(e.tag) == "item"]
    if rss_items:
        for it in rss_items:
            src_el = _child(it, "source")
            publisher = clean_text(src_el.text or "", 120) if src_el is not None else ""
            src_url = (src_el.attrib.get("url", "") if src_el is not None else "") or ""
            out.append({
                "title": clean_text(_child_text(it, "title"), 300),
                "url": _child_text(it, "link"),
                "snippet": clean_text(_child_text(it, "description"), 800),
                "published": _child_text(it, "pubdate"),
                "publisher": publisher,
                "publisher_url": src_url,
                "authors": [],
            })
        return out
    entries = [e for e in root.iter() if _local(e.tag) == "entry"]
    for en in entries:
        title = clean_text(_child_text(en, "title"), 300)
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
        out.append({
            "title": title,
            "url": link,
            "snippet": clean_text(_child_text(en, "summary"), 800),
            "published": _child_text(en, "published") or _child_text(en, "updated"),
            "entry_id": _child_text(en, "id"),
            "authors": authors,
        })
    return out


# ------------------------------------------------------------------ engines


def fetch_gnews(query, limit=30):
    params = urllib.parse.urlencode({"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"})
    url = "https://news.google.com/rss/search?" + params
    status, data = http_get(url, timeout=20)
    if status != 200:
        return [], {"ok": False, "status": status, "error": data[:120].decode("utf-8", "replace")}
    feed = parse_feed(data.decode("utf-8", "replace"))
    items = []
    for r in feed[:limit]:
        title = r.get("title", "")
        pub = r.get("publisher", "")
        if pub and title.endswith(" - " + pub):
            title = title[: -(len(pub) + 3)].strip()
        if not title or not r.get("url"):
            continue
        items.append({
            "title": title, "url": r["url"], "snippet": r.get("snippet", ""),
            "published": r.get("published", ""), "publisher": pub or r.get("publisher_url", ""),
            "authors": [], "source": "gnews",
        })
    return items, {"ok": True, "status": 200, "raw": len(feed)}


def fetch_arxiv(query, max_results=25):
    params = urllib.parse.urlencode({
        "search_query": query, "start": 0, "max_results": max_results,
        "sortBy": "submittedDate", "sortOrder": "descending",
    })
    url = "https://export.arxiv.org/api/query?" + params
    status, data = http_get(url, timeout=25)
    if status != 200:
        return [], {"ok": False, "status": status, "error": data[:120].decode("utf-8", "replace")}
    feed = parse_feed(data.decode("utf-8", "replace"))
    items = []
    for r in feed:
        if not r.get("title"):
            continue
        items.append({
            "title": r["title"], "url": r.get("url", ""), "snippet": r.get("snippet", ""),
            "published": r.get("published", ""), "publisher": "arxiv", "authors": r.get("authors", []),
            "source": "arxiv", "meta": {"arxiv_id": r.get("entry_id", "")},
        })
    return items, {"ok": True, "status": 200, "raw": len(feed)}


def fetch_github(query, per_page=10):
    params = urllib.parse.urlencode({"q": query, "sort": "stars", "order": "desc", "per_page": per_page})
    url = "https://api.github.com/search/repositories?" + params
    status, data = http_get(url, timeout=20, headers={"Accept": "application/vnd.github+json"})
    if status != 200:
        return [], {"ok": False, "status": status, "error": data[:120].decode("utf-8", "replace")}
    try:
        j = json.loads(data.decode("utf-8", "replace"))
    except Exception:
        return [], {"ok": False, "status": status, "error": "bad json"}
    items = []
    for it in j.get("items", []):
        if it.get("fork"):
            continue
        desc = clean_text(it.get("description") or "", 500)
        topics = ", ".join(it.get("topics") or [])
        snippet = desc + ((" | topics: " + topics) if topics else "")
        owner = (it.get("owner") or {}).get("login", "")
        items.append({
            "title": it.get("full_name") or it.get("name") or "",
            "url": it.get("html_url") or "",
            "snippet": snippet, "published": it.get("pushed_at") or it.get("created_at") or "",
            "publisher": "github", "authors": [owner] if owner else [],
            "source": "github",
            "meta": {"stars": it.get("stargazers_count", 0), "language": it.get("language"),
                     "full_name": it.get("full_name", "")},
        })
    return items, {"ok": True, "status": 200, "raw": len(j.get("items", []))}


def fetch_hn(query, hits=20):
    params = urllib.parse.urlencode({"query": query, "tags": "story", "hitsPerPage": hits})
    url = "https://hn.algolia.com/api/v1/search?" + params
    status, data = http_get(url, timeout=20)
    if status != 200:
        return [], {"ok": False, "status": status, "error": data[:120].decode("utf-8", "replace")}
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
        snippet = clean_text(h.get("story_text") or "", 500)
        items.append({
            "title": title, "url": link, "snippet": snippet,
            "published": h.get("created_at") or "", "publisher": "news.ycombinator.com",
            "authors": [h.get("author")] if h.get("author") else [], "source": "hn",
            "meta": {"points": h.get("points", 0), "comments": h.get("num_comments", 0)},
        })
    return items, {"ok": True, "status": 200, "raw": len(j.get("hits", []))}


def fetch_pullpush(sub=None, query=None, size=25, author=None):
    params = {"size": size, "sort": "desc", "sort_type": "created_utc"}
    if author:
        params["author"] = author
    elif sub:
        params["subreddit"] = sub
    if query:
        params["q"] = query
    url = "https://api.pullpush.io/reddit/search/submission/?" + urllib.parse.urlencode(params)
    last_status = 0
    data = b""
    for attempt in range(3):
        status, data = http_get(url, timeout=18)
        last_status = status
        if status == 200:
            break
        if status in (429, 0, 502, 503, 504):
            time.sleep(1.5 + 1.5 * attempt)
            continue
        break
    if last_status != 200:
        return [], {"ok": False, "status": last_status, "error": data[:120].decode("utf-8", "replace")}
    try:
        j = json.loads(data.decode("utf-8", "replace"))
    except Exception:
        return [], {"ok": False, "status": last_status, "error": "bad json"}
    items = []
    for p in j.get("data", []) or []:
        if not isinstance(p, dict):
            continue
        author = p.get("author") or ""
        if author == "AutoModerator":
            continue
        title = clean_text(p.get("title") or "", 300)
        if not title:
            continue
        permalink = p.get("permalink") or ""
        link = ("https://www.reddit.com" + permalink) if permalink.startswith("/") else (
            p.get("url") or ("https://www.reddit.com" + permalink))
        snippet = clean_text(p.get("selftext") or p.get("url") or "", 700)
        items.append({
            "title": title, "url": link, "snippet": snippet,
            "published": str(p.get("created_utc") or ""), "publisher": "reddit.com/r/" + sub,
            "authors": [author] if author else [], "source": "reddit",
            "meta": {"subreddit": sub, "score": p.get("score"), "comments": p.get("num_comments")},
        })
    return items, {"ok": True, "status": 200, "raw": len(j.get("data", []) or [])}


def fetch_reddit_direct(sub="algobetting"):
    """Best-effort direct Reddit hot.json (usually 403 from this box; health-logged)."""
    url = "https://www.reddit.com/r/%s/hot.json?limit=25&raw_json=1" % sub
    status, data = http_get(url, timeout=15, headers={"Accept": "application/json"})
    if status != 200:
        return [], {"ok": False, "status": status, "error": data[:120].decode("utf-8", "replace")}
    try:
        j = json.loads(data.decode("utf-8", "replace"))
    except Exception:
        return [], {"ok": False, "status": status, "error": "bad json"}
    items = []
    for ch in (j.get("data") or {}).get("children", []):
        d = ch.get("data") or {}
        if d.get("author") == "AutoModerator" or not d.get("title"):
            continue
        items.append({
            "title": clean_text(d.get("title"), 300),
            "url": "https://www.reddit.com" + (d.get("permalink") or ""),
            "snippet": clean_text(d.get("selftext") or "", 700),
            "published": str(d.get("created_utc") or ""), "publisher": "reddit.com/r/" + sub,
            "authors": [d.get("author")] if d.get("author") else [], "source": "reddit",
            "meta": {"subreddit": sub, "score": d.get("score"), "comments": d.get("num_comments")},
        })
    return items, {"ok": True, "status": 200, "raw": len(items)}


def fetch_job(job):
    eng = job["engine"]
    pace(eng)
    if eng == "gnews":
        return fetch_gnews(job["query"])
    if eng == "arxiv":
        return fetch_arxiv(job["query"])
    if eng == "github":
        return fetch_github(job["query"])
    if eng == "hn":
        return fetch_hn(job["query"])
    if eng == "pullpush":
        return fetch_pullpush(job.get("sub", "algobetting"), job.get("query"))
    if eng == "pullpush_author":
        return fetch_pullpush(None, None, author=job.get("query", ""))
    if eng == "reddit_direct":
        return fetch_reddit_direct(job.get("sub", "algobetting"))
    return [], {"ok": False, "status": 0, "error": "unknown engine"}


# ------------------------------------------------------------------ scoring


def hard_reject(item):
    """Return a reject reason or '' if the item is eligible."""
    text = (item.get("title", "") + " " + item.get("snippet", "")).lower()
    url = (item.get("url") or "").lower()
    if PROMO_RE.search(text):
        return "promo_or_generic_picks"
    off = OFF_SPORT_RE.search(text)
    core = CORE_SPORT_RE.search(text)
    if off and not core:
        return "off_sport"
    if off and core:
        # off-sport leak with only weak core mention is still noise
        if len(OFF_SPORT_RE.findall(text)) >= 2 and not core:
            return "off_sport"
    # generic game preview: "Team A vs Team B odds/prediction/preview" with no analytical signal
    if re.search(r"\bvs\.?\b", text) and re.search(r"\b(odds|prediction|preview|picks|how to watch)\b", text):
        if not re.search(r"\b(model|study|correlation|calibrat|backtest|microstructure|algorithm|statistic|research|regression|dataset)\b", text):
            return "game_preview"
    if re.search(r"(sports betting|kalshi|betting)", text) and re.search(r"(legal|law|bill|legislation|court|lawsuit|ban|regulation|tax)", text):
        if not re.search(r"\b(model|strategy|edge|ev|market microstructure|correlation|calibration|dataset)\b", text):
            return "regulation_news"
    if re.search(r"(looking for.{0,40}(help|person|partner|developer|collaborator|cofounder)|seeking.{0,30}(partner|developer|collaborator)|looking to (collaborate|collab)|collaboration request|new and looking to|hiring|join my|dm me|help me build)", text):
        return "recruiting_collab"
    if "reddit.com" in url and re.search(r"(daily thread|weekly thread|simple questions|megathread)", text):
        return "reddit_megathread"
    return ""


def score_item(item):
    """Compute sniper ranking on (a) novelty, (b) testability, (c) parlay/1Q-1H relevance."""
    raw_text = item.get("title", "") + " " + item.get("snippet", "")
    text = raw_text.lower()
    url = (item.get("url") or "").lower()

    rel_sum = 0.0
    matched = []
    for term, w in RELEVANCE_TERMS:
        if has_term(text, term):
            rel_sum += w
            if w >= 0.8:
                matched.append(term)
    core = CORE_SPORT_RE.search(text)
    if core:
        rel_sum += 0.65
    rel = min(1.0, rel_sum / 3.0)

    test_sum = 0.0
    test_hits = []
    for term, w in TESTABILITY_TERMS:
        if has_term(text, term):
            test_sum += w
            if w >= 0.6:
                test_hits.append(term)
    test = min(1.0, test_sum / 2.8)
    if item.get("source") in ("arxiv", "github"):
        test = min(1.0, test + 0.15)

    concepts = []
    for phrase, canon in CONCEPT_PHRASES:
        if has_term(text, phrase) and canon not in concepts:
            concepts.append(canon)
    concepts = concepts[:5]
    scope = in_scope(raw_text)

    pen = 0.0
    reasons = []
    for pat, val in PENALTIES:
        if re.search(pat, text, re.I):
            pen += val
            reasons.append(pat.strip("\\b()|").split("|")[0])
    # off-sport mixed in gets a penalty too
    if OFF_SPORT_RE.search(text):
        pen -= 1.2

    return {
        "rel": round(rel, 3),
        "test": round(test, 3),
        "pen": round(pen, 3),
        "scope": scope,
        "matched": matched[:6],
        "test_hits": test_hits[:6],
        "concepts": concepts,
        "tokens": key_tokens(raw_text),
    }


def novelty_score(item, corpus_tokens):
    toks = item["tokens"]
    if not toks:
        return 0.10
    overlap = len(toks & corpus_tokens) / len(toks)
    nov = max(0.0, min(1.0, 1.0 - 1.15 * overlap))
    if item.get("source") in ("arxiv", "github", "hn"):
        nov = min(1.0, nov + 0.05)
    return round(nov, 3)


def finalize_score(item):
    nov = novelty_score(item, item["corpus"])
    score = 10.0 * (0.30 * nov + 0.35 * item["test"] + 0.35 * item["rel"]) + item["pen"]
    item["nov"] = nov
    item["score"] = round(max(0.0, min(10.0, score)), 2)
    return item


# ------------------------------------------------------------------ novelty corpus


def build_novelty_corpus():
    tok_set = set()
    files = []
    for pat in (
        os.path.join(REPO, "research", "PAPERS_REVIEW.md"),
        os.path.join(REPO, "research", "NEGATIVE_RESULTS.md"),
        os.path.join(REPO, "research", "STRATEGY_CONCLUSIONS.md"),
        os.path.join(REPO, "research", "RESEARCH_NOTES.md"),
        os.path.join(REPO, "research", "MODEL_BLUEPRINT.md"),
        os.path.join(REPO, "research", "USER_DIRECTIONS.md"),
        os.path.join(REPO, "research", "literature", "*.md"),
        os.path.join(REPO, "research", "discovery", "*.md"),
        os.path.join(REPO, "research", "freebuff_runs", "MASTER_FINDINGS*.md"),
    ):
        files.extend(sorted(glob.glob(pat)))
    # Candidate / digest titles from prior scanner runs
    for path in (SEEN, CAND_INDEX):
        if os.path.exists(path):
            try:
                with open(path) as f:
                    for line in f:
                        try:
                            rec = json.loads(line)
                        except Exception:
                            continue
                        ttl = rec.get("title") or ""
                        if ttl:
                            tok_set |= key_tokens(ttl)
                            if len(tok_set) >= 24000:
                                break
            except Exception:
                pass
    n_files = 0
    for path in files:
        if len(tok_set) >= 24000:
            break
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                n_files += 1
                for line in f:
                    s = line.strip()
                    if not s:
                        continue
                    is_heading = s.startswith("#")
                    is_title_line = (not is_heading and s.startswith("- [") and " — query:" in s)
                    if is_heading or is_title_line:
                        tok_set |= key_tokens(s[:280])
                    if len(tok_set) >= 24000:
                        break
        except Exception:
            continue
    return {"built_at": time.time(), "files": n_files, "tokens": sorted(tok_set)}


def load_novelty_corpus(save=True):
    c = load_json(CORPUS, None)
    if c and (time.time() - c.get("built_at", 0) < 24 * 3600) and c.get("tokens"):
        return set(c["tokens"])
    c = build_novelty_corpus()
    if save:
        save_json(CORPUS, c)
    return set(c["tokens"])


# ------------------------------------------------------------------ seen ledger


def load_seen():
    url_keys, title_keys = set(), set()
    recent_kept = []
    n = 0
    if os.path.exists(SEEN):
        try:
            with open(SEEN) as f:
                for line in f:
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    n += 1
                    if r.get("uh"):
                        url_keys.add(r["uh"])
                    if r.get("th"):
                        title_keys.add(r["th"])
                    if r.get("kept"):
                        recent_kept.append(key_tokens(r.get("title", "")))
        except Exception:
            pass
    recent_kept = [t for t in recent_kept if t][-1200:]
    return url_keys, title_keys, recent_kept, n


def is_near_dup(tokens, recent_kept):
    if not tokens or not recent_kept:
        return False
    for other in recent_kept:
        inter = len(tokens & other)
        if inter == 0:
            continue
        j = inter / max(1, len(tokens | other))
        if j >= NEAR_DUP_JACCARD:
            return True
    return False


# ------------------------------------------------------------------ follow-ups

def extract_author(item):
    authors = item.get("authors") or []
    for a in authors:
        a = clean_text(a, 60).strip()
        if a and a.lower() not in ("automoderator", "unknown", "admin") and len(a) >= 3:
            return a
    text = item.get("title", "")
    m = re.search(r"\bby\s+([A-Z][a-zA-Z.\-]+(?:\s+[A-Z][a-zA-Z.\-]+){1,2})", text)
    if m:
        cand = m.group(1).strip()
        if cand.lower().split()[0] not in ("the", "numbers", "picks", "odds"):
            return cand
    return ""


def build_followup_queries(item, concepts):
    out = []
    author = extract_author(item)
    src = item.get("source", "")
    if author:
        if src == "arxiv":
            out.append(("author", 'au:"%s"' % author.replace('"', ""), "arxiv"))
        elif src == "reddit":
            out.append(("author", author, "pullpush_author"))
        elif src == "github":
            out.append(("author", 'site:github.com "%s"' % author, "gnews"))
        elif src == "hn":
            out.append(("author", 'site:news.ycombinator.com "%s"' % author, "gnews"))
        else:
            out.append(("author", '"%s" sports betting OR prediction market OR analytics' % author, "gnews"))
    c = None
    for x in concepts:
        if x not in ("rest", "minutes", "usage", "injury", "lineup"):
            c = x
            break
    if not c and concepts:
        c = concepts[0]
    if c:
        if src == "arxiv":
            out.append(("dataset", 'all:"%s" AND %s' % (c, SPORT_CLAUSE), "arxiv"))
        else:
            out.append(("dataset", 'site:github.com "%s"' % c, "gnews"))
        out.append(("critique", '"%s" sports betting critique OR replication OR limitations' % c, "gnews"))
    elif author:
        out.append(("dataset", 'site:github.com "%s"' % author, "gnews"))
    return out[:3]


def enqueue_followups(item, cycle, queue, used_ids):
    added = 0
    for kind, query, engine in build_followup_queries(item, item.get("concepts", [])):
        fid = sha1(engine + "|" + query)[:14]
        if fid in used_ids:
            continue
        used_ids.add(fid)
        queue.append({
            "id": fid, "created": now_pt().isoformat(timespec="seconds"),
            "origin_url": item.get("url", ""), "origin_title": item.get("title", "")[:140],
            "kind": kind, "query": query, "engine": engine,
            "due_cycle": cycle + 1, "done": False, "done_cycle": None, "hits": None,
        })
        added += 1
    return added


# ------------------------------------------------------------------ candidate stubs


def build_hypothesis(item):
    title = item.get("title", "")
    concepts = item.get("concepts", [])
    c = concepts[0] if concepts else "this concept"
    text_l = (title + " " + item.get("snippet", "")).lower()
    if any(x in concepts for x in ("correlation", "positive correlation", "same game parlay", "copula", "joint distribution")):
        return ("Test whether the joint/correlation structure described in \"%s\" improves same-game/parlay "
                "leg pricing versus the independent-leg baseline on core-6 historical panels, with walk-forward "
                "folds and date-clustered confidence intervals." % title[:160])
    if any(x in concepts for x in ("first quarter", "first half", "1q", "1h")):
        return ("Test whether the %s signal in \"%s\" predicts 1Q/1H outcomes beyond closing no-vig consensus "
                "prices in the core-6 sports." % (c, title[:160]))
    if any(x in concepts for x in ("player props", "prop", "prop bet")) or "prop" in text_l:
        return ("Translate the \"%s\" idea into a player-prop distribution (minutes/opportunity x per-minute rate -> "
                "count distribution) and test calibration and net ROI against real-vig closing prices." % title[:160])
    if any(x in concepts for x in ("market microstructure", "order book", "closing line", "closing line value", "no-vig", "calibration")):
        return ("Test whether the \"%s\" microstructure signal predicts closing-line movement or executable edge "
                "on Kalshi/Polymarket and sportsbook consensus prices, using real-vig asks only." % title[:160])
    return ("Test whether the signal in \"%s\" (%s) adds out-of-sample information beyond the closing no-vig "
            "consensus in the core-6 sports, with chronological folds and a proper scoring rule." % (title[:160], c))


def build_test_plan(item):
    concepts = item.get("concepts", [])
    c = concepts[0] if concepts else "the signal"
    bullets = [
        "Rebuild %s from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db)." % c,
        "Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.",
        "Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.",
        "Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.",
    ]
    if item.get("source") == "github":
        bullets.insert(0, "Audit the linked repo (README, license, data inputs) and reproduce its core result on our historical panels before trusting it.")
    if item.get("source") == "arxiv":
        bullets.insert(0, "Read the full paper; confirm the dataset, formula, and out-of-sample protocol before any backtest.")
    return bullets


def write_candidate(item, cycle):
    date_compact = now_pt().strftime("%Y%m%d")
    slug = slugify(item.get("title", ""))
    cid = "CAND-%s-%s" % (date_compact, slug)
    path = os.path.join(CAND_DIR, cid + ".md")
    k = 2
    while os.path.exists(path):
        cid2 = "%s-%d" % (cid, k)
        path = os.path.join(CAND_DIR, cid2 + ".md")
        k += 1
        cid = cid2
    concepts = item.get("concepts", [])
    authors = ", ".join(item.get("authors") or []) or "n/a"
    body = []
    body.append("# %s - %s" % (cid, item.get("title", "")))
    body.append("")
    body.append("- **Discovered:** %s (cycle %d)" % (now_pt().strftime("%Y-%m-%d %H:%M %Z"), cycle))
    body.append("- **Source:** %s - %s" % (item.get("source", ""), item.get("url", "")))
    body.append("- **Sniper score:** %.2f / 10 (novelty %.2f, testability %.2f, parlay/1Q-1H relevance %.2f)"
                % (item["score"], item["nov"], item["test"], item["rel"]))
    body.append("- **Authors / owner:** %s" % authors)
    body.append("- **Published:** %s" % (item.get("published") or "n/a"))
    body.append("- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE")
    body.append("")
    body.append("## Signal")
    body.append("> " + (item.get("snippet") or "(no snippet)")[:900])
    body.append("")
    body.append("## Why it was promoted")
    body.append("- Matched concepts: %s" % (", ".join(concepts) or "n/a"))
    body.append("- Relevance hits: %s" % (", ".join(item.get("matched", [])) or "n/a"))
    body.append("- Testability hits: %s" % (", ".join(item.get("test_hits", [])) or "n/a"))
    body.append("- Repo novelty: %.2f (low token overlap with existing reports/candidates)" % item["nov"])
    body.append("")
    body.append("## Hypothesis stub")
    body.append(build_hypothesis(item))
    body.append("")
    body.append("## Test plan (for Claude / Freebuff audit)")
    for i, b in enumerate(build_test_plan(item), 1):
        body.append("%d. %s" % (i, b))
    body.append("")
    body.append("## Data needed")
    body.append("Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.")
    body.append("")
    with open(path, "w") as f:
        f.write("\n".join(body) + "\n")
    rec = {
        "id": cid, "file": os.path.relpath(path, BASE), "title": item.get("title", ""),
        "url": item.get("url", ""), "source": item.get("source", ""), "score": item["score"],
        "novelty": item["nov"], "testability": item["test"], "relevance": item["rel"],
        "created": now_pt().isoformat(timespec="seconds"), "status": "PENDING_AUDIT",
    }
    append_jsonl(CAND_INDEX, rec)
    return cid, os.path.relpath(path, BASE)


# ------------------------------------------------------------------ digest


def ensure_digest_header():
    if os.path.exists(DIGEST):
        return
    with open(DIGEST, "w") as f:
        f.write("# Alpha Digest - 24/7 Zero-Grok Alpha Information Scanner\n\n")
        f.write("Append-only log. Only top-decile scored hits per scan cycle appear here. ")
        f.write("Hypothesis stubs for audit live in `candidates/`. ")
        f.write("Nothing here is EDGE; every item is PENDING AUDIT.\n\n")


def append_digest(cycle, jobs_run, statuses, raw_n, new_n, rej_n, kept, promoted_map, elapsed_s):
    ensure_digest_header()
    stamp = now_pt().strftime("%Y-%m-%d %H:%M %Z")
    lines = []
    lines.append("## Cycle %d - %s" % (cycle, stamp))
    lines.append("")
    ok_jobs = sum(1 for s in statuses if s["ok"])
    failed = [s for s in statuses if not s["ok"]]
    lines.append("Jobs: %d run (%d ok, %d failed) - raw %d, new after dedupe %d, hard-rejected %d, "
                 "top-decile kept %d - %.1fs"
                 % (len(statuses), ok_jobs, len(failed), raw_n, new_n, rej_n, len(kept), elapsed_s))
    by_eng = {}
    for s in statuses:
        e = by_eng.setdefault(s["engine"], [0, 0])
        e[0 if s["ok"] else 1] += 1
    lines.append("Sources: " + ", ".join("%s %d/%d" % (k, v[0], v[0] + v[1]) for k, v in sorted(by_eng.items())))
    if failed:
        lines.append("Failed jobs: " + "; ".join("%s(%s:%s)" % (s["engine"], s["job"], s["status"]) for s in failed[:6]))
    lines.append("")
    if not kept:
        lines.append("_No item cleared the top-decile relevance/score floor this cycle._")
        lines.append("")
    for i, it in enumerate(kept, 1):
        lines.append("%d. **%.2f** [%s](%s) - `%s` - nov %.2f / test %.2f / rel %.2f"
                     % (i, it["score"], it["title"].replace("]", ")"), it.get("url", ""),
                        it.get("source", ""), it["nov"], it["test"], it["rel"]))
        if it.get("snippet"):
            lines.append("   - " + it["snippet"][:260])
        meta_bits = []
        if it.get("concepts"):
            meta_bits.append("concepts: " + ", ".join(it["concepts"][:4]))
        if it.get("via"):
            meta_bits.append("via " + it["via"][:80])
        if it.get("url") in promoted_map:
            meta_bits.append("candidate: `%s`" % promoted_map[it["url"]])
        if meta_bits:
            lines.append("   - " + " | ".join(meta_bits))
    lines.append("")
    with open(DIGEST, "a") as f:
        f.write("\n".join(lines) + "\n")


# ------------------------------------------------------------------ cycle


def make_items(raw_items, job, item_source=None):
    out = []
    for r in raw_items:
        title = clean_text(r.get("title") or "", 300)
        if not title:
            continue
        url = (r.get("url") or "").strip()
        if not url:
            continue
        it = {
            "title": title,
            "url": url,
            "snippet": clean_text(r.get("snippet") or "", 700),
            "published": r.get("published") or "",
            "publisher": r.get("publisher") or "",
            "authors": r.get("authors") or [],
            "source": item_source or r.get("source") or job.get("tag", job["engine"]),
            "engine": job["engine"],
            "via": job.get("via", ""),
            "meta": r.get("meta") or {},
        }
        out.append(it)
    return out


def run_cycle(args, lock_handle=None):
    t0 = time.time()
    cycle_started = now_pt().strftime("%Y-%m-%d %H:%M %Z")
    state = load_json(STATE, {"version": 1, "cycles": 0, "job_cursor": 0, "source_health": {}})
    state.setdefault("source_health", {})
    state.setdefault("job_cursor", 0)
    cycle = int(state.get("cycles", 0)) + 1
    url_keys, title_keys, recent_kept, seen_n = load_seen()
    corpus = load_novelty_corpus(save=not args.dry_run)
    fq = load_json(FOLLOWUPS, {"version": 1, "items": []})
    fq_items = fq.get("items", [])
    used_fq_ids = {e["id"] for e in fq_items}

    # 1) due rabbit-hole follow-ups first
    due_fu = [e for e in fq_items if not e.get("done") and int(e.get("due_cycle", 0)) <= cycle]
    due_fu.sort(key=lambda e: (e.get("due_cycle", 0), e.get("created", "")))
    run_fu = due_fu[: max(0, args.max_followups)]

    # 2) rotating baseline slice
    max_jobs = max(0, args.max_jobs)
    n_jobs = len(JOBS)
    cursor = int(state.get("job_cursor", 0)) % max(1, n_jobs)
    baseline = [JOBS[(cursor + i) % n_jobs] for i in range(min(max_jobs, n_jobs))]
    state["job_cursor"] = (cursor + len(baseline)) % max(1, n_jobs)

    jobs = []
    for e in run_fu:
        jobs.append({"engine": e["engine"], "query": e["query"], "tag": "followup",
                     "via": "followup:%s:%s" % (e.get("kind", ""), e.get("origin_title", "")[:70]),
                     "fq_id": e["id"]})
    jobs.extend(baseline)

    statuses = []
    raw_n = new_n = rej_n = 0
    scored_new = []
    rejected_records = []

    for job in jobs:
        eng = job["engine"]
        job_label = job.get("query") or (job.get("sub", "") + ":" + (job.get("query") or ""))
        try:
            raw_items, st = fetch_job(job)
        except Exception as e:
            raw_items, st = [], {"ok": False, "status": "exc", "error": repr(e)[:120]}
        ok = bool(st.get("ok"))
        # Reddit fallback: if PullPush fails/times out, try direct Reddit hot.json once
        # (usually 403 from this box; the status is recorded so source health stays honest).
        if eng == "pullpush" and not ok:
            pace("reddit_direct")
            raw_fb, st_fb = fetch_reddit_direct(job.get("sub", "algobetting"))
            statuses.append({"engine": "reddit_direct", "job": job_label[:90],
                             "ok": bool(st_fb.get("ok")), "status": st_fb.get("status")})
            hfb = state["source_health"].setdefault(
                "reddit_direct", {"ok": 0, "fail": 0, "last_status": "", "last_error": ""})
            if st_fb.get("ok"):
                hfb["ok"] += 1
            else:
                hfb["fail"] += 1
                hfb["last_error"] = str(st_fb.get("error", ""))[:140]
            hfb["last_status"] = str(st_fb.get("status", ""))
            hfb["last_checked"] = now_pt().isoformat(timespec="seconds")
            if st_fb.get("ok") and raw_fb:
                raw_items, st, ok = raw_fb, st_fb, True
        health = state["source_health"].setdefault(eng, {"ok": 0, "fail": 0, "last_status": "", "last_error": ""})
        if ok:
            health["ok"] += 1
        else:
            health["fail"] += 1
            health["last_error"] = str(st.get("error", ""))[:140]
        health["last_status"] = str(st.get("status", ""))
        health["last_checked"] = now_pt().isoformat(timespec="seconds")
        statuses.append({"engine": eng, "job": job_label[:90], "ok": ok, "status": st.get("status")})
        if job.get("fq_id"):
            for e in fq_items:
                if e["id"] == job["fq_id"]:
                    e["done"] = True
                    e["done_cycle"] = cycle
                    e["hits"] = len(raw_items)
        if not ok:
            continue
        raw_n += len(raw_items)
        items = make_items(raw_items, job)
        for it in items:
            uh = sha1("u:" + canon_url(it["url"]))
            th = norm_title_hash(it["title"])
            it["uh"], it["th"] = uh, th
            if uh in url_keys or th in title_keys:
                continue
            url_keys.add(uh)
            title_keys.add(th)
            why = hard_reject(it)
            if why:
                rej_n += 1
                rejected_records.append({
                    "ts": now_pt().isoformat(timespec="seconds"), "uh": uh, "th": th,
                    "url": it["url"], "title": it["title"][:200], "src": it["source"],
                    "score": None, "kept": False, "promoted": False, "why": why,
                })
                continue
            if is_near_dup(key_tokens(it["title"] + " " + it["snippet"]), recent_kept):
                continue
            it["corpus"] = corpus
            sc = score_item(it)
            it.update(sc)
            finalize_score(it)
            new_n += 1
            scored_new.append(it)

    # 3) top-decile selection
    scored_new.sort(key=lambda x: x["score"], reverse=True)
    quota = min(MAX_KEEP_PER_CYCLE, max(1, math.ceil(0.10 * len(scored_new)))) if scored_new else 0
    kept = []
    for it in scored_new:
        if len(kept) >= quota:
            break
        if it["score"] >= MIN_DIGEST_SCORE and it["rel"] >= MIN_DIGEST_REL and it.get("scope"):
            kept.append(it)

    # 4) candidate promotion
    promoted_map = {}
    promoted_items = []
    for it in kept:
        if len(promoted_items) >= MAX_PROMOTE_PER_CYCLE:
            break
        if (it["score"] >= CAND_MIN_SCORE and it["test"] >= CAND_MIN_TEST
                and it["rel"] >= CAND_MIN_REL and it.get("scope")):
            if args.dry_run:
                promoted_map[it["url"]] = "(dry-run)"
            else:
                cid, cpath = write_candidate(it, cycle)
                promoted_map[it["url"]] = cpath
            promoted_items.append(it)

    # 5) rabbit-hole follow-ups for high-signal hits
    added_fu = 0
    if not args.dry_run:
        fu_candidates = [it for it in kept if it["score"] >= 5.5]
        for it in fu_candidates:
            if added_fu >= MAX_NEW_FOLLOWUPS_PER_CYCLE:
                break
            added_fu += enqueue_followups(it, cycle, fq_items, used_fq_ids)
        fq["items"] = fq_items[-400:]
        save_json(FOLLOWUPS, fq)

    # 6) outputs
    elapsed = round(time.time() - t0, 1)
    if not args.dry_run:
        ensure_digest_header()
        append_digest(cycle, len(jobs), statuses, raw_n, new_n, rej_n, kept, promoted_map, elapsed)
        ts = now_pt().isoformat(timespec="seconds")
        kept_urls = {it["url"] for it in kept}
        for it in scored_new:
            rec = {
                "ts": ts, "uh": it["uh"], "th": it["th"], "url": it["url"],
                "title": it["title"][:200], "src": it["source"], "score": it["score"],
                "kept": it["url"] in kept_urls, "promoted": it["url"] in promoted_map,
            }
            append_jsonl(SEEN, rec)
        for rec in rejected_records:
            append_jsonl(SEEN, rec)
        state["cycles"] = cycle
        state["updated"] = ts
        state["seen_count"] = seen_n + new_n + rej_n
        state["last_summary"] = {
            "cycle": cycle, "started": cycle_started, "elapsed_s": elapsed,
            "jobs": len(statuses), "jobs_ok": sum(1 for s in statuses if s["ok"]),
            "raw": raw_n, "new": new_n, "rejected": rej_n, "kept": len(kept),
            "promoted": len(promoted_items), "followups_added": added_fu,
            "followups_done": len(run_fu),
            "top": [{"title": it["title"][:120], "score": it["score"], "url": it["url"],
                     "source": it["source"]} for it in kept[:5]],
        }
        save_json(STATE, state)

    # 7) concise printout
    log("cycle %d done in %.1fs: statuses %d ok %d | raw %d new %d rejected %d | kept %d promoted %d | followups done %d added %d"
        % (cycle, elapsed, len(statuses), sum(1 for s in statuses if s["ok"]), raw_n, new_n, rej_n,
           len(kept), len(promoted_items), len(run_fu), added_fu))
    for i, it in enumerate(kept[:8], 1):
        log("  #%d %.2f [%s] %s" % (i, it["score"], it["source"], it["title"][:110]))
    if args.dry_run:
        log("dry-run: no files written")
    return state


def acquire_lock():
    f = open(LOCK, "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("alpha_info_scanner: another instance holds the lock; exiting", file=sys.stderr)
        sys.exit(0)
    f.write(str(os.getpid()))
    f.flush()
    return f


def main():
    ap = argparse.ArgumentParser(description="24/7 zero-Grok alpha info scanner")
    ap.add_argument("--once", action="store_true", help="run one scan cycle and exit (default)")
    ap.add_argument("--daemon", action="store_true", help="loop forever, sleeping --interval seconds between cycles")
    ap.add_argument("--dry-run", action="store_true", help="fetch + score only, write no files")
    ap.add_argument("--interval", type=int, default=1800, help="seconds between cycles in --daemon mode")
    ap.add_argument("--max-jobs", type=int, default=DEFAULT_MAX_JOBS, help="baseline rotating jobs per cycle")
    ap.add_argument("--max-followups", type=int, default=DEFAULT_MAX_FOLLOWUPS, help="due follow-up jobs per cycle")
    ap.add_argument("--version", action="store_true")
    args = ap.parse_args()
    if args.version:
        print("alpha_info_scanner 1.0 (stdlib-only, zero-grok)")
        return 0
    if args.daemon and args.once:
        ap.error("choose --once or --daemon, not both")

    lock_handle = acquire_lock()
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
        lock_handle.close()
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
