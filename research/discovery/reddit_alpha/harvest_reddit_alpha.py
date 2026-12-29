#!/usr/bin/env python3
r"""Reddit Sports Analytics Alpha Harvester (GB-146) - wide-net, resumable, zero-Grok-token.

Sources (in priority order, all free or Firecrawl-credit based):
  1. PullPush archive API (api.pullpush.io) - free, full selftext + comments, but the archive lags
     real time by ~2 months and rate-limits bursts ("Rate limit exceeded").
  2. Firecrawl search CLI (\`firecrawl search site:reddit.com/...\`) - discovers RECENT Reddit threads
     (Reddit itself blocks direct .json/old.reddit and Firecrawl refuses to scrape reddit.com), returns
     title + snippet. ~2 credits per search.
  3. ScrapeCreators via Firecrawl Alexandria (agent-side MCP only) - live subreddit listings and full
     post + comment threads. Responses are saved under raw/sc_*.json and ingested here with --ingest-raw.
  4. Firecrawl scrape CLI for linked non-Reddit resources (GitHub READMEs, blogs, Substack, papers).

Outputs (under research/discovery/reddit_alpha/):
  posts.jsonl            one scored record per unique thread (merged across runs)
  state.json             resumable cursors (PullPush before-cursors, completed jobs, comment fetches)
  links_index.json       every linked GitHub repo / blog / dataset / paper URL with source threads
  catalog.md             curated ranked catalog (rebuilt each run; hand notes kept in catalog_notes.md)
  raw/                   raw API dumps
  fbq_suggestions/       Freebuff brief drafts written by --queue-freebuff (never auto-registered)

Modes:
  --batch            one harvest pass (default)
  --continuous       loop forever, sleeping --interval-hours between passes (daemon mode)
  --comments N       fetch top comments (PullPush) for the top-N scored threads lacking comments
  --enrich-links N   Firecrawl-scrape the top-N linked non-Reddit resources
  --queue-freebuff N write N Freebuff brief drafts for the best un-queued discoveries
  --rebuild-catalog  only rescore + rebuild catalog

Hard limits: never opens master.db / pm.db / snapshots.db / wal / shm; never prints secrets; no git push.
"""
import argparse
import datetime as dt
import fcntl
import hashlib
import html
import json
import math
import os
import re
import subprocess
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RAW = os.path.join(HERE, "raw")
POSTS = os.path.join(HERE, "posts.jsonl")
STATE = os.path.join(HERE, "state.json")
LINKS = os.path.join(HERE, "links_index.json")
CATALOG = os.path.join(HERE, "catalog.md")
NOTES = os.path.join(HERE, "catalog_notes.md")
SUGG = os.path.join(HERE, "fbq_suggestions")
LOG = os.path.join(HERE, "harvest.log")
LOCK = os.path.join(HERE, ".harvest.lock")
UA = "master-betting-reddit-alpha/1.0 (research; python-requests)"

# ---------------------------------------------------------------- targets
SUBREDDITS = {
    # sport analytics
    "Sabermetrics": "mlb", "BaseballAnalytics": "mlb", "fantasybaseball": "mlb",
    "NBAanalytics": "nba", "fantasybball": "nba", "nbadiscussion": "nba",
    "NFLstatheads": "nfl", "fantasyfootball": "nfl",
    "HockeyAnalytics": "nhl", "fantasyhockey": "nhl",
    "SoccerAnalytics": "soccer", "footballtactics": "soccer",
    "CollegeBasketball": "ncaab", "CFB": "ncaaf", "Tennis": "tennis", "MMA": "mma", "MMAanalytics": "mma",
    # quant betting & prediction markets
    "algobetting": "betting", "sportsbook": "betting", "sportsbetting": "betting",
    "kalshi": "predmkt", "Polymarket": "predmkt", "PredictIt": "predmkt", "Metaculus": "predmkt",
    "PredictionMarkets": "predmkt",
    # adjacent quant / stats / ML / sports science
    "statistics": "quant", "AskStatistics": "quant", "MachineLearning": "quant", "datascience": "quant",
    "quant": "quant", "algotrading": "quant", "SportsAnalytics": "multi",
    "SportsMedicine": "health", "physicaltherapy": "health",
}
ADJACENT = {"statistics", "AskStatistics", "MachineLearning", "datascience", "quant", "algotrading",
            "SportsMedicine", "physicaltherapy", "CollegeBasketball", "CFB", "Tennis", "MMA",
            "fantasyfootball", "fantasybball", "fantasyhockey", "fantasybaseball", "sportsbetting",
            "nbadiscussion", "footballtactics"}

