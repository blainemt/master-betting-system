# Round 620 — Fresh multi-season NCAAF `alternate_totals` close-ladder walk-forward (all 3 looks null, 0 promotions)

- Round folder: `research/model_continuous/round_620/`
- Preregistration: `PREREG.md` (written 2026-12-30 ~23:05 PT, after an outcome-free preflight, before any outcome join or model fit)
- Sample id: `oa_hist_ncaaf_alt_totals_microstructure_wf_2024_2027` (3 looks, closed)
- Compute: off-box on Agent37 via `research/model_researcher/cos108_offload.sh` (CoS-108/CoS-111); local box used only for light read-only checks, extraction and JSON merge.

## Lead counterargument: this is not a real-Kalshi result

The comparator is the closing **bookmaker consensus** on each rung of a historical `odds_api_historical` NCAAF `alternate_totals` ladder (median no-vig implied probability over the book prices at that rung), not a Kalshi ask or an executable price. Every outcome was already settled in the historical tape before this round started, and the 3 factors (tail curvature `logit(p_raw)^2`, cross-book dispersion at the rung, mean ladder overround) are public microstructure features that a sharp closing market has already priced. There are **0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS rows, and 0 clock snapshots** in this round. Even a positive ΔBrier here would be a calibration fact about a bookmaker-close proxy, not an edge over Kalshi.

On top of that the panel is a **closing-consensus walk-forward family** that has now produced 20 consecutive null or harm rounds (rounds 552, 556–559, 588, 590, 613–619 and this one); the prior on a fresh factor in this family is strongly null, and the results below match that prior.

## What I tried

Queue order on 2026-12-30 (~22:40–23:05 PT): CURRENT 8 stays BLOCKED/WAITING (the independent r119 schedule artifact still does not exist), CURRENT 9 and CURRENT 10 are OPEN/WAITING (no unioned historical-tier ledger; no eligible live-clock capture; November 29 holdout 0 qualifying held-out OOS); P1 is locked BLOCKED; P2–P6 are DONE/BLOCKED; no fresh settled real-Kalshi per-leg slice exists on disk (`forward_tracker/results.jsonl` and `chalk_capture` settled have 0 `26DEC30` rows; newest QTL snapshot is pre-tip Dec 31). So this is queue order step 5 (fresh multi-season walk-forward / closing-consensus panel), following rounds 617/618/619.

I built a never-scored multi-season NCAAF `alternate_totals` close-ladder panel from `data/odds_api_historical/event_odds/sport=ncaaf/kind=close_alts`, PT dates in [2024-08-01, 2027-01-01):

- **Outcome-free extract** (`extract_620.py`, 86.7 s): 2,816 files (file-name sha256 `461f7491e4ef2b180d186676e9ff372787eb9884784150a7c97a40321a5131fa`; 60 files have no alt-total rows, 0 bad files) → 1,058,641 raw alt-total rows → 48,969 rows dropped because the event's only snapshot is at/after scheduled kickoff (136 / 2,756 events; 127 within ~40 s capture latency) → **1,009,672 rows / 2,620 events / 9 books** (`betmgm, betonlineag, betrivers, bovada, draftkings, fanatics, fanduel, lowvig, williamhill_us`); `alt_totals_620_extract.parquet`, 9,948,523 bytes.
- **Outcomes** (`build_outcomes_620.py`): round 614 multi-season NCAAF schedule table: 11,485 rows → 21 `is_holdout` rows excluded → 53 missing-score rows dropped → **11,437 games** (2024 3,787 / 2025 3,823 / 2026 3,827; dates 2024-08-23..2026-12-26; 0 conflict gids, 0 duplicate gid rows). Score-table validation on `cfb_games_validation.parquet` (333 rows from `data/raw/cfb/games.jsonl`, event-id join): 314 covered games, **314/314 agree, 0 mismatches** (5 unmatched games, 0 skipped).
- **Outcome-free preflight** (`preflight_620.py`, off-box on Agent37): 500,463 book-pair rows → **235,613 consensus rungs / 2,620 events**; `p_raw` mean 0.49087 sd 0.29400 median 0.47505; `rung` mean 53.48 sd 16.96 range 9.5..110.5; `main_rung` mean 52.43; `n_books` 1: 110,661, 2: 51,506, 3: 33,291, 4: 20,992, 5: 13,184, 6: 4,826, 7: 1,151, 8: 2; `disp` non-missing 124,952 rows / 2,595 events (mean 0.011053); `overround_mean` mean 0.062828 sd 0.011379; whole-rung share 0.356755; `ladder_len` mean 95.70; PT dates 2024-08-24..2026-12-12. Match coverage: 2,615 / 2,620 events matched (0 ambiguous, 0 unmapped; 5 unmatched excluded: UAB-FSU 2024-08-29, USC-LSU 2024-09-01, ASU-Kansas and WVU-Virginia 2026-09-19, Navy-Army 2026-12-12).
- **Preregistered 3 zero-refit looks** (all factors defined per-rung from the closing ladder only):
  1. `look1_tail_curvature` — `logit(p_raw)^2`, all settled rungs.
  2. `look2_cross_book_dispersion` — cross-book std (ddof=1) of book no-vig probabilities at the rung, rows with `n_books >= 2`.
  3. `look3_ladder_vig_level` — mean book overround at the rung, all settled rungs.
