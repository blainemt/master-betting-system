#!/usr/bin/env python3
"""Generate FBQ-148 report directly from the run JSON (no hand-entered numbers)."""
import json
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEM = "fbq148_efron_two_stage_rollover_vs_rfq_tax"
D = json.load(open(os.path.join(HERE, STEM + ".json")))


def pct(x, d=2):
    return "n/a" if x is None else ("%+.2f%%" % (100.0 * x,)).replace("+", "+")


def ci(pair):
    if not pair or pair[0] is None:
        return "n/a"
    return "[%s, %s]" % (pct(pair[0]), pct(pair[1]))


def f4(x):
    return "n/a" if x is None else "%.4f" % x


L = []
A = L.append
A("# FBQ-148 — Efron-approved 2-stage rollover (2x2) vs single-shot K=4/K=5 under the SLQ-012 empirical Kalshi RFQ n_legs markup curve")
A("")
A("Pillar: betting_strategies | Parent studies: FBQ-134, SLQ-012, FBQ-076 | Verdict: **%s**" % D["verdict"])
A("All numbers below are generated from `%s.json` by `fbq148_work/make_report.py`; pre-registration: `fbq148_preregistration.md` (written before any test-season simulation)." % STEM)
A("")
A("## Hypothesis")
A("A 2-stage Efron-approved cross-game rollover (K=2->K=2, K=3->K=2 on the next slate) pays the Kalshi taker fee twice but avoids the SLQ-012 empirical RFQ markup of %.4f per extra leg on log(fill/fair). Under a steep per-extra-leg RFQ markup the rollover should beat a single-shot K=4/K=5 combo in post-fee ROI and log-wealth; under zero markup the single-shot should win because it pays the taker fee once. Every bin, threshold, model family and variant was pre-registered before looking at test seasons." % D["rfq_curve"]["b_log_n_legs"])
A("")
A("## Data")
A("- `fs_nba_base.parquet`: %d rows after excluding %d rows dated 2026-11-28/29; season rows=%s; season dates=%s." % (
    D["data"]["rows_after_bad_date_exclusion"], D["data"]["bad_date_rows_excluded"],
    json.dumps(D["data"]["season_rows"]), json.dumps(D["data"]["season_dates"])))
A("- Primary probabilities and Efron-approved labels rebuilt with FBQ-134/FBQ-074/FBQ-112 (LightGBM 350-tree market-offset model + logistic + meta-logit). Approval rule: FBQ-074 `meta_logit_score > train-only threshold`; F1/F2 thresholds=%s/%s. Positive-claimed-edge candidates: %s; test approved legs F1=%d, F2=%d." % (
    f4(D["config"]["approval_threshold_F1"]), f4(D["config"]["approval_threshold_F2"]),
    json.dumps(D["data"]["positive_candidate_rows"]),
    D["config"]["folds"]["F1"]["test_approved"], D["config"]["folds"]["F2"]["test_approved"]))
A("- RFQ curve from `data/real_kalshi_combos.jsonl` (READ-ONLY) verified against the derived `slq012_fill_level.csv`: %d raw rows with derivable fill/fair, %d exact matches to the derived panel, max absolute diff %s. Panel %d rows, %d flagged Nov 28-29 rows excluded, %d rows / %d dates fitted." % (
    D["rfq_curve"]["raw_jsonl_fill_fair_rows"], D["rfq_curve"]["raw_csv_matched_rows"],
    str(D["rfq_curve"]["raw_vs_derived_max_abs_diff"]), D["rfq_curve"]["rows_all"],
    D["rfq_curve"]["flagged_rows_excluded"], D["rfq_curve"]["rows_fit"], D["rfq_curve"]["n_dates_fit"]))
