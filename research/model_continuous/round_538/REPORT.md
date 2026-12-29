# Round 538 report — full-season multi-season walk-forward discrete Negative Binomial count decomposition on NHL player-props alt-line rungs vs a Poisson shape and the closing bookmaker alt-line price

**Date:** 2026-12-26 PT
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) — **discrete count decomposition** on the multi-season NHL player-props panel (`research/freebuff_runs/fs_nhl_contracts_features.parquet`; bookmaker-close no-vig proxy, not Kalshi asks), walk-forward train 2023-24 → test 2024-25, +2024-25 → test 2025-26, +2025-26 → test 2026-27, scored on the panel's **alt-line rungs**.
**Status:** PARTIAL — **615 alt-line observations / 240 games** across 3 chronological folds scored; **0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions**.

## Strongest counterargument to this result (lead)

This test is **small and underpowered**. There are only **615 test alt rows across 240 games** (145 + 169 + 301), and every alt row sits exactly **one line step** from the player-game's main line (no alt rows are deeper than 1.0). The 95% game-cluster CI on the pooled NB-vs-market ΔBrier, **−0.001873 [−0.004693, +0.000968]**, is wide enough to hide either a useful edge or a real harm. Two other facts weaken any claim beyond this slice:

1. **The player_points dispersion fit sits at the pre-registered upper bound** (`r = 499.9982 / 499.9969 / 499.9983`), so NB collapses to Poisson for the points market. Pooled NB-vs-Poisson ΔBrier (`+0.0000069`) is therefore near zero by construction for points, and this is not evidence that NHL points are Poisson-shaped — it only says the anchored NB likelihood is monotone increasing in r under the pre-registered `[0.25, 500]` bound.
2. **Bookmaker-close proxy, not Kalshi asks.** The anchor hands NB the market's own main-line price, the alt-line `market_p` is a bookmaker closing no-vig probability, the panel was already used by rounds 511–530/535, and all outcomes are exposed historical data. Nothing here is a real-Kalshi comparison or held-out OOS.

The honest takeaway: **for this fixed NB spec anchored at the closing main line, none of the three registered looks shows a significant difference vs the closing bookmaker alt-line price or the Poisson shape; the 2025-26 SOG fold alone is NB-better (CI below 0) but the other two folds are not, so the fixed specification is closed as null on this panel.**

## Queue assignment check

- CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` — checked before scoring).
- CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture; `live_clock_2026-11-29/output.json` remains `status: blocked_no_eligible_join`, n=0; last reliability refresh on disk is `reliability_2026-11-29/2026-12-18_REFRESH.md`).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- **Prospective post-Dec-23 real-ask shadow validation is NOT newly scoreable this round.** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT, 31,540 rows) has max ticker date code `26DEC25` and **0** tickers with date code `26DEC26`; round 532 already scored the single Dec 25 PT slice. No Dec 26 PT game has settled.
- **Fresh real-Kalshi slices checked before scoring and aborted for overlap / anchor reasons (0 outcomes opened):**
  - `research/strategy_lab/chalk_capture/data/settled.jsonl` Dec 18–25, 2026 PT has no ask column and its chalk snapshots hold only high-ask rungs with no main-line rung, so a main-line-anchored count distribution cannot be anchored there. Not used.
  - `research/freebuff_runs/fs_parlay_forward_legs.parquet` (59,814 real `kalshi_ask` legs, Nov–Dec 1–16 2026 PT) sits inside the already-exposed Dec 2–17, 2026 window that rounds 510/512/521 and MR-60 scored; rescoring it would violate the 2026-12-22 HARD RULE. Not used.
  - `research/model_continuous/quote_time_log` Dec 18–23 settled NBA prop tickers already scored by rounds 510/521/534. Not used.
- Under the 2026-12-26 PT HARD RULE, rounds 531/533/535 completed GBDT residual tests on NFL/NBA/NHL props (all null); round 534 the microstructure quote-shock test; rounds 536/537 the NBA and NFL discrete Negative Binomial count decompositions on their alt-line rungs (both null vs the closing market price). The named remaining option was the same discrete count decomposition on the **NHL player-props panel alt-line rungs** (explicit `modal` flag; 1,432 alt rows total), never scored by any `model_continuous` round. This round is that test.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- `research/model_continuous/round_538/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Pre-registration

[PREREG.md](PREREG.md) was written before any outcome metric (only schema, counts, fold sizes and ten raw head rows inspected). New sample id **`nhl_count_decomp_altline_fs_wf_2023_2027`** (3 looks). One arithmetic typo in the pre-scoring panel description (alt-row split written 690/742 instead of the true 702/730) was corrected in PREREG before scoring; no test rule changed.

## What was tried

Per [PREREG.md](PREREG.md) (all numbers verified by `verify_round538.py`, **50/50 checks PASS**):

