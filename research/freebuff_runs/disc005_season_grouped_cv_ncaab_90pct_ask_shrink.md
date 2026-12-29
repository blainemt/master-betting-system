# DISC-005: Season-grouped CV of an ask-shrink rule for NCAAB 90%+ legs

**Verdict: INCONCLUSIVE** — The leave-one-season-out shrink weight (`w ≈ 0.93`) beats the raw ask on **both** complete held-out seasons in point estimate (log-loss +0.000921 on 2025-26 and +0.001090 on 2024-25), meeting the literal step-5 condition, but both game-clustered 95% CIs include 0, BH/Holm fail, the pooled weight profile CI includes `w=1`, and the fair≥0.90 selection sensitivity flips sign in one held-out season. The partial 2026-27 real-ask panel (not fully settled, not pass-eligible) supports the shrink with CI excluding 0. No fee/RFQ survival, so no EDGE and no certified production replacement.

## Scope and hard rules
- Research only. No SQLite/database was opened (all inputs are derived parquet/jsonl). No bets, no trading API, no live model/recorder/loop/watchdog/port 8787/running process touched, no credential file read, no git commit/push, no queue edit.
- All new files are inside `research/freebuff_runs/`: this report, the script, and one compact JSON. No raw prediction CSV/parquet dumps were written, so no disk cleanup was needed.
- Selection: NCAAB `book_game_contract` rows with **ask ≥ 0.90**, one row per leg, with ask, outcome, season.
- Historical asks are **vig-inclusive book prices** (`ask > fair`, median ask−fair = 0.0372), not `translated_main_fair` zero-vig synthetic rows. No ROI/EDGE claim is made from them. Real Kalshi side asks are used only in the clearly-labelled partial 2026-27 diagnostic.
- Guardrail 3 (maker adverse-selection simulation) is **not triggered**: no maker-priced ROI/EDGE claim is made; fee/RFQ survival is reported as a probability diagnostic only.
- Guardrail 2 (ET slate dates / full F3 coverage): the F3 audit converts `game_start_utc` to `America/New_York` ET `slate_date` before counting dates. Multi-date `quote_time_log` + `results.jsonl` coverage: Dec 1–16 2026 = 627,767 rows / 38,214 legs across 3 sports (NBA 16,139 / 11 dates; NCAAB 18,569 / 489 games / 14 dates; NHL 3,506 / 12 dates); all-window Dec 3–24 = 21 dates / 57,450 legs / 932 games. The NCAAB panel used for the partial diagnostic has 43 dates and 51,799 legs (17,239 with ask≥0.90); `real_kalshi_combos.jsonl` alone was never used.
- `n_days >= 14`: held-out seasons have 127 and 129 ET dates (pooled 256 dates); partial 2026-27 panel has 43 dates (NOV 27, FWD 16).
- No 2026 Nov 28–29 fitting: the 2024-25 and 2025-26 seasons predate that blackout; the partial 2026-27 panel splits NOV (Nov 1–27) and FWD (Dec 1–16), so 2026-11-28/29 is absent.

## 1. Coverage audit

| Source / slice | Rows | Games | ET dates | Date range | Mean ask | Mean hit | ask−hit |
|---|---:|---:|---:|---|---:|---:|---:|
| Historical 2024-25 (`book_game_contract`, ask≥0.90) | 1,201 | 1,201 | 127 | 2024-11-04 → 2025-03-23 | 0.9522 | 0.9400 | +1.21 pp |
| Historical 2025-26 (`book_game_contract`, ask≥0.90) | 1,130 | 1,130 | 129 | 2025-11-03 → 2026-03-22 | 0.9529 | 0.9442 | +0.86 pp |
| **Historical pooled** | **2,331** | **2,331** | **256** | — | **0.9525** | **0.9421** | **+1.04 pp** |
| Sensitivity: fair≥0.90 | 1,470 | — | — | 2024-25/2025-26 | — | — | — |
| Sensitivity: `f_p_model`≥0.90 | 1,918 | — | — | 2024-25/2025-26 | — | — | — |
| Partial 2026-27 real Kalshi ask, a≥0.90 (NOV) | 11,487 | 1,155 | 27 | 2026-11-01 → 2026-11-27 | 0.9520 | 0.9274 | +2.46 pp |
| Partial 2026-27 real Kalshi ask, a≥0.90 (FWD) | 5,752 | 538 | 16 | 2026-12-01 → 2026-12-16 | 0.9577 | 0.9445 | +1.31 pp |
| **Partial 2026-27 pooled** (not pass-eligible) | **17,239** | **1,693** | **43** | 2026-11-01 → 2026-12-16 | **0.9533** | **0.9331** | **+2.02 pp** |

