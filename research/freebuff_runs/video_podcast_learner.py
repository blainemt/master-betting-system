#!/usr/bin/env python3
"""video_podcast_learner.py - continuous zero-Grok YouTube & podcast transcript learner.

Watches curated YouTube channels (AI-agent engineering + sharp sports-betting / quant)
and seed videos, pulls captions, extracts actionable structural lessons, appends them
to VIDEO_LESSONS_DIGEST.md, and emits a candidate queue (learned_upgrades.jsonl)
for Sora's Nightly Dreamer and the Daily Agent Board Meeting.

Canonical deploy target (when allowed by the active sandbox):
  research/alpha_scanner/video_podcast_learner.py
  outputs under research/alpha_scanner/vp_learner/

Safety: no LLM / no API keys / zero Grok tokens. Never opens *.db. Never edits live
betting code. Writes only under its own --out-dir. Low RAM (streams one transcript
at a time, runs on the 15 GiB control plane well under 100 MB).

Transcript backend: youtube-transcript-api if importable (checked in --deps-dir
first), else a stdlib fallback that parses captionTracks from the watch page.

Usage:
  python3 video_podcast_learner.py --video WAgDpy3XecM        # one video (seed)
  python3 video_podcast_learner.py --once --max-videos 6      # one watch cycle
  python3 video_podcast_learner.py --dry-run --video <url>    # extract, print only
  python3 video_podcast_learner.py --daemon --interval 3600   # 24/7 loop
  python3 video_podcast_learner.py --resolve-watchlist        # check channel handles
"""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import gzip
import hashlib
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

UA = "Mozilla/5.0 (X11; Linux x86_64) video-podcast-learner/1.0"
YT_WATCH = "https://www.youtube.com/watch?v={vid}"
YT_OEMBED = "https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json"
YT_FEED = "https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
YT_ATOM = "{http://www.w3.org/2005/Atom}"
YT_YT = "{http://www.youtube.com/xml/schemas/2015}"

# Curated watchlist: (label, channel handle/url, family).
# Channel IDs are resolved lazily from the channel page and cached in state.json,
# because handles are more stable than IDs to human review.
DEFAULT_WATCHLIST = [
    ("Nate Herk | AI Automation", "@nateherk", "ai_agent_engineering"),
    ("Anthropic", "@anthropic-ai", "ai_agent_engineering"),
    ("OpenAI", "@OpenAI", "ai_agent_engineering"),
    ("xAI", "@xai", "ai_agent_engineering"),
    ("Latent Space", "@latentspacepod", "ai_agent_engineering"),
    ("Dwarkesh Podcast", "@DwarkeshPatel", "ai_agent_engineering"),
    ("American Optimist", "@TheAmericanOptimist", "ai_agent_engineering"),
    ("Joe Lonsdale", "@joelonsdale", "ai_agent_engineering"),
    ("Unabated", "@unabated", "sports_betting_quant"),
    ("Sharp Betting", "@sharpbetting", "sports_betting_quant"),
    ("Bet The Board", "@BetTheBoard", "sports_betting_quant"),
    ("Pinnacle", "@PinnacleSports", "sports_betting_quant"),
]

SEED_VIDEOS = [
    ("WAgDpy3XecM", "Claude Engineering Lead (Felix Rieseberg): Stop Using Claude Like It's 2026", "ai_agent_engineering"),
]