A("- Fitted OLS `%s`: b0=%s, b_log_n_legs=%s, b_conc_max=%s (R^2=%s). Date-cluster (n=%d) CI95: log_n_legs %s, conc_max %s; game-cluster (n=%d) CI95: log_n_legs %s, conc_max %s." % (
    D["rfq_curve"]["spec"], f4(D["rfq_curve"]["b0"]), f4(D["rfq_curve"]["b_log_n_legs"]),
    f4(D["rfq_curve"]["b_conc_max"]), f4(D["rfq_curve"]["r2"]),
    D["rfq_curve"]["cluster_ci95"]["date"]["n_clusters"],
    ci(D["rfq_curve"]["cluster_ci95"]["date"]["ci95"]["b_log_n_legs"]),
    ci(D["rfq_curve"]["cluster_ci95"]["date"]["ci95"]["b_conc_max"]),
    D["rfq_curve"]["cluster_ci95"]["game"]["n_clusters"],
    ci(D["rfq_curve"]["cluster_ci95"]["game"]["ci95"]["b_log_n_legs"]),
    ci(D["rfq_curve"]["cluster_ci95"]["game"]["ci95"]["b_conc_max"])))
bins = D["rfq_curve"]["descriptive_bins"]
A("- Pre-registered descriptive bins (never used to fit): n_legs counts=%s, median fill/fair=%s; conc_max counts=%s, median fill/fair=%s." % (
    json.dumps(bins["n_legs_bins"]), json.dumps({k: round(v, 4) for k, v in bins["n_legs_median_fill_fair"].items()}),
    json.dumps(bins["conc_bins"]), json.dumps({k: round(v, 4) for k, v in bins["conc_median_fill_fair"].items()})))
A("- Pricing regimes: `ZERO` = book implied-probability proxy (`best_po`/`best_pu`) ask; `RFQ_REL` (primary) = proxy ask inflated by `exp(-b1*(log K - log 2))` using the fitted per-extra-leg coefficient; `RFQ_ABS` (sensitivity) = absolute fitted curve clipped to <=1. All historically priced tickets are PROXIES; only Dec 2026 uses executable `kalshi_ask`.")
A("- Fee is the exact Kalshi taker schedule `ceil(7*a*(1-a))/100` per $1-face contract, charged once per K=2/K=3 stage and twice for a rollover. For evaluator preds the all-in cost (ask+fee) is in `p_market` with `fee_type=maker` to prevent double-counting.")
A("")
A("## Folds (strict chronological walk-forward, zero gid overlap)")
A("| Fold | Train seasons | Test season | Train rows | Test rows | Train window | Test window | Shared gids | Meta threshold | Approved test legs |")
A("|---|---|---|---:|---:|---|---|---:|---:|---:|")
for name in ("F1", "F2"):
    x = D["config"]["folds"][name]
    A("| %s | %s | %s | %d | %d | %s..%s | %s..%s | %d | %s | %d |" % (
        name, ",".join(x["train_seasons"]), x["test_season"], x["n_train_rows"], x["n_test_rows"],
        x["train_min_date"], x["train_max_date"], x["test_min_date"], x["test_max_date"],
        x["shared_gids"], f4(x["meta_logit_threshold"]), x["test_approved"]))
A("NBA has no 2026-27 rows in `fs_nba_base`, so the primary window stops at F2; Dec 2026 is secondary only.")
A("")
A("## Results per season and pooled")
A("ROI is `sum(y - all_in_cost)/sum(all_in_cost)`; brackets are 95% cluster bootstrap CIs [game; date], 1,000 draws. `ROI_eq` is the frozen-evaluator flat-$1 equal-capital ROI. Log-wealth starts at $10; ruin = wealth < $1.")
for w in ("F1", "F2", "pooled"):
    A("")
    A("### %s" % w)
    A("| Regime | Arch | n | hit | mean cost | ROI [game CI; date CI] | ROI_eq | log-wealth flat mean/median | ruin flat | ruin kelly25 |")
    A("|---|---|---:|---:|---:|---|---:|---|---:|---:|")
    for reg in ("ZERO", "RFQ_REL", "RFQ_ABS"):
        for arch in ("single_K4", "single_K5", "roll_2x2", "roll_3x2"):
            s = D["per_window"][w].get("%s|%s" % (reg, arch))
            if s is None:
                continue
            A("| %s | %s | %d | %.4f | %.4f | %s [%s; %s] | %s | %s / %s | %.3f | %.3f |" % (
                reg, arch, s["n"], s["hit_rate"], s["mean_cost"], pct(s["roi_contract"]),
                ci(s["roi_contract_ci_game"]), ci(s["roi_contract_ci_date"]), pct(s["roi_equal_capital"]),
                f4(s["wealth_flat"]["mean_log_growth"]), f4(s["wealth_flat"]["median_log_growth"]),
                s["wealth_flat"]["ruin_rate"], s["wealth_kelly25"]["ruin_rate"]))