Historical rows are moneyline only and there is one 90%+ side per game (2,331 rows / 2,331 gids, 40 distinct ask values). The 2026-27 season is incomplete (data through Dec 16 2026), so it is reported only as a frozen-weight forward diagnostic.

## 2. Method
- Rule: `p_w(ask) = clip(sigmoid(w · logit(clip(ask, 0.01, 0.99))), 0.01, 0.99)`. `w=1` is the raw ask; `w<1` shrinks toward 0.5.
- Fit: single `w` on the training season by minimising log-loss (`scipy` bounded search on `[0, 3]`). Primary metric: held-out log-loss; Brier reported alongside.
- Leave-one-season-out CV: train 2024-25 → test 2025-26; train 2025-26 → test 2024-25. 2026-27 is not used in the fit or the pass gate.
- Baselines: raw ask (clipped to `[0.01, 0.99]`), fixed `cap94 = min(ask, 0.94)`, fixed `cap95 = min(ask, 0.95)` (the current production baseline, per DISC-004), and fitted `w`.
- Game-clustered bootstrap (cluster=`gid` historical, `game_id` partial panel), B = 5,000, seed 2026-12-24; improvement = baseline loss − candidate loss (positive = candidate better); two-sided p.
- Multiplicity: BH q and Holm p over the 6-test per-season family (3 candidates × 2 held-out seasons) per metric; over the 3-test pooled family per metric; and over the 3-test partial-panel family per metric.

## 3. Leave-one-season-out results (complete seasons)

| Held-out season | Fit season | fitted w | n_test | dates | Raw ask LL | Fitted-w LL | ΔLL vs raw [95% CI] | p2 | Raw Brier | Fitted-w Brier | ΔBrier vs raw [95% CI] |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|
| 2025-26 | 2024-25 | 0.9272 | 1,130 | 129 | 0.206634 | 0.205712 | +0.000921 [−0.001847, +0.003869] | 0.541 | 0.051819 | 0.051751 | +0.000067 [−0.000237, +0.000403] |
| 2024-25 | 2025-26 | 0.9326 | 1,201 | 127 | 0.211062 | 0.209972 | +0.001090 [−0.001343, +0.003684] | 0.406 | 0.054935 | 0.054719 | +0.000215 [−0.000088, +0.000541] |

- Point estimates: fitted `w` beats raw ask on **every** held-out season for both log-loss and Brier (the literal step-5 condition is met).
- Statistical status: **game-clustered 95% CIs include 0 in both folds**; pooled OOS `n=2,331` (2,331 game clusters, 256 dates): raw LL 0.208916 → fitted-w LL 0.207907, ΔLL +0.001008 [−0.000778, +0.002994], p2 = 0.286; Brier 0.053424 → 0.053281, ΔBrier +0.000143 [−0.000076, +0.000367], p2 = 0.203.
- Pooled weight fit on both seasons: **w = 0.9298**, profile-likelihood 95% CI **[0.8465, 1.0189]** — includes `w=1` (raw ask). Brier-optimal pooled `w = 0.9175`.
- Mean probabilities: raw ask 0.9529/0.9522; fitted w 0.9430/0.9430 (held-out seasons).

### Multiplicity (BH/Holm)
Per-season family (6 tests per metric):

| Held-out season | Candidate | Metric | Δ vs raw | 95% CI | p2 | BH q | Holm p |
|---|---|---|---:|---|---:|---:|---:|
| 2025-26 | fitted_w | log-loss | +0.000921 | [−0.001847, +0.003869] | 0.541 | 0.541 | 0.812 |
| 2025-26 | fitted_w | Brier | +0.000067 | [−0.000237, +0.000403] | 0.688 | 0.688 | 0.688 |
| 2024-25 | fitted_w | log-loss | +0.001090 | [−0.001343, +0.003684] | 0.406 | 0.487 | 0.812 |
| 2024-25 | fitted_w | Brier | +0.000215 | [−0.000088, +0.000541] | 0.170 | 0.217 | 0.509 |
| 2025-26 | cap94 | log-loss | −0.006189 | [−0.012865, +0.001249] | 0.110 | 0.220 | 0.440 |
| 2025-26 | cap95 | log-loss | −0.003793 | [−0.009167, +0.002739] | 0.243 | 0.365 | 0.730 |
| 2024-25 | cap94 | log-loss | −0.011505 | [−0.016018, −0.006323] | <0.001 | <0.001 | <0.001 |
| 2024-25 | cap95 | log-loss | −0.008622 | [−0.012114, −0.004319] | <0.001 | <0.001 | <0.001 |

