#!/usr/bin/env python3
"""Bulk podcast transcript harvester (text only; never downloads audio or video).

Usage
  .venv/bin/python harvest_podcasts.py [--manifest channels_manifest.json] [--workers 3]
        [--target 320] [--min-words 1500] [--only-category CAT] [--dry-list]

Sources supported in the manifest
  youtube_channel : list uploads with yt-dlp --flat-playlist (metadata only)
  youtube_search  : yt-dlp flat ytsearch (metadata only), for diffuse topics
  youtube_video   : explicit video ids
  podscripts_show : podscripts.co transcript archive (plain HTTP, Firecrawl scrape fallback)

Transcripts: youtube-transcript-api (caption tracks, manual preferred over auto), yt-dlp
--skip-download --write-auto-sub as fallback, Firecrawl /v2/scrape as last resort for web pages.

Output
  corpus/episodes.jsonl.gz  one record per episode: episode_id, category, show, title, url,
                            published_at, source, word_count, transcript_text (+ caption_kind, duration_s)
  corpus/catalog.json       metadata only (no transcript text)
  corpus/harvest_log.json   per-source counts and failures
Re-runs are incremental: episodes already in the corpus are kept and skipped.
"""
import argparse, datetime as dt, gzip, html, json, os, re, subprocess, sys, threading, time
import urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
YTDLP = os.path.join(HERE, ".venv", "bin", "yt-dlp")
if not os.path.exists(YTDLP):
    YTDLP = "yt-dlp"
CORPUS = os.path.join(HERE, "corpus", "episodes.jsonl.gz")
CATALOG = os.path.join(HERE, "corpus", "catalog.json")
LOG = os.path.join(HERE, "corpus", "harvest_log.json")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
MAX_WORDS = 60000
CATEGORIES = ["sharp_betting", "analytics_film", "quant_trading", "poker_decision", "sports_science_injury", "coaching_incentives"]

_print_lock = threading.Lock()
def log(*a):
    with _print_lock:
        print(*a, flush=True)

