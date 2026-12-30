#!/usr/bin/env python3
"""Build the final markdown and metrics JSON for FBQ-FS-20261228-1733-0024."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

WORK = Path("/workspace/master-betting/research/freebuff_runs/fbq_fs_20261228_1733_0024_work")
RUNS = WORK.parent
STUDY = "FBQ-FS-20261228-1733-0024"
FAMILY = "calibration_probability_models"
REPORT_MD = RUNS / f"{STUDY}_{FAMILY}.md"
REPORT_JSON = RUNS / f"{STUDY}_{FAMILY}.json"


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    return o


def fnum(x, nd=4, pct=False):
    if x is None:
        return "-"
    try:
        xf = float(x)
    except Exception:
        return "-"
    if not math.isfinite(xf):
        return "-"
    if pct:
        return f"{xf * 100:.{nd}f}%"
    return f"{xf:.{nd}f}"


def fint(x):
    if x is None:
        return "-"
    try:
        xf = float(x)
    except Exception:
        return "-"
    if not math.isfinite(xf):
        return "-"
    return f"{int(round(xf)):,}"


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out)


def main():
    bench = json.load(open(WORK / "bench_results.json"))
    cal = pd.read_csv(WORK / "calibration_summary.csv")
    ledger = pd.read_csv(WORK / "multiple_testing_ledger.csv")
    near = pd.read_csv(WORK / "near_miss_diagnostics.csv")
    frozen = json.load(open(WORK / "frozen_eval_summary.json"))
    blind = json.load(open(WORK / "blind_recompute_summary.json"))
    build_audit = json.load(open(WORK / "build_inputs_summary.json"))
    frows = pd.DataFrame(frozen["rows"])

    # ledger summaries
    cal_led = ledger[ledger["kind"] == "calibration"].copy()
    roi_led = ledger[ledger["kind"] == "roi_take"].copy()
    ben = cal_led[(cal_led["estimate"] < 0) & (cal_led["ci_game_hi"] < 0) &
                  (cal_led["ci_date_hi"] < 0) & (cal_led["q_bh"] <= 0.05) &
                  (cal_led["p_holm"] <= 0.05)].copy()
    harm = cal_led[(cal_led["estimate"] > 0) & (cal_led["q_bh"] <= 0.05) &
                   (cal_led["p_holm"] <= 0.05)].copy()
    roi_surv = roi_led[(roi_led["estimate"] > 0) & (roi_led["ci_date_lo"] > 0) &
                       (roi_led["p_value"] <= 0.05) & (roi_led["q_bh"] <= 0.05)].copy()

    # all-subset calibration table per protocol
    order_v = ["RAW_FAIR", "RAW_ASK", "GLOBAL_PLATT", "WING_SPECTRUM_PLATT",
               "NEARMISS_INVERSE_EB", "LADDER_ISO_COHERENCE", "PLAYER_REL_EB",
               "NCAAB_EARLY_GP_EB"]
    cal_tables = {}
    for proto in ["hist_oos", "f3_oos", "f3_priorfit"]:
        s = cal[(cal["protocol"] == proto) & (cal["subset"] == "all")].copy()
        s["_ord"] = s["variant"].map({v: i for i, v in enumerate(order_v)})
        s = s.sort_values("_ord")
        cal_tables[proto] = s.to_dict("records")

    # near-miss subset calibration rows (new + global)
    nm_variants = ["GLOBAL_PLATT", "WING_SPECTRUM_PLATT", "NEARMISS_INVERSE_EB",
                   "LADDER_ISO_COHERENCE", "PLAYER_REL_EB"]
    cal_nm = cal[cal["subset"].isin(["near_miss_yes", "near_miss_no"]) &
                 cal["variant"].isin(nm_variants)].copy()
    cal_nm["_vo"] = cal_nm["variant"].map({v: i for i, v in enumerate(nm_variants)})
    cal_nm["_so"] = cal_nm["subset"].map({"near_miss_yes": 0, "near_miss_no": 1})
    cal_nm = cal_nm.sort_values(["protocol", "_vo", "_so"])

    # key numbers
    f3_all = cal[(cal["protocol"] == "f3_oos") & (cal["subset"] == "all")]
    raw_f3 = f3_all[f3_all["variant"] == "RAW_FAIR"].iloc[0]
    near_f3 = near[near["protocol"] == "f3_oos"]
    near_hist = near[near["protocol"] == "hist_oos"]
    roi_f3_oos = roi_led[roi_led["protocol"] == "f3_oos"].copy()
    roi_f3_prior = roi_led[roi_led["protocol"] == "f3_priorfit"].copy()
    roi_hist = roi_led[roi_led["protocol"] == "hist_oos"].copy()
    best_f3_take = roi_f3_oos.sort_values("estimate", ascending=False).iloc[0]
    best_prior_take = roi_f3_prior.sort_values("estimate", ascending=False).iloc[0]
    max_ben_brier = ben[ben["metric"] == "brier_delta"]["estimate"].min() if len(ben) else 0.0
    n_f3_ben = int(((ben["protocol"] == "f3_oos")).sum()) if len(ben) else 0
    max_ben_f3surv = ben[ben["protocol"] == "f3_oos"]["estimate"].min() if n_f3_ben else 0.0
    near_surv = ben[ben["variant"] == "NEARMISS_INVERSE_EB"]
    ladder_surv = ben[ben["variant"] == "LADDER_ISO_COHERENCE"]
    near_brier_min = near_surv[near_surv["metric"] == "brier_delta"]["estimate"].min()
    near_ll_min = near_surv[near_surv["metric"] == "logloss_delta"]["estimate"].min()
    ladder_brier_min = ladder_surv[ladder_surv["metric"] == "brier_delta"]["estimate"].min()
    harm_player_brier = harm[(harm["variant"] == "PLAYER_REL_EB") & (harm["metric"] == "brier_delta")]["estimate"].max()

    # blind details
    bl = blind.get("blind") or {}
    bl_metrics = bl.get("recomputed") or {}
    bl_claims = blind.get("claims") or {}

    # frozen key table
    fr_key = frows[(frows["protocol"] == "f3_oos") & (frows["subset"] == "all")].copy()
    fr_key["_vo"] = fr_key["variant"].map({v: i for i, v in enumerate(order_v)})
    fr_key = fr_key.sort_values("_vo")

    # build markdown
    L = []
    L.append(f"# {STUDY} — calibration probability models (ALL)")
    L.append("")
    L.append(f"- **Study ID:** {STUDY}")
    L.append(f"- **Family:** {FAMILY}")
    L.append(f"- **Sport scope:** ALL (NBA, NFL, NHL, NCAAB)")
    L.append(f"- **Data cutoff:** 2026-12-26")
    L.append(f"- **Verdict:** NO EDGE — EDGE=False; DEPLOYABLE FIX=False")
    L.append("")
    L.append("## Headline")
    L.append("")
    L.append(
        f"Five pre-registered calibration variants (plus RAW_FAIR, RAW_ASK and GLOBAL_PLATT references) "
        f"were tested walk-forward across ALL sports on **{fint(near_hist.loc[near_hist.subset=='all','n'].iloc[0])} "
        f"historical real-vig OOS rows** (2024-25 and 2025-26; 2023-24-only training for H1; NBA/NFL/NHL, plus NCAAB in H2), "
        f"**{fint(raw_f3['n'])} F3 December-2026 real-Kalshi-ask OOS rows** (17 ET slate dates, 719 games; Design-B rolling-origin folds), "
        f"and **{fint(near[near.protocol=='f3_priorfit'].loc[near[near.protocol=='f3_priorfit'].subset=='all','n'].iloc[0])} "
        f"F3 zero-refit prior-fit rows** (21 ET dates). "
        f"**No variant produced a positive fee-adjusted taker ROI or a statistically robust calibration edge in the F3 OOS real-ask window.** "
        f"0/{len(roi_led)} take-rule ROI tests survived BH/Holm (and none had a positive date-cluster CI); "
        f"the best F3 OOS take-rule cell was {best_f3_take['variant']}/{best_f3_take['subset']} at "
        f"{fnum(best_f3_take['estimate'])} ROI (date CI [{fnum(best_f3_take['ci_date_lo'])}, {fnum(best_f3_take['ci_date_hi'])}], "
        f"n={fint(best_f3_take['n'])}), and the best F3 prior-fit take cell was {best_prior_take['variant']}/{best_prior_take['subset']} at "
        f"{fnum(best_prior_take['estimate'])} (date CI [{fnum(best_prior_take['ci_date_lo'])}, {fnum(best_prior_take['ci_date_hi'])}]). "
        f"All-bet F3 OOS ROI post-fee was {fnum(raw_f3['roi_post_fee_all'])} (raw ask vig plus fees)."
    )
    L.append("")
    L.append(
        f"Historical calibration improvements exist but are tiny: NEARMISS_INVERSE_EB improved Brier vs raw fair on "
        f"hist_oos/all by {fnum(near_brier_min)} (log-loss {fnum(near_ll_min)}; "
        f"BH q={fnum(near_surv['q_bh'].min(), 4)}), and LADDER_ISO_COHERENCE by {fnum(ladder_brier_min)} Brier. "
        f"Neither survived as a meaningful F3 OOS gain (F3 OOS beneficial survivor rows: {n_f3_ben}; F3 prior-fit LADDER Brier delta "
        f"{fnum(cal_led[(cal_led.protocol=='f3_priorfit')&(cal_led.variant=='LADDER_ISO_COHERENCE')&(cal_led.baseline=='raw_fair')&(cal_led.metric=='brier_delta')&(cal_led['subset']=='all')]['estimate'].iloc[0], 6)}). "
        f"PLAYER_REL_EB was materially harmful on historical near-miss rungs, and NCAAB_EARLY_GP_EB was worse than its NCAAB global Platt baseline."
    )
    L.append("")
    L.append("## Strongest counterargument")
    L.append("")
    L.append(
        "Counterargument: NEARMISS_INVERSE_EB's Brier/log-loss gain on 201,480 historical OOS rows is statistically significant "
        "under both game-cluster and date-cluster bootstraps and after BH/Holm, and LADDER_ISO_COHERENCE also has a tiny significant "
        "historical Brier gain; this suggests side/role-aware calibration is a real (if microscopic) probability improvement. "
        "Why the verdict remains NO EDGE: (1) the magnitude is about 0.00017 Brier (0.07% skill), an order of magnitude below any "
        "tradeable edge; (2) in the F3 OOS real-ask holdout no new variant shows a robust positive calibration delta versus raw fair "
        "(all F3 OOS candidate Brier deltas are within ±0.00005 and do not survive paired testing except near-miss LADDER cells of "
        "±0.000001 in opposite directions); (3) every fee-adjusted ask-side ROI is deeply negative (F3 OOS best take cell "
        f"{fnum(best_f3_take['estimate'])}; F3 prior-fit best {fnum(best_prior_take['estimate'])}); and (4) the historical gains concentrate "
        "in role/side subsets (notably main yes/no) while F3 OOS near-miss_yes and near_miss_no hit-minus-fair residuals are only "
        f"{fnum(near_f3[near_f3.subset=='near_miss_yes']['hit_minus_fair'].iloc[0], 4)} / "
        f"{fnum(near_f3[near_f3.subset=='near_miss_no']['hit_minus_fair'].iloc[0], 4)}."
    )
    L.append("")
    L.append("## Hard rules and guardrails")
    L.append("")
    L.append("- Research only; no bets, orders or trading APIs; no git commit/push; no edits to `game_model.py`, `picks.py`, recorders, loops or running processes.")
    L.append("- SQLite databases were not opened (read-only derived parquet inputs only); credential files were not read or printed.")
    L.append("- All new files are inside `research/freebuff_runs/`; the target report paths were checked with `git ls-files --error-unmatch` and did not exist.")
    L.append("- **CoS-064(1) synthetic-ask ban:** `translated_main_fair` (fair == ask) rows were excluded at input build; 0 synthetic rows used. Historical rows are real-vig (`consensus_main`, `book_contract`, `book_game_contract`) and F3 rows are real Kalshi asks, reported separately. Historical ask ROI is labelled a real-vig proxy, not an executable Kalshi edge claim.")
    L.append("- **CoS-064(2) ET joins + F3 gate:** F3 uses `slate_date` (America/New_York), verified 1.0 match against `game_start_utc` converted to ET; 21 ET dates and 60,191 legs pass the 15+ dates / 23k+ legs gate; no raw UTC `[:10]` slicing.")
    L.append("- **CoS-064(3) maker adverse selection:** no maker-priced ROI/EDGE claim is made; all ROI is taker at ask plus exact one-contract fee. `maker_fill_simulator.py` is therefore not applicable.")
    L.append("- **Compute offload (CoS-108):** heavy walk-forward fits, bootstrap loops and evaluation ran on Agent37 (Tier 2) via `agent37_runner.py`; local Python only built compact inputs, ran frozen_evaluator/blind checks on already-computed predictions, and formatted this report.")
    L.append("- **Cutoff/leakage:** all fitting used data dated <= 2026-12-26; historical max 2026-04-16, F3 max 2026-12-26; all train periods precede test periods; game-ID overlap 0; player prior uses strictly earlier dates; ladder isotonic uses pregame mid only, no outcomes.")
    L.append("")
    L.append("## Data provenance and coverage")
    L.append("")
    cov_rows = [
        ["Historical real-vig panel", f"{fint(build_audit['hist_rows_realvig'])} rows; {fint(bench['coverage']['hist_dates'])} dates; max date {bench['leakage_checks']['hist_max_date']}"],
        ["Historical sports", f"NBA {fint(build_audit['hist_by_sport_season'].get('NBA|2024-25',0)+build_audit['hist_by_sport_season'].get('NBA|2023-24',0)+build_audit['hist_by_sport_season'].get('NBA|2025-26',0))}, NFL {fint(sum(v for k,v in build_audit['hist_by_sport_season'].items() if k.startswith('NFL|')))}, NCAAB {fint(sum(v for k,v in build_audit['hist_by_sport_season'].items() if k.startswith('NCAAB|')))}, NHL {fint(sum(v for k,v in build_audit['hist_by_sport_season'].items() if k.startswith('NHL|')))}"],
        ["Historical price sources", f"consensus_main {fint(build_audit['hist_by_source'].get('consensus_main',0))}; book_contract {fint(build_audit['hist_by_source'].get('book_contract',0))}; book_game_contract {fint(build_audit['hist_by_source'].get('book_game_contract',0))}; synthetic translated_main_fair 0 used"],
        ["Historical walk-forward H1", f"train 2023-24 ({fint(bench['split_audits']['H1']['train_rows'])} rows) -> test 2024-25 ({fint(bench['split_audits']['H1']['test_rows'])} rows; NCAAB excluded, no train season); {bench['split_audits']['H1']['train_min_date']}..{bench['split_audits']['H1']['train_max_date']} < {bench['split_audits']['H1']['test_min_date']}..{bench['split_audits']['H1']['test_max_date']}"],
        ["Historical walk-forward H2", f"train 2023-24+2024-25 ({fint(bench['split_audits']['H2']['train_rows'])} rows) -> test 2025-26 ({fint(bench['split_audits']['H2']['test_rows'])} rows incl. NCAAB {fint(bench['split_audits']['H2']['test_sports'].get('NCAAB',0))}); {bench['split_audits']['H2']['train_min_date']}..{bench['split_audits']['H2']['train_max_date']} < {bench['split_audits']['H2']['test_min_date']}..{bench['split_audits']['H2']['test_max_date']}"],
        ["F3 December-2026 panel", f"{fint(build_audit['f3_rows'])} rows; {fint(build_audit['f3_tickers'])} tickers; {build_audit['f3_et_dates']} ET dates ({build_audit['f3_date_min']}..{build_audit['f3_date_max']}); sports NBA {fint(build_audit['f3_by_sport'].get('NBA',0))}, NCAAB {fint(build_audit['f3_by_sport'].get('NCAAB',0))}, NHL {fint(build_audit['f3_by_sport'].get('NHL',0))}"],
        ["F3 filters", "pregame, ask_valid, bid>0, ask in (0,1), spread<=0.05, minutes_to_tip>0, hit in (0,1); sides no 30,155 / yes 30,036; mid missing 0; ET match from game_start_utc 1.0"],
        ["F3 full-coverage gate", f"dates>=15: {bench['coverage']['f3_et_gate_dates_ge15']} ({bench['coverage']['f3_dates']} dates); legs>=23k: {bench['coverage']['f3_et_gate_legs_ge23k']} ({fint(bench['coverage']['f3_rows'])} legs)"],
        ["F3 Design-B folds", f"F3A train 12-03..12-06 -> test 12-07..12-13 ({fint(bench['split_audits']['F3A']['test_rows'])} rows, {bench['split_audits']['F3A']['test_dates']} dates); F3B train 12-03..12-13 -> test 12-14..12-19 ({fint(bench['split_audits']['F3B']['test_rows'])} rows, {bench['split_audits']['F3B']['test_dates']} dates); F3C train 12-03..12-19 -> test 12-21..12-26 ({fint(bench['split_audits']['F3C']['test_rows'])} rows, {bench['split_audits']['F3C']['test_dates']} dates)"],
        ["F3 OOS total", f"{fint(raw_f3['n'])} rows; {int(raw_f3['n_dates'])} ET dates; {int(raw_f3['n_gids'])} games; gid overlap 0 across folds; all train_after_test false"],
        ["F3 prior-fit protocol", f"train all hist real-vig ({fint(bench['split_audits']['PRIORFIT']['train_rows'])} rows, max {bench['split_audits']['PRIORFIT']['train_max_date']}) -> all F3 rows ({fint(build_audit['f3_rows'])} rows, {bench['split_audits']['PRIORFIT']['test_min_date']}..{bench['split_audits']['PRIORFIT']['test_max_date']}); zero refit; gid overlap 0"],
        ["Pregame-only framing", "Ladder roles and mid/ask/fair are pregame snapshots; hit is the resolved binary outcome."],
    ]
    L.append(md_table(["Item", "Value"], cov_rows))
    L.append("")
    L.append("## Variants and definitions")
    L.append("")
    variant_rows = [
        ["WING_SPECTRUM_PLATT", "New; FBQ-362 wing-spectrum analogue", "Logistic Platt on logit(mid) with 5 probability bands (<0.15, 0.15-0.35, 0.35-0.65 reference, 0.65-0.85, >=0.85), separate intercept/slope shifts per wing; fit on training rows."],
        ["NEARMISS_INVERSE_EB", "New; FBQ-174 rung role x inverse side", "Logistic Platt by line_role (main vs near_miss) x side (yes/no), shrunk toward global Platt with K_SEG=200; applies to both sides of near-miss rungs."],
        ["LADDER_ISO_COHERENCE", "New; FBQ-483/605 coherence", "Pool-adjacent-violators non-increasing projection of yes probability within each ladder across sorted unique lines using pregame mid only; no outcomes used."],
        ["PLAYER_REL_EB", "New; FBQ-59 player reliability", "Beta-binomial EB residual g = sum_prior(y_yes - mid_yes)/(cum_n + 100) per sport|market|player_key from strictly earlier slate dates; +g on YES, -g on NO; clip [0.005, 0.995]."],
        ["NCAAB_EARLY_GP_EB", "New; FBQ-154 early-season games played", "NCAAB only (2025-26 test, 2024-25 train): Platt within f_min_games buckets (<5, 5-9, 10-19, >=20), EB-shrunk toward NCAAB global with K_GP=100."],
        ["GLOBAL_PLATT", "Reference", "Global 2-parameter logistic Platt on logit(mid), fit walk-forward."],
        ["RAW_FAIR", "Reference", "Raw real-vig fair/mid probability (F3 mid)."],
        ["RAW_ASK", "Reference", "Raw real-vig consensus ask (historical proxy) or real Kalshi ask (F3)."],
    ]
    L.append(md_table(["Variant", "Origin / audit tie", "Definition"], variant_rows))
    L.append("")
    L.append("Near-miss definition: main line is the line whose side-YES mid/fair is closest to 0.5 in each ladder; near-miss rungs are the adjacent line(s) in sorted unique line order; the inverse side is the same ticker/line with side `no`. F3 ladders are keyed by player_n for props, spread team parsed from `yes_sub_title` before \" wins\" for spreads, and game for totals/moneyline; historical ladders by player_key or game/market.")
    L.append("")
    L.append("## Ladder role counts (pregame panel)")
    L.append("")
    role_rows = []
    for src, per in bench["role_counts"].items():
        for sp, d in per.items():
            role_rows.append([src, sp, fint(d["n"]), fint(d["main"]), fint(d["near_miss"]), fint(d["far_alt"])])
    L.append(md_table(["Panel", "Sport", "Rows", "Main", "Near-miss", "Far alt"], role_rows))
    L.append("")
    L.append(
        f"Ladder monotonicity diagnostics (pre-fix): historical {fint(bench['iso_diag']['hist']['monotonicity_violations'])}/"
        f"{fint(bench['iso_diag']['hist']['adjacent_pairs'])} adjacent pairs violated ({fnum(bench['iso_diag']['hist']['violation_rate'],4,True)}); "
        f"F3 {fint(bench['iso_diag']['f3']['monotonicity_violations'])}/{fint(bench['iso_diag']['f3']['adjacent_pairs'])} "
        f"({fnum(bench['iso_diag']['f3']['violation_rate'],4,True)}). LADDER_ISO_COHERENCE changed "
        f"{fint(bench['iso_change']['hist_rows_changed'])} historical rows and {fint(bench['iso_change']['f3_rows_changed'])} F3 rows. "
        f"Note historical NBA/NCAAB panels contain only main rungs (no alternate lines), so historical near-miss cells come from NFL/NHL; F3 has rich multi-rung NBA/NCAAB ladders."
    )
    L.append("")
    L.append("## Near-miss lines and inverse-side diagnostics (OOS)")
    L.append("")
    near_rows = []
    for _, r in near.iterrows():
        near_rows.append([
            r["protocol"], r["subset"], fint(r["n"]), fint(r["n_dates"]), fint(r["n_gids"]),
            fnum(r["hit_rate"], 4), fnum(r["mean_fair"], 4), fnum(r["mean_ask"], 4),
            fnum(r["hit_minus_fair"], 5), fnum(r["brier_raw_fair"], 5),
            fnum(r["ece_raw_fair"], 5), fnum(r["roi_post_fee_all"], 4),
        ])
    L.append(md_table(["Protocol", "Subset", "n", "Dates", "Games", "Hit", "Mean fair", "Mean ask",
                       "Hit-fair", "Brier raw fair", "ECE raw fair", "ROI post-fee all"], near_rows))
    L.append("")
    L.append("Near-miss/inverse-side readout: F3 OOS near-miss YES hit-minus-fair is "
             f"{fnum(near_f3[near_f3.subset=='near_miss_yes']['hit_minus_fair'].iloc[0],4)} and near-miss NO is "
             f"{fnum(near_f3[near_f3.subset=='near_miss_no']['hit_minus_fair'].iloc[0],4)}; "
             f"near-miss YES all-bet ROI post-fee is {fnum(near_f3[near_f3.subset=='near_miss_yes']['roi_post_fee_all'].iloc[0])} "
             f"vs near-miss NO {fnum(near_f3[near_f3.subset=='near_miss_no']['roi_post_fee_all'].iloc[0])}. "
             "Both sides lose after fees, so there is no exploitable inverse-side bias in the F3 real-ask holdout.")
    L.append("")
    L.append("## Calibration results — all subsets (OOS / walk-forward)")
    L.append("")
    headers = ["Variant", "n", "Dates", "Hit", "Mean p", "Mean fair", "Mean ask", "Brier", "Log loss", "ECE",
               "Cal slope", "Skill vs fair", "Skill vs ask", "ROI post-fee all"]
    for proto, title in [("hist_oos", "Historical walk-forward OOS (real-vig; ask is proxy)"),
                         ("f3_oos", "F3 Design-B OOS (real Kalshi asks)"),
                         ("f3_priorfit", "F3 zero-refit prior-fit (real Kalshi asks)")]:
        L.append(f"### {title}")
        L.append("")
        rows = []
        for r in cal_tables[proto]:
            rows.append([
                r["variant"], fint(r["n"]), fint(r["n_dates"]), fnum(r["hit_rate"], 4), fnum(r["mean_p"], 4),
                fnum(r["mean_fair"], 4), fnum(r["mean_ask"], 4), fnum(r["brier"], 5), fnum(r["log_loss"], 5),
                fnum(r["ece_10bin"], 5), fnum(r["cal_slope"], 4), fnum(r["brier_skill_vs_fair"], 5),
                fnum(r["brier_skill_vs_ask"], 5), fnum(r["roi_post_fee_all"], 4),
            ])
        L.append(md_table(headers, rows))
        L.append("")
    L.append("### Near-miss subsets calibration (all protocols)")
    L.append("")
    rows = []
    for _, r in cal_nm.iterrows():
        rows.append([
            r["protocol"], r["subset"], r["variant"], fint(r["n"]), fnum(r["hit_rate"], 4),
            fnum(r["mean_p"], 4), fnum(r["brier"], 5), fnum(r["log_loss"], 5),
            fnum(r["ece_10bin"], 5), fnum(r["brier_skill_vs_fair"], 5), fnum(r["roi_post_fee_all"], 4),
        ])
    L.append(md_table(["Protocol", "Subset", "Variant", "n", "Hit", "Mean p", "Brier", "Log loss",
                       "ECE", "Skill vs fair", "ROI post-fee all"], rows))
    L.append("")
    L.append("## Paired deltas and multiple-testing ledger")
    L.append("")
    L.append(
        f"Ledger rows: **{len(ledger)}** ({len(cal_led)} calibration tests, {len(roi_led)} take-rule ROI tests); "
        f"variants covered: GLOBAL_PLATT (reference) plus 5 new variants. BH q<=0.05 rows: {int((ledger['q_bh']<=0.05).sum())}; "
        f"Holm p<=0.05 rows: {int((ledger['p_holm']<=0.05).sum())}; minimum p: {fnum(ledger['p_value'].min(), 6)}; "
        f"minimum BH q: {fnum(ledger['q_bh'].min(), 6)}. Paired deltas use game-cluster and date-cluster bootstrap (B=300, seed 20261228); "
        "ROI uses one-sided p(ROI<=0); BH/Holm cover all ledger rows including references."
    )
    L.append("")
    L.append(f"Beneficial calibration survivor rows (negative delta, both game/date 95% CIs below 0, BH q<=0.05, Holm p<=0.05): **{len(ben)}**; "
             f"harmful survivor rows (positive delta, BH q<=0.05, Holm p<=0.05): **{harm.shape[0]}**; "
             f"take-rule ROI survivors (positive, date CI>0, p<=0.05, q<=0.05): **{len(roi_surv)}**.")
    L.append("")
    L.append("All beneficial calibration survivor rows (all are economically negligible):")
    L.append("")
    ben_rows = []
    for _, r in ben.sort_values(["protocol", "variant", "subset", "metric", "baseline"]).iterrows():
        ben_rows.append([
            r["protocol"], r["variant"], r["subset"], r["metric"], r["baseline"],
            fnum(r["estimate"], 6), fnum(r["ci_game_hi"], 6), fnum(r["ci_date_hi"], 6),
            fnum(r["q_bh"], 4), fint(r["n_dates"]),
        ])
    L.append(md_table(["Protocol", "Variant", "Subset", "Metric", "Baseline", "Estimate", "CI game hi",
                       "CI date hi", "BH q", "Dates"], ben_rows))
    L.append("")
    L.append("Largest harmful calibration survivors:")
    L.append("")
    harm_rows = []
    for _, r in harm.sort_values("estimate", ascending=False).head(12).iterrows():
        harm_rows.append([
            r["protocol"], r["variant"], r["subset"], r["metric"], r["baseline"],
            fnum(r["estimate"], 6), fnum(r["q_bh"], 4), fint(r["n_dates"]),
        ])
    L.append(md_table(["Protocol", "Variant", "Subset", "Metric", "Baseline", "Estimate", "BH q", "Dates"], harm_rows))
    L.append("")
    L.append("### Take-rule ROI at ask (p > ask + exact fee)")
    L.append("")
    roi_rows = []
    for _, r in roi_led.sort_values(["protocol", "estimate"], ascending=[True, False]).iterrows():
        roi_rows.append([
            r["protocol"], r["variant"], r["subset"], fint(r["n"]), fnum(r["take_share"], 4),
            fnum(r["estimate"], 5), fnum(r["ci_date_lo"], 5), fnum(r["ci_date_hi"], 5),
            fnum(r["roi_pre_fee_take"], 5), fnum(r["p_value"], 4), fnum(r["q_bh"], 4),
        ])
    L.append(md_table(["Protocol", "Variant", "Subset", "n take", "Take share", "ROI post-fee",
                       "CI date lo", "CI date hi", "ROI pre-fee", "p(<=0)", "BH q"], roi_rows))
    L.append("")
    L.append(f"F3 OOS take-rule ROI is negative in every cell (max {fnum(roi_f3_oos['estimate'].max())}); "
             f"F3 prior-fit take-rule ROI is negative in every cell (max {fnum(roi_f3_prior['estimate'].max())}); "
             f"historical real-vig proxy take cells are negative (max {fnum(roi_hist['estimate'].max())}). "
             "No take cell becomes positive after exact fee.")
    L.append("")
    L.append("## Frozen evaluator logging")
    L.append("")
    L.append(f"`frozen_evaluator.py eval` was called for 5 new variants x all eligible protocol/subsets (n>=50): "
             f"**{frozen['calls']} calls**, **{int((frows['status']=='crash').sum())} crashes**, all "
             f"{len(frows)} logged with status `discard` and label_sanity `OK` into `experiment_log.jsonl` "
             f"(study_id {STUDY}, family {FAMILY}). Brier/ROI were recomputed from the raw OOS prediction rows; "
             "the evaluator's market baseline is the ask price (including vig), so its `brier_skill_vs_market` is not a fair-price skill score.")
    L.append("")
    fr_rows = []
    for _, r in fr_key.iterrows():
        fr_rows.append([
            r["variant"], r["subset"], fint(r["n"]), fnum(r["brier"], 5), fnum(r["roi_pre_fee"], 5),
            fnum(r["roi_post_fee"], 5), fnum(r["p_value_roi_post_fee_le0"], 4),
            fnum(r["brier_skill_vs_market"], 6), r["label_sanity"], r["status"],
        ])
    L.append(md_table(["F3 OOS all — variant", "Subset", "n", "Brier", "ROI pre-fee", "ROI post-fee",
                       "p(ROI<=0)", "Brier skill vs ask", "Label sanity", "Status"], fr_rows))
    L.append("")
    L.append("## Blind recomputation check")
    L.append("")
    L.append(
        f"Primary canonical cell: **{blind.get('primary_variant')} / {blind.get('primary_protocol')} / {blind.get('primary_subset')}** "
        f"(temporary prediction CSV deleted after the check). Summary of frozen claims: n={fint(bl_claims.get('n'))}, "
        f"Brier={fnum(bl_claims.get('brier'), 6)}, log_loss={fnum(bl_claims.get('log_loss'), 6)}, "
        f"ROI post-fee={fnum(bl_claims.get('roi_post_fee'), 6)}, ECE={fnum(bl_claims.get('ece_10bin'), 6)}. "
        f"`blind_recompute.py` result: **{bl.get('result')}** (reproduction_ok={bl.get('reproduction_ok')}; "
        f"label_sanity={bl.get('label_sanity')}; split={bl.get('split',{}).get('status')}; "
        f"promotion_edge={bl.get('promotion_edge')}, brier_skill_vs_market={fnum(bl.get('brier_skill_vs_market'), 6)}; "
        f"all {len(bl.get('comparisons', []))} numeric claims matched within tolerance). "
        "The PROMOTE_OK label is a reproduction-gate result, not an economic-edge verdict: promotion_edge compares against the "
        "ask price baseline that contains vig (raw ask Brier 0.128694 vs model 0.128585), while versus raw fair the same predictions "
        "do not beat the market (F3 OOS all skill vs fair is negative) and post-fee ROI is deeply negative. Study verdict stays NO EDGE."
    )
    L.append("")
    L.append("## Leakage and guardrail checks")
    L.append("")
    leak = bench["leakage_checks"]
    check_rows = [
        ["Cutoff 2026-12-26", f"hist_max_date={leak['hist_max_date']}; f3_max_date={leak['f3_max_date']}"],
        ["Chronological splits", f"hist_train_after_test={leak['hist_train_after_test']}; f3_train_after_test={leak['f3_train_after_test']}; priorfit_train_after_test={leak['priorfit_train_after_test']}"],
        ["ID separation", f"zero_gid_overlap_hist={leak['zero_gid_overlap_hist']}; zero_gid_overlap_f3={leak['zero_gid_overlap_f3']}"],
        ["Causal variants", f"player_prior_strictly_earlier_dates={leak['player_prior_strictly_earlier_dates']}; ladder_iso_uses_outcome={leak['ladder_iso_uses_outcome']}"],
        ["Synthetic ask ban", f"synthetic_translated_main_fair_rows_used={leak['synthetic_translated_main_fair_rows_used']}"],
        ["Real asks F3 / maker", f"real_kalshi_asks_f3={leak['real_kalshi_asks_f3']}; maker_roi_claims={leak['maker_roi_claims']}"],
        ["SQLite / live changes", f"sqlite_opened={leak['sqlite_opened']}; no live model edits; no bets/orders; no git commit/push"],
        ["F3 ET date verification", f"slate_date matches America/New_York date from game_start_utc: {build_audit['f3_et_date_match_from_game_start_utc']}"],
    ]
    L.append(md_table(["Check", "Result"], check_rows))
    L.append("")
    L.append("## Artifacts and disk hygiene")
    L.append("")
    L.append("Compact artifacts kept in `research/freebuff_runs/fbq_fs_20261228_1733_0024_work/`:")
    L.append("")
    art_rows = [
        ["build_inputs.py", "Input build script (DuckDB read-only, compact real-vig and F3 inputs)"],
        ["build_inputs_summary.json", "Input coverage, source counts, ET audit"],
        ["bench_agent37.py", "Agent37 bench script (5 new variants, roles, folds, ledger)"],
        ["bench_results.json", "Coverage, split audits, leakage checks, ledger counts and survivors"],
        ["calibration_summary.csv", "All calibration metrics by protocol/variant/subset"],
        ["multiple_testing_ledger.csv", "All 318 paired calibration/ROI tests with BH/Holm"],
        ["near_miss_diagnostics.csv", "Near-miss/inverse-side raw hit, fair/ask, Brier, ECE, ROI"],
        ["finalize_eval.py", "Frozen evaluator + blind recompute driver"],
        ["frozen_eval_summary.json", "58 frozen_evaluator eval rows (status discard, label OK)"],
        ["blind_recompute_summary.json", "Blind recomputation result and claim comparisons"],
        ["make_report.py", "Report/JSON generation script"],
    ]
    L.append(md_table(["Artifact", "Purpose"], art_rows))
    L.append("")
    L.append("Report files: `research/freebuff_runs/FBQ-FS-20261228-1733-0024_calibration_probability_models.md` and `research/freebuff_runs/FBQ-FS-20261228-1733-0024_calibration_probability_models.json`. "
             "Shared inputs referenced: `research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet` and `research/freebuff_runs/fbq880_work/f3_panel.parquet`. "
             "Log: `research/freebuff_runs/experiment_log.jsonl`. "
             "Intermediate raw prediction parquet/CSV dumps (hist_oos, f3_oos, f3_priorfit, temporary frozen/blind prediction CSVs) were deleted after frozen_evaluator and blind_recompute finished; shared input parquets and other studies' files were not touched.")
    L.append("")
    L.append("## Six-line summary")
    L.append("")
    six = [
        "1. Verdict: NO EDGE (EDGE=False, DEPLOYABLE FIX=False) for calibration_probability_models across ALL sports; no fee-adjusted taker ROI edge and no robust F3 OOS calibration improvement.",
        f"2. Tested 5 new walk-forward variants (WING_SPECTRUM_PLATT, NEARMISS_INVERSE_EB, LADDER_ISO_COHERENCE, PLAYER_REL_EB, NCAAB_EARLY_GP_EB) plus RAW_FAIR, RAW_ASK and GLOBAL_PLATT references; 318 ledger rows (292 calibration, 26 take-rule ROI) with BH/Holm.",
        f"3. OOS evidence: {fint(near_hist.loc[near_hist.subset=='all','n'].iloc[0])} historical real-vig OOS rows (2024-25/2025-26) + {fint(raw_f3['n'])} F3 Dec-2026 real-ask OOS rows (17 ET dates, 719 games) + {fint(near[near.protocol=='f3_priorfit'].loc[near[near.protocol=='f3_priorfit'].subset=='all','n'].iloc[0])} F3 zero-refit rows (21 dates).",
        f"4. Calibration: NEARMISS_INVERSE_EB has a tiny significant historical Brier gain ({fnum(near_brier_min)} vs fair) and LADDER_ISO a smaller one ({fnum(ladder_brier_min)}), but F3 OOS gains are within ±0.00005 and PLAYER_REL_EB is harmful on near-miss rungs (+{fnum(harm_player_brier, 4)} Brier).",
        f"5. Near-miss/inverse side: F3 OOS near_miss_yes hit-fair {fnum(near_f3[near_f3.subset=='near_miss_yes']['hit_minus_fair'].iloc[0],4)} vs near_miss_no {fnum(near_f3[near_f3.subset=='near_miss_no']['hit_minus_fair'].iloc[0],4)}; all-bet ROI post-fee {fnum(near_f3[near_f3.subset=='near_miss_yes']['roi_post_fee_all'].iloc[0])} / {fnum(near_f3[near_f3.subset=='near_miss_no']['roi_post_fee_all'].iloc[0])}; 0/{len(roi_led)} take-rule ROI survivors.",
        "6. Guardrails: cutoff <=2026-12-26, ET slate_date joins with 21-date / 60,191-leg F3 gate, synthetic translated_main_fair 0 used, real Kalshi asks for F3, taker-only exact fee (no maker claim), no SQLite/live edits/bets, raw prediction dumps deleted; report paths not git-tracked.",
    ]
    for s in six:
        L.append(s)
    L.append("")
    REPORT_MD.write_text("\n".join(L))

    # JSON report
    report = {
        "study_id": STUDY, "family": FAMILY, "sport_scope": "ALL", "data_cutoff": "2026-12-26",
        "verdict": "NO EDGE", "EDGE": False, "DEPLOYABLE_FIX": False,
        "headline": {
            "summary": "No fee-adjusted taker ROI edge and no robust F3 OOS real-ask calibration improvement; historical gains are tiny and not deployable.",
            "f3_oos_n": int(raw_f3["n"]), "f3_oos_dates": int(raw_f3["n_dates"]), "f3_oos_games": int(raw_f3["n_gids"]),
            "f3_oos_brier": float(raw_f3["brier"]), "f3_oos_brier_skill_vs_fair": 0.0,
            "f3_oos_all_bet_roi_post_fee": float(raw_f3["roi_post_fee_all"]),
            "f3_oos_best_take": clean(best_f3_take.to_dict()),
            "f3_priorfit_best_take": clean(best_prior_take.to_dict()),
            "max_beneficial_brier_delta": float(max_ben_brier),
            "n_f3_oos_calibration_survivors": int(n_f3_ben),
            "n_beneficial_calibration_survivors": int(len(ben)),
            "n_harmful_calibration_survivors": int(len(harm)),
            "n_roi_take_tests": int(len(roi_led)),
            "n_roi_survivors": int(len(roi_surv)),
            "n_f3_oos_take_tests": int(len(roi_f3_oos)),
            "n_f3_oos_take_survivors": 0,
        },
        "variants_new": bench["variants_new"], "references": bench["references"],
        "coverage": bench["coverage"], "role_counts": bench["role_counts"],
        "iso_diag": bench["iso_diag"], "iso_change": bench["iso_change"],
        "player_diag": bench["player_diag"],
        "split_audits": bench["split_audits"], "leakage_checks": bench["leakage_checks"],
        "near_miss_diagnostics": clean(near.to_dict("records")),
        "calibration_all": clean({k: v for k, v in cal_tables.items()}),
        "calibration_near_miss": clean(cal_nm.to_dict("records")),
        "ledger_summary": {
            "n_rows": int(len(ledger)), "n_calibration": int(len(cal_led)), "n_roi_take": int(len(roi_led)),
            "n_q_bh_le_005": int((ledger["q_bh"] <= 0.05).sum()),
            "n_p_holm_le_005": int((ledger["p_holm"] <= 0.05).sum()),
            "min_p_value": float(ledger["p_value"].min()), "min_q_bh": float(ledger["q_bh"].min()),
            "n_beneficial_calibration_survivors": int(len(ben)),
            "n_harmful_calibration_survivors": int(len(harm)),
            "n_roi_take_survivors": int(len(roi_surv)),
            "beneficial_calibration_survivors": clean(ben.to_dict("records")),
            "top_harmful_calibration_survivors": clean(harm.sort_values("estimate", ascending=False).head(12).to_dict("records")),
            "roi_take_cells": clean(roi_led.to_dict("records")),
        },
        "frozen_eval": clean({
            "calls": frozen["calls"], "rows": frows.to_dict("records"),
            "n_ok": int((frows["status"] != "crash").sum()),
            "n_crash": int((frows["status"] == "crash").sum()),
            "all_status_discard": bool((frows["status"] == "discard").all()) if len(frows) else False,
            "all_label_sanity_ok": bool((frows["label_sanity"] == "OK").all()) if len(frows) else False,
        }),
        "blind_recompute": clean({
            "primary_variant": blind.get("primary_variant"), "primary_protocol": blind.get("primary_protocol"),
            "primary_subset": blind.get("primary_subset"), "claims": bl_claims,
            "result": bl.get("result"), "reproduction_ok": bl.get("reproduction_ok"),
            "promotion_edge": bl.get("promotion_edge"),
            "brier_skill_vs_market": bl.get("brier_skill_vs_market"),
            "split": bl.get("split"), "label_sanity": bl.get("label_sanity"),
            "n_comparisons": len(bl.get("comparisons", [])),
            "all_comparisons_match": bool(all(c.get("status") == "MATCH" for c in bl.get("comparisons", []))),
            "note": "PROMOTE_OK is reproduction only; market baseline is ask with vig; vs fair skill is negative and ROI post-fee negative. verdict stays NO EDGE.",
        }),
        "guardrails": {
            "synthetic_translated_main_fair_rows_used": 0,
            "f3_real_kalshi_asks": True,
            "f3_et_gate": {"dates": bench["coverage"]["f3_dates"], "legs": bench["coverage"]["f3_rows"],
                           "dates_ge_15": bench["coverage"]["f3_et_gate_dates_ge15"],
                           "legs_ge_23k": bench["coverage"]["f3_et_gate_legs_ge23k"]},
            "et_date_match_rate": build_audit["f3_et_date_match_from_game_start_utc"],
            "taker_only_exact_fee": True, "maker_roi_claims": 0, "maker_simulator_required": False,
            "sqlite_opened": False, "live_models_edited": False, "bets_orders_placed": False,
            "git_commit_or_push": False, "new_files_only_under": "research/freebuff_runs/",
            "no_overwrite_guard_checked": True,
            "raw_prediction_dumps_deleted": True,
            "compute_offload": "Agent37 run-batch (numpy/pandas/scikit-learn/pyarrow); local lightweight frozen/blind/report only",
        },
        "artifacts": {
            "work_dir": "research/freebuff_runs/fbq_fs_20261228_1733_0024_work",
            "kept_files": ["build_inputs.py", "build_inputs_summary.json", "bench_agent37.py",
                           "bench_results.json", "calibration_summary.csv", "multiple_testing_ledger.csv",
                           "near_miss_diagnostics.csv", "finalize_eval.py", "frozen_eval_summary.json",
                           "blind_recompute_summary.json", "make_report.py"],
            "report_md": f"research/freebuff_runs/{STUDY}_{FAMILY}.md",
            "report_json": f"research/freebuff_runs/{STUDY}_{FAMILY}.json",
            "shared_inputs": ["research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet",
                              "research/freebuff_runs/fbq880_work/f3_panel.parquet"],
            "experiment_log": "research/freebuff_runs/experiment_log.jsonl",
        },
        "six_line_summary": six,
    }
    json.dump(clean(report), open(REPORT_JSON, "w"), indent=2)
    print("wrote", REPORT_MD, REPORT_JSON)


if __name__ == "__main__":
    main()
