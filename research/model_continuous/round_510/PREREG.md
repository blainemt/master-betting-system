# Round 510 preregistration — zero-refit real-ask shadow validation of engine/shadow_fixes.py on the post-Dec-18, 2026 PT forward-tracker settled slice

Written 2026-12-22, after metadata-only preflight and before opening outcome directions for this slice.

## Queue assignment

Checked in order:
- No OPEN `## CURRENT` item is scoreable with new data now: CURRENT 9 waits on the unioned historical-tier ledger; CURRENT 10 waits on an eligible live-clock capture (frozen audit at 0 eligible snapshots in 0 games and 0 timed asks; source scan not repeated); CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED, locked, or not scoreable this round; CURRENT 15 is BLOCKED; CURRENT 19 is DONE; P2 is DONE for paper replay and BLOCKED for production enable. P1 is locked BLOCKED and is not picked.
- Assigned checks for this date: the December 18 printed Model % reliability refresh already exists at `research/model_continuous/reliability_2026-11-29/2026-12-18_REFRESH.md` (round 503) and is not repeated. The frozen live-clock paper test stays WAITING at 0 snapshots / 0 timed asks. The November 29 holdout adds **0 qualifying held-out OOS comparisons**. The round 450 CBB M_all capture was not reopened or re-scored.
- Rounds 502–509 are complete; round 510 had no partial work.
- Chosen work (top of the 2026-12-22 PT HARD RULE priority queue: "Full-season multi-season walk-forward tests (PRIMARY per Dec 16 standing order) and **prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`** (`GH-008`, `GH-010`, `FBQ-029/048/092/128/159/188/190/191/196/197/202`)"; and it obeys the same-day FORBIDDEN rule against re-scoring Dec 2–17 slices with >20% overlap or zero newly settled dates): re-score the frozen MR-60 zero-refit shadow evaluation (`scripts/score_shadow_fixes_real_ask.py`, Dec 22 2026 ~9:05 PM PT, panel Dec 3–18, `n=20,665`) on the **genuinely new post-Dec-18 settled slice** (tip PT date >= 2026-12-19).

## Hypothesis and strongest counterargument

MR-60 evaluated the queued deployable shadow fixes on Dec 3–18, 2026 forward-tracker legs with zero refit on Dec 2026 and found: GH-010 NCAAB prior-fit transfer a shadow calibration win (no edge; `p>=0.80` dBrier −0.0032), FBQ-188/202 prior-fit transfer a shadow calibration win (no edge), FBQ-191 +5pp adverse-selection veto a NCAAB-driven risk-filter win (+3.57 pp on ROI −2.10% vs −5.67%, still negative), GH-008 not validated (n=0 at 95%+, underpowered 90–95%), static FBQ-029 harmful, FBQ-048 copula requiring calibrated marginals, FBQ-190 descriptive only, FBQ-197 flat, and FBQ-092/106/107/112/128/134/159/196 blocked on missing covariates. This round asks whether the same frozen rules replicate on legs that settled after MR-60's Dec 18 cutoff (Dec 19, 21, 22 PT), with **zero refit** and **no new thresholds**.

The strongest counterargument is that these legs already settled before this preregistration, so this is an **exposed** real-Kalshi diagnostic, not held-out OOS under the November 29 holdout definition, and the rules were tuned/frozen by past work on earlier 2026-12 data. The slice is small (5,239 legs; only 96 NHL, 1,529 NBA, 3,614 NCAAB; 3 PT dates) and has no NFL rows. All quotes are recorded forward-tracker asks (`ask`) with recorded fee proxies, not verified fills; the legs are pre-selected by the tracker's floor/gap filters. Only 3 date clusters, so date-cluster intervals are near-useless and game-cluster intervals are the usable uncertainty. A positive replication is a shadow-calibration/risk-filter result, **not** a real-ask edge; ROI here is negative for the fixes even in MR-60.

## Frozen cohort and selection

