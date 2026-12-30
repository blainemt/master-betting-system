# Round 592 preregistration — zero-refit real-ask shadow validation on the fresh never-scored 2026-12-28 PT NBA + NHL quote-time-log slice

**Written:** 2026-12-29 00:20 PT (2026-12-29 08:20 UTC), after the metadata-only preflight (`preflight_592.py` / `preflight_592.json`) and before scoring any outcome metric for this cohort.

## Queue assignment

Checked in order before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–591; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` (5,020 sides / 16 games, 0 newly scored sides) and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated. No other OPEN Scout hypothesis was scoreable on already-settled real-Kalshi per-leg data this round.
- **Priority queue (a)/(3):** prospective post-Dec-18 real-ask shadow validation of frozen `engine/shadow_fixes.py`. Rounds 589 and 591 scored the **NCAAB** Dec 28 quote-log slices only (182 residual legs + 309 tracker legs). The **NBA + NHL** Dec 28 quote-log slice on disk now (11 games: 4 NBA + 7 NHL, all `STATUS_FINAL` in `data/raw/grading/espn_*.json`) was **never scored by any prior round**: **0 of its 1,156 eligible YES tickers** are in the 81,185-ticker prior scored union (forward_tracker/results.jsonl + chalk_capture settled.jsonl + 16 prior round leg/event CSVs). `forward_tracker/results.jsonl` still ends at `26DEC27` (0 `26DEC28` lines); `chalk_capture` settled ends `26DEC27`; `research/model_continuous/round_592/` had no earlier PREREG / REPORT / script work.
- `data/cbb/scoreboard_20261229.json` exists (mtime 23:00 PT Dec 28) but Dec 29 games have not started/settled; Dec 29 quote-log snapshots are pre-tip for unplayed games.

## Hypothesis and strongest counterargument

The frozen round-532/539/549/550/551/576/577/589/591 shadow evaluation found no stable real-ask edge: FBQ-029 NBA harm reproduced on Dec 25 (r532) and Dec 26 forward-tracker (r549), replicated null on Dec 26 residual (r550) and Dec 26 residual-ESPN (r551); FBQ-188/202 prior-fit transfer was null on every slice; GH-010 NCAAB only tied/lagged the ask across three single-date slices. This round asks whether the same **zero-refit** shadow rules replicate on the remaining fresh Dec 28 **NBA + NHL** quote-time-log contracts (the default served models `nba-p0-cv-selected|v3_glm`, `v3_glm_empirical`, `nhl-p0-cv-selected|v3_glm`).

**Lead counterargument (pre-registered):** this slice is **one PT date, exposed, and small**: 11 game clusters total, only **4 NBA game clusters** (so the NBA look's game-cluster bootstrap CI and raw p are undefined under the frozen k>=5 clause), 1,156 legs, and 0.80–0.99 band only 98 legs. Every game settled before this PREREG. The 711 tickers that also appear in `forward_tracker/log.jsonl` for `26DEC28` and the 445 that do not are both included; this is not a prospective cohort. The served models have scored worse than the Kalshi ask on prior real-ask slices, and a shadow that only closes the gap to the ask is calibration toward the market, not an edge. Nothing here can be a general or tradable-edge claim: no held-out OOS, no prospective leg.

## Data (read-only; no writes outside this round folder and the look ledger)

1. `research/model_continuous/quote_time_log/log/snap_*.parquet` (600 files at preflight, range 2026-12-28T18:41:10Z..2026-12-29T03:16:42Z) — Dec 28 NBA/NHL rows 62,340; eligible pregame pre-tip rows 39,292 both sides; 1,156 eligible tickers both sides.
2. `data/raw/grading/espn_{nba,nhl}_<gid>.json` — completed (`STATUS_FINAL`) finals for all 11 games:
   - NBA (4): `401910207` NOP@TOR (194 tickers), `401910208` CLE@BOS (232), `401910209` GSW@PHX (197), `401910210` MIN@DEN (183);
   - NHL (7): `401893012` VGK@MIN (47), `401893013` DET@BUF (63), `401893014` NSH@FLA (47), `401893015` EDM@WSH (64), `401893016` TB@CAR (37), `401893017` SJ@WPG (42), `401893018` LA@VAN (50).
3. `research/forward_tracker/log.jsonl` — 5,493 `26DEC28` rows / 1,109 distinct tickers; used only to label tracker vs non-tracker membership descriptively (not an exclusion).
4. `research/model_continuous/round_550/legs_dec26_qtl_residual.csv` — prior Dec 26 settled legs used **only to validate the box-score settlement mapper** (not scored here).

## Cohort construction (pre-registered; preflight counts)

From the quote-time-log snapshots with `game_date_pt == 2026-12-28` and `sport in {NBA, NHL}`:
1. Keep rows with `pregame == True`, `ask_valid == True`, `minutes_to_tip > 0`, `0 < ask < 1`, `0 < model_p < 1`, `model_p` non-missing, `side in {yes, no}`.
2. Take the **last** (latest `snapshot_ts_utc`) valid pre-tip quote row per `(ticker, side)`.
3. Exclude every ticker present in the prior scored union (forward_tracker/results.jsonl + chalk_capture settled.jsonl + prior round `legs*.csv`/`events*.csv` tickers; 81,185 tickers at preflight).
4. Keep **one canonical side per contract: `side == "yes"`**.
5. Settle each remaining YES ticker from the completed Dec 28 ESPN grading boxscore; exclude legs that cannot be uniquely mapped to a player stat (`unmatched_player`) or whose player did not play / has no stats entry (`dnp_or_empty_stats`), or have a non-numeric stat (`stat_missing`), or an exact push (`push`).

**Preflight (metadata only, before any outcome join):**
- Candidates after step 3/4: **1,156 YES tickers / 11 games / 1 PT date** (0 ticker overlap with the prior scored union):
  - **NBA 806** across 4 games — `prop_assists` 166, `prop_points` 201, `prop_rebounds` 225, `prop_threes` 214; models `nba-p0-cv-selected|v3_glm` 380, `nba-p0-cv-selected|v3_glm_empirical` 426;
  - **NHL 350** across 7 games — `prop_points` 350; model `nhl-p0-cv-selected|v3_glm` 350.
- `model_p` range 0.01–0.99; `ask` range 0.02–0.99. Bands: `p<=0.50` 823, `0.50<p<=0.80` 235, `0.80<p<=0.90` 69, `p>0.90` 29, `0.80<=p<=0.99` **98**. All lines half-integers (min 0.5, max 39.5). `minutes_to_tip` 13.3–54.86; game starts 2026-12-28T19:00:00Z..2026-12-29T03:30:00Z.
- Tracker membership (descriptive only): 711 tickers in `forward_tracker/log.jsonl` for `26DEC28`, 445 not.
- Expected settled legs: ≤ 1,156 (preflight does not inspect leg outcomes; DNP/unmatched exclusions counted in extraction).

## Settlement rules (frozen)

- **NBA** (`espn_nba_<game_id>.json`; require `header.competitions[0].status.type.completed == True`): from `boxscore.players[*].statistics[0]`, `names` aligned with each athlete `stats` list: `stat_value = PTS` for `prop_points`, `REB` for `prop_rebounds`, `AST` for `prop_assists`, and 3PT **made** (integer before `-` in the `3PT` "made-attempted" string; missing/null → 0) for `prop_threes`.
- **NHL** (`espn_nhl_<game_id>.json`; completed required): from `boxscore.players[*].statistics[*]` groups with `name in {forwards, defenses, skaters}` (skip `goalies`), `keys` aligned with athlete `stats` list: `stat_value = int(goals) + int(assists)` for `prop_points`.
- **Player join:** normalize the QTL `player` name and ESPN `athlete.displayName` by lowercasing, stripping accents, removing punctuation, dropping trailing suffixes (`jr`, `sr`, `ii`, `iii`, `iv`, `v`), and collapsing whitespace; require a **unique** match across both teams. `didNotPlay == True`, absent athlete, or empty stats → `dnp_or_empty_stats`; ambiguous/no match → `unmatched_player`.
- **Outcome:** `line = QTL line` (half-integer). `y = 1` iff `stat_value > line`; `y = 0` iff `stat_value < line`; equal → `push` (dropped).
- **Mapper validation before scoring:** apply the identical rule to round 550's Dec 26 residual settled legs (`legs_dec26_qtl_residual.csv`, NBA props + NHL `player_points` rows with `matched == 1` and non-null `y`) against the Dec 26 grading JSONs (26 files present on disk). Require exact `y` agreement (0 mismatches over all matched legs) to accept the mapper; any mismatch stops scoring and reports the discrepancy. Validation does **not** score new outcomes or change any registered look.

## Fixed contrasts and metrics (zero refit; identical to rounds 532/539/549/550/551)

Evaluate the frozen `engine/shadow_fixes.py` rules on this slice only (no refit, no parameter change):
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99% (per sport and pooled) vs live `model_p`: `fbq188_fbq202_priorfit_transfer_shadow(model_p, sport, ask)`.
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`): `fbq029_shadow_calibrate(model_p, sport, mode="joint")` (NBA Platt 0.91/−0.06; NHL Platt 0.93/−0.04).
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed; descriptive).
- **FBQ-048** date-latent copula pseudo-tickets K=5/10 (single date; descriptive only).
- **FBQ-190** NBA same-player pts+tpm main-line OO/UU pairs (descriptive if pairs exist).
- **GH-010** NCAAB (0 rows; descriptive note).
- **GH-008** and **FBQ-197**: blocked — the historical fit input `fs_nba_base.parquet` is not on disk (only broken symlinks `research/freebuff_runs/fbq667_work/fs_nba_base.parquet` and `fbq732_work/fs_nba_base.parquet`); do **not** refit on this slice.
- Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196: no covariates in forward quote-log rows).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, mean shadow, ROI and mean PnL at Kalshi ceil fee, 2,000-draw **game-cluster** bootstrap 95% CIs and two-sided normal-approx raw p (cluster = `game_id`, seed **20261302**), Holm across the 3 registered looks at α = 0.05 (undefined raw p treated as 1.0). As in rounds 550/551/589/591, a cluster bootstrap with fewer than 5 clusters (k < 5) or n < 5 returns undefined CI/p (null).

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec28_qtl_nba_nhl_yes_2026`

Capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec28_qtl_nba_nhl_yes_2026')` = **0**; planned 3 = 0 existing + 3 ≤ 3.

1. `fbq188_pooled_p080_099_dBrier_vs_model` — all sports pooled, `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live model).
2. `fbq029_nba_all_dBrier_vs_model` — all settled NBA legs, ΔBrier (FBQ-029 NBA shadow − live model).
3. `fbq029_nhl_all_dBrier_vs_model` — all settled NHL player-points legs, ΔBrier (FBQ-029 NHL shadow − live model).

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under `shadow_fixes_post_dec28_qtl_nba_nhl_yes_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **Confirmed winner** criterion (unchanged): ΔBrier < 0 AND 95% game-cluster CI upper bound < 0 AND Holm p < 0.05 AND (descriptive) both sports same sign as reported; otherwise **null**.
- **No promotion, no production change, no model edit regardless of sign.** This is a frozen-rule replication check on a new exposed slice; report stability vs rounds 532/539/549/550/551 side by side.
- `exposed_n = settled legs`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
- Off-box scoring per CoS-108: the compact settled cohort CSV and `engine/shadow_fixes.py` go to Agent37; only light extraction/merge/verification runs locally.
