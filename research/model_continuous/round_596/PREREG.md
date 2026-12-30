# Round 596 preregistration — zero-refit real-ask shadow validation on the fresh never-scored 2026-12-28 PT NCAAB residual slice (round-589 previously-unsettled games + official forward-tracker results)

**Written:** 2026-12-29 ~11:50 PT (2026-12-29 ~19:50 UTC), after the metadata-only preflight (`preflight_596.py` / `preflight_596.json`) and before any model-vs-outcome arithmetic for this cohort.
**Sample id:** `shadow_fixes_post_dec28_tracker_qtl_ncaab_residual_nonchalk_yes_2026` (3 looks, closed)

## Queue assignment

Checked in order before choosing work:
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–595; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated. No OPEN Scout hypothesis was scoreable on already-settled real-Kalshi per-leg data this round.
- **Priority queue (a)/(3) & round 592/593 next-step:** prospective post-Dec-18 real-ask shadow validation of frozen `engine/shadow_fixes.py`, and the explicit lead "when `forward_tracker/results.jsonl` updates past `26DEC27`, compare official Dec 28 settlement with the ESPN/chalk-derived `y` and score only genuinely new tickers". On 2026-12-29 10:10 PT `research/forward_tracker/results.jsonl` gained **1,109 `26DEC28` rows** (1,092 finalized, 17 void scalar). At ~11:40 PT the newest quote-time-log snapshots (`snap_20261229T*`) contain only unplayed 2026-12-29 PT rows (`data/cbb/scoreboard_20261229.json`: 77 events, **0 completed**); Dec 29 PT games start later today. No other newly settled date exists.
- **Fresh never-scored slice (preflight):**
  - **Source A — round 589 previously-unsettled QTL legs:** round 589 excluded **32** canonical-YES NCAAB quote-time-log candidates with `no_completed_scoreboard_event` (y null in `round_589/legs_dec28_qtl_ncaab_residual.csv`; 3 games: Incarnate Word@Arizona 401909749, Washington State@LSU 401921814, Cornell@Washington 401924726). All 3 games are now `STATUS_FINAL` in `data/cbb/scoreboard_20261228.json` (mtime 08:49 PT Dec 29; 35 of 36 events completed). 22 of the 32 are in `chalk_capture/data/settled.jsonl` (mtime 07:26 PT Dec 29) → **10 non-chalk QTL legs**.
  - **Source B — official forward-tracker residual:** 1,109 `26DEC28` results tickers minus tickers already scored (non-null y) in any prior `model_continuous` leg/event CSV = **91 residual tickers**; pre-tip legs from `forward_tracker/log.jsonl` (5,493 `26DEC28` rows, last row per ticker,side) = 91 legs; **74 finalized** (73 NCAAB + 1 NHL `KXNHLPTS-26DEC28LAVAN-VANEPETTERSSON25-1`) + 17 void scalar. Excluding 57 finalized tickers in `chalk_capture` settled leaves **17 non-chalk NCAAB legs** (2 games: UL Monroe@Oklahoma 401906814, West Florida@Tarleton State 401922258). The 1 NHL finalized leg is excluded from this NCAAB sample (disclosed).
  - 0 overlap between Source A and Source B residual tickers.
  - **Combined cohort:** **27 finalized binary legs / 5 games / 1 date (2026-12-28 PT)**: moneyline 1, spread 6, total 20; side yes 23, no 4; ask 0.01–0.85; model_p 0.01–0.9476; bands `p<=0.50` 4, `0.50<p<=0.80` 12, `0.80<p<=0.90` 8, `p>0.90` 3, `0.80<=p<=0.99` **11**; model `cbb_track_travel_v1_2026-11-30` (QTL legs `ncaab_shadow:cbb_track_travel_v1_2026-11-30`; tracker legs `cbb_track_travel_v1_2026-11-30@b7605f8c`).
  - **Union check:** 0 of the 27 tickers in any prior scored leg/event CSV (non-null y), 0 in `forward_tracker/results.jsonl` (except none), 0 in `chalk_capture/data/settled.jsonl`. The 10 Source-A tickers appear in the round-589 legs CSV only with **y null** (`exclude_reason = no_completed_scoreboard_event`; they were never scored).
  - **78 further unscored-but-chalk-settled finalized Dec-28 NCAAB legs were excluded by the same union rule as round 593** (22 Source-A + 56 Source-B NCAAB? see preflight: `qtl_in_chalk_settled` 22, `ft_finalized_in_chalk_settled` 57 incl 1 NHL → 56 NCAAB; note the 56 + 1? conservative union rule excludes chalk-settled tickers; disclosed as residual selection).
