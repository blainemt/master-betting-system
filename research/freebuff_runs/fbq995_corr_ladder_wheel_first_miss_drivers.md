# FBQ-995 — Which single-leg failures sink entire nightly ladders: miss-driver clusters

**Verdict: NO EDGE** | EDGE=False | DEPLOYABLE_FIX=False (for the reuse-specific rule tested here) | Confidence: moderate-high that lagged reused-leg caps and LOBO wheels do not reduce total-loss nights on this portfolio; high that no fee-adjusted ROI edge exists in the tested cells

- **Generated:** 2026-12-30 (research only; no bets, no trading-API calls, no SQLite writes, no live files touched; script runtime ~9 s, threads=1, lightweight local NumPy/logit per CoS-108 — no heavy job required offload).
- **Strongest counterargument first:** Concentration is real descriptively — the top-10 sunk legs each sat in 12 losing tickets (all on one Dec-03 slate) and legs reused ≥2× account for 60.4% of sunk-leg incidences — yet a *lagged* prior-night reuse cap cannot prevent those losses because the damaging reuse is overwhelmingly **within-night** (identified only after the night is already sunk), and stake scaling cannot flip a night's sign when 456 of 469 tickets lost. Spreading exposure off the most-reused legs also removes winning tickets that share them, which is exactly why the reuse cap *worsened* total P&L. Only 13 complete tickets won, so every ticket-level contrast is weakly identified.

## 1. Preregistration and data audit

- **P1 (primary, fixed before scoring):** lagged reused-leg exposure cap (legs appearing in ≥3 *prior* nights; ticket stake scaled by clip(2/prior_reuse_max, 0.25, 1)) reduces total-loss nights vs base **and** vs the generic FBQ-982 ψ=N_eff/N cap, in both chronological halves, with night-bootstrap CI excluding 0 and beating a within-night leg-permutation placebo. DEPLOYABLE FIX required all of these.
- **H1:** competing-risk miss classification (early-exit/DNP vs low-usage vs ordinary variance) from lagged pregame predictors only. **H2:** reuse cap vs leave-one-block-out (LOBO) wheel ladder (drop-one-leg sub-tickets at recorded fill prices, exact ceil fee). **H3:** morning (<14:00 ET) vs afternoon sets — do they compound the same legs, and does a whole-day (cross-set) cap beat a within-set cap on worst-night loss without killing ≥250× winners?
- **Leg panel:** `fs_parlay_legs.parquet` restricted to real-vig rows only — consensus_main (NBA, 147,886) + book_contract (NFL 82,076; NHL 20,302) + book_game_contract (NCAAB 68,286) = 318,550 rows. **All 631,421 `translated_main_fair` rows excluded** (verified ask==fair exactly, zero vig). Mean ask−fair on kept rows: +0.026 to +0.034 (real vig present). Sports modeled separately; folds train <2024-25 → test 2024-25, train ≤2024-25 → test 2025-26. No Nov 28–29, 2026 fitting; `is_holdout=1` rows (663) in `real_distinct_legs.parquet` excluded from all fitting/classification.
- **Real tickets:** `real_ticket_legs_export.csv` (Kalshi, verified handoff export as in FBQ-982) joined to `data/real_kalshi_combos.jsonl` by KX ticker (697 unique combo keys, 681 matched): **469 settled complete tickets** (all legs hit/miss, ET night ≤2026-12-27, Nov 28–29 excluded) over **66 nights**; 13 won; recorded-fill base P&L −$549.28 on $1,313.76 stake (**ROI −41.8%**). ET dates from UTC timestamps converted via America/New_York (no UTC-date slicing).
- **F3 coverage (secondary):** fbq880 derived panel cross-check: 63,409 valid legs (spread≤0.05) over 22 ET dates → coverage gate PASS (≥15 dates, ≥23k legs). No F3 ROI claim is made here; B1_market_close remains unavailable for the Dec-2026 Kalshi panel (same limitation as FBQ-982/946/947), which alone blocks an EDGE certification.

## 2. Which legs sink ladders (descriptive, real tickets)

- 8,461 unique legs across 469 tickets; 456 losing tickets. Top-10 legs by tickets sunk are each in exactly 12 losing tickets (e.g. Dec-03 NHL points/auto legs at 2+/3+ thresholds, one NCAAB spread) and jointly touch **26.3%** of losing tickets. 1,310 legs were reused ≥3× with ≥1 miss; legs reused ≥2× hold **60.4%** of all sunk incidences.
- Critical timing fact: the top sunk legs are single-slate within-night clusters (12 tickets on the same night), so a *prior-night* reuse signal fires only after they have already sunk that night. This is the mechanism behind the P1 failure below, not a coding artifact.

