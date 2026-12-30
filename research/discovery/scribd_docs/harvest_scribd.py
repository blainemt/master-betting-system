#!/usr/bin/env python3
"""Bulk Scribd harvester: discovery, text pull, local pre-filter, Freebuff batch files.

Zero LLM tokens are spent reading documents. Python does discovery, fetching, cleaning,
scoring and batching; Freebuff Pro reads the batch files.

Usage
  python3 harvest_scribd.py discover [--limit 30] [--workers 4]   # Firecrawl search -> corpus/discovered.json
  python3 harvest_scribd.py fetch    [--target 260] [--chunk 12]  # Firecrawl scrape -> corpus/scribd_docs.jsonl.gz
  python3 harvest_scribd.py filter   [--batches 8] [--chunk-words 450]
  python3 harvest_scribd.py tasks                                 # standalone Freebuff task files in queue/
  python3 harvest_scribd.py all

Fetch path: Firecrawl CLI (`firecrawl`, authenticated via its stored login) because plain HTTP to
scribd.com returns a bot-challenge page. If FIRECRAWL_API_KEY is set, the Firecrawl v2 REST API is
used instead. Keys are never printed.

Output (text only, gzip)
  corpus/discovered.json          candidate URLs with query/bucket/title/snippet
  corpus/scribd_docs.jsonl.gz     one record per doc: doc_id, url, title, bucket, words, text, flags
  corpus/catalog.json             metadata only
  corpus/harvest_log.json         counts, failures
  corpus/freebuff_batches/batch_XX.md
Re-runs are incremental: docs already in the corpus are skipped.
"""
import argparse, gzip, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS_DIR = os.path.join(HERE, "corpus")
DISCOVERED = os.path.join(CORPUS_DIR, "discovered.json")
JSONL = os.path.join(CORPUS_DIR, "scribd_docs.jsonl.gz")
CATALOG = os.path.join(CORPUS_DIR, "catalog.json")
LOG = os.path.join(CORPUS_DIR, "harvest_log.json")
BATCH_DIR = os.path.join(CORPUS_DIR, "freebuff_batches")
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
MASTER = os.path.join(REPO, "research", "freebuff_runs", "MASTER_FINDINGS.md")
QUEUE = os.path.join(REPO, "research", "freebuff_runs", "queue")
FIRECRAWL = shutil.which("firecrawl") or os.path.expanduser("~/.local/bin/firecrawl")

