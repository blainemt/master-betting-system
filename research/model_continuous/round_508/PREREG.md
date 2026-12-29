# Round 508 preregistration — Scout #386 Kalshi NFL alt-total rungs, primetime (MNF/SNF) over legs on Dec 3–17, 2026 PT settled chalk_capture legs (exposed)

Written 2026-12-21, after metadata-only preflight (counts and slot labels only) and before computing any outcome contrast for this cohort.

## Queue assignment

Checked in order:
- No OPEN `## CURRENT` item is scoreable with new data now. CURRENT 9 waits for the unioned historical-tier ledger; CURRENT 10 waits for an eligible live-clock capture (frozen audit at 0 eligible snapshots in 0 games and 0 timed asks; source scan not repeated); CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED, locked, or not scoreable; CURRENT 15 is BLOCKED; CURRENT 19 is DONE; P2 is DONE for paper replay and BLOCKED for production enable. P1 is locked BLOCKED and is not picked.
- Assigned checks: the latest printed Model % reliability refresh already exists at `research/model_continuous/reliability_2026-11-29/` (round 503; no new refresh needed this date); the frozen live-clock paper test stays WAITING at 0 snapshots / 0 timed asks; the November 29 holdout adds 0 qualifying held-out OOS; the round 450 CBB capture is not reopened and not scored.
- Rounds 502–507 are complete; round 508 had no partial work.
- Chosen work (queue priority 5, OPEN scout hypotheses scoreable on already-settled real-Kalshi legs): **Scout #386** (`scout-2026-12-16-386`, in `research/scout/FINDINGS.md` #386; refinement #387). It tests whether NFL primetime (MNF/SNF) games have gone under the close and whether primetime 80%-band alt-overs are a trap. It is not yet scored in `IDEA_QUEUE.md` or by any prior `model_continuous` round. Scout #383 (team totals) was checked and is not scoreable on this archive: chalk_capture has no NFL TEAMTOTAL rows. Scout #382 (ML vs +1.5 rung) has only 26 settled NFL GAME legs in the chalk band and no matched pairs, so it is not scoreable here. Scout #386 is the top scoreable open medium-priority hypothesis.

New settled data note: the chalk_capture archive still ends at settled results fetched Dec 18 (Dec 17 games); the Dec 18 and Dec 21 snapshots have 0 settled ticker-sides in `settled.jsonl`. All primetime rows here therefore overlap round 506's 349 exposed NFL TOTAL chalk-leg cohort (and round 501's 31,414 exposed chalk-leg outcomes).

## Hypothesis and strongest counterargument

Scout #386 (2016–25 nflverse, exploratory): NFL Sunday/Monday-night games ran −2.02 pts under the close vs other games (9 of 10 seasons; MNF/SNF both after 2020); over(line−7.5) hit 0.633 vs 0.720 and over(line−10.5) 0.753 vs 0.800; 2026 early sample (n=28) still lower. Rule: shift the MNF/SNF residual distribution down and block primetime 80%-band alt-overs unless empirical p after the shift >= ask + fee. Its stated test/kill: kill if primetime-minus-other residual >= 0 over 40+ primetime games, or primetime 80%-band alt-overs hit >= ask + fee.

