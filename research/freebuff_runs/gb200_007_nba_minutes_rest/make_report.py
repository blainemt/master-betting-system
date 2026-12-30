#!/usr/bin/env python3
"""Render GB200-007 lane report from frozen outputs.

No-overwrite guard: if the target report is already tracked by git, write a
versioned filename instead. No holdout data is recomputed here; report reads
the frozen eval/supporting JSONs.
"""
import json
import os
import subprocess
import pandas as pd

import common as C

OUT = C.WORK
ROOT = C.ROOT
TARGET = f"{ROOT}/research/gb200_zero_miss/lane_reports/GB200-007.md"


def fmt4(x):
    return "NA" if x is None or (isinstance(x, float) and pd.isna(x)) else f"{x:.4f}"


def fmtc(x):
    return "NA" if x is None or (isinstance(x, float) and pd.isna(x)) else f"{x*100:+.2f}c"


def fold_str(d):
    parts = []
    for f in ("1", "2", "3"):
        x = d["folds"][f]
        if x["n"] == 0:
            parts.append(f"F{f} n=0")
        else:
            parts.append(f"F{f} n={x['n']} {x['edge']*100:+.2f}c")
    return f"{d['fold_same_sign']}/{d['fold_n_valid']} same sign (" + ", ".join(parts) + ")"