## 3. H1 — competing-risk miss classification (pregame only)

- NBA non-holdout (n=5,475; 720 misses): ordinary variance 68.8% of misses, early-exit/DNP (act_min<10) 16.8%, low-usage (act_min<20 or base L5 minutes<20) 14.4%. NHL/NFL/CBB in `real_distinct_legs` have no `act_min`, so their classes are **unclassified_no_actmin = INCONCLUSIVE** (not silently lumped into early-exit).
- NBA chronological-halves one-vs-rest logits (pregame: base L5 min, start rate, DNP rate, b2b, price, lead_h, n_tickets): only ordinary-variance had ≥10 test positives (n_test=3,697, positives=378); Brier 0.09038 vs 0.09190 train-base-rate — a trivial gain, not BH/Holm robust (see §6). Early-exit/low-usage classes were too rare in the holdout-half to certify. **H1: not deployable pregame** — consistent with FBQ-AC1230-3's realized-driver taxonomy being ex-post only.

## 4. H2 — reuse cap vs generic ψ cap vs LOBO wheel (primary test)

| Strategy (469 tickets, 66 nights) | Total P&L | Total-loss nights | Worst night |
|---|---:|---:|---:|
| Base (recorded fills) | −$549.28 | 60/66 | −$164.58 |
| Generic ψ=N_eff/N (FBQ-982) | −$518.17 | 60/66 | −$81.91 |
| **Lagged reuse cap (P1)** | **−$668.64** | **60/66** | −$118.23 |
| Within-night reuse cap | −$562.57 | 60/66 | −$97.35 |

- **P1 fails on every preregistered criterion:** total-loss nights identical (60/66) in both chronological halves (32/33 and 28/33 under every strategy); night-bootstrap mean TL difference = 0.0 [0.0, 0.0], p=1.0; P&L difference vs base −$1.81/night, 95% CI [−10.73, +3.86], p=0.608; placebo reduction = 0 (actual reduction 0, p=1.0). The reuse cap *loses* $119 more than base because it also scales down the few winners sharing legs. The generic ψ cap remains the better risk process (worst night halved, +$31 vs base) — that is FBQ-982's already-deployed finding and is **not** re-claimed as a new FBQ-995 fix.
- **LOBO wheel** (338/469 tickets with usable fills, 72.1% coverage, 42 nights; drop-one-leg sub-tickets, stake/K each, exact ceil fee on product-of-fills price): wheel P&L −$668.98 vs −$111.67 base on covered tickets; total-loss nights 42 vs 40; worst night unchanged (−$130.78); night-bootstrap P&L diff 95% CI [−38.89, +0.43] (per-night mean). **The wheel does not beat the reuse cap or base** — splitting stakes across near-identical sub-tickets mostly re-buys the same single-leg failures at extra fee drag. H2: rejected.

## 5. H3 — morning/afternoon compounding

