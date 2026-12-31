#!/usr/bin/env python3
import json
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
f = pd.read_csv(HERE / "r3_final_ledger.csv")
dref = pd.read_csv(HERE / "r3_discovery_references.csv")
href = pd.read_csv(HERE / "r3_holdout_references.csv")
ds = json.load(open(HERE / "r3_discovery_summary.json"))
hs = json.load(open(HERE / "r3_holdout_summary.json"))
params = json.load(open(HERE / "r3_fitted_params_diagnostic.json"))
rt = json.load(open(HERE / "r3_redteam_shrink_price.json"))

lines = []
A = lines.append
A("# GB200-008 R3 — NBA calibration upgrades REFILL PASS 3 (new variants + red-team)")
A("")
A("**Lane:** H_calibration (NBA only) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes.**")
A("")
A("## Summary")
A("")
A("- **Scope of pass 3:** new calibrator families not tested in pass 1 ([GB200-008](GB200-008.md)) or pass 2 ([GB200-008_R2](GB200-008_R2.md)): regularized Platt toward identity (`platt_ridge` L2 prior slope→1, intercept→0); intercept-only logit shift (`shift_only`, global and fitted on price≥0.85 / ≥0.90 only); band-restricted recalibration (fit one map only on price in [0.80,0.95)); contextual recalibration (ridge logistic and shallow regularized gradient boosting on `model_p` + pregame features, with and without price); price recalibration on the primary NBA ticket universe (Platt / isotonic / shift); hybrid recalibrated model blended with price (fixed weights 0.25/0.50); hierarchical empirical-Bayes grouped calibration (per-mtype2 and per-live group maps shrunk toward the global map); and a red-team of the pass-1 candidate `shrink_price` (new weight 0.75, band-fitted optimal weight, high-band-only shrink). No pass-1 or pass-2 variant was rerun.")
A("- **Universe:** `real_distinct_legs.parquet`, NBA only, non-null `model_p`/`price`/binary `hit`. Discovery (`is_holdout==0`): **3,622 legs, 26 dates, 194 games**; expanding walk-forward OOS on folds F2–F4: **3,076 legs, 144 games, 19 dates** (80–95% price band: **2,394 legs, 142 games, 19 dates**). Holdout (`is_holdout==1`, 2026-12-28..2026-12-29): **220 legs, 10 games, 2 dates** (band: **169 legs, 10 games, 2 dates**), scored once with maps fitted on discovery only.")
A("- **Variant count:** **24 new variants × 2 slices (all, band80_95) = 48 tests.** BH q=0.10 and Bonferroni applied within this refill family. Prior passes: pass 1 = 38 primary + 47 support variants (123 tests); pass 2 = 25 variants (50 tests) — both 0 confirmed. Cumulative primary H_calibration variants across passes 1–3: **87** (plus 47 pass-1 support variants).")
A("- **Result: 0 of 24 new variants pass BH q=0.10 vs price (0 vs raw; 0 Bonferroni). 0 discovery candidates. 48/48 variant×slice results are NOT CONFIRMED on holdout (0 CONFIRMED, 0 INCONCLUSIVE).** No calibration upgrade beats the Kalshi price on Brier or log loss out of sample in the 80–95% band.")
A(f"- **Raw `model_p` still loses to price:** discovery OOS all rows Brier `model_p` **{dref.loc[0,'brier_model']:.6f}** vs price **{dref.loc[0,'brier_price']:.6f}** (Δ **{dref.loc[0,'d_brier_model_vs_price']:+.6f}**, p_cons={dref.loc[0,'p_game']:.3f} game / {dref.loc[0,'p_date']:.3f} date); band **{dref.loc[1,'brier_model']:.6f}** vs **{dref.loc[1,'brier_price']:.6f}** (Δ **{dref.loc[1,'d_brier_model_vs_price']:+.6f}**). Holdout all **{href.loc[0,'brier_model']:.6f}** vs **{href.loc[0,'brier_price']:.6f}** (Δ **{href.loc[0,'d_brier_model_vs_price']:+.6f}**); band **{href.loc[1,'brier_model']:.6f}** vs **{href.loc[1,'brier_price']:.6f}** (Δ **{href.loc[1,'d_brier_model_vs_price']:+.6f}**).")
A(f"- **Band accuracy (discovery OOS, 2,394 legs):** hit **{dref.loc[1,'hit']*100:.2f}%**, mean price **{dref.loc[1,'price_mean']*100:.2f}%**, mean `model_p` **{dref.loc[1,'model_mean']*100:.2f}%**. Holdout band (169 legs, 2 dates): hit **{href.loc[1,'hit']*100:.2f}%**, price **{href.loc[1,'price_mean']*100:.2f}%**, `model_p` **{href.loc[1,'model_mean']*100:.2f}%**.")
A("- **Why the new families fail:** the raw model's level shifted across time. Fold 1 mean `model_p` was **0.801** vs hit **0.885** (understatement), so every calibrator fitted on folds 1–k shifts probabilities up; in fold 2 those shifted probabilities are too high (mean pred 0.903 vs hit 0.872 on all rows), and in band the fitted maps over-correct further. Regularization toward identity (λ=1,10) stays near raw and cannot close the gap to price; contextual models overfit fold-1 feature-shift patterns and lose badly (band `ctx|hgb` ΔBrier vs price **−0.00360**, `ctx|ridge_model_feats` **−0.00740**); band-restricted fits extrapolate the fold-1 understatement across the band (e.g., `fitband80_95|platt` slope **0.439**, intercept **1.172**); price recalibration gains nothing because price is already calibrated in the band (price|platt slope **0.958**; ΔBrier vs price **−0.000235** all, **−0.000201** band).")
A("- **No model-vs-price gain from a recalibration of the price either.** `price|shift_only` and `price|platt` beat raw `model_p` (+0.00164 / +0.00156 all) only because raw `model_p` is worse than price; neither beats price itself.")
A("- **Red-team of pass-1 candidate `shrink_price`:** extending the weight grid to w=0.75 gives ΔBrier vs price **+0.000006** all (p_cons=0.484, 1/3 folds) and **−0.000015** band (p_cons=0.542, 2/3 folds) — no gain. Game-cluster bootstrap on discovery OOS: optimal Brier weight on `model_p` is **w=0.130** all (95% CI **[0.000, 0.387]**) and **w=0.109** band (95% CI **[0.000, 0.431]**); 18.0% (all) / 23.6% (band) of bootstrap resamples put the optimum at w=0. Fold-specific optimal weights are unstable: F2 **0.074**, F3 **0.000**, F4 **0.293**. The pass-1 shrink_price result is NOT CONFIRMED; the optimal blend is close to pure price with a CI that includes pure price.")
A("")
A("## Candidate table (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)")
A("")
A("Fold stability = number of OOS folds (F2–F4) with positive ΔBrier vs raw `model_p` / vs price (valid folds n≥30). Rows sorted by discovery ΔBrier vs price within each slice.")
A("")
A("| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Holdout ΔBrier | Verdict |")
A("|---|---|---|---|---|---|---|")
for sl in ["all", "band80_95"]:
    sub = f[f.slice == sl].sort_values("disc_d_brier_vs_price", ascending=False)
    for _, r in sub.iterrows():
        A(f"| {r['disc_sport']} | `{r['variant_id']}` ({r['slice']}) | "
          f"{int(r['disc_n_eval'])} / {r['disc_hit']*100:.2f}% / {r['disc_price_mean']*100:.2f}% | "
          f"{int(r['disc_folds_pos_raw'])}/{int(r['disc_folds_valid_raw'])} vs raw; "
          f"{int(r['disc_folds_pos_price'])}/{int(r['disc_folds_valid_price'])} vs price | "
          f"{int(r['holdout_n'])} / {r['holdout_hit']*100:.2f}% / {r['holdout_price_mean']*100:.2f}% | "
          f"{r['holdout_d_brier_vs_raw']:+.6f} vs raw, {r['holdout_d_brier_vs_price']:+.6f} vs price | {r['verdict']} |")