QUERIES = [
    "built a new stat", "new metric", "open source model", "github.com", "umpire", "referee",
    "expected", "calibration", "parlay", "closing line value", "tracking data", "Statcast",
    "Second Spectrum", "Evolving Hockey", "nflfastR", "xg", "rebound chances", "potential assists",
    "props model", "player props", "injury prediction", "load management", "rest days",
    "referee bias", "officials", "goalie", "weather", "travel fatigue", "back to back",
    "machine learning sports prediction", "bayesian sports", "kelly criterion", "market efficiency",
    "prediction market calibration", "kalshi", "polymarket", "shot quality", "expected goals model",
    "lineup data", "on/off", "RAPM", "EPA model", "win probability", "simulation model",
]
ADJ_QUERY_FILTER = "(sport OR sports OR NBA OR NFL OR NHL OR MLB OR soccer OR betting OR prediction market OR kalshi)"

# ---------------------------------------------------------------- scoring lexicon
POS = {
    # custom stats / models
    r"\bmetric\b": 3, r"\bnew stat\b": 4, r"\bbuilt\b": 2, r"\bmodel\b": 2, r"\bgithub\b": 4,
    r"\bopen[- ]source\b": 3, r"\bexpected\b": 2, r"\bxg\b": 2, r"\bwar\b": 1, r"\brapm\b": 3,
    r"\bepa\b": 2, r"\bcpoe\b": 2, r"\btracking\b": 2, r"\bstatcast\b": 2, r"\bdataset\b": 3,
    r"\bdata\b": 1, r"\bregression\b": 2, r"\bbayes": 3, r"\bcalibrat": 3, r"\bbacktest": 3,
    r"\bsimulation\b": 2, r"\bmonte carlo\b": 3, r"\bmachine learning\b": 2, r"\bpredict": 1,
    r"\bcorrelat": 1, r"\bstability\b": 2, r"\byear[- ]over[- ]year\b": 2, r"\bshrinkage\b": 3,
    r"\bformula\b": 3, r"\bmethodology\b": 2, r"\bpaper\b": 2, r"\bstudy\b": 1, r"\banalysis\b": 1,
    # officials
    r"\bumpire": 3, r"\breferee": 3, r"\bofficials?\b": 2, r"\bstrike zone\b": 2, r"\bframing\b": 2,
    # betting
    r"\bclosing line\b": 4, r"\bclv\b": 4, r"\bprops?\b": 2, r"\bparlay": 2, r"\bedge\b": 2,
    r"\bkelly\b": 2, r"\bvig\b": 2, r"\bsharp\b": 2, r"\bmarket\b": 1, r"\bodds\b": 1,
    r"\bkalshi\b": 2, r"\bpolymarket\b": 2, r"\bprediction market": 2,
    # context
    r"\binjur": 2, r"\brest\b": 1, r"\bfatigue\b": 2, r"\btravel\b": 1, r"\bweather\b": 1,
    r"\bgoalie\b": 2, r"\bpace\b": 1, r"\blineup": 2, r"\bminutes\b": 1, r"\busage\b": 1,
    r"\[oc\]": 2, r"\btool\b": 1, r"\bapp\b": 1, r"\bwebsite\b": 1, r"\bvisuali": 1,
}
NEG = {
    r"\bdaily (discussion|thread)\b": -8, r"\bgame thread\b": -8, r"\bpost[- ]game thread\b": -8,
    r"\bwho wins\b": -3, r"\bpicks? for today\b": -4, r"\bfree picks?\b": -5, r"\bmeme\b": -4,
    r"\bweekly\b.*\bthread\b": -6, r"\bdiscord\b": -2, r"\bgiveaway\b": -5, r"\bpromo": -4,
    r"\bhighlights?\b": -2, r"\bshould i (start|drop|trade)\b": -5, r"\btrade advice\b": -5,
    r"\bwager thread\b": -6, r"\bpick.?em thread\b": -6, r"\bindex thread\b": -6,
}

LINK_RE = re.compile(r"https?://[^\s\)\]\>\"'<]+")
GH_RE = re.compile(r"https?://(?:www\.)?github\.com/([\w.-]+)/([\w.-]+)", re.I)


def now_pt():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def log(msg):
    line = f"[{now_pt()}] {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")


def load_state():
    if os.path.exists(STATE):
        try:
            return json.load(open(STATE))
        except Exception:
            pass
    return {"jobs": {}, "comments_done": [], "links_scraped": {}, "runs": [], "queued_discoveries": []}


def save_state(st):
    tmp = STATE + ".tmp"
    json.dump(st, open(tmp, "w"), indent=1, sort_keys=True)
    os.replace(tmp, STATE)


