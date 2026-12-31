# Round 607 preregistration — zero-refit real-ask shadow validation on the fresh never-scored 2026-12-29 PT leftover-settled real-Kalshi slice (NBA 401910219 + NCAAB SDSUUCLA / AFAUTAH)

**Written:** 2026-12-30 ~07:45 PT (2026-12-30 ~15:45 UTC), after the outcome-free candidate freeze (the 261 candidate tickers come from the closed round 603 / round 604 candidate CSVs, rows that were excluded for missing grading data at their extraction time and are now gradable) and before any model-vs-outcome arithmetic for this cohort.
**Sample id:** `shadow_fixes_post_dec29_qtl_residual_games_yes_2026` (3 looks, closed)

## Queue assignment

Checked in order before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–606; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated. No OPEN Scout hypothesis was scoreable on already-settled real-Kalshi per-leg data ahead of this fresh slice.
- **Priority queue (a)/(3):** prospective post-Dec-18 real-ask shadow validation of the frozen `engine/shadow_fixes.py`, and the explicit lead at the end of round 606: "46 newly settled r603-excluded NCAAB tickers (in the closed r603 candidate file) and r604's remaining Dec 29 NBA game 401910219 (grading file now exists; 186 excluded candidate tickers in the closed r604 file) need separate fresh samples, not this one; wait for settled Dec 30+ QTL/tracker slices."

## Cohort freeze (before PREREG; outcome-free)

- Round 603 extracted the 2026-12-29 PT NCAAB quote-time-log slice at **22:24:11 PT Dec 29** (`round_603/legs_dec29_qtl_ncaab_yes.csv`) and excluded **96** canonical-YES tickers as `no_completed_scoreboard_event` (games 401911067 AKRMASS, 401911344 AFAUTAH, 401926140 SDSUUCLA). `data/cbb/scoreboard_20261229.json` now has mtime **06:22:19 PT Dec 30** (77 events; per preflight, 401911344 and 401926140 are now completed Final; 401911067 is still absent). **32 + 43 = 75** NCAAB game-line tickers are therefore now gradable.
- Round 604 extracted the 2026-12-29 PT NBA/NHL quote-time-log slice at **23:14:04 PT Dec 29** (`round_604/legs_dec29_qtl_nba_nhl_yes.csv`) and excluded **1,090** tickers (`missing_grading_file` 1,055; `unmatched_player` 35). `data/raw/grading/espn_nba_401910219.json` (HOU@LAL) now exists (mtime **23:39:02 PT Dec 29**, completed `STATUS_FINAL`, 25 min after r604 extraction). Its **186** NBA player-prop tickers are therefore now gradable. The remaining missing games (401910214/15/16 NBA, 401893024/25/26/27 NHL) still have no grading file; the 35 `unmatched_player` tickers stay excluded under the frozen rules.
- **Frozen candidate cohort:** the **261** tickers now gradable:
  - **186 NBA** player props (game 401910219): threes 57, rebounds 48, points 46, assists 35; side all `yes`; ask 0.02–0.99; `model_p` 0.0149–0.9863; `model_source` `nba-p0-cv-selected|v3_glm_empirical` 94 / `nba-p0-cv-selected|v3_glm` 92; lines 0.5–34.5; 1 game.
  - **75 NCAAB** game lines (games 401926140 SDSUUCLA and 401911344 AFAUTAH): total 38, spread 33, moneyline 4; side all `yes`; ask 0.02–0.96; `model_p` 0.0100–0.9765; all `ncaab_shadow:cbb_track_travel_v1_2026-11-30`; lines 1.5–187.5; 2 games.
  - `forward_tracker/log.jsonl` membership: 166 of 261 (120 NBA + 46 NCAAB).
- **Overlap:** 0 of the 261 tickers appear in any other round's `legs*.csv` / `events*.csv`, and 0 overlap with round 603's 1,707 scored rows or round 604's 1,322 scored rows (they were `y` NaN exclusions in their own candidate files). These outcomes were settled after rounds 603/604 extracted and scored; `forward_tracker/results.jsonl` / `chalk_capture/data/settled.jsonl` now hold the settled contract results and are used only as cross-checks.
- Look-ledger capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec29_qtl_residual_games_yes_2026') = 0`; planned 3 ≤ 3.

## Hypothesis and strongest counterargument

The served NBA/NCAAB models were worse than the Kalshi ask on the Dec 28–29 real-ask slices (rounds 589/591/596/603/604/606), and the frozen GH-010 NCAAB rule beat the served NCAAB model in round 603 (Holm p 0.000857) but still lost to the ask. This round asks whether the frozen zero-refit `engine/shadow_fixes.py` rules (GH-010 NCAAB, FBQ-029 NBA, FBQ-188/202 pooled 80–99%) transfer to the **fresh, never-scored 2026-12-29 PT leftover-settled real-Kalshi slice** (the r603/r604 excluded tickers whose grading sources arrived later).

**Lead counterargument (pre-registered):** every outcome is from 2026-12-29 PT and **settled before PREREG**; completion-file existence/status was known before PREREG but no model-vs-outcome arithmetic ran. This is an **exposed diagnostic**, not a held-out OOS or prospective score. It has only **3 game clusters** (1 NBA + 2 NCAAB) and 261 candidate legs, one PT date, and the slice is a **residual selection subset**: tickers excluded from r603/r604 only because their grading data was late. Selection and small cluster count make any CI wide and any finding fragile; the served comparator model is known weak (worse than ask on Dec 28–29); a positive GH-010 result would mostly mean calibration toward the market, not an edge; and the frozen rules have already been scored many times on Dec 18–29 slices without beating the ask.