- **Panel:** `fs_nhl_contracts_features.parquet` — **14,298 rows / 389 games**, seasons 2023-24 (4,023 rows), 2024-25 (3,035), 2025-26 (3,093), 2026-27 (4,147); markets `player_points` 7,572 (6,870 main + 702 alt), `player_shots_on_goal` 6,726 (5,996 main + 730 alt). `y = 1(actual > line)` matches on 100% of rows; `actual` all integer; `market_p` and `line` complete; all lines half-integer; one `modal` main line per `(event_id, pid, market)` group (12,866 groups, 0 duplicate main keys); 1,432 alt rows, each with a matching main-line row (0 missing).
- **Folds (strictly chronological, game-disjoint):** Fold 1 train 2023-24 → test 2024-25 (**145 alt rows / 96 games**); Fold 2 train 2023-24..24-25 → test 2025-26 (**169 alt rows / 92 games**); Fold 3 train 2023-24..25-26 → test 2026-27 (**301 alt rows / 96 games**). Test alt rows = **615 / 240 games**; train/test and test/test `gid` sets disjoint.
- **Challenger (discrete count decomposition):** per-market Negative Binomial anchored at each player-game's main line (solve μ so `P(X > main_line) = main market_p`; max anchor error **6.93e-14**) with dispersion `r_m` fitted by MLE of realized counts on the training seasons' **main-line** rows only:
  - `player_shots_on_goal`: r = **23.3630** (fold 1) / **23.4160** (fold 2) / **23.8004** (fold 3); train LL −2,874.90 / −5,378.66 / −7,827.42.
  - `player_points`: r = **499.9982 / 499.9969 / 499.9983** (at the pre-registered upper bound 500; train LL finite −1,778.51 / −3,421.29 / −5,033.54; NB → Poisson at the bound). All `logpmf` evaluations were finite (0 clipped), so unlike round 537 this is a genuine boundary MLE, not a numerical failure.
- **Baseline A — Poisson shape proxy:** Poisson anchored at the same main line (solve λ so `P(X > main_line) = main market_p`), then `P(over alt) = 1 − F_Poisson(floor(alt_line), λ)`.
- **Baseline B — market:** the alt row's own closing bookmaker no-vig probability `market_p` at the alt line.
- **Registered looks (3, Holm; positive ΔBrier = NB worse):** NB vs Poisson all-alt; NB vs market all-alt; NB vs market on `player_shots_on_goal` only. 2,000-draw game-cluster bootstrap (seed 20261238), raw p from bootstrap SD, Holm across 3.

## Results (bookmaker-close proxy; 615 alt rows / 240 games)

Positive ΔBrier = NB (challenger) worse. CIs are 2,000-draw **game-cluster** bootstrap 95% intervals (seed 20261238).

### Registered looks (3, Holm)

| Look | n | games | Brier NB | Brier base | ΔBrier vs base [95% CI] | raw p | Holm p |
|---|---:|---:|---:|---:|---|---:|---:|
| `nb_vs_poisson_all_alt_dBrier` | 615 | 240 | 0.219794 | 0.219788 | **+0.000007 [−0.000762, +0.000791]** | 0.986 | **0.986** |
| `nb_vs_market_all_alt_dBrier` | 615 | 240 | 0.219794 | 0.221667 | **−0.001873 [−0.004693, +0.000968]** | 0.189 | **0.568** |
| `nb_vs_market_sog_dBrier` | 511 | 226 | 0.225987 | 0.228013 | **−0.002025 [−0.005274, +0.001301]** | 0.233 | **0.568** |

- **All three CIs cross 0.** No registered look shows a significant difference vs the Poisson shape or the closing bookmaker alt-line price.
- **Paired Δlog-loss (descriptive):** NB vs market all-alt −0.004013 [−0.010174, +0.002172]; NB vs market SOG −0.004287 [−0.011379, +0.002993]; NB vs Poisson +0.000004 [−0.001684, +0.001706].
- **Pooled NB-vs-Poisson near zero** is driven by the player_points boundary (NB = Poisson there); the SOG shape fit (r ≈ 23) makes NB close to Poisson at this sample size.

### Descriptive slices

- **NB vs market, per market × fold (ΔBrier [CI]; signs mixed):**

| Market | Fold 1 (test 2024-25) | Fold 2 (test 2025-26) | Fold 3 (test 2026-27) |
|---|---|---|---|
| points (n / games) | −0.011310 [−0.024826, +0.007091] (12/11) | −0.004317 [−0.011595, +0.003108] (29/25) | +0.002288 [−0.008890, +0.014745] (63/48) |
| SOG (n / games) | +0.003419 [−0.001743, +0.008385] (133/71) | **−0.006336 [−0.009739, −0.002844]** (140/66, raw p 0.00035) | −0.002532 [−0.008536, +0.003787] (238/89) |

  Only SOG fold 2 is significantly NB-better; SOG fold 1 is opposite-sign and fold 3 crosses 0. Signs are **mixed** (4 of 6 cells negative but three CIs cross 0 and one is positive).

