# Round 507 preregistration — Scout #381 Kalshi NFL alt-spread rungs, Dec 3–17, 2026 PT settled chalk_capture legs (exposed)

Written 2026-12-21, after metadata-only preflight (counts and matches only) and before computing any contrast for this cohort.

## Queue assignment

Checked in order:
- No OPEN `## CURRENT` item is scoreable with new data now. CURRENT 9 waits for the unioned historical-tier ledger; CURRENT 10 waits for an eligible live-clock capture (frozen audit at 0 eligible snapshots in 0 games and 0 timed asks; source scan not repeated); CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED, locked, or not scoreable; CURRENT 15 is BLOCKED; CURRENT 19 is DONE; P2 is DONE for paper replay and BLOCKED for production enable. P1 is locked BLOCKED and is not picked.
- Assigned checks: the latest printed Model % reliability refresh already exists at `research/model_continuous/reliability_2026-11-29/` (round 503; no new refresh needed this date); the frozen live-clock paper test stays WAITING at 0 snapshots / 0 timed asks; the November 29 holdout adds 0 qualifying held-out OOS; the round 450 CBB capture is not reopened and not scored.
- Rounds 502–506 are complete; round 507 had no partial work.
- Chosen work (queue priority 5, OPEN scout hypotheses scoreable on already-settled real-Kalshi legs): **Scout #381** (`scout-2026-12-16-381`, in `research/scout/FINDINGS.md` #381; snapshot file `research/web_scout/scout381_kalshi_nfl_spread_rungs_snapshot.txt`). It tests the price side of #375 on Kalshi KXNFLSPREAD and is not yet scored in `IDEA_QUEUE.md` or by any prior `model_continuous` round.

New settled data note: round 506 scored Scout #380 on NFL TOTAL chalk legs (Dec 3–17). The chalk_capture archive still ends at settled results fetched Dec 18 (Dec 17 games); the Dec 18 and Dec 21 snapshots have 0 settled ticker-sides in `settled.jsonl`, so no new settled NFL legs exist since round 506. All rows here therefore overlap round 501's 31,414 exposed chalk-leg outcomes (overlap count is reported).

## Hypothesis and strongest counterargument

Scout #381 (single Dec 16 snapshot, 16 games, exploratory): Kalshi NFL spread ladders over-credit "favorite wins by over t" legs at t >= 3.5 — these legs were −2.5 pp at mid and about −5c after ask + fee — while near-ML favorite rungs (t = 0.5–2.5) are least overpriced. Rule: block "fav by > t" legs, t >= 3.5, unless empirical p >= ask + fee; prefer the near-ML rung. Its stated test/kill: grade logged rung asks over 40+ games; kill the block if fav-by-3.5+ legs hit >= ask + fee. This round scores that rule on settled real-Kalshi NFL spread legs in the chalk_capture band (ask 0.88–0.995; the overlap with Scout's 0.70–0.93 band is the 0.88–0.93 part plus the 0.93–0.995 tails).