# Lesson categories -> where a lesson would fold in (runbook and/or org chart).
CATEGORY_RULES = [
    ("altitude", "runbook+org_chart", r"goal beyond the goal|higher abstraction|why (?:are|do) you|what(?:'s| is) the (?:ultimate )?goal|what do you hope|what(?:'s| is) your point|instead of (?:just )?(?:asking|doing)|step back|ultimate (?:goal|outcome)|intent(?:ion)? behind"),
    ("ambition_depth", "runbook+org_chart", r"unreasonable goal|unreasonable|ambitious|ambition|10x|1,000x|moon ?shot|not a little faster|dramatically|start(?:ing)? from scratch|pep talk|10 seconds.*200|200 ?ms|from the ground up"),
    ("outside_judge", "runbook+org_chart", r"judge|grading|grader|rubric|evaluat|what good looks like|outside (?:program|tool|judge|session)|fresh (?:claude )?session|self[- ]?(?:grade|evaluat|judg)|a/?b test|pull request|review comments"),
    ("range_verbs", "runbook+org_chart", r"replace (?:the )?nouns? with verbs?|verb instead of a noun|nouns? with verbs?|perspectives?|other (?:domains|perspectives)|cross[- ]?domain|work simulation|cosplay|educate|convince|inform|deliverable"),
    ("prompt_hygiene", "runbook", r"expert programmer|you are an expert|role[- ]?play|persona|named agent|act like|act as|shut(?:ting|s)? yourself out|label|tag the model"),
    ("harness_subagents", "runbook", r"sub[- ]?agent|delegat|harness|unhobbl|agent (?:loop|tool)|tool use|custom tool|memory|context window"),
    ("human_pilot", "org_chart", r"human (?:component|judgment|in the loop)|pilot|thought partner|where do (?:we|i) provide|value as (?:an )?individual|what (?:do|can) (?:we|i) bring|humanity|unique to you|complement"),
    ("verification_workflow", "runbook", r"verify|verification|check(?:s|ing)? (?:the |its |your )?(?:work|output|result)|test(?:s|ing)? (?:it|the)|reproduc|deterministic|evidence|shortest path|data[- ]driven|first[- ]principles|from scratch"),
    ("process_speed", "runbook", r"faster|speed|latency|throughput|turnaround|automat(?:e|ion|ed)|bottleneck|pipeline|loop"),
]

ACTION_CUES = re.compile(
    r"\b(instead of|rather than|the (?:trick|key|point|goal|reason|thing|idea) is|you should|you want|you need|you have to|"
    r"we (?:should|need|have to|started|switched|found|tried)|i (?:started|tell|want|recommend|switched|found)|"
    r"don't|never|always|best case|worst case|has to|must|make sure|try to|pick|replace|ask (?:yourself|the model|claude)|"
    r"give (?:the model|claude|it)|let (?:the model|claude|it)|use (?:an? )?(?:outside|fresh|new|separate))\b",
    re.I,
)
FILLER_START = re.compile(r"^(?:yeah|so|um|uh|and|but|like|okay|right|yeah yeah|absolutely|totally|i mean)\b[, ]*", re.I)
TS_LINE = re.compile(r"^\s*\(?((?:\d{1,2}:)?\d{1,2}:\d{2})\)?\s*[-–—:]?\s*(.+?)\s*$")


# --------------------------------------------------------------------------- http
def http_get(url: str, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def http_get_json(url: str, timeout: int = 25):
    return json.loads(http_get(url, timeout).decode("utf-8", "replace"))


def video_id_from(value: str) -> str:
    value = value.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", value):
        return value
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})", value)
    if m:
        return m.group(1)
    raise ValueError(f"cannot parse YouTube video id from {value!r}")


def resolve_channel_id(handle_or_url: str) -> str | None:
    h = handle_or_url.strip()
    if re.fullmatch(r"UC[A-Za-z0-9_-]{22}", h):
        return h
    if h.startswith("http"):
        url = h
    elif h.startswith("@"):
        url = f"https://www.youtube.com/{h}"
    else:
        url = f"https://www.youtube.com/@{h}"
    try:
        html = http_get(url).decode("utf-8", "replace")
    except Exception:
        return None
    for pat in (r'"channelId":"(UC[A-Za-z0-9_-]{22})"', r'channel_id=(UC[A-Za-z0-9_-]{22})'):
        m = re.search(pat, html)
        if m:
            return m.group(1)
    return None