QUERIES = {
 "betting_pricing": [
  "site:scribd.com sportsbook pricing market making odds",
  "site:scribd.com sports betting market efficiency closing line value",
  "site:scribd.com same game parlay correlation model",
  "site:scribd.com player prop prediction model NBA",
  "site:scribd.com NFL player props prediction model",
  "site:scribd.com NHL hockey prediction model betting",
  "site:scribd.com alternative lines spread totals pricing key numbers",
  "site:scribd.com in-play live betting model win probability",
  "site:scribd.com prediction market pricing sports event contracts",
  "site:scribd.com Kelly criterion optimal betting staking",
  "site:scribd.com cash out hedging sports betting exchange",
  "site:scribd.com Dixon-Coles Poisson football betting model",
  "site:scribd.com beating the bookmaker statistical model soccer",
  "site:scribd.com The Logic of Sports Betting market maker",
 ],
 "ml_models": [
  "site:scribd.com machine learning sports prediction ensemble",
  "site:scribd.com gradient boosting XGBoost sports outcome prediction",
  "site:scribd.com probability calibration isotonic Platt scaling",
  "site:scribd.com stacking ensemble learning probabilistic prediction",
  "site:scribd.com neural network sports forecasting",
  "site:scribd.com feature engineering predictive modeling sports",
  "site:scribd.com machine learning betting odds profit decorrelation",
  "site:scribd.com conformal prediction uncertainty quantification",
  "site:scribd.com time series forecasting sports performance",
  "site:scribd.com random forest basketball prediction",
 ],
 "advanced_stats": [
  "site:scribd.com Bayesian hierarchical sports model",
  "site:scribd.com hierarchical Bayesian player performance prediction",
  "site:scribd.com copula dependence tail dependence",
  "site:scribd.com copula sports correlated outcomes",
  "site:scribd.com state space model Kalman filter sports rating",
  "site:scribd.com dynamic linear model athlete rating",
  "site:scribd.com negative binomial zero inflated count model sports",
  "site:scribd.com distributional regression GAMLSS quantile",
  "site:scribd.com Monte Carlo simulation sports betting",
  "site:scribd.com Markov chain possession simulation basketball",
  "site:scribd.com skewed distribution modeling sports statistics",
  "site:scribd.com Elo rating system margin of victory",
  "site:scribd.com bivariate Poisson model sports scores",
  "site:scribd.com shrinkage empirical Bayes sports statistics",
 ],
 "quant_trading": [
  "site:scribd.com algorithmic trading sports exchanges",
  "site:scribd.com market microstructure adverse selection market maker inventory",
  "site:scribd.com binary option pricing digital option",
  "site:scribd.com optimal stopping early exercise American option",
  "site:scribd.com multivariate Kelly portfolio correlated bets",
  "site:scribd.com actuarial tail risk copula",
  "site:scribd.com Avellaneda Stoikov market making",
  "site:scribd.com risk management value at risk tail",
 ],
 "analytics_coaching_injury": [
  "site:scribd.com basketball analytics play type pick and roll defense",
  "site:scribd.com football analytics expected points fourth down",
  "site:scribd.com hockey analytics expected goals shot quality",
  "site:scribd.com NBA player tracking shot quality defense",
  "site:scribd.com NFL coverage man zone receiver target",
  "site:scribd.com injury return to play workload minutes restriction",
  "site:scribd.com rest back to back schedule fatigue NBA performance",
  "site:scribd.com tanking playoff incentives motivation sports",
  "site:scribd.com garbage time blowout minutes starters",
  "site:scribd.com sports analytics handbook methods",
  "site:scribd.com college football analytics bowl opt out",
  "site:scribd.com referee bias home advantage sports",
 ],
}

RELEVANT = (r"sport|bet|odds|nba|nfl|nhl|mlb|football|basketball|hockey|baseball|soccer|player|game|match|team|"
            r"copula|bayes|kalman|state.space|poisson|kelly|market mak|option|parlay|predict|forecast|calibrat|"
            r"machine learning|boost|ensemble|markov|monte carlo|injur|workload|coach|defen|probabilit|statistic|regression")
BUCKET_ORDER = {"betting_pricing": 0, "advanced_stats": 1, "ml_models": 2, "analytics_coaching_injury": 3, "quant_trading": 4}

DOC_RE = re.compile(r"https?://(?:[a-z]+\.)?scribd\.com/(?:document|doc|presentation)/\d+(?:/[A-Za-z0-9_\-]+)?")

def log(*a):
    print(*a, flush=True)

def load_json(p, default):
    try:
        with open(p) as f:
            return json.load(f)
    except Exception:
        return default

def save_json(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False)
    os.replace(tmp, p)

def doc_id(url):
    m = re.search(r"scribd\.com/(?:document|doc|presentation)/(\d+)", url)
    return m.group(1) if m else hashlib.md5(url.encode()).hexdigest()[:12]