- **Model**: per chronological fold, logistic MLE `y ~ 1 + logit(p_raw) + z_rung` baseline vs challenger adding that look's z-scored factor; fold 1 train season 2024 → test 2025, fold 2 train 2024+2025 → test 2026. Cluster bootstrap 2,000 draws by `gid`, seed base 20262031, Holm across 3. Shape criterion: ΔBrier<0, CI upper<0, Holm<0.05, both folds negative. Leakage guard |corr(factor,y)|<0.25.

## Exact counts in the scored panel

- 2,620 events → 2,615 matched → 235,220 panel rows before push handling → **1,651 pushes dropped** → **233,569 settled rungs / 2,615 events / 2,615 unique gids** (y Over ones 113,957, mean 0.487894; PT dates 2024-08-24..2026-12-05; seasons 2024 65,155 rows/870 gids, 2025 85,830/898, 2026 82,584/847; `p_raw` mean 0.490784 sd 0.294502 median 0.474315).
- Test rows across the 3 looks: **432,350** (168,414 + 95,522 + 168,414), **1,745 unique test games** for look1/look2/look3 (fold 1 898, fold 2 847).
- 0 failed fits; max |grad| 5.104685e-10 (looks: look1 3.856e-12, look2 5.285e-13, look3 5.105e-10); leakage |corr(factor,y)|: logit_sq 0.063771, disp 0.026388, overround_mean −0.066588 (pooled |corr(logit_p, y)| 0.613215).

## Results (all exposed bookmaker-close-proxy; all null; 0/3 shape criteria)

| Look | n (games) | Brier base → chal | ΔBrier [95% CI] | raw p | Holm p | ΔLL [CI] | folds ΔBrier |
|---|---|---|---|---|---|---|---|
| `look1_tail_curvature` | 168,414 (1,745) | 0.15059288 → 0.15060277 | +0.0000098868 [−0.0000673219, +0.0000772952] | 0.829585 | 1.000000 | +0.0001685231 [−0.0000999161, +0.0004116143] | −0.0000146898 / +0.0000354294 |
| `look2_cross_book_dispersion` | 95,522 (1,745) | 0.17941856 → 0.17942627 | +0.0000077093 [−0.0000312733, +0.0000476881] | 0.689655 | 1.000000 | +0.0000199723 [−0.0000732872, +0.0001197964] | +0.0000132332 / +0.0000012106 |
| `look3_ladder_vig_level` | 168,414 (1,745) | 0.15059288 → 0.15059637 | +0.0000034850 [−0.0000594254, +0.0000663870] | 0.940530 | 1.000000 | +0.0000147283 [−0.0001722394, +0.0001973174] | −0.0000272762 / +0.0000354553 |