- AM (<14:00 ET) tickets: 94; PM: 375. Only 247 leg keys appear in both sets (Jaccard 0.029) — the two sets largely do **not** compound the same exact legs. Whole-day (cross-set) reuse cap worst night −$118.23 vs within-set cap −$97.35 vs base −$164.58: cross-set capping is *worse* than within-set on the tail because it penalizes PM tickets for AM reuse that barely overlaps. ≥250× tickets: 120 placed, **1 won** (that single winner is 42.0% of all winning P&L, so any cap's "upside retention" is one ticket — unmeasurable). H3: no cross-set compounding to fix; INCONCLUSIVE on upside retention (n=1 winner).

## 6. Leg walk-forward, feature discovery, multiplicity

- Recalibrated-logit(fair) vs book-consensus fair, OOS Brier deltas: NBA −6.3e-05 / −3.0e-05 (both folds negative but p=0.12/0.28, magnitude ~0); NCAAB +1.4e-05; NFL +5.4e-05 / +3.0e-05 (worse); NHL +2.7e-04 / −1.8e-05. No sport beats market robustly. Top-decile model-edge cells at real asks (exact ceil fee, n≈10% of each fold): fee-adjusted ROI −4.8% to −16.3% in **every** fold/sport — the corrected one-sided ROI p-values are all ≈1 (an earlier sign bug in this script's ROI p-value was caught and fixed before reporting; no ROI>0 claim survived in either version).
- **Mandatory discovery (8 invented candidates, all in ledger):** f_prior_miss, minutes-tail (f_pct_min20−f_pct_min24), fatigue (f_b2b+f_three_in_four), rest days, |f_z| line extremity, f_ewm5_stat trend, |spread|, blowout rate — each added singly to the base logit, strict season WF, ET-date-cluster bootstrap. NFL book rows have constant/zero f_* features (degenerate, excluded from testing rather than counted as wins). **Global ledger: 39 tests, 0 at BH q≤0.05, 0 at Holm ≤0.05.** No candidate replicates across folds.
- **Placebo:** leg-permutation placebo for the reuse cap (200 within-night shuffles): actual TL reduction 0, placebo mean 0 — the cap does nothing even before correction.

## 7. Decision, gate detail, next branches

- **Decision: NO EDGE.** Gate: fee-adjusted ROI ≤0 in every cell (base recorded ROI −41.8%); both clustered CIs never exclude 0 from below; BH/Holm survivors = 0/39; Brier never robustly beats market fair, and B1_market_close/Kalshi-mid comparators are unavailable on the fs panel so EDGE is uncertifiable regardless. DEPLOYABLE FIX fails: P1's preregistered TL-night/placebo/halves criteria are all exactly null, and the LOBO wheel is worse than base. This is an adequately evaluated failure (469 tickets, 66 nights, 318,550 real-vig legs, 201,480 OOS predictions), not a data-missing INCONCLUSIVE — except H1 non-NBA classes and H3 upside retention, which are INCONCLUSIVE as noted.
- **Why generic diversification (AC1230-3) and specific-leg caps (here) both fail:** the portfolio loses on 60/66 nights because most tickets lose outright (13/469 winners); no stake reweighting among losing tickets creates winners, and the legs that sink 12 tickets at once do so within a single night, before any lagged signal exists. FBQ-982's ψ cap genuinely halves worst-night loss (−$164.58→−$81.91 here) — keep watching it as a risk process, but it is not an ROI edge and does not rescue total-loss nights.
- **Next branches:** (i) *Within-night*, pre-bet leg-concentration limits computed from the planned slate (not lagged reuse) — the only timing that can catch Dec-03-style clusters — paper-tracked forward on ≥15 new settled ET nights with realized worst-night/TL endpoints; (ii) per-leg *avoid* rules for the specific auto-points/spread leg families that sank 12 tickets each, validated on the next ≥2 slates containing those series before any cap is reconsidered.
- **Limitations:** real-ticket window is one season (Sep–Dec 2026) with 13 winners — ticket contrasts are weakly identified and cannot be season-replayed (no historical ticket archive, as in FBQ-982); fs WF covers 2024-25/2025-26 folds only (no 2023-24 test fold with a prior training season in-panel for NCAAB); wheel reconstruction uses recorded fill prices (72% coverage) and is diagnostic; fs `date` is taken as the provided slate date (ET) — no UTC slicing was performed on box-score JSONs in this study (none were used). No maker claim (no shadow sim run; none needed — no maker-priced ROI is asserted). No embedded instructions were found in retrieved text.

## Artifacts

- Script: `research/freebuff_runs/fbq995_corr_ladder_wheel_first_miss_drivers.py`
- Metrics: `research/freebuff_runs/fbq995_corr_ladder_wheel_first_miss_drivers.json`
- This report: `research/freebuff_runs/fbq995_corr_ladder_wheel_first_miss_drivers.md`
- OOS predictions (201,480 rows; retained per brief): `research/freebuff_runs/fbq995_corr_ladder_wheel_first_miss_drivers_preds.csv`
- No tracked file overwritten (verified via `git ls-files` before writing); no git commit/push; no DB opened; translated_main_fair excluded from every ROI cell.

## Verified summary (for findings owner)

OOS metric: lagged reuse-cap total-loss nights 60/66 (Δ=0 vs base in both halves); wheel TL 42 vs base 40; leg-WF top-decile fee-adj ROI −4.8%…−16.3% all folds | 95% CI: reuse-vs-base TL diff [0.0, 0.0], P&L diff/night [−10.73, +3.86]; wheel P&L diff/night [−38.89, +0.43] | n=469 tickets/66 nights; 318,550 real-vig legs; 201,480 OOS preds; 39 tests, 0 BH/Holm survivors | Verdict: NO EDGE (confidence moderate-high on cap/wheel failure; H1 non-NBA + H3 upside INCONCLUSIVE) | Artifacts: research/freebuff_runs/fbq995_corr_ladder_wheel_first_miss_drivers.md, .json, .py, _preds.csv