def api_post(path, body, timeout=120):
    key = os.environ.get("FIRECRAWL_API_KEY")
    req = urllib.request.Request("https://api.firecrawl.dev/v2/" + path, data=json.dumps(body).encode(),
                                 method="POST", headers={"Authorization": "Bearer " + key,
                                                         "Content-Type": "application/json"})
    def _fetch_fc():
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    import importlib.util as _fcu
    _fcs = _fcu.spec_from_file_location("_fcl", os.path.abspath(os.path.join(os.path.dirname(__file__), "../../firecrawl_sources/fc_common.py")))
    _fcm = _fcu.module_from_spec(_fcs)
    _fcs.loader.exec_module(_fcm)
    fc = _fcm.direct_guard(__file__)
    est = 2 * max(1, (int(body.get("limit", 10)) + 9) // 10) if path == "search" else 1
    return fc.guarded_direct("scribd", est, _fetch_fc)

# ---------------- discovery ----------------
def search(query, limit):
    if os.environ.get("FIRECRAWL_API_KEY"):
        try:
            d = api_post("search", {"query": query, "limit": limit, "sources": ["web"]})
            w = (d.get("data") or {}).get("web") or []
            return [(x.get("url", ""), x.get("title", ""), x.get("description", "")) for x in w]
        except Exception as e:
            log("  api search failed:", type(e).__name__)
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "s.json")
        d = {}
        for attempt in range(5):
            try:
                pr = subprocess.run([FIRECRAWL, "search", query, "--limit", str(limit), "--json", "-o", out],
                                    capture_output=True, timeout=120, cwd=td)
                d = load_json(out, {})
                if d:
                    break
                err = (pr.stderr or b"").decode(errors="ignore") + (pr.stdout or b"").decode(errors="ignore")
                if "429" in err:
                    time.sleep(20 * (attempt + 1))
                    continue
                break
            except Exception as e:
                log("  cli search failed:", type(e).__name__)
                time.sleep(10)
        if not d:
            return None
    w = (d.get("data") or {}).get("web") or []
    return [(x.get("url", ""), x.get("title", ""), x.get("description", "")) for x in w]

def discover(limit=30, workers=4):
    found = load_json(DISCOVERED, {})
    jobs = [(b, q) for b, qs in QUERIES.items() for q in qs]
    def run(job):
        b, q = job
        return b, q, search(q, limit)
    with ThreadPoolExecutor(workers) as ex:
        for b, q, res in ex.map(run, jobs):
            n_new = 0
            if res is None:
                log(f"[discover] {b:26s} SEARCH_FAILED {q}")
                continue
            for url, title, desc in res:
                m = DOC_RE.search(url or "")
                if not m:
                    continue
                u = m.group(0).replace("http://", "https://")
                did = doc_id(u)
                if did not in found:
                    found[did] = {"doc_id": did, "url": u, "title": title, "snippet": (desc or "")[:300],
                                  "bucket": b, "query": q}
                    n_new += 1
            log(f"[discover] {b:26s} {len(res):3d} hits  +{n_new:3d}  total={len(found)}  {q}")
    save_json(DISCOVERED, found)
    from collections import Counter
    log("[discover] unique docs:", len(found), dict(Counter(v["bucket"] for v in found.values())))
    return found

# ---------------- fetch ----------------
NOISE = [
 re.compile(r"^\s*\[?Download to read ad-free\]?.*$", re.M),
 re.compile(r"^\s*-?\s*\[(?:Upload|Download free for 30 days|Privacy Policy)\].*$", re.M),
 re.compile(r"!\[[^\]]*\]\([^)]*\)"),
 re.compile(r"^\s*Opens in a new window.*$", re.M),
 re.compile(r"^\s*This website utilizes technologies such as cookies.*$", re.M),
]

def clean(md):
    for p in NOISE:
        md = p.sub("", md)
    md = re.sub(r"\[([^\]]+)\]\((?:https?://)?(?:www\.)?scribd\.com[^)]*\)", r"\1", md)
    md = re.sub(r"[ \t]+", " ", md)
    md = re.sub(r"\n\s*\n+", "\n\n", md)
    return md.strip()

class RateLimiter:
    """Shared pacing across threads: at most `per_min` scrape requests per rolling minute."""
    def __init__(self, per_min=30):
        self.per_min = per_min
        self.times = []
        self.lock = threading.Lock()
    def wait(self, n=1):
        while True:
            with self.lock:
                now = time.time()
                self.times = [t for t in self.times if now - t < 60]
                if len(self.times) + n <= self.per_min:
                    self.times.extend([now] * n)
                    return
                sleep_for = 60 - (now - self.times[0]) + 0.5
            time.sleep(max(1.0, sleep_for))

LIMITER = RateLimiter(int(os.environ.get("SCRIBD_SCRAPE_PER_MIN", "28")))

