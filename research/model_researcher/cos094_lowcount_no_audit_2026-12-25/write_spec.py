#!/usr/bin/env python3
"""CoS-094: write lowcount_no_thresholds.json and REPORT.md from results.json."""
import json, os
OUT = "/workspace/master-betting/research/model_researcher/cos094_lowcount_no_audit_2026-12-25"
R = json.load(open(os.path.join(OUT, "results.json")))
A = R["dataset_a"]["per_series"]
B = R["dataset_b"]["per_series"]
CL = R["classification_low_count"]

NOTES = {
    "KXNBASTL": "Incident series (Derrick Jones Jr. 3+ steals NO, ask 0.90, landed exactly on 3, sole miss on 3 cashed-out tickets). Point estimate is NOT below ask (hit 0.9153 vs ask 0.9042, n=59 unique, 4 dates), but 6 dates total and 50 of 68 unique contracts are from one ticket/date (D16_NOSTLBLK, Dec 16). All 5 priced misses at ask>=0.85 landed exactly on the line. Quarantine is fail-closed on sample, not proven miscalibration.",
    "KXNBABLK": "15 unique, all on Dec 16 (D16_NOSTLBLK), 15/15 hit. No evidence either way.",
    "KXNBASTOCK": "8 unique at ask>=0.85, 1 date, hit 0.75 vs ask 0.9112. Tiny.",
    "KXNBA3PT": "Dataset A >=0.85 hit 0.9196 vs ask 0.9145. But A 0.90-0.95 hit 0.9035 vs ask 0.9206 (-1.71pp) and A >=0.90 -1.63pp [-3.72, +0.23]. Dataset B (full board) >=0.85 -0.92pp, >=0.90 -1.35pp, 0.95-0.99 -3.15pp [-5.71, -0.61]. 29/37 misses at ask>=0.85 landed exactly on the line. Recommend a cap rather than standard use in >=0.90 anchor pools.",
    "KXNFLTD": "Anytime TD NO. >=0.85 hit 0.8553 vs ask 0.8890 (-3.37pp, clustered [-7.84, +2.48]), 4 dates. Point shortfall meets the -3pp size but CI crosses 0 and dates < 7.",
    "KXNFLREC": "3 dates. >=0.85 hit 0.9355 vs ask 0.9094.",
    "KXNFLPASSTDS": "1 unique priced.",
    "KXNFLPASSINT": "2 instances, no ask recorded.",
    "KXNHLGOAL": ">=0.85 hit 0.9261 vs ask 0.9111 (+1.50pp), 176 unique but only 6 dates, one short of the 7-date floor. 287 unique goal NO contracts have no recorded ask (mostly October) and are excluded. 13/13 priced misses at ask>=0.85 landed exactly on the line.",
    "KXNHLAST": ">=0.85 hit 0.8507 vs ask 0.9178 (-6.70pp, clustered [-20.06, +1.09]), 5 dates. 0.85-0.90 band hit 0.7143 (n=14). 10/10 priced misses landed exactly on the line. Worst low-count point estimate.",
    "KXNHLPTS": "Dataset A >=0.85 hit 0.9110 vs ask 0.8912 (+1.98pp); A >=0.90 +2.69pp [+0.54, +5.72]. Dataset B >=0.85 -1.58pp [-3.41, +0.35]; B >=0.90 -2.13pp [-3.67, -0.47]; B 0.95-0.99 -8.60pp [-15.95, -0.91]. Placed legs look fine; full board is mildly below ask at >=0.90.",
}
RECOMMEND = {
    "KXNBASTL": {"class": "QUARANTINE", "rule": "deny in anchor pools (>=8 legs) until >=30 unique and >=7 ET dates with clustered hit-ask upper bound >= 0; if ever readmitted: max 1 per ticket, min_ask 0.92, no repeat across tickets"},
    "KXNBABLK": {"class": "QUARANTINE", "rule": "deny in anchor pools (sparse)"},
    "KXNBASTOCK": {"class": "QUARANTINE", "rule": "deny in anchor pools (sparse)"},
    "KXNFLTD": {"class": "QUARANTINE", "rule": "deny in anchor pools (sparse, point -3.37pp vs ask)"},
    "KXNFLREC": {"class": "QUARANTINE", "rule": "deny in anchor pools (3 dates)"},
    "KXNFLPASSTDS": {"class": "QUARANTINE", "rule": "deny in anchor pools (sparse)"},
    "KXNFLPASSINT": {"class": "QUARANTINE", "rule": "deny in anchor pools (sparse)"},
    "KXNHLAST": {"class": "QUARANTINE", "rule": "deny in anchor pools (sparse and -6.70pp point vs ask)"},
    "KXNHLGOAL": {"class": "QUARANTINE", "rule": "deny in anchor pools under the preregistered 7-date floor (6 dates); calibration itself is not negative. Re-score when a 7th ET date exists."},
    "KXNBA3PT": {"class": "CAPPED", "rule": "override of preregistered ALLOWED_STD: max 2 per ticket, min_ask 0.90, spread <= 0.04, no repeat of the same contract across tickets on a slate. Reason: >=0.90 is below ask on both datasets and B 0.95-0.99 is significantly below ask."},
    "KXNHLPTS": {"class": "CAPPED", "rule": "override of preregistered ALLOWED_STD: max 2 per ticket, min_ask 0.90, spread <= 0.04, no repeat of the same contract across tickets on a slate. Reason: Dataset B >=0.90 is significantly below ask (-2.13pp)."},
}
spec = {
    "spec_id": "cos094_lowcount_no_thresholds_v1",
    "status": "PAPER_SPEC_NOT_WIRED",
    "live_wiring": 0,
    "applies_to": "Slate Planner and Bet Placer anchor pools (tickets with >= 8 legs), side = NO",
    "decision_basis": "Preregistered rules in PREREG.md, Dataset A unique contracts, ask >= 0.85. Two overrides (KXNBA3PT, KXNHLPTS) are stricter than the preregistered class and are labeled as overrides.",
    "global_rules": {
        "unknown_low_count_no_series": "QUARANTINE (fail-closed) if a low-count NO series is not listed here",
        "no_repeat_across_tickets": "Never place the same low-count NO contract (market_ticker, side) on more than one ticket on the same slate",
        "max_low_count_no_per_ticket": 2,
        "spread_max_when_bid_known": 0.04,
        "market_fallback_legs": "Legs whose model_p equals the ask (has_model false) carry no independent estimate; treat them as market-priced only",
        "missing_ask": "deny if side ask is missing",
    },
    "series": {},
    "absent_series_on_disk": R["absent_series_checked"],
}
for s, c in CL.items():
    rec = RECOMMEND.get(s, {"class": c["class"], "rule": c["reason"]})
    b = A.get(s, {}).get("bands", {}).get(">=0.85")
    bb = B.get(s, {}).get("bands", {}).get(">=0.85")
    spec["series"][s] = {
        "recommended_class": rec["class"],
        "preregistered_class": c["class"],
        "preregistered_reason": c["reason"],
        "rule": rec["rule"],
        "max_per_ticket": 0 if rec["class"] == "QUARANTINE" else 2,
        "min_ask": None if rec["class"] == "QUARANTINE" else 0.90,
        "dataset_a_ge085": None if b is None else {k: b[k] for k in ("n_unique", "n_instances", "n_dates", "mean_ask", "empirical_hit_rate", "cal_err_vs_ask", "cal_err_vs_ask_cluster95", "cluster_boot_95_lo")},
        "dataset_b_ge085": None if bb is None else {k: bb[k] for k in ("n_unique", "n_dates", "mean_ask", "empirical_hit_rate", "cal_err_vs_ask", "cal_err_vs_ask_cluster95")},
        "note": NOTES.get(s),
    }
json.dump(spec, open(os.path.join(OUT, "lowcount_no_thresholds.json"), "w"), indent=1)
print(json.dumps({s: (v["preregistered_class"], v["recommended_class"]) for s, v in spec["series"].items()}, indent=0))
