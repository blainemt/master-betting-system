# Round 532 preregistration — zero-refit real-ask shadow validation of engine/shadow_fixes.py on the new Dec 25, 2026 PT forward-tracker settled slice

Written 2026-12-26 (PT), after metadata-only preflight and before opening outcome directions for this slice.

## Queue assignment

Checked in order:
- No OPEN `## CURRENT` item is scoreable with new data now: CURRENT 9 waits on the unioned historical-tier ledger; CURRENT 10 waits on an eligible live-clock capture; CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED, locked, or not scoreable this round; CURRENT 15 is BLOCKED; CURRENT 19 is DONE; P2 is DONE for paper replay and BLOCKED for production enable. P1 is locked BLOCKED and is not picked.
- Assigned checks for this date: the printed Model % reliability refresh already exists under `research/model_continuous/reliability_2026-11-29/`; the frozen live-clock paper test stays WAITING at 0 snapshots / 0 timed asks; the November 29 holdout adds **0 qualifying held-out OOS comparisons**. The round 450 CBB capture was not reopened.
- The 2026-12-26 PT HARD RULE pivots Round 532+ away from narrow NHL skater linear-logit residuals toward (1) non-linear GBDT/copula decompositions, (2) cross-sport hidden-lock / microstructure shocks, or (3) **prospective post-Dec-23 real-ask shadow validation as soon as `results.jsonl` is unblocked**. Option (3) is now newly scoreable: `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) contains **741 settled ticker rows on tip PT date 2026-12-25**; round 531 saw only 3 Dec 25 PT ticker-sides and could not score it. No prior round has scored any 2026-12-25 PT leg.
- Chosen work: run the frozen MR-60 zero-refit shadow evaluation (`scripts/score_shadow_fixes_real_ask.py`; round 521 copy `research/model_continuous/round_521/score_round521.py`) on the **genuinely new post-Dec-23 settled slice** (tip PT date **2026-12-25**). Overlap with MR-60's Dec 3–18 panel, round 510's Dec 19/21/22 panel and round 521's Dec 23 panel = **0 by date construction**; the 2026-12-25 cohort was never scored.

## Hypothesis and strongest counterargument

MR-60 (Dec 3–18 panel, n=20,665), round 510 (Dec 19/21/22 panel, n=5,239) and round 521 (Dec 23 panel, n=2,116) found that the shadow calibration fixes GH-010 (NCAAB) and FBQ-188/202 (prior-fit transfer) do not hold a stable real-ask edge: CIs span zero on the last two fresh slices, ROI is negative, the FBQ-191 veto flipped sign in round 521, FBQ-029 NBA harm replicated, and GH-008 gates few/no legs. This round asks whether the same frozen rules replicate on the next fresh settled slice (Dec 25 PT), with **zero refit** and **no new thresholds**.

The strongest counterargument is decisive for interpretation: these legs already settled on 2026-12-25 PT, **before** this preregistration was written at 2026-12-26 PT, so this is an **exposed** real-Kalshi diagnostic, not held-out OOS under the November 29 holdout rule. The slice is **one PT date**, **all NBA**, and only **5 game clusters** (Christmas Day slate), so date-cluster CIs are null (1 date) and game-cluster CIs are wide; the NCAAB slice is **0 legs**, so GH-010 is untestable here. Quotes are recorded forward-tracker `ask` values with fee proxies, not fills, and tracker floor/gap filters pre-select the legs. ROI has been negative for every fix on all prior slices, so a positive replication would still be stability of a shadow calibration/risk filter, **not a real-ask edge**.

## Frozen cohort and selection

Sources (read-only, on disk; no live DB/API, no writes outside this round folder):
- `research/forward_tracker/log.jsonl`, `research/forward_tracker/results.jsonl` (append-only; as of 2026-12-26 ~02:20 PT).
- `research/freebuff_runs/fs_nba_base.parquet` (2023-24..2025-26) only for the frozen historical GH-008 gate fit, exactly as in MR-60 / rounds 510 and 521.
- `engine/shadow_fixes.py` (unchanged since MR-60 commit `fdf0371c4`).

Selection is identical to round 521 (`score_round521.py::load_dec2026_real_asks`) with the date filter changed to **exactly 2026-12-25** (PT tip date `tip[:10]`):
1. Results: tickers with `result` in `{yes, no}`.
2. Log: skip `src` starting with `import`; skip non-tickers / non-settled tickers; `side` in `{yes, no}`; non-null `ask` and `model_p` with `0 < ask < 1`, `0 < model_p < 1`; skip rows with parseable `logged_at > tip`; keep the last pre-tip row by `logged_at` per `(ticker, side)`.
3. Outcome `y=1` if settled result equals side else 0; `date` = PT tip date `tip[:10]`.
4. **Date filter: keep only `date == 2026-12-25`.** This excludes every leg in MR-60's Dec 3–18 panel, round 510's Dec 19/21/22 panel and round 521's Dec 23 panel (overlap = 0 by construction).

**Metadata-only preflight (no outcome direction opened):** 725 eligible settled dedup pre-tip legs on this slice — all on 2026-12-25 PT, all NBA: player_rebounds 207, player_points 199, player_threes 184, player_assists 135; **5 distinct games**; tip 09:00–19:30 PT; all `src=live`. 741 settled `26DEC25` ticker rows exist in `results.jsonl`; 725 join to a valid pre-tip log snapshot. Previously scored 2026-12 real-ask panels were tip dates Dec 2–17 (chalk_capture rounds 494–509), Dec 19/21/22 (round 510), Dec 23 (round 521) and MR-60 Dec 3–18; no earlier 2026-12 cohort used Dec 25 PT.

## Fixed contrasts and metrics (identical to MR-60 / rounds 510 and 521; no refit, no new thresholds)

Re-run the frozen MR-60 evaluation on this slice only (exact copy of round 521 script with the date filter set to 2026-12-25):
- **GH-008** NBA ast/reb (and pts/tpm) Venn-Abers conformal gate fit on pre-2026-27 `fs_nba_base.parquet`; bands `p>=0.95`, `0.90<=p<0.95`, overall; unfiltered vs gated (ceil and continuous fee modes); pooled ast+reb headline.
- **GH-010** NCAAB zero-refit calibration transfer, `p>=0.80`, `p>=0.90`, all (expected 0 rows on this all-NBA slice; register null).
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99%: NCAAB, NBA, NHL, pooled.
- **FBQ-191** +5pp inverse adverse-selection veto: kept vs vetoed, pooled and by sport.
- **FBQ-029** static per-sport shadow calibration vs live `model_p`.
- **FBQ-048** date-latent copula (`K=5,10`) vs independence on `model_p>=0.90` pseudo-tickets (expected 0 rows: only 5 games on 1 date, K=10 needs >=10 games).
- **FBQ-190** NBA same-player pts+tpm main-line OO/UU empirical lift.
- **FBQ-197** Venn-Abers width q80 fallback on NBA `p>=0.80` (dispersion absent).
- Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics exactly as MR-60 / round 521: hit, mean ask, ROI (Kalshi ceil fee and continuous fee), mean PnL, Brier/log loss, game-cluster and date-cluster 2,000-draw bootstrap 95% CIs (seed 20261222).

## Pre-registered looks and decision rule

- 3 pre-registered headline comparisons on sample `shadow_fixes_post_dec25_2026`: `gh010_ncaab_p080_dBrier_vs_model`, `fbq188_pooled_p080_099_dBrier_vs_model`, `gh008_astreb_p090_095_dBrier_vs_model`. Capacity check before scoring: `check_planned_looks({'shadow_fixes_post_dec25_2026': 3})` returned existing 0, planned 3, remaining 3. After scoring, register the 3 headline comparisons under this sample ID in `research/model_continuous/LOOK_LEDGER.jsonl` (round 532). If a contrast has no rows on this slice, register with null effect/CI and n=0.
- `exposed_n = 725`, `prospective_n = 0`, `held-out OOS = 0`.
- Decision: **no promotion, no production change, no model edit regardless of sign.** This is a frozen-rule replication check on a new exposed slice; report stability vs MR-60, round 510 and round 521 side by side, and do not pool with them for inference.
- No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status line, the look ledger, and the backlog append.