def scrape_chunk(urls):
    """Return ({url: markdown}, set_of_urls_that_failed_transiently).
    Uses REST if FIRECRAWL_API_KEY is set, else the Firecrawl CLI (stored login).
    Rate-limited URLs (HTTP 429) are retried with backoff and, if still failing, reported as
    transient so they are NOT recorded as permanent failures."""
    res, transient = {}, set()
    pending = list(urls)
    for attempt in range(6):
        if not pending:
            break
        LIMITER.wait(len(pending))
        got = {}
        if os.environ.get("FIRECRAWL_API_KEY"):
            for u in pending:
                try:
                    d = api_post("scrape", {"url": u, "formats": ["markdown"], "onlyMainContent": True})
                    got[u] = ((d.get("data") or {}).get("markdown") or "")
                except Exception:
                    pass
        else:
            with tempfile.TemporaryDirectory() as td:
                try:
                    subprocess.run([FIRECRAWL, "scrape", *pending, "--only-main-content"], capture_output=True,
                                   timeout=600, cwd=td)
                except Exception as e:
                    log("  cli scrape failed:", type(e).__name__)
                fdir = os.path.join(td, ".firecrawl")
                files = os.listdir(fdir) if os.path.isdir(fdir) else []
                for u in pending:
                    did = doc_id(u)
                    hit = [f for f in files if f"-{did}-" in f or f.endswith(f"-{did}.md")]
                    if hit:
                        with open(os.path.join(fdir, hit[0]), errors="ignore") as f:
                            got[u] = f.read()
        res.update(got)
        pending = [u for u in pending if u not in got]
        if pending:
            time.sleep(15 * (attempt + 1))
    transient.update(pending)
    for u in pending:
        res[u] = ""
    return res, transient

def read_corpus():
    docs = {}
    if os.path.exists(JSONL):
        with gzip.open(JSONL, "rt") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    docs[r["doc_id"]] = r
    return docs

def write_corpus(docs):
    os.makedirs(CORPUS_DIR, exist_ok=True)
    tmp = JSONL + ".tmp"
    with gzip.open(tmp, "wt", compresslevel=9) as f:
        for r in docs.values():
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, JSONL)
    cat = [{k: v for k, v in r.items() if k != "text"} for r in docs.values()]
    save_json(CATALOG, sorted(cat, key=lambda x: (x["bucket"], -x["words"])))

BOOK_HINT = re.compile(r"copyright|all rights reserved|table of contents|\bisbn\b", re.I)
ACADEMIC_HINT = re.compile(r"\babstract\b|\barxiv\b|\bdoi\b|journal|proceedings|working paper|\bssrn\b", re.I)

def fetch(target=260, chunk=12, workers=3, min_words=350, retry_failed=False):
    found = load_json(DISCOVERED, {})
    docs = read_corpus()
    logrec = load_json(LOG, {"failed": {}})
    todo = [v for k, v in found.items() if k not in docs and (retry_failed or k not in logrec["failed"])]
    # relevant titles first (drop obvious off-topic search noise), then academic-looking titles
    rel = re.compile(RELEVANT, re.I)
    todo = [v for v in todo if rel.search(v["title"] + " " + v["snippet"])
            or v["bucket"] in ("quant_trading", "advanced_stats")]
    todo.sort(key=lambda v: (0 if rel.search(v["title"] + " " + v["snippet"]) else 1,
                             0 if ACADEMIC_HINT.search(v["title"] + " " + v["snippet"]) else 1,
                             BUCKET_ORDER.get(v["bucket"], 9)))
    # interleave buckets so one bucket cannot crowd out the others
    by_b = {}
    for v in todo:
        by_b.setdefault(v["bucket"], []).append(v)
    inter = []
    while any(by_b.values()):
        for b in list(by_b):
            if by_b[b]:
                inter.append(by_b[b].pop(0))
    todo = inter
    todo = todo[:max(0, target - len(docs)) + 40]
    chunks = [todo[i:i + chunk] for i in range(0, len(todo), chunk)]
    log(f"[fetch] corpus={len(docs)} todo={len(todo)} chunks={len(chunks)}")
    def run(ch):
        got, transient = scrape_chunk([v["url"] for v in ch])
        return ch, got, transient
    with ThreadPoolExecutor(workers) as ex:
        for ch, res, transient in ex.map(run, chunks):
            for v in ch:
                if v["url"] in transient:
                    logrec.setdefault("transient", {})[v["doc_id"]] = v["url"]
                    continue
                logrec.get("transient", {}).pop(v["doc_id"], None)
                md = clean(res.get(v["url"], "") or "")
                words = len(md.split())
                if words < min_words:
                    logrec["failed"][v["doc_id"]] = {"url": v["url"], "words": words,
                                                     "reason": "empty_or_preview" if words else "no_text"}
                    continue
                title = v["title"]
                m = re.search(r"^#\s+(.+)$", md, re.M)
                if m and len(m.group(1)) < 200:
                    title = m.group(1).strip()
                docs[v["doc_id"]] = {
                    "doc_id": v["doc_id"], "url": v["url"], "title": title, "bucket": v["bucket"],
                    "query": v["query"], "words": words, "chars": len(md),
                    "academic_hint": bool(ACADEMIC_HINT.search(md[:6000])),
                    "book_hint": bool(BOOK_HINT.search(md[:4000])),
                    "text": md,
                }
            write_corpus(docs)
            save_json(LOG, logrec)
            log(f"[fetch] corpus={len(docs)} failed={len(logrec['failed'])}")
            if len(docs) >= target:
                break
    write_corpus(docs)
    save_json(LOG, logrec)
    return docs

