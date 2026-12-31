#!/usr/bin/env python3
"""Weekly performance scorecard for the betting company (research/org).

Reads repo artifacts only (git log, multiple-testing ledgers, review verdicts, nightly fix queue)
and writes research/org/performance_scorecard.json. Read-only on everything else. No network, no bets.

Usage: python3 research/org/compute_scorecard.py [--days 7]
"""
import argparse, datetime, json, re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORG = ROOT / "research" / "org"

DEPARTMENTS = {
    "Research": ["Strategy Lab", "Edge Scout", "Ideas", "Thinker", "Web Research Scout", "New Markets Scout",
                 "Freebuff", "Claude Bridge", "Codex Manager", "Optimist"],
    "Modeling": ["Model Researcher", "NBA Specialist", "NFL Specialist", "NHL Specialist", "NCAAB Specialist",
                 "NCAAF Specialist", "MLB Specialist", "Right-Tail & Calibration Lead", "Matchup Engineer",
                 "Correlation Analyst", "Live-Game Model", "Officials & Context", "Injury & Lineup Watcher",
                 "Line Movement Watcher"],
    "Trading/Execution": ["Slate Planner", "Bet Placer", "Pre-Flight Checker", "Kalshi Market Scout",
                          "Live Parlay Sniper", "Live Tracker", "Dabble Board Checker", "Dabble Picks"],
    "Risk": ["Risk & Bankroll", "Pessimist", "Leg Provenance Checker", "Results & Grading", "Loss Autopsy",
             "Forward Tracker", "Blindspots"],
    "Data & Ops": ["Data Guardian", "Backup", "Issues", "Bugs", "Runpod GPU Lead", "Agent37 Fleet Lead",
                   "DAEX Cloud Lead", "Memory Keeper", "Memory Auditor", "Chief of Staff"],
}
BOT_DEPT = {b: d for d, bs in DEPARTMENTS.items() for b in bs}
# Lane keywords in commit subjects -> department (commits share one git author).
LANE_HINTS = [
    (r"\bGB-219|leg_veto|calibrat|model|specialist|kenpom", "Modeling"),
    (r"\bBP-\d+|placer|ladder|fill|dabble|pre-flight|slate", "Trading/Execution"),
    (r"grading|results|cash-?out|red-?team|pessimist|risk|bankroll|provenance", "Risk"),
    (r"backup|drive|mirror|fleet|agent37|runpod|memory|disk|issues|bugs", "Data & Ops"),
    (r"\bGB-221|accel|research|strategy|idea|freebuff", "Research"),
]