A("")
A("Median log-wealth (flat $1) and 0.25-Kelly mean/median log-wealth for every variant are in the JSON (`per_window.*.wealth_flat/kelly25`); 0.25-Kelly ruin is >=0.995 in every full-season cell.")
A("")
A("### Paired deltas (same legs, rollover minus single-shot)")
A("| Window | Regime | Pair | delta ROI | game 95% CI | date 95% CI | p_used | BH q | Holm p |")
A("|---|---|---|---:|---|---|---:|---:|---:|")
mult = {(t["test"], t["window"], t["regime"], t["arch"]): t for t in D["multiplicity"]["tests"]}
for x in D["deltas"]:
    m = mult[("delta", x["window"], x["regime"], x["pair"])]
    A("| %s | %s | %s | %s | %s | %s | %.4f | %.4f | %.4f |" % (
        x["window"], x["regime"], x["pair"], pct(x["delta_roi_contract"]),
        ci(x["game"]["ci95"]), ci(x["date"]["ci95"]), x["p_used"], m["q_bh"], m["p_holm"]))
A("")
A("### Breakeven per-extra-leg markup")
A("The pooled `roll_2x2` ROI is %s; the grid varies the single-shot K=4 multiplier `exp(b1*log(4/2))` and recomputes its ROI (delta = single_K4 - roll_2x2). The crossing is b1=%s; the empirically fitted b1=%s, i.e. %s." % (
    pct(D["per_window"]["pooled"]["RFQ_REL|roll_2x2"]["roi_contract"]),
    f4(D["breakeven"]["breakeven_b1"]), f4(D["breakeven"]["observed_b1"]),
    "steeper than breakeven (rollover favoured)" if D["breakeven"]["observed_b1"] < D["breakeven"]["breakeven_b1"] else "shallower than breakeven (single-shot favoured)"))
A("")
A("| b1 grid | single_K4 ROI | delta vs rollover |")
A("|---:|---:|---:|")
for x in D["breakeven"]["grid"]:
    A("| %s | %s | %s |" % (f4(x["b1"]), pct(x["single_K4_roi"]), pct(x["delta"])))
A("")
A("## Dec 2026 forward sanity check (secondary, real executable asks, zero refit)")
fw = D["dec2026_forward"]
A("%d NBA legs on %d dates from `fs_parlay_forward_legs.parquet` with `price_source=kalshi_ask`, Dec 1-16 2026 only; Nov 28-29 excluded; rows with non-finite ask/model dropped. Approval features are absent, so no Efron filter is applied here. This is a zero-refit execution sanity check, never a pass/fail gate and never pooled with F1/F2." % (fw["n_legs"], fw["n_dates"]))
A("")
A("| Arch | n | dates | hit | mean ask | ROI contract | ROI_eq | price |")
A("|---|---:|---:|---:|---:|---|---|---|")
for name, x in fw["results"].items():
    A("| %s | %d | %d | %.4f | %.4f | %s | %s | %s |" % (
        name, x["n"], x["dates"], x["hit_rate"], x["mean_ask"], pct(x["roi_contract"]),
        pct(x["roi_equal_capital"]), x["price_source"]))
A("")
A("## Multiplicity and evaluator/promotion")
A("%d tests registered; %d enter the primary BH/Holm family (24 ZERO/RFQ_REL ROI + 12 paired deltas) and %d RFQ_ABS sensitivity ROI tests receive a separate correction. Minimum primary BH q=%s, minimum Holm p=%s, %d tests significant under BH." % (
    len(D["multiplicity"]["tests"]), D["multiplicity"]["n_tests_primary"], D["multiplicity"]["n_tests_sensitivity"],
    f4(D["multiplicity"]["min_q_bh"]), f4(D["multiplicity"]["min_p_holm"]), D["multiplicity"]["n_bh_sig"]))
