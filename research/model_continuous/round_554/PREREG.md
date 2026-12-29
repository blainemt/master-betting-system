# Round 554 preregistration — fresh never-scored settled quote-log residual cohort (Dec 18, 21, 22, 2026 PT NBA player props, box-score settled), zero-refit `engine/shadow_fixes.py` looks plus the round-552 frozen NBA over-bias logit shift on real Kalshi served `model_p`

**Written:** 2026-12-27 ~05:45 PT (after metadata-only `preflight.json`) and **before** opening or aggregating any outcome metric for this cohort.

## Queue assignment

Checked before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–553).
- **CURRENT 10** stays **OPEN / WAITING** — no newly established eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`).
- **P1** is locked **BLOCKED** and is **not** picked. **P2–P5** are DONE, BLOCKED or time-gated. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **No newly settled Dec 27+ PT slice exists on disk:** at 05:20 PT Dec 27, `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) still ends `26DEC25`; `chalk_capture/data/settled.jsonl` (mtime 2026-12-26 06:20 PT) ends `26DEC25`; Dec 26 PT quote-log slice is fully scored (round 549 forward-tracker 1,281 tickers; round 550 residual 887 tickers; round 551 documents the remaining 742 have null `model_p`); Dec 27 PT games are unplayed (only 412–413 NFL tickers quoted).
- **Fresh never-scored settled residual slice found (queue order step 5 / HARD RULE 2026-12-26 PT option (3) & round-552 lead):** scanning `research/model_continuous/quote_time_log/log/snap_*.parquet` (544 files) for `game_date_pt` in {2026-12-18, 2026-12-21, 2026-12-22}, valid pre-tip quotes with served `model_p`, and excluding every ticker in `forward_tracker/log.jsonl`, `forward_tracker/results.jsonl`, `chalk_capture/data/settled.jsonl` and all prior round leg/event files (`round_534/events_testA.csv`, `round_534/legs_testB.csv`, `round_539/legs.csv`, `round_540/legs_dec24.csv`, `round_544/legs_residual.csv`, `round_545/legs_onepoint.csv`, `round_549/legs_dec26.csv`, `round_550/legs_dec26_qtl_residual.csv`, `round_551/legs_dec25_qtl_espn_residual.csv`, union 71,464 tickers) leaves **1,379 canonical-YES candidate tickers / 25 games** on those three dates:
  - **2026-12-18 PT NBA props: 712 tickers** (assists 172, points 170, rebounds 179, threes 191);
  - **2026-12-21 PT NBA props: 458 tickers** (assists 97, points 110, rebounds 133, threes 118);
  - **2026-12-22 PT NBA props: 209 tickers** (assists 49, points 46, rebounds 46, threes 68).
