# Round 610 preregistration — zero-refit real-ask shadow validation on the fresh never-scored 2026-12-29 PT late-graded real-Kalshi slice (NBA 401910214/15/16 + NHL 401893024-27)

**Written:** 2026-12-30 ~10:25 PT (2026-12-30 ~18:25 UTC), after the outcome-free preflight (`preflight_610.py` → `preflight_610.json`) and before any leg-settlement / model-vs-outcome arithmetic for this cohort.
**Sample id:** `shadow_fixes_post_dec29_qtl_late_games_yes_2026` (3 looks, closed)

## Queue assignment

Checked in order before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–609; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated. No OPEN Scout hypothesis was scoreable on already-settled real-Kalshi per-leg data ahead of this fresh slice.
- **Priority queue (a)/(3):** prospective post-Dec-18 real-ask shadow validation of the frozen `engine/shadow_fixes.py`, and the explicit lead at the end of rounds 604/607/609: the remaining Dec 29 late-graded leftovers (NBA `401910214/15/16`, NHL `401893024–27`) each need a fresh sample once grading files exist.

## Cohort freeze (before PREREG; outcome-free)

- Round 604 extracted the 2026-12-29 PT NBA/NHL quote-time-log slice at **23:14:04 PT Dec 29** (`round_604/legs_dec29_qtl_nba_nhl_yes.csv`, sha256 `b8995ac0d3661232c71d9951fe634c9ab5f9e50500255d8f224408df778559f9`; 2,412 canonical-YES candidate tickers; 1,322 settled; 1,090 excluded = `missing_grading_file` 1,055 + `unmatched_player` 35).
- `data/raw/grading/espn_{nba,nhl}_{gid}.json` for the **7 remaining games** now exist (mtime **08:33 PT Dec 30**) and each header reports **STATUS_FINAL / completed=true** (preflight, outcome-free):
  - NBA **401910214** 222 tickers, **401910215** 225, **401910216** 208 → **655** NBA player-prop tickers.
  - NHL **401893024** 70 tickers, **401893025** 46, **401893026** 50, **401893027** 48 → **214** NHL player-points tickers.
- **Frozen candidate cohort:** the **869** r604 candidate rows with `y` NaN and `game_id` in those 7 games:
  - NBA 655: threes 196, rebounds 167, points 157, assists 135; `model_source` `nba-p0-cv-selected|v3_glm` 331 / `nba-p0-cv-selected|v3_glm_empirical` 324; 3 games.
  - NHL 214: player points; all `nhl-p0-cv-selected|v3_glm`; 4 games.
  - side all `yes`; ask 0.02–0.99; `model_p` 0.0100–0.986226; lines 0.5–39.5; `0.80 <= model_p <= 0.99`: 76; `forward_tracker/log.jsonl` membership: 509 of 869 (360 not in tracker).
- **Overlap:** 0 of the 869 tickers appear in the prior scored union (16,325 tickers across 22 prior round legs/events files plus the scored rows of r604 and r607). They were `y` NaN exclusions in r604's own candidate file and never scored by any prior round. Outcomes settled after r604 extracted; `forward_tracker/results.jsonl` / `chalk_capture/data/settled.jsonl` are used only as contract cross-checks.
- Look-ledger capacity checked before scoring: `shadow_fixes_post_dec29_qtl_late_games_yes_2026` has 0 rows in `research/model_continuous/LOOK_LEDGER.jsonl` (2,486 total rows); planned 3 ≤ 3.
- The remaining unfrozen Dec 29 residual (`unmatched_player` 33 tickers in r604: 16 on 401910213 + 17 on 401910218; 2 on NHL 401893019; round 450 CBB capture) is NOT part of this cohort and stays excluded under the frozen rules.

## Hypothesis and strongest counterargument

The served NBA/NHL models were worse than the Kalshi ask on the Dec 28–29 real-ask slices (rounds 592/603/604/606/607), and the frozen zero-refit `engine/shadow_fixes.py` rules (FBQ-188/202 pooled 80–99%, FBQ-029 NBA, FBQ-029 NHL) have been null across that family. This round asks whether those frozen rules transfer to the **fresh, never-scored 2026-12-29 PT late-graded real-Kalshi slice** (the 7 games whose grading arrived after r604).

**Lead counterargument (pre-registered):** every outcome is from 2026-12-29 PT and **settled before PREREG**; grading-file existence/status was known before PREREG but no model-vs-outcome arithmetic ran. This is an **exposed diagnostic**, not a held-out OOS or prospective score. It has **7 game clusters** (3 NBA + 4 NHL) and 869 candidate legs, one PT date, and the slice is a **residual selection subset**: tickers excluded from r604 only because their grading data was late. Selection and the single date make any CI wide; the served comparator model is known weak (worse than ask on Dec 28–29); a positive shadow result would at most mean calibration toward the market, not an edge over the ask; and the frozen rules have already been scored many times on Dec 18–29 slices without beating the ask.

