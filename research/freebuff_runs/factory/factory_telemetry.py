#!/usr/bin/env python3
"""Factory telemetry collector + FACTORY_TELEMETRY.md generator (read-only).

Reads compact project artifacts only (queue.json, experiment_log.jsonl, status JSONs,
usage JSONs, Agent37 summaries/daemon state, DAEX state, hypothesis_families.jsonl).
Never opens a database. Writes only inside research/freebuff_runs/factory/.

Usage
  python3 factory_telemetry.py
  python3 factory_telemetry.py --json-only
  python3 factory_telemetry.py --agent37-ledger ~/.local/state/agent37_fleet/ledger.json
"""
from __future__ import annotations

import argparse
import datetime as _dt
import glob
import json
import os
import re
import statistics
import subprocess
import sys
from collections import Counter
from pathlib import Path

VERSION = "factory-telemetry/1.0"
FACTORY_DIR = Path(__file__).resolve().parent
DEFAULT_ROOT = FACTORY_DIR.parent  # research/freebuff_runs

PASS_STATUSES = {"keep", "paper_candidate", "forward_paper_candidate_only"}
KILL_STATUSES = {"discard", "not_promoted", "invalid_fee", "killed", "parked"}
DONE_QUEUE_STATUSES = {"completed", "done_opencode", "done"}


def _parse_ts(value):
    if not value or not isinstance(value, str):
        return None
    t = value.strip()
    if t.endswith(" PST") or t.endswith(" PDT"):
        t = t[:-4] + "-08:00"
    elif t.endswith(" UTC"):
        t = t[:-4] + "+00:00"
    if re.search(r"[+-]\d{4}$", t):
        t = t[:-2] + ":" + t[-2:]
    t = t.replace("Z", "+00:00")
    if " " in t[:11]:
        t = t.replace(" ", "T", 1)
    try:
        dt = _dt.datetime.fromisoformat(t)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_dt.timezone.utc)
    return dt.astimezone(_dt.timezone.utc)


def _pct(num, den):
    return round(100.0 * num / den, 2) if den else None


def _median(vals):
    return round(statistics.median(vals), 2) if vals else None


def _mean(vals):
    return round(statistics.mean(vals), 2) if vals else None


def _p90(vals):
    if not vals:
        return None
    s = sorted(vals)
    idx = min(len(s) - 1, int(round(0.9 * (len(s) - 1))))
    return round(s[idx], 2)


def _load_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _load_jsonl(path: Path):
    rows = []
    missing = 0
    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    missing += 1
    except OSError:
        pass
    return rows, missing