def http_get(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")

def firecrawl_scrape(url):
    """Fallback web fetch through Firecrawl v2 (needs FIRECRAWL_API_KEY in env; never printed)."""
    key = os.environ.get("FIRECRAWL_API_KEY")
    if not key:
        return None
    body = json.dumps({"url": url, "formats": ["markdown"], "onlyMainContent": True}).encode()
    req = urllib.request.Request("https://api.firecrawl.dev/v2/scrape", data=body, method="POST",
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        import importlib.util as _fcu
        _fcs = _fcu.spec_from_file_location('_fcl', os.path.abspath(os.path.join(os.path.dirname(__file__), '../../firecrawl_sources/fc_common.py')))
        _fcm = _fcu.module_from_spec(_fcs)
        _fcs.loader.exec_module(_fcm)
        fc = _fcm.direct_guard(__file__)
        def _fetch_fc():
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read().decode())
        d = fc.guarded_direct("podcast_harvest", 1, _fetch_fc)
        return (d.get("data") or {}).get("markdown")
    except Exception as e:
        log("  firecrawl scrape failed:", type(e).__name__)
        return None

# ---------------- listing ----------------
def ytdlp_list(target, n):
    try:
        out = subprocess.run([YTDLP, "--flat-playlist", "--playlist-end", str(n), "-J", target],
                             capture_output=True, text=True, timeout=240).stdout
        d = json.loads(out) if out.strip() else {}
    except Exception as e:
        log("  list failed", target, type(e).__name__)
        return []
    res = []
    for e in d.get("entries") or []:
        if not e or not e.get("id"):
            continue
        res.append({"id": e["id"], "title": e.get("title") or "", "duration": e.get("duration"),
                    "channel": e.get("channel") or d.get("channel") or ""})
    return res

def podscripts_list(slug, pages):
    urls = []
    for p in range(1, pages + 1):
        u = f"https://podscripts.co/podcasts/{slug}" + (f"?page={p}" if p > 1 else "")
        try:
            t = http_get(u)
        except Exception as e:
            log("  podscripts list failed", slug, p, type(e).__name__)
            break
        found = re.findall(r'href="(/podcasts/' + re.escape(slug) + r'/[^"#?]+)"', t)
        new = [f for f in dict.fromkeys(found) if f not in urls]
        if not new:
            break
        urls.extend(new)
        time.sleep(0.5)
    return ["https://podscripts.co" + u for u in urls]

# ---------------- transcripts ----------------
_yt_api = None
def yt_transcript(vid):
    global _yt_api
    from youtube_transcript_api import YouTubeTranscriptApi
    if _yt_api is None:
        _yt_api = YouTubeTranscriptApi()
    tl = _yt_api.list(vid)
    tr = None
    for finder in (lambda: tl.find_manually_created_transcript(["en", "en-US", "en-GB"]),
                   lambda: tl.find_generated_transcript(["en", "en-US", "en-GB"]),
                   lambda: next(iter(tl))):
        try:
            tr = finder(); break
        except Exception:
            continue
    if tr is None:
        raise RuntimeError("no transcript")
    fetched = tr.fetch()
    text = " ".join(s.text.replace("\n", " ") for s in fetched)
    text = html.unescape(re.sub(r"\s+", " ", text)).strip()
    kind = "auto" if tr.is_generated else "manual"
    return text, f"youtube_transcript_api:{kind}", None

def ytdlp_subs(vid):
    import tempfile, glob
    with tempfile.TemporaryDirectory(prefix="podsubs_") as td:
        subprocess.run([YTDLP, "--skip-download", "--write-subs", "--write-auto-sub", "--sub-lang", "en.*,en",
                        "--sub-format", "vtt", "-o", os.path.join(td, "%(id)s"), f"https://www.youtube.com/watch?v={vid}"],
                       capture_output=True, text=True, timeout=120)
        files = glob.glob(os.path.join(td, "*.vtt"))
        if not files:
            raise RuntimeError("no vtt")
        raw = open(files[0], encoding="utf-8", errors="ignore").read()
    lines, prev = [], None
    for l in raw.splitlines():
        l = l.strip()
        if not l or "-->" in l or l.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
            continue
        l = html.unescape(re.sub(r"<[^>]+>", "", l)).strip()
        if l and l != prev:
            lines.append(l); prev = l
    return " ".join(lines), "yt_dlp_subs", None

MONTHS = {m: i for i, m in enumerate(["january","february","march","april","may","june","july","august","september","october","november","december"], 1)}
def podscripts_transcript(url):
    try:
        t = http_get(url)
        src = "podscripts_http"
    except Exception:
        t = firecrawl_scrape(url); src = "podscripts_firecrawl"
        if not t:
            raise RuntimeError("fetch failed")
    title, published = None, None
    m = re.search(r"<title>(.*?)</title>", t, re.S)
    if m:
        title = html.unescape(m.group(1)).strip()
        title = re.sub(r"\s*[-|]\s*podscripts\.co\s*$", "", title, flags=re.I)
    m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', t)
    if m:
        published = m.group(1)
    if src == "podscripts_http":
        txt = re.sub(r"<script.*?</script>|<style.*?</style>", "", t, flags=re.S)
        txt = html.unescape(re.sub(r"<[^>]+>", "\n", txt))
        lines = [l.strip() for l in txt.split("\n") if l.strip()]
        start = 0
        for i, l in enumerate(lines[:200]):
            if l == "Transcript":
                start = i + 1
        while start < len(lines) and (lines[start] in ("A−", "A+", "100%", "♥") or re.match(r"^Discussion", lines[start]) or re.match(r"^\(\d+\)$", lines[start])):
            start += 1
        end = len(lines)
        for i in range(start, len(lines)):
            if lines[i].startswith("There aren't comments yet") or lines[i] == "More from this podcast" or lines[i].startswith("There are no comments"):
                end = i; break
        body = [l for l in lines[start:end] if not re.match(r"^\d{1,2}:\d{2}(:\d{2})?$", l)]
        text = " ".join(body)
    else:
        text = t
        i = text.find("Transcript")
        text = text[i:] if i >= 0 else text
        j = text.find("More from this podcast")
        text = text[:j] if j > 0 else text
    text = re.sub(r"\s+", " ", text).strip()
    if not published:
        m = re.search(r"(January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4}", t)
        published = m.group(0) if m else None
    return text, src, {"title": title, "published_at": published}

def yt_published(vid):
    """Best-effort publish date from the watch page metadata (HTML only, no media)."""
    try:
        t = http_get(f"https://www.youtube.com/watch?v={vid}", timeout=25)
        for pat in (r'"publishDate":"([^"]+)"', r'"uploadDate":"([^"]+)"', r'itemprop="datePublished" content="([^"]+)"'):
            m = re.search(pat, t)
            if m:
                return m.group(1)
    except Exception:
        return None
    return None

# ---------------- main ----------------
def norm_title(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()

def load_corpus():
    recs = []
    if os.path.exists(CORPUS):
        with gzip.open(CORPUS, "rt", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    recs.append(json.loads(line))
    return recs

def save_corpus(recs):
    os.makedirs(os.path.dirname(CORPUS), exist_ok=True)
    tmp = CORPUS + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=9) as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, CORPUS)
    cat = [{k: v for k, v in r.items() if k != "transcript_text"} for r in recs]
    with open(CATALOG + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"generated_pt": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                   "episodes": len(cat), "total_words": sum(r["word_count"] for r in recs),
                   "by_category": {c: sum(1 for r in recs if r["category"] == c) for c in CATEGORIES},
                   "catalog": cat}, f, indent=1, ensure_ascii=False)
    os.replace(CATALOG + ".tmp", CATALOG)