- `look1`: naïve p_raw Brier 0.15024575; the frozen baseline (0.15059288) is slightly worse than naïve p_raw, and the challenger is worse still; fold signs opposite; training slopes +0.08809 / +0.04714 (challenger overconfident in both training seasons yet no test gain).
- `look2`: naïve p_raw Brier 0.17882953; challenger **worse in both folds** (+0.0000132332 / +0.0000012106), but ΔBrier CI crosses 0 and Holm p 1.0; training slopes +0.01741 / +0.00474.
- `look3`: naïve p_raw Brier 0.15024575; fold signs opposite; training slopes −0.01390 / −0.03145.
- All three ΔBrier and ΔLL point estimates are positive (challenger worse than baseline).
- Descriptive hit rates (Over rate) show no helpful monotone gradient: `logit_sq` terciles 0.490559 / 0.464465 / 0.491930 vs mean_p_raw 0.496391 / 0.473232 / 0.496609; dispersion terciles 0.447976 / 0.469127 / 0.494143 vs raw 0.461728 / 0.474122 / 0.504611; overround terciles 0.503481 / 0.469619 / 0.473494 vs raw 0.507504 / 0.474129 / 0.484245. Realized Over rate is below mean raw probability in every tercile.

## Verification and costs

- Independent verification (`verify_620.py`, off-box on Agent37) rechecked extract sha256, outcome-free preflight counts, event/game join and Over rule (`home + away > rung`), pushes and y, folds, fits/predictions, every Brier/log-loss value, the 2,000-draw game-cluster bootstrap CIs/p-values, Holm p, shape flags, leakage guards, score-table validation and ledger rows.
- Prepared run (`agent37_verify/000`, before ledger write): **269/269 checks PASS, 0 fail**.
- `merge_round620.py --register` added the 3 looks to `research/model_continuous/LOOK_LEDGER.jsonl` under the sample (`look_count` = 3). Re-run on the registered rows (`agent37_verify2/000`): **269/269 checks PASS, 0 fail**; `verification.json` copied to `research/model_continuous/round_620/verification.json`.
- Compute cost (Agent37 est.): preflight $0.00084749, scoring $0.00169498, verify1 $0.00211872, verify2 $0.00233059; total **$0.00699178**.

## Plain-English conclusion and next steps

This was a clean, pre-registered, outcome-free extract → preflight → freeze → score → independent verify walk-forward on a fresh never-scored NCAAF alternate-total close-ladder panel, and **all 3 microstructure factors are null or slightly worse than the baseline**. No look improves Brier out of sample (all positive ΔBrier, all CIs cross zero, all Holm p = 1.0, and the frozen baseline is slightly worse than naïve p_raw in every look). Nothing was promoted and production was not touched.

Do not add `logit_sq` / `disp` / `overround_mean` to a closing NCAAF alternate-total consensus; do not rescore this sample (3 of 3 looks used, closed under `oa_hist_ncaaf_alt_totals_microstructure_wf_2024_2027`). Next: prefer a different question or a fresh real-ask cohort, and wait for settled Dec 30+ QTL/tracker slices scored only on genuinely new tickers; CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED.

VERDICT_SUMMARY: PARTIAL — 3 pre-registered zero-refit exposed bookmaker-close-proxy looks on the fresh multi-season NCAAF `alternate_totals` close-ladder panel (2,816 files → 1,009,672 rows / 2,620 events / 9 books → 500,463 book-pair rows → 235,613 consensus rungs → 2,615 matched → 1,651 pushes dropped → 233,569 settled rungs / 2,615 events / 2,615 unique gids; y Over ones 113,957 mean 0.487894; PT dates 2024-08-24..2026-12-05) are all null with 0/3 shape criteria met and 0 promotions: `look1_tail_curvature` n=168,414 ΔBrier +0.0000098868 [−0.0000673219, +0.0000772952] (raw p 0.829585, Holm p 1.0, fold signs opposite), `look2_cross_book_dispersion` n=95,522 ΔBrier +0.0000077093 [−0.0000312733, +0.0000476881] (raw p 0.689655, Holm p 1.0, both folds worse), `look3_ladder_vig_level` n=168,414 ΔBrier +0.0000034850 [−0.0000594254, +0.0000663870] (raw p 0.940530, Holm p 1.0, fold signs opposite); leakage |corr(factor,y)| 0.063771/0.026388/0.066588, 0 failed fits max |grad| 5.104685e-10, score-table validation 314/314 with 0 mismatches, 269/269 verification checks PASS pre- and post-register, 432,350 exposed bookmaker-close-proxy test rows across 3 looks (1,745 unique test games), 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: comparator is the closing bookmaker consensus on the NCAAF alternate-total ladder, not a Kalshi ask or executable price; all outcomes settled before PREREG; factors public and already priced; 20th consecutive null/harm on the closing-consensus family; a null calibration fact on a fresh proxy panel, not proof about Kalshi prices; confidence: moderate)