# ---------------- pre-filter ----------------
KEYWORDS = {
 "pricing": ["market maker", "sportsbook", "closing line", "vig", "overround", "margin removal", "shin", "implied probability", "parlay", "same game", "correlation", "prop", "alternate", "alternative line", "cash out", "cash-out", "in-play", "in play", "kelly", "expected value", "edge"],
 "distributions": ["poisson", "negative binomial", "zero-inflated", "zero inflated", "hurdle", "skew", "gamma", "lognormal", "weibull", "beta-binomial", "multinomial", "overdispers", "quantile", "tail"],
 "dependence": ["copula", "correlation", "dependence", "covariance", "joint distribution", "conditional"],
 "bayes_state": ["bayesian", "hierarchical", "prior", "posterior", "shrinkage", "partial pooling", "kalman", "state space", "state-space", "dynamic linear", "mcmc", "empirical bayes"],
 "ml": ["gradient boosting", "xgboost", "lightgbm", "random forest", "neural network", "ensemble", "stacking", "calibrat", "brier", "log loss", "log-loss", "cross-validation", "cross validation", "feature", "overfit", "regulariz"],
 "simulation": ["monte carlo", "simulat", "markov", "possession", "transition matrix"],
 "context": ["minutes", "injur", "workload", "rest", "fatigue", "blowout", "garbage time", "motivation", "incentive", "tank", "playoff", "lineup", "rotation", "matchup", "coverage", "pace", "home advantage", "referee"],
}
FORMULA = re.compile(r"(=|\\frac|\\sum|\\prod|\\int|\\beta|\\alpha|\\lambda|\\sigma|\\theta|\\mu|\u03bb|\u03b2|\u03c3|\u03bc|\u2211|\u222b|\u2264|\u2265|\u221d)")
EQ_LINE = re.compile(r"[A-Za-z\)\]]\s*=\s*[^=]")

def chunk_text(text, n_words):
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    out, cur, cnt = [], [], 0
    for p in paras:
        w = len(p.split())
        if cnt + w > n_words and cur:
            out.append("\n\n".join(cur)); cur, cnt = [], 0
        cur.append(p); cnt += w
    if cur:
        out.append("\n\n".join(cur))
    return out

def master_terms():
    try:
        t = open(MASTER, errors="ignore").read().lower()
    except Exception:
        return set()
    return set(re.findall(r"fbq-\d+|[a-z_]{6,}", t))

