#!/usr/bin/env python3
"""Write the final markdown report for FBQ-FS-20261229-1856-0143 (matchup_dominant_side, ALL).

Reads only the study's own compact JSON/CSV outputs and writes the report in
research/freebuff_runs/. Refuses to overwrite a git-tracked report.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
WORK = RUN / "fbq_fs_20261229_1856_0143_work"
STUDY_ID = "FBQ-FS-20261229-1856-0143"
TARGET = RUN / f"{STUDY_ID}_matchup_dominant_side.md"


def pct(x, d=2):
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if not np.isfinite(x):
        return "n/a"
    return f"{x * 100:.{d}f}%"


def num(x, d=4):
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if not np.isfinite(x):
        return "n/a"
    return f"{x:.{d}f}"


def pfmt(x):
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if not np.isfinite(x):
        return "n/a"
    if x == 0:
        return "0"
    if abs(x) < 1e-3:
        return f"{x:.2e}"
    return f"{x:.4f}"


def table(headers, rows):
    out = ["| " + " | ".join(str(h) for h in headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def main():
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                              str(TARGET.relative_to(ROOT))], capture_output=True, text=True)
    if tracked.returncode == 0:
        raise SystemExit(f"REFUSING to overwrite git-tracked report: {TARGET}")

    r = json.loads((RUN / f"{STUDY_ID}_results.json").read_text())
    cov = json.loads((WORK / "coverage_audit.json").read_text())
    lev = json.loads((WORK / "leakage_check.json").read_text())
    ev = json.loads((RUN / f"{STUDY_ID}_eval_primary.json").read_text())["metrics"]
    br = json.loads((RUN / f"{STUDY_ID}_blind_recompute.json").read_text())
    mf = json.loads((WORK / "multiplicity_frozen.json").read_text())
    fs = pd.read_csv(WORK / "frozen_eval_summary.csv")
    cal = pd.read_csv(WORK / "calibration.csv")
    led = pd.read_csv(RUN / f"{STUDY_ID}_multiple_testing_ledger.csv")

    prim = r["primary"]
    mt = r["multiple_testing"]
    frag = r["fragile_candidate_cells_failing_binomial_guard"]
    diag = r["near_miss_outcome_diagnostic"]
    q = cov["quote_time_log"]
    qd = q.get("pregame_game_markets_le_max_date", q)
    rj = cov["results_jsonl"]
    ep = cov["entry_panel"]
    sp = cov["study_panel"]
    families = pd.DataFrame(r["family_summary"])
    key_rows = r["key_all_sport_cells"]

    f0 = frag[0] if frag else {}
    n_fail_latest = int((fs["rc"] != 0).sum())
    label_counts = fs["label_sanity"].value_counts().to_dict()

    L = []
    L.append(f"# {STUDY_ID} — matchup_dominant_side (focus sport: ALL)")
    L.append("")
    L.append(f"**Verdict: NO DEPLOYABLE EDGE** (EDGE=False, DEPLOYABLE_FIX=False) · confidence: medium against a robust edge on the available 20-date Dec-2026 sample; one fragile mechanical pass is flagged but fails the binomial guard.")
    L.append("")
    L.append(f"- Study: `{STUDY_ID}` · family: `{r['family']}` · focus sport: `{r['focus_sport']}` · generated UTC: `{r['generated_utc']}`")
    L.append(f"- Data cutoff: ET `{r['split']['full']}` with all fits/labels dated **<= 2026-12-26**; fixed split fit <= {r['split']['fit_end']}, late OOS >= {r['split']['test_start']}.")
    L.append(f"- Primary predeclared variant: `{prim['variant_id']}` — walk-forward Ridge model-dominant side moneyline YES (dominant team's own Kalshi ML ticker; real `yes_ask`; exact taker fee; flat $1 stake).")
    L.append(f"- Primary result: n={prim['n']}, {prim['n_dates']} ET dates, hit={pct(prim['hit'])}, mean ask={num(prim['mean_ask'],4)}, ROI post-fee **{pct(prim['roi'])}** (fit {pct(prim['roi_fit'])}, late OOS {pct(prim['roi_late'])}, n_late={prim['n_late']}), date-cluster p={pfmt(prim['p'])}, global BH q={pfmt(prim['q_bh'])}, Holm={pfmt(prim['holm'])}.")
    L.append(f"- Calibration / blind gate: model Brier {num(ev['brier'],5)} vs market ask/mid {num(ev['brier_market'],5)} (Brier skill vs market **{num(ev['brier_skill_vs_market'],5)}**); blind_recompute result **{br.get('result')}**, promotion_edge **{br.get('promotion_edge')}**, reproduction_ok **{br.get('reproduction_ok')}**.")
    L.append(f"- Multiple-testing ledger: **{mt['n_all_ledger_rows']} rows** total = **{mt['n_formal_cells']} formal cells** ({mt['n_formal_with_p']} with a testable p-value; {mt['n_diagnostic_rows']} post-game diagnostic rows marked formal=False). **{mt['n_certified']} certified** after the binomial guard; **{mt['n_certified_mechanical']} mechanical passes**, both duplicate views of the same 64-row NCAAB 95–99c favorite ML subset, fail the guard.")
    L.append(f"- Official frozen log: rows_in_scope={mf.get('rows_in_scope')} (one retry), variants_tried={mf.get('variants_tried')}, status_counts={mf.get('status_counts')}; no `keep` variant.")
    L.append("")

    # 1 Data
    L.append("## 1. Data, coverage, and guardrails")
    L.append("")
    L.append(f"- **F3 coverage gate** (`quote_time_log` pregame game markets <= 2026-12-26, ET dates): **{qd['n_et_dates']} ET dates** ({qd['d0']}..{qd['d1']}), **{qd['n_legs']:,} legs**, **{qd['n_tickers']:,} tickers**, {qd['n_games']:,} games, {qd['n_rows']:,} rows; gate 15+ dates / 23k+ legs = **{cov['gate_15_dates_23k_legs']}**. ET date came from `game_start_utc` converted to `America/New_York`; no raw UTC `[:10]` slice.")
    L.append(f"- `results.jsonl`: {rj['n_rows']:,} rows, {rj['n_settled_rows']:,} settled, {rj['n_unique_tickers']:,} unique tickers, {rj['n_settled_dec_le_cutoff']:,} settled rows in Dec 2026 <= cutoff; settled date min/max {rj['settled_date_min']}..{rj['settled_date_max']} (Dec <= cutoff dates: {len(rj['settled_dates_dec_le_cutoff'])}).")
    L.append(f"- Entry panel (`{cov['entry_panel']['path']}`): {ep['n_rows']:,} rows, {ep['n_graded']:,} graded, {ep['n_et_dates']} ET dates {ep['et_date_min']}..{ep['et_date_max']}; by sport: {ep['by_sport']}. One T-60 snapshot per game (10 < minutes_to_tip <= 120, bid-ask width <= 5c); real Kalshi yes/no bid/ask.")
    L.append(f"- Study panel (`{sp['path']}`) + games (`{sp['games_path']}`): {sp['n_rows']:,} panel rows ({sp['n_graded']:,} graded), {sp['n_game_keys']} game_keys, {sp['n_et_dates']} ET dates {sp['et_date_min']}..{sp['et_date_max']}; market types {sp['market_type_counts']}; two-team games {sp['n_two_team_games']}, model_ok games {sp['n_model_ok_games']}. Extra one-team spread-only NCAAB games excluded: {sp['one_team_side_games_excluded_from_favorite_model']} games / {sp['one_team_side_rows']} rows ({sp['one_team_side_rows_graded']} graded).")
    L.append("- **Guardrails:** research only; no bets/orders/trading APIs; no live model edits (`game_model.py`, `picks.py`); no git commit/push; **no SQLite/DB opened** (`sqlite_opened=False`); real Kalshi entry asks only; `translated_main_fair` columns present = `[]`; **no synthetic-ask ROI claims**; taker-only (no maker claim, no maker simulator needed); all new files under `research/freebuff_runs/`.")
    L.append("")

    # 2 Leakage
    L.append("## 2. Leakage checks")
    L.append("")
    lrows = [
        ["Entry rows with ET slate-date conversion mismatch", f"{lev['et_date_conversion_mismatch_rows']} / {lev['et_rows_checked']}"],
        ["Entry/panel rows dated after 2026-12-26", f"{lev['entry_rows_after_max_date']} / {lev['panel_rows_after_max_date']}"],
        ["Games vs panel slate-date join mismatches", f"{lev['games_vs_panel_sd_join_mismatches']} / {lev['games_vs_panel_sd_join_rows_checked']}"],
        ["Bad ask rows / bad bid-ask rows", f"{lev['bad_ask_rows']} / {lev['bad_bidask_rows']}"],
        ["Max spot spread", num(lev["max_spot_spread"], 4)],
        ["Synthetic ask used / translated columns present", f"{lev['synthetic_ask_used']} / {lev['translated_main_fair_columns_present']}"],
        ["Model training date violations (model_train_max_date >= slate date)", f"{lev['model_train_date_violations']} / {lev['model_train_rows_checked']}"],
        ["Prior-feature date violations (h/a prev date or prev_date_fav >= slate date)", f"{lev['prior_feature_date_violations']} / {lev['prior_feature_pairs_checked']}"],
        ["Label agreement: favorite main spread rung vs final scores", f"{pct(lev['label_agreement_main_spread_rung']['agreement'],3)} ({lev['label_agreement_main_spread_rung']['n_matched']} matched; {lev['label_agreement_main_spread_rung']['n_disagree']} disagree; {lev['label_agreement_main_spread_rung']['n_missing_score']} missing score)"],
        ["Label agreement: all spread rows vs final scores", f"{pct(lev['label_agreement_all_spread_rows']['agreement'],3)} ({lev['label_agreement_all_spread_rows']['n_matched']} matched; {lev['label_agreement_all_spread_rows']['n_missing_score']} missing score)"],
        ["Label agreement: moneyline rows vs final scores", f"{pct(lev['label_agreement_moneyline_rows']['agreement'],3)} ({lev['label_agreement_moneyline_rows']['n_matched']} matched; {lev['label_agreement_moneyline_rows']['n_missing_score']} missing score)"],
        ["Team-games history max ET date", str(lev["hist_team_games_max_date"])],
        ["Raw CBB file max ET date (converted UTC->ET); label lookups filtered <= cutoff", f"{lev['cbb_raw_max_date_after_utc_to_et']} raw; {lev['cbb_label_check_rows_le_cutoff']:,} label rows used <= cutoff"],
    ]
    L.append(table(["Check", "Result"], lrows))
    L.append("")
    L.append(f"- Walk-forward model: per-sport Ridge margin model refit for each slate date on strictly prior games; target home margin; features include prior l5/l10 margin, win, total, rest, b2b, prior game count, neutral. Model-train and prior-feature date violation counts are 0. Source-derived `games.parquet` / `panel.parquet` from `fbq_fs_20261229_1735_0119_work` were used read-only and re-audited in `{lev['study_id']}`.")
    L.append("- Note: the raw CBB source file has games dated after 2026-12-26 (max 2027-04-05 after UTC->ET). All label-score lookups and inherited rolling/model features were checked against the 2026-12-26 cutoff (0 violations; `model_train_max_date < slate date` for all 842 model games); only <= cutoff label rows were used.")
    L.append("")

    # 3 Methods
    L.append("## 3. Methods")
    L.append("")
    L.append("- **Walk-forward matchup dominant side:** per-sport Ridge margin model predicts home margin using strictly prior games; dominant team = predicted margin winner. Dominant-side ML YES = dominant team's own Kalshi moneyline ticker (real `yes_ask`). Dominant-side spread = on the favorite main spread rung: YES if model dominant team is the favorite, else NO (dog side); real selected-side ask. This fixes the object-dtype negation bug in the abandoned 0119 outline (`model_dom_is_fav` cast to bool before negation).")
    L.append("- **Cost model:** real Kalshi yes/no entry ask; taker fee exact `ceil(0.07 * C * P * (1-P) * 100)/100` with `C=1/ask` contracts for flat $1 stake; profit = `C*(hit-ask) - fee`; cost = `C*ask + fee`; ROI = sum(profit)/sum(cost). No maker fill assumption; no synthetic/zero-vig asks.")
    L.append("- **Inference:** ET-date cluster-robust t on per-row post-fee ROI (df = dates-1, two-sided); date-cluster and game-cluster bootstrap 95% CIs (B=1000 in analysis; B=2000 in frozen_evaluator); p_game also computed. Global BH q-values and Holm-adjusted p-values across all testable formal cells.")
    L.append("- **Promotion gate (predeclared):** formal ROI cell, n>=50, dates>=5, n_late>=20, full ROI>0, late ROI>0, global BH q<=0.05, Holm<=0.05; **plus binomial guard:** one-sided 95% Clopper-Pearson lower bound on hit rate must exceed the cost-weighted break-even hit rate. The guard prevents a zero-loss tiny sample from certifying on a degenerate date-cluster t statistic.")
    L.append("- **Variant battery:** 19 formal families, 414 formal cells: market favorite ML (ask bands, YES + inverse NO), favorite main spread (YES + inverse NO), near-miss ladder depth 1–2 and split depth 1/depth 2 (YES + inverse NO), favorite strength buckets, walk-forward model dominant ML (all/bands/edge thresholds), model dominant main spread (mixed side + inverse), model mismatch, model agree, model confidence, big predicted margin, prior l10 form dominant ML/spread (mixed + inverse), rest-advantage dominant ML (mixed + inverse), prior-game near-miss gap rules, plus fixed-split and date-by-date expanding walk-forward selectors. Every cell is in the multiple-testing ledger.")
    L.append("")

    # 4 Primary & calibration
    L.append("## 4. Primary variant and calibration")
    L.append("")
    prow = [
        ["n / dates / games", f"{prim['n']} / {prim['n_dates']} / {prim['n_games']}"],
        ["Hit / mean ask / mean mid", f"{pct(prim['hit'])} / {num(prim['mean_ask'],4)} / {num(prim['mean_mid'],4)}"],
        ["ROI post-fee full / fit<=12-12 / late>=12-13", f"{pct(prim['roi'])} / {pct(prim['roi_fit'])} (n={prim['n_fit']}) / {pct(prim['roi_late'])} (n={prim['n_late']})"],
        ["Date-cluster 95% CI / game-cluster 95% CI", f"[{pct(prim['ci_lo'])}, {pct(prim['ci_hi'])}] / [{pct(prim['ci_lo_game'])}, {pct(prim['ci_hi_game'])}]"],
        ["Date-cluster t / p / p_game", f"{num(prim['t_date'],3)} / {pfmt(prim['p'])} / {pfmt(prim['p_game'])}"],
        ["Global BH q / Holm", f"{pfmt(prim['q_bh'])} / {pfmt(prim['holm'])}"],
        ["Frozen eval Brier / Brier market / skill", f"{num(ev['brier'],5)} / {num(ev['brier_market'],5)} / {num(ev['brier_skill_vs_market'],5)}"],
        ["Frozen eval log-loss / ECE10 / label sanity", f"{num(ev['log_loss'],5)} / {num(ev['ece_10bin'],5)} / {ev['label_sanity']}"],
        ["Frozen eval ROI pre-fee / post-fee / boot p(ROI<=0)", f"{pct(ev['roi_pre_fee'],3)} / {pct(ev['roi_post_fee'],3)} / {num(ev['p_value_roi_post_fee_le0'],4)}"],
    ]
    L.append(table(["Primary `model_dom_ml_yes_all_all`", "Value"], prow))
    L.append("")
    mc = r["model_calibration"]["ALL"]
    mcs = r["model_calibration_spread"]["ALL"]
    crow = []
    for tag, obj in [("Model dominant ML", mc), ("Model dominant spread", mcs)]:
        for period in ["full", "test"]:
            if period not in obj:
                continue
            mm = obj[period]["model"]
            mk = obj[period]["market_mid"]
            crow.append([tag, period, mm["n"], pct(mm["hit"]), num(mm["mean_p"],4), pct(mm["bias_p"]),
                         num(mm["brier"],5), num(mk["brier"],5), num(obj[period]["brier_skill"],4),
                         num(mm["ece10"],4), num(mk["ece10"],4),
                         num(mm["cal_slope"],3), num(mk["cal_slope"],3)])
    L.append("**Calibration of model-dominant probabilities vs market mid (ALL sports):**")
    L.append("")
    L.append(table(["Model", "Period", "n", "Hit", "Mean model p", "Bias", "Model Brier", "Market Brier", "Brier skill", "Model ECE10", "Market ECE10", "Model slope", "Market slope"], crow))
    L.append("")
    L.append(f"- Model dominant ML is reasonably calibrated in level (ECE10 {num(mc['full']['model']['ece10'],4)}, slope {num(mc['full']['model']['cal_slope'],3)}) but **worse than market mid** on Brier ({num(mc['full']['model']['brier'],5)} vs {num(mc['full']['market_mid']['brier'],5)}, skill {num(mc['full']['brier_skill'],4)}); test-period skill {num(mc['test']['brier_skill'],4)}. It carries no incremental probability edge over the market.")
    L.append(f"- Model dominant spread probabilities are poorly calibrated (slope {num(mcs['full']['model']['cal_slope'],3)}, ECE10 {num(mcs['full']['model']['ece10'],4)}, Brier {num(mcs['full']['model']['brier'],5)} vs market {num(mcs['full']['market_mid']['brier'],5)}, skill {num(mcs['full']['brier_skill'],4)}). Market mid calibration by ask band and all tags is in `calibration.csv`.")
    psrows = []
    for sport in ["ALL", "NBA", "NCAAB", "NFL", "NHL"]:
        if sport not in r["model_calibration"]:
            continue
        o = r["model_calibration"][sport]
        if "full" not in o:
            continue
        mm, mk = o["full"]["model"], o["full"]["market_mid"]
        psrows.append([sport, mm["n"], pct(mm["hit"]), num(mm["brier"],5), num(mk["brier"],5), num(o["full"]["brier_skill"],4),
                       num(mm["cal_slope"],3), num(mm["ece10"],4), num(mk["ece10"],4)])
    L.append("")
    L.append("**Model dominant ML calibration by sport (full):**")
    L.append(table(["Sport", "n", "Hit", "Model Brier", "Market Brier", "Brier skill", "Model slope", "Model ECE10", "Market ECE10"], psrows))
    L.append("")

    # 5 Variant results
    L.append("## 5. Variant results (ALL-sport cells)")
    L.append("")
    srows = []
    for x in key_rows:
        srows.append([
            f"`{x['variant_id']}`", x["side"], x["n"], x["n_dates"], pct(x["hit"],1), num(x["mean_ask"],3),
            pct(x["roi"],2), pct(x["roi_fit"],2), pct(x["roi_late"],2), x["n_late"],
            pfmt(x["p"]), pfmt(x["q_bh"]), pfmt(x["holm"]),
            "Y" if x["certified_mechanical"] else "-", "Y" if x["certified"] else "-",
        ])
    L.append(table(["Variant", "Side", "n", "Dates", "Hit", "Mean ask", "ROI full", "ROI fit", "ROI late", "n_late", "p date", "q BH", "Holm", "Mech", "Cert"], srows))
    L.append("")
    L.append("Notes: `ROI full` is the aggregate post-fee return over all rows in the cell; `ROI fit` is <= 2026-12-12; `ROI late` is >= 2026-12-13. `Mech` = passes the mechanical ROI/multiplicity gate before the binomial guard; `Cert` = passes both. The only `Mech=Y` cells are the fragile 64/64 sharp-favorite candidate described below; no cell passes `Cert`.")
    L.append("")
    frows = []
    for _, row in families.iterrows():
        frows.append([row["family"], int(row["n_cells"]), int(row["n_nonempty"]), int(row["total_rows"]),
                      pct(row["best_roi"],2) if pd.notna(row["best_roi"]) else "n/a",
                      pfmt(row["best_p"]), int(row["n_certified_mechanical"]), int(row["n_certified"]), pfmt(row["min_q"])])
    L.append("**Family summary (formal cells only; diagnostic family excluded):**")
    L.append(table(["Family", "Cells", "Non-empty", "Total rows (with overlap)", "Best ROI", "Best p", "Mech pass", "Certified", "Min q BH"], frows))
    L.append("")
    L.append("The `Best ROI` column includes very small sub-cells; it is not evidence of an edge. Top positive cells with both full and late ROI positive (sorted by p) are shown next; most are tiny n<30 or fail multiplicity:")
    L.append("")
    trows = []
    for x in r["top_positive_full_and_late_roi"][:12]:
        trows.append([f"`{x['variant_id']}`", x["sport"], x["n"], x["n_dates"], pct(x["hit"],1), num(x["mean_ask"],3),
                      pct(x["roi"],2), pct(x["roi_late"],2), x["n_late"], pfmt(x["p"]), pfmt(x["q_bh"]), pfmt(x["holm"]),
                      "Y" if x["certified"] else "-"])
    L.append(table(["Variant", "Sport", "n", "Dates", "Hit", "Ask", "ROI", "ROI late", "n_late", "p", "q BH", "Holm", "Cert"], trows))
    L.append("")
    if frag:
        L.append(f"**Fragile mechanical pass (not deployable):** `{f0['variant_id']}` and its NCAAB duplicate `{frag[1]['variant_id'] if len(frag)>1 else ''}` are the same 64 rows (15 ET dates; 64/64 hits; mean ask {num(f0['mean_ask'],4)}; ROI {pct(f0['roi'])}; late ROI {pct(f0['roi_late'])}; p={pfmt(f0['p'])}; q={pfmt(f0['q_bh'])}; Holm={pfmt(f0['holm'])}). All 64 were NCAAB moneyline favorites priced 95–99c. Because there were zero losses, the date-cluster t statistic is degenerate; the one-sided 95% Clopper-Pearson hit-rate lower bound is {pct(f0['hit_lower_95'])}, below the cost-weighted break-even hit rate {pct(f0['mean_breakeven_hit'])}. It fails the binomial guard and stays a **watch-only fragile candidate**, not a certified edge.")
        L.append("")

    # 6 Near-miss
    L.append("## 6. Near-miss lines and inverse side")
    L.append("")
    near_ids = ["fav_spread_near_yes_all_all", "fav_spread_near_no_inverse_all_all",
                "fav_spread_near1_yes_all_all", "fav_spread_near1_no_inverse_all_all",
                "fav_spread_near2_yes_all_all", "fav_spread_near2_no_inverse_all_all",
                "prior_nearmiss_low_no_all", "prior_nearmiss_high_yes_all"]
    kd = {x["variant_id"]: x for x in key_rows}
    nrows = []
    for vid in near_ids:
        x = kd.get(vid)
        if not x:
            continue
        nrows.append([f"`{vid}`", x["side"], x["n"], x["n_dates"], pct(x["hit"],1), num(x["mean_ask"],3),
                      pct(x["roi"],2), pct(x["roi_fit"],2), pct(x["roi_late"],2), x["n_late"],
                      pfmt(x["p"]), pfmt(x["q_bh"]), pfmt(x["holm"])])
    L.append(table(["Near-miss variant (ALL)", "Side", "n", "Dates", "Hit", "Ask", "ROI", "ROI fit", "ROI late", "n_late", "p", "q BH", "Holm"], nrows))
    L.append("")
    L.append("- **Market near-miss ladder:** favorite near rungs (depth 1–2 adjacent to the main line) are priced too high after the exact ceil taker fee: YES ROI -8.33% (p=0.0046, q=0.106; depth1 YES -8.57%, depth2 YES -8.03%). Their inverse NO sides are still negative overall (-3.23% near all; depth1 NO -1.77%, depth2 NO -5.05%), though depth1 NO is +2.08% late (p=0.45, not significant).")
    L.append("- **Prior-game near-miss gap rules (pregame observable, prior games only):** prior favorite margin = today's line - 0.5 -> today NO: n=35, ROI +16.18% (p=0.34, q=0.79; late +34.88%, n=16) — too small/insignificant. Prior margin = line + 0.5 -> today YES: n=22, ROI -13.09% (p=0.30). No reliable signal.")
    L.append(f"- **Post-game near-miss outcome diagnostic (formal=False, NOT tradable, excluded from multiplicity):** {diag['n_near_miss_outcome']} / {diag['n_graded_fav_main_with_margin']} ({pct(diag['frac_near_miss_outcome'])}) graded favorite main-rung games landed exactly 0.5 from the main line; {diag['n_miss_by_0.5']} missed by 0.5 and {diag['n_cover_by_0.5']} covered by 0.5. Selecting the miss-by-0.5 subset *after* the game and buying NO shows hit {pct(diag['miss_by_05_inverse_no_hit_rate'])} and post-fee ROI {pct(diag['miss_by_05_inverse_no_roi_post_fee'])}; this is look-ahead selection for diagnostics only, not a strategy. Near-miss YES hit rate was {pct(diag['near_miss_yes_hit_rate'])}. By sport: " + "; ".join([f"{sp_}: {v['near_miss']}/{v['n']} ({pct(v['frac'])})" for sp_, v in diag["near_miss_by_sport"].items()]) + ".")
    L.append("")

    # 7 Selectors
    L.append("## 7. Walk-forward selectors")
    L.append("")
    sel_ids = ["wf_selector_fav_ml", "wf_selector_fav_spread", "wf_expanding_market", "wf_expanding_model"]
    selrows = []
    for vid in sel_ids:
        x = kd.get(vid)
        if not x:
            continue
        selrows.append([f"`{vid}`", x["n"], x["n_dates"], x["n_games"], pct(x["hit"],1), num(x["mean_ask"],3),
                        pct(x["roi"],2), pct(x["roi_fit"],2), pct(x["roi_late"],2), x["n_late"],
                        pfmt(x["p"]), pfmt(x["q_bh"]), pfmt(x["holm"])])
    L.append(table(["Selector (ALL)", "n", "Dates", "Games", "Hit", "Ask", "ROI", "ROI fit", "ROI late", "n_late", "p", "q BH", "Holm"], selrows))
    L.append("")
    L.append("- Fixed-split selectors choose the best fit-window cell (fit <= 2026-12-12, n>=25, positive fit ROI, at least one late row) and test it on late >= 2026-12-13; selected fav ML cell returns -9.98% late (n=98) and selected fav spread cell -24.86% (n=42).")
    L.append("- Date-by-date expanding selectors choose the best prior-dates-only cell (n_prior>=25, >=3 prior dates, prior ROI>0) for each test date after the first 5 ET dates. Market menu is -7.82% overall (late -24.86% over 42 rows from the final dates); model menu is +5.93% overall but only +0.05% in late >=12-13 (n=49), p=0.59, q=0.92, Holm=1.0. Full per-date selection logs are in `results.json` (`walkforward_expanding_selection_log`). None pass the gate.")
    L.append("")

    # 8 Multiplicity & frozen
    L.append("## 8. Multiple testing, frozen evaluation, and blind recompute")
    L.append("")
    L.append(f"- Our global ledger: {mt['n_formal_cells']} formal cells, {mt['n_formal_with_p']} with finite p; {mt['n_p_le_0.05_nominal']} nominal p<=0.05, {mt['n_q_bh_le_0.05']} q_BH<=0.05, {mt['n_holm_le_0.05']} Holm<=0.05; {mt['n_certified_mechanical']} mechanical passes; **{mt['n_certified']} certified**. Min q_BH {pfmt(mt['min_q_bh'])} and min Holm {pfmt(mt['min_holm'])} belong to the fragile 64-row sharp-favorite pair; the significant inverse-edge cells are negative ROI (betting against them loses after fees). No positive cell passes both multiplicity and the binomial guard.")
    L.append(f"- Official `frozen_evaluator.py multiplicity --study-id {STUDY_ID} --scope study`: rows_in_scope={mf.get('rows_in_scope')} (one retry of a label-sanity false positive), variants_tried={mf.get('variants_tried')}, status_counts={mf.get('status_counts')}, bonferroni_threshold={pfmt(mf.get('bonferroni_threshold'))}, no `keep` variant.")
    L.append(f"- Frozen eval log: {len(fs)} ALL-sport cells attempted; {int((fs['rc']==0).sum())} succeeded; label sanity {label_counts}; latest failed-count={n_fail_latest}. The `model_dom_spread_all_35-65` first attempt failed `label_sanity` only because an optional `side` column in the canonical preview table made the checker test a small NO subgroup (n=160, corr -0.083) separately; rerunning with minimal canonical columns (date, outcome, p_market, p_model, game_id, split) gave label OK and is the latest row for that variant_id. `multiplicity` uses the latest row per variant_id.")
    L.append(f"- Primary blind recompute (`blind_recompute.py --claims-path metrics --tol 0.005 --min-n 50 --bootstrap 1000 --json`): result **{br.get('result')}**, reproduction_ok={br.get('reproduction_ok')}, promotion_edge={br.get('promotion_edge')}, blocks={br.get('blocks')}, n_recomputed={br.get('n_recomputed')}, brier_skill_vs_market={num(br.get('brier_skill_vs_market'),5)}, split={br.get('split')}. The claims JSON `{br.get('_claims_file')}` copies all top-level metrics from `{br.get('_eval_file')}`; nested `calibration_bins` and `label_check` diagnostic blocks were stripped because the blind walker treats their nested `n`/`brier` values as global claims. No top-level metric was changed.")
    L.append(f"- Official frozen primary metrics: n={ev['n']}, hit={num(ev['hit_rate'],4)}, Brier={num(ev['brier'],5)}, log-loss={num(ev['log_loss'],5)}, ECE10={num(ev['ece_10bin'],5)}, Brier market={num(ev['brier_market'],5)}, Brier skill={num(ev['brier_skill_vs_market'],5)}, ROI pre-fee={pct(ev['roi_pre_fee'],3)}, ROI post-fee={pct(ev['roi_post_fee'],3)}, fees_total=${num(ev['fees_total_usd'],2)}, pnl_post_fee=${num(ev['pnl_post_fee_usd'],2)}, label={ev['label_sanity']}.")
    L.append("")

    # 9 Limitations
    L.append("## 9. Limitations and interpretation")
    L.append("")
    L.append("- **No deployable edge.** The primary walk-forward model-dominant ML variant is a coin-flip relative to market asks after fees (ROI -3.54%, late OOS -5.20%), is worse than the market on Brier (skill -0.1305), and fails every promotion test. Inverse sides of model/form/rest dominance are strongly negative after fees, not positive edges.")
    L.append("- **Fragile candidate only:** NCAAB ML favorites priced 95–99c went 64/64 (15 dates, 26 late), yielding +2.07% post-fee ROI (fee rounding to 1c is part of the math), but the exact 95% hit-rate lower bound (95.43%) is below break-even (97.97%). One more loss would eliminate the edge. This is a watch-only hypothesis requiring forward, prequential tracking on new dates, not a deployment.")
    L.append("- **Sample/window:** 20 ET dates Dec 3–26 2026 only; NCAAB is ~70% of rows; 1,735 moneyline rows and 13,388 spread rows; one T-60 snapshot with width<=5c; no multi-season Kalshi game-winner history locally.")
    L.append("- **Near-miss diagnostic is not tradable:** the +64% inverse return on final margins exactly 0.5 from the line is selected after outcomes; only the pregame-observable rules (prior-game near-miss gaps and near ladder rungs) are tradable, and neither is significant or positive after fees.")
    L.append("- **Label checks:** final-score re-derivation agrees with Kalshi labels on 99.88% of favorite main spread rows (1 disagreement of 840), 99.98% of all spread rows, and 99.46% of moneyline rows; 9/16/169 rows lacked a matching score in the local lookup.")
    L.append("- **Other:** one-team NCAAB spread-only games excluded; 1 model_ok game missing favorite/dog codes; maker fills not tested (taker-only claim); fee ceil rounding matters at high prices; no SQLite/DB opened.")
    L.append("- **What would change the verdict:** a predeclared forward test on >=15 new settled ET dates (not used for selection) of sharp-favorite ML 95–99c showing hit rate comfortably above ~98.0% with a prequential 95% lower bound above break-even; or a multi-season sample showing model-dominant Brier skill >0 vs market mid. Until then: **NO DEPLOYABLE EDGE**.")
    L.append("")

    # 10 Artifacts
    L.append("## 10. Artifacts")
    L.append("")
    L.append(f"- Report: `{TARGET.relative_to(ROOT)}`")
    L.append(f"- Results JSON: `{(RUN / f'{STUDY_ID}_results.json').relative_to(ROOT)}`")
    L.append(f"- Multiple-testing ledger CSV: `{(RUN / f'{STUDY_ID}_multiple_testing_ledger.csv').relative_to(ROOT)}`")
    L.append(f"- Variant/family summary CSV: `{(RUN / f'{STUDY_ID}_variant_summary.csv').relative_to(ROOT)}`")
    L.append(f"- Primary frozen eval JSON: `{(RUN / f'{STUDY_ID}_eval_primary.json').relative_to(ROOT)}`")
    L.append(f"- Primary blind recompute JSON: `{(RUN / f'{STUDY_ID}_blind_recompute.json').relative_to(ROOT)}`")
    L.append(f"- Scripts: `fbq_fs_20261229_1856_0143_prep_audit.py`, `fbq_fs_20261229_1856_0143_analyze.py`, `fbq_fs_20261229_1856_0143_log_eval.py`, `fbq_fs_20261229_1856_0143_write_report.py` (all in `research/freebuff_runs/`).")
    L.append(f"- Compact work outputs (`{WORK.relative_to(ROOT)}`): `coverage_audit.json`, `panel_meta.json`, `leakage_check.json`, `calibration.csv`, `per_sport_summary.csv`, `frozen_eval_summary.csv`, `multiplicity_frozen.json`, `evals/eval_*.json` (78 ALL cells), `evals/primary_claims_metrics.json`.")
    L.append("- Disk hygiene: temporary prediction CSVs were deleted immediately after each eval; no raw prediction dumps remain. Existing git-tracked reports were not overwritten.")
    L.append("")

    TARGET.write_text("\n".join(L) + "\n")
    print(f"wrote {TARGET} ({TARGET.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