- **By alt direction relative to main line:** above_main n=289/177, hit 0.318, mean NB 0.344 vs market 0.378, ΔBrier −0.002308 [−0.006872, +0.002031] (p 0.307); below_main n=326/183, hit 0.660, mean NB 0.661 vs market 0.625, ΔBrier −0.001487 [−0.005486, +0.002631] (p 0.479). Both null.
- **By distance from main line:** every alt row is distance 1.0 (n=615/240): ΔBrier −0.001873 [−0.004693, +0.000968], hit 0.499, mean NB 0.512 vs market 0.509.
- **Calibration by NB predicted band (n / hit / mean NB / mean Poisson / mean market):** 0.20–0.35: 133 / 0.2932 / 0.3139 / 0.3068 / 0.3608; 0.35–0.50: 156 / 0.3397 / 0.3694 / 0.3569 / 0.3929; 0.50–0.65: 150 / 0.6200 / 0.6320 / 0.6438 / 0.6074; 0.65–0.80: 175 / 0.6914 / 0.6852 / 0.6924 / 0.6396; 0.80–1.01: 1 / 1.000 / 0.8303 / 0.8365 / 0.7959. NB and the Poisson proxy track each other closely; the closing market is more miscalibrated in the two lowest bands (0.36 vs 0.29 hit; 0.39 vs 0.34).
- **Row-equal-weight sensitivity (615 player-games / 240 games):** NB vs market −0.001873 [−0.004693, +0.000968] (p 0.189; same as registered look 2 because each test player-game has one alt row); NB vs Poisson +0.000007 [−0.000762, +0.000791].
- **Poisson-vs-market descriptive:** ΔBrier −0.001880 [−0.005344, +0.001498], p 0.277 — here even the Poisson proxy is not measurably different from the closing market on these alt rows.

## Decision

- **No promotion.** No model, calibrator, blend, threshold or production file changed. This is an exposed **bookmaker-close proxy** panel, not real Kalshi asks and not held-out OOS.
- PREREG decision rule for a paper-only shape result: a registered look with ΔBrier CI strictly below 0, Holm p ≤ 0.05, and consistent market × fold + row-equal signs. **Not met** — all three registered looks cross 0 and per-market×fold signs are mixed. **Fixed NB specification closed as null vs the closing market price and the Poisson shape on this panel.**
- Counts: **615 exposed historical alt-line rows / 240 games** scored; **0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 timed live-ask comparisons, 0 promotions.**

## What to do next

1. **Do not rerun this fixed NB spec on this panel.** The look-ledger family is closed at 3 looks under `nhl_count_decomp_altline_fs_wf_2023_2027`. The NHL alt-line slice is too small (615 rows, all one step from the main line) and the points dispersion hits the bound.
2. **The count-decomposition sweep is now complete across NBA (r536, null), NFL (r537, null) and NHL (r538, null).** Any further count/copula work needs **fresh real Kalshi alt-line asks** (both sides) with a main-line anchor — the Dec 18–25 chalk_capture slice has no main line and the post-Dec-18 quote_time_log/forward-tracker slices are overlap-blocked.
3. **Prospective post-Dec-23 real-ask shadow validation** remains blocked until `research/forward_tracker/results.jsonl` has newly settled Dec 26+ dates; round 532 already scored Dec 25 PT. Check again next round for a multi-date post-Dec-25 settled increment.
4. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED and was not picked.

Files: [PREREG.md](PREREG.md), [score_round538.py](score_round538.py), [result.json](result.json), [verify_round538.py](verify_round538.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look-ledger rows registered under `nhl_count_decomp_altline_fs_wf_2023_2027` (3 looks, round 538).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season walk-forward NHL player-props discrete Negative Binomial count-decomposition looks scored on 615 bookmaker-close-proxy alt-line rows / 240 games across 3 chronological folds (2023-24→2024-25, 2023-24..24-25→2025-26, 2023-24..25-26→2026-27; bookmaker-close proxy, not Kalshi asks) and 0 promotions — all three registered looks cross 0: NB vs Poisson all-alt ΔBrier +0.000007 [−0.000762, +0.000791] (Holm p 0.986; Brier NB 0.219794 vs Poisson 0.219788), NB vs closing bookmaker alt-line price all-alt ΔBrier −0.001873 [−0.004693, +0.000968] (raw p 0.189, Holm p 0.568; Brier NB 0.219794 vs market 0.221667), NB vs market on player_shots_on_goal only n=511 ΔBrier −0.002025 [−0.005274, +0.001301] (Holm p 0.568); player_points dispersion r at the pre-registered upper bound (499.998/499.997/499.998; finite LL, NB=Poisson) and SOG r 23.363/23.416/23.800; per-market×fold NB-vs-market signs mixed (only SOG fold 2 CI below 0: −0.006336 [−0.009739, −0.002844]; points fold 1 −0.011310 crosses 0, SOG fold 1 +0.003419, SOG fold 3 −0.002532), row-equal sensitivity NB-vs-market −0.001873 [−0.004693, +0.000968], Poisson-vs-market descriptive −0.001880 [−0.005344, +0.001498], 50/50 verification checks PASS, 0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high (in the counts, arithmetic and null registered looks for this fixed specification; low in any general claim beyond the bookmaker-close proxy panel)