def load_posts():
    out = {}
    if os.path.exists(POSTS):
        for line in open(POSTS):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                out[r["id"]] = r
            except Exception:
                continue
    return out


def save_posts(posts):
    tmp = POSTS + ".tmp"
    with open(tmp, "w") as f:
        for r in sorted(posts.values(), key=lambda x: -x.get("alpha_score", 0)):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, POSTS)


# ---------------------------------------------------------------- http
def curl_json(url, timeout=90):
    p = subprocess.run(["curl", "-s", "--max-time", str(timeout), "-A", UA, "-w", "\n%{http_code}", url],
                       capture_output=True, text=True)
    body, _, code = p.stdout.rpartition("\n")
    try:
        code = int(code)
    except Exception:
        code = 0
    try:
        return code, json.loads(body)
    except Exception:
        return code, None


class PullPush:
    def __init__(self, min_gap=4.0):
        self.min_gap = min_gap
        self.last = 0.0
        self.blocked_until = 0.0
        self.calls = 0
        self.rate_limited = 0

    def get(self, kind, params, tries=4):
        if time.time() < self.blocked_until:
            return None
        url = f"https://api.pullpush.io/reddit/search/{kind}/?" + urllib.parse.urlencode(params)
        for i in range(tries):
            gap = time.time() - self.last
            if gap < self.min_gap:
                time.sleep(self.min_gap - gap)
            self.last = time.time()
            self.calls += 1
            code, js = curl_json(url)
            if code == 200 and isinstance(js, dict) and "data" in js:
                return js["data"]
            err = (js or {}).get("error", "") if isinstance(js, dict) else ""
            if code == 429 or "Rate limit" in str(err):
                self.rate_limited += 1
                wait = 20 * (i + 1)
                log(f"pullpush rate-limited (try {i+1}), sleeping {wait}s")
                time.sleep(wait)
                continue
            if code == 0:
                time.sleep(5)
                continue
            log(f"pullpush http {code} for {kind} {params}")
            time.sleep(5)
        self.blocked_until = time.time() + 600
        log("pullpush unavailable; pausing pullpush for 10 min")
        return None