Pooled OOS family (3 tests per metric): fitted `w` ΔLL p2 = 0.286 (BH q = 0.286, Holm = 0.286); cap94 ΔLL −0.008928 [−0.012911, −0.004056] (BH q <0.001); cap95 ΔLL −0.006281 [−0.009611, −0.002481], p2 = 0.0024 (BH q = 0.0036, Holm = 0.0048). No fitted-`w` test survives multiplicity correction.

## 4. Current production baseline comparison (conservative 0.94–0.95 cap)
Current production baseline `cap95 = min(ask, 0.95)`:

| Comparison (historical pooled OOS, log-loss) | Δ loss (baseline − candidate) | 95% CI | p2 |
|---|---:|---|---:|
| raw ask − cap95 | +0.006281 | [+0.002539, +0.009649] | 0.0016 |
| cap95 − fitted_w | +0.007289 | [+0.004204, +0.010202] | 0.0004 |
| cap94 − fitted_w | +0.009936 | [+0.006282, +0.013237] | 0.0004 |

- On the 2024-25/2025-26 book-ask proxies, **cap95 is significantly worse than raw ask** (raw beats cap by +0.006281 LL), and fitted `w` beats cap95 by +0.007289 LL. This is opposite to the Dec 2026 real-ask panel below.
- Mechanism (historical reliability by ask bin): overconfidence is concentrated at ask 0.93–0.95 (2024-25: 0.940 ask vs 0.912 hit; 2025-26: 0.940 vs 0.928), while the top bin is **under-confident** (ask 0.990 vs hit 0.9946 in 2024-25 and 0.9932 in 2025-26). A 0.95 cap therefore penalises the 0.99 legs that actually hit most often; the logit shrink lowers the 0.93–0.95 region but barely moves 0.99.

## 5. Sensitivity checks
- Selection by **fair ≥ 0.90** (n=1,470; 719/751): `w` folds are +0.000615 on held-out 2025-26 and **−0.000824** on held-out 2024-25 → fails the "every held-out season" rule.
- Selection by **`f_p_model` ≥ 0.90** (n=1,918; 889/1,029): both folds positive but small (+0.000295, +0.000634), CIs include 0 (p2 = 0.794, 0.490).
- Fitting `w` by Brier instead of log-loss (w = 0.8977 / 0.9407): both folds still positive on log-loss (+0.000654, +0.001057).
- A different selection definition therefore breaks the point pass; this is a key reason the verdict is INCONCLUSIVE rather than a certified fix.

## 6. Partial 2026-27 real-ask diagnostic (frozen pooled w = 0.9298, NOT pass-eligible)
Applied to `ncaab_legs.parquet` real Kalshi side ask ≥ 0.90, Nov 1–Dec 16 2026 (17,239 legs, 1,693 games, 43 dates):

| Model | Log-loss | Brier | Mean p |
|---|---:|---:|---:|
| raw ask | 0.247275 | 0.062173 | 0.9533 |
| fitted_w_frozen (0.9298) | 0.243386 | 0.061920 | 0.9439 |
| cap94 | 0.242798 | 0.062045 | 0.9328 |
| cap95 | 0.242094 | 0.061970 | 0.9388 |

| Candidate vs raw ask | ΔLL [95% CI] | p2 | BH q | Holm p | ΔBrier [95% CI] | p2 | BH q |
|---|---|---:|---:|---:|---|---:|---:|
| fitted_w_frozen | +0.003889 [+0.002650, +0.005224] | 0.0004 | 0.0012 | 0.0012 | +0.000253 [+0.000138, +0.000369] | 0.0004 | 0.0012 |
| cap94 | +0.004477 [+0.000328, +0.008915] | 0.0316 | 0.0316 | 0.0316 | +0.000128 [−0.000135, +0.000397] | 0.335 | 0.335 |
| cap95 | +0.005181 [+0.001642, +0.008969] | 0.0024 | 0.0036 | 0.0048 | +0.000203 [+0.000017, +0.000406] | 0.034 | 0.051 |

