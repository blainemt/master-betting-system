# Round 603 preregistration — zero-refit real-ask shadow validation on the fresh never-scored 2026-12-29 PT NCAAB quote-time-log slice

**Written:** 2026-12-29 ~22:15 PT (2026-12-30 ~06:15 UTC), after the metadata-only preflight (`preflight_603.py` / `preflight_603.json`) and before any model-vs-outcome arithmetic for this cohort.
**Sample id:** `shadow_fixes_post_dec29_qtl_ncaab_yes_2026` (3 looks, closed)

## Queue assignment

Checked in order before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–602; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated. No OPEN Scout hypothesis was scoreable on already-settled real-Kalshi per-leg data ahead of the fresh Dec 29 slice.
- **Priority queue (a)/(3):** prospective post-Dec-18 real-ask shadow validation of the frozen `engine/shadow_fixes.py`, and the explicit lead from rounds 596–602: "wait for settled Dec 29+ real-Kalshi QTL/tracker slices and score only genuinely new tickers; do not call exposed diagnostics out of sample".
- **Fresh never-scored settled slice (preflight):** `research/model_continuous/quote_time_log/log/snap_*.parquet` (628 snapshots scanned) holds **98,631** eligible pregame pre-tip NCAAB 2026-12-29 PT rows (both sides) → **1,831** eligible tickers → **1,803** eligible canonical-YES tickers. None are in the 83,700-ticker scored/settled exclusion union (19 prior leg/event files + `forward_tracker/results.jsonl` + `chalk_capture/data/settled.jsonl`); `26DEC29` counts: `forward_tracker/results.jsonl` 0 rows, `chalk_capture` settled 0 tickers; `forward_tracker/log.jsonl` has 19,507 `26DEC29` rows / 2,749 distinct tickers (prospective, unscored).
  - **Tracker slice:** 1,120 canonical-YES tickers (1,074 in completed scoreboard events across 50 games; 46 on the 2 uncompleted events).
  - **Residual slice (not in tracker log):** 683 canonical-YES tickers (633 in completed scoreboard events across 53 games; 50 on uncompleted events).
  - `data/cbb/scoreboard_20261229.json` (mtime 21:38 PT Dec 29): **77 events, 75 completed**.
  - All served `model_source = ncaab_shadow:cbb_track_travel_v1_2026-11-30`; asks 0.01–0.99; `model_p` 0.01–0.99; bands: `p<=0.50` 878, `0.50<p<=0.80` 439, `0.80<p<=0.90` 177, `p>0.90` 309, `0.80<=p<=0.99` 486 (combined slices).
  - `research/model_continuous/round_603/` had no earlier PREREG / REPORT / script work (only the harness PROMPT.md and counters); nothing was left to finish.

## Hypothesis and strongest counterargument

The served NCAAB shadow model `cbb_track_travel_v1_2026-11-30` was worse than the Kalshi ask on the Dec 28 NCAAB real-ask slices scored in rounds 589/591/596; the frozen GH-010 rule narrowed the gap but did not beat the ask (Holm p 0.0511 in round 555, 0.6655 in round 589, 1.000 in round 591, 0.759 in round 596: 0 confirmed winners). This round asks whether the frozen zero-refit `engine/shadow_fixes.py` rules (GH-010 NCAAB, FBQ-029 NCAAB, FBQ-188/202 pooled 80–99%) transfer to the **fresh, never-scored settled 2026-12-29 PT NCAAB quote-time-log slice** (tracker + residual combined; 0 ticker overlap with any prior score).

**Lead counterargument (pre-registered):** every outcome is from 2026-12-29 PT and **settled before PREREG**; the completion-status check in the metadata inventory printed scores for 4 sample events but no model-vs-outcome arithmetic ran before registration. This is an **exposed diagnostic**, not a held-out OOS or prospective score. One PT date with ~70 game clusters; tickers are alt-line heavy (spread 1.5–71.5, total 100.5–194.5); the served comparator model is known weak (worse than ask on Dec 28); a positive GH-010 result would mostly mean calibration toward the market, not an edge; and the frozen rules have already been scored four times on Dec 18–28 NCAAB without a confirmed winner.