def score_chunk(c):
    low = c.lower()
    n = max(1, len(c.split()))
    kw = {}
    for grp, words in KEYWORDS.items():
        kw[grp] = sum(low.count(w) for w in words)
    groups_hit = sum(1 for g in kw.values() if g > 0)
    lines = c.split("\n")
    eq = sum(1 for ln in lines if EQ_LINE.search(ln)) + len(FORMULA.findall(c))
    dens = eq / n * 100
    s = sum(min(v, 12) for v in kw.values()) + 6 * groups_hit + min(dens, 25) * 1.5
    # penalize source-code chunks (pandas/R listings are not modeling ideas)
    code_hits = len(re.findall(r"\b(def |import |return\b|pd\.|np\.|<-|print\(|library\(|ggplot|\.groupby|\.append\()", c))
    if code_hits >= 4:
        s -= min(40, 4 * code_hits)
    # penalize boilerplate
    if re.search(r"cookie|sign up|log in|privacy policy", low) and n < 120:
        s -= 20
    return s, kw, round(dens, 2)

def prefilter(batches=8, chunk_words=450, per_doc_max=4, top_chunks=None):
    docs = read_corpus()
    mt = master_terms()
    cands, seen = [], set()
    dup_docs = 0
    text_hashes = {}
    for d in docs.values():
        h = hashlib.md5(re.sub(r"\W+", "", d["text"][:5000]).lower().encode()).hexdigest()
        if h in text_hashes:
            dup_docs += 1
            continue
        text_hashes[h] = d["doc_id"]
        scored = []
        for i, c in enumerate(chunk_text(d["text"], chunk_words)):
            ch = hashlib.md5(re.sub(r"\W+", "", c).lower().encode()).hexdigest()
            if ch in seen or len(c.split()) < 80:
                continue
            seen.add(ch)
            s, kw, dens = score_chunk(c)
            if d.get("academic_hint"):
                s += 4
            if d.get("book_hint"):
                s -= 3
            # novelty vs MASTER_FINDINGS: share of chunk's rare tokens already present there
            toks = set(re.findall(r"[a-z_]{6,}", c.lower()))
            overlap = (len(toks & mt) / len(toks)) if toks else 0
            scored.append({"doc_id": d["doc_id"], "url": d["url"], "title": d["title"], "bucket": d["bucket"],
                           "chunk": i, "score": round(s, 1), "formula_density": dens,
                           "master_overlap": round(overlap, 3), "groups": [g for g, v in kw.items() if v],
                           "text": c})
        scored.sort(key=lambda x: -x["score"])
        cands.extend(scored[:per_doc_max])
    cands.sort(key=lambda x: -x["score"])
    if top_chunks:
        cands = cands[:top_chunks]
    os.makedirs(BATCH_DIR, exist_ok=True)
    for f in os.listdir(BATCH_DIR):
        os.remove(os.path.join(BATCH_DIR, f))
    # round-robin so each batch mixes buckets and score levels
    buckets = [[] for _ in range(batches)]
    for i, c in enumerate(cands):
        buckets[i % batches].append(c)
    index = []
    for b, items in enumerate(buckets, 1):
        p = os.path.join(BATCH_DIR, f"batch_{b:02d}.md")
        with open(p, "w") as f:
            f.write(f"# Scribd extraction batch {b:02d} ({len(items)} chunks)\n\n")
            f.write("Extract implementable formulas, distributions, pricing rules, features and validation designs "
                    "for the Kalshi alt-leg parlay / prop system. Mark each as NEW vs already in MASTER_FINDINGS.md.\n\n")
            for c in items:
                f.write(f"## [{c['doc_id']}#{c['chunk']}] {c['title']}\n")
                f.write(f"url: {c['url']} | bucket: {c['bucket']} | score: {c['score']} | formula_density: {c['formula_density']} | master_overlap: {c['master_overlap']}\n\n")
                f.write(c["text"].strip() + "\n\n")
        index.append({"batch": os.path.basename(p), "chunks": len(items), "bytes": os.path.getsize(p),
                      "docs": len({c["doc_id"] for c in items})})
    save_json(os.path.join(BATCH_DIR, "index.json"), {"docs_in_corpus": len(docs), "duplicate_docs_skipped": dup_docs,
                                                      "candidate_chunks": len(cands), "batches": index})
    log(f"[filter] docs={len(docs)} dup_docs={dup_docs} chunks={len(cands)} batches={len(index)}")
    return index