## Cohort rule (frozen)

- **Universe:** the 261 tickers above (r604 rows with `game_id=401910219` and `y` NaN; r603 rows with `game_id` in {401926140, 401911344} and `y` NaN). Take the recorded canonical-YES row (`side=yes`, ask, bid, model_p, line, player/team/title, game_id, date).
- **Settlement (frozen mappers, unchanged):**
  - NBA player props: round 604 `build_rosters` / `settle_one` on `data/raw/grading/espn_nba_401910219.json` (completed boxscore; normalized-name match; exclude `dnp_or_empty_stats`, `unmatched_player`, `stat_missing`, `push`).
  - NCAAB game lines: round 603 `settle_ncaab` on `data/cbb/scoreboard_20261229.json` completed events (`moneyline`: team score > opponent; `spread`: team margin > threshold; `total`: total score > threshold; tie/push excluded; team resolution by abbreviation → round-555 alias → title-name).
  - Exclude any non-binary ticker; any `scalar`/`void` contract result in `forward_tracker/results.jsonl` or `chalk_capture/data/settled.jsonl` is excluded (not a binary YES leg).
- **Mapper validations before scoring (must be 0 mismatches; any mismatch stops scoring):**
  1. Re-settle round 604's 1,322 already-settled NBA/NHL legs with the same r604 mapper; 0 mismatches.
  2. Re-settle round 603's 1,707 already-settled NCAAB legs with the same r603 scoreboard mapper; 0 mismatches.
  3. Cross-check every settled cohort leg `y` against the independent `forward_tracker/results.jsonl` / `chalk_capture` contract result (`yes`/`no`); 0 mismatches.

## Fixed contrasts and metrics (zero refit; identical to rounds 532/539/549/550/551/576/589/591/596/603/604/606)

Evaluate the frozen `engine/shadow_fixes.py` rules on this slice only (no refit, no parameter change):
- **GH-010** NCAAB shadow: `gh010_ncaab_zero_refit_shadow(model_p, market=mk, ask=ask)` (applied to NCAAB legs).
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`): `fbq029_shadow_calibrate(model_p, sport="nba", mode="joint")` (applied to NBA legs).
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99%: `fbq188_fbq202_priorfit_transfer_shadow(model_p, sport=sport, ask=ask)` with the row's sport (`nba` / `ncaab`).
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed; descriptive).
- **FBQ-048** date-latent copula pseudo-tickets K=5/10 (single date; descriptive only).
- **FBQ-190** same-player pts+tpm pairs (descriptive; this slice has 1 NBA game).
- **GH-008 / FBQ-197** blocked (historical fit input absent; do not refit on this slice).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, mean shadow, ROI and mean PnL at Kalshi ceil fee and continuous fee, 2,000-draw **game-cluster** bootstrap 95% CIs and two-sided normal-approx raw p (cluster = `game_id`, seed **20261308**), Holm across the 3 registered looks at α = 0.05 (undefined raw p treated as 1.0). A cluster bootstrap with fewer than 5 clusters (k < 5) or n < 5 returns undefined CI/p (null). **Because this slice has only 3 game clusters, all registered CI/p values will be undefined (null) under this frozen rule; the point estimates are still reported.**

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec29_qtl_residual_games_yes_2026`

1. `gh010_ncaab_all_dBrier_vs_model` — all settled NCAAB legs, ΔBrier (GH-010 NCAAB shadow − live `model_p`).
2. `fbq029_nba_all_dBrier_vs_model` — all settled NBA legs, ΔBrier (FBQ-029 NBA shadow − live `model_p`).
3. `fbq188_pooled_p080_099_dBrier_vs_model` — pooled settled legs with `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live `model_p`).

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under the sample id in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **Confirmed winner** criterion (unchanged): ΔBrier < 0 AND 95% game-cluster CI upper bound < 0 AND Holm p < 0.05. Otherwise **null**. (With 3 game clusters the CI/p are undefined, so no look can be a confirmed winner.)
- **Promotion:** none. Paper only; no production change, no bets, no orders, no RFQs.
- **Descriptive (not registered):** model-vs-ask Brier/LL/ROI on this slice, by sport/market/side and by band, hit vs mean ask, FBQ-191 kept vs vetoed, FBQ-048 pseudo-tickets, FBQ-190 pairs.

## Hard-rule compliance

- Paper only; no bets, orders, RFQs, or spending. No live DBs read. `data/raw/grading/espn_nba_401910219.json`, `data/cbb/scoreboard_20261229.json`, `forward_tracker/results.jsonl`, `chalk_capture/data/settled.jsonl`, prior round CSVs and `engine/shadow_fixes.py` were read read-only. 0 overlap with prior scored legs/events files; 0 held-out OOS (all outcomes settled before PREREG); exposed real-Kalshi comparisons only. Round 450 CBB capture stayed sealed. Production untouched. Compute: light local extraction (261 rows, one file at a time, nice/ionice); scoring and verification off-box via CoS-108/CoS-111 (Runpod first, then Agent37).
