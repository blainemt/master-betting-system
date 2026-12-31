import json, pandas as pd
from pathlib import Path
f = pd.read_csv('r1_final_ledger.csv')
dref = pd.read_csv('r1_discovery_references.csv')
href = pd.read_csv('r1_holdout_references.csv')
ds = json.load(open('r1_discovery_summary.json'))
hs = json.load(open('r1_holdout_summary.json'))
params = json.load(open('r1_fitted_params_diagnostic.json'))

def row(r):
    return (f"| {r['disc_sport']} | `{r['variant_id']}` ({r['slice']}) | "
            f"{int(r['disc_n_eval'])} / {r['disc_hit']*100:.2f}% / {r['disc_price_mean']*100:.2f}% | "
            f"{r['disc_folds_pos_raw']}/{r['disc_folds_valid_raw']} vs raw; "
            f"{r['disc_folds_pos_price']}/{r['disc_folds_valid_price']} vs price | "
            f"{int(r['holdout_n'])} / {r['holdout_hit']*100:.2f}% / {r['holdout_price_mean']*100:.2f}% | "
            f"{r['holdout_d_brier_vs_raw']:+.6f} vs raw, {r['holdout_d_brier_vs_price']:+.6f} vs price | {r['verdict']} |")

lines = []
A = lines.append
A("# GB200-008 R2 — NBA calibration upgrades REFILL PASS 2 (new variants + red-team)")
A("")
A("**Lane:** H_calibration (NBA only) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes.**")
A("")
A("## Summary")
A("")
A("- **Scope of pass 2:** new calibrator families not tested in pass 1 ([GB200-008](GB200-008.md)): temperature scaling (`1/T` on logit), quadratic and 3-knot linear-spline logistic in logit(`model_p`), logistic stacking of logit(`model_p`) + logit(`price`), learned least-squares / log-loss convex blend of `model_p` and price, per-price-band grouped recalibration (isotonic, Platt, shrink-to-base), recency windows (last 7/14/21 days), exponential time-decay weighted fits (half-life 7/14 days). No pass-1 variant was rerun; pass-1 tests are not repeated.")
A("- **Universe:** `real_distinct_legs.parquet`, NBA only, non-null `model_p`/`price`/binary `hit`. Discovery (`is_holdout==0`): **3,622 legs, 26 dates, 194 games**; expanding walk-forward OOS on folds F2–F4: **3,076 legs, 144 games, 19 dates** (80–95% price band: **2,394 legs**). Holdout (`is_holdout==1`, 2026-12-28..2026-12-29): **220 legs, 10 games, 2 dates** (band: **169 legs**), scored once with maps fitted on discovery only.")
A("- **Variant count:** **25 new variants × 2 slices (all, band80_95) = 50 tests.** BH q=0.10 and Bonferroni applied within this refill family. Pass-1 ledger: 85 variants / 123 tests, 0 confirmed — unchanged.")
A("- **Result: 0 of 25 new variants pass BH q=0.10 vs price (0 vs raw; 0 Bonferroni). 0 discovery candidates. 25/25 variants on both slices are NOT CONFIRMED on holdout (0 CONFIRMED, 0 INCONCLUSIVE).** No calibration upgrade beats the price on Brier or log loss out of sample in the 80–95% band.")
A("- **Red-team of pass-1 candidate `shrink_price`:** the learned convex blend confirms it. Optimal blend weight on `model_p` is **w=0.050** (Brier) / **0.062** (log loss) — the optimum is almost pure price. Discover OOS ΔBrier vs raw `model_p` **+0.00181** (3/3 folds positive, p_cons=0.015, BH q=0.207), but ΔBrier vs price **+0.000018** (p_cons=0.203, 1/3 folds positive) and holdout ΔBrier vs price **+0.000026** (band: **−0.000062**). Logistic stack puts weight **0.915 on price** and **0.059 on `model_p`**; it loses to price on discovery (Δ −0.00044 all, −0.00023 band) and gives only +0.00002 on holdout. Nonlinear (temperature/poly/spline), per-band, recency, and decay fits all lose to both raw and price OOS: only 4 of 25 variants are fold-stable vs raw `model_p` and none vs price.")
A("- **Raw `model_p` still loses to price:** discovery OOS all rows Brier 0.106902 vs price 0.105108 (Δ −0.001794, p_cons=0.996); band 0.102955 vs 0.101492 (Δ −0.001463). Holdout all 0.074687 vs 0.073052 (Δ −0.001635); band 0.064309 vs 0.061231 (Δ −0.003079).")
A(f"- **Band accuracy (discovery OOS, 2,394 legs):** hit **{dref.loc[1,'hit']*100:.2f}%**, mean price **{dref.loc[1,'price_mean']*100:.2f}%**, mean `model_p` **{dref.loc[1,'model_mean']*100:.2f}%**. Holdout band (169 legs, 2 dates): hit **{href.loc[1,'hit']*100:.2f}%**, price **{href.loc[1,'price_mean']*100:.2f}%**, `model_p` **{href.loc[1,'model_mean']*100:.2f}%**.")
A("")
A("## Candidate table (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)")
A("")
A("Fold stability = number of OOS folds (F2–F4) with positive ΔBrier vs raw `model_p` / vs price (valid folds n≥30).")
A("")
A("| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Holdout ΔBrier | Verdict |")
A("|---|---|---|---|---|---|---|")
for sl in ['all', 'band80_95']:
    sub = f[f.slice == sl].sort_values('disc_d_brier_vs_raw', ascending=False)
    for _, r in sub.iterrows():
        A(row(r))
