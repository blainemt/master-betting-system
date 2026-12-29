# Nov 4 MEGA feasibility and review alternatives

Validated November 04, 2026, 01:51:51 PM PT. **The requested 60–70 / 80–100 leg, 100x+ / 300x+ builds are INFEASIBLE under the model, price and correlation rules.** The two requested filenames contain smaller review alternatives in the exact SAFE50 document shape. They are not the requested mega parlays and are not recommendations to place small bets. No p floor was relaxed to manufacture a large ticket.

| File | Legs / games | Posted | Model product hit* | Dependence scenario* | Reference MIN_MULT (70%) | $1.50 gross at posted |
|---|---:|---:|---:|---:|---:|---:|
| [MEGA_A](../live_snipe/nov4/chosen_MEGA_A.json) | 9 / 8 | 2.5098x | 50.58% | 50.81% | 1.75x | $3.76 |
| [MEGA_B](../live_snipe/nov4/chosen_MEGA_B.json) | 10 / 9 | 2.9527x | 43.04% | 43.24% | 2.06x | $4.43 |

*These are products/scenarios built from calibrated marginal model probabilities, not independently validated ticket hit probabilities. Numerical per-leg confidence does not establish that the full ticket is “super safe.” Gross payout is before fees and includes stake. No real maker quote was requested. Posted = 1 / product(YES asks); it is not an executable combo quote. Reference MIN_MULT values are supplied only to fulfill the research comparison; both tickets miss the intended big-payout task.

B strictly extends A, sharing all 9 A legs. A retains only p ≥90%; B admits one additional NBA leg at p ≥85%. Every CBB leg is ≥92%. Every ask is ≤p. Maximum same-game count is 2; actual earliest-game buffer was 128.1 minutes at validation.

The final pool contains 40 qualifying exact contracts, mostly alternate rungs on the same outcomes. With one rung per exposure, no ML+spread or total+team-total nesting, |same-game binary correlation|≤0.35, at most three legs per game and one per CBB game, the exhaustive per-game enumeration permits at most **10 nonredundant legs**. The 90% pool permits at most 9. Even selecting the highest posted option in every game yields only **4.0889x**; this is an upper bound under these filters, not a firm quote. The chosen pair maximizes leg count, then the number of ≥90% legs, then payout. This prioritizes the user's probability preference over using extra 85–90% rungs for a few additional x.

## Combo leg limit

The current KXMVECROSSCATEGORY-R collection reports size_min=2 and size_max=0. The official schema describes the field as the total maximum but does not define the zero sentinel, and selected_markets has no maxItems bound. Therefore zero alone is not proof of an absolute unlimited maximum. A GET-only public multivariate-market sample contains an existing **101-leg combo with 101 unique markets** (and 72- and 61-leg examples), proving that 100 is possible. No finite absolute API cap was established. The task is constrained by the qualifying slate rather than a demonstrated cap below 100. See [limits.json](limits.json) for exact market tickers and the public sample URL. Per-event size_max limits are separately checked.

