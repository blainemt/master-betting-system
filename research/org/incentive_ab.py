#!/usr/bin/env python3
"""A/B backtest: old scorecard weights vs incentive v1 weights.

Part 1 (bots): ranks every bot by the current scorecard score (old) and by incentive_score (new),
reports rank moves and compute-share moves, and checks each ranking against the only bot-level
outcome signals on record (manager review verdicts, confirmed red-team findings).

Part 2 (research studies): unit = study_id in research/freebuff_runs/experiment_log.jsonl.
  old  = variants logged (volume) and raw 'keep' count (the throughput-style reward).
  new  = validated survivors: 'keep'/paper candidates with post-fee ROI > 0, p < 0.05, n >= 100,
         shrunk by credibility n_variants/(n_variants+k) and penalized for multiple testing
         (divide by 1 + ln(variants)).
  outcome A = study produced >= 1 validated survivor (in-sample check, partly mechanical).
  outcome B = forward check: a validated survivor from the study is logged again AFTER the study's
         first day with post-fee ROI > 0 (replication on later data).
Reports Spearman correlations and top-decile precision for old vs new.

Read-only on inputs. Writes research/org/incentive_ab_results.json.
Usage: python3 research/org/incentive_ab.py
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORG = ROOT / "research" / "org"
sys.path.insert(0, str(ORG))
import incentive_scorecard as isc  # noqa: E402


def rank(values):
    """Average ranks, 1 = highest value."""
    order = sorted(values, key=lambda k: -values[k])
    ranks = {}
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def pearson(x, y):
    n = len(x)
    if n < 3:
        return None
    mx, my = sum(x) / n, sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sxx == 0 or syy == 0:
        return None
    return sxy / math.sqrt(sxx * syy)


def spearman(a, b):
    keys = list(a)
    ra, rb = rank(a), rank(b)
    return pearson([ra[k] for k in keys], [rb[k] for k in keys])


def fmt(x):
    return "n/a" if x is None else format(x, "+.3f")


def bot_part(lines):
    W = isc.load_json(ORG / "incentive_weights.json")
    base = isc.load_json(ORG / "performance_scorecard.json")
    inc = isc.load_json(ORG / "incentive_scorecard.json")
    bots = inc["bots"]
    old = {b: float(v["old_score"] or 0) for b, v in bots.items()}
    new = {b: float(v["incentive_score"] or 0) for b, v in bots.items()}
    ro, rn = rank(old), rank(new)
    lines.append("PART 1: BOT RANKINGS, old scorecard vs incentive v1 (window " + inc["window"]["start"] + ".." + inc["window"]["end"] + ")")
    lines.append("old score = commits + 3*fixes_shipped - fixes_open (compute_scorecard.py); ties share average rank")
    lines.append("")
    lines.append("bot".ljust(30) + "old".rjust(6) + "rank_old".rjust(9) + "new".rjust(8) + "rank_new".rjust(9) + "move".rjust(7)
                 + "share_old".rjust(10) + "share_new".rjust(10))
    rows = sorted(bots, key=lambda b: (rn[b], ro[b]))
    for b in rows:
        if old[b] == 0 and new[b] == 0:
            continue
        lines.append(b.ljust(30) + format(old[b], ".0f").rjust(6) + format(ro[b], ".1f").rjust(9) + format(new[b], ".2f").rjust(8)
                     + format(rn[b], ".1f").rjust(9) + format(ro[b] - rn[b], "+.1f").rjust(7)
                     + format(bots[b]["old_compute_share"], ".3f").rjust(10) + format(bots[b]["compute_share"], ".3f").rjust(10))
    zero = [b for b in bots if old[b] == 0 and new[b] == 0]
    lines.append("(" + str(len(zero)) + " bots score 0 under both and are omitted)")
    lines.append("")
    top_old = sorted(bots, key=lambda b: (-old[b], b))[:5]
    top_new = sorted(bots, key=lambda b: (-new[b], b))[:5]
    lines.append("top 5 old: " + ", ".join(top_old))
    lines.append("top 5 new: " + ", ".join(top_new))
    lines.append("Spearman(old rank, new rank) over all bots: " + fmt(spearman(old, new)))
    commits = {b: float(v.get("commits") or 0) for b, v in base["bots"].items()}
    lines.append("Spearman(old score, commits): " + fmt(spearman(old, commits)) + "   Spearman(new score, commits): " + fmt(spearman(new, commits)))
    # outcome signals
    reviews = inc["reviews"]
    folder_bot = W.get("review_folder_owner", {})
    outcome = {b: 0.0 for b in bots}
    notes = []
    for rv in reviews:
        for f in rv["folders"]:
            if f in folder_bot:
                b = folder_bot[f]
                outcome[b] += 1.0 if rv["verdict"] in ("PASS", "PASS WITH FIXES") else -1.0
                notes.append(rv["file"] + " -> " + b + " " + rv["verdict"])
                break
    for it in inc["red_team"]:
        if it["confirmed"]:
            for b in bots:
                if b.lower() in it["owner"].lower():
                    outcome[b] -= 1.0
                    notes.append(it["id"] + " confirmed, owner " + b)
    lines.append("")
    lines.append("bot-level outcome signals on record:")
    for n in notes:
        lines.append("  " + n)
    lines.append("Spearman(old score, outcome signal): " + fmt(spearman(old, outcome)))
    lines.append("Spearman(new score, outcome signal): " + fmt(spearman(new, outcome)))
    lines.append("CAVEAT: the new score includes review and red-team penalties, so its correlation with these signals is partly mechanical.")
    lines.append("Per-bot OOS accuracy lift and P&L are not attributed anywhere in the repo, so correlation with those real outcomes is TODO.")
    lines.append("Old Employee of the Week: " + str(base.get("employee_of_the_week")) + " | new: " + str(inc["awards"]["employee_of_the_week"]))
    lines.append("Old compute priority: " + ", ".join(base.get("compute_priority") or []) + " | new: " + ", ".join(inc["awards"]["compute_priority"]))
    return {"top_old": top_old, "top_new": top_new, "spearman_old_new": spearman(old, new),
            "spearman_old_outcome": spearman(old, outcome), "spearman_new_outcome": spearman(new, outcome),
            "spearman_old_commits": spearman(old, commits), "spearman_new_commits": spearman(new, commits)}


def study_part(lines, k=5):
    rows = isc.read_jsonl(ROOT / "research/freebuff_runs/experiment_log.jsonl")
    seen = set()
    st = defaultdict(lambda: {"variants": 0, "keep": 0, "validated": [], "first": None, "days": set()})
    clean = []
    for r in rows:
        key = (r.get("study_id"), r.get("variant_id"), r.get("status"))
        if key in seen or not r.get("study_id"):
            continue
        seen.add(key)
        clean.append(r)
    for r in clean:
        s = st[str(r["study_id"])]
        s["variants"] += 1
        ts = str(r.get("ts_pt") or "")
        day = ts[:10]
        if day:
            s["days"].add(day)
            s["first"] = min(s["first"] or day, day)
        if r.get("status") in ("keep", "paper_candidate", "forward_paper_candidate_only"):
            s["keep"] += 1
            roi, p, n = isc.fnum(r.get("roi_post_fee")), isc.fnum(r.get("p_value")), isc.fnum(r.get("n"))
            if roi is not None and roi > 0 and p is not None and p < 0.05 and n is not None and n >= 100:
                s["validated"].append((day, str(r.get("variant_id"))))
    # forward replication: same study + variant logged on a later day than the study's first day, ROI > 0
    later = defaultdict(list)
    for r in clean:
        later[(str(r["study_id"]), str(r.get("variant_id")))].append((str(r.get("ts_pt") or "")[:10], isc.fnum(r.get("roi_post_fee"))))
    studies = {}
    for sid, s in st.items():
        nv = s["variants"]
        validated = len(s["validated"])
        z = nv / (nv + k)
        mt = 1 + math.log(max(1, nv))
        fwd = 0
        for day, vid in s["validated"]:
            if any(d > s["first"] and roi is not None and roi > 0 for d, roi in later[(sid, vid)]):
                fwd += 1
        studies[sid] = {"variants": nv, "keep": s["keep"], "validated": validated, "forward_replicated": fwd,
                        "first": s["first"], "days": len(s["days"]),
                        "new_score": z * validated / mt}
    ids = list(studies)
    old_vol = {i: float(studies[i]["variants"]) for i in ids}
    old_keep = {i: float(studies[i]["keep"]) for i in ids}
    new = {i: studies[i]["new_score"] for i in ids}
    outA = {i: 1.0 if studies[i]["validated"] > 0 else 0.0 for i in ids}
    multi = [i for i in ids if studies[i]["days"] >= 2]
    outB = {i: 1.0 if studies[i]["forward_replicated"] > 0 else 0.0 for i in multi}
    lines.append("")
    lines.append("PART 2: RESEARCH STUDIES (research/freebuff_runs/experiment_log.jsonl, deduplicated)")
    lines.append("studies: " + str(len(ids)) + " | with >= 1 validated survivor: " + str(int(sum(outA.values())))
                 + " | logged on >= 2 days: " + str(len(multi)) + " | with a forward replication: " + str(int(sum(outB.values()))))
    lines.append("")
    lines.append("Spearman with outcome A (has validated survivor):")
    res = {}
    for name, sc in (("old: variants logged", old_vol), ("old: raw keep count", old_keep), ("new: shrunk, multiplicity-penalized validated", new)):
        c = spearman(sc, outA)
        res["A_" + name] = c
        lines.append("  " + name.ljust(48) + fmt(c))
    lines.append("Spearman with outcome B (forward replication, studies on >= 2 days):")
    for name, sc in (("old: variants logged", old_vol), ("old: raw keep count", old_keep), ("new: shrunk, multiplicity-penalized validated", new)):
        sub_sc = {i: sc[i] for i in multi}
        c = spearman(sub_sc, outB)
        res["B_" + name] = c
        lines.append("  " + name.ljust(48) + fmt(c))
    # top-decile precision
    d = max(1, len(ids) // 10)
    lines.append("")
    lines.append("top-" + str(d) + " studies by each score: share with outcome A / with forward replication")
    for name, sc in (("old: variants logged", old_vol), ("old: raw keep count", old_keep), ("new: shrunk, multiplicity-penalized validated", new)):
        top = sorted(ids, key=lambda i: (-sc[i], i))[:d]
        a = sum(outA[i] for i in top) / d
        b = sum(1 for i in top if studies[i]["forward_replicated"] > 0) / d
        res["top_precision_" + name] = {"outcome_A": a, "forward": b}
        lines.append("  " + name.ljust(48) + format(a, ".2f") + " / " + format(b, ".2f"))
    ro, rn = rank(old_keep), rank(new)
    movers = sorted(ids, key=lambda i: -(ro[i] - rn[i]))
    lines.append("")
    lines.append("largest study rank moves, raw-keep rank -> new rank:")
    lines.append("  up:   " + "; ".join(i + " " + format(ro[i], ".0f") + "->" + format(rn[i], ".0f") for i in movers[:5]))
    lines.append("  down: " + "; ".join(i + " keep=" + str(studies[i]["keep"]) + " validated=" + str(studies[i]["validated"]) + " "
                                       + format(ro[i], ".0f") + "->" + format(rn[i], ".0f") for i in movers[-5:]))
    fwd_ids = [i for i in ids if studies[i]["forward_replicated"] > 0]
    lines.append("  studies with forward replication: " + (", ".join(fwd_ids) if fwd_ids else "none"))
    res["studies"] = studies
    return res


def claim_part(lines, studies):
    """Honesty check: a report whose verdict claims EDGE / DEPLOYABLE FIX / CANDIDATE / PROMOTE,
    linked to a logged study with zero validated survivors, is an unvalidated positive claim."""
    import glob, os, re
    def norm(x):
        return re.sub(r"[^a-z0-9]", "", x.lower())
    reps = []
    for pat in ("research/freebuff_runs/*.md", "research/claude_architect/reports/*.md",
                "research/agent37_fleet/**/*.md", "research/daex_cloud/outputs/**/*.md"):
        reps += glob.glob(str(ROOT / pat), recursive=True)
    bases = {f: norm(os.path.basename(f)) for f in set(reps)}
    linked = claimed = claimed_unvalidated = 0
    examples = []
    by_verdict = defaultdict(int)
    for sid, s in studies.items():
        ns = norm(sid)
        if len(ns) < 5:
            continue
        hits = [f for f, b in bases.items() if ns and ns in b]
        if not hits:
            continue
        linked += 1
        verdicts = set()
        for f in hits:
            try:
                head = "\n".join(Path(f).read_text(errors="replace").splitlines()[:40])
            except OSError:
                continue
            verdicts.add(isc.report_verdict(head))
        pos = verdicts & {"EDGE", "DEPLOYABLE_FIX", "CANDIDATE", "PROMOTE"}
        if pos:
            claimed += 1
            by_verdict["/".join(sorted(pos))] += 1
            if s["validated"] == 0:
                claimed_unvalidated += 1
                examples.append(sid + " (" + "/".join(sorted(pos)) + ", keep=" + str(s["keep"]) + ")")
    lines.append("")
    lines.append("PART 3: CLAIM HONESTY (report verdict vs logged validated survivors)")
    lines.append("studies linked to a report by filename: " + str(linked) + " of " + str(len(studies)))
    lines.append("linked studies whose report claims a positive verdict: " + str(claimed) + " " + str(dict(by_verdict)))
    lines.append("of those, studies with zero validated survivors (unvalidated positive claims): " + str(claimed_unvalidated))
    if examples:
        lines.append("  examples: " + "; ".join(examples[:12]))
    lines.append("note: filename linkage is partial, and a report can be positive for a non-ROI reason (e.g. a deployable bug fix); treat as a screening list for manager review, not a verdict.")
    return {"linked": linked, "claimed": claimed, "claimed_unvalidated": claimed_unvalidated, "examples": examples}


def main():
    lines = ["Incentive A/B backtest (incentives v1)", ""]
    b = bot_part(lines)
    s = study_part(lines)
    c = claim_part(lines, s["studies"])
    text = "\n".join(lines) + "\n"
    print(text)
    (ORG / "incentive_ab_results.json").write_text(json.dumps({"bots": b, "studies": s, "claims": c}, indent=2, default=str))


if __name__ == "__main__":
    main()