Registered contrasts on settled real-Kalshi NFL KXNFLTOTAL chalk legs (ask 0.88–0.995; `side = yes` = Over X points, `side = no` = Under X points):
- **Look 1 (primary, Scout's kill criterion):** for primetime (MNF/SNF) alt-over legs (`side = yes`), mean of `y − ask − fee`. Scout predicts **negative** (overs hit below ask + fee; block justified); kill the block if **>= 0**.
- **Look 2 (secondary, the primetime vs other contrast):** mean `(y − mid)` on primetime alt-over legs minus mean `(y − mid)` on non-primetime alt-over legs. Scout predicts **negative** (primetime overs beat the mid by less than other overs).

The strongest counterargument is decisive for interpretation: this is an exposed diagnostic on already-opened outcomes, not held-out OOS. The legs settled Dec 3–17, 2026, before this preregistration, and the same chalk_capture ticker-sides were already scored for Scout #255's ask-cent question in round 501 and, for all 349 NFL TOTAL legs, for Scout #380 in round 506. Only **3 primetime games** (HOUPIT Dec 6 SNF, DALSEA Dec 7 MNF, BUFGB Dec 13 SNF) carry settled chalk legs, far below Scout's own 40+ primetime-game test bar, and the chalk band (ask 0.88–0.995) is higher-confidence than Scout's 0.70–0.93 exploration band where any mispricing is smaller in probability points. Primetime is classified from the Kalshi event `occ` timestamp slot (Sunday-night and Monday-night kickoff slots), not from a verified game-slot feed; the `occ` timestamps are consistently shifted +3 h from standard ET UTC but the day-of-week/time ordering is unambiguous. Recorded asks and mids are not fills; the fee is the simple `0.07 * ask * (1 − ask)` proxy used in rounds 506/507 (Scout #384 showed the exact quadratic taker fee is slightly smaller). **Disclosure:** during metadata-only preflight before this prereg file was frozen, event tickers, `occ` slots, sides, strikes and asks were printed; no outcome label or hit rate was opened.

## Frozen cohort and selection

Sources (read-only, on disk; no live DB/API):
- `research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz` (17 snapshots, Dec 2–21, 2026 PT) and `settled.jsonl` (first appearance kept; conflicting duplicates fail).
- Overlap check against `research/model_continuous/round_501/scout255_ask_cent_result.json` rows.

Selection:
1. Snapshot rows: `sport = NFL`, `mtype = TOTAL`; settled ticker; side in `{yes, no}`; `0 < bid < ask < 1`; ask in `[0.88, 0.995]`; `spread <= 0.05`; `0 < hours_to_occ <= 16`; keep the row nearest to 5.0 hours before occurrence per `(ticker, side)` (tie: earliest `fetch_ts`, then sorted file/line); one row per `(ticker, side)`.
2. Cluster by event key = middle token of the ticker (`KXNFLTOTAL-26DEC06HOUPIT-...` -> `26DEC06HOUPIT`).
3. `side = yes` = Over leg; `side = no` = Under leg. `y = 1` if settled result equals `side`, else 0; `mid = (ask + bid)/2`; `fee = 0.07 * ask * (1 − ask)`.
4. **Primetime** = event `occ` in the Sunday-night slot (Monday `04:20Z`) or the Monday-night slot (Tuesday `04:15Z`). Thursday-night games (Friday `04:15Z`) and Sunday afternoon games (Sunday `21:00Z`, Monday `00:05Z`, Monday `00:25Z`) are **non-primetime**. Events with no settled chalk legs (Dec 21 MNF) are out.
5. Look 1 slice: primetime `side = yes` legs. Look 2 arms: primetime `side = yes` vs non-primetime `side = yes`. Primetime `side = no` (under) legs are reported descriptively only.

**Metadata-only preflight (no outcome direction opened):** 349 eligible settled NFL TOTAL chalk legs in 29 events (29 games), Dec 3–17, 2026 PT. **Primetime: 37 legs in 3 events** (HOUPIT SNF 16, DALSEA MNF 16, BUFGB SNF 5; `yes` over 18, `no` under 19). **Non-primetime: 312 legs in 26 events** (`yes` over 160, `no` under 152; includes 3 Thursday-night events KCLAR, MINNE, SFLAC excluded from primetime). All 29 events have a settled result.

## Metrics and uncertainty

- Portfolio-level bootstrap: 2,000-draw percentile bootstrap resampling whole event clusters, seed `508386` for look 1 and `508387` for look 2.
- Look 1 effect = mean `y − ask − fee` over primetime alt-over legs; 95% CI.
- Look 2 effect = mean `(y − mid)` over primetime alt-over legs minus mean `(y − mid)` over non-primetime alt-over legs (independent event resampling in each arm); 95% CI.
- Holm adjustment over these two looks only; p values reconstructed from the bootstrap endpoints the same way as rounds 506/507 (`se = distance to null endpoint / 1.959963984540054`; `p = erfc(|effect| / se / sqrt(2))`).
- Descriptive only (not additional registered looks): hit rate, mean ask, mean mid, hit−mid, hit−ask, hit−ask−fee, Brier ask/mid, log loss (clipped to `[0.001, 0.999]`) for: all legs; primetime and non-primetime by side; primetime by event/date/ask band; non-primetime over and under.

## Look registration and decision rules

- New sample ID: `scout386_nfl_kalshi_primetime_total_dec3_17_2026`. Call `look_ledger.check_planned_looks({sample_id: 2})` before computing outcome contrasts; register both looks with `look_ledger.register_look` after computing them.
- Report as **exposed_n = eligible legs in the matched cohort**, **prospective_n = 0**, **held-out OOS = 0**.
- No promotion and no production change regardless of sign. If look 1 is >= 0, the scout's primetime alt-over block fails its stated kill criterion on this cohort; if look 1 < 0 with 95% CI below zero, that is an exposed diagnostic in Scout's direction only, still below the 40+ primetime-game test bar and fully overlapping rounds 501/506 outcomes. Do not adopt a slot shift or block.
- No bets, orders, RFQs, spending, Firecrawl, production changes, or live-database writes. Do not open November 29 live-ticket settlements or other sealed samples. Do not write outside this round folder, queue status lines, the look ledger, and backlog append.

## Addendum (written after the defect was found during scoring, 2026-12-21)

The preregistered selection and both registered looks were computed as frozen. During scoring the raw quote history showed that the chalk_capture `occ` field is +3 h from real ET-based UTC kickoff (Pacific wall-clock time with a `Z` suffix): DALSEA over rungs 42.5–54.5 have ask 0.91–0.99 in the row labeled 2.029 h before `occ` but are absent (ask < 0.88) in the true pregame row labeled 5.083 h, and the game ended between 45.5 and 48.5. Rows selected near the nominal 5.0 h mark for tickers that first entered the chalk band late are therefore in-game quotes (~1–2 h after real kickoff). **186 of the 349 selected rows have `hours_to_occ <= 3.5`**.

Added sensitivity (third and last look for this sample, `pregame_primetime_alt_over_hit_minus_ask_fee`): restrict to `hours_to_occ > 3.5` (real pregame lead > ~0.5 h), same selection otherwise. Primary = mean `y − ask − fee` over pregame primetime alt-over legs. The same pregame filter applied to the secondary contrast is reported descriptively only because the sample has one remaining look of capacity. Disclose this filter was added after the defect was discovered; the registered preregistered looks stand as originally computed.
