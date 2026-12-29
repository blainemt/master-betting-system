# Round 521 preregistration — zero-refit real-ask shadow validation of engine/shadow_fixes.py on the new Dec 23, 2026 PT forward-tracker settled slice

Written 2026-12-24 (PT), after metadata-only preflight and before opening outcome directions for this slice.

## Queue assignment

Checked in order:
- No OPEN `## CURRENT` item is scoreable with new data now: CURRENT 9 waits on the unioned historical-tier ledger; CURRENT 10 waits on an eligible live-clock capture; CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED, locked, or not scoreable this round; CURRENT 15 is BLOCKED; CURRENT 19 is DONE; P2 is DONE for paper replay and BLOCKED for production enable. P1 is locked BLOCKED and is not picked.
- Assigned checks for this date: the December 18 printed Model % reliability refresh already exists at `research/model_continuous/reliability_2026-11-29/2026-12-18_REFRESH.md` (round 503) and is not repeated. The frozen live-clock paper test stays WAITING at 0 snapshots / 0 timed asks. The November 29 holdout adds **0 qualifying held-out OOS comparisons**. The round 450 CBB M_all capture was not reopened or re-scored.
- Rounds 511–520 are complete; round 521 had no partial work.
- Chosen work (top of the 2026-12-22 PT HARD RULE priority queue: "**prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`** (`GH-008`, `GH-010`, `FBQ-029/048/092/128/159/188/190/191/196/197/202`)"): run the frozen MR-60 zero-refit shadow evaluation (`scripts/score_shadow_fixes_real_ask.py`; round 510 copy `research/model_continuous/round_510/score_shadow_post_dec18.py`) on the **genuinely new post-Dec-22 settled slice** (tip PT date **2026-12-23**). This obeys the same-day FORBIDDEN rule (not a re-score of Dec 2–17 or Dec 19–22; 0 overlap by construction; 1 newly settled PT date with 2,116 new legs).

## Hypothesis and strongest counterargument

MR-60 (Dec 3–18 panel, `n=20,665`) and round 510 (Dec 19/21/22 panel, `n=5,239`) found shadow calibration improvement from GH-010 NCAAB and FBQ-188/202 prior-fit transfer, but with CIs crossing zero at `p>=0.80` on the fresh slice and negative ROI vs ask after fee; GH-008 unvalidated (2/1 gated legs); FBQ-191 veto gap collapsed from +3.57 pp to +0.25 pp; FBQ-029 harm replicated. This round asks whether the same frozen rules replicate on the next fresh settled slice (Dec 23 PT), with **zero refit** and **no new thresholds**.

The strongest counterargument is decisive for interpretation: these legs already settled daily on 2026-12-23 PT, **before** this preregistration was written at 2026-12-24 PT, so this is an **exposed** real-Kalshi diagnostic, not held-out OOS under the November 29 holdout rule. The slice is **one PT date** and only **24 game clusters** (NBA 20 games, NCAAB 4 games), so date-cluster CIs are degenerate and only game-cluster CIs have limited use; the NCAAB slice (236 legs) is tiny for GH-010. Quotes are recorded forward-tracker `ask` values with fee proxies, not fills, and tracker floor/gap filters pre-select the legs. ROI was negative for every fix on both prior slices, so a positive replication would still be stability of a shadow calibration/risk filter, **not a real-ask edge**.

## Frozen cohort and selection

Sources (read-only, on disk; no live DB/API, no writes outside this round folder):
- `research/forward_tracker/log.jsonl`, `research/forward_tracker/results.jsonl` (append-only; as of 2026-12-24 ~05:20 PT).
- `research/freebuff_runs/fs_nba_base.parquet` (2023-24..2025-26) only for the frozen historical GH-008 gate fit, exactly as in MR-60 / round 510.
- `engine/shadow_fixes.py` (unchanged since MR-60 commit `fdf0371c4`).