def firecrawl_search(query, limit=20, tbs=None, timeout=120):
    cmd = ["firecrawl", "search", query, "--limit", str(limit), "--json"]
    if tbs:
        cmd += ["--tbs", tbs]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=RAW)
    except Exception as e:
        log(f"firecrawl search error {e}")
        return []
    txt = p.stdout.strip()
    if not txt:
        # CLI may write to .firecrawl; try parse stderr-free failure
        return []
    try:
        d = json.loads(txt)
    except Exception:
        i = txt.find("{")
        try:
            d = json.loads(txt[i:])
        except Exception:
            return []
    data = d.get("data", d)
    web = data.get("web", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
    return web or []


def firecrawl_scrape(url, timeout=120):
    out = os.path.join(RAW, "link_" + hashlib.md5(url.encode()).hexdigest()[:12] + ".md")
    try:
        p = subprocess.run(["firecrawl", "scrape", url, "--format", "markdown", "-o", out],
                           capture_output=True, text=True, timeout=timeout, cwd=RAW)
    except Exception as e:
        return None, str(e)
    if os.path.exists(out) and os.path.getsize(out) > 200:
        return out, None
    return None, (p.stderr or p.stdout)[-300:]


# ---------------------------------------------------------------- normalize
SUB_ALIAS = {
    "nba": "nba", "nbastats": "nba", "nbatalk": "nba", "nfl": "nfl", "nflv2": "nfl", "nflnoobs": "nfl",
    "hockey": "nhl", "nhl": "nhl", "hockeystats": "nhl", "hockeyrefs": "nhl", "baseball": "mlb", "mlbdata": "mlb",
    "footballanalytics": "soccer", "soccer": "soccer", "collegebasketball": "ncaab", "cfb": "ncaaf",
}
ALIAS_SPORT = {
    "nba": "nba", "nbastats": "nba", "nbatalk": "nba", "nfl": "nfl", "nflv2": "nfl", "nflnoobs": "nfl",
    "hockey": "nhl", "nhl": "nhl", "hockeystats": "nhl", "hockeyrefs": "nhl", "baseball": "mlb", "mlbdata": "mlb",
    "footballanalytics": "soccer", "soccer": "soccer",
}


def sport_of(sub):
    if sub in SUBREDDITS:
        return SUBREDDITS[sub]
    return ALIAS_SPORT.get((sub or "").lower(), "other")


def canon_sub(s):
    for k in SUBREDDITS:
        if k.lower() == (s or "").lower():
            return k
    return s


def norm_post(p, source, discovered_by):
    pid = (p.get("id") or "").replace("t3_", "")
    if not pid:
        return None
    sub = canon_sub(p.get("subreddit") or "")
    selftext = p.get("selftext") or ""
    if selftext in ("[removed]", "[deleted]"):
        selftext = ""
    permalink = p.get("permalink") or f"/r/{sub}/comments/{pid}/"
    return {
        "id": pid,
        "subreddit": sub,
        "sport": sport_of(sub),
        "title": html.unescape(p.get("title") or ""),
        "selftext": html.unescape(selftext)[:12000],
        "author": p.get("author"),
        "score": p.get("score") or 0,
        "num_comments": p.get("num_comments") or 0,
        "created_utc": p.get("created_utc"),
        "created_date": (dt.datetime.fromtimestamp(p["created_utc"], dt.timezone.utc).date().isoformat()
                         if p.get("created_utc") else None),
        "url": p.get("url") or "",
        "permalink": "https://www.reddit.com" + permalink if permalink.startswith("/") else permalink,
        "flair": p.get("link_flair_text"),
        "sources": [source],
        "discovered_by": [discovered_by],
    }


RID_RE = re.compile(r"reddit\.com/r/([^/]+)/comments/([a-z0-9]+)", re.I)


def norm_search_hit(h, discovered_by):
    url = h.get("url") or ""
    m = RID_RE.search(url)
    if not m:
        return None
    sub, pid = canon_sub(m.group(1)), m.group(2)
    title = h.get("title") or ""
    title = re.sub(r"\s*:\s*r/\w+\s*$", "", title)
    return {
        "id": pid, "subreddit": sub, "sport": sport_of(sub),
        "title": html.unescape(title), "selftext": html.unescape(h.get("description") or h.get("snippet") or ""),
        "author": None, "score": 0, "num_comments": 0, "created_utc": None, "created_date": None,
        "url": url, "permalink": f"https://www.reddit.com/r/{sub}/comments/{pid}/", "flair": None,
        "sources": ["firecrawl_search"], "discovered_by": [discovered_by], "snippet_only": True,
    }


def merge(posts, rec):
    if not rec:
        return False
    old = posts.get(rec["id"])
    if not old:
        posts[rec["id"]] = rec
        return True
    for k in ("sources", "discovered_by"):
        old[k] = sorted(set(old.get(k, []) + rec.get(k, [])))
    if len(rec.get("selftext") or "") > len(old.get("selftext") or "") and not rec.get("snippet_only"):
        old["selftext"] = rec["selftext"]
        old.pop("snippet_only", None)
    elif old.get("snippet_only") and rec.get("selftext") and not rec.get("snippet_only"):
        old["selftext"] = rec["selftext"]
        old.pop("snippet_only", None)
    for k in ("score", "num_comments"):
        if (rec.get(k) or 0) > (old.get(k) or 0):
            old[k] = rec[k]
    for k in ("created_utc", "created_date", "author", "flair"):
        if not old.get(k) and rec.get(k):
            old[k] = rec[k]
    if rec.get("url") and (not old.get("url") or "reddit.com/r/" in (old.get("url") or "")):
        if "reddit.com" not in rec["url"] or not old.get("url"):
            old["url"] = rec["url"]
    if rec.get("title") and len(rec["title"]) > len(old.get("title") or ""):
        old["title"] = rec["title"]
    if rec.get("top_comments") and len(rec["top_comments"]) > len(old.get("top_comments") or []):
        old["top_comments"] = rec["top_comments"]
    return False


# ---------------------------------------------------------------- links & scoring
def extract_links(rec):
    text = " ".join([rec.get("selftext") or "", rec.get("url") or "", rec.get("title") or ""] +
                    [c.get("body", "") for c in rec.get("top_comments") or []])
    links = set()
    for u in LINK_RE.findall(text):
        u = u.rstrip(".,;:!*_'")
        if "reddit.com" in u or "redd.it" in u or "redditmedia" in u or "redditstatic" in u:
            if "i.redd.it" in u or "v.redd.it" in u:
                links.add(u)
            continue
        links.add(u)
    return sorted(links)


def link_kind(u):
    ul = u.lower()
    if "github.com" in ul or "gitlab.com" in ul:
        return "github"
    if "substack.com" in ul:
        return "substack"
    if "arxiv.org" in ul or "doi.org" in ul or "ssrn" in ul or ul.endswith(".pdf") or "pubmed" in ul:
        return "paper"
    if "kaggle.com" in ul or "huggingface.co" in ul or "data.world" in ul or "figshare" in ul or "zenodo" in ul:
        return "dataset"
    if "docs.google.com/spreadsheets" in ul or "airtable" in ul:
        return "dataset"
    if "youtube.com" in ul or "youtu.be" in ul or "podcasts" in ul:
        return "video"
    if "i.redd.it" in ul or "imgur" in ul or ul.endswith((".png", ".jpg", ".jpeg", ".gif")):
        return "image"
    if "twitter.com" in ul or "x.com/" in ul or "bsky" in ul:
        return "social"
    return "blog"


FORMULA_RE = re.compile(r"(=\s*[\w\(]|\\frac|\bformula\b|\bdefined as\b|\bcalculat\w+ as\b|\bper 100\b|\bweight\w*\b.*\bmiss|\blog[- ]loss\b|\br\s*=\s*0?\.\d+)", re.I)


def score(rec):
    text = (rec.get("title") or "") + "\n" + (rec.get("selftext") or "") + "\n" + \
        "\n".join(c.get("body", "") for c in rec.get("top_comments") or [])
    tl = text.lower()
    s = 0.0
    hits = []
    for pat, w in POS.items():
        if re.search(pat, tl):
            s += w
            hits.append(pat)
    for pat, w in NEG.items():
        if re.search(pat, tl):
            s += w
    links = rec.get("links") or []
    kinds = [link_kind(u) for u in links]
    s += 5 * min(kinds.count("github"), 2)
    s += 3 * min(kinds.count("substack") + kinds.count("blog"), 2)
    s += 3 * min(kinds.count("paper") + kinds.count("dataset"), 2)
    if FORMULA_RE.search(text):
        s += 2
        rec["has_formula_signal"] = True
    sc = rec.get("score") or 0
    nc = rec.get("num_comments") or 0
    s += min(math.log1p(max(sc, 0)) * 0.8, 5)
    s += min(math.log1p(max(nc, 0)) * 0.6, 3.5)
    if rec.get("subreddit") in ADJACENT and not re.search(r"sport|nba|nfl|nhl|mlb|soccer|football|hockey|baseball|betting|kalshi|polymarket|prediction market|injur", tl):
        s -= 6
    if len(rec.get("selftext") or "") > 1500:
        s += 1.5
    rec["alpha_score"] = round(s, 2)
    rec["links"] = links
    rec["link_kinds"] = sorted(set(kinds))
    rec["github_repos"] = sorted({"%s/%s" % (a, b.removesuffix(".git")) for u in links for a, b in GH_RE.findall(u)})
    return rec


def rescore_all(posts):
    for r in posts.values():
        r["sport"] = sport_of(r.get("subreddit"))
        r["links"] = extract_links(r)
        score(r)


# ---------------------------------------------------------------- ingest raw ScrapeCreators dumps
def ingest_raw(posts):
    n_new = 0
    if not os.path.isdir(RAW):
        return 0
    for fn in sorted(os.listdir(RAW)):
        if not (fn.startswith("sc_") and fn.endswith(".json")):
            continue
        try:
            a = json.load(open(os.path.join(RAW, fn)))
        except Exception:
            continue
        # accept either the alexandria item or the full response
        items = []
        if isinstance(a, dict) and "data" in a and isinstance(a["data"], dict) and "alexandria" in a["data"]:
            items = a["data"]["alexandria"]
        elif isinstance(a, dict):
            items = [a]
        for it in items:
            d = it.get("data") or it.get("head") or {}
            if not isinstance(d, dict):
                continue
            for p in d.get("posts") or []:
                if not isinstance(p, dict):
                    continue
                rec = norm_post(p, "scrapecreators", "raw:" + fn)
                if merge(posts, rec):
                    n_new += 1
            post = d.get("post")
            if post:
                rec = norm_post(post, "scrapecreators", "raw:" + fn)
                comments = []

                def walk(cs, depth=0):
                    for c in cs or []:
                        comments.append({"author": c.get("author"), "score": c.get("score"),
                                         "body": (c.get("body") or "")[:6000], "depth": depth,
                                         "is_submitter": c.get("is_submitter")})
                        rep = c.get("replies")
                        walk(rep if isinstance(rep, list) else (rep or {}).get("items"), depth + 1)
                walk(d.get("comments"))
                if rec:
                    rec["top_comments"] = comments
                    merge(posts, rec)
                    if comments and len(comments) >= len(posts[rec["id"]].get("top_comments") or []):
                        posts[rec["id"]]["top_comments"] = comments
    # Firecrawl search dumps saved by hand or by fc_run.sh under raw/fc/*.json
    fcdir = os.path.join(RAW, "fc")
    if os.path.isdir(fcdir):
        idx = {}
        ip = os.path.join(fcdir, "fc_index.txt")
        if os.path.exists(ip):
            for line in open(ip):
                parts = line.rstrip("\n").split("|")
                if len(parts) >= 3 and parts[0].isdigit():
                    idx["%02d.json" % int(parts[0])] = parts[1]
        for fn in sorted(os.listdir(fcdir)):
            if not fn.endswith(".json"):
                continue
            try:
                d = json.load(open(os.path.join(fcdir, fn)))
            except Exception:
                continue
            data = d.get("data", d) if isinstance(d, dict) else d
            web = data.get("web", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
            for h in web or []:
                if isinstance(h, dict) and merge(posts, norm_search_hit(h, "fc:" + idx.get(fn, fn))):
                    n_new += 1
    return n_new


# ---------------------------------------------------------------- harvest jobs
def pullpush_listing(pp, posts, st, sub, pages, tag):
    key = f"pp:{sub}:{tag}"
    job = st["jobs"].setdefault(key, {"before": None, "pages_done": 0, "exhausted": False})
    new = 0
    for _ in range(pages):
        if job.get("exhausted"):
            break
        params = {"subreddit": sub, "size": 100, "sort": "desc", "sort_type": "created_utc"}
        if job.get("before"):
            params["before"] = int(job["before"])
        data = pp.get("submission", params)
        if data is None:
            break
        if not data:
            job["exhausted"] = True
            break
        for p in data:
            if merge(posts, norm_post(p, "pullpush", key)):
                new += 1
        job["before"] = min(p["created_utc"] for p in data) - 1
        job["pages_done"] += 1
        if len(data) < 100:
            job["exhausted"] = True
    return new


def pullpush_query(pp, posts, st, sub, q, size=100):
    key = f"ppq:{sub}:{q}"
    if st["jobs"].get(key, {}).get("done"):
        return 0
    params = {"q": q, "size": size}
    if sub:
        params["subreddit"] = sub
    data = pp.get("submission", params)
    if data is None:
        return 0
    new = 0
    for p in data:
        if merge(posts, norm_post(p, "pullpush", key)):
            new += 1
    st["jobs"][key] = {"done": True, "n": len(data), "at": now_pt()}
    return new


def fc_query(posts, st, query, limit=20, tbs=None, refresh_days=3):
    key = f"fc:{query}:{tbs or 'any'}"
    j = st["jobs"].get(key)
    if j and j.get("at_epoch") and time.time() - j["at_epoch"] < refresh_days * 86400:
        return 0
    hits = firecrawl_search(query, limit=limit, tbs=tbs)
    new = 0
    for h in hits:
        if merge(posts, norm_search_hit(h, key)):
            new += 1
    st["jobs"][key] = {"at_epoch": time.time(), "at": now_pt(), "n": len(hits)}
    return new


def fetch_comments(pp, posts, top_n, st):
    done = set(st.get("comments_done", []))
    ranked = sorted(posts.values(), key=lambda r: -r.get("alpha_score", 0))
    got = 0
    for r in ranked:
        if got >= top_n:
            break
        if r["id"] in done or r.get("top_comments"):
            continue
        data = pp.get("comment", {"link_id": r["id"], "size": 100})
        if data is None:
            break
        cs = sorted(data, key=lambda c: -(c.get("score") or 0))[:25]
        r["top_comments"] = [{"author": c.get("author"), "score": c.get("score"),
                              "body": (c.get("body") or "")[:4000],
                              "is_submitter": c.get("author") == r.get("author")}
                             for c in cs if (c.get("body") or "") not in ("[deleted]", "[removed]")]
        r["comments_source"] = "pullpush"
        done.add(r["id"])
        got += 1
    st["comments_done"] = sorted(done)
    return got


def enrich_links(posts, st, top_n):
    idx = build_links_index(posts)
    scraped = st.setdefault("links_scraped", {})
    cands = []
    for u, info in idx.items():
        if info["kind"] in ("github", "substack", "blog", "paper", "dataset") and u not in scraped:
            cands.append((info["best_score"], u, info))
    cands.sort(reverse=True)
    n = 0
    outdir = os.path.join(RAW, "links")
    os.makedirs(outdir, exist_ok=True)
    for _, u, info in cands[:top_n]:
        target = u
        if info["kind"] == "github":
            m = GH_RE.search(u)
            if m:
                target = f"https://github.com/{m.group(1)}/{m.group(2).removesuffix('.git')}"
        path, err = firecrawl_scrape(target)
        if path:
            dest = os.path.join(outdir, os.path.basename(path))
            os.replace(path, dest)
            scraped[u] = {"path": os.path.relpath(dest, HERE), "at": now_pt(), "chars": os.path.getsize(dest)}
            n += 1
        else:
            scraped[u] = {"error": (err or "")[:200], "at": now_pt()}
    return n


def build_links_index(posts):
    idx = {}
    for r in posts.values():
        for u in r.get("links") or []:
            k = link_kind(u)
            if k == "github":
                m = GH_RE.search(u)
                if m:
                    u = f"https://github.com/{m.group(1)}/{m.group(2).removesuffix('.git')}"
            e = idx.setdefault(u, {"kind": k, "threads": [], "best_score": -99, "subs": []})
            if r["id"] not in e["threads"]:
                e["threads"].append(r["id"])
            if r.get("subreddit") not in e["subs"]:
                e["subs"].append(r.get("subreddit"))
            e["best_score"] = max(e["best_score"], r.get("alpha_score", 0))
    json.dump(idx, open(LINKS, "w"), indent=1, sort_keys=True)
    return idx


# ---------------------------------------------------------------- catalog
def rebuild_catalog(posts, st):
    idx = build_links_index(posts)
    ranked = sorted(posts.values(), key=lambda r: -r.get("alpha_score", 0))
    subs = sorted({r.get("subreddit") for r in posts.values() if r.get("subreddit")})
    notes = open(NOTES).read() if os.path.exists(NOTES) else ""
    L = []
    L.append("# Reddit Sports Analytics Alpha Catalog")
    L.append("")
    L.append(f"Generated {now_pt()} by harvest_reddit_alpha.py. Threads scored: {len(posts)}. Subreddits: {len(subs)}.")
    L.append("")
    if notes:
        L.append(notes.rstrip())
        L.append("")
    L.append("## Harvest coverage")
    L.append("")
    from collections import Counter
    c = Counter(r.get("subreddit") for r in posts.values())
    L.append("| subreddit | threads | high-signal (>=12) | with comments |")
    L.append("|---|---|---|---|")
    for s, n in c.most_common():
        hs = sum(1 for r in posts.values() if r.get("subreddit") == s and r.get("alpha_score", 0) >= 12)
        wc = sum(1 for r in posts.values() if r.get("subreddit") == s and r.get("top_comments"))
        L.append(f"| r/{s} | {n} | {hs} | {wc} |")
    L.append("")
    L.append("## Top 120 scored threads")
    L.append("")
    L.append("| # | score | sub | date | title | links |")
    L.append("|---|---|---|---|---|---|")
    for i, r in enumerate(ranked[:120], 1):
        lk = ", ".join(sorted(set(link_kind(u) for u in r.get("links") or [])))
        t = (r.get("title") or "").replace("|", "/")[:140]
        L.append(f"| {i} | {r.get('alpha_score')} | {r.get('subreddit')} | {r.get('created_date') or ''} | [{t}]({r.get('permalink')}) | {lk} |")
    L.append("")
    L.append("## Linked GitHub repositories (ranked by best thread score)")
    L.append("")
    ghs = sorted([(v["best_score"], u, v) for u, v in idx.items() if v["kind"] == "github"], reverse=True)
    for s, u, v in ghs[:80]:
        L.append(f"- {u} (best thread score {s}; r/{', r/'.join(x for x in v['subs'] if x)}; threads {', '.join(v['threads'][:4])})")
    L.append("")
    L.append("## Linked blogs / Substack / papers / datasets")
    L.append("")
    oth = sorted([(v["best_score"], u, v) for u, v in idx.items() if v["kind"] in ("substack", "blog", "paper", "dataset")], reverse=True)
    for s, u, v in oth[:100]:
        L.append(f"- [{v['kind']}] {u} (best thread score {s}; threads {', '.join(v['threads'][:3])})")
    L.append("")
    open(CATALOG, "w").write("\n".join(L) + "\n")
    return len(ghs), len(oth)


# ---------------------------------------------------------------- main
def run_pass(args, st, posts):
    pp = PullPush(min_gap=args.pp_gap)
    stats = {"new_pullpush": 0, "new_fc": 0, "new_raw": 0}
    stats["new_raw"] = ingest_raw(posts)
    subs = args.subs.split(",") if args.subs else list(SUBREDDITS)
    if not args.no_pullpush:
        for sub in subs:
            pages = args.pages_adjacent if sub in ADJACENT else args.pages
            # deep backfill cursor
            stats["new_pullpush"] += pullpush_listing(pp, posts, st, sub, pages, "backfill")
            # fresh head (always re-check newest page)
            key = f"pp:{sub}:head"
            data = pp.get("submission", {"subreddit": sub, "size": 100, "sort": "desc", "sort_type": "created_utc"})
            if data:
                for p in data:
                    if merge(posts, norm_post(p, "pullpush", key)):
                        stats["new_pullpush"] += 1
                st["jobs"][key] = {"at": now_pt(), "newest": max(p["created_utc"] for p in data)}
            save_state(st)
            save_posts(posts)
        # targeted queries on core analytics subs
        core = [s for s in subs if s not in ADJACENT]
        for sub in core:
            for q in args.sub_queries.split("|"):
                if q:
                    stats["new_pullpush"] += pullpush_query(pp, posts, st, sub, q)
            save_state(st)
        for q in QUERIES:
            stats["new_pullpush"] += pullpush_query(pp, posts, st, None, q)
        save_state(st)
        save_posts(posts)
    if not args.no_firecrawl:
        # recent discovery: each core subreddit x a few queries, plus global queries, restricted to past year
        core = [s for s in subs if s not in ADJACENT]
        for sub in core:
            fc_new = fc_query(posts, st, f"site:reddit.com/r/{sub}", limit=25, tbs="qdr:y")
            stats["new_fc"] += fc_new
            for q in args.fc_sub_queries.split("|"):
                if q:
                    stats["new_fc"] += fc_query(posts, st, f"site:reddit.com/r/{sub} {q}", limit=15)
            save_state(st)
        for sub in [s for s in subs if s in ADJACENT]:
            stats["new_fc"] += fc_query(posts, st, f"site:reddit.com/r/{sub} {ADJ_QUERY_FILTER}", limit=20, tbs="qdr:y")
        for q in QUERIES:
            stats["new_fc"] += fc_query(posts, st, f"site:reddit.com {q} (analytics OR model OR stat)", limit=20)
        save_state(st)
        stats["new_raw"] += ingest_raw(posts)
    rescore_all(posts)
    if args.comments and not args.no_pullpush:
        stats["comments"] = fetch_comments(pp, posts, args.comments, st)
        rescore_all(posts)
    if args.enrich_links and not args.no_firecrawl:
        stats["links_scraped"] = enrich_links(posts, st, args.enrich_links)
    save_posts(posts)
    save_state(st)
    g, o = rebuild_catalog(posts, st)
    stats.update({"total_posts": len(posts), "github_links": g, "other_links": o,
                  "pp_calls": pp.calls, "pp_rate_limited": pp.rate_limited})
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", action="store_true")
    ap.add_argument("--continuous", action="store_true")
    ap.add_argument("--interval-hours", type=float, default=12.0)
    ap.add_argument("--subs", default="")
    ap.add_argument("--pages", type=int, default=3, help="PullPush backfill pages (100 posts each) per core sub per pass")
    ap.add_argument("--pages-adjacent", type=int, default=1)
    ap.add_argument("--pp-gap", type=float, default=4.0)
    ap.add_argument("--sub-queries", default="github|metric|model|umpire|referee|expected|calibration|props")
    ap.add_argument("--queries-per-sub", type=int, default=0)
    ap.add_argument("--fc-sub-queries", default="built|github|metric")
    ap.add_argument("--comments", type=int, default=0)
    ap.add_argument("--enrich-links", type=int, default=0)
    ap.add_argument("--no-pullpush", action="store_true")
    ap.add_argument("--no-firecrawl", action="store_true")
    ap.add_argument("--rebuild-catalog", action="store_true")
    ap.add_argument("--ingest-only", action="store_true")
    args = ap.parse_args()

    os.makedirs(RAW, exist_ok=True)
    lf = open(LOCK, "w")
    try:
        fcntl.flock(lf, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("another harvest is running; exiting")
        return 0
    st = load_state()
    posts = load_posts()
    if args.rebuild_catalog or args.ingest_only:
        ingest_raw(posts)
        rescore_all(posts)
        save_posts(posts)
        print(rebuild_catalog(posts, st), len(posts))
        return 0
    while True:
        t0 = time.time()
        stats = run_pass(args, st, posts)
        stats["elapsed_s"] = round(time.time() - t0, 1)
        stats["at"] = now_pt()
        st.setdefault("runs", []).append(stats)
        st["runs"] = st["runs"][-50:]
        save_state(st)
        log("pass done " + json.dumps(stats))
        if not args.continuous:
            break
        time.sleep(max(args.interval_hours, 0.25) * 3600)
        st = load_state()
        posts = load_posts()
    return 0


if __name__ == "__main__":
    sys.exit(main())