## Cohort rule (frozen)

- **Universe:** canonical-YES quote-time-log rows for `game_date_pt == 2026-12-29`, `sport == NCAAB`, `pregame == True`, `ask_valid == True`, `minutes_to_tip > 0`, `0 < ask < 1`, `0 < model_p < 1`, `side == yes`; last row by `snapshot_ts_utc` per `(ticker, side)`.
- **Exclusions:** ticker in the 83,700-ticker union of `forward_tracker/results.jsonl`, `chalk_capture/data/settled.jsonl`, and all prior-round `legs*.csv`/`events*.csv` (19 files); 0 overlap.
- **Settlement:** from completed events in `data/cbb/scoreboard_20261229.json` only (`status.type.completed == True`), with the frozen round-589/591/596 NCAAB mapper (`settle_ncaab`: ticker suffix code/threshold, round-555 alias table + Kalshi title name resolution, line = QTL `line`): moneyline `y = 1` iff team score > opponent; spread `y = 1` iff team margin > line (equal → push); total `y = 1` iff total > line (equal → push); `side` is always `yes` here.
- **Mapper validations before scoring (must be 0 mismatches on covered legs):** re-settle the previously settled NCAAB legs from rounds 555 (Dec 18–23), 544 (Dec 18–23), 589 (Dec 28), 591 (Dec 28) and 596 (Dec 28) against the matching `scoreboard_*.json` files. Any mismatch stops scoring and is reported; validation does not change any registered look.

## Fixed contrasts and metrics (zero refit; identical to rounds 532/539/549/550/551/576/589/591/596)

Evaluate the frozen `engine/shadow_fixes.py` rules on this slice only (no refit, no parameter change):
- **GH-010** NCAAB shadow: `gh010_ncaab_zero_refit_shadow(model_p, market=mk, ask=ask)`.
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`): `fbq029_shadow_calibrate(model_p, sport="ncaab", mode="joint")`.
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99%: `fbq188_fbq202_priorfit_transfer_shadow(model_p, sport="ncaab", ask=ask)`.
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed; descriptive).
- **FBQ-048** date-latent copula pseudo-tickets K=5/10 (single date; descriptive only).
- **FBQ-190** NBA same-player pairs — 0 NBA pairs (descriptive); **GH-008** and **FBQ-197** blocked (0 NBA rows; do not refit on this slice). Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, mean shadow, ROI and mean PnL at Kalshi ceil fee and continuous fee, 2,000-draw **game-cluster** bootstrap 95% CIs and two-sided normal-approx raw p (cluster = `game_id`, seed **20261307**), Holm across the 3 registered looks at α = 0.05 (undefined raw p treated as 1.0). A cluster bootstrap with fewer than 5 clusters (k < 5) or n < 5 returns undefined CI/p (null).

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec29_qtl_ncaab_yes_2026`

Capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec29_qtl_ncaab_yes_2026')` = **0**; planned 3 = 0 existing + 3 ≤ 3.

1. `gh010_ncaab_all_dBrier_vs_model` — all settled legs, ΔBrier (GH-010 NCAAB shadow − live `model_p`).
2. `fbq029_ncaab_all_dBrier_vs_model` — all settled legs, ΔBrier (FBQ-029 NCAAB shadow − live `model_p`).
3. `fbq188_pooled_p080_099_dBrier_vs_model` — legs with `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live `model_p`).

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under the sample id in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **Confirmed winner** criterion (unchanged): ΔBrier < 0 AND 95% game-cluster CI upper bound < 0 AND Holm p < 0.05 AND (descriptive) both tracker and residual sources same sign as reported; otherwise **null**.
- **Promotion:** none. Paper only; no production change, no bets, no orders, no RFQs.
- **Descriptive (not registered):** model-vs-ask Brier/LL/ROI on this slice, by tracker/residual source and by market, hit vs mean ask, FBQ-191 kept vs vetoed, FBQ-048 pseudo-tickets.
