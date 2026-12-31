#!/usr/bin/env python3
"""Incentive scorecard v1: an extension of research/org/compute_scorecard.py.

Reads research/org/performance_scorecard.json plus repo artifacts and writes
research/org/incentive_scorecard.json. Never writes performance_scorecard.json or
compute_scorecard.py, never opens a database. Missing data is null with a TODO note.

Design: research/org/INCENTIVES.md. Weights: research/org/incentive_weights.json.

Usage: python3 research/org/incentive_scorecard.py [--days 7] [--week-ending YYYY-MM-DD]
"""
import argparse
import csv
import datetime as dt
import glob
import json
import math
import os
import re
from collections import Counter, defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
ORG = ROOT / "research" / "org"
PT = ZoneInfo("America/Los_Angeles")
SPORTS = ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB")


def load_json(p):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return None


def read_jsonl(p):
    out = []
    try:
        with open(p) as fh:
            for line in fh:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return out


def fnum(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def prob(x):
    v = fnum(x)
    return v if v is not None and 0.0 < v < 1.0 else None


def cred(n, k):
    return n / (n + k) if n and n > 0 else 0.0


MONTHS = {m: i for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}


def ticker_date(t):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", t or "")
    if not m or m.group(2) not in MONTHS:
        return None
    try:
        return dt.date(2000 + int(m.group(1)), MONTHS[m.group(2)], int(m.group(3)))
    except ValueError:
        return None


def brier(p, y):
    return (p - y) ** 2


def logloss(p, y):
    p = min(max(p, 1e-3), 1 - 1e-3)
    return -(math.log(p) if y else math.log(1 - p))


def calibration_block(legs, k_legs):
    out = {}
    for field in ("p_cal", "model_p"):
        xs = [(prob(l.get(field)), prob(l.get("side_ask")), 1 if l["outcome"] == "hit" else 0) for l in legs]
        xs = [x for x in xs if x[0] is not None and x[1] is not None]
        n = len(xs)
        if n == 0:
            out[field] = {"n": 0, "status": "TODO", "note": "no graded legs carry both " + field + " and side_ask"}
            continue
        bm = sum(brier(p, y) for p, _, y in xs) / n
        bk = sum(brier(a, y) for _, a, y in xs) / n
        lm = sum(logloss(p, y) for p, _, y in xs) / n
        lk = sum(logloss(a, y) for _, a, y in xs) / n
        base = sum(y for *_, y in xs) / n
        bc = sum(brier(base, y) for *_, y in xs) / n
        z = cred(n, k_legs)
        bss = 1 - bm / bk if bk else None
        lss = 1 - lm / lk if lk else None
        out[field] = {
            "n": n,
            "brier_model": round(bm, 5), "brier_market_ask": round(bk, 5),
            "brier_skill_vs_market": round(bss, 4) if bss is not None else None,
            "brier_skill_vs_base_rate": round(1 - bm / bc, 4) if bc else None,
            "logloss_model": round(lm, 5), "logloss_market_ask": round(lk, 5),
            "log_skill_vs_market": round(lss, 4) if lss is not None else None,
            "shrunk_skill_vs_market": round(z * (bss + lss) / 2, 4) if bss is not None and lss is not None else None,
            "mean_pred": round(sum(p for p, _, _ in xs) / n, 4),
            "hit_rate": round(base, 4),
            "credibility": round(z, 3),
        }
    return out


def floor_block(legs, floor=0.85):
    res = {}
    for field in ("p_cal", "model_p"):
        xs = [(prob(l.get(field)), 1 if l["outcome"] == "hit" else 0) for l in legs]
        xs = [x for x in xs if x[0] is not None]
        if not xs:
            res[field] = {"status": "TODO"}
            continue
        hi = [y for p, y in xs if p >= floor]
        n_hi = len(hi)
        acc = sum(hi) / n_hi if n_hi else None
        cov = n_hi / len(xs)
        acc_shr = (sum(hi) + 50 * floor) / (n_hi + 50)
        res[field] = {
            "legs_with_prob": len(xs), "legs_at_floor": n_hi,
            "accuracy_at_floor": round(acc, 4) if acc is not None else None,
            "accuracy_at_floor_shrunk": round(acc_shr, 4),
            "coverage_at_floor": round(cov, 4),
            "coverage_weighted_quality": round(cov * max(0.0, acc_shr - floor) / (1 - floor), 4),
        }
    return res


def graded_legs():
    rows = read_jsonl(ROOT / "research/ops/redteam/leg_grades_latest.jsonl")
    uniq = {}
    for r in rows:
        for l in r.get("legs") or []:
            if l.get("outcome") in ("hit", "miss"):
                uniq[(l.get("market_ticker"), l.get("side"))] = l
    return list(uniq.values())


def org_leg_outcomes(start, end, k_legs):
    legs = graded_legs()
    if not legs:
        return {"status": "TODO", "note": "research/ops/redteam/leg_grades_latest.jsonl missing"}
    dated = [(ticker_date(l.get("market_ticker")), l) for l in legs]
    in_win = [l for d, l in dated if d is not None and start <= d <= end]
    return {
        "source": "research/ops/redteam/leg_grades_latest.jsonl (unique market_ticker+side, hit/miss only)",
        "unique_graded_legs_all_time": len(legs),
        "unique_graded_legs_in_window": len(in_win),
        "undated_legs": sum(1 for d, _ in dated if d is None),
        "window_basis": "event date parsed from the Kalshi ticker",
        "calibration_window": calibration_block(in_win, k_legs),
        "calibration_all_time": calibration_block(legs, k_legs),
        "floor_85_window": floor_block(in_win),
        "floor_85_all_time": floor_block(legs),
        "market_baseline_note": "side_ask at placement is the market baseline; per-leg closing-line probabilities are not joined yet (TODO).",
    }


def org_pnl(start, end):
    rows = read_jsonl(ROOT / "data/real_kalshi_combos.jsonl")
    if not rows:
        return {"status": "TODO", "note": "data/real_kalshi_combos.jsonl missing"}
    last = {}
    for r in rows:
        if r.get("event") == "settlement" and r.get("ticker"):
            last[r["ticker"]] = r
    by_day = defaultdict(lambda: {"tickets": 0, "pnl_usd": 0.0, "stake_usd": 0.0})
    undated = {"tickets": 0, "pnl_usd": 0.0}
    for r in last.values():
        p = r.get("realized_pnl") if r.get("realized_result") == "cash_out" and r.get("realized_pnl") is not None else r.get("pnl")
        p = fnum(p)
        try:
            d = dt.date.fromisoformat(str(r.get("slate_date"))) if r.get("slate_date") else None
        except ValueError:
            d = None
        if d is None:
            undated["tickets"] += 1
            undated["pnl_usd"] += p or 0.0
            continue
        b = by_day[d]
        b["tickets"] += 1
        b["pnl_usd"] += p or 0.0
        b["stake_usd"] += fnum(r.get("stake")) or 0.0

    def agg(ds):
        bs = [by_day[d] for d in ds]
        return {"tickets": sum(b["tickets"] for b in bs), "pnl_usd": round(sum(b["pnl_usd"] for b in bs), 2),
                "stake_usd": round(sum(b["stake_usd"] for b in bs), 2)}
    win = [d for d in by_day if start <= d <= end]
    prev = [d for d in by_day if start - dt.timedelta(days=7) <= d < start]
    return {
        "source": "data/real_kalshi_combos.jsonl, latest settlement row per ticker; cash-out realized_pnl when realized_result=cash_out",
        "window": agg(win),
        "prior_week": agg(prev),
        "by_slate_date": {str(d): {"tickets": by_day[d]["tickets"], "pnl_usd": round(by_day[d]["pnl_usd"], 2)}
                          for d in sorted(win + prev)},
        "undated_settlements_excluded": {"tickets": undated["tickets"], "pnl_usd": round(undated["pnl_usd"], 2)},
        "attribution_to_bots": {"status": "TODO", "note": "settlements carry no bot owner; per-bot pnl_contribution_usd stays null"},
    }


def org_pool():
    latest = load_json(ROOT / "data/prewarm_pool/latest_pool.json")
    if not latest:
        return {"status": "TODO", "note": "data/prewarm_pool/latest_pool.json missing"}
    legs = latest.get("legs") or []
    files = sorted(glob.glob(str(ROOT / "data/prewarm_pool/pool_*.json")))
    first = load_json(files[0]) if files else None
    return {
        "source": "data/prewarm_pool/*.json",
        "latest_generated_pt": latest.get("generated_pt"),
        "pool_legs_latest": latest.get("pool_legs"),
        "pool_legs_rank_p_ge_85": sum(1 for l in legs if (prob(l.get("rank_p")) or 0) >= 0.85),
        "pool_legs_no_model_p": sum(1 for l in legs if l.get("prob_source") == "NO_MODEL_P"),
        "earliest_snapshot": {"file": Path(files[0]).name, "pool_legs": first.get("pool_legs")} if first else None,
        "snapshots_today": len(files),
        "graded_pool_accuracy": {"status": "TODO", "note": "pool snapshots are not joined to graded outcomes yet; needed for coverage-weighted pool credit"},
    }


def org_skipped():
    p = ROOT / "research/leg_veto/causal_postmortem_legs_2026-12-30.csv"
    if not p.exists():
        return {"status": "TODO", "note": "no skipped-leg post-mortem table found"}
    rows = list(csv.DictReader(open(p)))
    q = Counter(r.get("quadrant") for r in rows)
    dates = sorted({r.get("game_date") for r in rows if r.get("game_date")})
    sh, sm = q.get("skipped_hit", 0), q.get("skipped_miss", 0)
    reasons = Counter(r.get("skip_reason") for r in rows if r.get("quadrant") == "skipped_hit")
    return {
        "source": str(p.relative_to(ROOT)),
        "quadrants": dict(q),
        "date_range": [dates[0], dates[-1]] if dates else None,
        "skipped_winner_share_of_skipped": round(sh / (sh + sm), 4) if sh + sm else None,
        "skipped_hit_by_reason": dict(reasons.most_common(8)),
        "sampling_caveat": "taken_hit equals taken_miss, so this table looks sampled/balanced; quadrant shares are directional only",
        "recovery_attribution": {"status": "TODO", "note": "no record yet of which bot recovered which skipped winner"},
    }


def main_line_scoreboard():
    p = ROOT / "research/main_line_75/SCOREBOARD.md"
    if not p.exists():
        return {"status": "TODO"}
    rows = []
    for line in p.read_text(errors="replace").splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip().replace("*", "") for c in line.strip().strip("|").split("|")]
        if len(cells) >= 6 and cells[0] in SPORTS and (cells[2] == "YES" or cells[2].startswith("Gap")):
            rows.append({"sport": cells[0], "market": cells[1], "reached_75": cells[2] == "YES",
                         "coverage": cells[3], "best_accuracy": cells[4], "n": cells[5]})
    return {"source": str(p.relative_to(ROOT)), "cells": len(rows),
            "cells_at_75_plus": sum(r["reached_75"] for r in rows), "rows": rows,
            "note": "copied from the GB-209 pre-holdout walk-forward scoreboard, not recomputed"}