# ---------------- tasks ----------------
def write_tasks():
    idx = load_json(os.path.join(BATCH_DIR, "index.json"), {"batches": []})
    names = []
    os.makedirs(QUEUE, exist_ok=True)
    for b in idx["batches"]:
        n = b["batch"].replace("batch_", "").replace(".md", "")
        tid = f"SCRIBD-B{n}"
        prompt_name = f"{tid}_scribd_batch_{n}_extraction.txt"
        json_name = f"{tid}_scribd_batch_{n}_extraction.json"
        rel_batch = os.path.relpath(os.path.join(BATCH_DIR, b["batch"]), REPO)
        prompt = f"""# {tid}: Extract implementable modeling/pricing ideas from Scribd batch {n}

Pillar: research_discovery | Source: GB-131 bulk Scribd harvester (research/discovery/scribd_docs/harvest_scribd.py)

## Input
- {rel_batch} ({b['chunks']} pre-filtered chunks from {b['docs']} Scribd documents; keyword + formula-density + dedup pre-filter)
- Compare against research/freebuff_runs/MASTER_FINDINGS.md and research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md

## Task
1. Read every chunk in the batch. For each concrete formula, distribution, pricing rule, feature, calibration or validation method, record: doc id + URL, one-sentence description, the formula in plain notation, and which part of our system it maps to (alt-leg probability, prop distribution, SGP/correlation, ladder construction, live cash-out, sizing, grading).
2. Label each item NEW, PARTIAL (variant of something tested), or KNOWN (already in MASTER_FINDINGS).
3. Rank the NEW items by expected impact on high-probability alt-leg hit rates and by testability on existing walk-forward data. Propose at most 3 follow-up tests with exact OOS metric.
4. Do not reproduce long copyrighted passages; summarize and write formulas in your own notation.
5. Read-only on protected DBs (master.db, pm.db, snapshots.db, WAL/SHM), :8787, and production model files.

## Deliverables
- research/freebuff_runs/scribd_b{n}_extraction.md
- research/freebuff_runs/scribd_b{n}_extraction.json (items with labels, ranking, proposed tests)
"""
        meta = {"id": tid, "priority": 3, "status": "queued", "pillar": "research_discovery",
                "domain": f"scribd_batch_{n}_extraction",
                "title": f"Scribd batch {n}: extract implementable modeling/pricing ideas ({b['chunks']} chunks)",
                "prompt_file": "research/freebuff_runs/queue/" + prompt_name,
                "input_batch": rel_batch,
                "output_report": f"research/freebuff_runs/scribd_b{n}_extraction.md",
                "output_json": f"research/freebuff_runs/scribd_b{n}_extraction.json",
                "parent_studies": ["research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md", "FBQ-666"],
                "source": "GB-131 bulk Scribd harvester", "authored_by": "GB-131 executor",
                "note": "Standalone task file; not inserted into queue.json. Queue owner registers it."}
        with open(os.path.join(QUEUE, prompt_name), "w") as f:
            f.write(prompt)
        save_json(os.path.join(QUEUE, json_name), meta)
        names += [prompt_name, json_name]
    log("[tasks]", *names)
    return names

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["discover", "fetch", "filter", "tasks", "all"])
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--target", type=int, default=260)
    ap.add_argument("--chunk", type=int, default=12)
    ap.add_argument("--batches", type=int, default=8)
    ap.add_argument("--chunk-words", type=int, default=450)
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--min-words", type=int, default=350)
    a = ap.parse_args()
    os.makedirs(CORPUS_DIR, exist_ok=True)
    if a.cmd in ("discover", "all"):
        discover(a.limit, a.workers)
    if a.cmd in ("fetch", "all"):
        fetch(a.target, a.chunk, max(1, a.workers - 1), a.min_words, a.retry_failed)
    if a.cmd in ("filter", "all"):
        prefilter(a.batches, a.chunk_words)
    if a.cmd in ("tasks", "all"):
        write_tasks()

if __name__ == "__main__":
    main()