Selection is identical to round 510 (`score_shadow_post_dec18.py::load_dec2026_real_asks`) with the date filter changed to **exactly 2026-12-23** (PT tip date `tip[:10]`):
1. Results: tickers with `result` in `{yes, no}`.
2. Log: skip `src` starting with `import`; skip non-tickers / non-settled tickers; `side` in `{yes, no}`; non-null `ask` and `model_p` with `0 < ask < 1`, `0 < model_p < 1`; skip rows with parseable `logged_at > tip`; keep the last pre-tip row by `logged_at` per `(ticker, side)`.
3. Outcome `y=1` if settled result equals side else 0; `date` = PT tip date `tip[:10]`.
4. **Date filter: keep only `date == 2026-12-23`.** This excludes every leg in MR-60's Dec 3–18 panel and round 510's Dec 19/21/22 panel (overlap = 0 by construction) and earlier rounds' 2026-12 cohorts.

**Metadata-only preflight (no outcome direction opened):** 2,116 eligible settled dedup pre-tip legs on this slice — all on 2026-12-23 PT. Sports: NBA 1,880; NCAAB 236; NHL 0; NFL 0. Sport-market: NBA player_rebounds 544, NBA player_points 490, NBA player_threes 478, NBA player_assists 368, NCAAB total 123, NCAAB spread 109, NCAAB moneyline 4. 24 distinct games (NBA 20, NCAAB 4). Overlap with MR-60 Dec 3–18 panel and round 510 Dec 19–22 cohort = **0**. Previously scored 2026-12 real-ask panels were tip dates Dec 2–17 (chalk_capture rounds 494–509) or Dec 19/21/22 (round 510); no earlier 2026-12 cohort used Dec 23 PT.

## Fixed contrasts and metrics (identical to MR-60 / round 510; no refit, no new thresholds)

Re-run the frozen MR-60 evaluation on this slice only (exact copy of round 510 script with the date filter set to 2026-12-23):
- **GH-008** NBA ast/reb (and pts/tpm) Venn-Abers conformal gate fit on pre-2026-27 `fs_nba_base.parquet`; bands `p>=0.95`, `0.90<=p<0.95`, overall; unfiltered vs gated (ceil and continuous fee modes); pooled ast+reb headline.
- **GH-010** NCAAB zero-refit calibration transfer, `p>=0.80`, `p>=0.90`, all.
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99%: NCAAB, NBA, NHL, pooled.
- **FBQ-191** +5pp inverse adverse-selection veto: kept vs vetoed, pooled and by sport.
- **FBQ-029** static per-sport shadow calibration vs live `model_p`.
- **FBQ-048** date-latent copula (`K=5,10`) vs independence on `model_p>=0.90` pseudo-tickets.
- **FBQ-190** NBA same-player pts+tpm main-line OO/UU empirical lift.
- **FBQ-197** Venn-Abers width q80 fallback on NBA `p>=0.80` (dispersion absent).
- Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics exactly as MR-60 / round 510: hit, mean ask, ROI (Kalshi ceil fee and continuous fee), mean PnL, Brier/log loss of model and shadow p, dBrier/dLL vs model; 2,000-draw game- and date-cluster percentile bootstrap CIs (seed 20261222). Fee helpers from `engine/shadow_fixes.py`.

## Look registration and decision rules

- New sample ID: `shadow_fixes_post_dec23_2026`; `exposed_n = 2,116`, `prospective_n = 0`, `held-out OOS = 0`. Capacity check before scoring: `check_planned_looks({'shadow_fixes_post_dec23_2026': 3})` returned existing 0, planned 3, remaining 3. After scoring, register the 3 headline comparisons under this sample ID in `research/model_continuous/LOOK_LEDGER.jsonl` (same 3 variants as round 510: `gh010_ncaab_p080_dBrier_vs_model`, `fbq188_pooled_p080_099_dBrier_vs_model`, `gh008_astreb_p090_095_dBrier_vs_model`), round 521. If a contrast has no rows on this slice, register with null effect/CI and n=0.
- Decision: **no promotion, no production change, no model edit regardless of sign.** This is a frozen-rule replication check on a new exposed slice; report stability vs MR-60 and round 510 side by side, and do not pool with them for inference.
- No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status line, the look ledger, and the backlog append.
