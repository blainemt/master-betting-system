"""Collect written manager, director, VP and board reviews into review_verdict events."""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
from pathlib import Path

from .attribution import UNATTRIBUTED, normalize_agent, path_agent
from .emit import DEFAULT_EVENTS_DIR, REPO_ROOT, _events_dir, emit
from .schema import PT, deterministic_id, now_pt_iso

LEVELS = ("manager", "director", "vp", "board")
VERDICT = re.compile(
    r"^\s*(?:#{1,6}\s*)?(?:[-*]\s+)?\**\s*(?:overall\s+)?verdict\s*\**\s*[:\-–—]\s*\**\s*(.+?)\s*$",
    re.I,
)
DEFAULT_REVIEWERS = {
    "vp_strategy": "Strategy Lab",
    "vp_execution": "Risk & Bankroll",
    "board": "Board",
    "qbr": "Board",
    "director_research": "Strategy Lab",
    "director_modeling": "Model Researcher",
    "director_trading": "Slate Planner",
    "director_risk": "Risk & Bankroll",
    "director_data": "Data Guardian",
}


def level_of(path):
    p = Path(path)
    n = p.name.lower()
    if n.startswith("review_") and p.suffix.lower() == ".md":
        return "manager"
    if n.startswith(("director_", "team_")):
        return "director"
    if n.startswith("vp_"):
        return "vp"
    if n.startswith(("board_", "qbr_")):
        return "board"
    return None


def _field(text, names):
    pat = r"^\s*(?:[-*]\s*)?\**(?:" + "|".join(names) + r")\**\s*:\s*\**\s*(.+?)\s*$"
    m = re.search(pat, text, re.I | re.M)
    return m.group(1).strip() if m else None


def normalize_verdict(v):
    u = str(v or "").upper().strip().strip("*" + chr(96) + " ")
    m = re.match(r"(PASS WITH FIXES|PASSED WITH FIXES|PASS|PASSED|FAIL|FAILED|APPROVED|APPROVE|"
                 r"SENT BACK|SEND BACK|SEND-BACK|REJECTED|REJECT|DEFERRED|DEFER)\b", u)
    if not m:
        return "UNKNOWN"
    x = m.group(1)
    return {
        "PASSED WITH FIXES": "PASS WITH FIXES", "PASSED": "PASS", "FAILED": "FAIL",
        "APPROVE": "APPROVED", "SEND BACK": "SENT_BACK", "SEND-BACK": "SENT_BACK",
        "SENT BACK": "SENT_BACK", "REJECT": "REJECTED", "DEFER": "DEFERRED",
    }.get(x, x)


def review_files(root, level=None):
    r = Path(root)
    files = []
    if level in (None, "manager"):
        files += sorted((r / "research/review").glob("REVIEW_*.md"))
    md = r / "research/org/minutes"
    if md.exists():
        for p in sorted(md.glob("*.md")):
            lv = level_of(p)
            if lv and lv != "manager" and (level is None or lv == level):
                files.append(p)
    return files