Primary references: [collection endpoint](https://docs.kalshi.com/api-reference/multivariate/get-multivariate-event-collection), [creation schema](https://docs.kalshi.com/api-reference/multivariate/create-market-in-multivariate-event-collection), [OpenAPI specification](https://docs.kalshi.com/openapi.yaml). No creation request was sent to test a cap.

## Coverage and probability provenance

Fresh capture: 10,476 markets / 443 events across NBA, NHL, CBB, WBB and CFB, plus an NFL schedule check. The final full-event refresh repriced 8,478 exact-model markets across 246 events, including earlier value exclusions. NBA and NHL ML, alternate spreads, totals and available team totals were evaluated alongside player ladders. The explicit PMF prop audit scored 6,149 rungs (PTS, REB, AST, 3PT, PRA and supported NHL points); 32 had calibrated p≥85%, but **zero** also passed ask≤p and the role screen. Protected variants were included. Kalshi's current combo collection supplies no NHL SOG event for tonight; a non-combinable or absent SOG contract was never invented. NHL goals/assists without a supported production PMF and partial-game game lines without an exact calibrated adapter were rejected rather than using odds or scaling a full-game forecast.

NBA/NHL player p comes from the exact production PMF tail at the market floor_strike, transformed with Nov4 model-only Platt coefficients. No ask or bookmaker probability enters p. Injury, role, sample-size and minutes gates from the existing scorer remain. The market is only a value/disagreement check. NBA Platt coefficients are intercept 0.04668519896596942 and slope 0.477620065163863; raw 85% is only about 70.6% after calibration. Protected and unprotected duplicates never count as separate independent exposures.

NBA/NHL game p uses joint-team-scores-recovery-v1 with paired historical residuals, exact integer settlement semantics and frozen 2024-season monotone CDF calibration. No market-implied fallback or market blend is present. These game-line artifacts are research_only: calibration at historical fixed lines does not certify the currently selected Kalshi tails, and this score model does not explicitly incorporate current injuries. Their numerical probabilities are research estimates, not proven trade safety.

CBB uses the retained round-4 paper model: equal-weight margin, 60-day-decay total and the retained absence correction, with calibration trained only on completed seasons 2024–2026 for season 2027 forecasts. Both selected legs are ≥92%, one per game. Opening-week availability is unknown and selected-market edge remains unproven; CBB is explicitly paper-only. The prior v1 and current retained model were not mixed to pick whichever probability was larger. WBB has no supported independent calibrated model in this pipeline. CFB exact spread/total residual-CDF scoring evaluated 134 available contracts; none cleared 85% with value. There are no Nov4 NFL games to add.

The final rerun recomputed game forecasts from shared current history; these differed materially from the earlier saved SAFE forecasts and reduced the admissible pool. The earlier 24/25-leg draft was superseded. Final JSONs and this report use only the last captured model/price evidence. Forecast means, exact probabilities and model hashes are retained for audit; no optimistic earlier forecast was preserved solely to recover leg count.

## Dependence and compatibility

Same-game probabilities use the existing SAFE builder residual copula with marginals recalibrated to each exact p. Positive or negative binary correlation above 0.35 in magnitude is excluded. Across-game multiplication is an assumption; common model error is not captured. There is no separately validated joint ticket model.

The chosen documents have exactly prod_ask and legs at the root and carry the fields consumed by the unchanged refresh_keep.py and place_ab.py. Their required schema and exact YES probabilities were independently checked, including event collection limits, fresh asks, start times, nested overlap and correlation. Neither execution script was run. place_ab.py defaults to an additional 80%-of-posted acceptance rule, so an input MIN_MULT near 70% does not by itself lower that existing policy.

## Exact leg lists

### MEGA_A: 2.5098x posted

| PT start | Game / teams | YES leg | Calibrated p | Ask | Ticker |
|---|---|---|---:|---:|---|
| 4:00 PM | Fairleigh Dickinson Knights @ Butler Bulldogs | Butler wins by over 2.5 points | 96.46% | 96.00% | `KXNCAAMBSPREAD-26NOV04FDUBUT-BUT3` |
| 4:30 PM | Charlotte Hornets @ Brooklyn Nets | Brooklyn over 93.5 points scored | 90.36% | 87.00% | `KXNBATEAMTOTAL-26NOV04CHABKN-BKN94` |
| 4:30 PM | Milwaukee Bucks @ Boston Celtics | Milwaukee over 93.5 points scored | 90.07% | 87.00% | `KXNBATEAMTOTAL-26NOV04MILBOS-MIL94` |
| 5:00 PM | Indiana Pacers @ Memphis Grizzlies | Memphis over 103.5 points scored | 92.19% | 92.00% | `KXNBATEAMTOTAL-26NOV04INDMEM-MEM104` |
| 5:30 PM | Minnesota Timberwolves @ Houston Rockets | Houston over 97.5 points scored | 93.90% | 93.00% | `KXNBATEAMTOTAL-26NOV04MINHOU-HOU98` |
| 5:30 PM | Minnesota Timberwolves @ Houston Rockets | Minnesota over 93.5 points scored | 91.48% | 89.00% | `KXNBATEAMTOTAL-26NOV04MINHOU-MIN94` |
| 6:30 PM | Dallas Mavericks @ San Antonio Spurs | Dallas over 94.5 points scored | 90.13% | 89.00% | `KXNBATEAMTOTAL-26NOV04DALSAS-DAL95` |
| 7:00 PM | Milwaukee Panthers @ Santa Clara Broncos | Santa Clara wins by over 5.5 points | 93.71% | 87.00% | `KXNCAAMBSPREAD-26NOV04MILWSCU-SCU6` |
| 7:30 PM | Miami Heat @ LA Clippers | Los Angeles C over 95.5 points scored | 96.33% | 93.00% | `KXNBATEAMTOTAL-26NOV04MIALAC-LAC96` |

Within-game Fréchet range, assuming games independent: 50.27%–53.86%. Global dependence-free lower bound: 34.62%.

### MEGA_B: 2.9527x posted

| PT start | Game / teams | YES leg | Calibrated p | Ask | Ticker |
|---|---|---|---:|---:|---|
| 4:00 PM | Fairleigh Dickinson Knights @ Butler Bulldogs | Butler wins by over 2.5 points | 96.46% | 96.00% | `KXNCAAMBSPREAD-26NOV04FDUBUT-BUT3` |
| 4:00 PM | Philadelphia 76ers @ Detroit Pistons | Detroit over 99.5 points scored | 85.10% | 85.00% | `KXNBATEAMTOTAL-26NOV04PHIDET-DET100` |
| 4:30 PM | Charlotte Hornets @ Brooklyn Nets | Brooklyn over 93.5 points scored | 90.36% | 87.00% | `KXNBATEAMTOTAL-26NOV04CHABKN-BKN94` |
| 4:30 PM | Milwaukee Bucks @ Boston Celtics | Milwaukee over 93.5 points scored | 90.07% | 87.00% | `KXNBATEAMTOTAL-26NOV04MILBOS-MIL94` |
| 5:00 PM | Indiana Pacers @ Memphis Grizzlies | Memphis over 103.5 points scored | 92.19% | 92.00% | `KXNBATEAMTOTAL-26NOV04INDMEM-MEM104` |
| 5:30 PM | Minnesota Timberwolves @ Houston Rockets | Houston over 97.5 points scored | 93.90% | 93.00% | `KXNBATEAMTOTAL-26NOV04MINHOU-HOU98` |
| 5:30 PM | Minnesota Timberwolves @ Houston Rockets | Minnesota over 93.5 points scored | 91.48% | 89.00% | `KXNBATEAMTOTAL-26NOV04MINHOU-MIN94` |
| 6:30 PM | Dallas Mavericks @ San Antonio Spurs | Dallas over 94.5 points scored | 90.13% | 89.00% | `KXNBATEAMTOTAL-26NOV04DALSAS-DAL95` |
| 7:00 PM | Milwaukee Panthers @ Santa Clara Broncos | Santa Clara wins by over 5.5 points | 93.71% | 87.00% | `KXNCAAMBSPREAD-26NOV04MILWSCU-SCU6` |
| 7:30 PM | Miami Heat @ LA Clippers | Los Angeles C over 95.5 points scored | 96.33% | 93.00% | `KXNBATEAMTOTAL-26NOV04MIALAC-LAC96` |

Within-game Fréchet range, assuming games independent: 42.78%–45.84%. Global dependence-free lower bound: 19.72%.

## Evidence and hard-rule audit

Derived code reuses/adapts codex_nov4_safe capture writer, exact scorer and build_safe dependence/option/exposure logic, and codex_nov4_kalshi exact-strike scoring. score_reused.py changes only its output destination, allowable ask range (0<ask<1 rather than the old 10–97 cent screen) and known Kalshi/ESPN team aliases; score_mega.py adds existing PMF families. No model was fitted or tuned to reach the payout target.

[validation.json](validation.json), [selection.json](selection.json), [source_hashes.json](source_hashes.json), [model_hashes.json](model_hashes.json), [selected_market_evidence.json](selected_market_evidence.json), and the compressed evidence_bundle.json.gz preserve the review. The bundle contains both capture stages, GET receipts, model inputs, college predictions, exact prop/college exclusion audits and the official schema.

Only this task's research files and two new chosen files were written. No bets, orders, RFQs, accepts, combo creations, process restarts, pushes or protected-file writes were performed. 11 protected preexisting file hashes changed while concurrent runs were active; validation records those paths without attributing their changes to this task. Only explicitly enumerated task-owned files are included in the local commit.