def git_commits(days):
    out = subprocess.run(["git", "log", f"--since={days} days ago", "--format=%h%x09%ad%x09%s", "--date=iso"],
                         cwd=ROOT, capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            rows.append({"hash": parts[0], "date": parts[1], "subject": parts[2]})
    return rows


def attribute(text):
    bots = [b for b in BOT_DEPT if b.lower() in text.lower()]
    dept = BOT_DEPT[bots[0]] if bots else None
    if dept is None:
        for pat, d in LANE_HINTS:
            if re.search(pat, text, re.I):
                dept = d
                break
    return bots, dept


def fix_queue():
    p = ROOT / "research/ops/nightly_fix_queue.md"
    items = []
    if not p.exists():
        return items
    txt = p.read_text(errors="replace")
    for block in re.split(r"\n## ", txt)[1:]:
        def field(name):
            m = re.search(rf"^- {re.escape(name)}:\s*(.*)$", block, re.M)
            return m.group(1).strip() if m else ""
        fid = field("ID")
        if fid:
            items.append({"id": fid, "owner": field("owner"), "status": field("fix status")})
    return items


def reviews():
    out = []
    rd = ROOT / "research/review"
    if not rd.exists():
        return out
    for p in sorted(rd.glob("REVIEW_*.md")):
        txt = p.read_text(errors="replace")
        m = re.search(r"## Verdict:\s*\**\s*(PASS WITH FIXES|PASS|FAIL)", txt)
        reviewed = re.search(r"Reviewed:\s*(.*)", txt)
        _, dept = attribute((reviewed.group(1) if reviewed else "") + " " + p.name)
        out.append({"file": str(p.relative_to(ROOT)), "verdict": m.group(1) if m else "UNKNOWN", "department": dept})
    return out


def ledgers(days):
    cutoff = (datetime.datetime.now() - datetime.timedelta(days=days)).strftime("%Y-%m-%d")
    res = {}
    for p in ROOT.glob("research/*/multiple_testing_ledger.jsonl"):
        n = passed = promoted = 0
        for line in p.read_text(errors="replace").splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            ts = str(d.get("recorded_pt") or d.get("recorded") or d.get("ts") or "")
            if ts and ts[:10] < cutoff:
                continue
            n += 1
            if d.get("bh_fdr_05") is True or d.get("fdr_pass") is True:
                passed += 1
            if str(d.get("decision") or d.get("verdict") or "").lower() in ("promote", "promoted", "ship"):
                promoted += 1
        _, dept = attribute(p.parent.name)
        res[str(p.relative_to(ROOT))] = {"department": dept, "entries_in_window": n, "fdr_pass": passed,
                                         "promoted": promoted}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    args = ap.parse_args()

    bots = {b: {"department": d, "commits": 0, "fixes_shipped": 0, "fixes_open": 0,
                "oos_accuracy_lift_pp": None, "legs_added_to_pool": None, "pnl_contribution_usd": None,
                "reviews_passed": 0, "reviews_total": 0} for b, d in BOT_DEPT.items()}
    depts = {d: {"commits": 0, "fixes_shipped": 0, "fixes_open": 0, "ledger_entries": 0, "ledger_fdr_pass": 0,
                 "reviews": {"PASS": 0, "PASS WITH FIXES": 0, "FAIL": 0, "UNKNOWN": 0}} for d in DEPARTMENTS}

    commits = git_commits(args.days)
    unattributed = 0
    for c in commits:
        bs, dept = attribute(c["subject"])
        for b in bs:
            bots[b]["commits"] += 1
        if dept:
            depts[dept]["commits"] += 1
        else:
            unattributed += 1

    for it in fix_queue():
        fixed = it["status"].lower().startswith("fixed")
        bs, dept = attribute(it["owner"])
        for b in bs:
            bots[b]["fixes_shipped" if fixed else "fixes_open"] += 1
        if dept:
            depts[dept]["fixes_shipped" if fixed else "fixes_open"] += 1

    revs = reviews()
    for r in revs:
        if r["department"]:
            depts[r["department"]]["reviews"][r["verdict"]] += 1

    led = ledgers(args.days)
    for v in led.values():
        if v["department"]:
            depts[v["department"]]["ledger_entries"] += v["entries_in_window"]
            depts[v["department"]]["ledger_fdr_pass"] += v["fdr_pass"]

    def score_dept(d):
        rv = d["reviews"]
        total = sum(rv.values())
        pass_rate = (rv["PASS"] + rv["PASS WITH FIXES"]) / total if total else None
        d["review_pass_rate"] = round(pass_rate, 3) if pass_rate is not None else None
        return d["commits"] + 3 * d["fixes_shipped"] + 2 * d["ledger_fdr_pass"] + (5 * pass_rate if pass_rate is not None else 0) - 2 * rv["FAIL"]

    for d in depts.values():
        d["score"] = round(score_dept(d), 2)
    for b in bots.values():
        b["score"] = b["commits"] + 3 * b["fixes_shipped"] - b["fixes_open"]

    ranked_bots = sorted(bots.items(), key=lambda kv: -kv[1]["score"])
    active = [(b, v) for b, v in ranked_bots if v["score"] > 0]
    top = active[0][0] if active else None
    low = [b for b, v in ranked_bots if v["fixes_open"] > v["fixes_shipped"] and v["fixes_open"] > 0]
    failed_depts = [d for d, v in depts.items() if v["reviews"]["FAIL"] > 0]

    out = {
        "generated_pt": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "window_days": args.days,
        "commits_in_window": len(commits),
        "commits_unattributed": unattributed,
        "departments": depts,
        "bots": bots,
        "reviews": revs,
        "ledgers": led,
        "employee_of_the_week": top,
        "compute_priority": [b for b, _ in active[:3]],
        "improvement_plans_needed": sorted(set(low)),
        "departments_with_failed_reviews": failed_depts,
        "notes": [
            "Attribution uses owner/lane names in commit subjects, fix-queue owners, ledger folders and review files; all commits share one git author.",
            "oos_accuracy_lift_pp, legs_added_to_pool and pnl_contribution_usd are null until a lane records them in a machine-readable artifact.",
            "Score = commits + 3*fixes_shipped + 2*ledger_fdr_pass + 5*review_pass_rate - 2*FAIL reviews (departments).",
        ],
    }
    ORG.mkdir(parents=True, exist_ok=True)
    (ORG / "performance_scorecard.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: out[k] for k in ("generated_pt", "commits_in_window", "commits_unattributed",
                                          "employee_of_the_week", "compute_priority",
                                          "departments_with_failed_reviews")}, indent=1))
    for d, v in depts.items():
        print(d, "score", v["score"], "commits", v["commits"], "fixes", v["fixes_shipped"], "reviews", v["reviews"])


if __name__ == "__main__":
    main()