def parse_review(root, path):
    r, p = Path(root), Path(path)
    text = p.read_text(errors="replace")
    level = level_of(p)
    if not level:
        raise ValueError(f"Unrecognized review file: {p}")
    rel = str(p.resolve().relative_to(r.resolve()))
    weights = {}
    try:
        weights = json.loads((r / "research/org/incentive_weights.json").read_text())
    except (OSError, ValueError):
        pass
    folder_owner = weights.get("review_folder_owner", {})

    # Split meeting minutes into sections; manager reviews normally have one overall verdict.
    sections = re.split(r"(?m)^(?=#{2,3}\s)", text)
    chunks = []
    if level == "manager":
        chunks = [text]
    else:
        for sec in sections:
            if any(VERDICT.match(line) for line in sec.splitlines()):
                chunks.append(sec)
        # Multiple verdicts within one section are handled below as separate lines.
        if not chunks:
            chunks = [text]

    out = []
    global_reviewer = _field(text, ["reviewer", "chair"])
    if global_reviewer:
        # "Analysis Manager (The Auditor). Reviewed ..." keeps the reviewer only.
        global_reviewer = re.split(r"\.\s+Reviewed\b", global_reviewer)[0].strip()
    default_reviewer = next((v for k, v in DEFAULT_REVIEWERS.items() if p.name.lower().startswith(k)), None)

    for ci, chunk in enumerate(chunks):
        lines = chunk.splitlines()
        vidx = [i for i, line in enumerate(lines) if VERDICT.match(line)]
        if level != "manager" and len(vidx) > 1:
            units = []
            for j, i in enumerate(vidx):
                start = i if j else 0
                end = vidx[j + 1] if j + 1 < len(vidx) else len(lines)
                units.append("\n".join(lines[start:end]))
        elif level == "manager":
            units = [chunk]
        else:
            units = [chunk]

        for unit in units:
            unit_lines = unit.splitlines()
            vi = next((i for i, line in enumerate(unit_lines) if VERDICT.match(line)), None)
            raw = VERDICT.match(unit_lines[vi]).group(1).replace("*", "").strip() if vi is not None else ""
            verdict = normalize_verdict(raw)
            heading = next((line.lstrip("# ").strip() for line in unit_lines if line.startswith("#")), "")
            reviewed = _field(unit, ["reviewed", "target", "item"]) or (
                heading if level != "manager" and heading and not heading.lower().startswith("verdict") else None
            ) or _field(text, ["reviewed", "target"]) or heading or rel
            maker_raw = _field(unit, ["maker", "maker agent", "maker bot", "agent", "author", "owner"])
            if not maker_raw:
                maker_raw = _field(text, ["maker", "maker agent", "maker bot"]) if level == "manager" or len(chunks) == 1 else None
            agent = normalize_agent(maker_raw) if maker_raw else None
            basis = "explicit:review" if agent else "unattributed"
            if not agent:
                folders = re.findall(r"(research/[A-Za-z0-9_]+)/", reviewed)
                for folder in folders:
                    if folder in folder_owner:
                        agent = folder_owner[folder]
                        basis = "inferred:review_folder_owner"
                        break
                    a, b = path_agent(folder + "/")
                    if a != UNATTRIBUTED:
                        agent, basis = a, b
                        break
            agent = agent or UNATTRIBUTED

            summary = ""
            if vi is not None:
                for line in unit_lines[vi + 1:]:
                    if line.strip():
                        if not line.startswith("#"):
                            summary = line.strip()
                        break
            required = re.search(r"Must fix before reporting as final or any live change:\s*(.*)", text, re.I)
            issues_raw = _field(unit, ["issues found", "issues_found"])
            try:
                issues = int(issues_raw) if issues_raw is not None else None
            except ValueError:
                issues = None
            if issues is None and verdict == "PASS":
                issues = 0
            reviewer = _field(unit, ["reviewer"]) or global_reviewer or default_reviewer or "unknown"
            reviewer = re.split(r"\.\s+Reviewed\b", reviewer)[0].strip()
            item = f"{rel}#{len(out)}"
            out.append({
                "reviewer_level": level,
                "reviewer": reviewer,
                "target": reviewed.replace("\\", "").replace(chr(96), "")[:500],
                "verdict": verdict,
                "verdict_detail": raw[:300],
                "issues_found": issues,
                "summary": (summary or (required.group(0) if required else ""))[:1000],
                "review_path": rel,
                "review_item": item,
                "agent": agent,
                "agent_attribution": basis,
                "independent_review": (
                    False if agent != UNATTRIBUTED and reviewer.lower() == agent.lower()
                    else True if agent != UNATTRIBUTED and reviewer != "unknown" else None
                ),
            })
    return out


