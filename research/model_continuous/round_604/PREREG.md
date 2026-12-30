# Round 604 preregistration — zero-refit real-ask shadow validation on the fresh never-scored 2026-12-29 PT NBA + NHL quote-time-log slice

**Written:** 2026-12-29 ~23:20 PT (2026-12-30 ~07:20 UTC), after the metadata-only preflight (`preflight_604.py` / `preflight_604.json`) and before any model-vs-outcome arithmetic for this cohort.
**Sample id:** `shadow_fixes_post_dec29_qtl_nba_nhl_yes_2026` (3 looks, closed)

## Queue assignment

Checked in order before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–603; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `status=blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated. No OPEN Scout hypothesis was scoreable on already-settled real-Kalshi per-leg data ahead of this fresh Dec 29 NBA+NHL slice.
- **Priority queue (a)/(3):** prospective post-Dec-18 real-ask shadow validation of frozen `engine/shadow_fixes.py`. Round 603 scored only the **2026-12-29 PT NCAAB** quote-log slice (1,707 legs). The **2026-12-29 PT NBA + NHL** quote-log slice on disk now was **never scored by any prior round**: **0 of its 2,412 eligible YES tickers** are in the 85,503-ticker prior scored union (`forward_tracker/results.jsonl` + `chalk_capture/data/settled.jsonl` + 20 prior round leg/event CSVs). `forward_tracker/results.jsonl` has 0 `26DEC29` rows; `chalk_capture` settled has 0 `26DEC29` lines; `research/model_continuous/round_604/` had no earlier PREREG / REPORT / script work.
- **Fresh slice preflight (metadata only):** 628 quote-time-log snapshots → 133,766 Dec-29 NBA+NHL rows → 80,304 eligible pregame pre-tip rows (both sides) → 2,412 eligible tickers (all canonical YES, 0 in prior scored union) across **20 games**:
  - **NBA 1,890** across 9 games — `prop_assists` 400, `prop_points` 455, `prop_rebounds` 478, `prop_threes` 557; models `nba-p0-cv-selected|v3_glm` 957, `nba-p0-cv-selected|v3_glm_empirical` 933;
  - **NHL 522** across 11 games — `prop_points` 522; model `nhl-p0-cv-selected|v3_glm` 522.
  - `model_p` range 0.01–0.986278; `ask` range 0.01–0.99; bands `p<=0.50` 1,710, `0.50<p<=0.80` 486, `0.80<p<=0.90` 142, `p>0.90` 74, `0.80<=p<=0.99` 216.
  - **Completed grading files at preflight (outcome-free status only):** 12 games = **5 NBA** (`401910211` ATL@CHI 253 tickers, `401910212` CHA@ORL 168, `401910213` IND@LAC 207, `401910217` POR@BKN 198, `401910218` SAC@PHI 223 → 1,049) + **7 NHL** (`401893019` MTL@CBJ 52, `401893020` OTT@DAL 38, `401893021` TB@NSH 31, `401893022` NYR@DET 43, `401893023` PIT@CAR 48, `401893028` SEA@PHI 47, `401893029` ANA@TOR 49 → 308), **1,357 candidate tickers**; 8 games (4 NBA: `401910214/215/216/219`; 4 NHL: `401893024/025/026/027`) have no completed grading file and will be excluded (`grading_not_completed` / `missing_grading_file`).
  - Tracker membership (descriptive): 1,429 of 2,412 candidates are in `forward_tracker/log.jsonl` for `26DEC29` (19,507 rows / 2,749 distinct tickers, prospective, unscored); 983 are not.

## Hypothesis and strongest counterargument

The frozen round-532/539/549/550/551/576/577/589/591/592 shadow evaluation found no stable real-ask edge: FBQ-029 NBA harm reproduced on Dec 25 (r532) and Dec 26 forward-tracker (r549), replicated null on Dec 26 residual (r550), Dec 26 residual-ESPN (r551), and Dec 28 NBA+NHL (r592); FBQ-188/202 prior-fit transfer was null on every slice; FBQ-029 NHL was null. This round asks whether the same **zero-refit** shadow rules replicate on the fresh, never-scored Dec 29 **NBA + NHL** quote-time-log contracts (served models `nba-p0-cv-selected|v3_glm`, `nba-p0-cv-selected|v3_glm_empirical`, `nhl-p0-cv-selected|v3_glm`).

**Lead counterargument (pre-registered):** this slice is **one PT date, exposed, and settled before PREREG**. The 12 completed games give only **5 NBA game clusters** and **7 NHL game clusters**; the pooled 0.80–0.99 band has only 216 candidates before exclusions. The 5 NBA games started 16:00–19:00 PT and all 12 games were final before ~22:00 PT; outcomes were final in `data/raw/grading/espn_*.json` before this PREREG. The served models have scored worse than the Kalshi ask on prior real-ask slices, and a shadow that only closes the gap to the ask is calibration toward the market, not an edge. Nothing here can be a general or tradable-edge claim: no held-out OOS, no prospective leg.

## Data (read-only; no writes outside this round folder, the queue status lines and the look ledger)

1. `research/model_continuous/quote_time_log/log/snap_*.parquet` (628 files at preflight, range 2026-12-29T16:33:19Z..2026-12-30T03:08:42Z) — Dec 29 NBA/NHL rows 133,766; eligible pregame pre-tip rows 80,304 both sides; 2,412 eligible canonical-YES tickers.
2. `data/raw/grading/espn_{nba,nhl}_<gid>.json` — completed (`STATUS_FINAL`) finals for the 12 games listed above (5 NBA + 7 NHL). The 8 games without a completed grading file are excluded.
3. `research/forward_tracker/log.jsonl` — 19,507 `26DEC29` rows / 2,749 distinct tickers; used only to label tracker vs non-tracker membership descriptively (not an exclusion).
4. `research/model_continuous/round_550/legs_dec26_qtl_residual.csv` and `research/model_continuous/round_592/legs_dec28_qtl_nba_nhl_yes.csv` — prior settled NBA/NHL legs used **only to validate the box-score settlement mapper** (not scored here).

## Cohort construction (pre-registered; preflight counts)

From the quote-time-log snapshots with `game_date_pt == 2026-12-29` and `sport in {NBA, NHL}`:
1. Keep rows with `pregame == True`, `ask_valid == True`, `minutes_to_tip > 0`, `0 < ask < 1`, `0 < model_p < 1`, `model_p` non-missing, `side in {yes, no}`.
2. Take the **last** (latest `snapshot_ts_utc`) valid pre-tip quote row per `(ticker, side)`.
3. Exclude every ticker present in the prior scored union (forward_tracker/results.jsonl + chalk_capture settled.jsonl + prior round `legs*.csv`/`events*.csv` tickers; 85,503 tickers at preflight).
4. Keep **one canonical side per contract: `side == "yes"`**.
5. Settle each remaining YES ticker from the completed Dec 29 ESPN grading boxscore; exclude legs that cannot be uniquely mapped to a player stat (`unmatched_player`), whose player did not play / has no stats entry (`dnp_or_empty_stats`), have a non-numeric stat (`stat_missing`), have a non-completed or missing grading file (`grading_not_completed` / `missing_grading_file`), or an exact push (`push`).
6. Market map: NBA `prop_assists→ast`, `prop_rebounds→reb`, `prop_points→pts`, `prop_threes→tpm`; NHL `prop_points→goals+assists`.

**Mapper validation before scoring (must be 0 mismatches on covered legs):** re-settle the previously settled NBA/NHL legs from round 550 (791 mapped legs) and the Dec 28 NBA+NHL legs from round 592 (1,154 mapped legs) from their completed ESPN grading files. Any mismatch stops scoring and is reported; validation does not change any registered look.

## Fixed contrasts and metrics (zero refit; identical to rounds 532/539/549/550/551/576/577/589/591/592)

Evaluate the frozen `engine/shadow_fixes.py` rules on this slice only (no refit, no parameter change):
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99% (per sport and pooled) vs live `model_p`: `fbq188_fbq202_priorfit_transfer_shadow(model_p, sport, ask)`.
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`): `fbq029_shadow_calibrate(model_p, sport, mode="joint")`.
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed; descriptive).
- **FBQ-048** date-latent copula pseudo-tickets K=5/10 (single date; descriptive only).
- **FBQ-190** NBA same-player pts+tpm main-line OO/UU pairs (descriptive if pairs exist).
- **GH-010** NCAAB (0 rows; descriptive note).
- **GH-008** and **FBQ-197**: blocked — the historical fit input `fs_nba_base.parquet` is absent on disk; do **not** refit on this slice.
- Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196: no covariates in forward quote-log rows).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, mean shadow, ROI and mean PnL at Kalshi ceil fee, 2,000-draw **game-cluster** bootstrap 95% CIs and two-sided normal-approx raw p (cluster = `game_id`, seed **20261308**), Holm across the 3 registered looks at α = 0.05 (undefined raw p treated as 1.0). As in rounds 550/551/589/591/592, a cluster bootstrap with fewer than 5 clusters (k < 5) or n < 5 returns undefined CI/p (null).

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec29_qtl_nba_nhl_yes_2026`

Capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec29_qtl_nba_nhl_yes_2026')` = **0**; planned 3 = 0 existing + 3 ≤ 3.

1. `fbq188_pooled_p080_099_dBrier_vs_model` — all sports pooled, `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live model).
2. `fbq029_nba_all_dBrier_vs_model` — all settled NBA legs, ΔBrier (FBQ-029 NBA shadow − live model).
3. `fbq029_nhl_all_dBrier_vs_model` — all settled NHL player-points legs, ΔBrier (FBQ-029 NHL shadow − live model).

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under `shadow_fixes_post_dec29_qtl_nba_nhl_yes_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **Confirmed winner** criterion (unchanged): ΔBrier < 0 AND 95% game-cluster CI upper bound < 0 AND Holm p < 0.05 AND (descriptive) both sports same sign as reported; otherwise **null**.
- **No promotion, no production change, no model edit regardless of sign.** This is a frozen-rule replication check on a new exposed slice; report stability vs rounds 532/539/549/550/551/592 side by side.
- `exposed_n = settled legs`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
- Off-box scoring per CoS-108: the compact settled cohort CSV and `engine/shadow_fixes.py` go to Agent37; only light extraction/merge/verification runs locally.