A("")
A("## Reference rows")
A("")
for df, name in [(dref, 'Discovery OOS'), (href, 'Holdout')]:
    for _, r in df.iterrows():
        A(f"- {name} {r['slice']}: n={int(r['n'])}, games={int(r['games'])}, dates={int(r['dates'])}, hit={r['hit']*100:.2f}%, price={r['price_mean']*100:.2f}%, model_p={r['model_mean']*100:.2f}%, Brier model={r['brier_model']:.6f} price={r['brier_price']:.6f}, log loss model={r['ll_model']:.6f} price={r['ll_price']:.6f}, ΔBrier model−price={r['d_brier_model_vs_price']:+.6f} (p_game={r['p_game']:.3f}, p_date={r['p_date']:.3f}).")
A("")
A("## Fitted parameters (diagnostic, fit on all discovery rows)")
A("")
A(f"- `stack|logit_model_plus_price`: coef model_p {params['stack|logit_model_plus_price']['coef'][0]:.4f}, coef price {params['stack|logit_model_plus_price']['coef'][1]:.4f}, intercept {params['stack|logit_model_plus_price']['intercept']:.4f}.")
A(f"- `all|blend_brier_w`: w(model_p) = {params['all|blend_brier_w']['w']:.4f}.")
A(f"- `all|blend_ll_w`: w(model_p) = {params['all|blend_ll_w']['w']:.4f}.")
A("")
A("## Files")
A("")
A("- Script: `research/freebuff_runs/gb200_008_r1_work/gb200_008_r1_calib.py` (discovery + holdout phases), `build_report.py`.")
A("- Outputs in `research/freebuff_runs/gb200_008_r1_work/`: `r1_discovery_ledger.csv` (50 tests), `r1_final_ledger.csv` (merged discovery+holdout, 50 rows, verdicts), `r1_discovery_references.csv`, `r1_holdout_references.csv`, `r1_discovery_summary.json`, `r1_holdout_summary.json`, `r1_frozen_maps.json`, `r1_fitted_params_diagnostic.json`.")
A("")
A("## Limitations")
A("")
A("- Holdout is tiny (220 legs, 10 games, 2 dates; band 169 legs); holdout p-values are descriptive only and no 2-date date-cluster test is meaningful.")
A("- All 25 variants are confirmatory/negative for the level-calibration question; none passed discovery BH vs price, so no frozen rule is recommended.")
A("- No ROI, maker/taker, or selection claim is made. This lane tests proper scoring of probability level only.")
Path('/workspace/master-betting/research/gb200_zero_miss/lane_reports/GB200-008_R2.md').write_text('\n'.join(lines) + '\n')
print("wrote report", len(lines), "lines")