LANE_REPORTS = {
    "Freebuff": ["research/freebuff_runs/*.md"],
    "Claude Duet/Architect": ["research/claude_architect/reports/*.md"],
    "DAEX": ["research/daex_cloud/outputs/**/*.md"],
    "Agent37": ["research/agent37_fleet/**/*.md"],
}


def report_verdict(head):
    m = re.search(r"verdict\**\s*[:\-\u2014]\s*\**\s*`?([^\n`]{0,90})", head, re.I)
    if not m:
        return None
    v = m.group(1).upper()
    if any(k in v for k in ("NO EDGE", "NO DEPLOYABLE", "NOT EDGE", "NOT AN EDGE")):
        return "NO_EDGE"
    if "INCONCLUSIVE" in v or "TOO SHORT" in v:
        return "INCONCLUSIVE"
    if "KILL" in v:
        return "KILL"
    if "DEPLOYABLE FIX" in v:
        return "DEPLOYABLE_FIX"
    if "CANDIDATE" in v:
        return "CANDIDATE"
    if re.search(r"\bEDGE\b", v):
        return "EDGE"
    if "PROMOTE" in v and "NO" not in v:
        return "PROMOTE"
    return "OTHER"


def lane_process(start, end):
    out = {}
    s_ts = dt.datetime.combine(start, dt.time(0), PT).timestamp()
    e_ts = dt.datetime.combine(end + dt.timedelta(days=1), dt.time(0), PT).timestamp()
    for lane, pats in LANE_REPORTS.items():
        files = set()
        for pat in pats:
            files.update(glob.glob(str(ROOT / pat), recursive=True))
        use = [f for f in files if s_ts <= os.path.getmtime(f) < e_ts]
        c = Counter()
        for f in use:
            try:
                t = Path(f).read_text(errors="replace")
            except OSError:
                continue
            head = "\n".join(t.splitlines()[:40])
            c["reports"] += 1
            c["verdict_" + (report_verdict(head) or "none")] += 1
            for key, pat in (("prereg", r"pre-?regist"), ("oos", r"walk[- ]forward|out[- ]of[- ]sample|\bOOS\b"),
                             ("proper", r"brier|log[- ]loss|log score"), ("holdout", r"holdout"),
                             ("mt", r"multiple[- ]testing|benjamini|holm|bonferroni|\bBH\b|FDR")):
                if re.search(pat, t, re.I):
                    c[key] += 1
        n = c["reports"]
        rate = lambda k: round(c[k] / n, 3) if n else None
        verdicts = {k[8:]: v for k, v in c.items() if k.startswith("verdict_")}
        stated = sum(v for k, v in verdicts.items() if k != "none")
        claims = sum(verdicts.get(k, 0) for k in ("EDGE", "DEPLOYABLE_FIX", "CANDIDATE", "PROMOTE"))
        out[lane] = {
            "reports_in_window": n, "reports_all_time": len(files), "verdicts": verdicts,
            "verdict_stated_rate": round(stated / n, 3) if n else None,
            "positive_claim_rate_among_stated": round(claims / stated, 3) if stated else None,
            "preregistration_mention_rate": rate("prereg"),
            "oos_mention_rate": rate("oos"),
            "proper_score_mention_rate": rate("proper"),
            "holdout_mention_rate": rate("holdout"),
            "multiple_testing_mention_rate": rate("mt"),
            "note": "keyword mentions are process proxies, not proof of compliance; window by file mtime",
        }
    keys = ("preregistration_mention_rate", "oos_mention_rate", "proper_score_mention_rate", "multiple_testing_mention_rate")
    med = {}
    for k in keys:
        vals = sorted(v[k] for v in out.values() if v[k] is not None)
        med[k] = vals[len(vals) // 2] if vals else None
    for lane, v in out.items():
        diffs = [v[k] - med[k] for k in keys if v[k] is not None and med[k] is not None]
        if diffs and v["reports_in_window"]:
            z = cred(v["reports_in_window"], 50)
            # scale: a 0.25 gap from the lane median maps to the full +/-1 range
            v["relative_process_score"] = round(max(-1.0, min(1.0, z * (sum(diffs) / len(diffs)) / 0.25)), 4)
        else:
            v["relative_process_score"] = None
    return out


def review_records():
    out = []
    rd = ROOT / "research/review"
    for p in sorted(rd.glob("REVIEW_*.md")) if rd.exists() else []:
        t = p.read_text(errors="replace")
        m = re.search(r"## Verdict:\s*\**\s*(PASS WITH FIXES|PASS|FAIL)", t)
        reviewed = re.search(r"Reviewed:\s*(.*)", t)
        folders = sorted(set(re.findall(r"`?(research/[A-Za-z0-9_]+)/", t[:4000])))
        out.append({"file": str(p.relative_to(ROOT)), "verdict": m.group(1) if m else "UNKNOWN",
                    "reviewed": reviewed.group(1).strip()[:160] if reviewed else None, "folders": folders})
    return out


def redteam_records():
    p = ROOT / "research/ops/nightly_fix_queue.md"
    items = []
    if not p.exists():
        return items
    for block in re.split(r"\n## ", p.read_text(errors="replace"))[1:]:
        def field(name):
            m = re.search(r"^- " + re.escape(name) + r":\s*(.*)$", block, re.M)
            return m.group(1).strip() if m else ""
        fid = field("ID")
        if fid.startswith("RT-"):
            st = field("fix status").lower()
            items.append({"id": fid, "owner": field("owner"), "status": field("fix status")[:40],
                          "confirmed": st.startswith("fixed"), "verified": st.startswith("fixed-verified")})
    return items


def score_bots(base, W, lanes, reviews, rt):
    K = W["shrinkage_k"]
    bots = base.get("bots", {})
    bot_lane = {b: l for l, b in W["lane_owner_bot"].items()}
    folder_bot = W.get("review_folder_owner", {})
    rev_bot = defaultdict(list)
    for rv in reviews:
        for f in rv["folders"]:
            if f in folder_bot:
                rev_bot[folder_bot[f]].append(rv["verdict"])
                break
    rt_owner = Counter()
    for it in rt:
        if it["confirmed"]:
            for b in bots:
                if b.lower() in it["owner"].lower():
                    rt_owner[b] += 1
    confirmed_rt = sum(1 for it in rt if it["confirmed"])
    rt_open_owner = Counter()
    for it in rt:
        if not it["confirmed"]:
            for b in bots:
                if b.lower() in it["owner"].lower():
                    rt_open_owner[b] += 1
    res = {}
    for b, v in bots.items():
        comp, todo = {}, []
        for key in ("oos_accuracy_lift", "calibration_skill", "skipped_winner_recovery",
                    "pool_legs_coverage_weighted", "pnl_usd"):
            comp[key] = None
            todo.append(key)
        rvs = rev_bot.get(b, [])
        if rvs:
            passes = sum(1 for x in rvs if x in ("PASS", "PASS WITH FIXES"))
            comp["review_pass"] = round(2 * ((passes + K["reviews"] * 0.5) / (len(rvs) + K["reviews"])) - 1, 4)
        else:
            comp["review_pass"] = None
            todo.append("review_pass")
        fs, fo = v.get("fixes_shipped", 0) or 0, v.get("fixes_open", 0) or 0
        comp["fixes_verified"] = round(cred(fs + fo, K["fixes"]) * ((fs - fo) / (fs + fo)), 4) if fs + fo else 0.0
        lane = bot_lane.get(b)
        # Process hygiene RELATIVE to the other lanes (median), shrunk by report count.
        # Keyword rates are high everywhere, so absolute rates would pay every lane for boilerplate.
        comp["research_process"] = None
        if lane and lanes.get(lane, {}).get("reports_in_window"):
            comp["research_process"] = lanes[lane].get("relative_process_score")
        comp["honesty"] = 0.0  # neutral until claim-vs-outcome audits are logged (TODO)
        comp["redteam_bounty"] = round(min(1.0, confirmed_rt / 3), 4) if b == "Pessimist" else None
        penalties, notes = 0.0, []
        if rt_owner.get(b):
            # Owning a hole the red team found costs a little; fixing it promptly earns fixes_verified.
            # A hole still open after the fix deadline costs more. False-positive CLAIMS are penalized separately.
            penalties -= W["penalties"]["redteam_confirmed_finding_on_owner"] * rt_owner[b]
            notes.append(str(rt_owner[b]) + " confirmed red-team finding(s) owned")
        if rt_open_owner.get(b):
            penalties -= W["penalties"]["redteam_finding_still_open"] * rt_open_owner[b]
            notes.append(str(rt_open_owner[b]) + " red-team finding(s) still open")
        fails = sum(1 for x in rvs if x == "FAIL")
        if fails:
            penalties -= W["penalties"]["review_fail"] * fails
            notes.append(str(fails) + " review FAIL")
        num = den = 0.0
        measured = 0
        for k, w in W["component_weights"].items():
            val = comp.get(k)
            if val is None:
                continue
            num += w * val
            den += w
            if k != "honesty" and val != 0.0:
                measured += 1
        raw = num / den if den else 0.0
        evidence = min(1.0, measured / W["evidence_full_components"])
        res[b] = {
            "department": v.get("department"), "old_score": v.get("score"),
            "components": comp, "penalties": round(penalties, 4), "penalty_notes": notes,
            "measured_components": measured, "evidence_factor": round(evidence, 3),
            "incentive_score": round(100 * (raw * evidence + penalties), 2),
            "todo_components": todo, "commits_not_scored": v.get("commits"),
        }
    return res


def allocate(values, W):
    """Share = floor/n + (1-floor) * merit, merit proportional to positive score; capped."""
    A = W["allocation"]
    names = list(values)
    n = len(names)
    pos = {b: max(0.0, values[b] or 0.0) for b in names}
    tot = sum(pos.values())
    if tot <= 0:
        return {b: round(1.0 / n, 4) for b in names}
    shares = {b: A["floor_share"] / n + (1 - A["floor_share"]) * pos[b] / tot for b in names}
    cap = A["cap_share"]
    for _ in range(20):
        over = {b: s - cap for b, s in shares.items() if s > cap + 1e-12}
        if not over:
            break
        excess = sum(over.values())
        for b in over:
            shares[b] = cap
        under = [b for b in shares if shares[b] < cap - 1e-12]
        tu = sum(shares[b] for b in under)
        if not under or tu <= 0:
            break
        for b in under:
            shares[b] += excess * shares[b] / tu
    return {b: round(s, 4) for b, s in shares.items()}


def awards(scores, W):
    T = W["thresholds"]
    ranked = sorted(scores.items(), key=lambda kv: -kv[1]["incentive_score"])
    outcome_keys = ("oos_accuracy_lift", "calibration_skill", "skipped_winner_recovery", "pool_legs_coverage_weighted", "pnl_usd")
    def outcome_measured(v):
        return sum(1 for k in outcome_keys if v["components"].get(k) is not None)
    elig = [b for b, v in ranked if v["incentive_score"] >= T["eotw_min_score"]
            and outcome_measured(v) >= T["eotw_min_outcome_components"] and v["penalties"] == 0]
    return {
        "employee_of_the_week": elig[0] if elig else "none: no bot yet has attributed outcome evidence (OOS lift, calibration, pool legs, skipped-winner recovery or P&L)",
        "compute_priority": [b for b, v in ranked if v["incentive_score"] > 0][:3],
        "promotion_candidates": {"status": "TODO", "note": "needs 3 consecutive weekly incentive scores; history starts this week"},
        # Process-proxy shortfalls alone do not trigger a plan; penalties (FAIL review, open red-team hole) do.
        "improvement_plans": sorted(b for b, v in scores.items() if any("FAIL" in n or "still open" in n for n in v["penalty_notes"])),
        "penalty_watch": sorted(b for b, v in scores.items() if v["penalties"] < 0 and not any("FAIL" in n or "still open" in n for n in v["penalty_notes"])),
        "process_watch": sorted(b for b, v in scores.items() if v["incentive_score"] < 0 and v["penalties"] == 0),
    }


def telemetry_attribution(start, end):
    """Read the deduplicated telemetry export. Flat files only; never opens a database."""
    path = ROOT / "research/telemetry/credited_results.jsonl"
    if not path.exists():
        return {"status": "missing", "path": str(path.relative_to(ROOT)), "by_agent": {},
                "note": "Run python3 -m research.telemetry.pipeline to create the export."}
    out = defaultdict(lambda: {
        "taken_legs": 0, "skipped_legs": 0, "graded_legs": 0, "hits": 0,
        "settled_tickets": 0, "pnl_usd": 0.0, "reviews": Counter(),
        "explicit_records": 0, "inferred_records": 0, "unattributed_records": 0,
        "eligible_for_credit": 0,
    })
    seen = set()
    own_calibration = defaultdict(list)
    with open(path, errors="replace") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if not isinstance(r, dict):
                continue
            day = str(r.get("date") or "")[:10]
            cid = r.get("credit_id")
            if not day or not (str(start) <= day <= str(end)) or not cid or cid in seen:
                continue
            seen.add(cid)
            agent = r.get("agent") or "unattributed"
            a = out[agent]
            basis = str(r.get("agent_attribution") or "")
            if agent == "unattributed":
                a["unattributed_records"] += 1
            elif basis.startswith("explicit"):
                a["explicit_records"] += 1
            else:
                a["inferred_records"] += 1
            if r.get("eligible_for_credit"):
                a["eligible_for_credit"] += 1
            kind = r.get("result_type")
            if kind == "leg_outcome" and r.get("pregame_status") == "pregame":
                a["taken_legs" if r.get("decision") == "taken" else "skipped_legs"] += 1
                if r.get("result") in ("hit", "miss"):
                    a["graded_legs"] += 1
                    a["hits"] += int(r["result"] == "hit")
                    if r.get("eligible_for_credit") and r.get("probability_kind") == "model":
                        own_calibration[agent].append({
                            "model_p": r.get("model_p"), "p_cal": r.get("p_cal"),
                            "side_ask": r.get("ask"), "outcome": r["result"],
                        })
            elif kind == "ticket" and r.get("result") != "pending":
                a["settled_tickets"] += 1
                a["pnl_usd"] = round(a["pnl_usd"] + (fnum(r.get("pnl_usd")) or 0.0), 4)
            elif kind == "review":
                a["reviews"][str(r.get("reviewer_level")) + ":" + str(r.get("result"))] += 1
    for agent, a in out.items():
        a["reviews"] = dict(a["reviews"])
        a["explicit_pregame_model_calibration"] = (
            calibration_block(own_calibration[agent], len(own_calibration[agent]))
            if own_calibration.get(agent) else None
        )
    return {
        "status": "available",
        "path": str(path.relative_to(ROOT)),
        "window": {"start": str(start), "end": str(end)},
        "records": len(seen),
        "by_agent": dict(sorted(out.items())),
        "note": "Shadow evidence only; v1 incentive scores are unchanged. Inferred attribution is kept separate from explicit credit.",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--week-ending", type=dt.date.fromisoformat, default=None,
                    help="last day of window (default: yesterday, PT)")
    ap.add_argument("--out", default=str(ORG / "incentive_scorecard.json"))
    args = ap.parse_args()
    W = load_json(ORG / "incentive_weights.json")
    base = load_json(ORG / "performance_scorecard.json")
    if base is None:
        raise SystemExit("performance_scorecard.json missing; run compute_scorecard.py first")
    end = args.week_ending or (dt.datetime.now(PT).date() - dt.timedelta(days=1))
    start = end - dt.timedelta(days=args.days - 1)
    lanes = lane_process(start, end)
    reviews = review_records()
    rt = redteam_records()
    bots = score_bots(base, W, lanes, reviews, rt)
    shares = allocate({b: v["incentive_score"] for b, v in bots.items()}, W)
    old_shares = allocate({b: v["old_score"] for b, v in bots.items()}, W)
    for b in bots:
        bots[b]["compute_share"] = shares[b]
        bots[b]["old_compute_share"] = old_shares[b]
    depts = {}
    for b, v in bots.items():
        d = depts.setdefault(v["department"], {"bots": 0, "mean_incentive_score": 0.0,
                                              "old_score": base.get("departments", {}).get(v["department"], {}).get("score")})
        d["bots"] += 1
        d["mean_incentive_score"] += v["incentive_score"]
    for d in depts.values():
        d["mean_incentive_score"] = round(d["mean_incentive_score"] / d["bots"], 2)
    out = {
        "generated_pt": dt.datetime.now(PT).strftime("%Y-%m-%d %H:%M PT"),
        "window": {"start": str(start), "end": str(end), "days": args.days},
        "version": "incentives-v1",
        "base_scorecard_generated_pt": base.get("generated_pt"),
        "org_outcomes": {"legs": org_leg_outcomes(start, end, W["shrinkage_k"]["legs"]), "pnl": org_pnl(start, end),
                         "pool": org_pool(), "skipped_legs": org_skipped(), "main_line_75": main_line_scoreboard()},
        "lanes": lanes, "reviews": reviews, "red_team": rt,
        "telemetry_attribution": telemetry_attribution(start, end),
        "bots": bots, "departments": depts, "awards": awards(bots, W), "weights": W,
        "notes": [
            "Extension module: performance_scorecard.json and compute_scorecard.py are read, never written.",
            "Commits carry zero weight in incentive_score (busywork guard).",
            "Per-bot outcome components without attribution are null (TODO) and excluded; the evidence factor shrinks bots with few measured components.",
            "P&L is in dollars.",
        ],
    }
    Path(args.out).write_text(json.dumps(out, indent=2))
    print("wrote " + str(Path(args.out).relative_to(ROOT)) + "  window " + str(start) + ".." + str(end))
    for b, v in sorted(bots.items(), key=lambda kv: (-kv[1]["incentive_score"], -(kv[1]["old_score"] or 0)))[:12]:
        print(b.ljust(30) + " old " + str(v["old_score"]).rjust(5) + "  incentive " + format(v["incentive_score"], "7.2f")
              + "  share " + format(v["compute_share"], ".3f") + "  measured " + str(v["measured_components"]))
    print("awards:", json.dumps(out["awards"]))


if __name__ == "__main__":
    main()