def main():
    # no-overwrite guard
    rel = os.path.relpath(TARGET, ROOT)
    tracked = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", rel],
                             capture_output=True, text=True)
    target = TARGET
    if tracked.returncode == 0 or os.path.exists(TARGET):
        target = TARGET.replace(".md", "_v2.md")
        tracked2 = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch",
                                   os.path.relpath(target, ROOT)], capture_output=True, text=True)
        if tracked2.returncode == 0:
            raise SystemExit("Both target and v2 report are git-tracked; stop cleanly.")

    ds = json.load(open(f"{OUT}/discovery_summary.json"))
    ev = json.load(open(f"{OUT}/eval_frozen_holdout.json"))
    ss = json.load(open(f"{OUT}/supporting_summary.json"))
    sup_led = [json.loads(l) for l in open(f"{OUT}/supporting_variants_ledger.jsonl")]
    meta = ds["meta"]
    base_d = ev["baseline_discovery"]
    base_h = ev["baseline_holdout"]
    rules = ev["rules"]
    cands = [x for x in rules if x["role"] == "candidate"]
    refs = [x for x in rules if x["role"] == "reference"]
    n_total_variants = int(ds["variants_tested"]) + int(ss["total_supporting_ledger_rows"])
    n_cand = len(cands)
    vc = ev["candidate_verdict_counts"]

    L = []
    A = L.append
    A("# GB200-007 — NBA minutes/role, rest, back-to-back, three-in-four and blowout effects on 80–95% legs")
    A("")
    A("**Lane:** G_minutes_rest (NBA only) · **Date:** 2026-12-29/30 · **Research only — no bets, no orders, no DB writes.**")
    A("")
    A("## Summary")
    A("")
    A(f"- **Universe:** distinct real NBA Kalshi ticket legs in the 80–95% price band (`0.80 <= price < 0.95`, {meta['n_total_nba_band']:,} NBA legs total). **Discovery** = `is_holdout == 0` (placed 2026-10-21..2026-12-27): **{base_d['n']:,} legs, {base_d['games']} games, {meta['n_discovery_dates']} slate dates.** **Holdout** = `is_holdout == 1` (2026-12-28, 2026-12-29): **{base_h['n']} legs, {base_h['games']} games**, frozen pre-holdout and scored once.")
    A(f"- **Variant count:** **{ds['variants_tested']}** real-leg discovery variants in the formal multiple-testing family (atoms + lane-focused interactions), **0 pass BH q=0.10** and **0 pass Bonferroni** (alpha = 0.05/{ds['variants_tested']} = {ds['bonferroni_alpha']:.6f}). Plus **{ss['total_supporting_ledger_rows']}** supporting ledger rows ({ss['n_translated_variants']} synthetic-descriptive fs checks, {ss['n_consensus_variants']} real-vig consensus checks, {ss['n_blowout_diagnostic_rows']} post-game blowout diagnostic rows, {ss['n_kalshi_baseline']} Kalshi 85–95 baseline). **Total logged variants = {n_total_variants}.** Frozen rules scored once on holdout: **{ev['n_frozen_rules']}** ({n_cand} candidates + {len(refs)} references); holdout BH q=0.10 passes: **{len(ev['holdout_bh_q10_pass_rules'])} of {ev['n_frozen_rules']}**.")
    A(f"- **No candidate filter is CONFIRMED on the holdout.** Of {n_cand} discovery-selected candidates: **INCONCLUSIVE = {vc.get('INCONCLUSIVE', 0)}, NOT CONFIRMED = {vc.get('NOT CONFIRMED', 0)}, CONFIRMED = {vc.get('CONFIRMED', 0)}.** No discovery variant passed BH/Bonferroni, so under the pre-declared verdict rule no candidate can be CONFIRMED even if the holdout moved in the same direction.")
    A(f"- **Baseline (80–95% band):** discovery hit **{base_d['hit']*100:.2f}%** vs mean price **{base_d['price']*100:.2f}%** (edge **{base_d['edge']*100:+.2f}c**, conservative p={base_d['p_cons']:.3f}); holdout hit **{base_h['hit']*100:.2f}%** vs mean price **{base_h['price']*100:.2f}%** (edge **{base_h['edge']*100:+.2f}c**, p={base_h['p_cons']:.3f}, {base_h['games']} games). The band is close to fairly priced in discovery and scored high on the small holdout.")
    A("- **Minutes / role:** the clearest discovery pattern is **weak/low-minute roles underperform in the 80–85c sub-band**: `price 0.80-0.85 & base_start_rate_l10<=0.5` was 68.15% hit vs 82.26% price (**-14.11c**, n=135, p_cons=0.0028, 3/3 folds same sign) and `price 0.80-0.85 & base_l5_min<25` was 73.28% vs 82.21% (**-8.93c**, n=116, p_cons=0.065, 3/3 folds same sign). Across the whole band `base_start_rate_l10<=0.5` was -2.89pp (n=865, p_cons=0.043, 3/3 folds). **None is confirmed:** the 80–85c holdout contains only 7 legs (1 leg for each of the two sub-band rules → INCONCLUSIVE), and `base_start_rate_l10<=0.5` on holdout flipped to **+7.05c** (n=37, NOT CONFIRMED).")
    A("- **Rising minutes trend:** `min_trend (base_l5_min - base_season_min) >= +5` was 84.99% hit vs 88.74% price (**-3.75c**, n=453, p_cons=0.0495, 3/3 folds same sign) in discovery, but **+9.81c** on holdout (n=16) → **NOT CONFIRMED**. `base_l5_min>=28` was -0.35pp (n=2,336) and `base_l5_min<25` -0.65pp (n=771) overall; role/minutes thresholds are not robust by themselves.")
    A("- **Rest / back-to-back / three-in-four:** **b2b** was flat in discovery (-0.21pp, n=636) and **-2.59pp** on holdout (n=56, 3 games) → NOT CONFIRMED. **`three_in_four`** was +1.25pp in discovery (n=954, p_cons=0.41; folds F1 +4.45c, F2 +6.59c, F3 -1.27c — not fold-stable) and **-3.21pp** on holdout (n=100, 6 games) → NOT CONFIRMED. The discovery-selected interaction **`three_in_four & rest_days==2`** was +3.30pp (n=600, p_cons=0.010, 3/3 folds stable) but reversed to **-1.79pp** on holdout (n=61, 4 games) → **NOT CONFIRMED**. `four_in_six` was +0.19pp discovery and -5.44pp holdout (n=39, 2 games, INCONCLUSIVE). No rest rule survives.")
    A("- **Blowout:** pregame spread-size atoms are near zero (`abs_spread>=9` -0.18pp n=1,003; `abs_spread>=12` +0.76pp n=274; `abs_spread<=3` +0.48pp n=1,203). The discovery interaction `abs_spread>=12 & prop_pts` was **+8.71pp** (n=48, p_cons=0.058, 3/3 folds same sign) but holdout n=4 → **INCONCLUSIVE**. **Post-game diagnostic (not a filter):** props in a 20+ point blowout (`blowout20=True`) hit **86.23%** vs 88.72% price (**-2.49pp**, mean actual minutes 25.6 vs 30.4) in discovery, and **78.57%** vs 90.64% price (**-12.07pp**, n=14) on holdout; the largest discovery drop is `prop_pts` (81.77% in blowouts vs 87.50% non-blowout). Blowout risk is real for props, but the pregame spread proxy does not cleanly separate it in this real-leg sample.")
    A("- **Supporting multi-season check (`fs_parlay_legs.parquet`, NBA 0.80–0.95, `translated_main_fair` — fair==ask zero-vig synthetic, descriptive only; NO edge/ROI claims per guardrail):** structural hit-rate differences are small (<1pp) but season-consistent (3/3 seasons): `f_b2b` -0.77pp (n=35,475, p=0.006), `f_three_in_four` -0.49pp (n=57,658, p=0.040), `f_min_mean<25` -0.77pp (n=83,941, p=0.0004), `f_min_mean>=30` +0.73pp (n=79,125, p=0.0004), `f_pct_min24>=0.8` +0.79pp (n=105,884, p=0.0001). Blowout-rate feature splits are near zero (`f_blowout_rate>=0.3` +0.20pp, p=0.54). **Real-vig `consensus_main`** in 0.80–0.95 ask is only **206 rows, all `tpm` side=NO**: hit 77.67% vs ask 82.71% (-5.04pp); rest/role subgroups are tiny and cannot validate this lane's features.")
    A("- **Kalshi 85–95c NBA all-quote baseline** (`kalshi_legs_85_95.csv.gz`, 13,615 rows, 393 games, 55 dates Oct 21–Dec 26 2026): hit **89.18%** vs ask **90.35%** (**-1.17pp**); this extract has no rest/minutes/role fields, so it cannot test the lane features.")
    A("- **Bottom line for the 4:30 AM ladder:** no minutes/role, rest, back-to-back, three-in-four, or blowout filter is **CONFIRMED**. The strongest discovery caution — low-minute / unstable-role props priced 80–85c — has too few holdout legs to test and must be treated as an unconfirmed caution, not a proven rule. Blowout games do hurt prop legs, but `blowout20` is post-game and the pregame spread proxy is not a reliable filter in real legs.")
    A("")
    A("## Data and method")
    A("")
    A("- **Sport filter:** `sport == \"nba\"` only; never pooled with other sports.")
    A("- **Band:** primary `0.80 <= price < 0.95` (matches `leg_filter_scan.py` / GB200-001; the 0.95 exact boundary is excluded — 159 discovery + 10 holdout NBA rows sit at exactly 0.95).")
    A("- **Holdout discipline:** all discovery numbers use `is_holdout == 0`. The 20 candidates and 29 reference rules (49 frozen rules) were written to `frozen_rules.json` before the single holdout scoring pass in `holdout_eval.py` → `eval_frozen_holdout.json`. No holdout outcome was used to pick, tune or filter rules.")
    A(f"- **Time folds on discovery** (chronological by `placed_date`, balanced by leg count): **F1** 2026-10-21..2026-12-03 (n={meta['fold_counts']['1']}), **F2** 2026-12-08..2026-12-18 (n={meta['fold_counts']['2']}), **F3** 2026-12-21..2026-12-27 (n={meta['fold_counts']['3']}). Fold stability requires >=2 folds with n>=5, all valid fold edges same sign as the discovery edge, and minimum |fold edge| >= 0.5c.")
    A("- **Pregame features only for filters:** rest_days, b2b, opp_b2b, three_in_four / four_in_six (derived from the 2026-27 NBA schedule), base_l5_min, base_l10_min, base_season_min, min_trend (l5 minus season), base_start_rate_l10, base_dnp_l5, base_n, abs_spread, mtype, side, home_away, prot, price. Post-game fields `act_min`, `blowout20`, `game_margin` are used only in the blowout diagnostic and are not in any filter. `live` (placed after start) was excluded as not pregame-knowable; `injury_status` is only `not listed`/blank (no signal) and `proj_min_logged` covers only 417/4,448 band legs (9.4%) so neither was used as a filter.")
    A(f"- **Three-in-four construction:** parsed from the 2026-27 regular-season schedule (`data/lake/sport=nba/table=schedule/season=2027/part.parquet`, {meta['schedule_validation_prop_band_discovery']['n_schedule_regular_games_loaded']} regular-season games), converting UTC start to **America/New_York** slate date. Definition: team has >=3 regular-season games in the 4-day window ending on the game's ET date (today + prior 3 days). Validation on discovery band prop legs: derived `rest_days` matches the provided field **{meta['schedule_validation_prop_band_discovery']['rest_days_match_rate']*100:.2f}%** and `b2b` matches **{meta['schedule_validation_prop_band_discovery']['b2b_match_rate']*100:.2f}%** (n={meta['schedule_validation_prop_band_discovery']['n_prop_rest_checked']:,}).")
    A("- **Inference / multiplicity:** for each variant, edge = mean(hit) − mean(price); game-cluster robust t p (`game_key`), date-cluster robust t p (`placed_date`), and exact binomial two-sided p vs mean price are computed; conservative `p_cons` = max of the three. BH q=0.10 and Bonferroni (alpha = 0.05/m) are applied across all 146 discovery variants on `p_cons`.")
    A(f"- **Candidate selection (pre-declared):** discovery n>=30, games>=8, |edge|>=0.01, `fold_stable=True`, ranked by `p_cons`, top {n_cand}. **Holdout verdict rule (pre-declared):** INCONCLUSIVE if holdout n<10 or holdout games<3; else CONFIRMED requires discovery BH q<=0.10 pass AND fold stability AND holdout edge same sign with |edge|>=0.5c; otherwise NOT CONFIRMED.")
    A("")
    A("## Baseline: NBA 80–95% band (reference)")
    A("")
    A("| Sport | Sample | Band | n | Games | Hit | Price | Edge | Conservative p |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|")
    A(f"| NBA | Discovery | 0.80–0.95 | {base_d['n']:,} | {base_d['games']} | {fmt4(base_d['hit'])} | {fmt4(base_d['price'])} | {fmtc(base_d['edge'])} | {base_d['p_cons']:.3f} |")
    A(f"| NBA | Holdout | 0.80–0.95 | {base_h['n']} | {base_h['games']} | {fmt4(base_h['hit'])} | {fmt4(base_h['price'])} | {fmtc(base_h['edge'])} | {base_h['p_cons']:.3f} |")
    for sid in ("D001", "D002", "D003"):
        x = next((r for r in rules if r["variant_id"] == sid), None)
        if x:
            d = x["discovery"]
            A(f"| NBA | Discovery | {x['rule'].replace('price ','')} | {d['n']:,} | {d['games']} | {fmt4(d['hit'])} | {fmt4(d['price'])} | {fmtc(d['edge'])} | — |")
    for sid in ("D001", "D002", "D003"):
        x = next((r for r in rules if r["variant_id"] == sid), None)
        if x:
            h = x["holdout"]
            A(f"| NBA | Holdout | {x['rule'].replace('price ','')} | {h['n']} | {h['games']} | {fmt4(h['hit'])} | {fmt4(h['price'])} | {fmtc(h['edge'])} | — |")
    A("")
    A("## Candidate filters (frozen pre-holdout; scored once on holdout)")
    A("")
    A("| Sport | Dir | Rule | Discovery n | Discovery hit | Discovery price | Discovery edge | Fold stability (F1 / F2 / F3 edge) | Holdout n | Holdout hit | Holdout price | Holdout edge | Verdict |")
    A("|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|")
    for x in cands:
        d, h = x["discovery"], x["holdout"]
        A(f"| NBA | {x['direction']} | `{x['rule']}` | {d['n']} | {fmt4(d['hit'])} | {fmt4(d['price'])} | {fmtc(d['edge'])} | {fold_str(d)} | {h['n']} | {fmt4(h['hit'])} | {fmt4(h['price'])} | {fmtc(h['edge'])} | **{x['verdict']}** |")
    A("")
    A(f"Verdict counts: **CONFIRMED = {vc.get('CONFIRMED', 0)}, NOT CONFIRMED = {vc.get('NOT CONFIRMED', 0)}, INCONCLUSIVE = {vc.get('INCONCLUSIVE', 0)}.** Holdout n<10 or holdout games<3 is INCONCLUSIVE by the frozen rule; note that none of the {n_cand} candidates passed discovery BH q=0.10 (smallest BH q = {min(x['discovery']['bh_q'] for x in cands):.3f}), so none can meet the CONFIRMED requirement.")
    A("")
    A("## Reference rules (frozen; not discovery-selected candidates)")
    A("")
    A("| Sport | Rule | Discovery n | Discovery hit | Discovery price | Discovery edge | Fold stability | Holdout n | Holdout hit | Holdout price | Holdout edge | Verdict |")
    A("|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|")
    for x in refs:
        d, h = x["discovery"], x["holdout"]
        A(f"| NBA | `{x['rule']}` | {d['n']} | {fmt4(d['hit'])} | {fmt4(d['price'])} | {fmtc(d['edge'])} | {fold_str(d)} | {h['n']} | {fmt4(h['hit'])} | {fmt4(h['price'])} | {fmtc(h['edge'])} | {x['verdict']} |")
    A("")
    A("## Supporting check: multi-season `fs_parlay_legs.parquet` (NBA, 0.80–0.95)")
    A("")
    A("**Guardrail note (CoS-064):** the `translated_main_fair` rows below have `fair == ask` (zero-vig synthetic ask). They are used **only for descriptive structural hit-rate comparisons**; no taker/maker ROI or EDGE claim is made from them. Real-vig `consensus_main` is reported separately and is too narrow in this band (206 rows, all `tpm` NO) to validate the lane features.")
    A("")
    tr_n = ss["fs_parlay_legs"]["translated_band"]
    A(f"- `translated_main_fair` 0.80–0.95 band: **n={tr_n['n']:,}**, {tr_n['games']:,} games, 3 seasons; hit {tr_n['hit']*100:.2f}% vs synthetic fair {tr_n['fair']*100:.2f}% (descriptive difference {tr_n['hit_minus_synthetic_fair']*100:+.2f}pp; not an edge claim).")
    A("")
    A("| Rule (synthetic descriptive) | n | Hit | Synthetic fair | Subgroup − complement hit | Game-cluster p | Seasons same sign |")
    A("|---|---:|---:|---:|---:|---:|---|")
    keep_fs = [
        "f_b2b==1", "f_three_in_four==1", "f_opp_b2b==1",
        "f_rest_days==1", "f_rest_days==2", "f_rest_days>=3",
        "f_min_mean>=30", "f_min_mean>=32", "f_min_mean<25", "f_min_mean<20",
        "f_min_sd<=4 (low minutes vol)", "f_min_sd>=7 (high minutes vol)",
        "f_pct_min24>=0.8", "f_pct_min24>=0.95", "f_pct_min24<0.5",
        "f_pct_min20>=0.8",
        "f_blowout_rate<=0.125", "f_blowout_rate>=0.3", "f_blowout>=9 (spread-like rows only)",
        "f_b2b==1 & f_min_mean>=30", "f_three_in_four==1 & f_min_mean>=30",
        "f_min_mean>=30 & f_blowout_rate>=0.3", "f_pct_min24>=0.8 & f_blowout_rate>=0.3",
    ]
    for r in sup_led:
        if r.get("source") == "fs_parlay_legs.translated_main_fair" and r["rule"] in keep_fs:
            p = r["p_game_cluster_diff"]
            A(f"| `{r['rule']}` | {r['n']:,} | {r['hit']:.4f} | {r['fair_synthetic']:.4f} | {r['hit_diff_vs_comp']*100:+.2f}pp | {'NA' if p is None else f'{p:.4f}'} | {r['season_same_sign']}/{r['season_valid']} |")
    A("")
    cmb = ss["fs_parlay_legs"]["consensus_band"]
    A(f"**Real-vig `consensus_main` (ask 0.80–0.95):** n={cmb['n']} rows, {cmb['games']} games, all `tpm` side=NO; hit {cmb['hit']*100:.2f}% vs ask {cmb['ask']*100:.2f}% ({cmb['hit']*100-cmb['ask']*100:+.2f}pp). The 0.80–0.95 real-vig subset has no non-tpm rows, so rest/role effects cannot be tested under the real-vig gate here.")
    A("")
    A("| Real-vig consensus rule | n | Hit | Ask | Hit − ask |")
    A("|---|---:|---:|---:|---:|")
    for r in sup_led:
        if r.get("source") == "fs_parlay_legs.consensus_main":
            A(f"| `{r['rule']}` | {r['n']} | {r['hit']:.4f} | {r['ask']:.4f} | {r['hit_minus_ask']*100:+.2f}pp |")
    A("")
    A("## Supporting check: post-game blowout diagnostic (not a filter)")
    A("")
    A("`blowout20` is a post-game outcome (game margin >=20) and is **not used as a filter**. It quantifies how much blowouts hurt prop legs. Mean actual minutes show the mechanism.")
    A("")
    A("| Split | Segment | blowout20 | n | Hit | Price | Edge | Mean actual minutes |")
    A("|---|---|---|---:|---:|---:|---:|---:|")
    for r in ss["blowout_postgame_diagnostic"]:
        if r["rule"].split(" & ")[0] in ("all props", "prop_pts", "prop_ast") or (r["split"] == "holdout" and r["rule"].startswith("all props")):
            b = r["rule"].split("=")[1]
            seg = r["rule"].split(" & ")[0]
            amin = "NA" if r["mean_act_min"] is None else f"{r['mean_act_min']:.1f}"
            A(f"| {r['split']} | {seg} | {b} | {r['n']} | {r['hit']:.4f} | {r['price']:.4f} | {r['edge']*100:+.2f}c | {amin} |")
    A("")
    A("## Supporting check: Kalshi 85–95c NBA all-quote universe")
    A("")
    kb = ss["kalshi_85_95_nba"]
    A(f"- `kalshi_legs_85_95.csv.gz` NBA rows: **{kb['n']:,}** across **{kb['games']}** games / **{kb['dates']}** dates ({kb['date_min']}..{kb['date_max']}); ask range {kb['ask_min']:.2f}–{kb['ask_max']:.2f}; hit **{kb['hit']*100:.2f}%** vs ask **{kb['ask']*100:.2f}%** (**{kb['hit_minus_ask']*100:+.2f}pp**). No rest/minutes/role fields, so it cannot test this lane's features.")
    A("")
    A("## Multiple-testing ledger and variant count")
    A("")
    A(f"- **Real-leg discovery family:** {ds['variants_tested']} unique NBA 80–95% filter variants (atoms + lane-focused interactions). BH q=0.10 passes: **{ds['bh_q10_pass_count']}**; Bonferroni passes (alpha={ds['bonferroni_alpha']:.6f}): **{ds['bonferroni_pass_count']}**; fold-stable variants: {ds['fold_stable_count']}.")
    A(f"- **Frozen rules scored once on holdout:** {ev['n_frozen_rules']} ({n_cand} candidates + {len(refs)} references). Holdout BH q=0.10 passes: **{len(ev['holdout_bh_q10_pass_rules'])} of {ev['n_frozen_rules']}**.")
    A(f"- **Supporting ledger rows:** {ss['total_supporting_ledger_rows']} = {ss['n_translated_variants']} synthetic-descriptive fs variants (banned for edge claims) + {ss['n_consensus_variants']} real-vig consensus checks + {ss['n_blowout_diagnostic_rows']} post-game blowout diagnostic rows + {ss['n_kalshi_baseline']} Kalshi baseline.")
    A(f"- **Total logged variants:** {n_total_variants} ({ds['variants_tested']} + {ss['total_supporting_ledger_rows']}).")
    A(f"- **Files (work dir `research/freebuff_runs/gb200_007_nba_minutes_rest/`):** `common.py`, `variants.py`, `discovery_scan.py`, `discovery_variants_ledger.jsonl`, `discovery_ledger.csv`, `discovery_summary.json`, `freeze_candidates.py`, `frozen_rules.json`, `holdout_eval.py`, `eval_frozen_holdout.json`, `holdout_eval.out`, `supporting_checks.py`, `supporting_variants_ledger.jsonl`, `supporting_summary.json`, `make_report.py`.")
    A("")
    A("## Data traps and caveats")
    A("")
    A(f"1. **Tiny holdout:** {base_h['n']} legs across {base_h['games']} games (2 slates) with hit {base_h['hit']*100:.2f}% vs price {base_h['price']*100:.2f}% (+{base_h['edge']*100:.2f}c). Most rule subsets have n<10 → INCONCLUSIVE; the 80–85c holdout has only 7 legs total.")
    A("2. **No BH/Bonferroni pass in discovery:** the strongest nominal signal (`price 0.80-0.85 & base_start_rate_l10<=0.5`, p_cons=0.0028) has BH q=0.41 across 146 variants. With 0 MT-passing variants, the pre-declared verdict rule makes CONFIRMED impossible and the holdout can only downgrade candidates.")
    A("3. **Holdout reversals are common:** the strongest discovery keep/avoid candidates (`three_in_four & rest_days==2`, `base_start_rate_l10<=0.5`, `min_trend>=+5`, `prot==True`, `price 0.85-0.90 & three_in_four`) all reversed sign on holdout, consistent with small-sample selection noise rather than a stable edge.")
    A("4. **Three-in-four is derived from the full 2026-27 regular-season schedule** (ET slate dates), not supplied in the extract; `rest_days` and `b2b` validation on discovery band prop legs is 99.06% / 100%. `four_in_six` is a secondary schedule-density check.")
    A("5. **Synthetic fs rows are banned from edge/ROI claims:** `translated_main_fair` has fair==ask; the sub-1pp structural hit-rate differences there are descriptive only and cannot be converted into ROI or EDGE=True.")
    A("6. **`f_blowout` has mixed units** (spread-like values >1 for most rows; small 0–1 values for ~6.6% of rows); use `f_blowout_rate` (always 0–0.5) for clean binning. The post-game `blowout20` threshold equals |game_margin|>=20 exactly.")
    A("7. **Band boundary:** price==0.95 is excluded from this lane (159 discovery + 10 holdout NBA rows); GB200-006 used an inclusive 95c boundary, so absolute counts differ slightly.")
    A("8. **Injury / projected minutes coverage:** `injury_status` is only `not listed` or blank; `proj_min_logged` exists for 417/4,448 band legs (9.4%), too sparse for a filter. This lane did not use `model_p`/`cal_p` or `live` filters.")
    A("")

    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w") as f:
        f.write("\n".join(L))
    print("wrote", target, "chars", sum(len(x) for x in L))


if __name__ == "__main__":
    main()