def collect_reviews(root=REPO_ROOT, level=None, events_dir=None, only=None):
    r = Path(root)
    edir = _events_dir(events_dir)
    edir.mkdir(parents=True, exist_ok=True)
    state_path = edir / ".review_state.json"
    files = [Path(only)] if only else review_files(r, level)
    if only and not files[0].is_absolute():
        files = [r / files[0]]
    counts = {"files": 0, "emitted": 0, "unchanged": 0, "errors": 0}
    with open(edir / ".review_state.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            state = json.loads(state_path.read_text())
        except (OSError, ValueError):
            state = {}
        for p in files:
            try:
                records = parse_review(r, p)
                counts["files"] += 1
                ts = dt.datetime.fromtimestamp(p.stat().st_mtime, tz=PT).isoformat(timespec="seconds")
                for rec in records:
                    digest = hashlib.sha1(json.dumps(rec, sort_keys=True).encode()).hexdigest()[:20]
                    key = rec["review_item"]
                    prev = state.get(key) or {}
                    if prev.get("hash") == digest:
                        counts["unchanged"] += 1
                        continue
                    revision = int(prev.get("revision", 0)) + 1
                    eid = deterministic_id("review_verdict", "hierarchical", key, revision, digest)
                    if emit("review_verdict", dict(rec, revision=revision), ts_pt=ts,
                            source="review:" + rec["reviewer_level"], event_id=eid, events_dir=edir):
                        state[key] = {"hash": digest, "revision": revision}
                        counts["emitted"] += 1
                    else:
                        counts["errors"] += 1
            except Exception:
                counts["errors"] += 1
        tmp = state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=1, sort_keys=True))
        os.replace(tmp, state_path)
    return counts


def record_review(root, level, *, name, target, agent, verdict, reviewer=None, summary="", date=None):
    """Create a new review document and emit its verdict. Never overwrite an existing review."""
    r = Path(root)
    date = date or dt.datetime.now(PT).date().isoformat()
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")
    v = normalize_verdict(verdict)
    if v == "UNKNOWN":
        raise ValueError(f"Unsupported verdict: {verdict}")
    if not normalize_agent(agent):
        raise ValueError("A new review must name the maker agent")
    if level == "manager":
        p = r / "research/review" / f"REVIEW_{date}_{slug}.md"
    elif level in ("director", "vp", "board"):
        prefix = f"{level}_{slug}_" if level != "board" or slug else "board_"
        p = r / "research/org/minutes" / f"{prefix}{date}.md"
    else:
        raise ValueError(level)
    p.parent.mkdir(parents=True, exist_ok=True)
    clean = lambda x: str(x or "").replace("\n", " ").strip()
    block = (
        f"## Review: {clean(target)}\n"
        f"Reviewed: {clean(target)}\n"
        f"Maker: {clean(agent)}\n"
        f"Reviewer: {clean(reviewer or 'unknown')}\n"
        f"Verdict: {v}\n\n{clean(summary)}\n"
    )
    if level == "manager":
        # Use the heading expected by the existing incentive scorecard.
        block = f"# Manager Review: {clean(target)}\nReviewed: {clean(target)}\nMaker: {clean(agent)}\n" \
                f"Reviewer: {clean(reviewer or 'Analysis Manager')}\nRecorded: {now_pt_iso()}\n\n" \
                f"## Verdict: {v}\n\n{clean(summary)}\n"
        with open(p, "x") as f:
            f.write(block)
    else:
        # Meetings may contain several decisions; append a distinct section.
        with open(p, "a") as f:
            if f.tell() == 0:
                f.write(f"# {level} review {date}\n\n")
            f.write(block + "\n")
    collect_reviews(r, level=level, only=p)
    return p


def cli(level=None):
    ap = argparse.ArgumentParser(description="Scan review documents or record a review verdict.")
    ap.add_argument("--root", default=str(REPO_ROOT))
    ap.add_argument("--file", help="collect only this review file")
    if level is None:
        ap.add_argument("--level", choices=LEVELS)
    sub = ap.add_subparsers(dest="command")
    sub.add_parser("scan", help="collect new or changed review documents (default)")
    rec = sub.add_parser("record", help="write a verdict and emit it immediately")
    rec.add_argument("--name", required=True, help="review topic, director department, or VP (strategy/execution)")
    rec.add_argument("--target", required=True)
    rec.add_argument("--agent", required=True, help="maker bot that receives credit")
    rec.add_argument("--verdict", required=True)
    rec.add_argument("--reviewer")
    rec.add_argument("--summary", default="")
    rec.add_argument("--date")
    if level is None:
        rec.add_argument("--level", dest="record_level", choices=LEVELS, required=True)
    a = ap.parse_args()
    lv = level or getattr(a, "level", None)
    if a.command == "record":
        p = record_review(a.root, level or a.record_level, name=a.name, target=a.target, agent=a.agent,
                          verdict=a.verdict, reviewer=a.reviewer, summary=a.summary, date=a.date)
        print(json.dumps({"written": str(p)}))
    else:
        print(json.dumps(collect_reviews(a.root, level=lv, only=a.file)))
