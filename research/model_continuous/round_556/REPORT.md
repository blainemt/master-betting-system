# Round 556 report — full-season multi-season walk-forward test of NBA prior blowout-script context on closing no-vig main-line prop probabilities

**Date:** 2026-12-27 PT (work ~07:06–07:35 PT)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing order primary — full-season multi-season walk-forward factor test. CURRENT 9 and CURRENT 10 remain OPEN / WAITING (no unioned historical-tier ledger; no eligible live-clock capture). P1 locked BLOCKED and not picked; P2 DONE/BLOCKED; P3–P5 BLOCKED. No fresh never-scored settled real-Kalshi slice exists this round: `research/forward_tracker/results.jsonl` still ends `26DEC25`; Dec 26 PT quote-log legs were fully scored by rounds 549/550/551; Dec 27 PT games were unplayed at 07:07 PT. All remaining OPEN Scout leads are not scoreable yet (#225 no authenticated prequote main-spread source; #397/#398/#399/#400 need post-Dec-23/24/25 game counts not yet reached; #233/#235/#236 need a prospectively frozen cohort; the copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk; the round 540 `alt_dist-v1` NFL lead waits for a settled Dec 27+ slice). Off-box scoring per CoS-108 on Agent37 (1 shard; first run failed on a worker bug before any outcome metric; corrected run batch `bf9f0186829d4ebe9aed9f7e129868a8`, total cost $0.000877).
**Pre-registration:** [PREREG.md](PREREG.md). **Status:** PARTIAL — all 3 looks null or slightly worse; **0 promotions, 0 production changes**.

## Strongest counterargument to this result (lead)

The comparator is the **closing no-vig bookmaker consensus**, not a Kalshi ask or any executable price. The baseline closing probability is already sharp; this test asks only whether a prior-game team-strength context (`blowout_proxy`, `blowout_rate_prior`) corrects a residual calibration error in it. The whole panel (73,943 rows / 1,297 games) has already been exposed in rounds 533/536/541–548/552, and the two blowout columns were among the 78 inputs in round 533's GBDT challenger (which was worse than baseline overall), so this is a factor-level re-test on a reused bookmaker-close panel, not a new population. The strongest look is **look 1 (`blowout_proxy`)**, whose test ΔBrier is +0.0000365 [+0.0000034, +0.0000729] — the challenger is very slightly **worse** than baseline (raw p 0.0350, **Holm p 0.105 misses α = 0.05**, and the sign is in the harm direction). Look 2 (`blowout_rate_prior`) and look 3 (both) have CIs crossing zero and fold signs mixed/null. The mechanism — coaches resting starters late in large leads — does not show up as a usable residual miscalibration in closing no-vig main-line prop probabilities. With 0 real-Kalshi comparisons, 0 held-out OOS, and no promotion, this is a **null calibration test**, not evidence of any edge.

## Design as executed (frozen in PREREG.md)

- **Data:** `research/freebuff_runs/fs_nba_base.parquet` (sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`); all main-line half-integer rows with finite `line`, `0 < nv_over < 1`, `over == (actual > line)`, no duplicate `(gid, pid, market)`: **73,943 rows / 1,297 games** (2023-24 24,712 / 423 games; 2024-25 25,256 / 439; 2025-26 23,975 / 435; markets assists 18,195, points 19,347, rebounds 19,146, threes 17,255).
- **Factors (strictly prior; built from team games strictly before the target game in `fs_nba_build.py`):** `blowout_proxy = abs(rating_home − rating_away + 2.5)` from each team's prior 20-game rolling mean margin; `blowout_rate_prior = mean of both teams' prior 20-game rolling blowout-game share`. Target-game columns (`blowout_sens`, `margin_actual`, `min_actual`, `actual`, `over`) are excluded.
- **Baseline:** logistic MLE `y ~ 1 + logit(nv_over) + line`, fitted on training seasons only (fold 1: train 2023-24 24,712 rows → test 2024-25 25,256 rows / 439 games; fold 2: train 2023-24 + 2024-25 49,968 rows → test 2025-26 23,975 rows / 435 games). Pooled test rows **49,231 / 874 games**.
- **Challengers:** baseline plus factor(s) standardized by training mean/sd only, one slope per factor per fold; 0 refits on test, 0 hyperparameter search. All fits converged (max |grad| 8.77e-13).
- **Uncertainty:** game-clustered bootstrap (2,000 replicates, seed 20261227), 95% percentile CI; two-sided bootstrap p; Holm across 3 looks (α = 0.05).
- **Sample id:** `nba_blowout_script_prop_fs_wf_2023_2026` (3 looks, closed).

## Results (exposed bookmaker-close-proxy test rows; 0 real-Kalshi asks)

Baseline test: Brier **0.244839**, log-loss **0.682634**, realized over rate 0.477240, mean baseline p 0.474199.

| Registered look | n | Brier base | Brier chal | ΔBrier [95% CI] | raw p | Holm p | ΔLL [95% CI] | fold 1 / fold 2 ΔBrier |
|---|---|---|---|---|---|---|---|---|
| 1 `blowout_proxy` | 49,231 | 0.244839 | 0.244876 | **+0.0000365 [+0.0000034, +0.0000729]** | 0.0350 | **0.1049** | +0.0000749 [+0.0000078, +0.0001466] | +0.0000702 / +0.0000010 |
| 2 `blowout_rate_prior` | 49,231 | 0.244839 | 0.244834 | −0.0000054 [−0.0000232, +0.0000123] | 0.5397 | 0.5397 | −0.0000105 [−0.0000480, +0.0000271] | −0.0000023 / −0.0000088 |
| 3 both | 49,231 | 0.244839 | 0.244868 | +0.0000288 [−0.0000101, +0.0000675] | 0.1519 | 0.3038 | +0.0000588 [−0.0000219, +0.0001388] | +0.0000609 / −0.0000051 |

- **No look meets the pre-registered shape criterion** (CI excluding 0, Holm p < 0.05, negative ΔBrier in both folds).
- Look 1's CI is above zero (challenger **slightly worse** than baseline) and Holm p 0.1049 misses α = 0.05. Look 2 is null with both folds tiny and negative. Look 3's folds have opposite signs.
- Training-only factor coefficients (logit per training-sd): look 1 `z_blowout_proxy` **−0.0205** (fold 1), **−0.00084** (fold 2); look 2 `z_blowout_rate_prior` +0.0010 / +0.0107. Magnitudes are negligible in both folds.
- Descriptive `blowout_proxy` test terciles (low n=16,512 mean 2.15; mid n=16,537 mean 6.82; high n=16,182 mean 15.03): realized over rate 0.47547 / 0.47602 / 0.48029 vs mean raw no-vig 0.49300 / 0.49314 / 0.49272 — no monotone under-hit gradient in likely blowouts; the high tercile actually realizes slightly *above* low/mid.

## What this means and what to do next

- **Do not add blowout-script context (prior margin differential or prior blowout rate) to NBA prop probability paths.** It does not improve closing no-vig calibration; look 1 is weakly worse. Keep the paper-only closing calibration as is.
- **This is a null bookmaker-close calibration test, not a real-Kalshi edge test.** Do not rescore `nba_blowout_script_prop_fs_wf_2023_2026` (3 of 3 looks used). Any future blowout/rest test must use a real player-minutes rest decision (actual 4Q minutes/starter rest) and real Kalshi asks on a prospectively frozen post-Dec-27 cohort.
- **Wait for the first newly settled Dec 27+ PT slice** and score the new `alt_dist-v1` NFL serve / frozen shadow rules prospectively (round 540/549/555 lead). CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED.
- Verification: **67/67 checks PASS** (`verification.json`): counts, fold sizes, no target-game columns, NaN/open-interval guards, Brier/log-loss arithmetic from saved test predictions, fold deltas, Holm recomputation, CI sign consistency, fit convergence.

## Confidence

- **High** in counts, fold definitions, feature ranges, fitting convergence, Brier/log-loss arithmetic and verification (67/67 pass).
- **Moderate** in the slice-specific null claim that prior blowout-script context does not improve closing no-vig NBA prop calibration (49,231 test rows / 874 games across 2 chronological folds; look 1 weakly worse, looks 2–3 null).
- **Low** in any general or tradable-edge claim — bookmaker-close proxy, reused exposed panel, 0 real-Kalshi asks, 0 held-out OOS, 0 promotions.

Files: [PREREG.md](PREREG.md), [extract_556.py](extract_556.py), [extract_meta.json](extract_meta.json), [nba_blowout_panel.csv](nba_blowout_panel.csv), [score_round556_worker.py](score_round556_worker.py), [agent37_submit.log](agent37_submit.log), [agent37_run/000/output/result.json](agent37_run/000/output/result.json), [merge_round556.py](merge_round556.py), [result.json](result.json), [verify_round556.py](verify_round556.py), [verification.json](verification.json).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season multi-season walk-forward looks of NBA prior blowout-script context (`blowout_proxy`, `blowout_rate_prior`) added to a closing no-vig main-line logit baseline on 49,231 exposed bookmaker-close-proxy test rows / 874 games (folds 2023-24→2024-25 and 2023-24..24-25→2025-26; baseline Brier 0.244839, LL 0.682634, hit 0.477240 vs mean p 0.474199) — all null or slightly worse, 0 promotions — look 1 `blowout_proxy` ΔBrier +0.0000365 [+0.0000034, +0.0000729] (raw p 0.0350, Holm p 0.10495, misses α 0.05; challenger slightly worse; both folds positive +0.0000702/+0.0000010; ΔLL +0.0000749 [+0.0000078, +0.0001466]; training slopes −0.0205/−0.00084), look 2 `blowout_rate_prior` ΔBrier −0.0000054 [−0.0000232, +0.0000123] (Holm p 0.5397, null; folds −0.0000023/−0.0000088), look 3 both ΔBrier +0.0000288 [−0.0000101, +0.0000675] (Holm p 0.3038, folds opposite signs), no look meets the pre-registered shape criterion, 0 clipped fits and max |grad| 8.77e-13, descriptive blowout terciles show no under-hit gradient (high-tercile realized over 0.48029 vs mean raw 0.49272), 67/67 verification checks PASS, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: comparator is the sharp closing bookmaker consensus, not a Kalshi ask or executable price, and the reused panel plus the weakly-worse look 1 make this a null calibration fact, not an edge); confidence: high in counts, fit arithmetic and verification, moderate in the slice-specific null claim, low in any general or tradable-edge claim.