# ------------------------------------------------------------------------ sources
def fetch_channel_videos(channel_id: str, limit: int = 8) -> list[dict]:
    xml = http_get(YT_FEED.format(cid=channel_id)).decode("utf-8", "replace")
    root = ET.fromstring(xml)
    out = []
    for e in root.findall(f"{YT_ATOM}entry")[:limit]:
        vid = e.findtext(f"{YT_YT}videoId")
        if not vid:
            continue
        out.append({
            "video_id": vid,
            "title": (e.findtext(f"{YT_ATOM}title") or "").strip(),
            "published": (e.findtext(f"{YT_ATOM}published") or "").strip(),
        })
    return out


def fetch_video_meta(video_id: str) -> dict:
    meta = {"video_id": video_id, "title": "", "channel": "", "description": "", "chapters": [], "url": YT_WATCH.format(vid=video_id)}
    try:
        o = http_get_json(YT_OEMBED.format(vid=video_id))
        meta["title"] = o.get("title", "")
        meta["channel"] = o.get("author_name", "")
    except Exception:
        pass
    try:
        html = http_get(YT_WATCH.format(vid=video_id)).decode("utf-8", "replace")
        m = re.search(r'"shortDescription":"((?:[^"\\]|\\.)*)"', html)
        if m:
            desc = json.loads('"' + m.group(1) + '"')
            meta["description"] = desc
            for line in desc.splitlines():
                cm = TS_LINE.match(line)
                if cm and len(cm.group(2)) > 1 and not cm.group(2).startswith("http"):
                    meta["chapters"].append({"ts": cm.group(1), "title": cm.group(2)[:120]})
        if not meta["title"]:
            t = re.search(r'"title":"((?:[^"\\]|\\.)*)","lengthSeconds"', html)
            if t:
                meta["title"] = json.loads('"' + t.group(1) + '"')
    except Exception:
        pass
    return meta


# --------------------------------------------------------------------- transcript
def _load_yta(deps_dir: str | None):
    if deps_dir and os.path.isdir(deps_dir) and deps_dir not in sys.path:
        sys.path.insert(0, deps_dir)
    try:
        from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore
        return YouTubeTranscriptApi
    except Exception:
        return None


def fetch_transcript(video_id: str, deps_dir: str | None = None) -> list[dict]:
    YTA = _load_yta(deps_dir)
    if YTA is not None:
        try:
            tl = YTA().list(video_id)
            tr = tl.find_transcript(["en"]).fetch()
            segs = tr.to_raw_data()
            if segs:
                return [{"start": float(s["start"]), "text": " ".join(str(s["text"]).split())} for s in segs if s.get("text")]
        except Exception:
            pass
    # stdlib fallback: captionTracks baseUrl => timedtext JSON
    html = http_get(YT_WATCH.format(vid=video_id)).decode("utf-8", "replace")
    m = re.search(r'"captionTracks":(\[.*?\])', html)
    if not m:
        raise RuntimeError(f"no transcript tracks for {video_id}")
    tracks = json.loads(m.group(1))
    track = next((t for t in tracks if t.get("languageCode", "").startswith("en")), tracks[0])
    url = track["baseUrl"] + "&fmt=json3"
    raw = json.loads(http_get(url).decode("utf-8", "replace"))
    segs = []
    for ev in raw.get("events", []):
        text = " ".join("".join(s.get("utf8", "") for s in ev.get("segs", [])).split())
        if text and not text.startswith("["):
            segs.append({"start": ev.get("tStartMs", 0) / 1000.0, "text": text})
    if not segs:
        raise RuntimeError(f"empty transcript for {video_id}")
    return segs


