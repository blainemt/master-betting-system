#!/usr/bin/env python3
"""ROI-per-Hypothesis-Family Ledger (zero-Grok, read-only).

Tracks every hypothesis family in research/dreamer/hypothesis_families.jsonl:
  - versions tested (multiple-testing count) + studies + compute hours/cost estimate
  - best forward OOS t-stat / EV (with source), dead-end rate
  - whether promoted to a paper test
  - automatic yield flag: DOUBLE_DOWN / WATCH / DEPRIORITIZE / RETIRED

Read-only sources (never SQLite, never data/ writes):
  research/freebuff_runs/experiment_log.jsonl
  research/freebuff_runs/queue/queue.json
  research/freebuff_runs/hypothesis_families.jsonl   (master-audit seed, read-only)
  research/freebuff_runs/*.json                       (recent report metrics)

Usage:
  python3 research/dreamer/hypothesis_roi_ledger.py [--dry-run] [--json]
                                                    [--as-of YYYY-MM-DD] [--days-back 14]
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dreamer_common as C  # noqa: E402

# --------------------------------------------------------------------------- #
# Family taxonomy
# --------------------------------------------------------------------------- #
CANONICAL_FAMILIES = [
    "positive_correlation_stacks",
    "1q_1h_mispricing",
    "goalie_fatigue_alt_totals",
    "matchup_dominant_side",
    "microstructure_rfq_timing",
    "environment_injury_schedule",
    "calibration_probability_models",
    "prop_markets_alt_lines",
    "in_game_live_markets",
    "bankroll_kelly_compounding",
    "game_lines_spread_total",
    "longshot_right_tail",
    "ml_feature_models",
    "other_research",
]

FAMILY_RULES = [
    ("positive_correlation_stacks",
     re.compile(r"corr|parlay|ticket|stack|same[_ -]?game|same[_ -]?player|combo|ladder|copula|anticorrel", re.I)),
    ("1q_1h_mispricing",
     re.compile(r"\b1q\b|\b1h\b|first[_ -]?quarter|first[_ -]?half|period|period_parity|\bf5\b|\b1p\b|partial", re.I)),
    ("goalie_fatigue_alt_totals",
     re.compile(r"goalie|nhl.*(total|fatigue|backup|b2b|workload|rebound)|goalie_role|rebound fatigue", re.I)),
    ("matchup_dominant_side",
     re.compile(r"matchup|dominant[_ -]?side|spread|favou?rite|side_mismatch|blowout|mismatch", re.I)),
    ("microstructure_rfq_timing",
     re.compile(r"rfq|maker|microstructure|quote|spread_cost|ask_minus|fill|slippage|timing|latency|velocity|stale|snipe", re.I)),
    ("environment_injury_schedule",
     re.compile(r"injur|schedule|fatigue|travel|rest|altitude|weather|circadian|bench|coach|usage|scratch", re.I)),
    ("calibration_probability_models",
     re.compile(r"calib|brier|prior|shrink|empirical.?bayes|gbdt|xgboost|lightgbm|catboost|mlp|model|log_loss", re.I)),
    ("prop_markets_alt_lines",
     re.compile(r"prop|alt.?line|player|rebound|assist|points|threes|strikeout|pass.?yd|rush", re.I)),
    ("in_game_live_markets",
     re.compile(r"\blive\b|in.?game|cash.?out|halftime|mid.?game", re.I)),
    ("bankroll_kelly_compounding",
     re.compile(r"kelly|bankroll|compound|sizing|portfolio", re.I)),
    ("game_lines_spread_total",
     re.compile(r"\btotal\b|over.?under|moneyline|spread|game.?line", re.I)),
    ("longshot_right_tail",
     re.compile(r"right.?tail|longshot|ceiling|\btail\b", re.I)),
]

# Master-audit seed family -> canonical dreamer family (read-only mapping)
SEED_MAP = {
    "correlation_parlay_tickets": "positive_correlation_stacks",
    "1q_1h_period_markets": "1q_1h_mispricing",
    "execution_rfq_maker_microstructure": "microstructure_rfq_timing",
    "environment_injury_schedule": "environment_injury_schedule",
    "calibration_probability_models": "calibration_probability_models",
    "prop_markets_alt_lines": "prop_markets_alt_lines",
    "ml_feature_models": "ml_feature_models",
    "in_game_live_markets": "in_game_live_markets",
    "bankroll_kelly_compounding": "bankroll_kelly_compounding",
    "game_lines_spread_total": "game_lines_spread_total",
    "longshot_right_tail": "longshot_right_tail",
    "other_research": "other_research",
}

DEAD_STATUSES = {"discard", "not_promoted", "invalid_fee", "killed", "crash", "parked"}
LIVE_STATUSES = {"keep", "paper_candidate", "forward_paper_candidate_only"}

# Explicit forward/OOS keys only feed best_forward_oos_tstat / best_forward_oos_ev.
FWD_T_KEYS = {"best_forward_oos_tstat", "forward_oos_tstat"}
FWD_EV_KEYS = {"best_forward_oos_ev", "forward_oos_ev"}
# Diagnostic logged keys (NOT certified forward evidence) go to separate fields.
LOGGED_T_KEYS = {"best_t_stat", "forward_t_stat", "oos_tstat", "cluster_tstat", "cluster_t_stat", "t_stat"}
LOGGED_EV_KEYS = {"forward_roi_post_fee", "net_roi_post_fee", "roi_post_fee", "ev_post_fee"}


def classify_family(text: str) -> str:
    text = str(text or "")
    for fam, pat in FAMILY_RULES:
        if pat.search(text):
            return fam
    return "other_research"


def read_jsonl(path: Path) -> list[dict]:
    out = []
    if not path.exists():
        return out
    try:
        with open(path, "r", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except Exception:
                    continue
    except Exception:
        pass
    return out


# --------------------------------------------------------------------------- #
# Evidence extraction
# --------------------------------------------------------------------------- #
def _walk_metrics(obj, depth=0):
    """Yield (key, float_value) for curated metric keys."""
    if depth > 4:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                if kl in FWD_T_KEYS and math.isfinite(v) and -15.0 <= v <= 15.0:
                    yield "fwd_t:" + kl, float(v)
                elif kl in FWD_EV_KEYS and math.isfinite(v) and -1.5 <= v <= 2.0:
                    yield "fwd_ev:" + kl, float(v)
                elif kl in LOGGED_T_KEYS and math.isfinite(v) and -15.0 <= v <= 15.0:
                    yield "log_t:" + kl, float(v)
                elif kl in LOGGED_EV_KEYS and math.isfinite(v) and -1.5 <= v <= 2.0:
                    yield "log_ev:" + kl, float(v)
            elif isinstance(v, (dict, list)):
                yield from _walk_metrics(v, depth + 1)
    elif isinstance(obj, list):
        for v in obj[:60]:
            yield from _walk_metrics(v, depth + 1)


def extract_report_evidence(max_files: int = 200, days_back: float = 21.0) -> list[dict]:
    """Scan recent report JSONs for forward OOS t-stat / EV metrics."""
    now = C.now_pt().timestamp()
    cutoff = now - days_back * 86400.0
    files = sorted(glob.glob(str(C.FREEBUFF_RUNS / "*.json")), key=lambda p: Path(p).stat().st_mtime, reverse=True)
    found = []
    seen = 0
    for fp in files:
        p = Path(fp)
        if C._is_skipped_name(p.name) or p.name.lower() in ("experiment_log.json",):
            continue
        try:
            st = p.stat()
        except OSError:
            continue
        if st.st_mtime < cutoff or st.st_size == 0 or st.st_size > 4_000_000:
            continue
        seen += 1
        if seen > max_files:
            break
        try:
            d = json.load(open(p, "r", errors="replace"))
        except Exception:
            continue
        fam = classify_family(p.stem)
        vals = {"fwd_t": None, "fwd_ev": None, "log_t": None, "log_ev": None}
        keys = {k: None for k in vals}
        for key, val in _walk_metrics(d):
            kind, _, kname = key.partition(":")
            if kind in vals and (vals[kind] is None or val > vals[kind]):
                vals[kind], keys[kind] = val, kname
        if any(v is not None for v in vals.values()):
            found.append({
                "family": fam,
                "fwd_tstat": vals["fwd_t"], "fwd_ev": vals["fwd_ev"],
                "logged_tstat": vals["log_t"], "logged_ev": vals["log_ev"],
                "t_key": keys["fwd_t"] or keys["log_t"],
                "ev_key": keys["fwd_ev"] or keys["log_ev"],
                "source": str(p.relative_to(C.REPO)),
            })
    return found


def _ts_hours(span_list: list[tuple[str, str]]) -> float:
    total = 0.0
    for a, b in span_list:
        try:
            ta = datetime.fromisoformat(a.replace("Z", "+00:00"))
            tb = datetime.fromisoformat(b.replace("Z", "+00:00"))
            dt = abs((tb - ta).total_seconds()) / 3600.0
            total += min(dt, 24.0)  # cap a single study's span at 24h
        except Exception:
            continue
    return round(total, 2)


def _yield_flag(rec: dict) -> tuple[str, bool, str]:
    t = rec.get("best_forward_oos_tstat")
    ev = rec.get("best_forward_oos_ev")
    dr = rec.get("dead_end_rate")
    drv = float(dr) if isinstance(dr, (int, float)) else 0.0
    v = int(rec.get("versions_tested") or 0)
    promoted = bool(rec.get("promoted_to_paper_test"))
    certified = (t is not None and t >= 3.0 and ev is not None and ev > 0)
    if promoted and certified:
        return "HIGH_YIELD_DOUBLE_DOWN", False, "promoted + forward t>=3.0 with positive real-fee EV"
    if t is not None and t >= 2.5 and ev is not None and ev > 0 and drv < 0.75:
        return "DOUBLE_DOWN", False, "strong forward signal (t>=2.5, EV>0) with manageable dead-end rate"
    if (drv >= 0.85 and v >= 50 and not promoted and not certified
            and (t is None or t < 2.0)):
        return "RETIRED_DEAD_END", True, "dead_end_rate>=0.85 over >=50 tests and no certified edge (fwd t<2.0); retire"
    if (t is not None and t >= 1.5) or (ev is not None and ev > 0 and drv < 0.80):
        return "WATCH", False, "some forward signal; needs real-ask replication + red-team before more compute"
    if drv >= 0.70 and (t is None or t < 1.5) and v >= 20:
        return "DEPRIORITIZE_NOTHING_BURGER", False, "nothing-burger: high dead-end rate, no forward edge"
    return "WATCH", False, "too little data for a verdict"


def _yield_score(rec: dict) -> float:
    t = rec.get("best_forward_oos_tstat")
    ev = rec.get("best_forward_oos_ev")
    dr = rec.get("dead_end_rate")
    tn = max(-3.0, min(5.0, float(t))) / 5.0 if isinstance(t, (int, float)) else -0.10
    en = max(-0.2, min(0.2, float(ev))) / 0.2 if isinstance(ev, (int, float)) else -0.05
    dn = (1.0 - float(dr)) if isinstance(dr, (int, float)) else 0.25
    score = 0.40 * tn + 0.35 * en + 0.25 * dn
    if rec.get("retired"):
        score -= 0.50
    if rec.get("promoted_to_paper_test"):
        score += 0.15
    return round(score, 4)


# --------------------------------------------------------------------------- #
# Build
# --------------------------------------------------------------------------- #
def build_ledger(as_of: str | None = None, days_back: float = 14.0,
                 dry_run: bool = False) -> dict:
    as_of = as_of or C.pt_date_str()
    stamp = C.pt_stamp()
    prior_rows = read_jsonl(C.PRIOR_FAMILIES)
    existing_rows = read_jsonl(C.LEDGER)
    existing = {r.get("family"): r for r in existing_rows if r.get("family")}

    fams: dict[str, dict] = {}

    def ensure(fam: str) -> dict:
        if fam not in fams:
            fams[fam] = {
                "family": fam,
                "updated_pt": stamp,
                "as_of": as_of,
                "first_seen_pt": existing.get(fam, {}).get("first_seen_pt") or stamp,
                "versions_from_audit": 0,
                "experiment_log_variants": 0,
                "experiment_log_studies": 0,
                "experiment_log_live_rows": 0,
                "dead_rows_log": 0,
                "invalid_fee_rows": 0,
                "paper_candidate_rows": 0,
                "queue_ideas": 0,
                "audit_dead_end": 0,
                "audit_untested": 0,
                "audit_claimed_positive_needs_redteam": 0,
                "best_forward_oos_tstat": None,
                "best_forward_oos_ev": None,
                "best_variant": None,
                "best_evidence_source": None,
                "best_evidence_key": None,
                "best_logged_roi_post_fee": None,
                "best_logged_tstat": None,
                "dead_end_count": 0,
                "dead_end_rate": None,
                "versions_tested": 0,
                "compute_hours_est": 0.0,
                "compute_dollars_est": 0.0,
                "promoted_to_paper_test": False,
                "verdict": "",
                "yield_flag": "WATCH",
                "yield_score": 0.0,
                "retired": False,
                "retire_reason": "",
                "next_action": "",
                "sources": [],
            }
        return fams[fam]

    for fam in CANONICAL_FAMILIES:
        ensure(fam)

    # --- 1. Master-audit seed (read-only) --------------------------------
    for row in prior_rows:
        if row.get("record_type") != "family":
            continue
        raw = str(row.get("family") or "")
        fam = SEED_MAP.get(raw, classify_family(raw))
        r = ensure(fam)
        if "research/freebuff_runs/hypothesis_families.jsonl" not in r["sources"]:
            r["sources"].append("research/freebuff_runs/hypothesis_families.jsonl")
        vt = row.get("versions_tested")
        if isinstance(vt, (int, float)) and vt > r["versions_from_audit"]:
            r["versions_from_audit"] = int(vt)
            for k_src, k_dst in (("dead_end", "audit_dead_end"),
                                 ("untested", "audit_untested"),
                                 ("claimed_positive_needs_redteam", "audit_claimed_positive_needs_redteam")):
                v = row.get(k_src)
                if isinstance(v, (int, float)):
                    r[k_dst] = int(v)
            if row.get("verdict") and not r["verdict"]:
                r["verdict"] = str(row["verdict"])[:220]
        if row.get("promoted_to_paper_test") is True:
            r["promoted_to_paper_test"] = True
        t = row.get("best_forward_oos_tstat")
        ev = row.get("best_forward_oos_ev")
        if isinstance(t, (int, float)) and (r["best_forward_oos_tstat"] is None or t > r["best_forward_oos_tstat"]):
            r["best_forward_oos_tstat"] = float(t)
            r["best_variant"] = row.get("best_variant") or r["best_variant"]
            r["best_evidence_source"] = r["best_evidence_source"] or "research/freebuff_runs/hypothesis_families.jsonl"
            r["best_evidence_key"] = r["best_evidence_key"] or "best_forward_oos_tstat"
        if isinstance(ev, (int, float)) and (r["best_forward_oos_ev"] is None or ev > r["best_forward_oos_ev"]):
            r["best_forward_oos_ev"] = float(ev)
            if row.get("best_variant") and not r["best_forward_oos_tstat"]:
                r["best_variant"] = row.get("best_variant")

    # --- 2. Experiment log (streaming) -----------------------------------
    exp = C.scan_experiment_log(days_back=max(days_back, 14.0), as_of=as_of)
    # re-stream for per-family attribution + spans + best logged ROI
    fam_rows: dict[str, int] = {}
    fam_live: dict[str, int] = {}
    fam_dead: dict[str, int] = {}
    fam_invalid: dict[str, int] = {}
    fam_paper: dict[str, int] = {}
    fam_best_roi: dict[str, float] = {}
    fam_studies: dict[str, set] = {}
    study_spans: dict[str, dict] = {}
    if C.EXPERIMENT_LOG.exists():
        try:
            cutoff = (datetime.strptime(as_of, "%Y-%m-%d")
                      - timedelta(days=max(float(days_back), 14.0))).strftime("%Y-%m-%d")
            with open(C.EXPERIMENT_LOG, "r", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except Exception:
                        continue
                    ts = str(row.get("ts_pt", ""))
                    if ts[:10] and ts[:10] < cutoff:
                        continue
                    fam = classify_family(" ".join(str(row.get(k) or "") for k in ("family", "study_id", "note")))
                    st = str(row.get("status") or "")
                    fam_rows[fam] = fam_rows.get(fam, 0) + 1
                    if st in DEAD_STATUSES:
                        fam_dead[fam] = fam_dead.get(fam, 0) + 1
                    if st in LIVE_STATUSES:
                        fam_live[fam] = fam_live.get(fam, 0) + 1
                    if st == "invalid_fee":
                        fam_invalid[fam] = fam_invalid.get(fam, 0) + 1
                    if st in ("paper_candidate", "forward_paper_candidate_only"):
                        fam_paper[fam] = fam_paper.get(fam, 0) + 1
                    roi = row.get("roi_post_fee")
                    if st in LIVE_STATUSES and isinstance(roi, (int, float)) and math.isfinite(roi):
                        if fam not in fam_best_roi or roi > fam_best_roi[fam]:
                            fam_best_roi[fam] = float(roi)
                    sid = str(row.get("study_id") or "")
                    if sid:
                        fam_studies.setdefault(fam, set()).add(sid)
                        sp = study_spans.setdefault(sid, {"fam": fam, "min": ts, "max": ts})
                        if ts and (not sp["min"] or ts < sp["min"]):
                            sp["min"] = ts
                        if ts and (not sp["max"] or ts > sp["max"]):
                            sp["max"] = ts
        except Exception:
            pass

    for fam, n in fam_rows.items():
        r = ensure(fam)
        r["experiment_log_variants"] = n
        r["experiment_log_studies"] = len(fam_studies.get(fam, ()))
        r["experiment_log_live_rows"] = fam_live.get(fam, 0)
        r["dead_rows_log"] = fam_dead.get(fam, 0)
        r["invalid_fee_rows"] = fam_invalid.get(fam, 0)
        r["paper_candidate_rows"] = fam_paper.get(fam, 0)
        if fam in fam_best_roi:
            r["best_logged_roi_post_fee"] = round(fam_best_roi[fam], 4)
        if fam_paper.get(fam, 0) > 0:
            r["promoted_to_paper_test"] = True
        if "research/freebuff_runs/experiment_log.jsonl" not in r["sources"]:
            r["sources"].append("research/freebuff_runs/experiment_log.jsonl")

    # compute hours from per-study spans
    fam_spans: dict[str, list[tuple[str, str]]] = {}
    for sp in study_spans.values():
        if sp["min"] and sp["max"]:
            fam_spans.setdefault(sp["fam"], []).append((sp["min"], sp["max"]))
    for fam, spans in fam_spans.items():
        fams[fam]["compute_hours_est"] = _ts_hours(spans)

    # --- 3. Queue ideas attribution --------------------------------------
    q = C.load_json(C.QUEUE_JSON, default={}) or {}
    for item in (q.get("items") or []):
        text = " ".join(str(item.get(k) or "") for k in ("title", "domain", "pillar", "family"))
        fam = classify_family(text)
        r = ensure(fam)
        r["queue_ideas"] += 1
        if "research/freebuff_runs/queue/queue.json" not in r["sources"]:
            r["sources"].append("research/freebuff_runs/queue/queue.json")

    # --- 4. Recent report JSON evidence ----------------------------------
    for ev in extract_report_evidence():
        fam = ev["family"]
        r = ensure(fam)
        # Explicit forward/OOS keys only -> best_forward_* (certified-style evidence)
        if ev["fwd_tstat"] is not None and (r["best_forward_oos_tstat"] is None or ev["fwd_tstat"] > r["best_forward_oos_tstat"]):
            r["best_forward_oos_tstat"] = round(ev["fwd_tstat"], 4)
            if not r["best_variant"]:
                r["best_variant"] = Path(ev["source"]).stem
            r["best_evidence_source"] = ev["source"]
            r["best_evidence_key"] = ev["t_key"]
        if ev["fwd_ev"] is not None and (r["best_forward_oos_ev"] is None or ev["fwd_ev"] > r["best_forward_oos_ev"]):
            r["best_forward_oos_ev"] = round(ev["fwd_ev"], 4)
        # Diagnostic-only logged metrics (not certified forward evidence)
        if ev["logged_ev"] is not None:
            cur = r.get("best_logged_roi_post_fee")
            if cur is None or ev["logged_ev"] > cur:
                r["best_logged_roi_post_fee"] = round(ev["logged_ev"], 4)
        if ev["logged_tstat"] is not None:
            cur = r.get("best_logged_tstat")
            if cur is None or ev["logged_tstat"] > cur:
                r["best_logged_tstat"] = round(ev["logged_tstat"], 4)
        if ev["source"] not in r["sources"]:
            r["sources"].append(ev["source"])

    # --- 5. Finalize derived fields & flags ------------------------------
    for fam, r in fams.items():
        audit_n = int(r["versions_from_audit"])
        exp_n = int(r["experiment_log_variants"])
        r["versions_tested"] = audit_n + exp_n
        dead_count = int(r["audit_dead_end"]) + int(r["dead_rows_log"])
        denom = audit_n + exp_n
        r["dead_end_count"] = dead_count
        r["dead_end_rate"] = round(min(1.0, dead_count / denom), 4) if denom > 0 else None
        r["compute_hours_est"] = round(float(r["compute_hours_est"] or 0.0), 2)
        r["compute_dollars_est"] = round(float(r["compute_dollars_est"] or 0.0), 4)
        flag, retired, reason = _yield_flag(r)
        r["yield_flag"] = flag
        r["retired"] = bool(retired or existing.get(fam, {}).get("retired") is True)
        r["retire_reason"] = reason if r["retired"] else ""
        r["yield_score"] = _yield_score(r)
        if r["yield_flag"] == "HIGH_YIELD_DOUBLE_DOWN":
            action = "double down: stage paper test + allocate extra compute; Maya audits leakage/multiplicity first"
        elif r["yield_flag"] == "DOUBLE_DOWN":
            action = "double down: replicate on fresh real-ask dates, then red-team"
        elif r["yield_flag"] == "WATCH":
            action = "watch: keep small; only test cheap variants that add new data"
        elif r["yield_flag"] == "DEPRIORITIZE_NOTHING_BURGER":
            action = "deprioritize: freeze routine variants; compute migrates to contrarian backlog"
        else:
            action = "retire: no new variants; archive family and reallocate compute"
        r["next_action"] = action
        if not r["verdict"]:
            if r["versions_tested"] == 0:
                r["verdict"] = "UNTESTED — no logged variants yet"
            else:
                r["verdict"] = "NO CERTIFIED EDGE (see best evidence fields)"
        r["evidence_note"] = (
            "Best forward t/EV from master-audit seed + recent report JSON scan; "
            "0 certified forward real-fee winners as of " + as_of + "."
        )

    records = sorted(fams.values(), key=lambda r: (-float(r["yield_score"]), -int(r["versions_tested"]), r["family"]))
    summary = {
        "generated_pt": stamp,
        "as_of": as_of,
        "ledger_path": str(C.LEDGER.relative_to(C.REPO)),
        "n_families": len(records),
        "n_retired": sum(1 for r in records if r["retired"]),
        "n_deprioritize": sum(1 for r in records if r["yield_flag"] == "DEPRIORITIZE_NOTHING_BURGER"),
        "n_watch": sum(1 for r in records if r["yield_flag"] == "WATCH"),
        "n_double_down": sum(1 for r in records if r["yield_flag"] in ("DOUBLE_DOWN", "HIGH_YIELD_DOUBLE_DOWN")),
        "n_promoted": sum(1 for r in records if r["promoted_to_paper_test"]),
        "experiment_log_rows": exp.get("rows", 0),
        "experiment_log_studies": exp.get("n_studies", 0),
        "experiment_log_invalid_fee": exp.get("invalid_fee", 0),
        "agent37_cost": C.agent37_cost_summary(),
        "families": [
            {k: r[k] for k in ("family", "versions_tested", "dead_end_rate", "best_forward_oos_tstat",
                               "best_forward_oos_ev", "yield_flag", "retired", "promoted_to_paper_test")}
            for r in records
        ],
    }

    if not dry_run:
        out_path = C.safe_target(C.LEDGER, C.pt_compact())
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w") as f:
            for r in records:
                f.write(json.dumps(r, sort_keys=False) + "\n")
        summary["ledger_path"] = str(out_path.relative_to(C.REPO))
        md_path = C.safe_target(C.DREAMER_DIR / "hypothesis_families_summary.md", C.pt_compact())
        with open(md_path, "w") as f:
            f.write(render_summary_md(summary, records))
        summary["summary_md"] = str(md_path.relative_to(C.REPO))
    return summary


def render_summary_md(summary: dict, records: list[dict]) -> str:
    lines = [
        "# ROI-per-Hypothesis-Family Ledger — Summary",
        "",
        f"Generated: {summary['generated_pt']} | as_of {summary['as_of']} (holdout max_date <= {C.MAX_SLATE_DATE})",
        "Read-only sources: experiment_log.jsonl, queue.json, master-audit seed, recent report JSONs. No SQLite opened.",
        "",
        f"Families: {summary['n_families']} | DOUBLE_DOWN: {summary['n_double_down']} | WATCH: {summary['n_watch']} | "
        f"DEPRIORITIZE: {summary['n_deprioritize']} | RETIRED: {summary['n_retired']} | promoted to paper: {summary['n_promoted']}",
        f"Experiment log rows (14d): {summary['experiment_log_rows']} across {summary['experiment_log_studies']} studies "
        f"(invalid_fee rows: {summary['experiment_log_invalid_fee']}).",
        f"Agent37 tracked spend (recent run summaries): ${summary['agent37_cost']['dollars']} across "
        f"{summary['agent37_cost']['batches']} batches; local CPU cost $0.",
        "",
        "| Family | Versions | Dead-end rate | Best fwd t | Best fwd EV | Flag | Promoted | Action |",
        "|---|---:|---:|---:|---:|---|---|---|",
    ]
    for r in records:
        t = "" if r["best_forward_oos_tstat"] is None else f"{r['best_forward_oos_tstat']:.2f}"
        ev = "" if r["best_forward_oos_ev"] is None else f"{r['best_forward_oos_ev']:+.3f}"
        dr = "" if r["dead_end_rate"] is None else f"{r['dead_end_rate']:.2f}"
        lines.append(
            f"| {r['family']} | {r['versions_tested']} | {dr} | {t} | {ev} | {r['yield_flag']} | "
            f"{'yes' if r['promoted_to_paper_test'] else 'no'} | {r['next_action']} |")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="ROI-per-Hypothesis-Family Ledger")
    ap.add_argument("--dry-run", action="store_true", help="compute and print; write nothing")
    ap.add_argument("--json", action="store_true", help="print JSON summary instead of a table")
    ap.add_argument("--as-of", default=None, help="PT date YYYY-MM-DD (default: today PT)")
    ap.add_argument("--days-back", type=float, default=14.0)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    summary = build_ledger(as_of=args.as_of, days_back=args.days_back, dry_run=args.dry_run)
    if args.json:
        print(json.dumps(summary, indent=2))
        return 0
    if args.quiet:
        return 0
    print(f"[ledger] {summary['n_families']} families | double_down={summary['n_double_down']} "
          f"watch={summary['n_watch']} deprioritize={summary['n_deprioritize']} retired={summary['n_retired']} "
          f"promoted={summary['n_promoted']}")
    for r in summary["families"][:15]:
        t = "" if r["best_forward_oos_tstat"] is None else f"t={r['best_forward_oos_tstat']:.2f}"
        ev = "" if r["best_forward_oos_ev"] is None else f"ev={r['best_forward_oos_ev']:+.3f}"
        dr = "" if r["dead_end_rate"] is None else f"dead={r['dead_end_rate']:.2f}"
        print(f"  {r['family']:<34} v={r['versions_tested']:<5} {dr:<10} {t:<8} {ev:<10} {r['yield_flag']}")
    if args.dry_run:
        print("[ledger] dry-run: nothing written")
    else:
        print(f"[ledger] wrote {summary['ledger_path']}")
        if summary.get("summary_md"):
            print(f"[ledger] wrote {summary['summary_md']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