- `research/model_continuous/round_596/` had no earlier PREREG / REPORT / script work (only the harness PROMPT.md and counters).

## Hypothesis and strongest counterargument

The served NCAAB shadow model `cbb_track_travel_v1_2026-11-30` was worse than the Kalshi ask on the three Dec 28 NCAAB real-ask slices scored in rounds 589/591 (shadow `gh010` narrowed the gap but only tied/beat the model; signed ΔBrier vs model was negative in all 3 slices, 0 confirmed winners). This round asks whether the frozen zero-refit `engine/shadow_fixes.py` rules (GH-010 NCAAB, FBQ-029 NCAAB, FBQ-188/202 pooled 80–99%) transfer to the **previously-unsettled 3 games** and the **official forward-tracker Dec 28 results**, and whether the official settlement agrees with the earlier ESPN-derived `y`.

**Lead counterargument (pre-registered):** this is a **chalk-complement residual** slice (91 of 105? — of the 106 finalized unscored NCAAB legs, only 27 are outside `chalk_capture` settled, so all legs with chalk-captured 0.88–0.995 asks are removed by the union rule), **one PT date**, **5 game clusters** (exactly the minimum k=5 for defined cluster CIs → wide/discrete bootstrap intervals), **20 of 27 legs are totals** (deep alternate over lines with `model_p` 0.71–0.95), 4 are spread NO legs on two small-school games; the 10 QTL legs are round-589 leftovers from 3 major games that were unfinished at 18:52 PT. All outcomes settled before PREREG and the final scores were already printed in metadata checks. Every score is an **exposed diagnostic**, not a held-out OOS or prospective score; no clean fresh settled real-Kalshi slice from Dec 29 exists yet. `model_p` covers 0.01–0.9476 (one QTL moneyline leg at 0.01 and one at 0.01 ask), and the FBQ-188 band has only n=11.

## Cohort rule (frozen)

- **Source A (QTL, 10 legs):** the 32 rows with `y` null in `round_589/legs_dec28_qtl_ncaab_residual.csv` (`exclude_reason == no_completed_scoreboard_event`), canonical YES side, excluding the 22 tickers present in `chalk_capture/data/settled.jsonl` → 10 legs / 3 games (Incarnate Word@Arizona 3, Cornell@Washington 4, Washington State@LSU 3). Quotes/model_p from that file (round-589 frozen last pre-tip row per ticker,side).
- **Source B (forward tracker, 17 legs):** tickers in `forward_tracker/results.jsonl` with `-26DEC28` that are not in any prior scored leg/event CSV (non-null y) = 91 tickers; legs = last `forward_tracker/log.jsonl` row per `(ticker, side)` with `-26DEC28`; keep `status == finalized` (74: 73 NCAAB + 1 NHL), exclude the 1 NHL ticker and the 17 void scalar; exclude tickers present in `chalk_capture/data/settled.jsonl` (57) → 17 NCAAB legs / 2 games (UL Monroe@Oklahoma 9, West Florida@Tarleton State 8).
- **Union:** exclude any ticker in `chalk_capture/data/settled.jsonl`, any prior scored leg/event CSV with non-null `y`, or (for Source A) any `forward_tracker/results.jsonl` ticker; overlap 0.

## Settlement rules (frozen)