# --------------------------------------------------------------------- extraction
def fmt_ts(t: float) -> str:
    m = int(t // 60)
    s = int(t % 60)
    return f"{m:02d}:{s:02d}"


def build_chunks(segs: list[dict], target_sec: float = 28.0) -> list[dict]:
    chunks, cur, start, last = [], [], None, None
    for s in segs:
        t = float(s.get("start", 0.0))
        if start is None:
            start = t
        cur.append(s.get("text", ""))
        last = t
        if last - start >= target_sec:
            chunks.append({"start": start, "text": " ".join(cur)})
            cur, start = [], None
    if cur and start is not None:
        chunks.append({"start": start, "text": " ".join(cur)})
    return chunks


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text)
    out = []
    for p in parts:
        p = " ".join(p.split())
        if 50 <= len(p) <= 360:
            out.append(p)
    return out


def classify(text: str) -> list[tuple[str, str]]:
    hits = []
    for name, target, pat in CATEGORY_RULES:
        if re.search(pat, text, re.I):
            hits.append((name, target))
    return hits


def extract_lessons(meta: dict, segs: list[dict], max_lessons: int = 18) -> list[dict]:
    chunks = build_chunks(segs)
    chapters = meta.get("chapters") or []
    chap_marks = []
    for ch in chapters:
        secs = [int(x) for x in re.findall(r"\d+", ch["ts"])]
        if not secs:
            continue
        sec = secs[0] * 60 + secs[1] if len(secs) == 2 else (secs[0] * 3600 + secs[1] * 60 + secs[2] if len(secs) >= 3 else secs[0] * 60)
        chap_marks.append((sec, ch["title"]))
    chap_marks.sort()

    def chapter_for(t: float) -> str:
        cur = ""
        for sec, title in chap_marks:
            if sec <= t + 1:
                cur = title
            else:
                break
        return cur

    candidates = []
    for c in chunks:
        for sent in split_sentences(c["text"]):
            if not ACTION_CUES.search(sent):
                continue
            cats = classify(sent)
            if not cats:
                continue
            clean = FILLER_START.sub("", sent).strip()
            clean = clean.replace(">>", "").strip()
            if len(clean) < 45:
                continue
            for name, target in cats[:2]:
                candidates.append({
                    "ts": fmt_ts(c["start"]),
                    "start": c["start"],
                    "category": name,
                    "fold_target": target,
                    "chapter": chapter_for(c["start"]),
                    "lesson": clean,
                })

    # Deduplicate near-identical lessons by normalized shingle hash, cap per category.
    seen, per_cat, lessons = set(), {}, []
    for cand in sorted(candidates, key=lambda x: x["start"]):
        norm = re.sub(r"[^a-z0-9 ]", "", cand["lesson"].lower())
        key = hashlib.sha1(" ".join(norm.split()[:9]).encode()).hexdigest()[:12]
        if key in seen:
            continue
        if per_cat.get(cand["category"], 0) >= 5:
            continue
        seen.add(key)
        per_cat[cand["category"]] = per_cat.get(cand["category"], 0) + 1
        lessons.append(cand)
        if len(lessons) >= max_lessons:
            break
    return lessons