def candidates_for(src):
    typ = src["type"]
    rx = re.compile(src["title_regex"]) if src.get("title_regex") else None
    out = []
    if typ == "youtube_channel":
        rows = ytdlp_list(f"https://www.youtube.com/channel/{src['channel']}/videos", src.get("scan", 40))
        for r in rows:
            out.append({"kind": "youtube", "id": r["id"], "title": r["title"], "duration": r["duration"]})
    elif typ == "youtube_search":
        rows = ytdlp_list(f"ytsearch{src.get('scan', 20)}:{src['query']}", src.get("scan", 20))
        for r in rows:
            out.append({"kind": "youtube", "id": r["id"], "title": r["title"], "duration": r["duration"], "channel": r["channel"]})
    elif typ == "youtube_video":
        for v in src["ids"]:
            out.append({"kind": "youtube", "id": v, "title": "", "duration": None})
    elif typ == "podscripts_show":
        for u in podscripts_list(src["slug"], src.get("pages", 1)):
            slug_title = u.rstrip("/").split("/")[-1].replace("-", " ")
            out.append({"kind": "podscripts", "id": "ps:" + u.split("/podcasts/")[1].strip("/"), "title": slug_title, "url": u, "duration": None})
    mind = src.get("min_duration", 480)
    filt = []
    for c in out:
        if c["kind"] == "youtube" and c.get("duration") is not None and c["duration"] < mind:
            continue
        if rx and not rx.search(c["title"] or ""):
            continue
        if c["kind"] == "youtube" and re.search(r"(?i)\b(shorts?|trailer|teaser)\b", c["title"] or ""):
            continue
        filt.append(c)
    return filt