- **Zero overlap** with the scored union by construction (`overlap_with_scored_union = 0`).
- Served model sources: `nba-p0-cv-selected|v3_glm` 695, `nba-p0-cv-selected|v3_glm_empirical` 684. Ask 0.02–0.99; `model_p` 0.0100–0.982807; `minutes_to_tip` 17.04 / 25.24 / 114.15 (min/median/max). Bands: `0.80 <= model_p <= 0.99` n=10; `model_p > 0.90` n=9.
- **Settlement source (metadata-only check):** 22 of the 25 NBA games have completed finals in `data/raw/nba_v2/box/<game_id>.json` (`header.competitions[0].status.type.completed == true`); the remaining 3 games on 2026-12-22 PT (`401910169`, `401910170`, `401910171`) have no `nba_v2/box` file but have `data/raw/nba_box/<game_id>.json` final player box scores (schema checked; game dates 2026-12-23 UTC). Settlement rule (binary stat > `line`, same as rounds 544/550/551/553) will be **validated against already-settled tickers** from round 544 (Dec 18/21/22/23 NBA) and round 553 (Dec 23 NBA) before any cohort score is trusted; any mismatch is disclosed and blocks trusting the affected leg type.
- **OPEN Scout leads still not scoreable:** #225 lacks an authenticated prequote bookmaker main-spread source; #397 needs ≥120 post-Dec-23 prev-OT team-games; #398 needs ≥60 post-Dec-24 NFL or ≥100 NHL games; #399 needs ≥400 post-Dec-25 NBA games; #400 NCAAB KenPom experience holdout starts Dec 27 (0 settled); rounds 541–548 copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk. The new `alt_dist-v1` NFL serve was already scored on Dec 26 residual legs by round 550 (descriptive).
- `research/model_continuous/round_554/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Disclosure: outcomes visible before this preregistration

Metadata-only preflight checked file existence, `completed` flags of box headers, ticker counts, quote prices, `model_p`, band counts and overlap. **No stat value, score, final result or outcome arithmetic was computed or aggregated** before this PREREG was written. During the metadata survey of the 3 fallback box files (`data/raw/nba_box/401910169..171.json`), one sample athlete stat row per file was printed to confirm the JSON schema (not matched to any ticker or aggregated). All 25 games were already settled before this round, so every number below is an **exposed real-Kalshi diagnostic** (`prospective_n = 0`, `held-out OOS = 0`), not out-of-sample evidence and not a tradable-edge test.

## Cohort definition (fixed)

- One canonical row per contract: `side == "yes"`, `pregame == True`, `ask_valid == True`, `minutes_to_tip > 0`, `ask` and `model_p` strictly in (0,1); last pre-tip snapshot per `(ticker, side)`.
- Only `sport == "nba"`, `market_type` in {prop_assists, prop_points, prop_rebounds, prop_threes} on `game_date_pt` in {2026-12-18, 2026-12-21, 2026-12-22}; NCAAB/NHL/NFL rows on these dates are not part of this cohort.
- Excluded before scoring: tickers in any prior scored set listed above (by construction none among the 1,379 candidates; 0 overlap).
- Excluded after settlement attempt: any leg whose game box is missing, player unmatched, DNP/ambiguous/empty-stat; these are reported with reasons, not scored.
- `market` names canonicalized: `prop_points -> player_points`, `prop_rebounds -> player_rebounds`, `prop_assists -> player_assists`, `prop_threes -> player_threes`.
- Settlement: YES iff player stat > ticker `line` (strict), from completed box score (`nba_v2/box` preferred, `nba_box` fallback for the 3 Dec 22 PT games). Rule validated against round 544 and round 553 already-settled NBA tickers; validation result reported.

## Fixed contrasts and metrics (zero refit; identical to rounds 532/539/549/550/551/553 plus the round-552 shift)

Evaluate the frozen `engine/shadow_fixes.py` rules on this slice only:
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99% (pooled; NBA descriptive) vs live `model_p`.
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`) vs live `model_p`, NBA.
- **Round-552 frozen NBA over-bias shift** (registered): `p_shift = sigmoid(logit(model_p) + δ)` with **δ = −0.0750** fixed from round 552, applied to served NBA `model_p`; compare Brier/log-loss and Brier vs ask.
- **GH-008** NBA ast/reb (and pts/tpm) Venn-Abers conformal gate fitted only on `fs_nba_base.parquet` 2023-24..2025-26; bands `p>=0.95`, `0.90<=p<0.95`, overall; unfiltered vs gated.
- **GH-010** NCAAB zero-refit transfer (expected 0 rows; descriptive only).
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed, pooled and NBA).
- **FBQ-048** date-latent copula pseudo-tickets (K=5/10; descriptive only).
- **FBQ-190** NBA same-player pts+tpm main-line OO/UU empirical lift (descriptive only).
- **FBQ-197** Venn-Abers width q80 fallback on NBA `p>=0.80` (descriptive only).
- **NFL game-line** table not applicable (0 NFL rows).
- Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow/shift − live `model_p`; positive = shadow/shift worse), hit, mean ask, mean model, ROI and mean PnL at Kalshi ceil fee, 2,000-draw **game-cluster** bootstrap 95% CIs (seed 20261222), raw normal-approx two-sided p as in round 532, Holm across the 3 registered looks.

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_and_obshift_post_dec18_qtl_box_residual_yes_2026`

Capacity checked before scoring: `look_ledger.look_count('shadow_and_obshift_post_dec18_qtl_box_residual_yes_2026')` = **0**; `check_planned_looks({...: 3})` = existing 0 / planned 3 / remaining 3.

1. `fbq188_pooled_p080_099_dBrier_vs_model` — pooled (NBA only here), `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live model); expected n ≤ 10.
2. `fbq029_nba_all_dBrier_vs_model` — all settled NBA legs, ΔBrier (FBQ-029 NBA shadow − live model); expected n ≈ 1,300–1,379.
3. `round552_nba_delta075_dBrier_vs_model` — all settled NBA legs, ΔBrier of frozen shift (`p_shift` with δ = −0.0750) minus live model; negative = shift better; expected n ≈ 1,300–1,379.

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under the sample ID in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **No promotion, no production change, no model edit regardless of sign.** This is a frozen-rule / frozen-shift replication check on a new exposed residual slice; report stability vs rounds 532/539/549/550/551/553 and round 552 side by side.
- `exposed_n = settled legs`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`, `promotions = 0`.