- Fitted `w` vs cap95: ΔLL = −0.001292 [−0.004278, +0.001239], p2 = 0.365 (not significantly different); fitted `w` vs cap94: −0.000588 [−0.004188, +0.002579], p2 = 0.777.
- By split: NOV ΔLL +0.004780 (raw 0.265143 → w 0.260363); FWD ΔLL +0.002108 (0.211590 → 0.209482). Both improve.
- Model p ≥ 0.90 and ask ≥ 0.90 slice (n=9,858, 1,679 games, 43 dates): ΔLL +0.003236 [+0.001780, +0.004753], p2 = 0.0004; cap95 ΔLL +0.003319.
- Reliability on the partial panel: every high-ask bin is overconfident ([0.90,0.94): 0.916 ask vs 0.902 hit; [0.94,0.96): 0.945 vs 0.923; [0.96,0.98): 0.966 vs 0.943; [0.98,0.99): 0.980 vs 0.959; [0.99,1.0]: 0.993 vs 0.965). This is why both caps and shrink help here, unlike the historical book-ask panel.
- This diagnostic supports the shrink (and caps) on real Kalshi asks, but 2026-27 is not fully settled and cannot certify the pre-registered season-grouped CV pass gate.

## 7. Fee / RFQ-haircut survival (diagnostic only; no ROI/EDGE claim)
Exact Kalshi taker fee `ceil(0.07·p·(1−p)·100)/100`; RFQ sensitivity applies a 5% payout haircut (`H=0.95`). Mean model-implied edge per $1-payout contract (pp):

| Sample | Model | Gross edge | After taker fee | After fee + 5% RFQ haircut |
|---|---|---:|---:|---:|
| Historical pooled OOS | raw ask | 0.00 | −1.00 | −6.07 |
| Historical pooled OOS | fitted w | −0.95 | −1.95 | −7.02 |
| Historical pooled OOS | cap94 | −1.99 | −2.99 | −8.06 |
| Historical pooled OOS | cap95 | −1.40 | −2.40 | −7.47 |
| Partial 2026-27 | raw ask | 0.00 | −1.00 | −6.07 |
| Partial 2026-27 | fitted w | −0.94 | −1.94 | −7.01 |
| Partial 2026-27 | cap94 | −2.06 | −3.06 | −8.13 |
| Partial 2026-27 | cap95 | −1.45 | −2.45 | −7.52 |

Realized hit − ask is −1.04 pp historical (−2.04 pp after fee) and −2.02 pp partial 2026-27 (−3.02 pp after fee). No model survives fees or the RFQ haircut. This is a probability calibration study, not a bet edge.

## 8. Why INCONCLUSIVE (not NO EDGE, not DEPLOYABLE FIX)
- The fitted shrink passes the literal point-estimate condition (beats raw ask on both complete held-out seasons, log-loss and Brier), so "NO EDGE" would ignore a consistent positive point estimate.
- But the effect is tiny (+0.001 nats per leg, ~0.1% relative), game-clustered 95% CIs include 0 in both folds and pooled, BH/Holm fail (min fitted-w q ≈ 0.49), and the pooled `w` profile CI includes 1. The two complete seasons (2,331 legs; ~135 misses) are underpowered; per-row gains on hits are offset by reduced penalties on the ~6% upset games, so a few misses drive the variance.
- The pass is not robust to how "90%+ legs" is defined: under fair≥0.90, one held-out season flips to negative.
- The incomplete but much larger 2026-27 real-Kalshi panel (17,239 legs, 43 dates) shows 2.0 pp ask overconfidence and favours both the shrink and the caps with CIs excluding 0; the historical book-proxy panel shows only 1.0 pp overconfidence and penalises the 0.95 cap. The regime/ask-source difference cannot be resolved until 2026-27 is fully settled.
- No fee/RFQ survival and no maker-priced claim, so no EDGE. No production replacement is certified; keep the current production rule (ask or 0.94–0.95 cap) and treat the fitted shrink as unvalidated pending a complete 2026-27 real-ask season.

## 9. Next hypothesis
Pre-register the same season-grouped LOOCV over three complete seasons (2024-25, 2025-26, and a fully settled 2026-27) using a multi-season real Kalshi ask panel; test whether the ask-overconfidence regime persists in 2026-27, and whether the logit shrink separates from the fixed cap on real asks. Report per-season game-clustered CIs and BH/Holm over the full family.

## Artifacts
- Script: `research/freebuff_runs/disc005_season_grouped_cv_ncaab_90pct_ask_shrink.py`
- Compact JSON: `research/freebuff_runs/disc005_season_grouped_cv_ncaab_90pct_ask_shrink.json`
- This report: `research/freebuff_runs/disc005_season_grouped_cv_ncaab_90pct_ask_shrink.md`
- No raw prediction dumps written or retained.
