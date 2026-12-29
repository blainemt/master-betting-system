#!/usr/bin/env python3
"""Shared read-only helpers for the Nightly Dreamer and the ROI-per-Hypothesis Ledger.

Rules baked in:
- Never open SQLite. Never write to data/. Never read credential files.
- Never overwrite a git-tracked report (*.md, *.json). Use safe_target()/unique_queue_path().
- Evaluation holdout seal: MAX_SLATE_DATE = 2026-12-26. Post-mortems stay read-only.
- Lightweight streaming only; no heavy compute on the shared control plane.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
    PT = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover
    PT = timezone(timedelta(hours=-8))

REPO = Path(__file__).resolve().parents[2]
DREAMER_DIR = REPO / "research" / "dreamer"
FREEBUFF_RUNS = REPO / "research" / "freebuff_runs"
QUEUE_DIR = FREEBUFF_RUNS / "queue"
ALPHA_DIR = REPO / "research" / "alpha_scanner"
ALPHA_DIGEST = ALPHA_DIR / "ALPHA_DIGEST.md"
EXPLORATION_LOGS = (
    FREEBUFF_RUNS / "EXPLORATION_LOG.md",
    ALPHA_DIR / "EXPLORATION_LOG.md",
    REPO / "EXPLORATION_LOG.md",
)
EXPERIMENT_LOG = FREEBUFF_RUNS / "experiment_log.jsonl"
REAL_BETS = REPO / "data" / "real_kalshi_combos.jsonl"
QUEUE_JSON = QUEUE_DIR / "queue.json"
PRIOR_FAMILIES = FREEBUFF_RUNS / "hypothesis_families.jsonl"
DAEX_HARVEST = REPO / "research" / "daex_cloud" / "outputs" / "daex247_harvest"
RUNPOD_DIR = REPO / "research" / "runpod_gpu"
AGENT37_OUTPUTS = REPO / "research" / "agent37_fleet" / "outputs"
AGENT37_RUNS = REPO / "research" / "agent37_fleet" / "runs"
LOSS_POSTMORTEMS = REPO / "research" / "loss_autopsy" / "postmortems"

# Evaluation holdout seal: no study may read or score slate dates after this day.
MAX_SLATE_DATE = "2026-12-26"

JOURNAL = DREAMER_DIR / "DREAM_JOURNAL.md"
RFCS = DREAMER_DIR / "ARCHITECTURAL_RFCS.md"
CONTRARIAN = DREAMER_DIR / "CONTRARIAN_BACKLOG.md"
LEDGER = DREAMER_DIR / "hypothesis_families.jsonl"
CONTRARIAN_JSONL = DREAMER_DIR / "contrarian_backlog.jsonl"
STATE = DREAMER_DIR / "dreamer_state.json"
LAST_RUN = DREAMER_DIR / "last_dream_run.json"

_SKIP_NAME_PAT = re.compile(r"secret|credential|passw|token|\.env|api[_-]?key", re.I)


# --------------------------------------------------------------------------- #
# Time
# --------------------------------------------------------------------------- #
def now_pt() -> datetime:
    return datetime.now(PT)


def pt_date_str(dt: datetime | None = None) -> str:
    return (dt or now_pt()).strftime("%Y-%m-%d")


def pt_compact(dt: datetime | None = None) -> str:
    return (dt or now_pt()).strftime("%Y%m%d")


def pt_stamp(dt: datetime | None = None) -> str:
    return (dt or now_pt()).strftime("%Y-%m-%dT%H:%M:%S%z")


# --------------------------------------------------------------------------- #
# NO-OVERWRITE GUARD
# --------------------------------------------------------------------------- #
def git_is_tracked(path) -> bool:
    """True if path is tracked in git (never write to such a file)."""
    try:
        rel = Path(path).resolve().relative_to(REPO.resolve())
    except Exception:
        return False
    r = subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "--error-unmatch", str(rel)],
        capture_output=True, text=True, check=False,
    )
    return r.returncode == 0


def safe_target(path, date_str: str | None = None) -> Path:
    """Writable path; if the requested path is git-tracked, use a versioned sibling."""
    p = Path(path)
    if not git_is_tracked(p):
        return p
    ds = date_str or pt_compact()
    alt = p.with_name(f"{p.stem}.{ds}{p.suffix}")
    n = 2
    while git_is_tracked(alt):
        alt = p.with_name(f"{p.stem}.{ds}.v{n}{p.suffix}")
        n += 1
    return alt


def unique_queue_path(queue_dir: Path, stem: str, ext: str = ".md") -> Path:
    """Fresh queue spec filename that never collides with an existing or tracked file."""
    p = Path(queue_dir) / f"{stem}{ext}"
    n = 2
    while p.exists() or git_is_tracked(p):
        p = Path(queue_dir) / f"{stem}_v{n}{ext}"
        n += 1
    return p


def read_text(path, max_bytes: int = 16000) -> str:
    try:
        with open(path, "r", errors="replace") as f:
            return f.read(max_bytes)
    except Exception:
        return ""


def load_json(path, default=None):
    try:
        with open(path, "r", errors="replace") as f:
            return json.load(f)
    except Exception:
        return default


# --------------------------------------------------------------------------- #
# Failure-mode / verdict scanning
# --------------------------------------------------------------------------- #
VERDICT_RE = re.compile(
    r"(VERDICT\s*[:\-]?\s*[^\n]{0,140}|Verdict\s*[:\-]?\s*[^\n]{0,140}"
    r"|Final result\s*[:\-]?\s*[^\n]{0,140}|##+\s*Bottom line[^\n]{0,140})"
)

FAILURE_PATTERNS = {
    "rfq_premium_haircut": re.compile(
        r"\brfq\b.{0,40}(haircut|premium|price|cost)|haircut|combo premium|correlation haircut|rfq premium", re.I),
    "fee_drag": re.compile(
        r"post[- ]fee|fee[- ]adjusted|invalid_fee|fee drag|fee cliff|exact[- ]fee|taker fee", re.I),
    "multiplicity_failure": re.compile(
        r"benjamini|bh[-_ ]?cert|holm|multiplicity|formal cells|q\s*=\s*0\.|q[- ]value", re.I),
    "coverage_join_gap": re.compile(
        r"not testable|untestable|no joinable|data[- ]gap|single[- ]date|joinable sample is tiny|"
        r"coverage (gap|missing)|missing coverage|cannot be tested|no rows", re.I),
    "low_power_small_n": re.compile(
        r"low power|underpowered|tiny sample|insufficient sample|small sample|too few", re.I),
    "historical_to_realized_decay": re.compile(
        r"historical lift|realized lift|prior[- ]fit|shrink(age)?|decay|historical .{0,30}realized", re.I),
    "maker_adverse_selection": re.compile(
        r"adverse[- ]selection|maker fill|shadow_sim|maker_fill_simulator|shadow_quotes", re.I),
    "leakage_finding": re.compile(
        r"data leakage|leakage (bug|found|detected|issue|flag)|leaked (feature|data)|lookahead", re.I),
    "threshold_symptom_tuning": re.compile(
        r"ad-hoc|tweak(ed)?|threshold sweep|grid search|parameter sweep|threshold (tune|tuning)", re.I),
    "crash_or_infra": re.compile(
        r"traceback|crash|timeout|rate limit|session[- ]end", re.I),
}


def classify_failure_tags(text: str) -> list[str]:
    return [k for k, pat in FAILURE_PATTERNS.items() if pat.search(text)]


def extract_verdict(text: str) -> str:
    m = VERDICT_RE.search(text)
    if not m:
        return ""
    line = re.sub(r"\s+", " ", m.group(1)).strip()
    return line[:160]


def _is_skipped_name(name: str) -> bool:
    low = name.lower()
    if _SKIP_NAME_PAT.search(low):
        return True
    if low.startswith("logs_"):
        return True
    return False


def scan_recent_outputs(days: float = 14.0, max_files: int = 800) -> list[dict]:
    """Scan recent research output summaries (md/json) for verdicts + failure tags."""
    now = now_pt().timestamp()
    cutoff = now - days * 86400.0
    candidates: list[tuple[Path, float, int]] = []

    def add_dir(d: Path, patterns=("*",)):
        if not d.exists():
            return
        seen = set()
        for pat in patterns:
            for p in d.glob(pat):
                if not p.is_file():
                    continue
                if p.suffix.lower() not in (".md", ".json", ".jsonl"):
                    continue
                if _is_skipped_name(p.name):
                    continue
                rp = str(p.resolve())
                if rp in seen:
                    continue
                seen.add(rp)
                try:
                    st = p.stat()
                except OSError:
                    continue
                if st.st_mtime < cutoff or st.st_size == 0 or st.st_size > 5_000_000:
                    continue
                candidates.append((p, st.st_mtime, st.st_size))

    add_dir(FREEBUFF_RUNS, ("*.md", "*.json"))
    add_dir(RUNPOD_DIR, ("*.md", "*.json"))
    add_dir(DAEX_HARVEST, ("digest_*.md", "*_latest.json"))
    add_dir(LOSS_POSTMORTEMS, ("postmortem_latest.md",))
    if AGENT37_OUTPUTS.exists():
        for p in AGENT37_OUTPUTS.glob("*/summary.json"):
            try:
                st = p.stat()
            except OSError:
                continue
            if st.st_mtime >= cutoff and 0 < st.st_size <= 5_000_000 and not _is_skipped_name(p.name):
                candidates.append((p, st.st_mtime, st.st_size))

    # dedupe by resolved path, newest first
    dedup: dict[str, tuple[Path, float, int]] = {}
    for p, mt, sz in candidates:
        key = str(p.resolve())
        if key not in dedup or mt > dedup[key][1]:
            dedup[key] = (p, mt, sz)
    items = sorted(dedup.values(), key=lambda x: x[1], reverse=True)[:max_files]

    out = []
    for p, mt, sz in items:
        text = read_text(p, max_bytes=12000)
        tags = classify_failure_tags(text)
        verdict = extract_verdict(text)
        sports = [s for s in ("nba", "nfl", "nhl", "mlb", "ncaab", "ncaaf", "wnba")
                  if re.search(rf"\b{s}\b", text, re.I)]
        age_h = (now - mt) / 3600.0
        out.append({
            "path": str(p.relative_to(REPO)) if str(p).startswith(str(REPO)) else str(p),
            "mtime_pt": datetime.fromtimestamp(mt, PT).strftime("%Y-%m-%d %H:%M"),
            "age_hours": round(age_h, 1),
            "size": sz,
            "window": "recent24_72h" if age_h <= 72.0 else "cross_week",
            "verdict": verdict,
            "tags": tags,
            "sports": sports,
        })
    return out


def read_exploration_logs() -> list[dict]:
    out = []
    for p in EXPLORATION_LOGS:
        if not p.exists():
            continue
        try:
            sz = p.stat().st_size
        except OSError:
            continue
        if sz == 0:
            continue
        text = read_text(p, max_bytes=12000)
        for line in text.splitlines():
            line = line.strip()
            if line:
                out.append({"path": str(p.relative_to(REPO)), "line": line[:240]})
        if len(out) >= 30:
            break
    return out


# --------------------------------------------------------------------------- #
# Alpha digest
# --------------------------------------------------------------------------- #
def read_alpha_digest(max_items: int = 12) -> dict:
    if not ALPHA_DIGEST.exists():
        return {"cycles": [], "items": [], "text_present": False}
    text = read_text(ALPHA_DIGEST, max_bytes=60000)
    cycles = re.findall(r"^##\s*Cycle\s+\d+\s*-\s*([^\n]+)$", text, re.M)
    items = []
    cur = None
    for line in text.splitlines():
        m = re.match(r"^(\d+)\.\s+\*\*([\d.]+)\*\*\s+\[([^\]]+)\]\(([^)]+)\)\s+-\s+`([^`]+)`(.*)$", line.strip())
        if m:
            if cur:
                items.append(cur)
            cur = {
                "rank": int(m.group(1)),
                "score": float(m.group(2)),
                "title": m.group(3)[:200],
                "url": m.group(4),
                "source": m.group(5),
                "concepts": "",
                "candidate": "",
                "snippet": "",
            }
            continue
        if cur is not None:
            s = line.strip()
            if s.startswith("- concepts:"):
                val = s.split(":", 1)[1].strip()
                parts = val.split("|")
                cur["concepts"] = parts[0].strip()[:160]
                for extra in parts[1:]:
                    cm2 = re.search(r"candidate:\s*`([^`]+)`", extra)
                    if cm2:
                        cur["candidate"] = cm2.group(1)
            elif s.startswith("- ") and not cur["snippet"]:
                cur["snippet"] = s[2:][:220]
            cm = re.search(r"candidate:\s*`([^`]+)`", s)
            if cm:
                cur["candidate"] = cm.group(1)
    if cur:
        items.append(cur)
    return {
        "cycles": cycles,
        "items": items[:max_items],
        "text_present": True,
        "n_items": len(items),
    }


# --------------------------------------------------------------------------- #
# Experiment log (streaming, lightweight)
# --------------------------------------------------------------------------- #
def scan_experiment_log(days_back: float = 14.0, as_of: str | None = None) -> dict:
    as_of = as_of or pt_date_str()
    try:
        cutoff = (datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=days_back)).strftime("%Y-%m-%d")
    except Exception:
        cutoff = "2026-12-13"
    stats = {
        "rows": 0, "studies": set(), "families": {}, "status": {},
        "invalid_fee": 0, "keep": 0, "paper_candidate": 0,
        "n_keep_not_promoted": 0, "n_discard": 0,
        "ts_min": "", "ts_max": "", "days_back": days_back, "cutoff": cutoff,
    }
    if not EXPERIMENT_LOG.exists():
        stats["studies"] = []
        return stats
    try:
        with open(EXPERIMENT_LOG, "r", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                ts = str(row.get("ts_pt", ""))
                day = ts[:10]
                if day and day < cutoff:
                    continue
                stats["rows"] += 1
                if day:
                    if not stats["ts_min"] or day < stats["ts_min"]:
                        stats["ts_min"] = day
                    if not stats["ts_max"] or day > stats["ts_max"]:
                        stats["ts_max"] = day
                fam = str(row.get("family") or row.get("study_id") or "unknown")
                stats["families"][fam] = stats["families"].get(fam, 0) + 1
                st = str(row.get("status") or "unknown")
                stats["status"][st] = stats["status"].get(st, 0) + 1
                sid = str(row.get("study_id") or "")
                if sid:
                    stats["studies"].add(sid)
    except Exception:
        pass
    stats["invalid_fee"] = stats["status"].get("invalid_fee", 0)
    stats["keep"] = stats["status"].get("keep", 0)
    stats["paper_candidate"] = (
        stats["status"].get("paper_candidate", 0)
        + stats["status"].get("forward_paper_candidate_only", 0)
    )
    stats["n_keep_not_promoted"] = stats["status"].get("not_promoted", 0)
    stats["n_discard"] = stats["status"].get("discard", 0)
    stats["n_studies"] = len(stats["studies"])
    stats["studies"] = sorted(stats["studies"])
    stats["top_families"] = sorted(stats["families"].items(), key=lambda kv: -kv[1])[:12]
    return stats


# --------------------------------------------------------------------------- #
# Real settled bets post-mortem (READ-ONLY streaming)
# --------------------------------------------------------------------------- #
def scan_real_bets(days_back: float = 14.0, as_of: str | None = None) -> dict:
    as_of = as_of or pt_date_str()
    try:
        cutoff = (datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=days_back)).strftime("%Y-%m-%d")
    except Exception:
        cutoff = "2026-12-13"
    res = {
        "present": REAL_BETS.exists(), "lines_total": 0, "rows_in_window": 0,
        "tickets": 0, "wins": 0, "losses": 0, "stake_sum": 0.0, "pnl_sum": 0.0,
        "roi": None, "win_rate": None, "date_min": "", "date_max": "",
        "cutoff": cutoff, "max_date": MAX_SLATE_DATE, "note_counts": {},
    }
    if not REAL_BETS.exists():
        return res
    try:
        with open(REAL_BETS, "r", errors="replace") as f:
            for line in f:
                res["lines_total"] += 1
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                if d.get("is_correction") is True or d.get("corrects_ref_id"):
                    continue
                pnl = d.get("pnl")
                if pnl is None:
                    continue
                day = str(d.get("graded_at") or d.get("placed_at") or "")[:10]
                if not day:
                    continue
                if day < cutoff or day > MAX_SLATE_DATE:
                    continue
                res["rows_in_window"] += 1
                try:
                    pnl_f = float(pnl)
                except Exception:
                    continue
                res["tickets"] += 1
                res["pnl_sum"] += pnl_f
                try:
                    res["stake_sum"] += float(d.get("stake") or 0.0)
                except Exception:
                    pass
                if pnl_f > 0:
                    res["wins"] += 1
                elif pnl_f < 0:
                    res["losses"] += 1
                if not res["date_min"] or day < res["date_min"]:
                    res["date_min"] = day
                if not res["date_max"] or day > res["date_max"]:
                    res["date_max"] = day
    except Exception:
        pass
    if res["tickets"]:
        res["roi"] = res["pnl_sum"] / res["stake_sum"] if res["stake_sum"] > 0 else None
        res["win_rate"] = res["wins"] / res["tickets"]
        res["pnl_sum"] = round(res["pnl_sum"], 4)
        res["stake_sum"] = round(res["stake_sum"], 4)
        if res["roi"] is not None:
            res["roi"] = round(res["roi"], 4)
        res["win_rate"] = round(res["win_rate"], 4)
    return res


def scan_loss_autopsy() -> dict:
    p = LOSS_POSTMORTEMS / "postmortem_latest.md"
    out = {"path": str(p.relative_to(REPO)) if p.exists() else "", "present": p.exists(),
           "kalshi_tickets": None, "root_causes": {}, "raw_coverage": []}
    if not p.exists():
        return out
    text = read_text(p, max_bytes=8000)
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("- Kalshi:"):
            out["raw_coverage"].append(s[:200])
        m = re.match(r"^\|\s*(projection_error|injury|blowout_benching|ref_goalie_pace|"
                     r"model_market_disagreement|variance)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|", s)
        if m:
            out["root_causes"][m.group(1)] = {
                "kalshi": int(m.group(2)), "dabble": int(m.group(3)),
            }
    return out


# --------------------------------------------------------------------------- #
# Families ledger (dreamer ledger, fallback to master-audit seed)
# --------------------------------------------------------------------------- #
def load_families() -> dict:
    """Return {family: record}. Prefers the dreamer ledger; falls back to the master-audit seed."""
    path = LEDGER if LEDGER.exists() else PRIOR_FAMILIES
    fams: dict[str, dict] = {}
    if not path.exists():
        return fams
    try:
        with open(path, "r", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                fam = rec.get("family")
                if not fam:
                    continue
                if fam in fams:
                    prev = fams[fam]
                    # field-wise keep the stronger / fuller record
                    for k in ("versions_tested", "dead_end", "untested",
                              "claimed_positive_needs_redteam", "dead_end_rate"):
                        v = rec.get(k)
                        pv = prev.get(k)
                        if isinstance(v, (int, float)) and (not isinstance(pv, (int, float)) or v > pv):
                            prev[k] = v
                    for k in ("best_forward_oos_tstat", "best_forward_oos_ev"):
                        v = rec.get(k)
                        pv = prev.get(k)
                        if isinstance(v, (int, float)) and (pv is None or v > pv):
                            prev[k] = v
                            if rec.get("best_variant"):
                                prev["best_variant"] = rec.get("best_variant")
                    if rec.get("verdict") and not prev.get("verdict"):
                        prev["verdict"] = rec["verdict"]
                else:
                    fams[fam] = dict(rec)
    except Exception:
        pass
    return fams


def agent37_cost_summary(max_files: int = 40) -> dict:
    total = 0.0
    batches = 0
    if not AGENT37_RUNS.exists():
        return {"dollars": 0.0, "batches": 0}
    files = sorted(AGENT37_RUNS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:max_files]
    for p in files:
        try:
            if p.stat().st_size > 2_000_000:
                continue
            d = json.load(open(p, errors="replace"))
        except Exception:
            continue
        if isinstance(d, dict):
            batch = d.get("batch") if isinstance(d.get("batch"), dict) else {}
            v = batch.get("estimated_batch_cost_usd", d.get("estimated_batch_cost_usd"))
            if isinstance(v, (int, float)):
                total += float(v)
                batches += 1
    return {"dollars": round(total, 4), "batches": batches}