# ------------------------------------------------------------------------ outputs
def _atomic_write(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def load_json(path: str, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def append_digest(out_dir: str, rec: dict) -> str:
    digest_path = os.path.join(out_dir, "VIDEO_LESSONS_DIGEST.md")
    if not os.path.exists(digest_path):
        _atomic_write(digest_path, "# Video & Podcast Lessons Digest\n\nAppend-only, zero-Grok extraction by `video_podcast_learner.py`.\nAll items are PENDING AUDIT candidates, never EDGE claims.\n")
    lines = [
        "",
        f"## {rec['meta'].get('title') or rec['video_id']} (`{rec['video_id']}`)",
        f"- URL: {rec['meta'].get('url')}",
        f"- Channel: {rec['meta'].get('channel') or '?'} | Family: {rec['family']}",
        f"- Extracted: {rec['extracted_at']} | Segments: {rec['n_segments']} | Chapters: {len(rec['meta'].get('chapters') or [])}",
    ]
    if rec["meta"].get("chapters"):
        lines.append("- Chapters: " + "; ".join(f"{c['ts']} {c['title']}" for c in rec["meta"]["chapters"][:20]))
    lines.append("")
    lines.append("| Time | Chapter | Category | Lesson | Fold to |")
    lines.append("|---|---|---|---|---|")
    for l in rec["lessons"]:
        safe = l["lesson"].replace("|", "\\|")
        lines.append(f"| {l['ts']} | {l['chapter'][:40].replace('|', '/')} | {l['category']} | {safe} | {l['fold_target']} |")
    lines.append("")
    with open(digest_path, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return digest_path


def emit_candidates(out_dir: str, rec: dict) -> int:
    queue_path = os.path.join(out_dir, "learned_upgrades.jsonl")
    n = 0
    with open(queue_path, "a", encoding="utf-8") as f:
        for l in rec["lessons"]:
            uid = hashlib.sha1(f"{rec['video_id']}:{l['ts']}:{l['category']}".encode()).hexdigest()[:12]
            row = {
                "id": f"vp_{uid}",
                "source": "video_podcast_learner",
                "video_id": rec["video_id"],
                "video_title": rec["meta"].get("title", ""),
                "channel": rec["meta"].get("channel", ""),
                "family": rec["family"],
                "ts": l["ts"],
                "category": l["category"],
                "lesson": l["lesson"],
                "fold_target": l["fold_target"],
                "status": "PENDING_AUDIT",
                "queued_for": ["sora_nightly_dreamer", "daily_board_meeting"],
                "created_at": rec["extracted_at"],
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    return n


# ------------------------------------------------------------------------- runner
def process_video(video_id: str, family: str, out_dir: str, deps_dir: str | None, dry_run: bool) -> dict | None:
    meta = fetch_video_meta(video_id)
    segs = fetch_transcript(video_id, deps_dir)
    lessons = extract_lessons(meta, segs)
    rec = {
        "video_id": video_id,
        "family": family,
        "meta": meta,
        "n_segments": len(segs),
        "lessons": lessons,
        "extracted_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if dry_run:
        return rec
    os.makedirs(os.path.join(out_dir, "transcripts"), exist_ok=True)
    with gzip.open(os.path.join(out_dir, "transcripts", f"{video_id}.json.gz"), "wt", encoding="utf-8") as f:
        json.dump(segs, f)
    append_digest(out_dir, rec)
    emit_candidates(out_dir, rec)
    idx_path = os.path.join(out_dir, "lessons_index.json")
    idx = load_json(idx_path, {})
    idx[video_id] = {
        "title": meta.get("title", ""),
        "channel": meta.get("channel", ""),
        "family": family,
        "n_lessons": len(lessons),
        "categories": sorted({l["category"] for l in lessons}),
        "extracted_at": rec["extracted_at"],
    }
    _atomic_write(idx_path, json.dumps(idx, indent=1, ensure_ascii=False))
    return rec


def cycle(args) -> int:
    out_dir = args.out_dir
    os.makedirs(out_dir, exist_ok=True)
    deps_dir = args.deps_dir
    state_path = os.path.join(out_dir, "state.json")
    seen_path = os.path.join(out_dir, "seen_videos.json")
    state = load_json(state_path, {"channel_ids": {}, "source_health": {}, "cycle": 0, "last_run": None})
    seen = load_json(seen_path, {})
    state["cycle"] = int(state.get("cycle", 0)) + 1
    state["last_run"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    targets: list[tuple[str, str, str]] = []
    for vid, title, fam in SEED_VIDEOS:
        targets.append((vid, title, fam))
    watchlist = DEFAULT_WATCHLIST
    wl_override = os.path.join(out_dir, "watchlist.json")
    if os.path.exists(wl_override):
        try:
            watchlist = [(w[0], w[1], w[2]) for w in load_json(wl_override, [])]
        except Exception:
            pass
    if not args.seed_only:
        for label, handle, fam in watchlist:
            cid = state["channel_ids"].get(handle)
            if not cid:
                cid = resolve_channel_id(handle)
                if cid:
                    state["channel_ids"][handle] = cid
                else:
                    state["source_health"][label] = "channel_id_unresolved"
                    continue
            try:
                vids = fetch_channel_videos(cid, limit=args.per_channel)
                state["source_health"][label] = f"ok:{len(vids)}"
                for v in vids:
                    targets.append((v["video_id"], v["title"], fam))
            except Exception as e:
                state["source_health"][label] = f"feed_err:{type(e).__name__}"
            time.sleep(0.3)

    processed, failed = 0, 0
    for vid, title, fam in targets:
        if vid in seen:
            continue
        if processed >= args.max_videos:
            break
        try:
            rec = process_video(vid, fam, out_dir, deps_dir, args.dry_run)
            if rec is None:
                failed += 1
                continue
            seen[vid] = {"title": rec["meta"].get("title") or title, "at": rec["extracted_at"], "lessons": len(rec["lessons"])}
            processed += 1
            print(f"[vp] {vid} {rec['meta'].get('title','')[:60]!r} segs={rec['n_segments']} lessons={len(rec['lessons'])}")
            if args.dry_run:
                for l in rec["lessons"][:12]:
                    print(f"   [{l['ts']}] ({l['category']}/{l['fold_target']}) {l['lesson'][:150]}")
        except Exception as e:
            failed += 1
            seen[vid] = {"error": f"{type(e).__name__}: {str(e)[:120]}", "at": state["last_run"]}
            print(f"[vp] {vid} FAILED {type(e).__name__}: {str(e)[:120]}")
        time.sleep(0.4)

    state["last_cycle"] = {"processed": processed, "failed": failed, "candidates_seen": len(targets)}
    if not args.dry_run:
        _atomic_write(seen_path, json.dumps(seen, indent=1, ensure_ascii=False))
        _atomic_write(state_path, json.dumps(state, indent=1, ensure_ascii=False))
    print(f"[vp] cycle done: processed={processed} failed={failed} newly_seen={len(targets)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Zero-Grok YouTube & podcast transcript learner")
    ap.add_argument("--out-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "vp_learner"))
    ap.add_argument("--deps-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "_vp_learner_deps"))
    ap.add_argument("--video", default=None, help="URL or 11-char id; process only this video")
    ap.add_argument("--family", default="manual_seed")
    ap.add_argument("--once", action="store_true", help="one watchlist cycle")
    ap.add_argument("--seed-only", action="store_true", help="only SEED_VIDEOS in --once")
    ap.add_argument("--max-videos", type=int, default=6)
    ap.add_argument("--per-channel", type=int, default=4)
    ap.add_argument("--daemon", action="store_true")
    ap.add_argument("--interval", type=int, default=3600)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--resolve-watchlist", action="store_true")
    args = ap.parse_args()

    if args.resolve_watchlist:
        for label, handle, fam in DEFAULT_WATCHLIST:
            print(f"{label:28s} {handle:26s} -> {resolve_channel_id(handle)}")
            time.sleep(0.3)
        return 0

    if args.video:
        vid = video_id_from(args.video)
        rec = process_video(vid, args.family, args.out_dir, args.deps_dir, args.dry_run)
        if rec is None:
            return 1
        print(f"[vp] {vid} segs={rec['n_segments']} lessons={len(rec['lessons'])}")
        if args.dry_run:
            for l in rec["lessons"]:
                print(f"[{l['ts']}] ({l['category']}/{l['fold_target']}) {l['lesson'][:200]}")
        return 0

    if args.daemon:
        os.makedirs(args.out_dir, exist_ok=True)
        lock = open(os.path.join(args.out_dir, ".learner.lock"), "w")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("[vp] another learner instance holds the lock; exiting")
            return 0
        while True:
            try:
                cycle(args)
            except Exception as e:
                print(f"[vp] cycle error {type(e).__name__}: {str(e)[:200]}")
            time.sleep(max(300, args.interval))

    if args.once or True:
        return cycle(args)


if __name__ == "__main__":
    sys.exit(main())