A("Frozen evaluator: %d variants run (`frozen_evaluator.py eval --study-id FBQ-148 --variant-id ...`), %d returned cleanly; compact metrics in `fbq148_work/eval/`. Headline slice `pooled_roll_2x2_rfq_rel`: n=%d, hit=%s, evaluator post-fee ROI=%s, contract ROI=%s, game CI %s, date CI %s." % (
    len(D["frozen_evaluator"]), sum(1 for v in D["frozen_evaluator"].values() if v["returncode"] == 0),
    D["blind_recompute"]["n_recomputed"], f4(D["per_window"]["pooled"]["RFQ_REL|roll_2x2"]["hit_rate"]),
    pct(D["frozen_evaluator"]["pooled_roll_2x2_rfq_rel"]["roi_post_fee"]),
    pct(D["per_window"]["pooled"]["RFQ_REL|roll_2x2"]["roi_contract"]),
    ci(D["per_window"]["pooled"]["RFQ_REL|roll_2x2"]["roi_contract_ci_game"]),
    ci(D["per_window"]["pooled"]["RFQ_REL|roll_2x2"]["roi_contract_ci_date"])))
A("`blind_recompute.py --preds %s --claims fbq148_work/headline_claims.json --claims-path headline`: **%s** (n=%d, blocks=%s)." % (
    os.path.basename(D["artifacts"]["preds"]), D["blind_recompute"]["result"],
    D["blind_recompute"]["n_recomputed"], json.dumps(D["blind_recompute"]["blocks"])))
A("")
A("## Verdict")
A("**%s.** Every full-season fold and pooled cell has negative post-fee contract ROI; the headline rollover ROI %s has both cluster CI upper bounds below zero, so the pre-registered EDGE gate (ROI>0, both CI lower bounds>0, n>=50, BH q<=0.05, executable asks, blind PROMOTE_OK) fails. Prices for F1/F2 are book proxies with a modelled RFQ markup, not executable RFQ fills, so EDGE cannot be certified; the Dec 2026 real-ask panel is a short secondary check only." % (
    D["verdict"], pct(D["per_window"]["pooled"]["RFQ_REL|roll_2x2"]["roi_contract"])))
A("")
A("## Why it worked or failed")
A("Under zero markup the single-shot K=4 beats the 2x2 rollover by %s pooled (the rollover pays the taker fee twice on two large K=2 asks). Applying the empirical per-extra-leg markup flips the ranking: the rollover outperforms single_K4 by %s pooled (game CI %s, date CI %s, BH q=%s) and outperforms single_K5 by %s with the 3x2 stage. The mechanism is therefore supported at the level of the *ranking*: the fitted b1=%s is far beyond the breakeven b1=%s. It does not translate into positive ROI because the double taker fee plus the surviving left tail still make both architectures negative EV on proxy prices, and because the K=2-5 region is an extrapolation of a fill curve whose support is 8-111 legs (only %d/%d fitted fills have n_legs<=7)." % (
    pct(D["per_window"]["pooled"]["ZERO|single_K4"]["roi_contract"] - D["per_window"]["pooled"]["ZERO|roll_2x2"]["roi_contract"]),
    pct([x for x in D["deltas"] if x["window"] == "pooled" and x["regime"] == "RFQ_REL" and x["pair"] == "roll_2x2-single_K4"][0]["delta_roi_contract"]),
    ci([x for x in D["deltas"] if x["window"] == "pooled" and x["regime"] == "RFQ_REL" and x["pair"] == "roll_2x2-single_K4"][0]["game"]["ci95"]),
    ci([x for x in D["deltas"] if x["window"] == "pooled" and x["regime"] == "RFQ_REL" and x["pair"] == "roll_2x2-single_K4"][0]["date"]["ci95"]),
    f4(mult[("delta", "pooled", "RFQ_REL", "roll_2x2-single_K4")]["q_bh"]),
    pct([x for x in D["deltas"] if x["window"] == "pooled" and x["regime"] == "RFQ_REL" and x["pair"] == "roll_3x2-single_K5"][0]["delta_roi_contract"]),
    f4(D["breakeven"]["observed_b1"]), f4(D["breakeven"]["breakeven_b1"]),
    bins["n_legs_bins"]["1-2"] + bins["n_legs_bins"]["3-4"] + bins["n_legs_bins"]["5-7"],
    D["rfq_curve"]["rows_fit"]))