def _safe_target(path: Path, root: Path) -> Path:
    """No-overwrite guard: never overwrite a git-tracked report."""
    try:
        rel = path.resolve().relative_to(root.resolve().parent.parent)
        res = subprocess.run(
            ["git", "-C", str(root.resolve().parent.parent), "ls-files", "--error-unmatch", str(rel)],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0:
            stamp = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            return path.with_name("%s_v%s%s" % (path.stem, stamp, path.suffix))
    except Exception:
        pass
    return path


def collect(root: Path, ledger_path: str | None = None) -> dict:
    root = root.resolve()
    snap = {
        "telemetry_version": VERSION,
        "generated_at_pt": _dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
        "root": str(root),
    }

    # ---- queue -------------------------------------------------------------
    qdoc = _load_json(root / "queue" / "queue.json", {}) or {}
    items = qdoc.get("items", []) if isinstance(qdoc, dict) else []
    q_status = Counter(str(it.get("status")) for it in items if isinstance(it, dict))
    cycle_hours = []
    created_days = Counter()
    for it in items:
        if not isinstance(it, dict):
            continue
        c = _parse_ts(it.get("created_at") or it.get("created_pt"))
        if c:
            created_days[c.date().isoformat()] += 1
        if str(it.get("status")) in DONE_QUEUE_STATUSES:
            end = _parse_ts(it.get("completed_pt") or it.get("finished_pt") or it.get("reconciled_pt"))
            if c and end and end >= c:
                cycle_hours.append((end - c).total_seconds() / 3600.0)
    last7 = sorted(created_days.items())[-7:]
    snap["queue"] = {
        "total_items": len(items),
        "status_counts": dict(q_status.most_common()),
        "done_items": sum(q_status[s] for s in DONE_QUEUE_STATUSES),
        "cycle_n": len(cycle_hours),
        "cycle_median_h": _median(cycle_hours),
        "cycle_mean_h": _mean(cycle_hours),
        "cycle_p90_h": _p90(cycle_hours),
        "created_last7_days": dict(last7),
        "updated_pt": qdoc.get("updated_pt") if isinstance(qdoc, dict) else None,
    }

    # ---- run status files (Freebuff / OpenCode) ----------------------------
    lanes = {
        "freebuff": {"states": Counter(), "elapsed": []},
        "opencode": {"states": Counter(), "elapsed": []},
    }
    status_files = sorted(glob.glob(str(root / "logs" / "*.status.json")))
    bad_status = 0
    for p in status_files:
        d = _load_json(Path(p))
        if not isinstance(d, dict):
            bad_status += 1
            continue
        if "attempts" in d or "model" in d:
            lane = "opencode"
        elif "session" in d:
            lane = "freebuff"
        else:
            continue
        lanes[lane]["states"][str(d.get("state"))] += 1
        el = d.get("elapsed_s")
        if isinstance(el, (int, float)) and el > 0:
            lanes[lane]["elapsed"].append(float(el))
    snap["runs"] = {
        "status_files_total": len(status_files),
        "status_files_unreadable": bad_status,
        "freebuff": {
            "runs": sum(lanes["freebuff"]["states"].values()),
            "states": dict(lanes["freebuff"]["states"].most_common()),
            "elapsed_median_s": _median(lanes["freebuff"]["elapsed"]),
            "elapsed_mean_s": _mean(lanes["freebuff"]["elapsed"]),
            "elapsed_n": len(lanes["freebuff"]["elapsed"]),
        },
        "opencode": {
            "runs": sum(lanes["opencode"]["states"].values()),
            "states": dict(lanes["opencode"]["states"].most_common()),
            "elapsed_median_s": _median(lanes["opencode"]["elapsed"]),
            "elapsed_mean_s": _mean(lanes["opencode"]["elapsed"]),
            "elapsed_n": len(lanes["opencode"]["elapsed"]),
        },
    }

    # ---- Agent37 (project-local summaries + daemon state; optional ledger) --
    summary_paths = sorted(glob.glob(str(root.parent / "agent37_fleet" / "runs" / "*" / "summary.json")))
    summary_paths += sorted(glob.glob(str(root / "fbq_agent37_247_work" / "agent37_outputs" / "**" / "summary.json"), recursive=True))
    a37_jobs = 0
    a37_ok = 0
    a37_cost = 0.0
    a37_batches = 0
    for p in summary_paths:
        d = _load_json(Path(p))
        if not isinstance(d, dict):
            continue
        a37_batches += 1
        for j in d.get("jobs", []) or []:
            if not isinstance(j, dict):
                continue
            a37_jobs += 1
            if j.get("exit_code") == 0:
                a37_ok += 1
            try:
                a37_cost += float(j.get("estimated_cost_usd") or 0.0)
            except (TypeError, ValueError):
                pass
    daemon = _load_json(root / "fbq_agent37_247_work" / "daemon_state" / "daemon_state.json", {}) or {}
    agent37 = {
        "local_summaries": {
            "batches": a37_batches,
            "jobs": a37_jobs,
            "jobs_ok": a37_ok,
            "success_rate_pct": _pct(a37_ok, a37_jobs),
            "estimated_cost_usd": round(a37_cost, 4),
        },
        "daemon_247": {
            "status": daemon.get("status"),
            "batches_dispatched": daemon.get("batches_dispatched"),
            "batches_completed": daemon.get("batches_completed"),
            "batches_failed": daemon.get("batches_failed"),
            "cycle_estimated_spend_usd": daemon.get("cycle_estimated_spend_usd"),
            "cycle_spend_cap_usd": daemon.get("cycle_spend_cap_usd"),
            "last_balance_usd": daemon.get("last_balance_usd"),
            "updated_at": daemon.get("updated_at"),
        },
    }
    if ledger_path:
        ledger = _load_json(Path(ledger_path), None)
        if isinstance(ledger, dict) and isinstance(ledger.get("batches"), dict):
            batches = ledger["batches"]
            shards_attempted = 0
            reserved = 0.0
            for b in batches.values():
                if not isinstance(b, dict):
                    continue
                try:
                    reserved += float(b.get("reserved_usd") or 0.0)
                except (TypeError, ValueError):
                    pass
                for s in (b.get("shards") or {}).values():
                    if isinstance(s, dict) and s.get("attempted"):
                        shards_attempted += 1
            agent37["ledger"] = {
                "path": str(ledger_path),
                "batches": len(batches),
                "status_counts": dict(Counter(str(b.get("status")) for b in batches.values() if isinstance(b, dict))),
                "shards_attempted": shards_attempted,
                "reserved_usd_sum": round(reserved, 4),
            }
    snap["agent37"] = agent37

    # ---- DAEX --------------------------------------------------------------
    daex = _load_json(root.parent / "daex_cloud" / "daex_247_state.json", {}) or {}
    lanes_d = daex.get("lanes", {}) if isinstance(daex, dict) else {}
    snap["daex"] = {
        "lanes": len(lanes_d) if isinstance(lanes_d, dict) else 0,
        "dispatched_total": sum(int(v.get("dispatched_count") or 0) for v in lanes_d.values() if isinstance(v, dict)) if isinstance(lanes_d, dict) else 0,
        "state_file": str(root.parent / "daex_cloud" / "daex_247_state.json"),
    }

    # ---- usage -------------------------------------------------------------
    oc = _load_json(root / "logs" / "opencode_usage.json", {}) or {}
    oc_db = oc.get("db", {}) if isinstance(oc, dict) else {}
    by_model = oc_db.get("by_model_5h", {}) if isinstance(oc_db, dict) else {}
    paid_models = {}
    free_steps = 0
    free_tokens = 0
    for name, m in (by_model or {}).items():
        if not isinstance(m, dict):
            continue
        cost = float(m.get("cost") or 0.0)
        if cost > 0:
            paid_models[name] = {"cost_usd_5h": round(cost, 4), "steps": m.get("steps"), "tokens": m.get("tokens")}
        else:
            free_steps += int(m.get("steps") or 0)
            free_tokens += int(m.get("tokens") or 0)
    ds = _load_json(root / "logs" / "deepseek_usage.json", {}) or {}
    ds_today = ds.get("spend_today", {}) if isinstance(ds, dict) else {}
    ds_balance = ds.get("balance", {}) if isinstance(ds, dict) else {}
    snap["usage"] = {
        "opencode": {
            "updated_pt": oc.get("updated_pt"),
            "cost_5h_usd": oc_db.get("cost_5h"),
            "cost_7d_usd": oc_db.get("cost_7d"),
            "tokens_5h": oc_db.get("tokens_5h"),
            "tokens_7d": oc_db.get("tokens_7d"),
            "paid_models_5h": paid_models,
            "free_steps_5h": free_steps,
            "free_tokens_5h": free_tokens,
            "active_tier": oc.get("active_tier"),
        },
        "deepseek": {
            "updated_pt": ds.get("updated_pt"),
            "spend_today_usd": ds_today.get("spend_usd") if isinstance(ds_today, dict) else None,
            "daily_cap_usd": ds.get("daily_cap_usd"),
            "balance_usd": ds_balance.get("total_balance_usd") if isinstance(ds_balance, dict) else None,
        },
    }

    # ---- experiment log (evaluation stage) ---------------------------------
    exp_rows, exp_bad = _load_jsonl(root / "experiment_log.jsonl")
    exp_status = Counter(str(r.get("status")) for r in exp_rows if isinstance(r, dict))
    exp_studies = {str(r.get("study_id")) for r in exp_rows if isinstance(r, dict) and r.get("study_id")}
    exp_families = {str(r.get("family")) for r in exp_rows if isinstance(r, dict) and r.get("family")}
    exp_days = Counter()
    ts_values = []
    for r in exp_rows:
        if not isinstance(r, dict):
            continue
        ts = _parse_ts(r.get("ts_pt"))
        if ts:
            exp_days[ts.date().isoformat()] += 1
            ts_values.append(ts)
    exp_total = len(exp_rows)
    pass_n = sum(exp_status[s] for s in PASS_STATUSES)
    kill_n = sum(exp_status[s] for s in KILL_STATUSES)
    crash_n = exp_status.get("crash", 0)
    other_n = exp_total - pass_n - kill_n - crash_n
    snap["evaluation"] = {
        "rows": exp_total,
        "unparseable_lines": exp_bad,
        "study_ids": len(exp_studies),
        "families": len(exp_families),
        "status_counts": dict(exp_status.most_common()),
        "pass_count": pass_n,
        "kill_count": kill_n,
        "crash_count": crash_n,
        "other_count": other_n,
        "pass_rate_pct": _pct(pass_n, exp_total),
        "kill_rate_pct": _pct(kill_n, exp_total),
        "crash_rate_pct": _pct(crash_n, exp_total),
        "last7_days": dict(sorted(exp_days.items())[-7:]),
        "span_start": ts_values and min(ts_values).astimezone().isoformat(),
        "span_end": ts_values and max(ts_values).astimezone().isoformat(),
    }

    # ---- hypothesis families / verified winners ----------------------------
    fam_rows, fam_bad = _load_jsonl(root / "hypothesis_families.jsonl")
    families = [r for r in fam_rows if isinstance(r, dict) and r.get("record_type") == "family"]
    study_recs = [r for r in fam_rows if isinstance(r, dict) and r.get("record_type") == "study"]
    promoted = sum(1 for r in fam_rows if isinstance(r, dict) and r.get("promoted_to_paper_test") is True)
    bh_winners = 0
    for r in study_recs:
        try:
            bh_winners += int(r.get("bh_certified_winners") or 0)
        except (TypeError, ValueError):
            pass
    versions_tested = 0
    for r in families:
        try:
            versions_tested += int(r.get("versions_tested") or 0)
        except (TypeError, ValueError):
            pass
    snap["families"] = {
        "records": len(fam_rows),
        "family_records": len(families),
        "study_records": len(study_recs),
        "versions_tested_sum": versions_tested,
        "promoted_to_paper_test": promoted,
        "bh_certified_winners_sum": bh_winners,
    }

    # ---- tracked cost + cost per verified winner ---------------------------
    tracked_cost = a37_cost + float(oc_db.get("cost_7d") or 0.0) + float(
        (ds_today or {}).get("spend_usd") or 0.0
    ) if isinstance(ds_today, dict) else a37_cost + float(oc_db.get("cost_7d") or 0.0)
    verified_winners = bh_winners + promoted
    snap["cost"] = {
        "tracked_usd": round(tracked_cost, 4),
        "components": {
            "agent37_local_summaries_usd": round(a37_cost, 4),
            "opencode_7d_usd": oc_db.get("cost_7d"),
            "deepseek_today_usd": ds_today.get("spend_usd") if isinstance(ds_today, dict) else None,
        },
        "verified_winners": verified_winners,
        "cost_per_verified_winner_usd": round(tracked_cost / verified_winners, 2) if verified_winners else None,
    }

    # ---- blind harness + preflight demo artifacts ---------------------------
    man = _load_json(root / "factory" / "blind_harness" / "sealed_manifest.json", {}) or {}
    audit = _load_json(root / "factory" / "blind_harness" / "sample_audit_result.json", {}) or {}
    pf = _load_json(root / "factory" / "preflight_sample_result.json", {}) or {}
    snap["blind_harness"] = {
        "sealed_cases": man.get("cases"),
        "manifest_sha256": man.get("sha256"),
        "manifest_locked_at_pt": man.get("locked_at_pt"),
        "sample_verdict": audit.get("verdict"),
        "sample_satisfaction": audit.get("satisfaction"),
        "sample_cases_passed": audit.get("cases_passed"),
        "sample_cases_total": audit.get("cases_total"),
        "sample_elapsed_ms": audit.get("elapsed_ms"),
    }
    snap["preflight_sample"] = {
        "verdict": pf.get("verdict"),
        "elapsed_ms": pf.get("elapsed_ms"),
        "gates": {k: v.get("ok") for k, v in (pf.get("gates") or {}).items()},
    }
    snap["data_gaps"] = [
        "Per-study token/sandbox cost is not attributed in current logs; cost is tracked at program level only.",
        "Preflight gate invocations are not yet logged by Agent37/DAEX/Runpod launchers (sample run only).",
        "DAEX credit usage and Claude Code direct session cost are not in local usage JSONs.",
        "0 verified winners in hypothesis_families.jsonl, so cost-per-verified-winner is undefined (N/A).",
    ]
    return snap


def render_md(snap: dict) -> str:
    q = snap["queue"]
    fb = snap["runs"]["freebuff"]
    oc = snap["runs"]["opencode"]
    a37 = snap["agent37"]
    a37l = a37.get("local_summaries", {})
    a37d = a37.get("daemon_247", {})
    daex = snap["daex"]
    usage = snap["usage"]
    ev = snap["evaluation"]
    fam = snap["families"]
    cost = snap["cost"]
    bh = snap["blind_harness"]
    pf = snap["preflight_sample"]
    L = []
    a = L.append
    a("# Factory Telemetry & Typed Assembly-Line Spec")
    a("")
    a("**Version:** %s  " % snap["telemetry_version"])
    a("**Generated:** %s (read-only aggregation via `factory/factory_telemetry.py`)" % snap["generated_at_pt"])
    a("**Feeds:** Blaine's 8:00 AM PT Morning Brief, Daily Micro-Review, Every-3-Day Team KPI Review")
    a("")
    a("> Path note: the study brief names `research/factory/FACTORY_TELEMETRY.md`; the session hard rule")
    a("> requires all new files inside `research/freebuff_runs/`, so this lives at")
    a("> `research/freebuff_runs/factory/FACTORY_TELEMETRY.md`.")
    a("")
    a("## 1. Why this exists")
    a("")
    a("A factory is measured by **flow**, not by how busy it looks. This file defines the")
    a("stage-by-stage telemetry for the master-betting research assembly line and records the")
    a("current baseline from real project artifacts. It pairs with:")
    a("")
    a("- `factory/factory_spec_schema.json` - typed assembly-line spec (one JSON unit of work per study).")
    a("- `factory/preflight_gates.py` - millisecond deterministic Poka-Yoke gates before every launch.")
    a("- `factory/blind_harness/` - Maya's sealed holdout scenarios and the blind audit runner.")
    a("- `factory/SOFTWARE_FACTORY_BLUEPRINT.md` - full deep-dive and 6-team rollout plan.")
    a("")
    a("## 2. Typed assembly-line spec (`factory-spec/1.0`)")
    a("")
    a("Every study gets one JSON spec validated against `factory_spec_schema.json` before launch.")
    a("Schema: JSON Schema draft 2020-12. Example: `factory/example_spec.json`.")
    a("")
    a("| Field | Type | Required | Purpose / gate |")
    a("|---|---|---|---|")
    a("| `study_id`, `title`, `owner` | string | yes | Identity + single-writer ownership |")
    a("| `team` | enum | yes | alpha_simulation, red_team_audit, execution_rfq, intel_tool_scout, sandbox_evolution, platform_ops |")
    a("| `stage` | enum | yes | intake -> spec -> preflight -> build -> blind_audit -> evaluation -> red_team -> verdict -> morning_brief |")
    a("| `hypothesis.text`, `hypothesis.hash` | string, sha256 | yes | Preflight checks canonical hash + registry dedup |")
    a("| `data.inputs`, `data.max_date` | array, date | yes | Exported files only; max_date <= 2026-12-26 enforced |")
    a("| `split` | object | yes | walk_forward / fixed_holdout / blind_scenario + sealed_holdout flag |")
    a("| `fee_model` | consts | yes | Exact formula + taker 0.07 + maker 0 / 0.0175 / 0.035 |")
    a("| `metrics`, `gates` | object | yes | Primary metric, pass criteria, min_dates/min_legs, edge rule |")
    a("| `outputs` | object | yes | Report, JSON, artifacts that the verifier checks |")
    a("| `compute` | object | yes | Lane (freebuff/opencode/claude/agent37/daex/runpod/local), script, inputs, max_cost_usd |")
    a("| `safety` | consts | yes | protected_dbs_untouched, no_live_bets, no_grok, sealed_holdout_respected |")
    a("| `cost`, `timestamps`, `holdout_lock` | object | optional | Budget, stage stamps, sealed-window metadata |")
    a("")
    a("## 3. Stage definitions and telemetry signals")
    a("")
    a("| # | Stage | Signal (source) | Throughput definition | Cycle time definition | Pass/kill definition | Owner |")
    a("|---|---|---|---|---|---|---|")
    a("| 1 | Intake | `queue/queue.json` | Items created / day | created_pt -> launched_pt | queued -> launched vs retired/held | Sora |")
    a("| 2 | Spec + Preflight | spec JSON + `preflight_gates.py` | Specs passing gates / launch | gate check elapsed_ms | all 4 gates PASS vs FAIL | Maya + Sam |")
    a("| 3 | Build / Run | `logs/*.status.json` | Runs per lane / day | elapsed_s median / p90 | done / timeout / closed_by_daemon | Devon + Sam |")
    a("| 4 | Blind Audit | sealed scenarios + audit JSON | Cases scored / audit | audit elapsed_ms | weighted satisfaction >= 0.95 | Maya |")
    a("| 5 | Evaluation | `experiment_log.jsonl` | Variants evaluated / day | ts_pt first->last per study | keep/paper_candidate vs discard/not_promoted/invalid_fee | Devon |")
    a("| 6 | Red-Team Verdict | `hypothesis_families.jsonl` | Studies verdicted / week | study date -> promotion | promoted_to_paper_test vs dead_end | Maya |")
    a("| 7 | Morning Brief | this snapshot JSON | Briefs emitted / day | last run -> brief | delivered by 8:00 AM PT | Blaine proxy |")
    a("")
    a("**Cost-per-verified-winner** = tracked program spend / count of certified forward real-ask winners.")
    a("It is reported as N/A until the denominator is non-zero; never divide by self-reported or synthetic-ask claims.")
    a("")
    a("## 4. Current baseline snapshot")
    a("")
    a("### 4.1 Evaluation flow (experiment log)")
    a("")
    a("- Rows evaluated: **%d** across **%d** study ids and **%d** families (%s -> %s)." % (
        ev["rows"], ev["study_ids"], ev["families"], ev["span_start"], ev["span_end"]))
    a("- Verdict mix: keep/paper_candidate **%d** (%.2f%%), kill **%d** (%.2f%%), crash **%d** (%.2f%%), other **%d**." % (
        ev["pass_count"], ev["pass_rate_pct"] or 0.0, ev["kill_count"], ev["kill_rate_pct"] or 0.0,
        ev["crash_count"], ev["crash_rate_pct"] or 0.0, ev["other_count"]))
    a("- Status counts: `%s`." % json.dumps(ev["status_counts"]))
    a("- Last 7 active days (variants evaluated): `%s`." % json.dumps(ev["last7_days"]))
    a("")
    a("### 4.2 Queue flow")
    a("")
    a("- Total queue items: **%d**; done: **%d**; status counts: `%s`." % (
        q["total_items"], q["done_items"], json.dumps(q["status_counts"])))
    a("- Queue cycle time (created -> completed, n=%d): median **%s h**, mean **%s h**, p90 **%s h**." % (
        q["cycle_n"], q["cycle_median_h"], q["cycle_mean_h"], q["cycle_p90_h"]))
    a("- Items created last 7 active days: `%s`." % json.dumps(q["created_last7_days"]))
    a("")
    a("### 4.3 Run lanes (status files)")
    a("")
    a("| Lane | Runs | Median elapsed | Mean elapsed | State mix |")
    a("|---|---|---|---|---|")
    a("| Freebuff | %d | %s s | %s s | `%s` |" % (fb["runs"], fb["elapsed_median_s"], fb["elapsed_mean_s"], json.dumps(fb["states"])))
    a("| OpenCode | %d | %s s | %s s | `%s` |" % (oc["runs"], oc["elapsed_median_s"], oc["elapsed_mean_s"], json.dumps(oc["states"])))
    a("")
    a("### 4.4 Compute lanes")
    a("")
    a("- **Agent37 local summaries:** %d batches, %d jobs, %d ok (%.2f%%), estimated cost $%.4f." % (
        a37l.get("batches", 0), a37l.get("jobs", 0), a37l.get("jobs_ok", 0),
        a37l.get("success_rate_pct") or 0.0, a37l.get("estimated_cost_usd") or 0.0))
    a("- **Agent37 24/7 daemon:** status `%s`, batches dispatched/completed/failed `%s/%s/%s`, cycle spend $%s of $%s cap, last balance $%s." % (
        a37d.get("status"), a37d.get("batches_dispatched"), a37d.get("batches_completed"), a37d.get("batches_failed"),
        a37d.get("cycle_estimated_spend_usd"), a37d.get("cycle_spend_cap_usd"), a37d.get("last_balance_usd")))
    if "ledger" in a37:
        led = a37["ledger"]
        a("- **Agent37 ledger (passed via --agent37-ledger):** %d batches, shards attempted %d, reserved $%.4f, status `%s`." % (
            led["batches"], led["shards_attempted"], led["reserved_usd_sum"], json.dumps(led["status_counts"])))
    else:
        a("- **Agent37 full ledger:** not read by default (outside project root); pass `--agent37-ledger` to include it.")
    a("- **DAEX:** %d cloud lanes, %d tasks dispatched." % (daex["lanes"], daex["dispatched_total"]))
    a("- **OpenCode usage:** 5h $%s / 7d $%s; 5h tokens %s / 7d tokens %s; paid models in 5h: `%s`; free steps in 5h: %s." % (
        usage["opencode"]["cost_5h_usd"], usage["opencode"]["cost_7d_usd"],
        usage["opencode"]["tokens_5h"], usage["opencode"]["tokens_7d"],
        json.dumps(usage["opencode"]["paid_models_5h"]), usage["opencode"]["free_steps_5h"]))
    a("- **DeepSeek/Freebuff balance:** today $%s of $%s cap; balance $%s." % (
        usage["deepseek"]["spend_today_usd"], usage["deepseek"]["daily_cap_usd"], usage["deepseek"]["balance_usd"]))
    a("")
    a("### 4.5 Verified winners and cost-per-verified-winner")
    a("")
    a("- `hypothesis_families.jsonl`: %d records, %d families, %d studies, %d versions tested, **%d promoted_to_paper_test**, **%d BH-certified winners**." % (
        fam["records"], fam["family_records"], fam["study_records"], fam["versions_tested_sum"],
        fam["promoted_to_paper_test"], fam["bh_certified_winners_sum"]))
    a("- Tracked program spend (project artifacts only): **$%.2f** = Agent37 summaries $%.2f + OpenCode 7d $%s + DeepSeek today $%s." % (
        cost["tracked_usd"], cost["components"]["agent37_local_summaries_usd"],
        cost["components"]["opencode_7d_usd"], cost["components"]["deepseek_today_usd"]))
    if cost["cost_per_verified_winner_usd"] is None:
        a("- **Cost per verified winner: N/A** (0 verified winners in the ledger; tracked spend above is the numerator so far).")
    else:
        a("- **Cost per verified winner: $%.2f**." % cost["cost_per_verified_winner_usd"])
    a("")
    a("### 4.6 New capability samples (this rollout)")
    a("")
    a("- Blind harness sealed suite: %s cases, manifest sha256 `%s`, sample audit **%s** with satisfaction **%s** (%s/%s cases, %s ms)." % (
        bh["sealed_cases"], str(bh["manifest_sha256"])[:16], bh["sample_verdict"], bh["sample_satisfaction"],
        bh["sample_cases_passed"], bh["sample_cases_total"], bh["sample_elapsed_ms"]))
    a("- Preflight sample: **%s** in **%s ms**, gates `%s`." % (
        pf["verdict"], pf["elapsed_ms"], json.dumps(pf["gates"])))
    a("")
    a("## 5. Morning Brief telemetry block (paste into 8:00 AM PT brief)")
    a("")
    a("```text")
    a("FACTORY TELEMETRY (%s)" % snap["generated_at_pt"])
    a("- Evaluated variants: %d total; last7=%s" % (ev["rows"], json.dumps(ev["last7_days"])))
    a("- Pass/kill: %.2f%% / %.2f%% (keep=%d, kill=%d, crash=%d)" % (
        ev["pass_rate_pct"] or 0.0, ev["kill_rate_pct"] or 0.0, ev["pass_count"], ev["kill_count"], ev["crash_count"]))
    a("- Queue: %d items, done=%d, cycle median=%s h" % (q["total_items"], q["done_items"], q["cycle_median_h"]))
    a("- Runs: Freebuff=%d (median %s s) | OpenCode=%d (median %s s)" % (
        fb["runs"], fb["elapsed_median_s"], oc["runs"], oc["elapsed_median_s"]))
    a("- Spend tracked: $%.2f | Verified winners: %d | Cost/winner: %s" % (
        cost["tracked_usd"], cost["verified_winners"],
        ("$%.2f" % cost["cost_per_verified_winner_usd"]) if cost["cost_per_verified_winner_usd"] is not None else "N/A"))
    a("- Top action: fix the largest nonzero bottleneck in Section 6.")
    a("```")
    a("")
    a("## 6. Known data gaps (do not hide these in the brief)")
    a("")
    for gap in snap.get("data_gaps", []):
        a("- " + gap)
    a("")
    a("## 7. Next instrumentation steps")
    a("")
    a("1. Wrap every Agent37/DAEX/Runpod launch with `preflight_gates.py --spec <spec.json> --script <job.py>` and log PASS/FAIL rows to a small `factory/preflight_log.jsonl`.")
    a("2. Attach `study_id` to usage/ledger spend so cost-per-variant and cost-per-winner become per-study, not program-level.")
    a("3. Run the sealed blind audit whenever Devon changes factory tooling; record verdicts next to the spec.")
    a("4. Keep sealed scenarios in a separate repo/directory with different OS permissions before production use (current harness enforces manifest hash + subprocess isolation + tamper scan only).")
    a("")
    a("*Read-only collector. Re-run after new evaluations to refresh the snapshot and this file.*")
    a("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Factory telemetry collector")
    ap.add_argument("--root", default=str(DEFAULT_ROOT), help="freebuff_runs root")
    ap.add_argument("--agent37-ledger", default=None, help="optional path to Agent37 ledger.json")
    ap.add_argument("--out-md", default=str(FACTORY_DIR / "FACTORY_TELEMETRY.md"))
    ap.add_argument("--out-json", default=str(FACTORY_DIR / "factory_telemetry_snapshot.json"))
    ap.add_argument("--json-only", action="store_true")
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args(argv)
    snap = collect(Path(args.root), ledger_path=args.agent37_ledger)
    md = render_md(snap)
    written = {}
    if not args.no_write and not args.json_only:
        md_path = _safe_target(Path(args.out_md), Path(args.root))
        md_path.write_text(md, encoding="utf-8")
        written["md"] = str(md_path)
    if not args.no_write:
        js_path = _safe_target(Path(args.out_json), Path(args.root))
        js_path.write_text(json.dumps(snap, indent=2) + "\n", encoding="utf-8")
        written["json"] = str(js_path)
    print(json.dumps({
        "ok": True,
        "written": written,
        "evaluation_rows": snap["evaluation"]["rows"],
        "pass_rate_pct": snap["evaluation"]["pass_rate_pct"],
        "queue_items": snap["queue"]["total_items"],
        "tracked_cost_usd": snap["cost"]["tracked_usd"],
        "verified_winners": snap["cost"]["verified_winners"],
        "cost_per_verified_winner_usd": snap["cost"]["cost_per_verified_winner_usd"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
