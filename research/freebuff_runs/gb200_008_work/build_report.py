import json
from pathlib import Path
import pandas as pd
import numpy as np

WORK = Path('/workspace/master-betting/research/freebuff_runs/gb200_008_work/final')
OUT = Path('/workspace/master-betting/research/gb200_zero_miss/lane_reports/GB200-008.md')
S = json.loads((WORK / 'discovery_summary.json').read_text())
H = json.loads((WORK / 'holdout_summary.json').read_text())
AUX = json.loads((WORK / 'aux_model_bin_calibration.json').read_text())
M = pd.read_csv(WORK / 'primary_final_ledger.csv')
RD = pd.read_csv(WORK / 'primary_reference_discovery.csv')
RC = pd.read_csv(WORK / 'primary_existing_cal_reference_discovery.csv')
RH = pd.read_csv(WORK / 'holdout_references.csv')
K = pd.read_csv(WORK / 'support_kalshi85_ledger.csv')
HL = pd.read_csv(WORK / 'support_hist_realvig_ledger.csv')

def pct(x): return f"{100*x:.2f}%"
def b4(x): return f"{x:.5f}"
def k(x): return f"{1000*x:+.2f}"

lines = []
a = lines.append

a("# GB200-008 — NBA calibration upgrades (isotonic, Platt, beta, shrinkage, per-market)")
a("")
a("**Lane:** H_calibration (NBA only) · **Date:** 2026-12-29/30 · **Research only — no bets, no orders, no DB writes.**")
a("")
a("## Summary")
a("")
a("- **Question:** can calibration upgrades of the NBA model probability (`model_p`: isotonic, Platt, beta, linear/OLS, shrinkage toward the base rate, shrinkage toward price, and per-market/per-side/per-live versions) beat the Kalshi price on Brier score / log loss out of sample, especially in the 80–95% price band?")
a("- **Primary universe:** distinct real NBA Kalshi ticket legs with a non-null `model_p`, `price` and binary `hit` (`real_distinct_legs.parquet`). **Discovery** (`is_holdout == 0`, placed 2026-11-03..2026-12-27): **3,622 legs, 26 dates, 194 games**; walk-forward out-of-sample (OOS) evaluation rows F2–F4: **3,076 legs, 19 dates, 144 games** (80–95% band OOS: **2,394 legs, 19 dates, 142 games**). **Holdout** (`is_holdout == 1`, 2026-12-28..2026-12-29): **220 legs, 10 games, 2 dates** (80–95% band: **169 legs, 10 games, 2 dates**). Holdout was scored once with maps fitted on all discovery rows only; no holdout outcome was used for fitting or selection.")
a("- **Variant count:** **85 fitted variants = 123 logged tests** — 38 primary variants × 2 slices (`all`, `band80_95`) = 76 primary tests; 21 Kalshi 85–95 price-calibration variants; 26 historical real-vig consensus-fair variants. Multiple testing: Benjamini–Hochberg q=0.10 and Bonferroni within each family; references (raw `model_p`, price, existing `cal_p`) are not counted as variants.")
a("- **No recalibration is CONFIRMED to beat the price on Brier/log loss out of sample.** On discovery OOS, **0 of 76** primary variant×slice tests pass BH q=0.10 vs price (**0 Bonferroni**) and the best variant still loses to price (`all|shrink_price_0.50`: ΔBrier vs price **−0.00029**, p_cons=0.82). All **38 × 2 = 76** primary variant×slice results are **NOT CONFIRMED** on the holdout (0 CONFIRMED, 0 INCONCLUSIVE). No variant is a discovery candidate because none passes BH vs price.")
a("- **Raw `model_p` does not beat the price either:** discovery OOS all rows Brier `model_p` **0.10690** vs price **0.10511** (Δ −0.00179, one-sided p_cons=0.996); 80–95 band **0.10295** vs **0.10149** (Δ −0.00146). Holdout all rows Brier **0.07469** vs **0.07305** (Δ −0.00164); holdout band **0.06431** vs **0.06123** (Δ −0.00308). Log loss tells the same story on discovery (0.36295 vs 0.35640 all; 0.35854 vs 0.35184 band); on holdout all rows raw `model_p` has slightly better log loss (0.27961 vs 0.28054) while still worse on Brier, and in the holdout band price is better on both Brier and log loss (0.25557 vs 0.24147).")
a("- **Calibration maps improve slightly on the raw model but do not beat price:** 10 of 76 primary tests pass BH q=0.10 vs raw `model_p` — all five `shrink_price` levels (`w=0.05..0.50`) on both slices; the largest gain is `all|shrink_price_0.50` +0.00150 Brier (3/3 folds positive). Every one of them is still behind price on discovery (BH q vs price = 1.000) and mostly worse on holdout. The fitted nonlinear maps (`isotonic`, `platt`, `beta`, `linear_ols`) make OOS Brier **worse** than raw `model_p` (e.g., `all|platt` −0.00184, `all|isotonic` −0.00238; per-market `mtype2|isotonic` is the worst at −0.00264 in band; the worst all-row variant is `side|isotonic` −0.00586) because the model's raw probability level shifted across time: fold F1 `model_p` mean **0.801** vs hit **0.885**, while F4 mean **0.893** vs hit **0.895**. Maps fitted on earlier folds over-corrected (e.g., F1 Platt slope 0.187 vs full-discovery 0.763) and failed to transfer.")
a("- **Existing `cal_p` is not an upgrade:** on the discovery subset where `cal_p` exists (2026-11-28..2026-12-26, n=1,877; band 1,470), `cal_p` Brier **0.11020** vs raw `model_p` **0.10986** vs price **0.10869** (Δ vs model −0.00034, p=0.65; Δ vs price −0.00151). On holdout rows with `cal_p` (n=92, all 2026-12-29 only), `cal_p` is identical to `model_p` (copy; max abs diff 0.0), so it adds nothing there either (Brier 0.06237 vs price 0.06153; band n=83: 0.06871 vs 0.06803).")
a("- **80–95% band (per-leg accuracy, discovery model rows):** hit **88.26%**, mean price **88.85%**, mean `model_p` **87.83%**. Price is well calibrated in the band (gap +0.59pp) while `model_p` understates the 0.90–0.95 sub-band (**88.86%** predicted vs **91.88%** hit, −3.0pp) and 0.95–1.0 (**90.74%** vs **96.77%**, −6.0pp). In the 0.80–0.85 sub-band both are over-confident (`model_p` 83.40%, price 82.46% vs hit 81.02%). Holdout band (2 dates, 10 games): hit **93.49%**, price **90.28%**, `model_p` **87.35%**; the 0.90–0.95 cell ran hot (hit 96.26% vs price 92.05%, `model_p` 88.73%) on a tiny 2-date sample. Price remains the better probability forecast; the model's high-end underconfidence is real in discovery but no frozen recalibration captured it out of sample.")
a("- **Supporting check 1 — Kalshi 85–95c NBA price universe** (`kalshi_legs_85_95.csv.gz`, 13,615 legs, 55 dates, 393 games, 2026-10-21..2026-12-26; no rows on/after 2026-12-28): hit **89.18%** vs ask **90.35%** (gap −1.17pp; OOS folds 2–4, n=10,106: hit 89.46% vs ask 90.23%, −0.77pp, p_cons≈0.97 for hit>ask, i.e., not positive). Logistic calibration slope **0.787**, intercept **0.338** (ask over-confident). **0 of 21** price-recalibration variants pass BH q=0.10 or Bonferroni; best Brier gain vs raw ask is +0.000035 (p_cons=0.207, q=0.869, 2/3 folds positive). Recalibrating the price does not reliably remove the level bias OOS.")
a("- **Supporting check 2 — historical real-vig NBA consensus fair** (`fs_parlay_legs.parquet`, `consensus_main` only; synthetic `translated_main_fair` excluded; 147,886 rows, 3 seasons, 476 dates, 1,297 games; main lines concentrated near 0.50 — only 0.012% have fair≥0.80, so no 80–95 band evidence). Season walk-forward OOS (n=98,462): raw fair Brier **0.24505** vs ask **0.24618** (log loss 0.68309 vs 0.68538) — fair beats ask because ask carries ~3.4c vig. Only 3 of 26 variants (`side|platt`, `side|beta`, `side|linear_ols`) pass BH vs raw fair, with a negligible **+0.00026** Brier gain (2/2 folds positive; 0 pass Bonferroni vs fair). 25/26 “beat ask” only because raw fair already beats the vigged ask; this is not evidence of a high-probability edge.")
a("- **Bottom line for the 4:30 AM ladder:** no calibration upgrade is certified to beat the real Kalshi price on Brier or log loss out of sample. In the 80–95% band, price is already the better-calibrated probability (discovery gap +0.59pp); `model_p` is systematically low at 0.90–0.95 (and more so in the 2-date holdout), but frozen recalibrations from earlier dates did not replicate. Do **not** replace price with a recalibrated model probability; keep the market price as the probability reference and treat `model_p` as a secondary signal only. No ROI/EDGE claim is made.")
a("")
a("## Data and method")
a("")
a("- **Sport filter:** `sport == \"nba\"` / `sport == \"NBA\"` only; sports never pooled. No SQLite/DB files were opened; only derived research extracts were read.")
a("- **Primary inputs (`real_distinct_legs.parquet`):** NBA legs with `model_p`, `price`, `hit in {0,1}`. `is_holdout == 0` (26 dates, 194 games, 3,622 legs) is the only data used for fitting/selection; `is_holdout == 1` (2 dates, 10 games, 220 legs) was scored once after markets were frozen. `cal_p` coverage: 1,877 discovery legs (2026-11-28..2026-12-26) and 92 holdout legs (2026-12-29 only).")
a("- **Primary walk-forward folds (discovery by placed date):** F1 `≤2026-11-15` (n=546, 7 dates); F2 `2026-11-16..2026-11-30` (n=574, 7 dates); F3 `2026-12-01..2026-12-15` (n=959, 7 dates); F4 `2026-12-16..2026-12-27` (n=1,543, 5 dates). Expanding-window OOS: fit on F1 → score F2; fit F1–F2 → score F3; fit F1–F3 → score F4 (pooled OOS n=3,076).")
a("- **Primary calibration methods (each fit on training rows only):**")
a("  - `isotonic`: sklearn `IsotonicRegression(out_of_bounds=\"clip\", y_min=0.001, y_max=0.999)` on `model_p`.")
a("  - `platt`: logistic regression (C=1e6) on `logit(model_p)`.")
a("  - `beta`: logistic regression (C=1e6) on `[log(p), −log(1−p)]`.")
a("  - `linear_ols`: least-squares `hit = a + b·model_p`, clipped to [0.001, 0.999].")
a("  - `shrink_base_w`: `p' = (1−w)·model_p + w·hit_rate_train` for w ∈ {0.05, 0.10, 0.20, 0.30, 0.50}.")
a("  - `shrink_price_w`: `p' = (1−w)·model_p + w·price` for the same w grid.")
a("  - **Per-market / per-side / per-live variants:** hierarchical maps fitted separately for each group where the training fold has **≥100 rows**, otherwise the global map is used. Groupings: `mtype2` (13 market types), `family` (`prop_pts`, `prop_reb`, `prop_ast`, `prop_3pt`, `prop_other`, `game_total`, `game_spread`, `game_ml`), `side` (yes/no) and `live_seg` (live/pregame/unknown). Per-group method set: `isotonic`, `platt`, `beta`, `linear_ols`, `shrink_base_0.10`, `shrink_base_0.25`.")
a("- **Primary variant grid:** 14 global variants (isotonic, Platt, beta, linear_ols, 5 shrink_base, 5 shrink_price) + 4 grouping schemes × 6 methods = **38 variants**, evaluated on two slices (`all` rows, and `price in [0.80, 0.95)`) = **76 tests**.")
a("- **Statistics:** for each forecast vs a reference (raw `model_p` or price), the paired per-row Brier difference is `loss_ref − loss_var` (positive = variant better). One-sided **game-cluster** and **date-cluster robust z tests** are computed with the cluster CR1 variance; `p_cons = max(p_game, p_date)` (conservative). Log-loss deltas and Brier deltas are both reported. Fold stability requires ≥2 valid OOS folds (n≥30) and all valid folds positive plus pooled positive.")
a("- **Multiple testing:** BH q=0.10 and Bonferroni (0.05/V and 0.10/V) applied within each family: primary family V=76 (all 38 variants × 2 slices; conservative combined family), Kalshi 85–95 family V=21, historical real-vig family V=26. A primary discovery candidate requires BH q≤0.10 vs **both** raw `model_p` and price, pooled ΔBrier>0 vs both, and fold stability vs both. Verdicts (holdout scored once): **CONFIRMED** = discovery candidate and holdout ΔBrier>0 vs raw and vs price (holdout n≥20); **NOT CONFIRMED** = discovery fails or holdout direction flips; **INCONCLUSIVE** = holdout n<20.")
a("- **Supporting 1 — Kalshi 85–95 NBA price calibration:** NBA rows of `kalshi_legs_85_95.csv.gz` (13,615 legs, 55 dates, 393 games, 2026-10-21..2026-12-26; all pre-holdout). Four chronological folds by cumulative row share: F1=3,509, F2=4,003, F3=3,423, F4=2,680; expanding OOS on F2–F4 (n=10,106, 30 dates, 207 games). Forecast is `ask`; 21 variants: 9 global (isotonic, Platt, beta, linear, shrink_base 0.05..0.50) + `stat_family` and `side` groupings × 6 methods (min group n=200). No external holdout exists in this file.")
a("- **Supporting 2 — historical real-vig fair calibration:** `fs_parlay_legs.parquet` NBA rows with `price_source == \"consensus_main\"` only (147,886 rows: 2023-24=49,424; 2024-25=50,512; 2025-26=47,950; four player-prop markets pts/reb/ast/tpm, balanced YES/NO main-line sides; 476 dates, 1,297 gids). Season walk-forward: fit 2023-24 → score 2024-25; fit 2023-24+2024-25 → score 2025-26 (pooled OOS n=98,462, 323 dates, 874 games). `translated_main_fair` (fair==ask, zero-vig synthetic) rows are excluded at input (0 used). 26 variants (14 global + market grouping × 6 + side grouping × 6; min group n=500).")
a("- **Guardrails:** NBA only; no synthetic-ask rows used (0 `translated_main_fair` rows in any analysis); no ROI/EDGE or maker-fill claim (no maker-priced simulation run); no live models/recorders/ports/databases touched; no credentials read or printed; no git commit/push. **Compute offload (CoS-108):** both discovery and holdout runs executed on Agent37 Tier 2 (8 GB, 4 vCPU; job time 18.8s discovery, 8.5s holdout) using `research/freebuff_runs/gb200_008_work/gb200_008_calib.py`; local Python only built compact summaries/tables. **Disk hygiene:** no prediction CSV/parquet dumps were written; only compact ledgers/JSON/scripts remain under `research/freebuff_runs/gb200_008_work/`; no shared input parquet was modified.")
a("")
a("## Primary results — baselines and references")
a("")
a("| Sport | Reference | Slice | n | Games | Dates | Hit | Mean price | Mean model_p | Brier model | Brier price | Brier Δ model−price (×1000) | LogLoss model | LogLoss price | p_cons (model>price) |")
a("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for _, r in RD.iterrows():
    a(f"| NBA | raw `model_p` vs price (discovery OOS) | {r['slice']} | {int(r['n'])} | {int(r['games'])} | {int(r['dates'])} | {pct(r['hit'])} | {pct(r['price_mean'])} | {pct(r['model_mean'])} | {b4(r['brier_model'])} | {b4(r['brier_price'])} | {k(r['d_brier_model_vs_price'])} | {r['ll_model']:.4f} | {r['ll_price']:.4f} | {max(r['p_game'], r['p_date']):.3f} |")
for _, r in RH.iterrows():
    if r['reference'] == 'raw_model_vs_price_holdout':
        pp = r['p_game']
        a(f"| NBA | raw `model_p` vs price (holdout, scored once) | {r['slice']} | {int(r['n'])} | {int(r['games'])} | {int(r['dates'])} | {pct(r['hit'])} | {pct(r['price_mean'])} | {pct(r['model_mean'])} | {b4(r['brier_model'])} | {b4(r['brier_price'])} | {k(r['d_brier_model_vs_price'])} | {r['ll_model']:.4f} | {r['ll_price']:.4f} | {pp:.3f} (p_game) |")
a("")
a("| Sport | Reference | Slice | n | Dates | Hit | Mean price | Mean model_p | Mean cal_p | Brier model | Brier cal_p | Brier price | LogLoss model | LogLoss cal_p | LogLoss price |")
a("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for _, r in RC.iterrows():
    a(f"| NBA | existing `cal_p` subset (discovery, 2026-11-28..12-26) | {r['slice']} | {int(r['n'])} | {int(r['dates'])} | {pct(r['hit'])} | {pct(r['price_mean'])} | {pct(r['model_mean'])} | {pct(r['cal_mean'])} | {b4(r['brier_model'])} | {b4(r['brier_cal'])} | {b4(r['brier_price'])} | {r['ll_model']:.4f} | {r['ll_cal']:.4f} | {r['ll_price']:.4f} |")
for _, r in RH.iterrows():
    if r['reference'] == 'existing_cal_p_holdout_subset':
        a(f"| NBA | existing `cal_p` subset (holdout, {r['date_min']} only) | {r['slice']} | {int(r['n'])} | {int(r['dates'])} | {pct(r['hit'])} | {pct(r['price_mean'])} | {pct(r['model_mean'])} | {pct(r['cal_mean'])} | {b4(r['brier_model'])} | {b4(r['brier_cal'])} | {b4(r['brier_price'])} | {r['ll_model']:.4f} | {r['ll_cal']:.4f} | {r['ll_price']:.4f} |")
a("")
a("Note: on holdout rows with `cal_p`, `cal_p` equals `model_p` exactly (copy), so the cal_p and model numbers are identical there.")
a("")
a("## Candidate and full variant table — all NBA model_p rows (discovery OOS)")
a("")
a("All 38 primary variants; discovery OOS n=3,076 (144 games, 19 dates). `ΔBrier` positive means the variant has lower Brier than the reference. Verdict is from the single holdout scoring pass (n=220). **No variant is a discovery candidate (0 pass BH vs price), so every verdict is NOT CONFIRMED.**")
a("")
a("| Sport | Rule / variant | Disc n | Disc hit | Disc price | Disc Brier var | Disc Brier price | ΔBrier vs raw (×1000) | ΔBrier vs price (×1000) | BH q vs price | Folds pos raw | Folds pos price | Hold n | Hold hit | Hold price | Hold Brier var | Hold Brier price | Hold ΔBrier vs price (×1000) | Verdict |")
a("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
dall = M[M.slice == 'all'].sort_values('disc_d_brier_vs_raw', ascending=False)
for _, r in dall.iterrows():
    a(f"| NBA | `{r['variant_id']}` | {int(r['disc_n_eval'])} | {pct(r['disc_hit'])} | {pct(r['disc_price_mean'])} | {b4(r['disc_brier_var'])} | {b4(r['disc_brier_price'])} | {k(r['disc_d_brier_vs_raw'])} | {k(r['disc_d_brier_vs_price'])} | {r['disc_bh_q_price']:.3f} | {int(r['disc_folds_pos_raw'])}/{int(r['disc_folds_valid_raw'])} | {int(r['disc_folds_pos_price'])}/{int(r['disc_folds_valid_price'])} | {int(r['holdout_n'])} | {pct(r['holdout_hit'])} | {pct(r['holdout_price_mean'])} | {b4(r['holdout_brier_var'])} | {b4(r['holdout_brier_price'])} | {k(r['holdout_d_brier_vs_price'])} | **{r['verdict']}** |")
a("")
a("Discovery BH q=0.10 vs raw `model_p`: **10 of 76** variant×slice rows pass (the five `shrink_price` variants in both slices; Bonferroni 0/76). Discovery BH q=0.10 vs price: **0 of 76** (Bonferroni 0/76). The discovery-passing variants (all five `all|shrink_price_*` levels) are still behind price on every discovery slice and in the holdout band, hence NOT CONFIRMED.")
a("")
a("## 80–95% band results (priority band)")
a("")
a("Discovery OOS band n=2,394 (142 games, 19 dates); holdout band n=169 (10 games, 2 dates). Top variants by discovery ΔBrier vs raw, plus the top price comparisons:")
a("")
a("| Sport | Rule / variant | Disc n | Disc hit | Disc price | Disc Brier var | Disc Brier price | ΔBrier vs raw (×1000) | ΔBrier vs price (×1000) | BH q vs price | Folds pos raw | Folds pos price | Hold n | Hold hit | Hold price | Hold Brier var | Hold Brier price | Hold ΔBrier vs price (×1000) | Verdict |")
a("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
dband = M[M.slice == 'band80_95'].sort_values('disc_d_brier_vs_raw', ascending=False)
show_ids = list(dband.head(8)['variant_id']) + list(M[M.slice == 'band80_95'].sort_values('disc_d_brier_vs_price', ascending=False).head(4)['variant_id'])
seen = []
for vid in show_ids:
    if vid in seen: continue
    seen.append(vid)
    r = dband[dband.variant_id == vid].iloc[0]
    a(f"| NBA | `{r['variant_id']}` | {int(r['disc_n_eval'])} | {pct(r['disc_hit'])} | {pct(r['disc_price_mean'])} | {b4(r['disc_brier_var'])} | {b4(r['disc_brier_price'])} | {k(r['disc_d_brier_vs_raw'])} | {k(r['disc_d_brier_vs_price'])} | {r['disc_bh_q_price']:.3f} | {int(r['disc_folds_pos_raw'])}/{int(r['disc_folds_valid_raw'])} | {int(r['disc_folds_pos_price'])}/{int(r['disc_folds_valid_price'])} | {int(r['holdout_n'])} | {pct(r['holdout_hit'])} | {pct(r['holdout_price_mean'])} | {b4(r['holdout_brier_var'])} | {b4(r['holdout_brier_price'])} | {k(r['holdout_d_brier_vs_price'])} | **{r['verdict']}** |")
a("")
a("Band baseline: raw `model_p` Brier 0.10295 vs price 0.10149 discovery (Δ −0.00146); holdout 0.06431 vs 0.06123 (Δ −0.00308). All 38 band-slice variants are NOT CONFIRMED; 0 pass BH vs price.")
a("")
a("### Calibration by price band (discovery model rows n=3,622; holdout n=220)")
a("")
a("| Slice | Price band | n | Games | Dates | Hit | Mean price | Mean model_p | Gap model−hit | Gap price−hit | Brier model | Brier price |")
a("|---|---|---|---|---|---|---|---|---|---|---|---|")
for label, rows in [('Discovery', S['primary_band_table_discovery']['discovery_all_model_rows']),
                    ('Holdout', H['holdout_band_table'])]:
    for r in rows:
        if r['band'] == '0.00-0.80':
            continue
        a(f"| {label} | {r['band']} | {r['n']} | {r['games']} | {r['dates']} | {pct(r['hit'])} | {pct(r['price_mean'])} | {pct(r['model_mean'])} | {100*r['gap_model_minus_hit']:+.2f}pp | {100*r['gap_price_minus_hit']:+.2f}pp | {b4(r['brier_model'])} | {b4(r['brier_price'])} |")
a("")
a("### Calibration by `model_p` bin (descriptive; not a tested variant)")
a("")
a("| Slice | `model_p` bin | n | Games | Dates | Mean model_p | Hit | Mean price | Gap model−hit | Brier model | Brier price |")
a("|---|---|---|---|---|---|---|---|---|---|---|")
for label, rows in [('Discovery', AUX['discovery']), ('Holdout', AUX['holdout'])]:
    for r in rows:
        if r['model_bin'] == '0.00-0.80':
            continue
        a(f"| {label} | {r['model_bin']} | {r['n']} | {r['games']} | {r['dates']} | {pct(r['model_mean'])} | {pct(r['hit'])} | {pct(r['price_mean'])} | {100*r['gap_model_minus_hit']:+.2f}pp | {b4(r['brier_model'])} | {b4(r['brier_price'])} |")
a("")
a("## Supporting check 1 — Kalshi 85–95c NBA price calibration")
a("")
a("- **Universe:** 13,615 NBA legs, 55 dates, 393 games, 2026-10-21..2026-12-26 (all pre-holdout; no external holdout in this file). Hit **89.18%** vs mean ask **90.35%** (gap **−1.17pp**); Brier(ask) **0.09587**; logistic calibration slope **0.787**, intercept **0.338** (over-confident ask). OOS folds 2–4 (n=10,106, 30 dates, 207 games): hit 89.46% vs ask 90.23% (gap −0.77pp; p_cons for hit>ask = 0.97, i.e., not positive).")
a("- **Variants:** 21 (9 global + stat_family×6 + side×6). **0/21 pass BH q=0.10; 0/21 pass Bonferroni.** Best Brier gain vs raw ask +0.000035 (`all|shrink_base_0.20`, p_cons=0.207, q=0.869, 2/3 folds positive). Full ledger: `final/support_kalshi85_ledger.csv`.")
a("")
a("| Stat family | n | Games | Hit | Mean ask | Gap hit−ask | Brier ask |")
a("|---|---|---|---|---|---|---|")
for r in S['kalshi85_descriptive']['by_stat_family']:
    a(f"| {r['stat_family']} | {r['n']} | {r['games']} | {pct(r['hit'])} | {pct(r['ask_mean'])} | {100*r['gap_hit_minus_ask']:+.2f}pp | {b4(r['brier_ask'])} |")
a("")
a("| Ask bin | n | Hit | Mean ask | Gap hit−ask |")
a("|---|---|---|---|---|")
for r in S['kalshi85_descriptive']['by_ask_bin']:
    a(f"| {r['ask_bin']} | {r['n']} | {pct(r['hit'])} | {pct(r['ask_mean'])} | {100*r['gap_hit_minus_ask']:+.2f}pp |")
a("")
a("## Supporting check 2 — historical real-vig consensus fair (3 NBA seasons)")
a("")
a("- **Universe:** 147,886 rows (2023-24 49,424; 2024-25 50,512; 2025-26 47,950), 476 dates, 1,297 games, markets pts/reb/ast/tpm, balanced YES/NO main-line sides. `consensus_main` (real-vig) only; `translated_main_fair` synthetic rows excluded (0 used). Main-line fair is near 0.50 (only 0.012% of rows have fair≥0.80), so this panel gives no evidence for the 80–95% band.")
a("- **Season walk-forward OOS (n=98,462):** raw fair Brier **0.24505** vs ask **0.24618** (log loss 0.68309 vs 0.68538); fair beats ask only because ask adds vig. **3 of 26** variants pass BH q=0.10 vs raw fair (`side|platt`, `side|beta`, `side|linear_ols`) with a negligible **+0.00026** Brier gain (2/2 folds positive; 0 pass Bonferroni vs fair). 25/26 “beat ask” because raw fair already beats the vigged ask — not a high-probability edge claim. Full ledger: `final/support_hist_realvig_ledger.csv`.")
a("")
a("| Variant | n | Brier var | Brier fair | Brier ask | ΔBrier vs fair (×1000) | ΔBrier vs ask (×1000) | p_cons vs fair | BH q vs fair | Folds pos |")
a("|---|---|---|---|---|---|---|---|---|---|")
for _, r in HL.sort_values('d_brier_vs_raw', ascending=False).head(5).iterrows():
    a(f"| `{r['variant_id']}` | {int(r['n_eval'])} | {b4(r['brier_var'])} | {b4(r['brier_raw'])} | {b4(r['brier_price'])} | {k(r['d_brier_vs_raw'])} | {k(r['d_brier_vs_price'])} | {r['p_cons_raw']:.4f} | {r['bh_q_raw']:.3f} | {int(r['folds_pos_raw'])}/{int(r['folds_valid_raw'])} |")
a("")
a("## Multiple-testing ledger and variant count")
a("")
a("- **Primary family (real NBA ticket legs, `model_p`):** 38 fitted variants × 2 evaluation slices = **76 tests**; BH q=0.10 pass vs raw = **10/76** (5 unique variants: `all|shrink_price_0.05..0.50` in both slices); BH q=0.10 pass vs price = **0/76**; Bonferroni 0.05/76 pass vs raw = 0, vs price = 0. Discovery candidates = **0** (all slice and band slice). Holdout verdicts: **all 76 NOT CONFIRMED** (0 CONFIRMED, 0 INCONCLUSIVE).")
a("- **Kalshi 85–95c NBA price family:** **21 tests**; BH q=0.10 pass = **0/21**; Bonferroni 0/21; internal temporal OOS only, no external holdout.")
a("- **Historical real-vig fair family:** **26 tests**; BH q=0.10 pass vs raw fair = **3/26**; Bonferroni vs raw = 0; BH q=0.10 vs ask = 25/26 (vig effect only; 0 meaningful edge).")
a("- **Total fitted variants:** **85** = 38 primary + 21 Kalshi 85–95 + 26 historical. **Total logged tests:** **123** = 76 + 21 + 26. References (raw `model_p`, price, existing `cal_p`) are logged separately and excluded from multiplicity counts.")
a("")
a("**Files** (all under `research/freebuff_runs/gb200_008_work/`): `gb200_008_calib.py`; `final/primary_final_ledger.csv` (discovery + holdout merged, 76 rows); `final/primary_variant_ledger_discovery.csv`; `final/primary_reference_discovery.csv`; `final/primary_existing_cal_reference_discovery.csv`; `final/holdout_references.csv`; `final/support_kalshi85_ledger.csv`; `final/support_hist_realvig_ledger.csv`; `final/frozen_maps.json`; `final/frozen_manifest.json`; `final/discovery_summary.json`; `final/holdout_summary.json`; `final/aux_model_bin_calibration.json`; `build_report.py`.")
a("")
a("## Limitations and counterarguments")
a("")
a("- **Holdout is tiny:** 220 model legs, 10 games, 2 dates (169 legs in the 80–95 band); the 0.80–0.85 holdout cell has n=5 (all hits). Holdout game-cluster p-values are descriptive; a 2-date date-cluster test is undefined, so holdout inference relies on game-cluster p. Holdout 0.90–0.95 ran hot (96.26% hit) and inflated all band numbers; a single bucket cannot establish a rule.")
a("- **Model coverage:** `model_p` is present on 3,622/5,475 (66.2%) discovery NBA legs and 220/307 (71.7%) holdout legs; the band holdout is 169/240 (70.4%). Rows without `model_p` cannot be calibrated and are not in the primary comparison (the full-band hit vs price benchmark is covered in other GB-200 lanes).")
a("- **Time-varying calibration:** the raw model's probability level drifted across discovery folds (mean 0.801 in F1 vs 0.893 in F4; hit 0.885 vs 0.895). This is why maps fitted on earlier dates (isotonic/Platt/beta/linear) generated negative OOS Brier deltas. A recalibration fitted only on recent dates might behave differently, but that would need its own frozen holdout test; no such variant was adopted or confirmed here.")
a("- **Calibration vs selection:** this lane tests proper scoring (Brier/log loss) of the *level* of probabilities, not whether `model_p − price` ranks legs or selects the better side. The 80–95% band uses the price as the band key; the model's own bins are descriptive only. No ROI, taker/maker edge, or maker-fill claim is made. Existing `cal_p` on holdout equals `model_p` (copy), so it cannot be credited with a holdout improvement.")
a("- **Supporting panels have limits:** Kalshi 85–95c ends 2026-12-26 (no holdout rows after that), and the historical real-vig consensus panel is main-line (~0.50) player props only, with synthetic `translated_main_fair` rows excluded; neither can independently confirm a high-probability calibration upgrade. The prior calibration study (FBQ-FS-20261229-1534-0096 v2) also found no robust OOS calibration gain vs fair on real F3 Kalshi asks, consistent with this lane.")
a("- **Multiple testing:** BH q=0.10 was applied within each family; primary tests were combined across both slices (76) to avoid slice-shopping. Under the stricter Bonferroni threshold, no variant passes even vs raw `model_p`.")

OUT.write_text('\n'.join(lines) + '\n')
print('wrote', OUT, len('\n'.join(lines)), 'chars', len(lines), 'lines')