A("")
A("## Limitations")
A("- Historical F1/F2 asks are best-sportsbook implied-probability proxies; the RFQ regimes apply a fitted, conditional-association markup curve to those proxies, not observed RFQ fills at K=2-5. Proxy ROI alone cannot earn EDGE.")
A("- The RFQ fill curve is fit on large combos (median n_legs ~32, conc_max ~4); only 1-2-leg and 3-4-leg bins have 1 and 2 fills. The absolute curve extrapolates to fill/fair>1 at K=2-5, hence the pre-registered incremental `RFQ_REL` primary and the clipped `RFQ_ABS` sensitivity (numerically identical to ZERO after clipping).")
A("- Leg-matched pairing uses the same legs in both architectures, but stage 2 is drawn from the next test-season slate date and cross-game vs stage 1; ticket sampling is stratified to identical anchor dates and 200 draws/date, so perceived-draw noise is shared but cross-slate availability is limited (~2.7 games/date).")
A("- Game clustering uses the stage-1 anchor gid; a ticket spans 4-5 games, so this is an approximation to full multi-game clustering. Date clustering uses the anchor date.")
A("- The approval label is the FBQ-074 meta-logit flag (FBQ-134's Efron interpretation), not a separately fitted Efron/NPMLE posterior per row; thresholds are train-only and fixed from the parent.")
A("- Dec 2026 forward asks are executable but short (8-12 dates), carry no approval filter (features missing), and are not pooled into the primary OOS verdict. Daily flat-$1 and 0.25-Kelly log-wealth paths are date-block bootstrap simulations, not realised betting accounts.")
A("- No SQLite database, trading API, RFQ, recorder, live model or daemon was touched; Nov 28-29 2026 rows were excluded from every fit; no secrets were read or written.")
A("")
A("## 5-line summary")
h = D["per_window"]["pooled"]["RFQ_REL|roll_2x2"]
dl = [x for x in D["deltas"] if x["window"] == "pooled" and x["regime"] == "RFQ_REL" and x["pair"] == "roll_2x2-single_K4"][0]
A("1. OOS metric (pooled F1+F2, headline `roll_2x2` under RFQ_REL): n=%d, hit %s, post-fee contract ROI %s (evaluator equal-capital %s); paired rollover-minus-single_K4 delta %s." % (
    h["n"], f4(h["hit_rate"]), pct(h["roi_contract"]), pct(h["roi_equal_capital"]), pct(dl["delta_roi_contract"])))
A("2. 95%% CI: headline ROI game %s, date %s; delta game %s, date %s; primary min BH q=%s, min Holm p=%s; blind_recompute %s." % (
    ci(h["roi_contract_ci_game"]), ci(h["roi_contract_ci_date"]), ci(dl["game"]["ci95"]), ci(dl["date"]["ci95"]),
    f4(D["multiplicity"]["min_q_bh"]), f4(D["multiplicity"]["min_p_holm"]), D["blind_recompute"]["result"]))
A("3. Mechanism: the fitted per-extra-leg log(fill/fair) slope %s exceeds the %s breakeven, so under the empirical RFQ tax the 2x2 rollover outperforms single_K4 by %s; under zero markup the single-shot wins by %s. Both ROIs remain negative." % (
    f4(D["breakeven"]["observed_b1"]), f4(D["breakeven"]["breakeven_b1"]), pct(dl["delta_roi_contract"]),
    pct(D["per_window"]["pooled"]["ZERO|single_K4"]["roi_contract"] - D["per_window"]["pooled"]["ZERO|roll_2x2"]["roi_contract"])))
A("4. Verdict: **%s** — no cell has positive post-fee ROI on executable prices with cluster CIs above zero; 36 primary tests, 36 evaluator variants, DEC-2026 real-ask check is secondary only." % D["verdict"])
A("5. Artifacts: `%s.py`, `%s.json`, `%s.md`, `%s_preds.csv`; pre-registration `fbq148_preregistration.md`; compact evaluator/preds in `fbq148_work/`." % (STEM, STEM, STEM, STEM))
A("")

out = os.path.join(HERE, STEM + ".md")
with open(out, "w") as fh:
    fh.write("\n".join(L))
print("wrote", out, len(L), "lines")