Sources (read-only, on disk; no live DB/API, no writes outside this round folder):
- `research/forward_tracker/log.jsonl`, `research/forward_tracker/results.jsonl` (append-only; fetched through 2026-12-22 21:15 PT).
- `research/freebuff_runs/fs_nba_base.parquet` (2023-24..2025-26) only for the frozen historical GH-008 gate fit, exactly as in MR-60.
- `engine/shadow_fixes.py` (unchanged).

Selection is identical to `scripts/score_shadow_fixes_real_ask.py::load_dec2026_real_asks` with one added date filter:
1. Results: tickers with `result` in `{yes, no}`.
2. Log: skip `src` starting with `import`; skip non-tickers / non-settled tickers; `side` in `{yes, no}`; non-null `ask` and `model_p` with `0 < ask < 1`, `0 < model_p < 1`; skip rows with parseable `logged_at > tip`; keep the last pre-tip row by `logged_at` per `(ticker, side)`.
3. Outcome `y=1` if settled result equals side else 0; `date` = PT tip date `tip[:10]`.
4. **Post-Dec-18 filter: keep `date >= 2026-12-19`.** This excludes every leg in MR-60's Dec 3–18 panel (overlap = 0 by construction) and every earlier round's 2026-12 cohort.

**Metadata-only preflight (no outcome direction opened):** 5,239 eligible settled dedup pre-tip legs on this slice — Dec 19, 2026 PT: 1,244; Dec 21: 2,079; Dec 22: 1,916. Sports: NCAAB 3,614; NBA 1,529; NHL 96. Sport-market: NCAAB total 1,839, NCAAB spread 1,680, NBA rebounds 432, NBA points 410, NBA threes 405, NBA assists 282, NHL player points 96, NCAAB moneyline 95. 5,237 distinct tickers. Overlap with MR-60 Dec 3–18 panel (20,665 legs) = **0**. Bad lines skipped: 1 results line, 3 log lines.

## Fixed contrasts and metrics (identical to MR-60; no refit, no new thresholds)

Re-run the frozen MR-60 evaluation on this slice only:
- **GH-008** NBA ast/reb (and pts/tpm) Venn-Abers conformal gate fit on pre-2026-27 `fs_nba_base.parquet`; bands `p>=0.95`, `0.90<=p<0.95`, overall; unfiltered vs gated (ceil and continuous fee modes); pooled ast+reb headline. Primary registered band is `p>=0.95` (n expected 0) and `0.90-0.95`.
- **GH-010** NCAAB zero-refit calibration transfer, `p>=0.80`, `p>=0.90`, all.
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99%: NCAAB, NBA, NHL, pooled.
- **FBQ-191** +5pp inverse adverse-selection veto: kept vs vetoed, pooled and by sport.
- **FBQ-029** static per-sport shadow calibration vs live `model_p`.
- **FBQ-048** date-latent copula (`K=5,10`) vs independence on `model_p>=0.90` pseudo-tickets.
- **FBQ-190** NBA same-player pts+tpm main-line OO/UU empirical lift.
- **FBQ-197** Venn-Abers width q80 fallback on NBA `p>=0.80` (dispersion absent).
- Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics exactly as MR-60: hit, mean ask, ROI (Kalshi ceil fee and continuous fee), mean PnL, Brier/log loss of model and shadow p, dBrier/dLL vs model; 2,000-draw game- and date-cluster percentile bootstrap CIs (seed 20261222). Fee helpers from `engine/shadow_fixes.py`.

## Look registration and decision rules

- New sample ID: `shadow_fixes_post_dec19_22_2026`; `exposed_n = 5,239`, `prospective_n = 0`, `held-out OOS = 0`. Register the look in `research/model_continuous/LOOK_LEDGER.jsonl` via `look_ledger` before opening outcome directions if the ledger accepts this family; if the ledger refuses on look capacity, do not score and report the refusal.
- Decision: **no promotion, no production change, no model edit regardless of sign.** This is a frozen-rule replication check on a new exposed slice; report stability vs MR-60's Dec 3–18 numbers side by side, and do not pool with MR-60 for inference.
- No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status line, the look ledger, the scoreboard note, and the backlog append.