def fetch_one(c, min_words):
    try:
        if c["kind"] == "youtube":
            try:
                text, source, _ = yt_transcript(c["id"])
            except Exception as e1:
                try:
                    text, source, _ = ytdlp_subs(c["id"])
                except Exception as e2:
                    return None, f"{type(e1).__name__}"
            wc = len(text.split())
            if wc < min_words:
                return None, f"short:{wc}"
            if wc > MAX_WORDS:
                return None, f"toolong:{wc}"
            pub = yt_published(c["id"])
            return {"episode_id": c["id"], "title": c["title"], "url": f"https://www.youtube.com/watch?v={c['id']}",
                    "published_at": pub, "source": source, "word_count": wc, "transcript_text": text,
                    "duration_s": c.get("duration"), "channel": c.get("channel")}, None
        else:
            text, source, meta = podscripts_transcript(c["url"])
            wc = len(text.split())
            if wc < min_words:
                return None, f"short:{wc}"
            if wc > MAX_WORDS:
                return None, f"toolong:{wc}"
            return {"episode_id": c["id"], "title": (meta or {}).get("title") or c["title"], "url": c["url"],
                    "published_at": (meta or {}).get("published_at"), "source": source, "word_count": wc,
                    "transcript_text": text, "duration_s": None, "channel": None}, None
    except Exception as e:
        return None, type(e).__name__

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=os.path.join(HERE, "channels_manifest.json"))
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--target", type=int, default=400, help="stop after this many total episodes in corpus")
    ap.add_argument("--min-words", type=int, default=1500)
    ap.add_argument("--only-category", default=None)
    ap.add_argument("--dry-list", action="store_true")
    ap.add_argument("--max-words", type=int, default=60000, help="drop marathon streams above this word count")
    ap.add_argument("--drop-ids", default="", help="comma-separated episode ids to remove from the corpus")
    a = ap.parse_args()

    man = json.load(open(a.manifest))
    exclude = set(man.get("exclude_ids", []))
    global MAX_WORDS
    MAX_WORDS = a.max_words
    corpus = load_corpus()
    if a.drop_ids:
        drop = set(x.strip() for x in a.drop_ids.split(",") if x.strip())
        before = len(corpus)
        corpus = [r for r in corpus if r["episode_id"] not in drop]
        log(f"dropped {before - len(corpus)} episodes")
        save_corpus(corpus)
    have = {r["episode_id"] for r in corpus}
    titles = {norm_title(r["title"]) for r in corpus}
    stats = []
    sources = [s for s in man["sources"] if not a.only_category or s["category"] == a.only_category]

    # list candidates per source (parallel listing)
    with ThreadPoolExecutor(6) as ex:
        listed = list(ex.map(candidates_for, sources))

    for src, cands in zip(sources, listed):
        if len(corpus) >= a.target:
            break
        picked = sum(1 for r in corpus if r.get("manifest_source") == src["show"])
        attempts = 0
        if picked >= src["max"]:
            stats.append({"category": src["category"], "show": src["show"], "listed": len(cands), "added": 0, "already": picked, "failures": {}})
            continue
        fails = {}
        todo = []
        for c in cands:
            if c["id"] in exclude or c["id"] in have:
                if c["id"] in have:
                    picked += 0
                continue
            todo.append(c)
        if a.dry_list:
            log(f"[list] {src['category']:22s} {src['show'][:40]:40s} candidates={len(cands)} new={len(todo)}")
            continue
        idx = 0
        max_attempts = src["max"] * 3
        while picked < src["max"] and idx < len(todo) and attempts < max_attempts and len(corpus) < a.target:
            batch = []
            while idx < len(todo) and len(batch) < a.workers and picked + len(batch) < src["max"]:
                c = todo[idx]; idx += 1
                nt = norm_title(c["title"])
                if c["id"] in have or (nt and nt in titles):
                    continue
                batch.append(c)
            if not batch:
                continue
            attempts += len(batch)
            with ThreadPoolExecutor(a.workers) as ex:
                results = list(ex.map(lambda c: (c, *fetch_one(c, a.min_words)), batch))
            for c, rec, err in results:
                if rec is None:
                    fails[err] = fails.get(err, 0) + 1
                    continue
                if rec["episode_id"] in have or norm_title(rec["title"]) in titles:
                    continue
                if not rec.get("title") and c["kind"] == "youtube":
                    try:
                        meta = subprocess.run([YTDLP, "--skip-download", "--print", "%(title)s|%(channel)s", rec["url"]],
                                              capture_output=True, text=True, timeout=90).stdout.strip().split("|")
                        rec["title"] = meta[0] if meta and meta[0] else rec["title"]
                        if len(meta) > 1 and not rec.get("channel"):
                            rec["channel"] = meta[1]
                    except Exception:
                        pass
                rec["category"] = src["category"]
                rec["show"] = src["show"] if not src["show"].startswith("search:") else (rec.get("channel") or src["show"])
                rec["manifest_source"] = src["show"]
                rec["harvested_pt"] = dt.datetime.now().astimezone().isoformat(timespec="seconds")
                corpus.append(rec); have.add(rec["episode_id"]); titles.add(norm_title(rec["title"]))
                picked += 1
            time.sleep(0.4)
        if not a.dry_list:
            save_corpus(corpus)
            stats.append({"category": src["category"], "show": src["show"], "listed": len(cands), "added": picked, "failures": fails})
            log(f"[done] {src['category']:22s} {src['show'][:40]:40s} +{picked:3d}  corpus={len(corpus)}  fails={fails}")

    if not a.dry_list:
        save_corpus(corpus)
        prev = json.load(open(LOG)) if os.path.exists(LOG) else {"runs": []}
        prev["runs"].append({"at_pt": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "sources": stats})
        json.dump(prev, open(LOG, "w"), indent=1)
        by = {c: sum(1 for r in corpus if r["category"] == c) for c in CATEGORIES}
        log("TOTAL", len(corpus), "words", sum(r["word_count"] for r in corpus), by)

if __name__ == "__main__":
    main()