A("")
A("## Reference rows")
A("")
for df, name in [(dref, "Discovery OOS"), (href, "Holdout")]:
    for _, r in df.iterrows():
        A(f"- {name} {r['slice']}: n={int(r['n'])}, games={int(r['games'])}, dates={int(r['dates'])}, hit={r['hit']*100:.2f}%, price={r['price_mean']*100:.2f}%, model_p={r['model_mean']*100:.2f}%, Brier model={r['brier_model']:.6f} price={r['brier_price']:.6f}, log loss model={r['ll_model']:.6f} price={r['ll_price']:.6f}, ΔBrier model−price={r['d_brier_model_vs_price']:+.6f} (p_game={r['p_game']:.3f}, p_date={r['p_date']:.3f}).")
A("")
A("## Fitted parameters (diagnostic, fit on all discovery rows)")
A("")
A(f"- `all|shift_only`: logit shift = {params['all|shift_only']['mp']['shift']:+.4f}.")
A(f"- `all|platt_ridge_lam0.1`: slope {params['all|platt_ridge_lam0.1']['mp']['coef'][0]:.4f}, intercept {params['all|platt_ridge_lam0.1']['mp']['intercept']:+.4f}.")
A(f"- `highband90|shift_only`: fit on price≥0.90 (n={params['highband90|shift_only']['n_fit']}), shift = {params['highband90|shift_only']['mp']['shift']:+.4f}.")
A(f"- `fitband80_95|platt`: fit on price in [0.80,0.95) (n={params['fitband80_95|platt']['n_fit']}), slope {params['fitband80_95|platt']['mp']['coef'][0]:.4f}, intercept {params['fitband80_95|platt']['mp']['intercept']:+.4f}.")
A(f"- `ctx|ridge_model_feats`: coef logit(model_p) {params['ctx|ridge_model_feats']['coef_logit_p']:.4f}, intercept {params['ctx|ridge_model_feats']['intercept']:+.4f}, {params['ctx|ridge_model_feats']['n_coef']} coefficients.")
A(f"- `ctx|ridge_stack_feats`: coef logit(model_p) {params['ctx|ridge_stack_feats']['coef_logit_p']:.4f}, intercept {params['ctx|ridge_stack_feats']['intercept']:+.4f}, {params['ctx|ridge_stack_feats']['n_coef']} coefficients.")
A(f"- `price|platt`: slope {params['price|platt']['mp']['coef'][0]:.4f}, intercept {params['price|platt']['mp']['intercept']:+.4f}.")
A(f"- `all|shrink_price_ls_bandfit`: band-fitted optimal LS weight on model_p w = {params['all|shrink_price_ls_bandfit']['w']:.4f}.")
A(f"- Red-team `shrink_price` bootstrap (discovery OOS): w_brier all mean {rt['boot_w_brier_all']['mean']:.3f} (95% CI {rt['boot_w_brier_all']['p2.5']:.3f}–{rt['boot_w_brier_all']['p97.5']:.3f}); band mean {rt['boot_w_brier_band']['mean']:.3f} (95% CI {rt['boot_w_brier_band']['p2.5']:.3f}–{rt['boot_w_brier_band']['p97.5']:.3f}); fold weights F2/F3/F4 = {rt['fold_w_brier'].get('2',0):.3f}/{rt['fold_w_brier'].get('3',0):.3f}/{rt['fold_w_brier'].get('4',0):.3f}.")
A("")
A("## Files")
A("")
A("- Scripts: `research/freebuff_runs/00_FBQ-GB200-008-R3_work/gb200_008_r3_calib.py` (discovery + holdout phases), `redteam_shrink_price.py`, `build_report.py`.")
A("- Outputs in `research/freebuff_runs/00_FBQ-GB200-008-R3_work/`: `r3_discovery_ledger.csv` (48 tests), `r3_final_ledger.csv` (merged discovery+holdout, 48 rows, verdicts), `r3_discovery_references.csv`, `r3_holdout_references.csv`, `r3_discovery_summary.json`, `r3_holdout_summary.json`, `r3_fitted_params_diagnostic.json`, `r3_redteam_shrink_price.json`, `r3_frozen_maps.json`.")
A("")
A("## Limitations")
A("")
A("- Holdout is tiny (220 legs, 10 games, 2 dates; band 169 legs) and hot (hit 91.82% vs price 89.81% all; 93.49% vs 90.28% band). A few variants (e.g., `highband90|shift_only`, `ctx|hgb`) are slightly positive vs price on this tiny holdout but were decisively negative on discovery; under the frozen-rule protocol they remain NOT CONFIRMED.")
A("- All 24 variants are confirmatory/negative for the level-calibration question; none passed discovery BH vs price, so no frozen rule is recommended and no candidate is promoted to the 4:30 AM ladder.")
A("- No ROI, maker/taker, or selection claim is made. This lane tests proper scoring of probability level only.")
A("- Cumulative variant ledger: pass 3 adds 24 variants / 48 tests; BH q=0.10 and Bonferroni were applied within the pass-3 family. Prior passes remain unchanged.")
A("")
out = Path("/workspace/master-betting/research/gb200_zero_miss/lane_reports/GB200-008_R3.md")
out.write_text("\n".join(lines) + "\n")
print("wrote", out, len(lines), "lines")