- **Source A:** settle from completed events in `data/cbb/scoreboard_20261228.json` with the frozen round-589 NCAAB mapper (`settle_ncaab`: ticker suffix code/threshold, round-555 alias table + Kalshi title name resolution, line = QTL `line`): moneyline `y = 1` iff team score > opponent; spread `y = 1` iff team margin > line (equal → push); total `y = 1` iff total > line (equal → push); `side` is always `yes` here.
- **Source B:** official settlement from `forward_tracker/results.jsonl` `26DEC28` rows: `result` is the canonical YES outcome (`yes`/`no`); `y = 1` iff `result` equals the logged leg `side` (`yes`/`no`); `status == finalized` only; void scalar excluded.
- **Mapper validations before scoring (must be 0 mismatches):**
  1. QTL mapper on the 182 settled legs of `round_589/legs_dec28_qtl_ncaab_residual.csv` (`y` non-null) and the 309 settled legs of `round_591/legs_dec28_qtl_ncaab_tracker.csv` against `scoreboard_20261228.json`.
  2. Official results vs prior ESPN/chalk-derived `y`: round 591 309 legs and round 592 1,154 NBA/NHL legs against `forward_tracker/results.jsonl` `26DEC28`.
- Any mismatch stops scoring and is reported; validation does **not** change any registered look.

## Fixed contrasts and metrics (zero refit; identical to rounds 532/539/549/550/551/576/589/591)

Evaluate the frozen `engine/shadow_fixes.py` rules on this slice only (no refit, no parameter change):
- **GH-010** NCAAB shadow: `gh010_ncaab_shadow(model_p, ...)` (frozen rule from `engine/shadow_fixes.py`; same call as rounds 589/591).
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`): `fbq029_shadow_calibrate(model_p, sport="ncaab", mode="joint")`.
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99%: `fbq188_fbq202_priorfit_transfer_shadow(model_p, sport="ncaab", ask=ask)`.
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed; descriptive).
- **FBQ-048** date-latent copula pseudo-tickets K=5/10 (single date; descriptive only).
- **FBQ-190** NBA same-player pairs — 0 NBA pairs (descriptive); **GH-008** and **FBQ-197** blocked (historical fit input `fs_nba_base.parquet` absent on disk; do not refit on this slice). Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, mean shadow, ROI and mean PnL at Kalshi ceil fee and continuous fee, 2,000-draw **game-cluster** bootstrap 95% CIs and two-sided normal-approx raw p (cluster = `game_id`, seed **20261306**), Holm across the 3 registered looks at α = 0.05 (undefined raw p treated as 1.0). A cluster bootstrap with fewer than 5 clusters (k < 5) or n < 5 returns undefined CI/p (null).

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec28_tracker_qtl_ncaab_residual_nonchalk_yes_2026`

Capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec28_tracker_qtl_ncaab_residual_nonchalk_yes_2026')` = **0**; planned 3 = 0 existing + 3 ≤ 3.

1. `gh010_ncaab_all_dBrier_vs_model` — all 27 settled legs, ΔBrier (GH-010 NCAAB shadow − live `model_p`).
2. `fbq029_ncaab_all_dBrier_vs_model` — all 27 settled legs, ΔBrier (FBQ-029 NCAAB shadow − live `model_p`).
3. `fbq188_pooled_p080_099_dBrier_vs_model` — legs with `0.80 <= model_p <= 0.99` (n=11), ΔBrier (FBQ-188/202 shadow − live `model_p`).

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under the sample id in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **Confirmed winner** criterion (unchanged): ΔBrier < 0 AND 95% game-cluster CI upper bound < 0 AND Holm p < 0.05 AND (descriptive) both sources same sign as reported; otherwise **null**.
- **Promotion:** none. Paper only; no production change, no bets, no orders, no RFQs.
- **Descriptive (not registered):** model-vs-ask Brier/LL/ROI on this slice, by source/market, hit vs mean ask, FBQ-191 kept vs vetoed, FBQ-048 pseudo-tickets, official-vs-ESPN settlement agreement counts.