Registered contrasts:
- **Look 1 (primary, Scout's kill criterion):** for favorite "wins by over t" YES legs with t >= 3.5, mean of `y − ask − fee`. Scout predicts **negative** (block justified: hit rate below ask + fee); kill the block if **>= 0**.
- **Look 2 (secondary, the near-ML comparison):** mean `y − mid` for fav-by t >= 3.5 legs minus mean `y − mid` for near-ML fav-by t in {1.5, 2.5} legs. Scout #381 predicts **negative** (far favorite rungs beat the mid by less than near-ML rungs).

The strongest counterargument is that this is an exposed diagnostic on already-opened outcomes, not held-out OOS. The legs settled Dec 3–17, 2026, before this preregistration, and the same chalk_capture ticker-sides were already scored for Scout #255's ask-cent question in round 501. Only **11 games** (3 PT dates: Dec 6, 7, 13) carry fav-by-3.5+ YES legs in the chalk band, far below Scout's 40+ game test bar, and the band is mostly ask 0.88–0.99 (higher-confidence legs than Scout's 0.70–0.93 snapshot band, where any pricing error is smaller in probability points). Scout's empirical reference used a fitted location per market and nflverse margin history; this round uses only the settled outcome and the recorded Kalshi ask/mid, so it tests the price claim, not Scout's model. Recorded asks and mids are not fills, and the fee is the simple `0.07 * ask * (1 − ask)` proxy used in round 506 (Scout #384 showed the exact quadratic taker fee is slightly smaller). **Disclosure:** during schema inspection before this prereg file was frozen, raw settlement labels for three events (KCLAR, PHIARI, SFLAC) were printed while checking ticker structure; no outcome aggregate, contrast or statistic was computed before freezing.

## Frozen cohort and selection

Sources (read-only, on disk; no live DB/API):
- `research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz` (17 snapshots, Dec 2–21, 2026 PT) and `settled.jsonl` (46,658 tickers; skip malformed final line; first appearance kept, conflicting duplicates fail).
- Overlap check against `research/model_continuous/round_501/scout255_ask_cent_result.json` rows.

Selection:
1. Snapshot rows: `sport = NFL`, `mtype = SPREAD`; settled ticker; side in `{yes, no}`; `0 < bid < ask < 1`; ask in `[0.88, 0.995]`; `spread <= 0.05`; `0 < hours_to_occ <= 16`; keep the row nearest to 5.0 hours before occurrence per `(ticker, side)` (tie: earliest `fetch_ts`, then sorted file/line); one row per `(ticker, side)`.
2. Cluster by event key = middle token of the ticker (`KXNFLSPREAD-26DEC06PHIARI-...` -> `26DEC06PHIARI`).
3. Favorite-team legs: a `side = yes` row means the named team wins by over `strike`. In the chalk band (ask >= 0.88), a `yes` row can only be the favorite team (a dog winning by over 1.5+ has probability below 0.5 and cannot have ask >= 0.88). Define `fav_by = strike` for `side = yes` rows; `y = 1` if settled result equals `yes`, else 0; `mid = (ask + bid)/2`; `fee = 0.07 * ask * (1 − ask)`.
4. Look 1 slice: `fav_by >= 3.5`. Look 2 arms: `fav_by >= 3.5` vs `fav_by in {1.5, 2.5}`. `no` rows are not used in either registered contrast (they sit on the opposite ladder side and their favorite identity is ambiguous near pick'em in high-ask rows); they are reported descriptively by side only.

**Metadata-only preflight (no outcome direction opened):** 516 eligible settled NFL SPREAD chalk legs in 29 events (29 games), Dec 3–17, 2026 PT. `side = yes` rows: 94 total; `fav_by >= 3.5`: 68 legs in 11 events across 3 dates (Dec 6, 7, 13; strikes 3.5–23.5); `fav_by in {1.5, 2.5}`: 26 legs in 14 events across 3 dates. `side = no`: 422 legs. All 29 events have a settled result.

## Metrics and uncertainty

- Portfolio-level bootstrap: 2,000-draw percentile bootstrap resampling whole event clusters, seed `507381` for look 1 and `507382` for look 2.
- Look 1 effect = mean `y − ask − fee` over `fav_by >= 3.5` legs; 95% CI.
- Look 2 effect = mean `(y − mid)` over `fav_by >= 3.5` minus mean `(y − mid)` over `fav_by in {1.5, 2.5}` (independent event resampling in each arm); 95% CI.
- Holm adjustment over these two looks only; p values reconstructed from the bootstrap endpoints the same way as round 506 (`se = distance to null endpoint / 1.959963984540054`; `p = erfc(|effect| / se / sqrt(2))`).
- Descriptive only (not additional registered looks): hit rate, mean ask, mean mid, hit−mid, hit−ask, hit−ask−fee, Brier ask/mid, log loss (clipped to `[0.001, 0.999]`) for: all legs; by side; fav-by slices (`1.5–2.5`, `3.5–6.5`, `>=7`, `>=3.5`); each event; each date.

## Look registration and decision rules

- New sample ID: `scout381_nfl_kalshi_spread_dec2_17_2026`. Call `look_ledger.check_planned_looks({sample_id: 2})` before computing outcome contrasts; register both looks with `look_ledger.register_look` after computing them.
- Report as **exposed_n = eligible legs in the matched cohort**, **prospective_n = 0**, **held-out OOS = 0**.
- No promotion and no production change regardless of sign. If look 1 is >= 0, the scout's fav-by-3.5+ block fails its stated kill criterion on this cohort; if look 1 < 0 with 95% CI below zero, that is an exposed diagnostic in Scout's direction only, still below the 40+ game test bar and overlapping round 501 outcomes. Do not adopt a block or routing rule.
- No bets, orders, RFQs, spending, Firecrawl, production changes, or live-database writes. Do not open November 29 live-ticket settlements or other sealed samples. Do not write outside this round folder, queue status lines, the look ledger, and backlog append.