## Cohort rule (frozen)

- **Universe:** the 869 tickers above (r604 rows with `game_id` in the 7 games and `y` NaN). Take the recorded canonical-YES row (`side=yes`, ask, bid, model_p, line, player/team, game_id, date, model_source, in_tracker).
- **Settlement (frozen mapper, unchanged from round 604):** NBA player props and NHL player points via `round_604/extract_604.py` `build_rosters` / `settle_one` on `data/raw/grading/espn_{nba,nhl}_{gid}.json` (completed boxscore; normalized-name match; exclude `dnp_or_empty_stats`, `unmatched_player`, `stat_missing`, `push`, `missing_line`, `grading_not_completed`). Positive `y=1` iff stat value > line for canonical YES.
- **Contract cross-check:** exclude `contract_scalar_or_void` rows; any disagreement between mapper `y` and a binary `forward_tracker/results.jsonl` or `chalk_capture/data/settled.jsonl` result is logged as a conflict and stops scoring for review.
- **Mapper validation:** re-run the frozen mapper on the already-settled r604 cohort (1,322 rows) and the settled r607 cohort (248 rows) and confirm 0 mismatches before scoring this cohort.
- **Shadow rules (frozen, zero refit):** `engine/shadow_fixes.py`
  - **FBQ-029** static per-sport shadow calibration: `fbq029_shadow_calibrate(model_p, sport=sport, mode="joint")` with the row's sport (`nba` / `nhl`).
  - **FBQ-188 / FBQ-202** prior-fit transfer 80–99%: `fbq188_fbq202_priorfit_transfer_shadow(model_p, sport=sport, ask=ask)` with the row's sport (`nba` / `nhl`).
  - **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed; descriptive).
  - **FBQ-048** date-latent copula pseudo-tickets K=5/10 (single date; descriptive only).
  - **FBQ-190** same-player pts+tpm pairs (descriptive; 3 NBA games).
  - **GH-010** NCAAB not applicable (0 NCAAB rows). **GH-008 / FBQ-197** blocked (historical fit input absent; do not refit on this slice).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, mean shadow, ROI and mean PnL at Kalshi ceil fee and continuous fee, 2,000-draw **game-cluster** bootstrap 95% CIs and two-sided normal-approx raw p (cluster = `game_id`, seed **20261308**), Holm across the 3 registered looks at α = 0.05 (undefined raw p treated as 1.0). A cluster bootstrap with fewer than 5 clusters (k < 5) or n < 5 returns undefined CI/p (null). This slice has 7 game clusters, so CI/p are defined.

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec29_qtl_late_games_yes_2026`

1. `fbq188_pooled_p080_099_dBrier_vs_model` — pooled settled legs with `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live `model_p`).
2. `fbq029_nba_all_dBrier_vs_model` — all settled NBA legs, ΔBrier (FBQ-029 NBA shadow − live `model_p`).
3. `fbq029_nhl_all_dBrier_vs_model` — all settled NHL legs, ΔBrier (FBQ-029 NHL shadow − live `model_p`).

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under the sample id in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **Confirmed winner** criterion (unchanged): ΔBrier < 0 AND 95% game-cluster CI upper bound < 0 AND Holm p < 0.05. Otherwise **null**.
- **Promotion:** none. Paper only; no production change, no bets, no orders, no RFQs.
- **Descriptive (not registered):** model-vs-ask Brier/LL/ROI on this slice, by sport/market/side and by band, hit vs mean ask, FBQ-191 kept vs vetoed, FBQ-048 pseudo-tickets, FBQ-190 pairs.

## Hard-rule compliance

- Paper only; no bets, orders, RFQs, or spending. No live DBs read. `data/raw/grading/espn_{nba,nhl}_{gid}.json`, `forward_tracker/results.jsonl`, `chalk_capture/data/settled.jsonl`, prior round CSVs and `engine/shadow_fixes.py` are read read-only. 0 overlap with prior scored legs/events files; 0 held-out OOS (all outcomes settled before PREREG); exposed real-Kalshi comparisons only. Round 450 CBB capture stayed sealed. Production untouched. Compute: light local extraction (869 rows, 7 grading files, one at a time, nice/ionice); scoring and verification off-box via CoS-108/CoS-111 (Runpod first, then Agent37).
